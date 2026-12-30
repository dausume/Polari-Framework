"""
@module mech_pulleys.custom.wire_feed

Arc mpl: one wire led from the gantry along an arm to its end. The line is laid out by a MechPulleyRouting row (rule
route_feed_through below), followed over the sampled poses with the same taut-path solver the cord drives use, and
judged: does it stay on its idlers, how much its length in the arm changes (the gantry side takes that up and gives
it back as the arm moves, on top of what is fed out to be used), and is every bend wide enough for the wire.
"""
import json
import math

import numpy as np

from mech_pulleys.custom import arm_samples as A, cord_path as C, pulley_system as PS


_FIGURES = ('resistivity_ohm_m', 'density_kg_m3', 'min_bend_radius_per_diameter', 'working_pull_n_per_mm2',
            'max_twist_rad_per_m', 'friction_on_guide')


def wire_row(manager, name):
    """a MechWireKind row with its figures as numbers (a kept row may hand them back as text) or None"""
    W = A.row(manager, 'MechWireKind', name)
    if W is None:
        return None
    for k in _FIGURES:
        W[k] = None if W.get(k) in ('', None) else float(W[k])
    return W


def route_feed_through(arm, past_joint, K):
    """the 'feed through' rule: ONE line from a guide on the gantry behind the first joint, through an eyelet pair at
    every twist it passes and a whole turn round an idler at every bend, to a guide just past the last joint passed
    (past_joint; default the last joint of the arm, where the guide is the arm row's tip)."""
    joints, _links = A.chain(arm)
    names = [j['name'] for j in joints]
    past_joint = past_joint or names[-1]
    if past_joint not in names:
        return None, 'no joint %r in %s' % (past_joint, arm['name'])
    k = names.index(past_joint) + 1
    got = PS._pass(arm, None, K, None, upto=k)
    if isinstance(got, str):
        return None, got
    joints, k, cords, kinds = got
    els = cords[1]
    j0, a0 = joints[0], PS._unit(joints[0]['axis'])
    run0 = PS._runs(joints)[0]
    back = -a0 * np.sign(a0 @ run0) if kinds[0]['kind'] == 'twist' else -run0
    first = np.asarray(els[0]['center_m'], float) if els and els[0]['link'] == j0['parent'] else np.asarray(j0['origin_m'], float)
    start = dict(kind='gantry guide', link=j0['parent'], radius_mm=0.0, sense=1.0, fixed_rad=0.0, width_mm=0.0,
                 center_m=(first + back * K['feed_setback_mm'] / 1e3).tolist(), axis=a0.tolist(), at='gantry')
    last = joints[k - 1]
    if k == len(joints):
        tip = A._j(arm['tip_json'])
        if tip.get('link') != last['child'] or tip.get('at_m') is None:
            return None, '%s states no tip on its last link: nowhere to end the line' % arm['name']
        at = np.asarray(tip['at_m'], float)
    else:
        at = PS._unit(joints[k]['origin_m']) * K['guide_setback_mm'] / 1e3 if np.linalg.norm(joints[k]['origin_m']) > 1e-9 \
            else PS._runs(joints)[k - 1] * K['guide_setback_mm'] / 1e3
    end = dict(kind='end guide', link=last['child'], radius_mm=0.0, sense=1.0, fixed_rad=0.0, width_mm=0.0,
               center_m=at.tolist(), axis=PS._unit(last['axis']).tolist(), at='past %s' % last['name'])
    return dict(line=dict(name='feed', drum=start, elements=els, terminal=end), joints_passed=kinds[:k],
                past_joint=past_joint), None


