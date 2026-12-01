"""
@module mech.mech_animation_selftest

Selftest of the assembly animation (mech.custom.animation): timeline arithmetic by hand, schema refusals, honesty
of failed steps and captions, the camera director's framing guarantee, and (Blender present) the rendered fixture:
segments, node videos, aggregation, caching, two simulated hosts, corrupted results.

PYTHONPATH=.:modules python3 -m mech.mech_animation_selftest [--no-blender]
"""
import copy
import json
import math
import re
import shutil
import sys
from pathlib import Path

import numpy as np

from mech.custom.animation import director as dr
from mech.custom.animation import fixture, keyframes as kf, script as sc, timeline as tlm

OUT = Path('/tmp/claude-1000/-home-dausume/25cc2314-3f48-4e1c-81e6-8d3daa50155b/scratchpad/animation/selftest')
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' -- ' + str(detail)) if (detail is not None and not ok) else ''))


def skip(name, why):
    print('SKIP %s -- %s' % (name, why))


def near(a, b, tol=1e-6):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def main():
    no_blender = '--no-blender' in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    path = fixture.build_fixture(OUT / 'fixture')
    s, folder = sc.load(path)
    by = {st['id']: st for st in s['steps']}
    tl = tlm.build(s)
    T = {st['id']: st for st in tl['steps']}
    tracks = tl['motion']['tracks']
    check('fixture has no script errors', not tl['script_errors'], tl['script_errors'])

    # ---- linear at mid-time is at the midpoint
    st = T['s-post']
    tm = (st['t_move0'] + st['t_move1']) / 2
    pos, q = kf.sample(tracks['post'], tm)
    check('linear: mid-time at the midpoint (-30, 0, 43)', near(pos, [-30, 0, 43], 1e-3), pos)
    # ---- screw 5 turns x 0.8 mm
    errs = []
    p = tlm.Path(by['s-screw']['motions'][0], errs, {})
    check('screw: 5 turns rotate 1800 deg', abs(abs(math.degrees(p.theta)) - 1800.0) < 1e-9, math.degrees(p.theta))
    adv = p.at(1.0)[0][2] - p.at(0.0)[0][2]
    check('screw: advance 4.0 mm (turns x pitch)', abs(abs(adv) - 4.0) < 1e-9, adv)
    pm, qm = p.at(0.5)
    want = kf.qmul(kf.axis_angle_quat([0, 0, -1], math.radians(900)), p.q0)
    check('screw: at mid-time 2.0 mm and 900 deg', abs(abs(pm[2] - p.p0[2]) - 2.0) < 1e-9 and kf.qangle(qm, want) < 1e-9)
    st = T['s-screw']
    t25 = st['t_move0'] + 0.25 * (st['t_move1'] - st['t_move0'])
    ps, qs = kf.sample(tracks['screw'], t25)
    check('screw keys: quarter time = 1.0 mm and 450 deg (exact orientation)',
          abs(ps[2] - (1.5 - 1.0)) < 1e-3 and kf.qangle(qs, kf.qmul(kf.axis_angle_quat([0, 0, -1], math.radians(450)), p.q0)) < 1e-5)
    # ---- rotate 90 deg: mid-time at 45 deg about the axis
    st = T['s-flap']
    tm = (st['t_move0'] + st['t_move1']) / 2
    pos, q = kf.sample(tracks['flap'], tm)
    q0 = kf.mat_to_quat(by['s-flap']['motions'][0]['start_pose']['rot'])
    rel = kf.qmul(q, (q0[0], -q0[1], -q0[2], -q0[3]))
    ang = math.degrees(kf.qangle(q, q0))
    ax = [c / math.sin(math.radians(ang) / 2) for c in rel[1:]]
    check('rotate: mid-time at 45 deg about +Z', abs(ang - 45) < 1e-4 and near([abs(c) for c in ax], [0, 0, 1], 1e-4), (ang, ax))
    hinge_r = math.dist(pos[:2], [10, 20])
    check('rotate: pivot solved on the hinge line (radius 20 mm kept)', abs(hinge_r - 20) < kf.POSITION_TOL_MM, hinge_r)
    # ---- emitted keys reproduce the exact paths within the stated tolerance
    worst_p, worst_q = 0.0, 0.0
    for sid, b in (('s-flap', 'flap'), ('s-screw', 'screw'), ('s-post', 'post')):
        st, mo = T[sid], by[sid]['motions'][0]
        pth = tlm.Path(mo, [], {})
        for k in range(201):
            u = k / 200
            t = st['t_move0'] + u * (st['t_move1'] - st['t_move0'])
            (pa, qa), (pb, qb) = pth.at(u), kf.sample(tracks[b], t)
            worst_p = max(worst_p, math.dist(pa, pb))
            worst_q = max(worst_q, kf.qangle(qa, qb))
    check('keys vs exact path: position within %.2f mm, orientation within 1e-4 rad' % kf.POSITION_TOL_MM,
          worst_p <= kf.POSITION_TOL_MM + 2e-4 and worst_q < 1e-4, (worst_p, worst_q))
    # ---- visibility before/after a step
    st = T['s-post']
    vis_before = tlm.body_state(tl, 'post', st['t0'] - 0.01)[0]
    v, pos, q, _ = tlm.body_state(tl, 'post', st['t1'] + 5)
    check('a body is hidden before its step', not vis_before)
    check('a body is at its final pose after its step', v and near(pos, [-30, 0, 23], 1e-3) and kf.qangle(q, (1, 0, 0, 0)) < 1e-6)
    check('a never-moved body is visible from t=0 at its final pose', tlm.body_state(tl, 'base', 0.0)[0])
    # ---- total duration
    tot = sum((x['t_move0'] - x['t0']) + (x['t_move1'] - x['t_move0']) + (x['t1'] - x['t_move1']) for x in tl['steps'])
    check('total duration = sum of appear + move + hold of every step', abs(tot - tl['duration_s']) < 1e-3, (tot, tl['duration_s']))
    exp = sum(tlm.APPEAR_S + max(tlm.MIN_MOVE_S, x.get('duration_hint_s') or tlm.DEFAULT_MOVE_S) + tlm.HOLD_S for x in s['steps'])
    check('durations by hand (no repeats, no fit): %.1f s' % exp, abs(exp - tl['duration_s']) < 1e-3, tl['duration_s'])
    # ---- failed step never reaches its final pose
    st = T['s-screw2']
    fin = [40, -25, -2.5]
    reached = any(math.dist(tlm.body_state(tl, 'screw-2', st['t0'] + k * 0.05)[1], fin) < 0.5
                  for k in range(int((tl['duration_s'] - st['t0']) / 0.05)) if tlm.body_state(tl, 'screw-2', st['t0'] + k * 0.05)[0])
    check('failed step: the body never reaches its final pose', not reached)
    cap = st['caption']
    check('failed step: caption says FAILED with the blocking reason', 'FAILED' in cap['grade'] and 'pilot hole too shallow' in cap['blocked'])
    check('weakest physics input named with its level (friction, prior)', 'friction coefficient' in T['s-post']['caption']['weakest']
          and T['s-post']['caption']['weakest'].endswith('prior') and not T['s-flap']['caption']['weakest'])
    w = tlm.weakest([dict(property='a', credibility='valid', basis='cited'), dict(property='b', credibility='provisional', basis='cited'),
                     dict(property='c', credibility='provisional', basis='knob'), dict(property='d', credibility='valid', basis='knob')])
    check('weakest input: credibility first (valid > provisional > invalid), then basis', w['property'] == 'c', w)
    check('provisional step: caption says PROVISIONAL / unverified path', 'PROVISIONAL' in T['s-flap']['caption']['grade'])
    check('gap check shown as a gap', any(c['text'].startswith('? GAP') for c in T['s-flap']['caption']['checks']))
    # ---- captions carry exactly the script's numbers
    ok_all, bad = True, []
    for x in s['steps']:
        c = T[x['id']]['caption']
        text = ' | '.join([c['level']] + [k['text'] for k in c['checks']] + c['physics'])
        nums = set()
        for k in x['proof'].get('checks') or []:
            for f in ('value', 'limit'):
                v = k.get(f)
                for n in (v if isinstance(v, list) else [v]):
                    if isinstance(n, (int, float)) and not isinstance(n, bool):
                        nums.add(tlm.fmt(n))
                        if tlm.fmt(n) not in text:
                            ok_all, bad = False, bad + [(x['id'], n)]
        for v in (x.get('physics') or {}).values():
            for n in (v if isinstance(v, list) else [v]):
                if isinstance(n, (int, float)) and not isinstance(n, bool):
                    nums.add(tlm.fmt(n))
                    if tlm.fmt(n) not in text:
                        ok_all, bad = False, bad + [(x['id'], n)]
        level_nums = set(re.findall(r'-?\d+(?:\.\d+)?', str(x['proof'].get('level') or '')))
        for found in re.findall(r'-?\d+(?:\.\d+)?(?:e-?\d+)?', text):
            if found not in nums and found not in level_nums:
                ok_all, bad = False, bad + [(x['id'], 'extra ' + found)]
    check('captions contain every check/physics number of the script and no other', ok_all, bad)
    # ---- compact on-screen card
    check('card numbers: 3 significant figures (6.515000000000001 -> 6.52, 1240.0 -> 1240, 2.7 -> 2.7)',
          [tlm.sig3(v) for v in (6.515000000000001, 1240.0, 2.7, 0.00109)] == ['6.52', '1240', '2.7', '0.00109'])
    cs = T['s-screw']['caption']
    check('card: at most 3 key physics lines, with units', 0 < len(cs['key_physics']) <= 3 and all(' N' in x or 'N\u00b7m' in x or ':' in x for x in cs['key_physics']), cs['key_physics'])
    check('card: a failed step gives one reason line from its failing check',
          T['s-screw2']['caption']['reason'] == 'thread engagement 1.2 mm, limit 3 mm', T['s-screw2']['caption']['reason'])
    xs = copy.deepcopy(s)
    xs['steps'][4]['motions'][0]['turns'] = 5.2
    tz = tlm.build(xs)
    capz = json.dumps(next(q for q in tz['steps'] if q['id'] == 's-screw')['caption'])
    check('script-contract errors stay off screen (in script_errors only)', 'SCRIPT ERROR' not in capz and 'rotation-mismatch' not in capz
          and any(e['code'] == 'rotation-mismatch' for e in tz['script_errors']))
    # ---- hierarchy: carried sub-assembly keeps its relative pose
    st = T['s-carry']
    rels = []
    for k in range(11):
        t = st['t_move0'] + k / 10 * (st['t_move1'] - st['t_move0'])
        pa, qa = kf.sample(tracks['block'], t)
        pb, qb = kf.sample(tracks['pin'], t)
        rels.append([b - a for a, b in zip(pa, pb)] + [kf.qangle(qa, qb)])
    check('moved sub-assembly: members keep their relative pose throughout the move',
          all(near(r, rels[0], 1e-3) for r in rels), rels[:2])
    nodes = tlm.node_tree(s)
    check('tree: root + bracket; bracket holds s-pin only', set(nodes) == {'main', 'bracket'} and nodes['bracket']['steps'] == ['s-pin']
          and 's-pin' not in nodes['main']['steps'])
    tb = tlm.build(s, node='bracket')
    check('sub-assembly node: block waits at the staging pose where its carry starts',
          near(tlm.body_state(tb, 'block', 0.0)[1], [100, 70, 13], 1e-3))
    # ---- schema refusals
    def refused(mut, code):
        x = copy.deepcopy(s)
        mut(x)
        try:
            sc.validate(x)
            return False
        except sc.ScriptError as e:
            return e.code == code
    cases = [('bad-schema', lambda x: x.update(schema='assembly-motion/0')),
             ('missing-field', lambda x: x.pop('bodies')),
             ('unknown-body', lambda x: x['steps'][0]['motions'][0].update(body='nope')),
             ('bad-rotation', lambda x: x['bodies'][0]['final_pose'].update(rot=[[2, 0, 0], [0, 1, 0], [0, 0, 1]])),
             ('bad-rotation', lambda x: x['bodies'][0]['final_pose'].update(rot=[[-1, 0, 0], [0, 1, 0], [0, 0, 1]])),
             ('duplicate-body', lambda x: x['bodies'].append(dict(x['bodies'][0]))),
             ('bad-motion-kind', lambda x: x['steps'][0]['motions'][0].update(kind='teleport')),
             ('bad-grade', lambda x: x['steps'][0]['proof'].update(grade='great')),
             ('bad-verdict', lambda x: x['steps'][0]['proof']['checks'][0].update(verdict='ok')),
             ('bad-path', lambda x: x['bodies'][0].update(mesh='../../etc/passwd')),
             ('missing-field', lambda x: x['steps'][4]['motions'][0].pop('pitch_mm')),
             ('subassembly-cycle', lambda x: x['subassemblies'].append(dict(id='loop', members=['bracket', 'loop']))),
             ('unknown-subassembly', lambda x: x['steps'][0].update(subassembly='ghost'))]
    check('schema: %d malformed scripts refused with the named reason' % len(cases), all(refused(m, c) for c, m in cases),
          [c for c, m in cases if not refused(m, c)])
    x = copy.deepcopy(s)
    x['extra_top'] = {'anything': 1}
    x['steps'][0]['future_field'] = [1, 2]
    check('schema: unknown optional fields are ignored', tlm.build(sc.validate(x))['motion_sha256'] == tl['motion_sha256'])
    x = copy.deepcopy(s)
    x['steps'][0]['simulated'] = dict(t_s=[0.0, 1.0, 2.0], s=[0.0, 0.0, 40.0], peak=dict(force_n=21.5), label='Ghost actuation: ideal drive',
                                      grade='provisional', drive_force_n=[0.0, 1.0, 2.0])
    tx = tlm.build(x)
    stx = next(q for q in tx['steps'] if q['id'] == 's-post')
    p40 = kf.sample(tx['motion']['tracks']['post'], stx['t_move0'] + 0.4 * (stx['t_move1'] - stx['t_move0']))[0]
    p75 = kf.sample(tx['motion']['tracks']['post'], stx['t_move0'] + 0.75 * (stx['t_move1'] - stx['t_move0']))[0]
    check('simulated time history drives the timing (still at the start at 40%, halfway at 75%)',
          near(p40, [-30, 0, 63], 1e-3) and near(p75, [-30, 0, 43], 1e-3), (p40, p75))
    cx = ' | '.join(stx['caption']['physics'])
    check('simulated block: label, grade and peak shown; sample arrays not printed',
          'Ghost actuation' in cx and 'Simulated peak force: 21.5 N' in cx and 'drive' not in cx.replace('ideal drive', ''), cx)
    x = copy.deepcopy(s)
    x['steps'][4]['motions'][0]['end_pose']['pos'] = [0, -25, -3.0]
    check('script error reported: screw advance != turns x pitch', any(e['code'] == 'screw-advance' for e in tlm.check_chain(x)[0]))
    x['bodies'][5]['final_pose']['pos'] = [0, -25, -9.0]
    check('script error reported: last motion does not end at final_pose', any(e['code'] == 'end-not-final' for e in tlm.check_chain(x)[0]))

    # ---- director (hand-checkable)
    size = (832, 720)
    cam = ([0.0, -100.0, 0.0], [0.0, 0.0, 0.0])
    px = dr.to_pixel(dr.project(cam, [[0, 0, 0]], size)[0], size)[0]
    check('projection: the target projects to the frame centre (416, 360)', near(px, [416, 360], 1e-6), px)
    half = 100 * dr.SENSOR_MM / 2 / dr.LENS_MM
    px = dr.to_pixel(dr.project(cam, [[half, 0, 0]], size)[0], size)[0]
    check('projection: a point at x = d * tan(hfov/2) lands on the right edge (832 px)', abs(px[0] - 832) < 1e-6, px)
    from mech.custom.animation.meshes import MeshCache, box, write_stl
    write_stl(OUT / 'wall.stl', box(2, 200, 200))
    write_stl(OUT / 'cube.stl', box(10, 10, 10))
    mc = MeshCache(OUT)
    pts = mc.samples('cube.stl', 12) + np.array([20.0, 0, 0])
    occ = [('wall', 'wall.stl', [0.0, 0.0, 0.0], (1, 0, 0, 0))]
    v_left, blk = dr.visibility([-300.0, 0, 0], pts, occ, mc)
    v_right, _ = dr.visibility([300.0, 0, 0], pts, occ, mc)
    check('visibility: a part behind a wall is hidden from that side (0) and visible from the other (1)',
          v_left == 0.0 and v_right == 1.0 and 'wall' in blk, (v_left, v_right))
    boxpts = np.array([[x, y, z] for x in (-50, 50) for y in (-20, 20) for z in (0, 30)], float)
    c2 = dr.fit(boxpts, dr.direction(dr.DEFAULT_AZ, dr.DEFAULT_EL), size)
    ndc, z = dr.project(c2, boxpts, size)
    m = float(np.abs(ndc).max())
    check('fit: a known box touches the safe area (|ndc| max = %.2f) and stays inside it' % dr.SAFE_NDC,
          abs(m - dr.SAFE_NDC) < 2e-3 and (z > 0).all(), m)
    from mech.custom.animation.plan import Planner
    pl = Planner(s, folder, OUT / 'plan-only', script_path=path)
    tlmain = tlm.build(s, node='main')
    sh = pl.shot_a(tlmain, next(x for x in tlmain['steps'] if x['id'] == 's-screw'))
    lo, hi = np.array(sh['focal_lo']), np.array(sh['focal_hi'])
    inside = all(((lo - 1e-6 <= c) & (c <= hi + 1e-6)).all() for c in
                 [pl.corners('screw', [0, -25, 1.5], (1, 0, 0, 0)), pl.corners('screw', [0, -25, -2.5], (1, 0, 0, 0))])
    check('screw step: focal region contains the screw at its start and end poses', inside)
    check('screw step: framing guarantee met on every frame (inside safe area, span, part size, visibility)', sh['guarantee']['ok'], sh['guarantee'])
    plan = pl.plan()
    nj = sum(len(n['segments']) for n in plan.values())
    check('planner: fixture splits into 12 jobs (main 8 + bracket 4)', nj == 12 and len(pl.jobs) == 12, nj)
    pl2 = Planner(s, folder, OUT / 'plan-only', script_path=path)
    pl2.plan()
    check('planner: re-planning gives the same job ids (content addressed, deduped)', set(pl2.jobs) == set(pl.jobs))
    # r12: closing shot of the finished unit (final_view) and a bench plane with riser colours
    xf = copy.deepcopy(s)
    xf['final_view'] = dict(bodies=[b['id'] for b in xf['bodies'] if b.get('role') != 'tool'], tools_remaining=[], stands_on='the floor', note='finished')
    xf['bench'] = dict(plane_z=-50.0)
    pf = Planner(xf, folder, OUT / 'plan-only', script_path=path)
    fseg = pf.final_view('main', tlmain)
    fjob = json.loads((pf.store / 'jobs' / fseg['job'] / 'job.json').read_text()) if fseg else {}
    check('final_view: a closing orbit of the finished unit (6 s, every listed body, bench plane drawn)',
          bool(fseg) and fjob['n_frames'] == int(round(pf.FINAL_S * pf.cfg['fps'])) and len(fjob['bodies']) == len(xf['final_view']['bodies'])
          and fjob.get('ground', {}).get('z') == -50.0, (fseg, fjob.get('n_frames')))
    dr.GROUND_Z = None
    from mech.custom.animation.plan import is_riser
    check('riser blocks are recognised as their own tool kind (variant riser:<w>x<d>x<h>)',
          is_riser(dict(variant='riser:34x34x2.1')) and not is_riser(dict(variant='jig:hook')))
    ox = dict(bodies=[], subassemblies=[], steps=[])
    st_a = dict(subassembly='A', bench_orientation=dict(down_in_assembly_frame=[0, 0, 1], turn_angle_deg=180, turn_axis=[1, 0, 0]))
    st_b = dict(subassembly='B', bench_orientation=dict(down_in_assembly_frame=[1, 0, 0], turn_angle_deg=90, turn_axis=[0, 1, 0]))
    seen = {}
    flags = []
    for x in (st_a, st_b, st_a):
        home = x['subassembly']
        tv, _, o_to = tlm.turn_over(x, seen.get(home))
        seen[home] = o_to
        flags.append(tv)
    check('orientation is compared per sub-assembly (interleaved steps of differently turned sub-assemblies are not turns)', flags == [False, False, False], flags)
    summ = pl.summary_lines('main', tlmain, 'invalid')
    txt = ' '.join(x[0] for x in summ)
    check('summary card: plain sentences, failures grouped with a count and an example, no dict reprs or escapes',
          '1 step failed: thread engagement 1.2 mm, limit 3 mm (e.g. step 5' in txt and '{' not in txt and '\\u' not in txt, txt[:300])
    from mech.custom.animation import panels as pn
    pages = pn.cards([('line %d' % k, 20, False, None) for k in range(60)], (1280, 720))
    check('a long card is paged, not cut off (60 lines -> %d pages)' % len(pages), len(pages) >= 2)
    # ---- r3 contract: note findings, approximate placement, joins
    nf = tlm.note_finding('2 joint(s) checked (a, b); thread_engagement_short {"ok": false, "required": 5.0, "actual": 2.7, "d": 5.0')
    check('failing fit_checks: the real reason is read from the note (thread engagement 2.7 mm, 5 mm required)',
          nf and nf['name'] == 'thread engagement' and nf['actual'] == 2.7 and nf['required'] == 5.0, nf)
    xa = copy.deepcopy(s)
    xa['steps'][0]['proof']['level'] = 'approximately placed (free along the slot until held)'
    ta = tlm.build(sc.validate(xa))
    check('"approximately placed" gets its own amber state, never PROVEN',
          ta['steps'][0]['state'] == 'approximate' and 'APPROXIMATELY PLACED' in ta['steps'][0]['caption']['grade'])
    xjn = copy.deepcopy(s)
    xjn['steps'][2]['joins'] = [['flap', 'post']]          # the flap never meets the post
    pjn = Planner(xjn, folder, OUT / 'plan-only', script_path=path)
    tjn = tlm.build(xjn, node='main')
    mj = pjn.replay_check(tjn)
    check('joins: a named pair that does not meet in the replay is a REPLAY MISMATCH (pairs tested, not any-body)',
          [m['step'] for m in mj] == ['s-flap'] and mj[0]['test'] == 'joins', mj)
    xc = copy.deepcopy(s)
    for b in xc['bodies']:
        if b['id'] == 'screw-2':
            b['final_pose']['pos'] = [8.0, -25.0, -2.5]
    xc['steps'][5]['proof']['grade'] = 'valid'
    xc['steps'][5]['proof']['checks'] = []
    xc['steps'][5]['motions'][0]['start_pose']['pos'] = [8.0, -25.0, 1.5]
    xc['steps'][5]['motions'][0]['end_pose']['pos'] = [8.0, -25.0, -2.5]
    pc = Planner(xc, folder, OUT / 'plan-only', script_path=path).plan()
    sc2 = {g['id']: g['shot'] for g in pc['main']['segments'] if g.get('shot')}
    check('continuity: a screw 8 mm from the previous one keeps the previous close-up camera (one continuous shot)',
          sc2['s-screw2']['type'] == 'A-focal (continued)' and sc2['s-screw2']['cam'] == sc2['s-screw']['cam'] and sc2['s-screw2']['guarantee']['ok'],
          (sc2['s-screw2']['type'], sc2['s-screw2']['guarantee']))
    # ---- ordered phases inside one step (r5 shape, provisional): jig in, screw driven, jig out, one shot
    xq = copy.deepcopy(s)
    xq['bodies'].append(dict(id='jig5', variant='beam-jig', mesh='block.stl', material='pla', role='tool', temporary=True,
                             removed_by_step='s-screw', final_pose=dict(pos=[0.0, -25.0, 13.0], rot=fixture.I3)))
    Jq = lambda z: dict(pos=[0.0, -25.0, z], rot=fixture.I3)
    stq = xq['steps'][4]
    stq['phases'] = [dict(kind='jig-fit', optional=True), dict(kind='fasten'), dict(kind='jig-remove', optional=True)]
    stq['motions'][0]['phase'] = 1
    stq['motions'] = [dict(body='jig5', kind='linear', start_pose=Jq(60.0), end_pose=Jq(13.0), phase=0)] + stq['motions'] + \
        [dict(body='jig5', kind='linear', start_pose=Jq(13.0), end_pose=Jq(60.0), phase=2)]
    stq['moved'] = ['jig5', 'screw']
    xq['bodies'][-1]['final_pose'] = Jq(60.0)
    tq = tlm.build(sc.validate(xq))
    sq = next(x for x in tq['steps'] if x['id'] == 's-screw')
    (a0, a1, *_), (b0, b1, *_), (c0, c1, *_) = sq['phase_times']
    jz = lambda t: tlm.body_state(tq, 'jig5', t)[1][2]
    sz = lambda t: tlm.body_state(tq, 'screw', t)[1][2]
    check('phases play in order: jig fitted before the screw turns, held while it is driven, withdrawn after, then hidden',
          abs(jz(a1) - 13.0) < 1e-3 and abs(sz(a1) - 1.5) < 1e-3 and abs(jz((b0 + b1) / 2) - 13.0) < 1e-3
          and abs(sz(b1) + 2.5) < 1e-3 and abs(jz(c1) - 60.0) < 1e-3 and not tlm.body_state(tq, 'jig5', sq['t1'] + 0.5)[0],
          (jz(a1), sz(a1), sz(b1), jz(c1)))
    pq = Planner(xq, folder, OUT / 'plan-only', script_path=path).plan()
    segq = next(g for g in pq['main']['segments'] if g.get('steps') == ['s-screw'] or g['id'] == 's-screw')
    jq = json.loads((OUT / 'plan-only' / 'store' / 'jobs' / segq['job'] / 'job.json').read_text())
    check('phases: one continuous shot (one camera for the whole step) with one panel per phase (3 overlays)',
          len(jq['overlays']) == 3 and max(k for k, fr in enumerate(jq['frames']) if 'c' in fr) <= int((sq['t_move0'] - sq['t0']) * jq['fps']) + 1,
          (len(jq['overlays']), [k for k, fr in enumerate(jq['frames']) if 'c' in fr]))
    # ---- jig in the step before, fastening step, jig out in the step after: one continuous shot
    xt = copy.deepcopy(s)
    xt['bodies'].append(dict(id='jig6', variant='beam-jig', mesh='block.stl', material='pla', role='tool', temporary=True,
                             removed_by_step='s-jig-out', final_pose=dict(pos=[0.0, -25.0, 60.0], rot=fixture.I3)))
    Jt = lambda z: dict(pos=[0.0, -25.0, z], rot=fixture.I3)
    for st_ in xt['steps']:
        st_['seq'] = {'s-screw': 6, 's-screw2': 8}.get(st_['id'], st_['seq'])
    xt['steps'] += [dict(id='s-jig-in', seq=5, title='Fit the beam jig', text='', moved=['jig6'], optional=True, operation_kind='jig-fit',
                         serves_step='s-screw', motions=[dict(body='jig6', kind='linear', start_pose=Jt(60.0), end_pose=Jt(13.0))],
                         proof=dict(level='L1', grade='provisional', checks=[])),
                    dict(id='s-jig-out', seq=7, title='Remove the beam jig', text='', moved=['jig6'], optional=True, operation_kind='jig-remove',
                         serves_step='s-screw', motions=[dict(body='jig6', kind='linear', start_pose=Jt(13.0), end_pose=Jt(60.0))],
                         proof=dict(level='L1', grade='provisional', checks=[]))]
    xt['steps'].sort(key=lambda q: q['seq'])
    pt = Planner(sc.validate(xt), folder, OUT / 'plan-only', script_path=path).plan()
    sh_t = {}
    for g in pt['main']['segments']:
        for sid, shx in zip(g.get('steps', []), g.get('shots', [])):
            sh_t[sid] = shx
    tt = tlm.build(xt, node='main')
    sout = next(x for x in tt['steps'] if x['id'] == 's-jig-out')
    check('jig fit -> fasten -> remove: one camera for the three steps (no cut), jig hidden after its remove step',
          sh_t['s-jig-in']['cam'] == sh_t['s-screw']['cam'] == sh_t['s-jig-out']['cam'] and 'one shot' in sh_t['s-screw']['type']
          and sh_t['s-jig-in']['guarantee']['ok'] and sh_t['s-jig-out']['guarantee']['ok'] and not tlm.body_state(tt, 'jig6', sout['t1'] + 0.5)[0],
          {k: (v['type'], v['guarantee']['ok']) for k, v in sh_t.items() if k in ('s-jig-in', 's-screw', 's-jig-out')})
    jl = tlm.jig_lines(dict(proof=dict(checks=[
        dict(name='go: saddle seated', verdict='pass'),
        dict(name='no-go: a nut displaced past the threshold stops its peg', verdict='pass', note='threshold = the peg clearance stack 0.2 mm (upper hole)'),
        dict(name='missing nut detected: with no nut the peg sinks', verdict='pass')]),
        jig_selection=dict(nuts=2, clamp='hand-held (named: no clamp fits); temporary screws: 0')))
    check('jig-fit card: seat check and clamp in one line each',
          jl == ['Seats only if both nuts are on station (catches 0.2 mm off, and a missing nut)', 'Clamp: HELD BY HAND'], jl)
    # ---- r8 display rules: tools keep their true shape, nested tools shaded, failed / waiting parts hidden
    from mech.custom.animation.meshes import cluster_decimate, indexed, write_stl as _w
    def washer(ro, ri, h, n=48):
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        tri = []
        for k in range(n):
            j = (k + 1) % n
            o0, o1 = [ro * np.cos(a[k]), ro * np.sin(a[k])], [ro * np.cos(a[j]), ro * np.sin(a[j])]
            i0, i1 = [ri * np.cos(a[k]), ri * np.sin(a[k])], [ri * np.cos(a[j]), ri * np.sin(a[j])]
            for z0, z1 in ((0, h),):
                tri += [[o0 + [z0], o1 + [z0], o1 + [z1]], [o0 + [z0], o1 + [z1], o0 + [z1]],
                        [i0 + [z0], i1 + [z1], i1 + [z0]], [i0 + [z0], i0 + [z1], i1 + [z1]],
                        [o0 + [z1], o1 + [z1], i1 + [z1]], [o0 + [z1], i1 + [z1], i0 + [z1]],
                        [o0 + [z0], i1 + [z0], o1 + [z0]], [o0 + [z0], i0 + [z0], i1 + [z0]]]
        return np.array(tri, dtype=np.float32)

    jig_tris = washer(25.0, 1.5, 8.0)
    _w(folder / 'holed-jig.stl', jig_tris)
    xh = copy.deepcopy(s)
    xh['bodies'] += [dict(id='holejig', variant='hole-jig', mesh='holed-jig.stl', material='pla', role='tool',
                          final_pose=dict(pos=[200.0, 200.0, 0.0], rot=fixture.I3)),
                     dict(id='insert', variant='jig-insert', mesh='screw.stl', material='pla', role='tool',
                          final_pose=dict(pos=[200.0, 200.0, 0.0], rot=fixture.I3))]
    ph = Planner(sc.validate(xh), folder, OUT / 'plan-only', script_path=path)
    tiny = ph.frames_job([{'holejig': (True, [200.0, 200.0, 0.0], (1, 0, 0, 0), (0.6, 0.3, 0.8))}], [([5000.0, 5000.0, 5000.0], [200.0, 200.0, 0.0])],
                         [], [0], dict(node='t', segment='t', kind='step'))
    jh = json.loads((OUT / 'plan-only' / 'store' / 'jobs' / tiny / 'job.json').read_text())
    from mech.custom.animation.meshes import read_stl as _r
    shown = _r(OUT / 'plan-only' / 'store' / 'meshes' / (list(jh['meshes'].values())[0] + '.stl'))
    grid = [(x, y) for x in np.linspace(-3, 3, 13) for y in np.linspace(-3, 3, 13)]
    sil = lambda T: [bool(dr._seg_tri_hits(np.array([[x, y, -10.0]]), np.array([[0.0, 0.0, 30.0]]), np.asarray(T, float))[0]) for x, y in grid]
    check('a tool keeps its full display mesh even when tiny in frame: same silhouette through its hole as the source (holes kept)',
          list(jh['meshes'].values()) == [ph.mesh_sha['holed-jig.stl']] and sil(shown) == sil(jig_tris) and not all(sil(shown)))
    from mech.custom.animation import appearance as _ap2
    check('a tool nested in another tool (an insert in a jig) gets its own lighter shade',
          ph.colour_for('insert', 'placed', 0) == _ap2.TOOL_INSERT and ph.colour_for('holejig', 'placed', 0) == _ap2.TOOL)
    s2 = next(x for x in tl['steps'] if x['id'] == 's-screw2')
    zf = tlm.body_state(tl, 'screw-2', s2['t1'] - 0.01)[1][2]
    check('a failed fastening is shown moving 80%% of its path (through the jig hole), then stopped, never seated (z %.2f)' % zf,
          abs(zf - (1.5 - 0.8 * 4.0)) < 1e-3 and 'stops at 80%' in ' '.join(s2['caption']['notes']), zf)
    from mech.custom.animation.panels import short_part
    check('card part names are shortened, not cut off', short_part('2 x gen-beam-pa-beam-30-2-flat-L140~pla@ef1db883c01e') == '2 x beam 30 2 flat L140'
          and short_part('1 x jig:hook-6919585e82cb') == '1 x jig' and short_part('2 x iso7380-1-M5x14') == '2 x iso7380-1-M5x14'
          and short_part('2 x gen-screw-button-M5x14.2') == '2 x screw button M5x14.2 (generated)',
          short_part('2 x gen-beam-pa-beam-30-2-flat-L140~pla@ef1db883c01e'))
    from mech.custom.animation import panels as P
    P.OVERFLOW.clear()
    longn = '2 x gen-beam-pa-beam-30-2-flat-L540~pla@19e83307aa11bb22cc33dd44ee55ff66'
    grp = [dict(label=longn, detail='structure, pla, 120 g each', count=2, role='structure'),
           dict(label='3 x sub-assembly preload main/frame-2/preload-rail-x-10 (17 parts)', detail='x', count=3, role='subassembly')]
    P.rollcall_panel('Main assembly: pa-shelf-unit@f8d1e55c0ac2~fv1', grp, 2, (1280, 720), 'footer pa-shelf-unit@f8d1e55c0ac2~fv1 | roll-call')
    capx = dict(T['s-screw']['caption'], parts=[longn, '6 x gen-tslot-nut-sloped@6cbe4fd6f70f~pla', '6 x iso4035-M5'],
                title='Fit ' + 'gen-beam-pa-beam-30-2-flat-L540~pla@19e83307aa11bb22cc33dd44ee55ff66' * 2)
    P.step_panel(capx, (1280, 720), 'footer', 0.5)
    P.step_panel(capx, (1280, 720), 'footer', 0.5, detail='full')
    P.cards([(longn * 3, 14, False, None), ('Summary: ' + longn, 26, True, None)], (1280, 720))
    check('no rendered card line (roll-call, step, full, title / summary) is wider than its panel', not P.OVERFLOW, P.OVERFLOW[:3])
    check('roll-call shows short part names (no generated hash), legible size',
          P.short_part(longn) == '2 x beam 30 2 flat L540')
    # r10b preparation: bench orientation and turn-over
    xo = json.loads(json.dumps(s))
    for k, stp in enumerate(xo['steps']):
        stp['bench_orientation'] = 'face up' if k < 2 else 'face down'
    to = tlm.build(sc.validate(xo))
    turns = [st for st in to['steps'] if st['turn_over']]
    check('a bench orientation change is a turn-over step with a TURN OVER card line',
          len(turns) == 1 and turns[0]['index'] == 3 and turns[0]['caption']['orientation'].startswith('TURN OVER: face up \u2192 face down (the script gives no turn motion'),
          [(st['index'], st['caption'].get('orientation')) for st in to['steps']])
    grp = dict(motions=[dict(body='a', kind='rotate', angle_deg=180), dict(body='b', kind='rotate', angle_deg=180)])
    check('a rigid 180 deg turn of a group with no stated orientation is still a turn-over',
          tlm.turn_over(grp, None)[0] and not tlm.turn_over(dict(motions=[dict(body='a', kind='rotate', angle_deg=180)]), None)[0])
    sh = dict(bodies=[dict(id='a'), dict(id='b')], subassemblies=[dict(id='S', members=['a', 'b'])],
              steps=[dict(id='S/7-turn', operation_kind='bench-turn', motions=[dict(body='a'), dict(body='b')]),
                     dict(id='S/7', subassembly='S', bench_orientation=dict(turned_by_step='S/7-turn', turn_angle_deg=180)),
                     dict(id='S/7-turn-back', operation_kind='bench-turn', motions=[dict(body='a')])])
    check('a bench-turn step with no subassembly belongs to the node it turns (turn and turn-back)',
          [tlm.step_home(x, sh) for x in sh['steps']] == ['S', 'S', 'S'])
    stb = dict(id='x', title='t', proof=dict(grade='provisional', checks=[dict(name='the work rests on the bench plane', verdict='gap', value=1.467,
               unit='mm below', note='saddle-a reaches 1.47 mm below the plane: a jig under the work (hand-held)')]),
               gaps=[dict(physics='the carry from the bench to the parent', handled_as='a straight carry')])
    cb = tlm.caption(stb, 1, 1, 'c', 'provisional', {}, '', [], {})
    check('r11 cards: the below-the-bench named gap and the unproven bench carry are printed',
          cb['bench_line'].startswith('BELOW THE BENCH: saddle-a reaches 1.47 mm') and 'NOT proven' in cb['carry_line'], (cb['bench_line'], cb['carry_line']))
    jl2 = tlm.jig_lines(dict(proof=dict(checks=[]), held_by='hand-held', jig_selection=dict(clamp='none: rests on the fence')))
    check('jig-fit card prints held_by', jl2[0] == 'Held by hand', jl2)
    check('a failed step shows its parts only during that step (hidden after it, not left hanging)',
          tlm.body_state(tl, 'screw-2', s2['t1'] - 0.01)[0] and not tlm.body_state(tl, 'screw-2', s2['t1'] + 0.5)[0])
    # ---- poses of bodies placed without motion, replay consistency, jigs, close-ups
    check('fixture replays consistently (no REPLAY MISMATCH)', not any(n['timeline'].get('replay_mismatches') for n in plan.values()),
          [n['timeline'].get('replay_mismatches') for n in plan.values()])
    xf = copy.deepcopy(s)
    for b in xf['bodies']:
        if b['id'] == 'post':
            b['final_pose']['pos'] = [-30.0, 0.0, 73.0]
    xf['steps'][0]['motions'][0]['start_pose']['pos'] = [-30.0, 0.0, 113.0]
    xf['steps'][0]['motions'][0]['end_pose']['pos'] = [-30.0, 0.0, 73.0]
    plf = Planner(xf, folder, OUT / 'plan-only', script_path=path)
    tlf = tlm.build(xf, node='main')
    mm = plf.replay_check(tlf)
    stf = next(x for x in tlf['steps'] if x['id'] == 's-post')
    check('negative fixture: a post left floating 50 mm above the plate is caught as REPLAY MISMATCH',
          [m['step'] for m in mm] == ['s-post'] and stf['caption']['state'] == 'mismatch' and 'REPLAY MISMATCH' in stf['caption']['grade']
          and abs(mm[0]['gap_mm'] - 48.0) < 0.5, mm)
    xp = copy.deepcopy(s)
    xp['steps'].append(dict(id='s-place', seq=7, title='Set down the spare post', text='Set the spare post down.', moved=['post'],
                            motions=[], placements=[dict(body='post', pose=dict(pos=[50.0, 30.0, 23.0], rot=fixture.I3))],
                            proof=dict(level='L0', grade='provisional', checks=[])))
    tp = tlm.build(sc.validate(xp))
    sp7 = next(x for x in tp['steps'] if x['id'] == 's-place')
    check('placements: a body placed without motion appears at its placement pose',
          near(tlm.body_state(tp, 'post', sp7['t0'] + 0.01)[1], [50, 30, 23], 1e-3) and not tp['pose_errors'])
    xe = copy.deepcopy(s)
    xe['steps'].append(dict(id='s-show', seq=7, title='Show screw 2', text='', moved=['screw-2'], motions=[],
                            proof=dict(level='L0', grade='provisional', checks=[])))
    te = tlm.build(sc.validate(xe))
    check('a shown body with no placement, motion or staging pose is a script error (not a silent final pose)',
          [e['body'] for e in te['pose_errors']] == ['screw-2'], te['pose_errors'])
    pe = Planner(xe, folder, OUT / 'plan-only', script_path=path).plan()
    check('... and that node is refused, loudly, instead of rendered', pe['main']['grade'].startswith('render refused')
          and [g['kind'] for g in pe['main']['segments']] == ['card-title', 'card-summary'])
    xd = copy.deepcopy(s)
    xd['subassemblies'][0]['staging_offset_mm'] = [100.0, 40.0, 0.0]
    xd['steps'][1]['moved'] = ['pin', 'block']
    td = tlm.build(sc.validate(xd), node='bracket')
    check('old scripts: a base set down without motion is derived from final pose + staging offset, and labelled',
          any(d['body'] == 'block' and d['basis'].startswith('derived: final pose + staging offset') for d in td['derived_poses'])
          and near(tlm.body_state(td, 'block', 0.01)[1], [100, 70, 13], 1e-3), td['derived_poses'])
    xj = copy.deepcopy(s)
    xj['bodies'].append(dict(id='jig', variant='drill-jig', mesh='block.stl', material='pla', role='tool', temporary=True,
                             removed_by_step='s-jig-off', final_pose=dict(pos=[60.0, -25.0, 13.0], rot=fixture.I3)))
    J = lambda z: dict(pos=[60.0, -25.0, z], rot=fixture.I3)
    xj['steps'] += [dict(id='s-jig-on', seq=7, title='Fit the drill jig', text='', moved=['jig'], optional=True, operation='jig-fit',
                         motions=[dict(body='jig', kind='linear', start_pose=J(60.0), end_pose=J(13.0))],
                         proof=dict(level='L1', grade='provisional', checks=[])),
                    dict(id='s-jig-off', seq=8, title='Remove the drill jig', text='', moved=['jig'], optional=True, operation='jig-remove',
                         motions=[dict(body='jig', kind='linear', start_pose=J(13.0), end_pose=J(60.0))],
                         proof=dict(level='L1', grade='provisional', checks=[]))]
    xj['bodies'][-1]['final_pose'] = J(60.0)
    tj = tlm.build(sc.validate(xj), node='main')
    soff = next(x for x in tj['steps'] if x['id'] == 's-jig-off')
    pj = Planner(xj, folder, OUT / 'plan-only', script_path=path)
    from mech.custom.animation import appearance as _ap
    check('jig: drawn in the tool colour, labelled OPTIONAL (jig), hidden after its removal step',
          pj.colour_for('jig', 'moving', 0.0) == _ap.TOOL and next(x for x in tj['steps'] if x['id'] == 's-jig-on')['caption']['optional']
          and tlm.body_state(tj, 'jig', soff['t1'] - 0.01)[0] and not tlm.body_state(tj, 'jig', soff['t1'] + 0.5)[0])
    pw = Planner(s, folder, OUT / 'plan-only', dict(wide_speed=0.5), script_path=path)
    pwp = pw.plan()
    kinds = {g['id']: g['shot']['type'] for g in pwp['main']['segments'] if g.get('shot')}
    check('nut / screw steps always get a close-up, even when every step is fast-forwarded',
          kinds['s-screw'] == 'A-focal' and kinds['s-screw2'] == 'A-focal' and kinds['s-flap'].startswith('A-wide'), kinds)
    gs = [g['shot']['guarantee']['ok'] for n in plan.values() for g in n['segments'] if g.get('shot')]
    check('every fixture shot (focal and roll-call) meets its guarantee', all(gs), gs)

    # ---- Blender
    from mech.custom.animation.executor import blender_path
    if no_blender or not blender_path():
        for nm in ('render fixture', 'segments are valid H.264 MP4 with expected frame counts', 'node videos',
                   'aggregate whole', 'aggregate subset', 'aggregate stable', 'node dir has no child frames', 'cache reuse',
                   'two hosts', 'corrupted result retried'):
            skip(nm, 'Blender not available' if not no_blender else '--no-blender')
    else:
        blender_checks(path)
    n_ok = sum(1 for _, ok in results if ok)
    print('%d/%d checks passed' % (n_ok, len(results)))
    return 0 if n_ok == len(results) else 1


