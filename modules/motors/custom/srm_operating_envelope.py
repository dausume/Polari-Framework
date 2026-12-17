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
             limit one (steel loss from the waveform at that level) - the bound for on-periods much shorter than
             the winding time constant. The time behaviour comes from srm_winding_thermal (two-node lumped RC,
             cited heat capacities, conservative): each duty point carries burst_from_ambient_s (one burst from a
             motor soaked at ambient until the hot spot reaches the limit; null = never), max_repeat_on_time_s
             (longest on-period that can repeat for ever at this duty; ~0 for a point rated at the averaged
             bound, by construction) and, for the searched angles, rated_for_on_time: the current and torque
             that keep the PERIODIC PEAK hot spot at the limit for 10 / 60 / 600 s on-periods.
             Every level is capped at the flux map's solved edge (1.3 x rated current) and the driver's 3 A.
  supply     24 V (as designed) | 36 V | 48 V: HARDWARE change (bus, driver and capacitors must be rated for it;
             the 24 V asymmetric half-bridge of the campaign is not).

Per speed the result reports, for every sample: mean torque at the mean-rated current, peak current, chop-band
misses, and the cost tag. The reference angles and the TOP_K samples get the full hot-spot derate; 'best angles'
is the one with the highest CONTINUOUS torque (an advance that adds torque can add more loss). 'reference angles'
and 'best angles' reuse those angles under duty; 'angles searched per duty' runs the whole angle grid again at
each duty's current and rates the reference, the continuous-best and the TOP_K by torque (so it is never below
'best angles'). Points beyond the eddy edge or whose inverse flux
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


ON_TIMES_S = (10.0, 60.0, 600.0)
SEARCHED = 'angles searched per duty'
DUTY_BASIS = ('cycle-averaged copper + steel loss puts the steady hot spot at the limit: the bound for on-periods '
              'much shorter than the winding time constant; see max_repeat_on_time_s and rated_for_on_time')


def _sec(t):
    return None if t is None else round(float(t), 2)


def _solve_current(at, i0, i_cap, tol=1.03, steps=9):
    """highest chop level found whose loss margin k = at(i)[0] is >= 1 (k: factor on the loss that would put the
    temperature at the limit). Steps by sqrt(k) (loss ~ i^2) and bisects once a passing and a failing level
    bracket the answer - a voltage-limited phase does not follow i^2. Returns at(i)[1] of the best pass, or None."""
    i, lo, hi, best = min(i0, i_cap), None, None, None
    for _ in range(steps):
        k, payload = at(i)
        if k >= 1.0:
            lo, best = i, payload
            if k < tol or i >= i_cap * 0.999:
                break
        else:
            hi = i
        nxt = min(i * math.sqrt(k) * 0.995, i_cap)
        if lo is not None and hi is not None and not (lo < nxt < hi):
            nxt = 0.5 * (lo + hi)
        if hi is not None and lo is None and nxt > 0.97 * i:
            nxt = 0.9 * i                                  # loss barely moved: step down firmly
        if abs(nxt - i) < 1e-4 * i:
            break
        i = nxt
    return best


def _usable(r, truncated):
    return 0.0 if truncated or r['out_of_domain'] else r['T_mean_nm']