def check(line, S, lim, wire=None, diameter_mm=None, passed=None):
    """the line at every pose of S"""
    joints = S['joints']
    mid = [(j['lower_rad'] + j['upper_rad']) / 2 for j in joints]
    ref = PS._path(line, joints, mid, None)
    if not ref['ok']:
        return dict(ok=False, refusal='no taut path at the middle pose: the line as laid out does not close')
    els = [line['drum']] + line['elements'] + [line['terminal']]
    stat = [dict(kind=e['kind'], at=e.get('at'), link=e['link'], radius_mm=e['radius_mm'], wrap_min=math.inf,
                 wrap_max=-math.inf, fleet_max=0.0) for e in els]
    lengths, bad, n_ok, turning, twists = [], {}, 0, [], []
    runs = PS._runs(joints)
    twist_sign = [float(np.sign(PS._unit(j['axis']) @ run)) if k.get('kind') == 'twist' else 0.0
                  for j, run, k in zip(joints, runs, passed or [])]
    for q in S['poses']:
        r = PS._follow(line, joints, mid, ref, q)
        why = [] if r['ok'] else ['no taut span']
        # where the wire turns a corner at a point guide it slides on a lip: the angle it turns there, summed
        Ps = PS._pulleys(line, A.place(joints, q)[0])
        out_pt = [C._pt(P, a) if a is not None else None for P, a in zip(Ps, r['leave'])]
        in_pt = [C._pt(P, a) if a is not None else None for P, a in zip(Ps, r['meet'])]
        turn = 0.0
        for i in range(1, len(Ps) - 1):
            if els[i]['radius_mm'] > 0:
                continue
            a, b = in_pt[i] - out_pt[i - 1], in_pt[i + 1] - out_pt[i]
            la, lb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
            if la > 1e-12 and lb > 1e-12:
                turn += math.acos(max(-1.0, min(1.0, float(a @ b) / la / lb)))
        turning.append(turn)
        twists.append(sum(s * qi for s, qi in zip(twist_sign, q)))
        for st, p, w, el in zip(stat, r['pulleys'], PS._wraps(line, r), els):
            st['wrap_min'], st['wrap_max'] = min(st['wrap_min'], w), max(st['wrap_max'], w)
            st['fleet_max'] = max(st['fleet_max'], p['fleet_rad'])
            if el['kind'] == 'idler':
                if w < lim['wrap_min_rad']:
                    why.append('wire leaves an idler')
                if w > lim['wrap_max_rad']:
                    why.append('wrap over the limit')
                if p['fleet_rad'] > lim['fleet_max_rad']:
                    why.append('fleet angle over the limit')
        lengths.append(r['length_m'])
        n_ok += not why
        for w in set(why):
            bad[w] = bad.get(w, 0) + 1
    for st in stat:
        idler = st['kind'] == 'idler'
        st.update(wrap_min_deg=round(math.degrees(st.pop('wrap_min')), 1) if idler else None,
                  wrap_max_deg=round(math.degrees(st.pop('wrap_max')), 1) if idler else None,
                  fleet_max_deg=round(math.degrees(st.pop('fleet_max')), 2) if idler else None)
    radii = [e['radius_mm'] for e in els if e['kind'] == 'idler']
    per_d = (wire or {}).get('min_bend_radius_per_diameter')
    if not radii:
        bend = dict(judged=True, ok=True, why='the line passes no idler')
    elif per_d is None or not diameter_mm:
        bend = dict(judged=False, least_idler_radius_mm=min(radii),
                    why='not judged: %s' % ('no wire named' if wire is None else 'no diameter given' if not diameter_mm
                                            else '%s states no least bend radius' % wire['name']))
    else:
        need = per_d * diameter_mm
        bend = dict(judged=True, ok=min(radii) >= need, least_idler_radius_mm=min(radii), wire_needs_mm=need)
    mu = (wire or {}).get('friction_on_guide')
    slide = dict(turning_at_eyelets_max_rad=max(turning), turning_at_eyelets_min_rad=min(turning),
                 pull_out_over_pull_in=None if mu is None else math.exp(mu * max(turning)),
                 why=None if mu is not None else 'the ratio of pull is not judged: %s' % (
                     'no wire named' if wire is None else '%s states no friction on a guide' % wire['name']),
                 basis='the wire slides round the lip of every eyelet; pull grows by e^(friction x angle turned) '
                       '(capstan law), angles summed over the eyelets, at the worst pose. Idlers turn with the wire: '
                       'their bearing drag is left out')
    span = max(twists) - min(twists) if passed else None
    tw_lim = (wire or {}).get('max_twist_rad_per_m')
    twist = dict(twist_over_poses_rad=span,
                 per_length_rad_per_m=None if span is None else span / min(lengths),
                 ok=None if span is None or tw_lim is None else span / min(lengths) <= tw_lim,
                 basis='the twist joints the line passes turn its far end about its own length against the gantry '
                       'end: the sum of their angles, taken over the least length in the arm, IF the wire is held '
                       'against turning at both ends; a swivel at either end removes it')
    return dict(ok=True, status='valid' if n_ok == len(lengths) else 'not-valid', poses=len(lengths), poses_valid=n_ok,
                sliding=slide, twist=twist,
                not_valid_because=bad,
                length_in_arm_mm=dict(middle=1e3 * ref['length_m'], min=1e3 * min(lengths), max=1e3 * max(lengths)),
                take_up_mm=1e3 * (max(lengths) - min(lengths)), bend=bend, elements=stat,
                eyelets='an eyelet is a point here: the wire turns a corner at it, with no radius; a real guide '
                        'needs a rounded lip at least the wire\'s bend radius (not laid out)',
                basis='MODEL: a taut line of no thickness over round idlers and point eyelets; no friction, no '
                      'stiffness of the wire, no sag')


