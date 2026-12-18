"""
@module motors.custom.srm_torque_speed

Continuous torque-speed curve of one SRM campaign design (exp:srm-6-4-pilot), in the same form as a catalogue
datasheet curve, so it can be laid against the commercial steppers of its NEMA frame at EVERY speed rather than at
the campaign's two corner speeds.

Each point is the campaign's own refine-fidelity corner evaluation (campaign_srm._evaluate: intermediate-angle FEM
flux map, drive in time, steel loss, winding HOT SPOT derate to t_winding_max_c, eddy-penetration validity edge) at
one speed, supply voltage and ambient:

  - CONTINUOUS rating: the chop level the hot spot can hold indefinitely (long-term limits are hard); there is no
    separate short-term / peak curve (the flux map is solved only to 1.3 x the rated current);
  - REFERENCE commutation angles at every speed (not re-optimised per speed): at high speed advanced angles would
    give more, so the curve is a lower bound there;
  - a point beyond the eddy-penetration edge, or whose flux lookup left the solved range, has usable torque 0 and
    says why (never extrapolated);
  - SIMULATED. Nothing here is measured; a dynamometer run is the measurement that would replace it.

The catalogue overlay uses nema_study.frame_stats (datasheet curves, interpolated only inside each published range;
each at its own datasheet drive - voltage, current and step mode differ).
"""
import json

SPEEDS_RPM = (250.0, 500.0, 750.0, 1000.0, 1500.0, 2000.0, 2500.0, 3000.0, 3500.0, 4000.0, 5000.0, 6000.0)
CONDITIONS = ((24.0, 25.0), (24.0, 40.0), (21.6, 40.0))     # (supply V, ambient C): nominal, hot, hot + 10 % sag


def curve(design, speeds=SPEEDS_RPM, conditions=CONDITIONS, fixed=None, with_catalogue=True):
    from motors.custom import campaign_srm as S, nema_study as N
    g, der = S.gates(design, fixed or {})
    if not all(x['ok'] for x in g):
        return dict(ok=False, design=design, error='gates: ' + '; '.join(x['why'] for x in g if not x['ok']))
    fx = S.fixed_for(fixed)
    series = []
    for v, amb in conditions:
        pts = []
        for rpm in speeds:
            corner = dict(speed_rpm=float(rpm), supply_v=float(v), ambient_c=float(amb),
                          load_torque_nm=fx['load_torque_nm'])
            r = S._evaluate(design, der, fixed or {}, corner, 'refine')
            if not r.get('ok'):
                pts.append(dict(speed_rpm=rpm, ok=False, error=r.get('error')))
                continue
            pts.append(dict(speed_rpm=rpm, ok=True, usable_torque_nm=r['usable_torque_nm'],
                            torque_mean_nm=r['torque_mean_nm'], i_ref_a=r['i_ref_a'], i_peak_a=r['i_peak_a'],
                            hot_spot_c=r.get('hot_spot_c'), derated=r['hot_spot_derate']['derated'],
                            rise_over_dwell=r['rise_over_dwell'], truncated_regime=r['truncated_regime'],
                            out_of_domain=r['out_of_domain'], copper_loss_w=r['copper_loss_w'],
                            steel_loss_w=(r.get('steel_loss') or {}).get('known_total_w'),
                            shaft_power_w=r['usable_torque_nm'] * rpm * 2 * 3.141592653589793 / 60.0,
                            limits=r['limits']))
        series.append(dict(supply_v=v, ambient_c=amb, points=pts))
    out = dict(ok=True, evidence='simulated', design=design, rating='continuous (winding hot spot <= %g C)'
               % fx['t_winding_max_c'], policy='reference angles at every speed (lower bound at high speed)',
               case_od_mm=der['case_od_mm'], mount_adapter=der['mount_adapter'],
               turns_per_coil=der['winding']['turns'], series=series)
    if with_catalogue:
        f = N.frame_for(der['case_od_mm'])
        out['catalogue_frames'] = {}
        for fr in [x for x in dict.fromkeys((f, '34')) if x]:
            out['catalogue_frames'][fr] = [dict(speed_rpm=rpm, **{k: v for k, v in N.frame_stats(fr, rpm / 60.0)
                                                                  .items() if k in ('n_with_curve_at_speed',
                                                                                    'torque_at_speed_nm')})
                                           for rpm in speeds]
        out['catalogue_note'] = ('datasheet curves, each at its own drive; frame %s is the adapter class of the case '
                                 '(%.1f mm); NEMA 34 is listed too as the nearest smaller face' % (
                                     f, der['case_od_mm']))
    return json.loads(json.dumps(out, default=float))


