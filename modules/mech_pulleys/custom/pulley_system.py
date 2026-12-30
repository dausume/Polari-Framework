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
  slack     the two cords share one shaft: what one takes the other must give. The sum of their length changes is
            what a tensioner must take up; its range over the poses is the travel it needs, and the tensioner
            rests in the middle of that range.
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

def _runs(joints):
    """the way the arm runs at each joint (unit, in the joint's parent frame): toward the next joint, or where the
    next joint sits on this one, the way it ran before"""
    out, last = [], None
    for i, j in enumerate(joints):
        for o in ([joints[i + 1]['origin_m']] if i + 1 < len(joints) else []) + [j['origin_m']]:
            if np.linalg.norm(o) > 1e-9:
                last = _unit(o)
                break
        out.append(last if last is not None else _unit(j['axis']))
    return out


def joint_kinds(arm, K):
    """[{joint, kind 'twist' | 'bend'}]: a twist's axis lies along the arm there, a bend's across it"""
    joints, _links = A.chain(arm)
    lim = math.cos(math.radians(K['twist_angle_deg']))
    return [dict(joint=j['name'], kind='twist' if abs(float(_unit(j['axis']) @ r)) > lim else 'bend')
            for j, r in zip(joints, _runs(joints))]


def _disc(K, **kw):
    return dict(kw, width_mm=K['pulley_width_mm'] if kw.get('radius_mm') else 0.0)


def _pass(arm, driven, K, want, upto=None):
    """the cords from the base up to the driven joint: eyelets through every twist passed, a whole turn round an
    idler at every bend passed. -> (joints, k, cords {+1: [...], -1: [...]}, kinds passed) or a refusal string"""
    joints, _links = A.chain(arm)
    if any(abs(x) > 1e-9 for j in joints for x in j.get('rpy_rad', [0, 0, 0])):
        return 'the routing rules read joint axes in the parent link frame: %s has turned joint frames' % arm['name']
    names = [j['name'] for j in joints]
    if upto is None and (driven not in names or names.index(driven) == 0):
        return 'driven joint %r is not a joint past the first of %s' % (driven, arm['name'])
    k = names.index(driven) if upto is None else upto          # upto: pass that many joints, drive none
    kinds = joint_kinds(arm, K)
    if upto is None and kinds[k]['kind'] != want:
        return '%s is a %s joint: this rule drives a %s' % (driven, kinds[k]['kind'], want)
    e, h, lane = K['cord_offset_mm'] / 1e3, K['guide_setback_mm'] / 1e3, K['lane_offset_mm'] / 1e3
    runs = _runs(joints)
    cords = {s: [] for s in (1, -1)}
    side = None                                  # a direction across the arm, to hold the two cords apart
    for i in range(k):
        j, axis, run = joints[i], _unit(joints[i]['axis']), runs[i]
        if kinds[i]['kind'] == 'twist':
            # each eyelet is held apart from its twin along the axis of the pulley its cord runs to on that side, so
            # the cord stays in that pulley's plane however the joint turns; the twist is taken between two points
            nxt = _unit(joints[i + 1]['axis']) if i + 1 < len(joints) else C.frame(axis)[0]
            if abs(float(nxt @ axis)) > 0.9:
                nxt = C.frame(axis)[0]
            if side is None or abs(float(side @ axis)) > 0.9:
                side = nxt
            for s in (1, -1):
                cords[s].append(_disc(K, kind='guide', link=j['parent'], radius_mm=0.0, sense=1.0, turns=0,
                                      center_m=(np.asarray(j['origin_m'], float) - h * axis * np.sign(axis @ run)
                                                + (lane + s * e) * side).tolist(), axis=axis.tolist(), at=j['name']))
                cords[s].append(_disc(K, kind='guide', link=j['child'], radius_mm=0.0, sense=1.0, turns=0,
                                      center_m=(h * axis * np.sign(axis @ run) + (lane + s * e) * nxt).tolist(),
                                      axis=axis.tolist(), at=j['name']))
        else:
            side = axis
            for s in (1, -1):
                cords[s].append(_disc(K, kind='idler', link=j['child'], radius_mm=K['idler_radius_mm'], sense=float(s),
                                      turns=int(K['idler_turns']), center_m=((lane + s * e) * axis).tolist(),
                                      axis=axis.tolist(), at=j['name']))
    return joints, k, cords, kinds


