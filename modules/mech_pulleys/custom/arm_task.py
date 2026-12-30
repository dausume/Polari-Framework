"""
@module mech_pulleys.custom.arm_task

Arc mpl: the duty of every joint of an arm from a task, instead of from the rating of the actuator its maker fitted.
The arm (with whatever rides on it in an arrangement, and what the task fits at its end) is sampled at its poses:
the weight torque on each joint, and the inertia each joint has to turn. A MechArmTask row's rule makes the rated
and peak points of a drive request out of those; the motors solve takes them as `duty`.
"""
import json

import numpy as np

from mech_pulleys.custom import arm_samples as A


def inertia_about(joints, links, q, payload_kg=0.0, tip=None, extra=()):
    """kg m2 each joint turns at q: every mass after the joint as a point at its mass centre, its distance from the
    joint's axis squared. The links' own turning inertia about their mass centres is not in the arm row: a floor.
    extra: masses riding on links, each at its own place [{link, at_m, mass_kg}] (two halves either side of a joint
    balance in weight but both count here, so they are NOT folded into the link's one mass centre)."""
    frames, where = A.place(joints, q)
    order = [joints[0]['parent']] + [j['child'] for j in joints]
    loads = []
    for name in order:
        l = links.get(name) or {}
        if l.get('mass_kg') and l.get('com_m') is not None:
            R, p = frames[name]
            loads.append((order.index(name), p + R @ np.asarray(l['com_m'], float), l['mass_kg']))
    if payload_kg and tip:
        R, p = frames[tip['link']]
        loads.append((order.index(tip['link']), p + R @ np.asarray(tip['at_m'], float), payload_kg))
    for e in extra:
        R, p = frames[e['link']]
        loads.append((order.index(e['link']), p + R @ np.asarray(e['at_m'], float), e['mass_kg']))
    out = []
    for i, (p, a) in enumerate(where):
        I = 0.0
        for k, c, m in loads:
            if k > i:
                r = (c - p) - float((c - p) @ a) * a
                I += m * float(r @ r)
        out.append(I)
    return out


def duty_hold_and_reach(S, inertia, K):
    """the 'hold anywhere, reach speed in a set time' rule. Per joint:
      hold   that same torque at rest, without end (a motor may hold less still than turning);
      rated  torque = the most weight puts on it at any pose (it may be held there without end), at the task's
             joint speed (the joint's own where the task states one; never above its stated limit);
      peak   that + the torque to bring the inertia it turns (at its worst pose) to that speed in the reach time,
             for the peak time."""
    T = np.abs(np.asarray(S['torques']))
    I = np.asarray(inertia)
    out = []
    for i, j in enumerate(S['joints']):
        hold, turn = float(T[:, i].max()), float(I[:, i].max())
        v = j.get('velocity_rad_s')
        asked = (K.get('joint_speeds_rad_s') or {}).get(j['name'], K['joint_speed_rad_s'])   # a joint's own, else all
        speed = asked if v is None else min(asked, v)
        reach = (K.get('joint_reach_times_s') or {}).get(j['name'], K['reach_time_s'])     # a joint's own, else all
        acc = None if speed is None else turn * speed / reach
        duty = [dict(point='hold', output_torque_nm=hold, output_speed_rad_s=0.0, seconds=None,
                     basis='TASK: the most weight puts on the joint at any sampled pose, held still without end'),
                dict(point='rated', output_torque_nm=hold, output_speed_rad_s=speed, seconds=None,
                     basis='TASK: the most weight puts on the joint at any sampled pose, at the task\'s joint '
                           'speed %.3g rad/s' % speed),
                dict(point='peak', output_torque_nm=None if acc is None else hold + acc, output_speed_rad_s=None,
                     seconds=K['peak_seconds'],
                     basis='TASK: the rated torque + %.3g kg m2 (point masses, worst pose) brought to that speed in '
                           '%.3g s' % (turn, reach))]
        out.append(dict(joint=j['name'], hold_nm=hold, inertia_kg_m2=turn, speed_rad_s=speed, accelerate_nm=acc,
                        duty=duty, stated_effort_nm=j.get('effort_nm'),
                        peak_share_of_stated_effort=None if acc is None or not j.get('effort_nm')
                        else (hold + acc) / j['effort_nm']))
    return out


def arm_task_duty(manager=None, arm='', task='', arrangement='', joints='', carried='', payload_kg='', sampling='',
                  knobs='', **_):
    """analysis mech-arm-task-duty"""
    from mech_pulleys.custom import arm_arrangement as AR
    saved = A.row(manager, 'MechArmDriveArrangement', arrangement) if arrangement else None
    if arrangement and saved is None:
        return dict(ok=False, refusal='no MechArmDriveArrangement %r' % arrangement)
    arm = arm or (saved or {}).get('arm_ref') or 'mecharm-openarm-v2'
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None:
        return dict(ok=False, refusal='no MechArmDefinition %r' % arm)
    Tk = A.row(manager, 'MechArmTask', task) if task else next(
        (x for x in A.rows(manager, 'MechArmTask') if x.get('is_default')), None)
    if Tk is None or Tk.get('status') != 'built':
        return dict(ok=False, refusal='no built MechArmTask %r' % task)
    K = {k: v['default'] for k, v in A._j(Tk['parameters_json']).items()}
    extra = A._j(knobs) if knobs else {}
    unknown = sorted(set(extra) - set(K))
    if unknown:
        return dict(ok=False, refusal='%s: not knobs of %s (%s)' % (unknown, Tk['name'], sorted(K)))
    K.update(extra)
    E = A._j(joints) if joints else (A._j(saved['joints_json']) if saved else [])
    varied, riding = row, []
    if E:
        mountings = AR._axis(manager, 'mva-joint-mounting')
        varied, riding, why = AR.with_units(row, E, mountings)
        if why:
            return dict(ok=False, refusal=why)
    more, why = AR.carried_loads(carried if carried else Tk.get('carried_json') if A._j(Tk.get('carried_json')) else '')
    if why:
        return dict(ok=False, refusal=why)
    varied = AR.fold(varied, more)
    pay = float(payload_kg) if payload_kg not in ('', None) else Tk.get('payload_kg')
    S0, why = A.samples(manager, arm, sampling or '', pay)
    if why:
        return dict(ok=False, refusal=why)
    j1, l1 = A.chain(varied)
    grav = A._j(row['gravity_json'])
    down = np.asarray(grav['direction'], float)
    down = down / np.linalg.norm(down)
    tip = A._j(row['tip_json'])
    S1 = dict(S0, joints=j1, links=l1,
              torques=[A.gravity_torques(j1, l1, q, down, grav['g_m_s2'], pay or 0.0, tip) for q in S0['poses']])
    j0, l0 = A.chain(row)
    inertia = [inertia_about(j0, l0, q, pay or 0.0, tip, list(riding) + list(more)) for q in S0['poses']]
    per = A.call(Tk['duty_ref'])(S1, inertia, K)
    return dict(ok=True, arm=arm, task=Tk['name'], knobs=K, payload_kg=pay, arrangement=arrangement or None,
                riding_mass_kg=sum(r['mass_kg'] for r in riding), carried=more, poses=len(S0['poses']),
                joints=per, duty_for_solve={p['joint']: json.dumps(p['duty']) for p in per},
                basis='STATICS + a point-mass inertia: weight from the arm row sampled with what rides on it; '
                      'inertia a FLOOR (no link turning inertia in the row); one joint moving at a time',
                not_modelled=A._j(Tk['not_modelled_json']))