def envelope(design, ambient_c=40.0, speeds=SPEEDS_RPM, advances=ADVANCE_DEG, off_shifts=OFF_SHIFT_DEG,
             supplies=SUPPLIES_V, duties=DUTIES, load_nm=None, fixed=None):
    from motors.custom import campaign_srm as S, srm_drive_sim as D, srm_winding_thermal as W
    from motors.custom.srm_timing_replay import design_map
    fm, info = design_map(design, refine=True, speeds=(), ambient_c=ambient_c, fixed=fixed)
    if fm is None:
        return dict(ok=False, design=design, error=info['error'])
    P = info['params']
    fx = S.fixed_for(fixed)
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
    caps = W.capacities(card, g, design.get('potting', 'air'))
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
            amb = float(ambient_c)
            t_max = float(card['t_winding_max_c'])
            lim = t_max - amb
            pot = design.get('potting', 'air')

            def duty_rate(s, d, i_start):
                """chop level whose CYCLE-AVERAGED copper + steel loss (steel loss from the waveform at that level
                and those angles) puts the steady hot spot at the limit: the t_on -> 0 bound of the duty rating"""
                def at(i_d):
                    rd, sl, _hs = S._thermal_pass(fm, card, g, P, design, corner, fx, rpm, s['theta_on_deg'],
                                                  s['theta_off_deg'], i_d)
                    hs = S.hot_spot(card, g, P, amb, d * rd['p_cu_w'], d * sl['known_total_w'], pot,
                                    design.get('former'))
                    return lim / max(hs['hot_spot_c'] - amb, 1e-9), (rd, i_d, sl, hs, i_d >= i_chop_max * 0.999)
                return _solve_current(at, i_start, i_chop_max)

            def duty_point(s, d, i_start, on_times=()):
                good = duty_rate(s, d, i_start)
                if good is None:
                    return dict(duty=d, i_ref_a=None, torque_nm=0.0, advance_deg=s['advance_deg'],
                                off_shift_deg=s['off_shift_deg'],
                                zero_reason='did not settle under the hot-spot limit', basis=DUTY_BASIS)
                rd, i_d, sl, hs, capped = good
                why = ('beyond the eddy-penetration edge' if trunc else
                       'flux lookup left the solved map' if rd['out_of_domain'] else None)
                net = W.network(hs, 2 * g['ns'], caps)
                p_cu, p_fe = rd['p_cu_w'], sl['known_total_w']
                pt = dict(duty=d, i_ref_a=round(i_d, 4), torque_nm=_usable(rd, trunc), advance_deg=s['advance_deg'],
                          off_shift_deg=s['off_shift_deg'], capped_at='map edge / driver' if capped else None,
                          zero_reason=why if not _usable(rd, trunc) else None,
                          mean_hot_spot_c=hs['hot_spot_c'], on_loss_w=round(p_cu + p_fe, 4),
                          steel_loss_complete=bool(sl.get('complete')),
                          burst_from_ambient_s=_sec(W.burst_time(net, p_cu, p_fe, lim)),
                          max_repeat_on_time_s=_sec(W.max_on_time(net, p_cu, p_fe, d, lim)), basis=DUTY_BASIS)
                ots = []
                for t_on in on_times:
                    # linear network: scale the loss so the periodic peak sits at the limit, loss ~ i^2 as the
                    # first step, then re-simulate and correct on the simulated loss
                    def at(i_t, first=(rd, sl)):
                        r_t, sl_t = first if i_t == i_d else S._thermal_pass(
                            fm, card, g, P, design, corner, fx, rpm, s['theta_on_deg'], s['theta_off_deg'], i_t)[:2]
                        k = W.loss_scale_for(net, r_t['p_cu_w'], sl_t['known_total_w'], d, t_on, lim)
                        return k, (r_t, i_t, sl_t)
                    got = _solve_current(at, i_d, i_chop_max)
                    if got is None:
                        ots.append(dict(on_time_s=t_on, i_ref_a=None, torque_nm=0.0,
                                        zero_reason='did not settle under the hot-spot limit'))
                        continue
                    r_t, i_t, sl_t = got
                    pk = W.periodic_peak(net, r_t['p_cu_w'], sl_t['known_total_w'], d, t_on)
                    ots.append(dict(on_time_s=t_on, off_time_s=round(t_on * (1 - d) / d, 3), i_ref_a=round(i_t, 4),
                                    torque_nm=_usable(r_t, trunc), peak_hot_spot_c=round(amb + pk, 2),
                                    capped_at='map edge / driver' if i_t >= i_chop_max * 0.999 else None))
                if ots:
                    pt['rated_for_on_time'] = ots
                return pt

            def cont_point(s):
                rr, i_c, sl, hs, dr = rated[id(s)]
                return dict(duty=1.0, i_ref_a=round(i_c, 4), torque_nm=_usable(rr, trunc),
                            advance_deg=s['advance_deg'], off_shift_deg=s['off_shift_deg'],
                            hot_spot_c=hs['hot_spot_c'], basis='continuous: hot-spot derate')

            i_c_ref = rated[id(ref)][1]
            pts = {}
            for tag, s in (('reference angles', ref), ('best angles', best)):
                duty_pts = [cont_point(s) if d == 1.0 else duty_point(s, d, rated[id(s)][1] / math.sqrt(d))
                            for d in duties]
                pts[tag] = dict(theta_on_deg=s['theta_on_deg'], theta_off_deg=s['theta_off_deg'],
                                advance_deg=s['advance_deg'], off_shift_deg=s['off_shift_deg'], duty=duty_pts,
                                hot_spot_derate=rated[id(s)][4])
            # angles searched PER DUTY: every angle sample is run at the duty's first-guess current, then the
            # reference, the continuous-best and the TOP_K by torque are rated properly; best = highest rated torque
            searched, search_log = [], []
            for k_d, d in enumerate(duties):
                if d == 1.0:
                    searched.append(cont_point(best))
                    continue
                i_g = min(i_c_ref / math.sqrt(d), i_chop_max)
                ds = []
                for s in samples:
                    r = D.simulate(fm, R, v, rpm, 3, s['theta_on_deg'], s['theta_off_deg'], i_g, dt=2e-6, periods=4,
                                   i_limit=min(1.25 * i_g, fx['driver_i_max_a']))
                    ds.append((_usable(r, trunc), s))
                search_log.append(dict(duty=d, i_ref_a=round(i_g, 4), samples=[
                    dict(advance_deg=s['advance_deg'], off_shift_deg=s['off_shift_deg'], torque_nm=t)
                    for t, s in ds]))
                done = {id(ref): pts['reference angles']['duty'][k_d], id(best): pts['best angles']['duty'][k_d]}
                for _t, s in sorted(ds, key=lambda x: -x[0]):
                    if len(done) >= TOP_K + 2:
                        break
                    if id(s) not in done:
                        done[id(s)] = duty_point(s, d, i_g)
                by_id = {id(s): s for s in samples}
                win = max(done, key=lambda i: done[i]['torque_nm'])
                searched.append(dict(duty_point(by_id[win], d, done[win]['i_ref_a'] or i_g, on_times=ON_TIMES_S),
                                     candidates_rated=len(done)) if done[win]['torque_nm'] > 0 else done[win])
            pts[SEARCHED] = dict(duty=searched, note='angles differ per duty: see each duty point')
            rows.append(dict(speed_rpm=rpm, supply_v=v, cost=COST.get(v, 'hardware'), truncated_regime=trunc,
                             samples=samples, duty_search=search_log, rated=pts,
                             _hs=rated[id(ref)][3]))
    out = dict(ok=True, evidence='simulated', design=design, ambient_c=ambient_c, load_nm=load,
               turns_per_coil=int(P['coil_turns']), rated_current_a=card['rated_current_a'],
               map_edge_current_a=i_edge, eddy_edge_rpm=eddy_edge * 60.0 if eddy_edge else None,
               reference_policy=dict(theta_on_deg=on0, theta_off_deg=off0), rows=rows)
    if rows:
        hs0 = rows[0]['_hs']
        out['winding_thermal'] = W.describe(W.network(hs0, 2 * g['ns'], caps), caps)
        for r in rows:
            r.pop('_hs', None)
    out['summary'] = summarise(out)
    return json.loads(json.dumps(out, default=float))


