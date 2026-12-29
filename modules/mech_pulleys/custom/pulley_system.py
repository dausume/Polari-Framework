"""
@module mech_pulleys.custom.pulley_system

Arc mpl (Dustin 2026-12-28: a gang of motors at the base that "acts on a pulley system"; "solve how to put together a
pulley system that adapts and stays a valid solution for each of the samples"). One cord-driven joint of an arm: a drum
at the base, two cords that pull the joint opposite ways, and the pulleys and guides that lead them past the joints
in between. Checked at EVERY sampled pose of the arm.

  route     a MechPulleyRouting row's function lays the cords out from the arm row (one rule: another rule is another
            row). The laid-out system is a MechPulleySystem row: every pulley with the link it is fixed to.
  path      mech_pulleys.custom.cord_path at each pose: the pulleys are placed with the arm (forward kinematics) and
            the taut path found, followed from the arm's middle pose in small steps so wraps never jump a turn.
  arms      d(length)/d(joint angle) of each cord, by small differences: the lever each cord has on each joint.
            On the driven joint it is the working lever; on every other joint it is how much that joint's turning
            pulls cord through (the drum must follow) and how much the cord's tension loads that joint.
  slack     the two cords share one drum: what one takes the other must give. The sum of their length changes is
            what a tensioner must take up; its range over the poses is the travel it needs.
  tension   from the torque weight puts on the driven joint at the pose: the working cord carries it over its
            lever, the other stays at the pretension.
  valid     at a pose: every span found, no pulley left by its cord, wraps and fleet angles inside the limits,
            slack inside the tensioner's travel. A system is valid when it is valid at every pose.
Cord strength and stretch are NOT judged here: capacity comes only from our own tension tests (D-mas-20), so the
largest tension is reported for mech_axis_specs' member check, and stretch waits for a measured stiffness.

@consumers mech_pulleys.mech_pulleys_seed (analyses mech-pulley-route, mech-pulley-check)
"""
import json
import math

import numpy as np

from mech_pulleys.custom import arm_samples as A, cord_path as C

STEP = 0.35          # rad: largest joint step when a path is followed from pose to pose (the end arcs must not jump)
DQ = 1e-4            # rad: the small difference the levers are taken with


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------- laying cords out (MechPulleyRouting rows)

