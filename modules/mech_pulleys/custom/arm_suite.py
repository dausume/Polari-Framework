"""
@module mech_pulleys.custom.arm_suite

The suite of open arms (Dustin 2026-12-30), compared and matched to assembly work.

  arm_suite        every MechArmBuild side by side: what it holds at every pose with a margin and which joint sets that,
                   how far its tool point gets, the drives it carries, and which of its parts are not open
  arm_suite_match  builds against process steps (composition RoutingOperation names): which build can do which step, and why
                   not. The joint figures of a step per build come from the movement side; a step nobody gave figures for is
                   unknown, never passed

STATICS and the step check's model; reach is a bound (the tool point at the sampled poses, no collisions, no orientation).
"""
import json

import numpy as np

from polariNoCode.analysis_calls import read_only
from mech_pulleys.custom import arm_arrangement as AR, arm_drive_plan as DP, arm_samples as A


def _margin(manager, least_margin):
    if least_margin not in ('', None):
        return float(least_margin)
    R = next((x for x in A.rows(manager, 'MechArmDrivePlanRule') if x.get('is_default')), None)
    return float(A._j(R['parameters_json'])['least_margin']['default'])


def drives_of(manager, build):
    ref = build.get('drives_ref')
    return {} if not ref else {r['joint_ref']: r for r in A.rows(manager, 'MechArmJointDrive') if r.get('plan_ref') == ref}


def with_drives(arm, drives):
    """the arm row with the drives that ride on it added to the links they sit on"""
    links = {l['name']: dict(l) for l in A._j(arm['links_json'])}
    riding = 0.0
    for j in A._j(arm['joints_json']):
        d = drives.get(j['name'])
        if d is None or d.get('mounting') not in ('on-joint', 'on-link-by-rods') or not d.get('mass_kg'):
            continue
        com = A._j(d.get('com_m_json') or 'null')
        m = float(d['mass_kg']) * (d.get('units') or 1)
        # a unit that turns its joint by rods rides on the link before it; its com_m_json is in that link's frame
        l = links[j['parent'] if d['mounting'] == 'on-link-by-rods' else j['child']]
        m0 = l.get('mass_kg') or 0.0
        c0 = l.get('com_m') or [0.0, 0.0, 0.0]
        at = com or [0.0, 0.0, 0.0]
        l.update(mass_kg=m0 + m, com_m=[(m0 * a + m * b) / (m0 + m) for a, b in zip(c0, at)])
        riding += m
    return dict(arm, links_json=json.dumps(list(links.values()))), riding


def openness(build):
    P = A._j(build.get('open_parts_json') or '[]')
    shut = [p['part'] for p in P if p['open'] == 'no']
    unknown = [p['part'] for p in P if p['open'] not in ('yes', 'no')]
    return dict(fully_open=bool(P) and not shut and not unknown, not_open=shut, not_known=unknown, parts=P)


def holds(manager, arm, drives, margin, sampling='', fixed=None):
    """the largest load at the tool point each pose allows, every joint within its hold torque over the margin. fixed:
    {joint: angle}: held by a rigid part, which is not checked"""
    fixed = fixed or {}
    S, why = A.sampling(manager, sampling)
    if why:
        return None, why
    joints, links = A.chain(arm)
    grav = A._j(arm['gravity_json'])
    down = np.asarray(grav['direction'], float)
    down = down / np.linalg.norm(down)
    tip = A._j(arm['tip_json'])
    poses = np.asarray(A.call(S['poses_ref'])(joints, S['knobs']))
    for i, j in enumerate(joints):
        if j['name'] in fixed:
            poses[:, i] = float(fixed[j['name']])
    t0 = np.array([A.gravity_torques(joints, links, q, down, grav['g_m_s2'], 0.0, tip) for q in poses])
    t1 = np.array([A.gravity_torques(joints, links, q, down, grav['g_m_s2'], 1.0, tip) for q in poses]) - t0
    out = dict(poses=len(poses))
    frames = [A.place(joints, q)[0][tip['link']] for q in poses]
    base = A.place(joints, poses[0])[1][0][0]
    out['tool_point_reach_m'] = float(max(np.linalg.norm(p + R @ np.asarray(tip['at_m'], float) - base) for R, p in frames))
    miss = [j['name'] for j in joints if j['name'] not in fixed and (drives.get(j['name']) or {}).get('hold_torque_nm') in (None, '')]
    if miss:
        out.update(load_everywhere_kg=None, why='no hold torque for %s' % ', '.join(miss))
        return out, None
    H = np.array([np.inf if j['name'] in fixed else float(drives[j['name']]['hold_torque_nm']) * (
        drives[j['name']].get('units') or 1) for j in joints]) / margin
    # t0 + m t1 must stay within -H .. H: the load at which each joint reaches its limit, in the direction the load pushes
    with np.errstate(divide='ignore', invalid='ignore'):
        room = np.where(np.abs(t1) < 1e-9, np.inf, (H - np.sign(t1) * t0) / np.abs(t1))
    room = np.where(np.abs(t0) > H, -1.0, room)
    worst = np.unravel_index(np.argmin(room), room.shape)
    per = room.min(axis=1)
    own = np.abs(t0).max(axis=0) / H
    out.update(load_everywhere_kg=float(max(0.0, per.min())) if per.min() >= 0 else None,
               holds_itself_everywhere=bool(per.min() >= 0), limited_by=joints[worst[1]]['name'],
               worst_pose={j['name']: round(float(a), 3) for j, a in zip(joints, poses[worst[0]])},
               poses_it_holds_itself_in=float((per >= 0).mean()), load_in_half_its_poses_kg=float(np.median(per)) if
               np.median(per) >= 0 else None, own_weight_share_of_hold={j['name']: round(float(s), 3) for j, s in zip(joints, own)})
    if per.min() < 0:
        out['why'] = '%s cannot hold the arm\'s own weight with the margin in every pose' % joints[worst[1]]['name']
    return out, None


