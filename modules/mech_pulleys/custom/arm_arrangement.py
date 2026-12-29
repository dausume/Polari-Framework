"""
@module mech_pulleys.custom.arm_arrangement

Arc mpl: a whole arm's drive as one arrangement (which joint is driven from where, by how many units of which box),
and the first thing every such choice drags along: the weight of the units that ride on the arm, on every joint
before them. Statics, on the arm row's own poses. The units themselves are solved in motors (motors-own-drive-unit-
solve), which takes what is found here as carried_loads.
"""
import json

import numpy as np

from mech_pulleys.custom import arm_samples as A


def _axis(manager, name):
    r = A.row(manager, 'MechArmVariationAxis', name)
    return None if r is None else {v['value']: v for v in A._j(r['values_json'])}


def with_units(arm, entries, mountings):
    """the arm row with the units that ride on it added to the links that carry them -> (arm, riding, why).
    A unit in a joint rides on the link BEFORE the joint, its shaft on the joint's axis: one unit to one side, its
    middle at (shaft end from the joint + half its length); two equal units one each side. Each link keeps one mass
    and one mass centre (the units folded in): exact for weight."""
    joints, _ = A.chain(arm)
    by = {j['name']: j for j in joints}
    riding = []
    for e in entries:
        j = by.get(e.get('joint'))
        if j is None:
            return None, None, 'no joint %r in %s' % (e.get('joint'), arm['name'])
        m = mountings.get(e.get('mounting'))
        if m is None:
            return None, None, '%s: mounting %r is not one of %s' % (e['joint'], e.get('mounting'), sorted(mountings))
        n = int(e.get('units') or 1)
        if n not in (1, 2):
            return None, None, '%s: one unit or two (units 1 or 2)' % e['joint']
        if not m.get('rides_on_arm'):
            continue
        need = [k for k in ('mass_kg', 'length_mm', 'shaft_end_from_joint_mm') if e.get(k) is None]
        if need:
            return None, None, '%s rides on the arm: it needs %s' % (e['joint'], need)
        a = j['_R'] @ (
            np.asarray(j['axis'], float) / np.linalg.norm(j['axis']))
        off = (e['shaft_end_from_joint_mm'] + e['length_mm'] / 2) / 1e3
        for s in ((1.0,) if n == 1 else (1.0, -1.0)):
            riding.append(dict(joint=e['joint'], link=j['parent'], at_m=(j['_p'] + s * off * a).tolist(),
                               mass_kg=float(e['mass_kg']), box=e.get('box')))
    return fold(arm, riding), riding, None


def fold(arm, masses):
    """the arm row with point masses [{link, at_m (link frame), mass_kg}] folded into its links"""
    links = [dict(l) for l in A._j(arm['links_json'])]
    L = {l['name']: l for l in links}
    for r in masses:
        l = L.get(r['link'])
        if l is None:
            l = L[r['link']] = dict(name=r['link'])
            links.append(l)
        m0 = l.get('mass_kg') or 0.0
        c0 = np.asarray(l.get('com_m') if l.get('com_m') is not None else [0, 0, 0], float)
        m1 = m0 + r['mass_kg']
        if m1 > 0:
            l['com_m'] = ((m0 * c0 + r['mass_kg'] * np.asarray(r['at_m'], float)) / m1).tolist()
        l['mass_kg'] = m1
    return dict(arm, links_json=json.dumps(links))


def carried_loads(carried):
    """what else rides on the arm, as the attachment's own rows give it (robot_mounts tool_heads.carried: {on_link,
    loads [{what, mass_kg, on_link_m}]}) or as a plain list [{what, link, at_m, mass_kg}] -> (masses, why). A load
    with no stated mass or place is refused: the weight would be counted smaller than it is."""
    if carried in ('', None):
        return [], None
    C = A._j(carried) if isinstance(carried, str) else carried
    rows = C.get('loads', []) if isinstance(C, dict) else C
    on = C.get('on_link') if isinstance(C, dict) else None
    out = []
    for r in rows:
        link, at = r.get('link') or on, r.get('at_m') if r.get('link') else r.get('on_link_m', r.get('at_m'))
        if link is None or at is None or r.get('mass_kg') is None:
            return None, 'carried: %r states no link, place or mass' % r.get('what')
        out.append(dict(what=r.get('what'), link=link, at_m=[float(x) for x in at], mass_kg=float(r['mass_kg'])))
    return out, None