def _drums(joints, kinds, cords, K):
    """the two drums on the base, on ONE shaft: each stands in line with the first eyelet of its cord, set back from
    it, so the shaft lies along the line the two eyelets are held apart on and each cord runs to its eyelet in its
    own drum's plane (one cord from the top of its drum, the other from the bottom, so one winds on as the other
    pays out). If the first thing the cords meet is not on the base, each drum's rim touches the line into it."""
    j0 = joints[0]
    a0 = _unit(j0['axis'])
    run0 = _runs(joints)[0]
    back = -a0 * np.sign(a0 @ run0) if kinds[0]['kind'] == 'twist' else -run0
    first = {s: cords[s][0] for s in (1, -1)}
    apart = np.asarray(first[1]['center_m'], float) - np.asarray(first[-1]['center_m'], float)
    apart = apart - float(apart @ back) * back
    shaft = all(first[s]['link'] == j0['parent'] for s in (1, -1)) and np.linalg.norm(apart) > 1e-9
    across = _unit(apart) if shaft else C.frame(back)[0]
    lift = np.cross(across, back)
    out = {}
    for s in (1, -1):
        if shaft:
            c = np.asarray(first[s]['center_m'], float) + back * K['drum_setback_mm'] / 1e3
        else:
            c = np.asarray(j0['origin_m'], float) + back * K['drum_setback_mm'] / 1e3 - s * lift * K['drum_radius_mm'] / 1e3
        out[s] = _disc(K, kind='drum', link=j0['parent'], radius_mm=K['drum_radius_mm'], sense=float(s), fixed_rad=0.0,
                       center_m=c.tolist(), axis=across.tolist(), at='base', one_shaft=bool(shaft))
    return out


def route_full_turn(arm, driven, K):
    """the 'full turn' rule for a driven BEND: eyelets through every twist passed, a whole turn round an idler at
    every bend passed (one cord each way round, so bending lengthens one exactly as it shortens the other and
    neither can leave its idler); the driven joint carries a pulley on its axis, fixed to its far link, with both
    cords fixed to its rim."""
    got = _pass(arm, driven, K, 'bend')
    if isinstance(got, str):
        return None, got
    joints, k, cords, kinds = got
    j, axis = joints[k], _unit(joints[k]['axis'])
    e, lane = K['cord_offset_mm'] / 1e3, K['lane_offset_mm'] / 1e3
    drums = _drums(joints, kinds, cords, K)
    out = [dict(name=name, pulls=s, drum=drums[s], elements=cords[s],
                terminal=_disc(K, kind='joint pulley', link=j['child'], radius_mm=K['joint_pulley_radius_mm'],
                               sense=float(s), fixed_rad=0.0, center_m=((lane + s * e) * axis).tolist(),
                               axis=axis.tolist(), at=j['name']))
           for s, name in ((1, 'A'), (-1, 'B'))]
    return dict(cords=out, joints_passed=kinds[:k], driven=driven, driven_kind='bend'), None