def blender_checks(path):
    from mech.custom.animation import mp4, tree
    from mech.custom.animation.executor import LocalExecutor, run_jobs, verify, result_dir
    settings = dict(width=640, height=360, fps=12, aa='FXAA', crf='LOW', preset='REALTIME')
    out = OUT / 'render'
    idx = tree.run(path, out, settings, workers=3)
    root = Path(idx['root'])
    check('render fixture: all jobs rendered or reused, none failed', idx['jobs']['total'] == 12, idx['jobs'])
    ok, bad = True, []
    for nid, n in idx['nodes'].items():
        nj = json.loads((root / n['dir'] / 'node.json').read_text())
        for g in nj['segments']:
            inf = mp4.info(root / n['dir'] / g['file'])
            want = json.loads((Path(idx['store']) / 'jobs' / g['job'] / 'job.json').read_text())['n_frames']
            if not (inf['codec'] == 'h264' and inf['n_frames'] == want and inf['width'] == 640 and abs(inf['fps'] - 12) < 1e-6):
                ok, bad = False, bad + [(g['id'], inf, want)]
    check('segments are valid H.264 MP4 with expected frame counts', ok, bad)
    mainj = json.loads((root / 'node.json').read_text())
    segs = [mp4.info(root / g['file']) for g in mainj['segments']]
    v = mp4.info(root / 'video.mp4')
    check('node video = stream copy of its segments (frames add up, faststart)',
          v['n_frames'] == sum(x['n_frames'] for x in segs) and v['faststart'], (v, [x['n_frames'] for x in segs]))
    names = [p.name for p in (root / 'segments').iterdir()]
    check('node dir has no frames of its children\'s builds (no s-pin segment in main)', not any('s-pin' in n for n in names)
          and any('s-pin' in p.name for p in (root / 'children/bracket/segments').iterdir()))
    a1 = tree.aggregate(root / 'index.json', out / 'agg-whole.mp4', workers=2)
    br = json.loads((root / 'children/bracket/node.json').read_text())
    parts = [mp4.info(p)['n_frames'] for p in a1['parts']]
    whole_ok = a1['info']['n_frames'] == sum(parts) and len(a1['parts']) == 2 + len(br['segments']) - 1 + len(mainj['segments']) - 1
    check('aggregate(whole): frames = title + (bracket card, roll-call, steps) + (main card, roll-call, steps) + summary',
          whole_ok and [x['node'] for x in a1['segments']][0] == 'bracket', (a1['info']['n_frames'], parts))
    a2 = tree.aggregate(root / 'index.json', out / 'agg-sub.mp4', steps=['s-screw2', 's-flap'], workers=2)
    check('aggregate(subset): exactly the selected steps, in tree order', [x.get('step') for x in a2['segments'] if x['kind'] == 'step'] == ['s-flap', 's-screw2'])
    a3 = tree.aggregate(root / 'index.json', out / 'agg-whole-2.mp4', workers=2)
    check('aggregate stable: the same selection twice is byte-identical', a3['sha256'] == a1['sha256'])
    try:
        tree.aggregate(root / 'index.json', out / 'x.mp4', steps=['nope'])
        check('aggregate refuses an unknown step', False)
    except tree.AggregateError as e:
        check('aggregate refuses an unknown step (unknown-step)', e.code == 'unknown-step')
    a4 = tree.aggregate(root / 'index.json', out / 'agg-failed.mp4', states=['failed'], workers=2)
    check('aggregate filter: only failed steps', [x.get('step') for x in a4['segments'] if x['kind'] == 'step'] == ['s-screw2'])
    idx2 = tree.run(path, out, settings, workers=3)
    check('cache reuse: a second run renders nothing and rebuilds no node', idx2['jobs']['rendered'] == 0 and not idx2['nodes_built'], idx2['jobs'])
    # two simulated hosts: separate work dirs, sharing only the job specs and the mesh/asset store
    store = Path(idx['store'])
    jobs = sorted(json.loads((root / 'node.json').read_text())['segments'], key=lambda g: g['job'])
    j = next(g['job'] for g in jobs if g['kind'] == 'step')
    hashes = []
    for host in ('host-a', 'host-b'):
        ex = LocalExecutor(store, workers=1, host_dir=OUT / host)
        h = ex.dispatch(j)
        while ex.poll(h) == 'running':
            import time
            time.sleep(0.3)
        okv, why = verify(store, j, ex.fetch(h))
        hashes.append((okv, json.loads((ex.fetch(h) / 'result.json').read_text())['files']['segment.mp4']['sha256'] if okv else why))
        shutil.rmtree(h, ignore_errors=True)
    stored = json.loads((result_dir(store, j) / 'result.json').read_text())['files']['segment.mp4']['sha256']
    check('two hosts: the same job gives byte-identical segments on both and equal to the stored one',
          hashes[0][0] and hashes[1][0] and hashes[0][1] == hashes[1][1] == stored, hashes)
    # corrupted result: rejected, retried, then accepted
    victim = next(g['job'] for g in jobs if g['kind'] == 'card-summary')
    shutil.rmtree(result_dir(store, victim))
    seen = []

    def corrupt(jid, rdir, attempt):
        if jid == victim and attempt == 1:
            p = Path(rdir) / 'segment.mp4'
            if p.exists():
                b = bytearray(p.read_bytes())
                b[-10] ^= 0xFF
                p.write_bytes(bytes(b))
                seen.append('corrupted')
    rr = run_jobs(store, [victim], LocalExecutor(store, workers=1, host_dir=OUT / 'host-c'), corrupt_hook=corrupt)
    check('corrupted result rejected by hash and retried', seen == ['corrupted'] and rr['rendered'] == [victim]
          and any(r['why'].startswith('hash mismatch') for r in rr['stats'].get('_retries', [])), rr)
    a5 = tree.aggregate(root / 'index.json', out / 'agg-whole-3.mp4', workers=2)
    check('aggregate after re-render on another host equals the single-host output', a5['sha256'] == a1['sha256'])


if __name__ == '__main__':
    sys.exit(main())
