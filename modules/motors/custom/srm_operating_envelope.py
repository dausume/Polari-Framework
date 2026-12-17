"""
@module motors.custom.srm_operating_envelope

Ways to RUN one SRM campaign design for more torque or more speed: a sampled grid of operating choices at each
speed, each tagged by what it costs. SIMULATED; the drive in time on the design's refine-fidelity FEM flux map
(srm_drive_sim), the campaign's winding hot-spot model (campaign_srm) and its eddy-penetration validity edge.

Operating choices sampled (OPERATING, not design: the motor is unchanged):
  angles     commutation turn-on advanced 0 / 4 / 8 / 12 deg (mechanical) before the reference policy, turn-off
             moved -3 / 0 / +3 deg: FIRMWARE only (the reference policy is the campaign's fixed rule)
  current    continuous: the chop level the winding hot spot holds indefinitely at the ambient (long-term limits
             are hard); duty 50 % / 25 %: the level whose copper + steel loss AVERAGED over the duty cycle equals the
             continuous one - valid only when each on-period is much shorter than the winding's thermal time
             constant, which is NOT modelled here (no heat capacity in the card): stated, never a time rating.
             Every level is capped at the flux map's solved edge (1.3 x rated current) and the driver's 3 A.
  supply     24 V (as designed) | 36 V | 48 V: HARDWARE change (bus, driver and capacitors must be rated for it;
             the 24 V asymmetric half-bridge of the campaign is not).

Per speed the result reports, for every sample: mean torque at the mean-rated current, peak current, chop-band
misses, and the cost tag. The reference angles and the TOP_K samples get the full hot-spot derate; 'best angles'
is the one with the highest CONTINUOUS torque (an advance that adds torque can add more loss). Duty points use the
same angles and are scaled as described. Points beyond the eddy edge or whose inverse flux
lookup left the solved range have usable torque 0 and say why (never extrapolated). Nothing here is measured.
"""
import json
import math

SPEEDS_RPM = (500.0, 1000.0, 2000.0, 3000.0, 4000.0, 5000.0, 5500.0)   # the eddy edge of the finalists is ~5770
ADVANCE_DEG = (0.0, 4.0, 8.0, 12.0)
OFF_SHIFT_DEG = (-3.0, 0.0, 3.0)
SUPPLIES_V = (24.0, 36.0, 48.0)
DUTIES = (1.0, 0.5, 0.25)
TOP_K = 3
COST = {24.0: 'firmware only', 36.0: 'hardware: 36 V bus + driver rated for it',
        48.0: 'hardware: 48 V bus + driver rated for it'}


def _usable(r, truncated):
    return 0.0 if truncated or r['out_of_domain'] else r['T_mean_nm']