@read_only
def arm_suite(manager=None, builds='', least_margin='', sampling='', **_):
    """analysis mech-arm-suite"""
    B = A.rows(manager, 'MechArmBuild')
    want = [x.strip() for x in str(builds).split(',') if x.strip()] if builds else [b['name'] for b in B]
    miss = sorted(set(want) - {b['name'] for b in B})
    if miss:
        return dict(ok=False, refusal='no MechArmBuild %s' % miss)
    m = _margin(manager, least_margin)
    out = []
    for b in (x for x in B if x['name'] in want):
        arm = A.row(manager, 'MechArmDefinition', b['arm_ref'])
        if arm is None:
            out.append(dict(build=b['name'], ok=False, why='no MechArmDefinition %r' % b['arm_ref']))
            continue
        D = drives_of(manager, b)
        carried, riding = with_drives(AR.fold(arm, A._j(b.get('swaps_json') or '[]')), D)               # the build's own pieces in place of the maker's
        fixed = A._j(b.get('fixed_joints_json') or '{}')
        h, why = holds(manager, carried, D, m, sampling, fixed)
        if why:
            return dict(ok=False, refusal=why)
        masses = [d.get('mass_kg') for d in D.values()]
        said = A._j(b.get('stated_json') or '{}')
        both = [(x, n) for x, n in ((h.get('load_everywhere_kg'), 'worked out from joint torques'),
                                    (said.get('payload_kg'), 'stated by the maker')) if x is not None]
        use = min(both) if both else (None, 'neither worked out nor stated')
        if h.get('holds_itself_everywhere') is False:
            use = (None, 'it does not hold itself everywhere')
        out.append(dict(build=b['name'], ok=True, arm=b['arm_ref'], purpose=b.get('purpose'), drives=b.get('drives_kind'),
                        joints=len(A._j(arm['joints_json'])), driven=len(D), fixed=sorted(fixed),
                        link_mass_kg=sum(l.get('mass_kg') or 0.0 for l in A._j(arm['links_json'])) + sum(x['mass_kg'] for x in A._j(b.get('swaps_json') or '[]')),
                        drives_mass_kg=None if not masses or any(x is None for x in masses) else sum(
                            float(x) * (d.get('units') or 1) for x, d in zip(masses, D.values())),
                        drives_riding_kg=riding, open=openness(b), load_to_count_on_kg=use[0], load_from=use[1], stated=said, **h))
    return dict(ok=True, least_margin=m, builds=out, load_basis='load_to_count_on_kg is the smaller of the worked-out load and the '
                'maker\'s stated one', fully_open=[b['build'] for b in out if b.get('ok') and b['open']['fully_open']],
                basis='STATICS: weight against each joint\'s hold torque over the margin, at every sampled pose; the reach is a '
                      'bound: how far the tool point gets from the first joint at those poses',
                not_modelled=['collisions with itself, its base or the work', 'the direction the tool must point in',
                              'moving (mech-arm-suite-match with steps)', 'the parts that hold a fixed joint rigid', 'whether a published torque is a peak or can be held: '
                              'its source does not say'])