def route_quarter_turn_twist(arm, driven, K):
    """a driven TWIST: its pulley's axis lies along the arm, so each cord, arriving along the arm, is turned a quarter
    turn by a redirect idler on the near link and runs onto the pulley's rim across the arm, one cord each way
    round. The redirect idler stands in the plane that touches the pulley's rim, so the cord meets the pulley in the
    pulley's own plane; an eyelet before it sits where that plane crosses the plane of the last bend idler, so the
    cord leaves that idler in its plane too. Up to the driven joint the cords pass as in the full-turn rule."""
    got = _pass(arm, driven, K, 'twist')
    if isinstance(got, str):
        return None, got
    joints, k, cords, kinds = got
    j, a = joints[k], _unit(joints[k]['axis'])
    e, h, lane = K['cord_offset_mm'] / 1e3, K['guide_setback_mm'] / 1e3, K['lane_offset_mm'] / 1e3
    R, ri, d = K['joint_pulley_radius_mm'] / 1e3, K['redirect_radius_mm'] / 1e3, K['redirect_distance_mm'] / 1e3
    O = np.asarray(j['origin_m'], float)
    sgn = float(np.sign(a @ _runs(joints)[k])) or 1.0
    u = a * sgn                                              # along the arm, away from the base
    prev = joints[k - 1]
    n = _unit(prev['axis']) if kinds[k - 1]['kind'] == 'bend' else C.frame(a)[0]
    n = n - float(n @ a) * a
    n = _unit(n) if np.linalg.norm(n) > 1e-6 else C.frame(a)[0]
    m = np.cross(a, n)
    drums_in = {}
    out = []
    for s, name in ((1, 'A'), (-1, 'B')):
        off = lane + s * e
        y0 = -s * (d + ri)                                   # where the cord comes up, along the rim's tangent
        H, want = math.hypot(R, y0), off - float(n @ O)
        if abs(want) > H:
            return None, 'the lane offset %.1f mm is outside what a %.0f mm pulley can be reached at' % (off * 1e3, R * 1e3)
        phi = -math.atan2(y0, R) + math.acos(want / H)
        ex = math.cos(phi) * n + math.sin(phi) * m           # from the axis out to where the cord meets the rim
        t = np.cross(a, ex)
        base = O + R * ex + off * a
        cords[s].append(_disc(K, kind='guide', link=j['parent'], radius_mm=0.0, sense=1.0, turns=0,
                              center_m=(base + y0 * t - (ri + h) * u).tolist(), axis=a.tolist(), at=j['name']))
        cords[s].append(_disc(K, kind='idler', role='redirect', link=j['parent'], radius_mm=K['redirect_radius_mm'],
                              sense=-s * sgn, turns=0, center_m=(base - s * d * t - ri * u).tolist(),
                              axis=ex.tolist(), at=j['name']))
        drums_in[s] = None
    drums = _drums(joints, kinds, cords, K)
    for s, name in ((1, 'A'), (-1, 'B')):
        out.append(dict(name=name, pulls=s, drum=drums[s], elements=cords[s],
                        terminal=_disc(K, kind='joint pulley', link=j['child'], radius_mm=K['joint_pulley_radius_mm'],
                                       sense=float(s), fixed_rad=0.0, center_m=((lane + s * e) * a).tolist(),
                                       axis=a.tolist(), at=j['name'])))
    return dict(cords=out, joints_passed=kinds[:k], driven=driven, driven_kind='twist'), None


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
    stat = [dict(cord=c['name'], pulleys=[dict(kind=e.get('role') or e.get('kind', 'drum' if i == 0 else 'joint pulley'), at=e.get('at'),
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
        need = -tq[jd]                                   # what the cords must put on the driven joint to hold it
        lever = [-arms[0][jd], -arms[1][jd]]             # torque on the driven joint per newton in each cord
        work = 0 if need * lever[0] > 0 else 1
        T = [T0, T0]
        if abs(lever[work]) > 1e-9:
            T[work] = max(T0, (need - T0 * lever[1 - work]) / lever[work])
        else:
            why.append('no lever on the driven joint')
        coupling = [-(T[0] * arms[0][i] + T[1] * arms[1][i]) for i in range(len(joints))]
        # what one newton metre on the driven joint, carried by one cord, puts on each other joint
        per = [max(abs(arms[c][i] / lever[c]) if abs(lever[c]) > 1e-9 else 0.0 for c in (0, 1))
               for i in range(len(joints))]
        rows.append(dict(arm_diff=per, slack_m=slack, drum_turn_rad=(dL[0] - dL[1]) / (2 * r_drum), T=T, lever=lever, coupling=coupling,
                         drum_torque_nm=(T[0] - T[1]) * r_drum * cords[0]['drum']['sense'], valid=not why))
        for w in set(why):
            bad[w] = bad.get(w, 0) + 1
    slack = [r['slack_m'] for r in rows]
    if ten.get('travel_mm') is not None:
        # the tensioner rests where the layout puts it: in the middle of the slack it has to take up over the poses
        mid_slack = (max(slack) + min(slack)) / 2
        for r in rows:
            if abs(r['slack_m'] - mid_slack) * 1e3 > ten['travel_mm'] / 2 + 1e-9:
                r['valid'] = False
                bad['slack beyond the tensioner travel'] = bad.get('slack beyond the tensioner travel', 0) + 1
    turn = [r['drum_turn_rad'] for r in rows]
    for s in stat:
        for p in (s['pulleys'][0], s['pulleys'][-1]):
            # the cord is fixed to the rim of a drum and of the joint pulley: where is the layout's to choose, so the
            # anchor is put where the least cord left on the rim over all poses is the least wrap allowed
            shift = lim['wrap_min_rad'] - p['wrap_min']
            p['wrap_min'], p['wrap_max'], p['anchored'] = p['wrap_min'] + shift, p['wrap_max'] + shift, True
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
        load_on_other_joints_nm=[dict(joint=n, worst=max(abs(r['coupling'][i]) for r in rows),
                                      worst_per_nm=max(abs(r['arm_diff'][i]) for r in rows))
                                 for i, n in enumerate(names) if i != jd],
        cords=stat,
        samples_from=S.get('origin'),
        basis='MODEL: taut cords of no thickness over round pulleys, statics, weight only; payload %s kg; pose '
              'torques from: %s' % (S['payload_kg'], S.get('origin')))


# ---------------------------------------------------------------- the analysis

def routing(manager, name='', arm=None, driven=''):
    """the named routing row, or the built default row that drives this joint's kind (twist or bend)"""
    if name:
        r = A.row(manager, 'MechPulleyRouting', name)
        return (r, None) if r is not None and r.get('status') == 'built' else (None, 'no built MechPulleyRouting %r' % name)
    built = [x for x in A.rows(manager, 'MechPulleyRouting') if x.get('status') == 'built']
    for r in sorted(built, key=lambda x: not x.get('is_default')):
        K = {k: v['default'] for k, v in A._j(r['parameters_json']).items()}
        kind = next((x['kind'] for x in joint_kinds(arm, K) if x['joint'] == driven), None) if arm else None
        if kind is None or r.get('driven_kind') in ('', None, kind):
            return r, None
    return None, 'no built MechPulleyRouting drives %r' % driven


def pulley_route(manager=None, arm='', driven_joint='', routing_name='', knobs='', sampling='', payload_kg='',
                 save_as='', sample_set='', **_):
    """analysis mech-pulley-route: lay a cord drive out for one joint and check it at every sampled pose"""
    arm = arm or 'mecharm-openarm-v2'
    if not driven_joint:
        return dict(ok=False, refusal='name the joint the cords drive (driven_joint)')
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None:
        return dict(ok=False, refusal='no MechArmDefinition %r' % arm)
    R, why = routing(manager, routing_name or '', row, driven_joint)
    if why:
        return dict(ok=False, refusal=why)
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
    S, why = A.samples(manager, arm, sampling or '', pay, sample_set=sample_set or '')
    if why:
        return dict(ok=False, refusal=why)
    system = dict(name=save_as or 'mps-%s-%s' % (arm, driven_joint), arm_ref=arm, driven_joint=driven_joint,
                  display_name='Cord drive of %s of %s' % (driven_joint, arm),
                  description='Laid out by %s: %s' % (R['name'], R['label']), routing_ref=R['name'],
                  knobs_json=json.dumps(K), cords_json=json.dumps(lay['cords']), limits_json=R['limits_json'],
                  tensioner_json=R['tensioner_json'],
                  sample_set_ref=sample_set or '%s/%s/%s' % (
                      arm, S['sampling']['name'], 'no-load' if not S['payload_kg'] else '%gkg' % S['payload_kg']))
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


# ---------------------------------------------------------------- do several drives fit beside each other

def fit(named_layouts, clearance_mm=1.0):
    """named_layouts: [(system name, cords list)]. Every pair of round parts and eyelets fixed to the SAME link, from
    different cords, is checked: two discs on one axis need their widths apart along it (or their rims apart across
    it); any other pair is held to the cautious rule that the balls round them do not meet. -> (clashes, pairs)"""
    parts = []
    for name, cords in named_layouts:
        for c in cords:
            for el in [c['drum']] + c['elements'] + [c['terminal']]:
                _u, _v, n = C.frame(el['axis'])
                parts.append(dict(system=name, cord=c['name'], kind=el.get('role') or el.get('kind'), at=el.get('at'),
                                  link=el['link'], c=np.asarray(el['center_m'], float), n=n, r=el['radius_mm'] / 1e3,
                                  w=el.get('width_mm', 0.0) / 1e3))
    gap, clashes, pairs = clearance_mm / 1e3, [], 0
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            if a['link'] != b['link'] or (a['system'], a['cord']) == (b['system'], b['cord']):
                continue
            pairs += 1
            dv = b['c'] - a['c']
            along = abs(float(dv @ a['n']))
            across = float(np.linalg.norm(dv - float(dv @ a['n']) * a['n']))
            if abs(float(a['n'] @ b['n'])) > 0.999 and a['r'] > 0 and b['r'] > 0:
                short = min((a['w'] + b['w']) / 2 + gap - along, a['r'] + b['r'] + gap - across)
                rule = 'two discs on parallel axes'
            else:
                ra, rb = (math.hypot(x['r'], x['w'] / 2) for x in (a, b))
                short = ra + rb + gap - float(np.linalg.norm(dv))
                rule = 'balls round the two parts (cautious)'
            if short > 1e-9:
                clashes.append(dict(a='%s/%s %s at %s' % (a['system'], a['cord'], a['kind'], a['at']),
                                    b='%s/%s %s at %s' % (b['system'], b['cord'], b['kind'], b['at']),
                                    link=a['link'], short_by_mm=round(short * 1e3, 2), rule=rule))
    return clashes, pairs


def pulley_fit(manager=None, systems='', clearance_mm='', **_):
    """analysis mech-pulley-fit"""
    names = [x.strip() for x in (systems or '').split(',') if x.strip()]
    if len(names) < 1:
        return dict(ok=False, refusal='name the MechPulleySystem rows to check together (systems)')
    rows = {r['name']: r for r in A.rows(manager, 'MechPulleySystem')}
    missing = [n for n in names if n not in rows]
    if missing:
        return dict(ok=False, refusal='no MechPulleySystem %s' % missing)
    if len({rows[n]['arm_ref'] for n in names}) > 1:
        return dict(ok=False, refusal='the systems are on different arms')
    gap = float(clearance_mm) if clearance_mm not in ('', None) else 1.0
    clashes, pairs = fit([(n, A._j(rows[n]['cords_json'])) for n in names], gap)
    return dict(ok=True, status='fit' if not clashes else 'clash', systems=names, pairs_checked=pairs,
                clearance_mm=gap, clashes=clashes,
                not_checked=['pulleys fixed to different links (they move against each other)',
                             'cords crossing cords or links', 'the arm\'s own parts: only the cord drives are known here'])


# ---------------------------------------------------------------- searching the sizes

def pulley_search(manager=None, arm='', driven_joint='', routing_name='', candidates='', knobs='', joint_peak_nm='',
                  drum_turns_max='', sampling='', payload_kg='', sample_set='', **_):
    """analysis mech-pulley-search"""
    import itertools
    arm = arm or 'mecharm-openarm-v2'
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None or not driven_joint:
        return dict(ok=False, refusal='name an arm row and the joint the cords drive')
    R, why = routing(manager, routing_name or '', row, driven_joint)
    if why:
        return dict(ok=False, refusal=why)
    srch = A._j(R['search_json'])
    cand = A._j(candidates) if candidates else srch.get('candidates') or {}
    K0 = {k: v['default'] for k, v in A._j(R['parameters_json']).items()}
    fixed = A._j(knobs) if knobs else {}
    unknown = sorted((set(cand) | set(fixed)) - set(K0))
    if unknown or not cand:
        return dict(ok=False, refusal='%s: not knobs of %s, or nothing to try' % (unknown, R['name']))
    K0.update(fixed)
    pay = float(payload_kg) if payload_kg not in ('', None) else None
    Sfew, why = A.samples(manager, arm, sampling or '', pay, knobs=srch.get('screen'))
    Sall, why2 = A.samples(manager, arm, sampling or '', pay, sample_set=sample_set or '')
    if why or why2:
        return dict(ok=False, refusal=why or why2)
    peak = float(joint_peak_nm) if joint_peak_nm not in ('', None) else None
    tmax = float(drum_turns_max) if drum_turns_max not in ('', None) else None
    keys = sorted(cand)
    tried = []
    for combo in itertools.product(*(cand[k] for k in keys)):
        K = dict(K0, **dict(zip(keys, combo)))
        lay, why = A.call(R['route_ref'])(row, driven_joint, K)
        one = dict(knobs=dict(zip(keys, combo)))
        if why:
            tried.append(dict(one, status='refused', why=why))
            continue
        system = dict(driven_joint=driven_joint, cords_json=json.dumps(lay['cords']), limits_json=R['limits_json'],
                      tensioner_json=R['tensioner_json'])
        res = check(manager, system, Sfew)
        stage = 'screen'
        if res.get('ok') and res['status'] == 'valid':
            res, stage = check(manager, system, Sall), 'all poses'
        if not res.get('ok'):
            tried.append(dict(one, status='refused', why=res.get('refusal')))
            continue
        lever = res['lever_mm']['min'] / 1e3
        share = max([x['worst_per_nm'] for x in res['load_on_other_joints_nm']] or [0.0])
        one.update(status=res['status'], checked_at=stage, poses=res['poses'], poses_valid=res['poses_valid'],
                   not_valid_because=res['not_valid_because'], drum_turns=res['drum']['turns'],
                   tensioner_travel_mm=res['slack_mm']['tensioner_travel_needed'], lever_mm=lever * 1e3,
                   drum_turns_per_joint_turn=lever * 1e3 / res['drum']['radius_mm'],
                   load_share_on_passed_joints=share,
                   load_on_passed_joints=[dict(joint=x['joint'], per_nm=x['worst_per_nm'])
                                          for x in res['load_on_other_joints_nm'] if x['worst_per_nm'] > 1e-3],
                   tension_at_peak_n=None if peak is None or lever <= 0 else res['tension_n']['pretension'] + peak / lever)
        one['inside_drum_turns'] = None if tmax is None else bool(one['drum_turns'] <= tmax)
        tried.append(one)
    rank = srch.get('rank') or []
    good = [t for t in tried if t['status'] == 'valid' and t.get('checked_at') == 'all poses'
            and t.get('inside_drum_turns') is not False]
    good.sort(key=lambda t: tuple(t.get(r) if t.get(r) is not None else 0.0 for r in rank))
    return dict(ok=True, arm=arm, driven_joint=driven_joint, routing=R['name'], fixed_knobs=fixed, tried=len(tried),
                valid=len(good), ranked_by=rank, best=good[0] if good else None, ranked=good,
                not_valid=[t for t in tried if t not in good], joint_peak_nm=peak, drum_turns_max=tmax,
                basis='MODEL: every combination of the candidate sizes; statics, weight only; tension at the peak '
                      '= pretension + peak torque / lever')