def envelope(design, ambient_c=40.0, speeds=SPEEDS_RPM, advances=ADVANCE_DEG, off_shifts=OFF_SHIFT_DEG,
             supplies=SUPPLIES_V, duties=DUTIES, load_nm=None):
    from motors.custom import campaign_srm as S, srm_drive_sim as D
    from motors.custom.srm_timing_replay import design_map
    fm, info = design_map(design, refine=True, speeds=(), ambient_c=ambient_c)
    if fm is None:
        return dict(ok=False, design=design, error=info['error'])
    P = info['params']
    fx = dict(S.FIXED)
    load = float(load_nm if load_nm is not None else fx['load_torque_nm'])
    card = S._card(P, fx['bus_v'], ambient_c)
    g = S.fmap_geo(P)
    R = info['R']
    on0, off0 = info['on'], info['off']
    i_cont0 = min(card['rated_current_a'], fx['driver_i_max_a'])
    i_edge = min(1.3 * S._card(P, fx['bus_v'], 25.0, full=True)['rated_current_a'], fx['driver_i_max_a'])
    i_chop_max = i_edge / 1.06            # the chop band (+5 %) must stay inside the solved map
    edges = card['checks']['validity_edges']
    eddy_edge = next((e['edge_rps'] for e in edges if e['regime'].startswith('eddy')), None)
    rows = []
    for rpm in speeds:
        trunc = eddy_edge is not None and rpm / 60.0 > eddy_edge
        for v in supplies:
            samples = []
            for adv in advances:
                for sh in off_shifts:
                    on, off = on0 - adv, off0 + sh
                    if off <= on:
                        continue
                    r = D.simulate(fm, R, v, rpm, 3, on, off, i_cont0, dt=2e-6, periods=4,
                                   i_limit=min(1.25 * i_cont0, fx['driver_i_max_a']))
                    samples.append(dict(advance_deg=adv, off_shift_deg=sh, theta_on_deg=round(on, 2),
                                        theta_off_deg=round(off, 2), torque_nm=_usable(r, trunc),
                                        i_peak_a=r['i_peak_a'], limit_misses=r['current_limit_misses'],
                                        out_of_domain=r['out_of_domain'], p_cu_w=r['p_cu_w']))
            ref = next(s for s in samples if s['advance_deg'] == 0 and s['off_shift_deg'] == 0)
            corner = dict(speed_rpm=rpm, supply_v=v, ambient_c=ambient_c)
            # angles that raise torque at the mean rating can also raise loss: 'best' is chosen on the CONTINUOUS
            # (hot-spot-derated) torque among the reference and the TOP_K samples by undeated torque
            cands = [ref] + [x for x in sorted(samples, key=lambda x: -x['torque_nm']) if x is not ref][:TOP_K]
            rated = {}
            for s in cands:
                rated[id(s)] = S._hot_spot_derate(fm, card, g, P, design, corner, fx, rpm, s['theta_on_deg'],
                                                  s['theta_off_deg'], i_cont0)
                s['continuous_torque_nm'] = _usable(rated[id(s)][0], trunc)
            best = max(cands, key=lambda x: x['continuous_torque_nm'])
            pts = {}
            for tag, s in (('reference angles', ref), ('best angles', best)):
                rr, i_c, sl, hs, dr = rated[id(s)]
                p_loss_cont = rr['p_cu_w'] + (sl.get('known_total_w') or 0.0)
                duty_pts = []
                for d in duties:
                    if d == 1.0:
                        duty_pts.append(dict(duty=1.0, i_ref_a=round(i_c, 4), torque_nm=_usable(rr, trunc),
                                             hot_spot_c=hs['hot_spot_c'], basis='continuous: hot-spot derate'))
                        continue
                    # loss averaged over the cycle = the continuous loss; loss ~ i^2 (copper dominant): first guess,
                    # then simulate and correct once on the simulated loss
                    # (steel loss scaled ~ i^2 from the continuous point: a screening estimate)
                    i_d = min(i_c / math.sqrt(d), i_chop_max)
                    why = None
                    for _ in range(4):
                        rd = D.simulate(fm, R, v, rpm, 3, s['theta_on_deg'], s['theta_off_deg'], i_d, dt=2e-6,
                                        periods=4, i_limit=min(1.25 * i_d, fx['driver_i_max_a']))
                        p_on = rd['p_cu_w'] + (sl.get('known_total_w') or 0.0) * (i_d / max(i_c, 1e-9)) ** 2
                        if d * p_on <= p_loss_cont * 1.01:
                            break
                        i_d = min(i_d * math.sqrt(p_loss_cont / (d * p_on)) * 0.99, i_chop_max)
                    else:
                        rd = dict(rd, T_mean_nm=0.0)              # never settled under the loss budget: not rated
                        why = 'did not settle under the continuous loss budget'
                    if rd['out_of_domain']:
                        why = 'flux lookup left the solved map'
                    if trunc:
                        why = 'beyond the eddy-penetration edge'
                    duty_pts.append(dict(duty=d, i_ref_a=round(i_d, 4), torque_nm=_usable(rd, trunc),
                                         capped_at=('map edge / driver' if i_d >= i_chop_max * 0.999 else None),
                                         zero_reason=why if not _usable(rd, trunc) else None,
                                         on_time_limit='unknown: needs the winding thermal time constant',
                                         basis='cycle-averaged loss = continuous loss'))
                pts[tag] = dict(theta_on_deg=s['theta_on_deg'], theta_off_deg=s['theta_off_deg'],
                                advance_deg=s['advance_deg'], off_shift_deg=s['off_shift_deg'], duty=duty_pts,
                                hot_spot_derate=dr)
            rows.append(dict(speed_rpm=rpm, supply_v=v, cost=COST.get(v, 'hardware'), truncated_regime=trunc,
                             samples=samples, rated=pts))
    out = dict(ok=True, evidence='simulated', design=design, ambient_c=ambient_c, load_nm=load,
               turns_per_coil=int(P['coil_turns']), rated_current_a=card['rated_current_a'],
               map_edge_current_a=i_edge, eddy_edge_rpm=eddy_edge * 60.0 if eddy_edge else None,
               reference_policy=dict(theta_on_deg=on0, theta_off_deg=off0), rows=rows)
    out['summary'] = summarise(out)
    return json.loads(json.dumps(out, default=float))