def arm_suite_match(manager=None, steps='', builds='', operations='', least_margin='', **_):
    """analysis mech-arm-suite-match. steps: {build: [{step: RoutingOperation name, seconds, load_kg, joints}]}. A build
    whose joint torques are a maker's file limits is only passed for a load its maker states it carries"""
    try:
        G = A._j(steps) if isinstance(steps, str) else steps
        O = A._j(operations) if operations and str(operations).strip().startswith('[') else [
            x.strip() for x in str(operations or '').split(',') if x.strip()]
    except ValueError as e:
        return dict(ok=False, refusal='not JSON: %s' % e)
    if not isinstance(G, dict) or not G:
        return dict(ok=False, refusal='steps not stated: {build: [{step, seconds, joints}]}')
    B = {b['name']: b for b in A.rows(manager, 'MechArmBuild')}
    want = [x.strip() for x in str(builds).split(',') if x.strip()] if builds else list(B)
    miss = sorted((set(want) | set(G)) - set(B))
    if miss:
        return dict(ok=False, refusal='no MechArmBuild %s' % miss)
    ops = list(dict.fromkeys(list(O) + [s.get('step') for v in G.values() for s in v]))
    held = {r['name'] for r in A.rows(manager, 'RoutingOperation')}
    m = _margin(manager, least_margin)
    pairs = []
    for b in want:
        D = drives_of(manager, B[b])
        given = {s.get('step'): s for s in G.get(b, [])}
        for op in ops:
            if op not in given:
                pairs.append(dict(build=b, operation=op, can=None, why='no joint figures given for this arm doing it'))
                continue
            if not D:
                pairs.append(dict(build=b, operation=op, can=None, why='%s has no joint drive rows' % b))
                continue
            s = DP.step_check(D, [given[op]], m)[0]
            res = dict(s['joints'])
            for j in A._j(B[b].get('fixed_joints_json') or '{}'):
                q = (given[op].get('joints') or {}).get(j)
                if q is not None:
                    turns = abs(q.get('angle_rad') or 0.0)
                    res[j] = dict(status='cannot-move', why='rigid in this build; the step turns it %.3g rad' % turns) \
                        if turns > 1e-3 else dict(status='ok')
            unknown = [j for j, r in res.items() if r['status'] in ('not-stated', 'not-driven')]
            fails = {j: r.get('why') or r['status'] for j, r in res.items() if r['status'] in (
                'cannot-hold', 'cannot-move', 'too-slow')}
            said = A._j(B[b].get('stated_json') or '{}').get('payload_kg')
            load = given[op].get('load_kg')
            if load is not None and said is not None and float(load) > said:
                fails['load'] = '%.3g kg asked, its maker states %.3g kg' % (float(load), said)
            elif B[b].get('drives_kind') == 'as-published' and (load is None or said is None):
                unknown.append('load')
                res['load'] = dict(why='the joint torques are file limits, not known to be holdable; %s' % (
                    'the step names no load_kg to set against the maker\'s payload' if load is None else
                    'its maker states no payload'))
            pairs.append(dict(build=b, operation=op, can=False if fails else None if unknown or not res else True,
                              least_seconds=s.get('least_seconds'), seconds=s.get('seconds'), why='; '.join(
                                  '%s: %s' % x for x in fails.items()) or ('; '.join('%s: %s' % (
                                      j, res[j].get('why')) for j in unknown) if unknown else '' if res else 'no joints in the step'),
                              standing_heat_w=s.get('standing_heat_w'),
                              run_on_rad={j: r['run_on_rad'] for j, r in res.items() if r.get('run_on_rad') is not None}))
    by_op = {op: dict(can=[p['build'] for p in pairs if p['operation'] == op and p['can']],
                      cannot=[p['build'] for p in pairs if p['operation'] == op and p['can'] is False],
                      unknown=[p['build'] for p in pairs if p['operation'] == op and p['can'] is None],
                      is_a_routing_operation=op in held if held else None) for op in ops}
    return dict(ok=True, least_margin=m, operations=by_op, pairs=pairs,
                covered=[o for o, v in by_op.items() if v['can']],
                nobody_can=[o for o, v in by_op.items() if not v['can'] and not v['unknown']],
                open_question=[o for o, v in by_op.items() if not v['can'] and v['unknown']],
                basis='MODEL: mech-arm-plan-step-check for each build with the joint figures given for it; choosing which arm '
                      'does what is the orchestrator\'s')