def wire_feed_route(manager=None, arm='', past_joint='', routing_name='', knobs='', wire='', wire_diameter_mm='',
                    sampling='', sample_set='', save_as='', **_):
    """analysis mech-wire-feed-route"""
    arm = arm or 'mecharm-openarm-v2'
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None:
        return dict(ok=False, refusal='no MechArmDefinition %r' % arm)
    R = A.row(manager, 'MechPulleyRouting', routing_name or 'mpr-feed-through')
    if R is None or R.get('status') != 'built' or R.get('driven_kind') != 'feed':
        return dict(ok=False, refusal='no built feed routing %r' % (routing_name or 'mpr-feed-through'))
    K = {k: v['default'] for k, v in A._j(R['parameters_json']).items()}
    extra = A._j(knobs) if knobs else {}
    unknown = sorted(set(extra) - set(K))
    if unknown:
        return dict(ok=False, refusal='%s is not a knob of %s (%s)' % (unknown, R['name'], sorted(K)))
    K.update(extra)
    W = wire_row(manager, wire) if wire else None
    if wire and W is None:
        return dict(ok=False, refusal='no MechWireKind %r' % wire)
    lay, why = A.call(R['route_ref'])(row, past_joint, K)
    if why:
        return dict(ok=False, refusal=why)
    S, why = A.samples(manager, arm, sampling or '', None, sample_set=sample_set or '')
    if why:
        return dict(ok=False, refusal=why)
    d = float(wire_diameter_mm) if wire_diameter_mm not in ('', None) else None
    res = check(lay['line'], S, A._j(R['limits_json']), W, d, lay['joints_passed'])
    if not res.get('ok'):
        return dict(res, joints_passed=lay['joints_passed'], routing=R['name'])
    stations = A._j(R['search_json']).get('stations', [])
    sequence = A._j(R['search_json']).get('sequence', [])
    per_d = (W or {}).get('min_bend_radius_per_diameter')
    end = lay['line']['terminal']
    # what the heads at the end of the arm are checked with (robot_mounts tool_heads.wire_feed takes this dict)
    for_heads = dict(kind=wire or None, diameter_m=None if d is None else d / 1e3,
                     least_bend_radius_m=None if per_d is None or d is None else per_d * d / 1e3,
                     stripped=None if W is None else bool(A._j(W['strip_json']).get('needed')),
                     ends_on_link=end['link'], ends_at_m=end['center_m'],
                     needs_swivel=bool(res['twist']['twist_over_poses_rad']),
                     swivel_basis='the twist joints passed turn the wire\'s end against its gantry end, and no '
                                  'station on the gantry lets the wire turn (none built)',
                     pull_at_end_n=None, pull_basis='not stated: friction along the line is not modelled')
    out = dict(res, arm=arm, routing=R['name'], knobs=K, wire=wire or None, wire_diameter_mm=d, for_heads=for_heads,
               past_joint=lay['past_joint'], joints_passed=lay['joints_passed'], line=lay['line'], stations=stations, sequence=sequence,
               not_modelled=A._j(R['not_modelled_json']))
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        from mech_pulleys.objects.wire.MechWireFeed import MechWireFeed
        vals = dict(display_name='Wire feed along %s' % arm, description='Laid out by %s: %s' % (R['name'], R['label']),
                    arm_ref=arm, routing_ref=R['name'], wire_ref=wire or '', wire_diameter_mm=d, knobs_json=json.dumps(K),
                    line_json=json.dumps(lay['line']), check_json=json.dumps(res), stations_json=json.dumps(stations),
                    sample_set_ref=sample_set or '%s/%s' % (arm, S['sampling']['name']), status=res['status'],
                    is_prior=False, provenance_id='mpl-7',
                    notes='MODEL. Left out: ' + '; '.join(A._j(R['not_modelled_json'])))
        r = next((x for x in manager.objectTables.get('MechWireFeed', {}).values() if x.name == save_as), None)
        if r is None:
            MechWireFeed(name=save_as, manager=manager, **vals)
            out['written'] = 'created'
        else:
            for k, v in vals.items():
                setattr(r, k, v)
            out['written'] = 'updated'
    return out


# ---------------------------------------------------------------- the stations on the gantry (MechWireStation rows)

