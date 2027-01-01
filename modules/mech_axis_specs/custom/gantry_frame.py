"""
@module mech_axis_specs.custom.gantry_frame

mas-gantry-frame (gan-2): one MechGantryFrame, locked, with the arm working. Policy only; formulas are equation rows.

- HOW FAR THE HAND GIVES WAY, straight beams added up, each at its worst height, the hand at full reach beside the column:
  pull    the pull on a drawer, level and square to the bench: the column bends and TWISTS (the hand is a reach away from it); hung, the beam bends, twists and turns with it and the posts lean (from the floor, or from posts_held_mm up when the bench's frame holds them);
          the hand may be hand_below_mm lower than the shoulder: the lever of a hung column grows by that;
  swing   the arm's own weight moved from hanging down to stretched out: everything tilts, the hand sinks by tilt x reach.
- STRENGTH: the arm stuck and pushing with its full torque at full reach, level, and its weight stretched out at the same time.
- GUIDE: what one of the four blocks of the lift's carriage bears then (no open rating is held for any: a test load, not a pass).
rings_about_hz: an ESTIMATE, the lifted weight on the give of the hand; how fast it dies away is not known.
NOT here: joints of the boxes and their feet, the blocks' and wheels' own give, the arm's own bending, shaking after a move, tipping.
"""
import json
import math

from mech_axis_specs.custom.axis_derive import G, _find, _g, _num, persist
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.objects.axis._shared import loads

NOT_CHECKED = ['joints of the boxes, their feet and what holds them to floor or bench', 'the give of blocks, wheels, belt and lock pins', 'the arm\'s own bending', 'shaking after a move, and how long it takes to settle',
               'a gantry that tips: hold-down wheels are taken as fitted', 'damp and lasting load on plywood']
KEYS = dict(geometry_json=('shoulder_low_mm', 'shoulder_high_mm', 'block_along_mm', 'block_across_mm'), material_json=('e_mpa', 'g_mpa', 'bend_mpa', 'shear_mpa', 'kg_m3'),
            loads_json=('pull_n', 'stuck_n', 'swing_nm', 'reach_mm', 'lifted_kg', 'counterweight_kg'), column_json=('outer_mm', 'wall_mm', 'made_wall_mm'))
HUNG = dict(geometry_json=('beam_z_mm', 'posts_apart_mm', 'hand_below_mm', 'wheels_along_mm'), beam_json=('outer_mm', 'wall_mm', 'made_wall_mm'), post_json=('outer_mm', 'wall_mm', 'made_wall_mm'))


def _box(manager, b, long_mm, rho):
    o, t, m = b['outer_mm'], b['wall_mm'], b['made_wall_mm']
    i = eq('eq-mech-box-second-moment', manager, a=o, t=t)
    return dict(i=i, j=eq('eq-mech-box-torsion-constant', manager, a=o, t=t), z=i / (o / 2.0), ring=2.0 * (o - t) ** 2 * t, kg=(o ** 2 - (o - 2 * m) ** 2) * long_mm * rho * 1e-9)