def route_full_turn(arm, driven, K):
    """the 'full turn' rule. Walking from the base to the driven joint, each joint in between is either
      a TWIST (its axis lies along the arm there): both cords pass close to the axis through an eyelet on each side,
        so turning it barely changes their length; or
      a BEND (its axis lies across the arm): each cord goes a whole turn round its own idler on the joint's axis,
        one cord each way round, so bending lengthens one exactly as it shortens the other and neither can leave
        its idler at any angle.
    The driven joint carries a pulley fixed to its far link with both cords fixed to its rim."""
    joints, _links = A.chain(arm)
    names = [j['name'] for j in joints]
    if driven not in names or names.index(driven) == 0:
        return None, 'driven joint %r is not a joint past the first of %s' % (driven, arm['name'])
    k = names.index(driven)
    e, h = K['cord_offset_mm'] / 1e3, K['guide_setback_mm'] / 1e3
    cords = {s: [] for s in (1, -1)}
    side = None                                  # a direction across the arm, to hold the two cords apart
    kinds = []
    for i in range(k):
        j = joints[i]
        axis = _unit(j['axis'])
        run = _unit(joints[i + 1]['origin_m']) if np.linalg.norm(joints[i + 1]['origin_m']) > 1e-9 else axis
        twist = abs(float(axis @ run)) > math.cos(math.radians(K['twist_angle_deg']))
        kinds.append(dict(joint=j['name'], kind='twist' if twist else 'bend'))
        if twist:
            # each eyelet is held apart from its twin along the axis of the pulley its cord runs to on that side, so
            # the cord stays in that pulley's plane however the joint turns; the twist is taken between two points
            nxt = _unit(joints[i + 1]['axis'])
            if abs(float(nxt @ axis)) > 0.9:
                nxt = C.frame(axis)[0]
            if side is None or abs(float(side @ axis)) > 0.9:
                side = nxt
            for s in (1, -1):
                cords[s].append(dict(kind='guide', link=j['parent'], radius_mm=0.0, sense=1.0, turns=0,
                                     center_m=(np.asarray(j['origin_m'], float) - h * axis * np.sign(axis @ run)
                                               + s * e * side).tolist(), axis=axis.tolist(), at=j['name']))
                cords[s].append(dict(kind='guide', link=j['child'], radius_mm=0.0, sense=1.0, turns=0,
                                     center_m=(h * axis * np.sign(axis @ run) + s * e * nxt).tolist(),
                                     axis=axis.tolist(), at=j['name']))
        else:
            side = axis
            for s in (1, -1):
                cords[s].append(dict(kind='idler', link=j['child'], radius_mm=K['idler_radius_mm'], sense=float(s),
                                     turns=int(K['idler_turns']), center_m=(s * e * axis).tolist(), axis=axis.tolist(),
                                     at=j['name']))
    j = joints[k]
    axis = _unit(j['axis'])
    j0 = joints[0]
    a0 = _unit(j0['axis'])
    run0 = _unit(joints[1]['origin_m']) if np.linalg.norm(joints[1]['origin_m']) > 1e-9 else a0
    back = -a0 * np.sign(a0 @ run0) if kinds[0]['kind'] == 'twist' else -run0
    across = C.frame(back)[0]
    first = {s_: cords[s_][0] for s_ in (1, -1)}             # the first thing each cord meets after the drum
    out = []
    for s, name in ((1, 'A'), (-1, 'B')):
        # the drum sits so the cord leaves it straight along the line into the first guide or idler, in the drum's
        # own plane: its rim touches that line, its axis lies across it
        to = np.asarray(first[s]['center_m'], float) if first[s]['link'] == j0['parent'] else np.asarray(
            j0['origin_m'], float)
        lift = np.cross(across, back)
        drum_c = to + back * K['drum_setback_mm'] / 1e3 - s * lift * K['drum_radius_mm'] / 1e3
        out.append(dict(
            name=name, pulls=s,
            drum=dict(link=j0['parent'], radius_mm=K['drum_radius_mm'], sense=float(s), fixed_rad=0.0,
                      center_m=drum_c.tolist(), axis=across.tolist()),
            elements=cords[s],
            terminal=dict(link=j['child'], radius_mm=K['joint_pulley_radius_mm'], sense=float(s), fixed_rad=0.0,
                          center_m=(s * e * axis).tolist(), axis=axis.tolist(), at=j['name'])))
    return dict(cords=out, joints_passed=kinds, driven=driven), None


# ---------------------------------------------------------------- one system at the sampled poses

def _pulleys(cord, frames):
    out = []
    for i, el in enumerate([cord['drum']] + cord['elements'] + [cord['terminal']]):
        R, p = frames[el['link']]
        u, v, n = C.frame(el['axis'])                    # fixed to the link, so a fixed point on the rim turns with it
        out.append(dict(c=p + R @ np.asarray(el['center_m'], float), axis=R @ n, u=R @ u, v=R @ v, n=R @ n,
                        r=el['radius_mm'] / 1e3, sense=el['sense'], fixed=el.get('fixed_rad')))
    return C.ready(out)


def _path(cord, joints, q, prev):
    frames, _w = A.place(joints, q)
    return C.solve(_pulleys(cord, frames), prev)


def _follow(cord, joints, q0, r0, q1):
    """the path at q1, reached from (q0, r0) in steps no joint moves more than STEP in"""
    q0, q1 = np.asarray(q0, float), np.asarray(q1, float)
    n = max(1, int(math.ceil(float(np.max(np.abs(q1 - q0))) / STEP)))
    r = r0
    for i in range(1, n + 1):
        r = _path(cord, joints, q0 + (q1 - q0) * i / n, r)
    return r


def _wraps(cord, r):
    els = [cord['drum']] + cord['elements'] + [cord['terminal']]
    return [p['wrap_rad'] + 2 * math.pi * el.get('turns', 0) for el, p in zip(els, r['pulleys'])]