def to_markdown(c):
    if not c.get('ok'):
        return '# SRM torque-speed\n\nrefused: %s\n' % c.get('error')
    lines = ['# SRM torque-speed curve (SIMULATED, continuous rating)', '',
             'Design `%s`, %d turns / coil, case %.1f mm (%s). %s; %s.' % (
                 json.dumps(c['design'], sort_keys=True), c['turns_per_coil'], c['case_od_mm'], c['mount_adapter'],
                 c['rating'], c['policy']), '']
    head = '| rpm | ' + ' | '.join('%g V, %g C: N m (A, hot C)' % (s['supply_v'], s['ambient_c'])
                                   for s in c['series'])
    cats = list((c.get('catalogue_frames') or {}).items())
    head += ''.join(' | NEMA %s catalogue min / median / max N m (n)' % f for f, _ in cats) + ' |'
    lines += [head, '|' + '---|' * (1 + len(c['series']) + len(cats))]
    for k, rpm in enumerate(p['speed_rpm'] for p in c['series'][0]['points']):
        cells = []
        for s in c['series']:
            p = s['points'][k]
            if not p['ok']:
                cells.append('refused')
            elif p['usable_torque_nm'] == 0:
                cells.append('0 (%s)' % ('beyond eddy edge' if p['truncated_regime'] else 'out of map'))
            else:
                cells.append('%.4f (%.2f, %.1f)' % (p['usable_torque_nm'], p['i_ref_a'], p['hot_spot_c'] or 0))
        for _, rows in cats:
            t = rows[k]['torque_at_speed_nm']
            cells.append('%.3g / %.3g / %.3g (%d)' % (t['min'], t['median'], t['max'], rows[k]['n_with_curve_at_speed'])
                         if t else 'no published curve')
        lines.append('| %g | %s |' % (rpm, ' | '.join(cells)))
    lines += ['', c.get('catalogue_note', '')]
    return '\n'.join(lines) + '\n'


def catalogue_at(rpms, frames):
    """every catalogue motor of the given NEMA frames with its datasheet torque at each rpm (None = that speed is
    outside its published curve: never extrapolated)"""
    from motors.custom import nema_study as N
    fr = [str(f) for f in frames]
    rows = [r for r in N.catalogue() if str(r.get('nema_frame')) in fr]
    rows.sort(key=lambda r: (fr.index(str(r.get('nema_frame'))), r['name']))
    return [dict(motor=r['name'], frame=str(r.get('nema_frame')), mass_kg=r.get('mass_kg'), evidence='datasheet',
                 torque_nm={'%g' % rpm: N.torque_at(r, rpm / 60.0) for rpm in rpms}) for r in rows]