def frame_of(manager, d):
    """(result, refusal) of one row or dict, nothing written"""
    if _g(d, 'layout') not in ('hung', 'standing'):
        return None, "layout is 'hung' or 'standing'"
    v = {k: loads(_g(d, k), {}) or {} for k in ('geometry_json', 'material_json', 'loads_json', 'column_json', 'beam_json', 'post_json')}
    hung = _g(d, 'layout') == 'hung'
    lack = [k + '.' + x for need in ([KEYS, HUNG] if hung else [KEYS]) for k, xs in need.items() for x in xs if (_num(v[k].get(x)) or 0) <= 0 and x != 'counterweight_kg']
    give = _num(_g(d, 'give_mm'))
    if lack or not give or give <= 0:
        return None, 'needs %s' % (lack or 'give_mm')
    g, m, f, c = v['geometry_json'], v['material_json'], v['loads_json'], v['column_json']
    E, S, r, pull, stuck, swing = m['e_mpa'], m['g_mpa'], f['reach_mm'], f['pull_n'], f['stuck_n'], f['swing_nm'] * 1000.0
    h = g['beam_z_mm'] - g['shoulder_low_mm'] if hung else g['shoulder_high_mm']
    low = g['hand_below_mm'] if hung else 0.0                                                                 # hung, a hand below the shoulder pulls on a longer lever; standing, on a shorter one: left out
    if h <= 0:
        return None, 'the beam lies under the shoulder'
    col = _box(manager, c, h + 100.0, m['kg_m3'])
    push = lambda F, L, i: eq('eq-mech-cantilever-tip-force', manager, F=F, L=L, E=E, I=i)
    tilt = lambda M, L, i: eq('eq-mech-cantilever-tip-tilt-moment', manager, M=M, L=L, E=E, I=i)
    twist = lambda T, L, j: eq('eq-mech-shaft-twist', manager, T=T, L=L, G=S, J=j)
    gives = {'pull': {'column bends': push(pull, h + low, col['i']) - push(pull, low, col['i']), 'column twists': twist(pull * r, h, col['j']) * r}, 'swing': {'column tilts': tilt(swing, h, col['i']) * r}}
    M = math.hypot(stuck * (h + low), stuck * r) + swing                                                              # twist is judged apart, as shear
    stress = {'column bends': (M / col['z'], m['bend_mpa']), 'column twists': (stuck * r / col['ring'], m['shear_mpa'])}
    kg = {'column': col['kg']}
    if hung:
        L, zb = g['posts_apart_mm'], g['beam_z_mm']
        bm, po = _box(manager, v['beam_json'], L, m['kg_m3']), _box(manager, v['post_json'], zb, m['kg_m3'])
        W = (f['lifted_kg'] + f['counterweight_kg'] + col['kg'] + bm['kg'] / 2.0) * G
        mid = lambda F: eq('eq-mech-simple-beam-mid-force', manager, F=F, L=L, E=E, I=bm['i'])
        turn = lambda q: q * L / (12.0 * E * bm['i'])                                                         # a couple at the middle of a beam free to turn at both ends
        held = _num(g.get('posts_held_mm')) or 0.0                                                            # up to here the bench's frame holds the posts; 0: fixed at the floor only
        zp = zb - held
        bt, pt = (lambda T: twist(T / 2.0, L / 2.0, bm['j'])), (lambda T: tilt(T / 2.0, zp, po['i']))         # half the torque to either post, whose head it tilts
        gives['pull'].update({'beam bends': mid(pull), 'beam twists': bt(pull * (h + low)) * (h + low), 'posts tilt': pt(pull * (h + low)) * (h + low), 'beam turns level': turn(pull * r) * r, 'posts lean': push(pull / 2.0, zp, po['i'])})
        gives['swing'].update({'beam twists': bt(swing) * r, 'posts tilt': pt(swing) * r})
        torque = stuck * (h + low) + swing
        foot = stuck / 2.0 * zp + torque / 2.0                                                                # the most one post hands on, N mm
        stress.update({'beam bends': (W * L / 4.0 / bm['z'] + stuck * L / 4.0 / bm['z'] + stuck * r / 2.0 / bm['z'], m['bend_mpa']), 'beam twists': ((stuck * (h + low) + swing) / 2.0 / bm['ring'], m['shear_mpa']),
                       'posts bend': (foot / po['z'], m['bend_mpa'])})
        kg.update(beam=bm['kg'], posts=2 * po['kg'])
        sag = mid(W)
    else:                                                                                                     # it falls over unless it is held down or its rails lie this far apart
        W = (f['lifted_kg'] + f['counterweight_kg'] + col['kg']) * G
        track = 2.0 * (stuck * h + swing) / W
    total = {k: sum(x.values()) for k, x in gives.items()}
    checks = [dict(check='the hand gives way: %s' % k, mm=round(total[k], 2), allowed_mm=give, status='derived-ok' if total[k] <= give else 'fails', made_of={a: round(b, 3) for a, b in gives[k].items()}) for k in gives]
    checks += [dict(check='a stuck arm: %s' % k, mpa=round(a, 2), allowed_mpa=b, status='derived-ok' if a <= b else 'fails') for k, (a, b) in stress.items()]
    block = stuck / 4.0 + stuck * r / (2.0 * g['block_across_mm']) + swing / (2.0 * g['block_along_mm'])
    checks.append(dict(check='a guide block of the lift, four of them', load_N=round(block, 1), status='unknown', why='no open load rating held for any guide: pull one with twice this'))
    if hung:
        wheel = (W - bm['kg'] / 2.0 * G) / 4.0 + torque / (2.0 * v['beam_json']['outer_mm']) + stuck * r / (2.0 * g['wheels_along_mm'])
        checks.append(dict(check='a wheel of the carriage on the beam, four pairs round it', load_N=round(wheel, 1), status='unknown', why='wheel and running strip not chosen: on bare plywood it would dent, a strip is needed'))
    bad = any(x['status'] == 'fails' for x in checks)
    return dict(layout=_g(d, 'layout'), free_mm=h, checks=checks, kg={k: round(x, 1) for k, x in kg.items()}, sag_mm=round(sag, 2) if hung else None, rings_about_hz=round(math.sqrt(pull / total['pull'] * 1000.0 / f['lifted_kg']) / (2 * math.pi), 1), post_hands_on_nm=round(foot / 1000.0, 1) if hung else None, rails_apart_without_hold_down_mm=None if hung else round(track), not_checked=NOT_CHECKED, holds=not bad, status='fails' if bad else 'unknown'), None


