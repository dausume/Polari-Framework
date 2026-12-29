"""
@module mech_pulleys.custom.arm_supply

Arc mpl: the electricity one arm needs. Per drive unit two figures from its solve: what its motors must put out at the
rated point (the least it draws there: no loss counted) and the most its gang can take continuously at that speed
(shaft power + the heat the simulation gives at the continuous rating). The attachment's need as its own rows state
it (robot_mounts RoboticToolHead electrical_json, isle's): a key not stated stays not stated and makes the total
'at least'. And the harness: the conductors that run along the arm to what rides on it.
"""
import json
import math

import numpy as np

from mech_pulleys.custom import arm_samples as A


def _sum(vals):
    """(total of what is stated, True if every one is stated)"""
    known = [v for v in vals if v is not None]
    return (sum(known) if known else None), len(known) == len(vals)


def harness_drop_and_density(length_m, amps, volts, K):
    """one supply pair of the harness: the copper area that keeps BOTH the current density under its ceiling and the
    voltage lost along out-and-back under its share of the supply; its copper mass (insulation not counted)."""
    if amps is None or not volts:
        return dict(amps=amps, area_mm2=None, mass_g=None, why='current or supply not stated')
    a_j = amps / K['current_density_a_mm2']
    a_v = K['copper_resistivity_ohm_m'] * 2 * length_m * amps / (K['voltage_drop_share'] * volts) * 1e6
    area = max(a_j, a_v)
    return dict(amps=amps, area_mm2=area, set_by='current density' if a_j >= a_v else 'voltage drop',
                mass_g=2 * area * 1e-6 * length_m * K['copper_density_kg_m3'] * 1e3)


def count_supply(arm, entries, mountings, attachment, K):
    """the count of one arrangement -> dict"""
    joints, _ = A.chain(arm)
    reach, run = {}, 0.0
    for j in joints:                       # the way along the arm to each joint: the joints' offsets, end to end
        run += float(np.linalg.norm(j['_p']))
        reach[j['name']] = run
    drives, harness = [], []
    volts = K['supply_v']
    for e in entries:
        n = int(e.get('units') or 1)
        lo = None if e.get('rated_shaft_w') is None else n * e['rated_shaft_w']
        hi = None if e.get('most_continuous_input_w') is None else n * e['most_continuous_input_w']
        drives.append(dict(joint=e['joint'], units=n, at_least_w=lo, at_most_continuous_w=hi))
        if mountings[e['mounting']].get('rides_on_arm') and e['joint'] != joints[0]['name']:
            L = reach[e['joint']] * K['harness_slack']
            for _ in range(n):
                harness.append(dict(to='unit of %s' % e['joint'], length_m=L, **harness_drop_and_density(
                    L, None if hi is None else hi / n / volts, volts, K)))
    att = dict(attachment or {})
    a_cont, a_peak, a_v = att.get('continuous_w'), att.get('peak_w'), att.get('supply_v')
    if attachment is not None:
        L = run * K['harness_slack']
        need = a_peak if a_peak is not None else a_cont
        harness.append(dict(to='attachment', length_m=L, signals=att.get('signals'), **harness_drop_and_density(
            L, None if need is None or not a_v else need / a_v, a_v, K)))
    lo, lo_all = _sum([d['at_least_w'] for d in drives])
    hi, hi_all = _sum([d['at_most_continuous_w'] for d in drives])
    mass, mass_all = _sum([x['mass_g'] for x in harness]) if harness else (0.0, True)
    stated = attachment is None or a_cont is not None
    return dict(
        supply_v=volts, drives=drives,
        drives_at_least_w=lo, drives_at_most_continuous_w=hi, every_drive_stated=lo_all and hi_all,
        attachment=None if attachment is None else dict(supply_v=a_v, continuous_w=a_cont, peak_w=a_peak,
                                                        peak_s=att.get('peak_s'), duty=att.get('duty'),
                                                        signals=att.get('signals')),
        arm_at_least_w=None if lo is None else lo + (a_cont or 0.0),
        arm_at_most_continuous_w=None if hi is None else hi + (a_cont or 0.0),
        arm_current_at_most_a=None if hi is None else (hi + (a_cont or 0.0)) / volts,
        complete=bool(lo_all and hi_all and stated),
        harness=harness, harness_copper_g=mass, harness_complete=mass_all,
        basis='every drive at its rated point at once (worst case). at_least = shaft power the motors must give, no '
              'motor or driver loss; at_most_continuous = the most the gang can take continuously at that speed '
              '(shaft power + simulated heat at its continuous rating). The true draw lies between. Attachment as '
              'its own row states it; not stated = not counted, and the totals are then "at least"')


def arm_supply(manager=None, arm='', arrangement='', joints='', attachment='', rule='', knobs='', **_):
    """analysis mech-arm-supply"""
    from mech_pulleys.custom import arm_arrangement as AR
    saved = A.row(manager, 'MechArmDriveArrangement', arrangement) if arrangement else None
    if arrangement and saved is None:
        return dict(ok=False, refusal='no MechArmDriveArrangement %r' % arrangement)
    arm = arm or (saved or {}).get('arm_ref') or 'mecharm-openarm-v2'
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None:
        return dict(ok=False, refusal='no MechArmDefinition %r' % arm)
    E = A._j(joints) if joints else (A._j(saved['joints_json']) if saved else None)
    if not E:
        return dict(ok=False, refusal='give an arrangement: a MechArmDriveArrangement row (arrangement) or its entries '
                                      '(joints), each with rated_shaft_w and most_continuous_input_w from its unit solve')
    R = A.row(manager, 'MechArmSupplyRule', rule) if rule else next(
        (x for x in A.rows(manager, 'MechArmSupplyRule') if x.get('is_default')), None)
    if R is None or R.get('status') != 'built':
        return dict(ok=False, refusal='no built MechArmSupplyRule %r' % rule)
    K = {k: v['default'] for k, v in A._j(R['parameters_json']).items()}
    extra = A._j(knobs) if knobs else {}
    unknown = sorted(set(extra) - set(K))
    if unknown:
        return dict(ok=False, refusal='%s: not knobs of %s (%s)' % (unknown, R['name'], sorted(K)))
    K.update(extra)
    mountings = AR._axis(manager, 'mva-joint-mounting')
    bad = [e.get('joint') for e in E if e.get('mounting') not in mountings]
    if bad:
        return dict(ok=False, refusal='%s: mounting not one of %s' % (bad, sorted(mountings)))
    att = A._j(attachment) if attachment else None
    out = A.call(R['model_ref'])(row, E, mountings, att, K)
    out.update(ok=True, arm=arm, rule=R['name'], knobs=K, not_modelled=A._j(R['not_modelled_json']))
    if saved is not None and manager is not None:
        live = next((x for x in manager.objectTables.get('MechArmDriveArrangement', {}).values()
                     if x.name == arrangement), None)
        if live is not None:
            live.supply_json = json.dumps({k: v for k, v in out.items() if k not in ('ok',)})
            out['written'] = 'updated %s' % arrangement
    return out
