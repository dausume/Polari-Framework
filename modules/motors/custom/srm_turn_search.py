"""
@module motors.custom.srm_turn_search

Turn-count search for the SRM campaign adapter (Dustin 2026-12-17: "search turn counts ... get the best we can and
then minimize how many we need to gang"). SIMULATED.

Torque at a speed peaks where the heat limit (caps the current) meets the supply-voltage limit (caps how fast the
current rises; set by the turns). Size and wire gauge only move the turn count, so the search varies it directly:
per size (scale) x wire gauge x share of the full window. One iron geometry's flux map is solved once and reused
across windings (campaign_srm._shared_psi_table: exact in the planar model, which sees the winding only as
ampere-turns), so a winding costs its rating card and the drive simulations, not a new map.

Not searched here: the supply voltage (a fixed input per run), wire thicker than the tabulated gauges, parallel
strands. A partly filled window leaves the rest of the window as air (the hot-spot model takes the built winding).
"""
import math

FRACTIONS = (1.0, 0.8, 0.6, 0.45)


def windings(design, fixed, awgs, fractions=FRACTIONS):
    """every (gauge, turns) to try for one geometry -> [(design dict, max_turns)]; the full window first per gauge"""
    from motors.custom import campaign_srm as S
    out = []
    for awg in awgs:
        d0 = dict(design, wire_awg=int(awg))
        d0.pop('turns', None)
        g, der = S.gates(d0, fixed)
        if not all(x['ok'] for x in g):
            out.append((d0, None, '; '.join(x['why'] for x in g if not x['ok'])))
            continue
        n_max = int(der['winding']['turns'])
        seen = set()
        for f in fractions:
            n = max(int(round(f * n_max)), 1)
            if n not in seen:
                seen.add(n)
                out.append((dict(d0, turns=n), n_max, None))
    return out


def search(design, scales, awgs, rpms=(300.0, 600.0, 1000.0, 3000.0), fixed=None, supply_v=None, ambient_c=25.0,
           fractions=FRACTIONS, on_row=None):
    """-> dict(rows=[one per size x gauge x turns x rpm], best={rpm: row}); fixed may carry family, driver_i_max_a,
    max_case_od_mm, bus_v. The design's 'stack' (gang count) is honoured: torque_nm is the whole stack's."""
    from motors.custom import campaign_srm as S
    fixed = dict(fixed or {}, share_flux_map=True)
    fx = S.fixed_for(fixed)
    v = float(supply_v or fx['bus_v'])
    n_st = int(design.get('stack', 1) or 1)
    rows = []
    for k in scales:
        for d, n_max, why in windings(dict(design, scale=float(k)), fixed, awgs, fractions):
            if why:
                rows.append(dict(scale=k, wire_awg=d['wire_awg'], ok=False, error=why))
                continue
            g, der = S.gates(d, fixed)
            if not all(x['ok'] for x in g):
                rows.append(dict(scale=k, wire_awg=d['wire_awg'], turns=d['turns'], ok=False,
                                 error='; '.join(x['why'] for x in g if not x['ok'])))
                continue
            for rpm in rpms:
                corner = dict(speed_rpm=float(rpm), supply_v=v, ambient_c=float(ambient_c),
                              load_torque_nm=fx['load_torque_nm'])
                r = S._evaluate(d, der, fixed, corner, 'refine')
                row = dict(scale=k, case_od_mm=der.get('case_od_mm'), wire_awg=d['wire_awg'], turns=d['turns'],
                           max_turns=n_max, speed_rpm=rpm, supply_v=v, ambient_c=ambient_c, stack=n_st,
                           driver_i_max_a=fx['driver_i_max_a'], ok=bool(r.get('ok')), error=r.get('error'))
                if r.get('ok'):
                    row.update(torque_nm=n_st * r['usable_torque_nm'], unit_torque_nm=r['usable_torque_nm'],
                               power_w=n_st * r['usable_torque_nm'] * float(rpm) * 2 * math.pi / 60.0,
                               i_ref_a=r['i_ref_a'], i_peak_a=r['i_peak_a'], hot_spot_c=r.get('hot_spot_c'),
                               derated=r['hot_spot_derate']['derated'], copper_loss_w=r['copper_loss_w'],
                               out_of_domain=r['out_of_domain'], truncated_regime=r['truncated_regime'])
                rows.append(row)
                if on_row:
                    on_row(rows)
    best = {}
    for row in rows:
        if row.get('ok') and row['torque_nm'] > best.get(row['speed_rpm'], {}).get('torque_nm', -1.0):
            best[row['speed_rpm']] = row
    ok_rows = [r for r in rows if r.get('ok')]
    return dict(ok=True, evidence='simulated', design=design, rows=rows, best={'%g' % k: b for k, b in best.items()},
                best_torque=max(ok_rows, key=lambda r: r['torque_nm']) if ok_rows else None,
                best_power=max(ok_rows, key=lambda r: r['power_w']) if ok_rows else None)