def spool_flanged(wire, diameter_mm, feed, K):
    """a flanged spool: the wire it holds, wound level between the flanges from the core out, and what that weighs"""
    if not diameter_mm:
        return dict(ok=None, why='no wire diameter given')
    core, flange, width, d = K['core_d_mm'], K['flange_d_mm'], K['width_mm'], diameter_mm
    layers = int((flange - core) / 2 / d)
    per_layer = int(width / d)
    if layers < 1 or per_layer < 1:
        return dict(ok=False, why='the wire is wider than the winding room')
    length = sum(math.pi * (core + (2 * n + 1) * d) * per_layer for n in range(layers)) / 1e3
    rho = (wire or {}).get('density_kg_m3')
    per_d = (wire or {}).get('min_bend_radius_per_diameter')
    return dict(ok=True, layers=layers, turns_per_layer=per_layer, wire_length_m=length,
                wire_mass_kg=None if rho is None else rho * math.pi * (d / 2e3) ** 2 * length,
                core_bend=dict(judged=per_d is not None, ok=None if per_d is None else core / 2 >= per_d * d,
                               core_radius_mm=core / 2, wire_needs_mm=None if per_d is None else per_d * d),
                basis='layers side by side, each turn beside the last and each layer a wire diameter further out '
                      '(square lay, the loosest level winding); mass = the strand alone at the kind\'s density')


def take_up_dancer(wire, diameter_mm, feed, K):
    """a dancer: the wire runs to and fro between fixed and moving pulleys; the moving block travels the change of
    length in the arm over the number of falls"""
    need = feed.get('take_up_mm')
    if need is None:
        return dict(ok=None, why='no feed check given: the change of length is not known')
    falls = int(K['falls'])
    travel = need * K['travel_margin'] / falls
    per_d = (wire or {}).get('min_bend_radius_per_diameter')
    r = K['pulley_radius_mm']
    return dict(ok=True, falls=falls, change_of_length_mm=need, travel_mm=travel, pulleys=falls,
                pulley_bend=dict(judged=per_d is not None and bool(diameter_mm),
                                 ok=None if per_d is None or not diameter_mm else r >= per_d * diameter_mm,
                                 pulley_radius_mm=r),
                tension='set by the weight or spring on the moving block: not designed; it is the pull the wire '
                        'enters the arm with',
                basis='travel = change of length in the arm x margin / falls')


def wire_feed_gantry(manager=None, feed='', wire='', wire_diameter_mm='', take_up_mm='', stations='', knobs='', **_):
    """analysis mech-wire-feed-gantry"""
    F = A.row(manager, 'MechWireFeed', feed) if feed else None
    if feed and F is None:
        return dict(ok=False, refusal='no MechWireFeed %r' % feed)
    chk = A._j(F['check_json']) if F else {}
    if take_up_mm not in ('', None):
        chk = dict(chk, take_up_mm=float(take_up_mm))
    wire = wire or (F or {}).get('wire_ref') or ''
    W = wire_row(manager, wire) if wire else None
    if wire and W is None:
        return dict(ok=False, refusal='no MechWireKind %r' % wire)
    d = float(wire_diameter_mm) if wire_diameter_mm not in ('', None) else (F or {}).get('wire_diameter_mm')
    d = None if d in ('', None) else float(d)
    rows = A.rows(manager, 'MechWireStation')
    names = [x.strip() for x in stations.split(',') if x.strip()] if stations else [r['name'] for r in rows if r.get('is_default')]
    extra = A._j(knobs) if knobs else {}
    out = []
    for n in names:
        r = next((x for x in rows if x['name'] == n), None)
        if r is None:
            return dict(ok=False, refusal='no MechWireStation %r' % n)
        if r.get('status') != 'built' or not r.get('model_ref'):
            out.append(dict(station=r['station'], row=n, status=r.get('status'), ok=None, why='not built: %s' % r['label']))
            continue
        K = {k: v['default'] for k, v in A._j(r['parameters_json']).items()}
        mine = extra.get(n, {})
        unknown = sorted(set(mine) - set(K))
        if unknown:
            return dict(ok=False, refusal='%s: not knobs of %s (%s)' % (unknown, n, sorted(K)))
        K.update(mine)
        out.append(dict(A.call(r['model_ref'])(W, d, chk, K), station=r['station'], row=n, knobs=K,
                        not_modelled=A._j(r['not_modelled_json'])))
    masses = [s.get('wire_mass_kg') for s in out if s['station'] == 'spool']
    res = dict(ok=True, feed=feed or None, wire=wire or None, wire_diameter_mm=d, stations=out,
               on_gantry_wire_mass_kg=masses[0] if masses else None,
               basis='MODEL: the gantry side of a wire feed, each station by its own row; nothing here rides on the arm')
    if F is not None and manager is not None:
        live = next((x for x in manager.objectTables.get('MechWireFeed', {}).values() if x.name == feed), None)
        if live is not None:
            live.gantry_json = json.dumps(res)
            res['written'] = 'updated %s' % feed
    return res