def arrangement_loads(manager=None, arm='', joints='', payload_kg='', sampling='', save_as='', carried='', **_):
    """analysis mech-arm-arrangement-loads"""
    arm = arm or 'mecharm-openarm-v2'
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None:
        return dict(ok=False, refusal='no MechArmDefinition %r' % arm)
    if not joints:
        return dict(ok=False, refusal='give the arrangement (joints): [{joint, mounting, units, box, motors, mass_kg, '
                                      'length_mm, across_mm, shaft_end_from_joint_mm (for a unit in the joint)}]')
    E = A._j(joints) if isinstance(joints, str) else joints
    mountings = _axis(manager, 'mva-joint-mounting')
    if mountings is None:
        return dict(ok=False, refusal='no MechArmVariationAxis mva-joint-mounting: it holds the mountings')
    varied, riding, why = with_units(row, E, mountings)
    if why:
        return dict(ok=False, refusal=why)
    more, why = carried_loads(carried)
    if why:
        return dict(ok=False, refusal=why)
    varied = fold(varied, more)
    pay = float(payload_kg) if payload_kg not in ('', None) else None
    S0, why = A.samples(manager, arm, sampling or '', pay)
    if why:
        return dict(ok=False, refusal=why)
    j1, l1 = A.chain(varied)
    grav = A._j(row['gravity_json'])
    down = np.asarray(grav['direction'], float)
    down = down / np.linalg.norm(down)
    T0 = np.asarray(S0['torques'])
    T1 = np.asarray([A.gravity_torques(j1, l1, q, down, grav['g_m_s2'], S0['payload_kg'] or 0.0, A._j(row['tip_json']))
                     for q in S0['poses']])
    loads = [dict(joint=j['name'], bare_worst_nm=float(np.abs(T0[:, i]).max()),
                  with_units_worst_nm=float(np.abs(T1[:, i]).max()),
                  carried_nm=float(np.abs(T1[:, i] - T0[:, i]).max()),
                  carries=sorted({r['joint'] for r in riding
                                  if [x['name'] for x in j1].index(r['joint']) > i}))
             for i, j in enumerate(S0['joints'])]
    n = lambda e: int(e.get('units') or 1)                                              # noqa: E731
    on = lambda e: bool(mountings[e['mounting']].get('rides_on_arm'))                   # noqa: E731
    known = all(e.get('mass_kg') is not None for e in E)
    totals = dict(
        motors=None if any(e.get('motors') is None for e in E) else sum(n(e) * int(e['motors']) for e in E),
        units=sum(n(e) for e in E), box_designs=sorted({e.get('box') for e in E if e.get('box')}),
        riding_mass_kg=sum(r['mass_kg'] for r in riding), carried_mass_kg=sum(r['mass_kg'] for r in more),
        off_arm_mass_kg=None if not known else sum(n(e) * e['mass_kg'] for e in E if not on(e)))
    out = dict(ok=True, status='loads-known', arm=arm, payload_kg=S0['payload_kg'], poses=len(S0['poses']),
               sampling=S0['sampling']['name'], joints=E, riding=riding, carried=more, loads=loads, totals=totals,
               basis='STATICS: the arm row sampled twice at the same poses, bare and with the riding units folded into '
                     'the links that carry them; carried_nm = the most the units add at any pose. The arm row\'s own '
                     'link masses are kept as they are (the fitted actuators a unit would replace are not taken out)',
               not_modelled=['the units against the arm\'s links and its surroundings (room)', 'inertia and motion',
                             'the fitted actuators\' mass taken out of the links', 'frames and fixings of the units'])
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        from mech_pulleys.objects.variation.MechArmDriveArrangement import MechArmDriveArrangement
        vals = dict(display_name='Drive arrangement of %s' % arm, description=out['basis'], arm_ref=arm,
                    payload_kg=S0['payload_kg'], joints_json=json.dumps(E), loads_json=json.dumps(loads),
                    totals_json=json.dumps(totals), carried_json=json.dumps(more), sample_ref='%s/%s' % (arm, S0['sampling']['name']),
                    status=out['status'], is_prior=False, provenance_id='mpl-5',
                    notes='MODEL. Left out: ' + '; '.join(out['not_modelled']))
        r = next((x for x in manager.objectTables.get('MechArmDriveArrangement', {}).values() if x.name == save_as), None)
        if r is None:
            MechArmDriveArrangement(name=save_as, manager=manager, **vals)
            out['written'] = 'created'
        else:
            for k, v in vals.items():
                setattr(r, k, v)
            out['written'] = 'updated'
    return out
