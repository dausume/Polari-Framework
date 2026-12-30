"""
@module motors.custom.clock_build_solenoid

Arc cjg: the solenoid (minute-impulse) clock as a complete assembly, beside motors.custom.clock_build (the Lavet).
It composes:
  motion work  the shared 12:1 train (clock_build.trains), checked against time
  ratchet      one tooth per pulse: the tooth pitch inside the pawl tick (plunger stroke x lever ratio), the
               overtravel the banking pin takes
  tick load    the hands' gravity imbalance (clock_build.hand_facts) at the ratchet tip, x the lever ratio at the
               plunger, against the task's load band (the task row's load_low_n / load_high_n): the band is a knob
               until sic-2, so this states whether the derived hand load sits inside it
  solenoid     the campaign pick (clock_build_data.SOLENOID_PICK) re-checked with campaign_solenoid_task gates and
               screened at the four supply x ambient corners at the high load (slow: about 2 min per corner), with
               the battery life from the cell and drive rows; no pick = stated as such
  steps        the same jig pairing, feasibility and row writer as the Lavet

@consumers motors.custom.clock_build.clock_build (clock='solenoid'), motors.clock_build_selftest
"""
import math

from motors import clock_build_data as D
from motors.custom import clock_build as B


def ratchet_check(r=D.RATCHET):
    pitch = 2.0 * math.pi * r['tip_r_mm'] / r['teeth']
    tick = r['plunger_stroke_mm'] * r['lever_ratio']
    over = tick - pitch
    return dict(pitch_mm=round(pitch, 3), pawl_tick_mm=tick, overtravel_mm=round(over, 3),
                ok=0.0 < over < pitch / 2.0, minute_per_tooth=60.0 / r['teeth'],
                check='one tooth per pulse: pitch < tick < 1.5 x pitch (the banking pin takes the overtravel; past '
                      'half a pitch the pawl could take two teeth)', basis=r['basis'])


def tick_load(task, r=D.RATCHET):
    from motors.custom.campaign_solenoid_task import task_row
    t = task_row(task)
    by = {p['name']: p for p in D.SOL_PARTS}
    eta = B.SPUR_ETA_LOW
    minute = B.hand_facts(by['minute-hand'])['imbalance_nm']
    hour = B.hand_facts(by['hour-hand'])['imbalance_nm'] / 12.0 / eta ** 2
    f_tip = (minute + hour) / (r['tip_r_mm'] * 1e-3)
    f_plunger = f_tip * r['lever_ratio']
    lo, hi = float(t['load_low_n']), float(t['load_high_n'])
    return dict(hand_torque_at_minute_arbor_nm=minute + hour, force_at_ratchet_tip_n=f_tip,
                force_at_plunger_n=f_plunger, task_band_n=(lo, hi), inside_band=lo <= f_plunger <= hi,
                below_band=f_plunger < lo,
                not_covered=['the click spring the pawl lifts over each tooth (sic-2 pawl / click model owed)',
                             'lever and pawl pivot friction', 'ratchet tooth friction'],
                basis='derived: hand imbalance (PLA density, cited) through the motion work (spur prior LOW end) at '
                      'the ratchet tip radius, x the lever ratio')


def solenoid(pick, task, corners=True):
    if not pick:
        return dict(ok=None, picked=False, why='no design picked yet: the %s geometry run has not finished (paused '
                                                'for release 107); until it does the solenoid is the task, not a '
                                                'design' % task)
    from motors.custom import campaign_solenoid_task as S
    fixed = {'task': task}
    g, der = S.gates(pick['design'], fixed)
    out = dict(picked=True, key=pick.get('key'), design=pick['design'], gates=g,
               gates_ok=all(x['ok'] for x in g), winding={k: der.get('winding', {}).get(k) for k in
                                                         ('turns', 'layers', 'r_20c_ohm', 'conductor_length_m')})
    if out['gates_ok'] and corners:
        t = S.task_row(task)
        rs = []
        for v in (3.0, 3.4):
            for amb in (float(t['ambient_low_c']), float(t['ambient_high_c'])):
                c = dict(supply_v=v, ambient_c=amb, load_N=float(t['load_high_n']))
                res = S.screen(pick['design'], der, fixed, c, None)
                rs.append(dict(corner=c, pulled_in=res.get('pulled_in_all_wire_corners'), score=res.get('score'),
                               life_years=res.get('life_years'), e_cell_j=res.get('energy_per_actuation_from_cell_j'),
                               limits=res.get('limits')))
        out['corners'] = rs
        out['all_pull_in'] = all(c['pulled_in'] for c in rs)
    out['ok'] = out['gates_ok'] and out.get('all_pull_in', None)
    return out


def solenoid_build(manager=None, write=False, pick=None, corners=True):
    tr = B.trains()
    tk = [c for c in B.timekeeping(tr) if 'motion work' in c['check']]
    rc = ratchet_check()
    tl = tick_load(D.SOL_TASK)
    sol = solenoid(pick if pick is not None else D.SOLENOID_PICK, D.SOL_TASK, corners=corners)
    out = dict(build='cjg-solenoid-h1', drive='no microcontroller (drv:solenoid-hc-lowside-predriver)',
               motion_work=tk, ratchet=rc, tick_load=tl, solenoid=sol)
    out['part_life'] = B.part_lives(D.SOL_PARTS)
    out['steps'] = [dict(seq=i + 1, **s) for i, s in enumerate(D.SOL_STEPS)]
    out['step_checks'] = B.step_checks(D.SOL_STEPS, D.SOL_JIGS, D.SOL_UNITS)
    out['jigs'] = D.SOL_JIGS
    out['bom'] = B.bom(D.SOL_PARTS)
    out['feasibility'] = B.feasibility(D.SOL_STEPS, D.SOL_PARTS)
    out['gaps'] = sorted({g for j in D.SOL_JIGS for g in j['checks'] if g.startswith('GAP')} |
                         {p['gap'] for p in out['part_life'] if p.get('gap')} | set(tl['not_covered']))
    out['verdict'] = dict(motion_work=all(c['ok'] for c in tk), ratchet=rc['ok'],
                          tick_load_inside_task_band=tl['inside_band'] or tl['below_band'],
                          solenoid=sol.get('ok'), jigs_paired=all(c['ok'] for c in out['step_checks']))
    out['ok'] = all(v is True for v in out['verdict'].values())
    out['evidence'] = 'simulated / derived; nothing built or measured'
    if write and manager is not None:
        out['rows'] = B.write_rows(manager, 'cjg-solenoid-h1', D.SOL_UNITS, D.SOL_STEPS)
    return out