def check(manager, system, S):
    """one MechPulleySystem (a dict) at the poses of S (arm_samples.samples) -> the verdict, pose by pose in summary"""
    joints = S['joints']
    names = [j['name'] for j in joints]
    cords = A._j(system['cords_json'])
    lim, ten = A._j(system['limits_json']), A._j(system['tensioner_json'])
    jd = names.index(system['driven_joint'])
    mid = [(j['lower_rad'] + j['upper_rad']) / 2 for j in joints]
    ref = [_path(c, joints, mid, None) for c in cords]
    if not all(r['ok'] for r in ref):
        return dict(ok=False, refusal='no taut path at the middle pose: the layout itself does not close')
    r_drum = cords[0]['drum']['radius_mm'] / 1e3
    T0 = ten.get('pretension_n') or 0.0
    rows, bad = [], {}
    stat = [dict(cord=c['name'], pulleys=[dict(kind=e.get('kind', 'drum' if i == 0 else 'joint pulley'), at=e.get('at'),
                                               link=e['link'], wrap_min=math.inf, wrap_max=-math.inf, fleet_max=0.0)
                                          for i, e in enumerate([c['drum']] + c['elements'] + [c['terminal']])])
            for c in cords]
    for q, tq in zip(S['poses'], S['torques']):
        res, arms, why = [], [], []
        for ci, c in enumerate(cords):
            r = _follow(c, joints, mid, ref[ci], q)
            res.append(r)
            g = []
            for i in range(len(joints)):
                qp, qm = list(q), list(q)
                qp[i] += DQ
                qm[i] -= DQ
                g.append((_path(c, joints, qp, r)['length_m'] - _path(c, joints, qm, r)['length_m']) / (2 * DQ))
            arms.append(g)
            if not r['ok']:
                why.append('no taut span')
            w = _wraps(c, r)
            for st, p, wi, el in zip(stat[ci]['pulleys'], r['pulleys'], w, [c['drum']] + c['elements'] + [c['terminal']]):
                st['wrap_min'], st['wrap_max'] = min(st['wrap_min'], wi), max(st['wrap_max'], wi)
                st['fleet_max'] = max(st['fleet_max'], p['fleet_rad'])
                if el.get('kind') == 'idler':
                    if wi < lim['wrap_min_rad']:
                        why.append('cord leaves an idler')
                    if wi > lim['wrap_max_rad']:
                        why.append('wrap over the limit')
                if el['radius_mm'] > 0 and p['fleet_rad'] > lim['fleet_max_rad']:
                    why.append('fleet angle over the limit')
        dL = [r['length_m'] - r0['length_m'] for r, r0 in zip(res, ref)]
        slack = dL[0] + dL[1]
        if ten.get('travel_mm') is not None and abs(slack) * 1e3 > ten['travel_mm'] / 2:
            why.append('slack beyond the tensioner travel')
        need = -tq[jd]                                   # what the cords must put on the driven joint to hold it
        lever = [-arms[0][jd], -arms[1][jd]]             # torque on the driven joint per newton in each cord
        work = 0 if need * lever[0] > 0 else 1
        T = [T0, T0]
        if abs(lever[work]) > 1e-9:
            T[work] = max(T0, (need - T0 * lever[1 - work]) / lever[work])
        else:
            why.append('no lever on the driven joint')
        coupling = [-(T[0] * arms[0][i] + T[1] * arms[1][i]) for i in range(len(joints))]
        rows.append(dict(slack_m=slack, drum_turn_rad=(dL[0] - dL[1]) / (2 * r_drum), T=T, lever=lever, coupling=coupling,
                         drum_torque_nm=(T[0] - T[1]) * r_drum * cords[0]['drum']['sense'], valid=not why))
        for w in set(why):
            bad[w] = bad.get(w, 0) + 1
    slack = [r['slack_m'] for r in rows]
    turn = [r['drum_turn_rad'] for r in rows]
    for s in stat:
        for p in s['pulleys']:
            p.update(wrap_min_deg=round(math.degrees(p.pop('wrap_min')), 1), wrap_max_deg=round(math.degrees(p.pop('wrap_max')), 1),
                     fleet_max_deg=round(math.degrees(p.pop('fleet_max')), 2))
    n_ok = sum(1 for r in rows if r['valid'])
    return dict(
        ok=True, status='valid' if n_ok == len(rows) else 'not-valid', poses=len(rows), poses_valid=n_ok,
        not_valid_because=bad, driven_joint=system['driven_joint'],
        slack_mm=dict(min=1e3 * min(slack), max=1e3 * max(slack), tensioner_travel_needed=1e3 * (max(slack) - min(slack))),
        drum=dict(turn_min_rad=min(turn), turn_max_rad=max(turn), turns=(max(turn) - min(turn)) / (2 * math.pi),
                  torque_max_nm=max(abs(r['drum_torque_nm']) for r in rows), radius_mm=r_drum * 1e3),
        lever_mm=dict(min=1e3 * min(min(abs(x) for x in r['lever']) for r in rows),
                      max=1e3 * max(max(abs(x) for x in r['lever']) for r in rows)),
        tension_n=dict(max=max(max(r['T']) for r in rows), pretension=T0,
                       capacity='not judged here: cord capacity comes only from our own tension tests (mas-member-check)'),
        load_on_other_joints_nm=[dict(joint=n, worst=max(abs(r['coupling'][i]) for r in rows))
                                 for i, n in enumerate(names) if i != jd],
        cords=stat,
        basis='MODEL: taut cords of no thickness over round pulleys, statics, weight only; payload %s kg'
              % S['payload_kg'])