def gantry_frame(manager, frame='', sizes='', **_):
    """one row; with sizes '100,120,...' also the smallest boxes (outer, mm; column, and beam and posts alike) that hold, nothing of that written"""
    d = _find(manager, 'MechGantryFrame', frame)
    if d is None:
        return dict(ok=False, status=404, knob='frame', error='no MechGantryFrame %r' % frame)
    res, why = frame_of(manager, d)
    if why:
        return dict(ok=False, status=422, knob='frame', error='%s: %s' % (frame, why))
    try:
        ladder = sorted(float(x) for x in str(sizes or '').split(',') if x.strip())
    except ValueError:
        return dict(ok=False, status=422, knob='sizes', error='sizes are numbers, mm')
    text = json.dumps(res, sort_keys=True)
    if isinstance(d, dict):
        d.update(status=res['status'], result_json=text)
    else:
        d.status, d.result_json = res['status'], text
    persist(manager, 'mas-gantry-frame %s' % frame)
    tried = []
    fields = ('layout', 'column_json', 'beam_json', 'post_json', 'geometry_json', 'material_json', 'loads_json', 'give_mm')
    for a in ladder:
        for b in (ladder if _g(d, 'layout') == 'hung' else [0.0]):
            q = {k: loads(_g(d, k), {}) if k.endswith('_json') else _g(d, k) for k in fields}
            q['column_json'] = dict(q['column_json'], outer_mm=a)
            if b:
                q['beam_json'], q['post_json'] = dict(q['beam_json'], outer_mm=b), dict(q['post_json'], outer_mm=b)
            x, _w = frame_of(manager, q)
            tried.append(dict(column_mm=a, beam_and_posts_mm=b or None, holds=x['holds'], kg=round(sum(x['kg'].values()), 1), give_mm=max(c['mm'] for c in x['checks'] if 'mm' in c)))
    ok = sorted([t for t in tried if t['holds']], key=lambda t: t['kg'])
    return dict(ok=True, frame=frame, **res, lightest=ok[0] if ok else None, tried=len(tried))