def compare(design, rpms=(600.0,), frames=None, conditions=CONDITIONS, fixed=None):
    """DIRECT torque comparison at the same rpm: this design (simulated, continuous, each condition) next to every
    catalogue motor of the chosen NEMA frames (datasheet, each at its own drive). frames None = the case's adapter
    frame and the two faces below it."""
    from motors.custom import nema_study as N
    c = curve(design, speeds=tuple(float(r) for r in rpms), conditions=conditions, fixed=fixed, with_catalogue=False)
    if not c.get('ok'):
        return c
    if not frames:
        order = [f for f, _ in sorted(N.NEMA_FACE_MM.items(), key=lambda kv: kv[1])]
        k = order.index(N.frame_for(c['case_od_mm'])) if N.frame_for(c['case_od_mm']) in order else len(order) - 1
        frames = [f for f in reversed(order[:k + 1]) if any(str(r.get('nema_frame')) == f for r in N.catalogue())][:3]
    n_st = int(design.get('stack', 1) or 1)            # ganged units: the row is the whole stack's torque
    ours = [dict(motor='this design%s, %g V, %g C ambient' % (' x %d ganged' % n_st if n_st > 1 else '',
                                                              s['supply_v'], s['ambient_c']),
                 evidence='simulated', stack_n=n_st,
                 torque_nm={'%g' % p['speed_rpm']: (n_st * p['usable_torque_nm'] if p.get('ok') else None)
                            for p in s['points']},
                 # what each point was run at and what bound it: a current capped by the driver, not by heat,
                 # reads as a weak motor unless this is shown (the 100 C series at the 3 A default, 2026-12-18)
                 at={'%g' % p['speed_rpm']: dict(i_ref_a=p.get('i_ref_a'), hot_spot_c=p.get('hot_spot_c'),
                                                 limits=p.get('limits')) for p in s['points'] if p.get('ok')})
            for s in c['series']]
    return dict(ok=True, design=design, case_od_mm=c['case_od_mm'], mount_adapter=c['mount_adapter'],
                rating=c['rating'], policy=c['policy'], rpms=[float(r) for r in rpms], frames=list(frames),
                turns_per_coil=c.get('turns_per_coil'),
                bound_by=sorted({l for o in ours for v in o['at'].values() for l in (v.get('limits') or [])}),
                ours=ours, catalogue=catalogue_at(rpms, frames),
                note='catalogue torques are datasheet curves, each at its own drive (voltage, current, step mode '
                     'differ); "-" = that speed is outside the motor\'s published curve')


def compare_markdown(c):
    if not c.get('ok'):
        return '# Torque at the same rpm\n\nrefused: %s\n' % c.get('error')
    L = ['# Torque at the same rpm: this design vs catalogue motors', '',
         'Design `%s`, case %.1f mm (%s). This design: SIMULATED, %s, %s. Catalogue: DATASHEET.' % (
             json.dumps(c['design'], sort_keys=True), c['case_od_mm'], c['mount_adapter'], c['rating'], c['policy']),
         '', '| motor | frame | kg | ' + ' | '.join('N m at %g rpm' % r for r in c['rpms']) + ' |',
         '|' + '---|' * (3 + len(c['rpms']))]

    def cell(t):
        return '-' if t is None else '%.3g' % t
    for o in c['ours']:
        L.append('| %s | %s | | %s |' % (o['motor'], c['mount_adapter'],
                                        ' | '.join(cell(o['torque_nm']['%g' % r]) for r in c['rpms'])))
    for r_ in c['catalogue']:
        L.append('| %s | NEMA %s | %s | %s |' % (r_['motor'], r_['frame'],
                                                 '%.3g' % r_['mass_kg'] if r_.get('mass_kg') else '',
                                                 ' | '.join(cell(r_['torque_nm']['%g' % r]) for r in c['rpms'])))
    bound = ['', 'This design was bound by: ' + '; '.join(c['bound_by'])] if c.get('bound_by') else []
    return '\n'.join(L + bound + ['', c['note']]) + '\n'


if __name__ == '__main__':
    import sys
    d = json.loads(sys.argv[1])
    res = curve(d)
    out = sys.argv[2]
    json.dump(res, open(out + '.json', 'w'), indent=1)
    open(out + '.md', 'w').write(to_markdown(res))
    print(to_markdown(res))