# ---------------------------------------------------------------- the analysis

def routing(manager, name=''):
    if name:
        r = A.row(manager, 'MechPulleyRouting', name)
    else:
        r = next((x for x in A.rows(manager, 'MechPulleyRouting') if x.get('is_default')), None)
    if r is None or r.get('status') != 'built':
        return None, 'no built MechPulleyRouting %r' % name
    return r, None


def pulley_route(manager=None, arm='', driven_joint='', routing_name='', knobs='', sampling='', payload_kg='',
                 save_as='', **_):
    """analysis mech-pulley-route: lay a cord drive out for one joint and check it at every sampled pose"""
    arm = arm or 'mecharm-openarm-v2'
    R, why = routing(manager, routing_name or '')
    if why:
        return dict(ok=False, refusal=why)
    if not driven_joint:
        return dict(ok=False, refusal='name the joint the cords drive (driven_joint)')
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None:
        return dict(ok=False, refusal='no MechArmDefinition %r' % arm)
    K = {k: v['default'] for k, v in A._j(R['parameters_json']).items()}
    extra = A._j(knobs) if knobs else {}
    unknown = sorted(set(extra) - set(K))
    if unknown:
        return dict(ok=False, refusal='%s is not a knob of %s (%s)' % (unknown, R['name'], sorted(K)))
    K.update(extra)
    lay, why = A.call(R['route_ref'])(row, driven_joint, K)
    if why:
        return dict(ok=False, refusal=why)
    pay = float(payload_kg) if payload_kg not in ('', None) else None
    S, why = A.samples(manager, arm, sampling or '', pay)
    if why:
        return dict(ok=False, refusal=why)
    system = dict(name=save_as or 'mps-%s-%s' % (arm, driven_joint), arm_ref=arm, driven_joint=driven_joint,
                  display_name='Cord drive of %s of %s' % (driven_joint, arm),
                  description='Laid out by %s: %s' % (R['name'], R['label']), routing_ref=R['name'],
                  knobs_json=json.dumps(K), cords_json=json.dumps(lay['cords']), limits_json=R['limits_json'],
                  tensioner_json=R['tensioner_json'],
                  sample_set_ref='%s/%s/%s' % (arm, S['sampling']['name'],
                                               'no-load' if not S['payload_kg'] else '%gkg' % S['payload_kg']))
    res = check(manager, system, S)
    if not res.get('ok'):
        return dict(res, joints_passed=lay['joints_passed'], routing=R['name'])
    system.update(status=res['status'], check_json=json.dumps(res), drive_json='{}', is_prior=False,
                  provenance_id='mpl-1', notes='MODEL. Left out: ' + '; '.join(A._j(R['not_modelled_json'])))
    out = dict(res, system=system['name'], arm=arm, routing=R['name'], knobs=K, joints_passed=lay['joints_passed'],
               limits=A._j(R['limits_json']), tensioner=A._j(R['tensioner_json']), layout=lay['cords'],
               not_modelled=A._j(R['not_modelled_json']))
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        from mech_pulleys.objects.pulley.MechPulleySystem import MechPulleySystem
        r = next((x for x in manager.objectTables.get('MechPulleySystem', {}).values() if x.name == save_as), None)
        if r is None:
            MechPulleySystem(manager=manager, **system)
            out['written'] = 'created'
        else:
            for k, v in system.items():
                setattr(r, k, v)
            out['written'] = 'updated'
    return out