def summarise(env):
    """per supply and operating choice: torque at each speed and the top speed that still carries the load"""
    load = env['load_nm']
    out = []
    for v in sorted({r['supply_v'] for r in env['rows']}):
        rs = [r for r in env['rows'] if r['supply_v'] == v]
        for tag in rs[0]['rated']:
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
         'Duty < 100 %: the table gives the cycle-averaged bound (on-periods much shorter than the winding time '
         'constant). On-time limits from the lumped winding thermal model follow below.', '',
         '| supply | cost | angles | duty | ' + ' | '.join('%g rpm' % s for s in speeds) +
         ' | top rpm at load (sampled) |', '|' + '---|' * (5 + len(speeds))]
    for s in env['summary']:
        L.append('| %g V | %s | %s | %g %% | %s | %s |' % (
            s['supply_v'], s['cost'], s['angles'], 100 * s['duty'],
            ' | '.join('%.4f' % s['torque_by_rpm']['%g' % sp] for sp in speeds),
            ('%g' % s['top_speed_at_load_rpm'] + (' (still carrying: next limit is the model edge)'
                                                  if s.get('top_speed_bound') else ''))
            if s['top_speed_at_load_rpm'] else 'none'))
    L += ['', 'Best angles per speed (advance / off shift, deg mechanical vs the reference rule): continuous, then '
          'searched per duty:', '']
    for r in env['rows']:
        b = r['rated']['best angles']
        sr = r['rated'].get(SEARCHED, {}).get('duty', [])
        L.append('- %g rpm, %g V: advance %g, off %+g%s' % (
            r['speed_rpm'], r['supply_v'], b['advance_deg'], b['off_shift_deg'],
            ''.join('; %g %%: advance %g, off %+g' % (100 * p['duty'], p['advance_deg'], p['off_shift_deg'])
                    for p in sr if p['duty'] < 1.0)))
    wt = env.get('winding_thermal')
    if wt:
        L += ['', '## On-time limits (SIMULATED, lumped two-node winding thermal model)', '',
              'Winding %.0f J/K (copper %.0f + potting %.0f, x %.2f), stator steel %.0f J/K, winding to steel '
              '%.3g K/W, surface %.3g W/K: time constants %s s. Not counted: %s (all would lengthen the times).' % (
                  wt['winding_capacity_j_k'], wt['copper_j_k'], wt['potting_j_k'], wt['slab_factor'],
                  wt['frame_capacity_j_k'], wt['r_winding_to_frame_k_w'], wt['surface_w_k'],
                  ' and '.join('%.0f' % t for t in wt['time_constants_s']), ', '.join(wt['not_counted'])), '',
              'Angles searched per duty. "burst" = one on-period from a motor soaked at ambient until the hot spot '
              'reaches the limit, at the averaged-bound current. "max repeat" = longest on-period that can repeat '
              'for ever at that current (about 0 when the current sits at the averaged bound). The last columns '
              'give the torque (N m) and current that keep the periodic PEAK at the limit for a stated on-period.',
              '', '| rpm | supply | duty | bound torque | A | burst s | max repeat s | '
              + ' | '.join('%g s on' % t for t in ON_TIMES_S) + ' |', '|' + '---|' * (7 + len(ON_TIMES_S))]

        def _s(x):
            return 'no limit' if x is None else '%.3g' % x
        for r in env['rows']:
            for p in r['rated'].get(SEARCHED, {}).get('duty', []):
                if p['duty'] >= 1.0 or 'burst_from_ambient_s' not in p:
                    continue
                ot = {o['on_time_s']: o for o in p.get('rated_for_on_time', [])}
                L.append('| %g | %g V | %g %% | %.4f | %.3g | %s | %s | %s |' % (
                    r['speed_rpm'], r['supply_v'], 100 * p['duty'], p['torque_nm'], p['i_ref_a'],
                    _s(p['burst_from_ambient_s']), _s(p['max_repeat_on_time_s']),
                    ' | '.join('%.4f at %.3g A' % (ot[t]['torque_nm'], ot[t]['i_ref_a'])
                               if t in ot and ot[t].get('i_ref_a') else '-' for t in ON_TIMES_S)))
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    import sys
    d = json.loads(sys.argv[1])
    res = envelope(d, ambient_c=float(sys.argv[3]) if len(sys.argv) > 3 else 40.0)
    json.dump(res, open(sys.argv[2] + '.json', 'w'), indent=1)
    open(sys.argv[2] + '.md', 'w').write(to_markdown(res))
    print(to_markdown(res))