def summarise(env):
    """per supply and operating choice: torque at each speed and the top speed that still carries the load"""
    load = env['load_nm']
    out = []
    for v in sorted({r['supply_v'] for r in env['rows']}):
        rs = [r for r in env['rows'] if r['supply_v'] == v]
        for tag in ('reference angles', 'best angles'):
            for k, d in enumerate(rs[0]['rated'][tag]['duty']):
                curve = [(r['speed_rpm'], r['rated'][tag]['duty'][k]['torque_nm']) for r in rs]
                carried = [s for s, t in curve if t >= load]
                out.append(dict(supply_v=v, cost=rs[0]['cost'], angles=tag, duty=d['duty'],
                                torque_by_rpm={'%g' % s: round(t, 5) for s, t in curve},
                                max_torque_nm=max(t for _, t in curve),
                                top_speed_at_load_rpm=max(carried) if carried else None,
                                top_speed_bound=('model validity edge (%.0f rpm), not the motor' % env['eddy_edge_rpm']
                                                 if env.get('eddy_edge_rpm') and carried and max(carried) == max(
                                                     s for s, _ in curve) else None)))
    return out


def to_markdown(env):
    if not env.get('ok'):
        return '# SRM operating envelope\n\nrefused: %s\n' % env.get('error')
    speeds = sorted({r['speed_rpm'] for r in env['rows']})
    L = ['# SRM operating envelope (SIMULATED)', '',
         'Design `%s`, %d turns / coil, ambient %g C, load %g N m. Rated current %.3g A; every level capped at the '
         'map edge / driver %.3g A. Eddy-penetration edge %s rpm (beyond it: 0, no solved successor).' % (
             json.dumps(env['design'], sort_keys=True), env['turns_per_coil'], env['ambient_c'], env['load_nm'],
             env['rated_current_a'], env['map_edge_current_a'],
             '%.0f' % env['eddy_edge_rpm'] if env.get('eddy_edge_rpm') else 'none'), '',
         'Duty < 100 %: cycle-averaged loss equal to the continuous loss; valid only for on-periods much shorter than '
         'the winding thermal time constant, which is NOT modelled (no on-time limit is claimed).', '',
         '| supply | cost | angles | duty | ' + ' | '.join('%g rpm' % s for s in speeds) +
         ' | top rpm at load (sampled) |', '|' + '---|' * (5 + len(speeds))]
    for s in env['summary']:
        L.append('| %g V | %s | %s | %g %% | %s | %s |' % (
            s['supply_v'], s['cost'], s['angles'], 100 * s['duty'],
            ' | '.join('%.4f' % s['torque_by_rpm']['%g' % sp] for sp in speeds),
            ('%g' % s['top_speed_at_load_rpm'] + (' (still carrying: next limit is the model edge)'
                                                  if s.get('top_speed_bound') else ''))
            if s['top_speed_at_load_rpm'] else 'none'))
    L += ['', 'Best angles per speed (advance / off shift, deg mechanical vs the reference rule):', '']
    for r in env['rows']:
        b = r['rated']['best angles']
        L.append('- %g rpm, %g V: advance %g, off %+g' % (r['speed_rpm'], r['supply_v'], b['advance_deg'],
                                                          b['off_shift_deg']))
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    import sys
    d = json.loads(sys.argv[1])
    res = envelope(d, ambient_c=float(sys.argv[3]) if len(sys.argv) > 3 else 40.0)
    json.dump(res, open(sys.argv[2] + '.json', 'w'), indent=1)
    open(sys.argv[2] + '.md', 'w').write(to_markdown(res))
    print(to_markdown(res))
