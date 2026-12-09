"""
@module mech.mech_step_proof_selftest

asi-2 / asi-2a / cft-5 (EMBEDDED_PLAN_SET_REVIEW_R1 R-4, R-5): the step proof engine on the real B-rep through headless
FreeCAD (custom/freecad/assembly_worker.py), hand cases first, then the cube cubby step by step. SKIPS, named, when the
FreeCAD bundled python is absent (the plain selftests never need FreeCAD).

Hand cases (every number by hand):
  1 a peg d 9.8 in a 10 mm hole through a 50 x 50 x 10 plate, inserted along the hole axis from 30 mm above: the exact
    swept volume meets the plate in 0 mm3 -> clear;
  2 the same peg approached SIDEWAYS (along +x, 60 mm): it must pass through the plate -> blocked, and the blocking
    part is named (the plate);
  3 a panel 100 x 4 x 40 captured in the slots of two channels, with both slot ends CLOSED by two end bars: every one
    of the six axis directions is blocked (the panel placed after its capture is closed fails), each naming a part;
    with one end bar absent the panel slides in along the slot axis;
  4 two 10 mm cubes 0.1 mm apart: common 0, distance 0.1, no contact; a 20 x 20 x 20 block on a 100 x 100 x 10 plate:
    common 0, ONE planar contact of 20 x 20 = 400 mm2 (cft-5);
  5 the swept volume of a 10 x 20 x 30 box moved 50 mm along x = (10 + 50) x 20 x 30 = 36 000 mm3;
  6 support polygon by hand, down = -z: a plate 100 x 100 x 10 (density as a 1 g/mm3 knob: 100 000 g, COM
    (50, 50, 5)) and a 20 x 20 x 100 post on it at x 70..90: post 40 000 g, COM (80, 50, 60); combined COM x =
    (100 000 x 50 + 40 000 x 80) / 140 000 = 58.571; the support is the plate's bottom (0..100), margin =
    min(58.571, 100 - 58.571, 50, 50) = 41.429 mm; the post moved to overhang at x 150..170 (COM x 160) on its own
    floor-standing... instead lifted off the floor and cantilevered, combined COM x = (5e6 + 40 000 x 160) / 140 000 =
    81.429 -> margin 18.571, still stable; with a 400 000 g post at x 160: COM x = (5e6 + 6.4e7) / 500 000 = 138 ->
    margin -38 mm, NOT stable.
Then the cubby (generator 'cubby', defaults, 49 instances): every step through its kind's woven solution, printed step
by step with its level, grade and run time; the motion script written and accepted by the animation validator.

  PYTHONPATH=.:modules python3 -m mech.mech_step_proof_selftest
"""
import contextlib
import copy
import io
import json
import os
import sys
import time
import types

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
SKIP = '\033[93mSKIP\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def close(a, b, tol):
    return a is not None and b is not None and abs(a - b) <= tol


from mech.custom import assembly_geometry as ag  # noqa: E402

ok, why = ag.freecad_available()
if not ok:
    print('%s: mech_step_proof_selftest needs FreeCAD: %s' % (SKIP, why))
    print('0/0 checks passed (skipped: no FreeCAD)')
    sys.exit(0)

from mech.custom import assembly_proof as ap  # noqa: E402

w = ag.worker()
I3 = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
t0 = time.time()


def specs(d):
    keys = {}
    for name, sp in d.items():
        keys[name] = ag.spec_key(sp)
    w('build', specs={keys[n]: d[n] for n in d}, cache_dir=os.path.join(ag.DEFAULT_ROOT, 'selftest-parts'))
    return keys


print('== 1-2. peg in a hole ==')
plate_hole = dict(kind='cut', base=dict(kind='box', size=[50, 50, 10], origin=[-25, -25, 0]),
                  tool=dict(kind='cylinder', r=5.0, h=12, origin=[0, 0, -1]))
peg = dict(kind='cylinder', r=4.9, h=20, origin=[0, 0, 0])
K = specs(dict(plate=plate_hole, peg=peg))
w('place', bodies=dict(plate=dict(key=K['plate'], pos=[0, 0, 0], rot=I3), peg=dict(key=K['peg'], pos=[0, 0, -5], rot=I3)))
fin = w('pairs', pairs=[['peg', 'plate']], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM)[0]
check('the peg at its final pose (through the hole, 0.1 mm radial clearance) does not interfere: common %.3g mm3'
      % fin['common_mm3'], fin['common_mm3'] <= ag.VOL_TOL_MM3)
ax = w('sweep', body='peg', vec=[0, 0, -30], obstacles=['plate'], vol_tol=ag.VOL_TOL_MM3, full=True)
check('inserted along its axis from 30 mm above: the exact swept volume meets the plate in 0 mm3 (clear)',
      ax['volumes'].get('plate', 0.0) <= ag.VOL_TOL_MM3, str(ax['volumes']))
sd = w('sweep', body='peg', vec=[60, 0, 0], obstacles=['plate'], vol_tol=ag.VOL_TOL_MM3, full=True)
check('the same peg approached sideways (60 mm along +x) is blocked, and the blocking part is named: plate (%.1f mm3)'
      % sd['volumes'].get('plate', 0.0), sd['volumes'].get('plate', 0.0) > 100.0, str(sd['volumes']))

print('== 3. a captured panel after its capture is closed ==')
chan = dict(kind='cut', base=dict(kind='box', size=[100, 10, 10], origin=[0, 0, 0]),
            tool=dict(kind='box', size=[102, 4.4, 5], origin=[-1, 2.8, 5.01]))
bar = dict(kind='box', size=[5, 10, 60], origin=[0, 0, 0])
panel = dict(kind='box', size=[100, 4, 40], origin=[0, 0, 0])
K.update(specs(dict(chan=chan, bar=bar, panel=panel)))
# channels at z 0..10 (slot up) and an upside-down one at z 45..55 (slot down); the panel (z 10-5 .. 50) in both slots
flip = [[1, 0, 0], [0, -1, 0], [0, 0, -1]]
w('place', bodies={'chan-lo': dict(key=K['chan'], pos=[0, 0, 0], rot=I3),
                   'chan-hi': dict(key=K['chan'], pos=[0, 10, 55.02], rot=flip),
                   'end-a': dict(key=K['bar'], pos=[-5, 0, -2], rot=I3),
                   'end-b': dict(key=K['bar'], pos=[100, 0, -2], rot=I3),
                   'panel': dict(key=K['panel'], pos=[0, 3, 7.51], rot=I3)})
cl = w('pairs', pairs=[['panel', o] for o in ('chan-lo', 'chan-hi', 'end-a', 'end-b')], vol_tol=ag.VOL_TOL_MM3,
       contact_tol=ag.CONTACT_TOL_MM)
check('the panel sits in both slots without interference (0.2 mm a side, 0.01 mm above the slot floor)',
      all(r['common_mm3'] <= ag.VOL_TOL_MM3 for r in cl), str([(r['b'], r['common_mm3']) for r in cl]))
blocked = {}
for d in ([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]):
    r = w('sweep', body='panel', vec=[-x * 200 for x in d], obstacles=['chan-lo', 'chan-hi', 'end-a', 'end-b'],
          vol_tol=ag.VOL_TOL_MM3)
    blocked[tuple(d)] = sorted(o for o, v in r['volumes'].items() if v > ag.VOL_TOL_MM3)
check('with both slot ends closed every one of the six removal directions is blocked, each naming a part: %s'
      % {k: v for k, v in blocked.items()}, all(blocked.values()), str(blocked))
r = w('sweep', body='panel', vec=[-200, 0, 0], obstacles=['chan-lo', 'chan-hi', 'end-a'], vol_tol=ag.VOL_TOL_MM3)
check('with end-b absent the panel slides in along the slot axis (from +x): clear',
      all(v <= ag.VOL_TOL_MM3 for v in r['volumes'].values()), str(r['volumes']))

print('== 4. contact (cft-5) ==')
cube = dict(kind='box', size=[10, 10, 10], origin=[0, 0, 0])
plate = dict(kind='box', size=[100, 100, 10], origin=[0, 0, 0])
block = dict(kind='box', size=[20, 20, 20], origin=[0, 0, 0])
K.update(specs(dict(cube=cube, plate100=plate, block=block)))
w('place', bodies={'c1': dict(key=K['cube'], pos=[0, 0, 0], rot=I3), 'c2': dict(key=K['cube'], pos=[10.1, 0, 0], rot=I3),
                   'base': dict(key=K['plate100'], pos=[0, 0, 0], rot=I3),
                   'blk': dict(key=K['block'], pos=[40, 40, 10], rot=I3)})
r1, r2 = w('pairs', pairs=[['c1', 'c2'], ['blk', 'base']], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM)
check('two cubes 0.1 mm apart: common 0, distance 0.100 mm, no contact', r1['common_mm3'] <= ag.VOL_TOL_MM3 and
      close(r1['dist_mm'], 0.1, 1e-9) and not r1['contacts'], str(r1))
check('a 20 x 20 block on a plate: common 0 and one planar contact of 400 mm2 (got %.6g)' % r2.get('contact_area_mm2', 0),
      r2['common_mm3'] <= ag.VOL_TOL_MM3 and len(r2['contacts']) == 1 and close(r2['contact_area_mm2'], 400.0, 1e-6),
      str(r2))

print('== 5. swept volume ==')
K.update(specs(dict(box=dict(kind='box', size=[10, 20, 30], origin=[0, 0, 0]))))
w('place', bodies={'bx': dict(key=K['box'], pos=[0, 0, 0], rot=I3)})
sv = w('swept_volume', body='bx', vec=[50, 0, 0])
check('the swept volume of a 10 x 20 x 30 box moved 50 mm along x is (10 + 50) x 20 x 30 = 36000 mm3 (got %.6g)'
      % sv['volume_mm3'], close(sv['volume_mm3'], 36000.0, 1e-6) and sv['valid'])

print('== 6. support polygon (down = -z) ==')
K.update(specs(dict(p100=dict(kind='box', size=[100, 100, 10], origin=[0, 0, 0]),
                    post=dict(kind='box', size=[20, 20, 100], origin=[0, 0, 0]))))


def fake_geo(post_x, post_z, post_mass):
    w('place', bodies={'P': dict(key=K['p100'], pos=[0, 0, 0], rot=I3),
                       'Q': dict(key=K['post'], pos=[post_x, 40, post_z], rot=I3)})
    return dict(bodies=dict(P=dict(variant='p', mass_g=100000.0, com_world_mm=[50, 50, 5], pos=[0, 0, 0], rot=I3),
                            Q=dict(variant='q', mass_g=post_mass, com_world_mm=[post_x + 10, 50, post_z + 50],
                                   pos=[post_x, 40, post_z], rot=I3)),
                variants=dict(p=dict(bbox_mm=[0, 0, 0, 100, 100, 10]), q=dict(bbox_mm=[0, 0, 0, 20, 20, 100])))


s1 = ap.stability(fake_geo(70, 10, 40000.0), ['P', 'Q'], [0, 0, -1], w)
check('post on the plate: combined COM x 58.571, support = the plate bottom, margin 41.429 mm, stable (got %s, %s)'
      % (s1['com_mm'][0], s1['margin_mm']), close(s1['com_mm'][0], 58.571, 1e-3) and close(s1['margin_mm'], 41.429, 1e-3)
      and s1['stable'] and s1['support'] == ['P'])
s2 = ap.stability(fake_geo(150, 10, 40000.0), ['P', 'Q'], [0, 0, -1], w)
check('the same post cantilevered at x 150..170 (off the floor): COM x 81.429, margin 18.571, still stable (got %s, %s)'
      % (s2['com_mm'][0], s2['margin_mm']), close(s2['com_mm'][0], 81.429, 1e-3) and close(s2['margin_mm'], 18.571, 1e-3)
      and s2['stable'])
s3 = ap.stability(fake_geo(150, 10, 400000.0), ['P', 'Q'], [0, 0, -1], w)
check('a 400 kg post there: COM x 138, margin -38 mm, NOT stable (got %s, %s)' % (s3['com_mm'][0], s3['margin_mm']),
      close(s3['com_mm'][0], 138.0, 1e-3) and close(s3['margin_mm'], -38.0, 1e-3) and not s3['stable'])
print('     hand cases: %.1f s' % (time.time() - t0))

print('== the FreeCAD these results were made with (iwd-7e) ==')
eng = ag.freecad_install()
check('the install is named: FreeCAD %s (%s), found by %s, python %s' % (eng['version'], eng['revision'], eng['found_by'],
                                                                           eng['python']),
      eng['tool'] == 'freecad' and eng['version'].count('.') == 2 and eng['found_by'] and eng['python'] == ag.freecad_python()[0])
check('its version is the one the running worker reports, not a recorded one',
      eng['version'] == '.'.join(str(x) for x in w('version')['version'][:3]))

print('== 7. the cube cubby, step by step ==')
from polariNoCode.analysis_calls import call_analysis  # noqa: E402

with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
    from mech.custom import extrusion_rows as ops
    from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS
    from mech.mech_motion_seed import mech_seed_pairs
    m = types.SimpleNamespace(objectTables={}, idList=[])
    for c, rows in CORE.objectTables.items():
        m.objectTables[c] = dict(rows)
    for n, _c, rows in mech_seed_pairs():
        if n in ('AnalysisDefinition', 'SolutionDefinition', 'MechMaterialOption', 'MechPartFamily', 'DimensionSource',
                 'ManufacturingCapability', 'ManufacturingLimit'):
            m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
    m.objectTables['MechPartVariant'] = {v['name']: types.SimpleNamespace(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
    m.objectTables['MechFeature'] = {f['name']: types.SimpleNamespace(**copy.deepcopy(f)) for f in SEED_FEATURES}
    ops.extrusion_refresh(m)
    cub = call_analysis(m, 'mech-parametric-assembly', dict(generator='cubby'))
A = cub['assembly']
out_dir = os.path.join(ag.DEFAULT_ROOT, 'selftest-cubby')      # never the hand-off script the animation reads
t1 = time.time()
r = ap.prove_assembly(m, A, out_dir)
t_run = time.time() - t1
check('the cubby proof ran (geometry, geometric order, every step woven): %s' % (r.get('error') or 'ok'), r.get('ok'))
if r.get('ok'):
    S = r['summary']
    print('     %d steps, %d units, %d bodies; computed %d, reused %d; run %.1f s (geometry %.1f s, order %.1f s, steps '
          '%.1f s)' % (S['steps'], S['units'], S['bodies'], S['computed'], S['reused'], t_run, S['seconds']['geometry'],
                       S['seconds']['order'], S['seconds']['steps']))
    times = {t['step']: t['seconds'] for t in r['timings']}
    for st_ in r['script']['steps']:
        bad = [c['name'] for c in st_['proof']['checks'] if c['verdict'] == 'fail']
        print('     %3d %-26s %-44s %-24s %-11s %5.2f s %s' % (
            st_['seq'], st_['id'], st_['title'][:44], st_['proof']['level'][:24], st_['proof']['grade'],
            times.get(st_['id'], 0.0), ('FAIL: ' + ', '.join(bad)) if bad else ''))
    check('the motion script was written and the animation validator accepts it: %s' % r['path'],
          os.path.exists(r['path']) and not r['rejected'], r['rejected'])
    check('the order is feasible: every step has a clear swept path', all(
        c['verdict'] == 'pass' for st_ in r['script']['steps'] for c in st_['proof']['checks']
        if c['name'] == 'insertion path (swept B-rep)'))
    inter = [st_['id'] for st_ in r['script']['steps'] for c in st_['proof']['checks']
             if c['name'] == 'final-pose interference' and c['verdict'] == 'fail']
    check('FINDING kept, not hidden: the side panels\' corners overlap the corner cubes (%d steps fail final-pose '
          'interference, 99.5 mm3 each); those steps are graded invalid' % len(inter),
          all(st_['proof']['grade'] == 'invalid' for st_ in r['script']['steps'] if st_['id'] in inter))
    r2 = ap.prove_assembly(m, A, out_dir)
    check('a re-run with unchanged inputs recomputes nothing (every step found by its input hash): reused %d of %d'
          % (r2['summary']['reused'], r2['summary']['steps']), r2['summary']['computed'] == 0)
    check('the final whole-assembly mobility is 0 (dof_solver)', S['final']['mobility'] == 0, str(S['final']['mobility']))
    r3 = ap.assembly_step_proof(m, A, out_dir)
    check('the step proof result names the FreeCAD that made it (and keeps the script out of the answer)',
          r3.get('ok') and r3.get('engine') == eng and 'script' not in r3, str(r3.get('engine') or r3.get('error')))
    recs = [json.loads(ap._g(x, 'engine_versions_json') or '{}') for x in m.objectTables['MechAssemblyRun'].values()
            if str(ap._g(x, 'name') or '').startswith('asm-proof:')]
    check('every stored step record keeps the FreeCAD that computed it (%d records), so a reused step still says which'
          % len(recs), recs and all(x.get('freecad') == eng['version'] and 'freecad_row' in x for x in recs),
          str(recs[:1]))
    print('== 7b. the same records as if another FreeCAD had made them: reused, queued, recomputed beside ==')
    from mech.custom import proof_recompute as rc
    from simulationLocks.runner import pump_queue
    from simulationLocks.sim_queue import queue_list
    for k_, v_ in dict(db=None, dynamicClasses={}, objectTyping=[]).items():
        if not hasattr(m, k_):
            setattr(m, k_, v_)
    T = m.objectTables['MechAssemblyRun']
    proofs_ = [k_ for k_, x in T.items() if str(ap._g(x, 'name') or '').startswith('asm-proof:')]
    for k_ in proofs_:                                  # test setup only: these records now name an older FreeCAD
        v_ = json.loads(T[k_]['engine_versions_json'])
        T[k_]['engine_versions_json'] = json.dumps(dict(v_, freecad='0.21.2'))
    dump = lambda: json.dumps({k_: T[k_] for k_ in proofs_}, sort_keys=True, default=str)
    olds = dump()
    r4 = ap.prove_assembly(m, A, out_dir)
    S4 = r4['summary']
    q4 = [e for e in queue_list(m) if e['simKind'] == rc.KIND]
    check('the proof still reuses every step (computed %d) and says %d of %d were made by another FreeCAD'
          % (S4['computed'], S4['reused_from_another_freecad'], S4['reused']),
          S4['computed'] == 0 and S4['reused_from_another_freecad'] == S4['reused'] == S4['steps'])
    check('it queues one recompute and runs nothing: %s' % (S4['recompute'] or {}).get('entry'),
          (S4['recompute'] or {}).get('scheduled') and len(q4) == 1 and q4[0]['state'] == 'queued'
          and len(T) == len(proofs_) and dump() == olds, str(S4['recompute']))
    t5 = time.time()
    pq = pump_queue(m)
    res = pq.get('result') or {}
    check('the pump recomputes them under FreeCAD %s: %d rows written beside, %d held, %d failed, %.1f s'
          % (res.get('freecad'), res.get('written', 0), len(res.get('held', [])), len(res.get('failed', [])),
             time.time() - t5), pq.get('ok') and res.get('written') == len(proofs_) and not res.get('failed'),
          str(pq)[:600])
    check('every record stored before is unchanged, byte for byte', dump() == olds)
    same = lambda a, b: (a['grade'], a['level'], [(c['name'], c['verdict']) for c in json.loads(a['checks_json'])]) == \
        (b['grade'], b['level'], [(c['name'], c['verdict']) for c in json.loads(b['checks_json'])])
    pairs = [(T[k_], rc.pick(rc.records_of(m, T[k_]['inputs_sha256']), eng['version'])[0]) for k_ in proofs_]
    check('each recompute is the served record now, names the row it recomputes, and agrees with it (grade, level, '
          'every check verdict)', all(b['name'] == a['name'] + '@freecad-' + eng['version'] and same(a, b)
                                      and rc.versions(b)['recompute_of'] == a['name'] for a, b in pairs),
          str([(a['name'], b['name'], a['grade'], b['grade']) for a, b in pairs if not same(a, b)][:3]))
    r5 = ap.prove_assembly(m, A, out_dir)
    S5 = r5['summary']
    check('the next proof computes nothing, finds nothing from another FreeCAD and queues nothing',
          S5['computed'] == 0 and S5['reused_from_another_freecad'] == 0 and S5['recompute'] is None
          and S5['grades'] == S['grades'], str((S5['computed'], S5['reused_from_another_freecad'], S5['recompute'])))
    g3 = ag.assembly_geometry(m, A, out_dir)
    check('the geometry result names it too', g3.get('ok') and g3.get('engine') == eng, str(g3.get('engine') or g3.get('error')))
    print('== 8. the script itself, replayed in the renderer\'s frame ==')
    from mech.custom import assembly_motion as am
    sc = json.load(open(r['path']))
    check('every base step states where its body is (placements), in the frame of the motions',
          all(st_.get('placements') for st_ in sc['steps'] if not st_.get('motions') and st_.get('moved')),
          str([st_['id'] for st_ in sc['steps'] if not st_.get('motions') and st_.get('moved') and not st_.get('placements')][:3]))
    rp = am.replay_contacts(r['path'], w)
    check('replay: at the end of each step every moved body touches (within %g mm) a part it joins, at the poses the '
          'script states: %d checked, %d failed' % (rp['tol_mm'], rp['checked'], len(rp['failed'])),
          rp['ok'] and rp['checked'] > 20, str(rp['failed'][:3]))
    bad = json.loads(json.dumps(sc))
    tgt = next(st_ for st_ in bad['steps'] if st_.get('motions') and st_.get('joins'))
    for mo in tgt['motions']:
        mo['end_pose']['pos'][2] += 50.0
    tmp = os.path.join(os.path.dirname(r['path']), 'motion.tampered.json')
    json.dump(bad, open(tmp, 'w'))
    rb = am.replay_contacts(tmp, w)
    os.remove(tmp)
    check('negative control: the same script with one step\'s end poses lifted 50 mm fails the replay at that step '
          '(%s)' % tgt['id'], not rb['ok'] and any(f_['step'] == tgt['id'] for f_ in rb['failed']), str(rb['failed'][:2]))
print('== 9. the solid fastening jig (screw-head holes, external references) on a small fixture (r8) ==')
import importlib  # noqa: E402


def _machine_pairs(module):
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), module, 'polari-app.json')
    if not os.path.exists(path):
        return None
    mod, _, attr = (json.load(open(path)).get('seedPairs') or '').partition(':')
    return list(getattr(importlib.import_module(mod), attr))


MACH = [_machine_pairs(x) for x in ('voron', 'shopprofiles')]
if None in MACH:
    print('%s: the machine modules (voron, shopprofiles) are not present: the small shelf cannot be tiled' % SKIP)
    ag.close_worker()
    print()
    print('%d/%d checks passed' % (sum(_results), len(_results)))
    sys.exit(0)
C1 = 'novalabs-prusa-core-one-fdm'
with contextlib.redirect_stdout(io.StringIO()):
    for n, cls, rows in MACH[0] + MACH[1]:
        if n in ('ManufacturingCapability', 'ManufacturingLimit', 'AccessProfile', 'ToolAccess'):
            m.objectTables.setdefault(n, {}).update({r['name']: cls(**r) for r in rows if r['name'] not in
                                                     m.objectTables.get(n, {})})
    sm = call_analysis(m, 'mech-parametric-assembly', dict(generator='shelf-unit', width_mm=300.0, depth_mm=200.0,
                                                            height_mm=300.0, levels=2, tile_capability=C1,
                                                            split_capability=C1))
check('the small shelf (300 x 200 x 300, 2 levels) generates', bool(sm.get('assembly')), str(sm.get('error'))[:300])
SA = sm.get('assembly')
ss = ap.session(m, SA, os.path.join(ag.DEFAULT_ROOT, 'selftest-saddle'), jigs='solid')
ch = ss['geo']['model'].get('saddle_choice') or {}
check('a small shelf (300 x 200 x 300, 2 levels): a solid jig is chosen for at least one join against what is there '
      'when its screws are driven (%d of %d joins)' % (sum(1 for v in ch.values() if v['chosen']), len(ch)),
      ss['ok'] and any(v['chosen'] for v in ch.values()), str({k: v['tried'][-1:] for k, v in list(ch.items())[:2]}))
tb = {k: b for k, b in ss['geo']['model']['bodies'].items() if b['role'] == 'tool'}
sgc = {}
for k, b in tb.items():
    if b.get('saddle_group'):
        sgc.setdefault(b['saddle_group'], []).append(k)
check('one solid part: every jig is exactly ONE tool body (no tool shares a saddle_group with another, no separate '
      'hook body), and every jig-fit / jig-remove step moves exactly one body',
      all(len(v) == 1 for v in sgc.values()) and not any(b.get('snap') for b in tb.values())
      and all(len(x['moved']) == 1 for x in ss['plan']['steps'] if x['kind'] in ('jig-fit', 'jig-remove')),
      str({k: v for k, v in sgc.items() if len(v) > 1})[:300])
check('r10 rigid jigs: no jig carries a hook / clamp or a sub-solid (rigid_variant): the WHOLE rendered solid is '
      'what every fit and lift-off sweep uses', not any(b.get('rigid_variant') or b.get('clamp_hooks') for b in tb.values()),
      str([k for k, b in tb.items() if b.get('rigid_variant') or b.get('clamp_hooks')][:3]))
fit = next((x for x in ss['plan']['steps'] if x['kind'] == 'jig-fit' and x.get('solid')), None)
grp = [x for x in ss['plan']['steps'] if fit is not None and x.get('op_group') == fit['op_group']]
g_fit = ap.step_geometry(m, assembly=SA, step=fit['id']) if fit else {}
cf = {c['name'].split(':')[0]: c for c in g_fit.get('geometry_checks', [])}
check('solid jig fit: no interference, straight-on path clear, seated on its references, every screw at its driven '
      'pose passes its hole (zero interference), each screw\'s approach clears the jig; no pegs or pins in the model',
      fit is not None and all(cf.get(k, {}).get('verdict') == 'pass' for k in (
          'final-pose interference', 'insertion path (swept B-rep)', 'seat', 'screw holes', 'driver'))
      and not ss['plan']['ctx'].pin_of, str({k: v['verdict'] for k, v in cf.items()}))
scr = next((x for x in grp if x['kind'] == 'fasten' and x.get('through_jig')), None)
g_s = ap.step_geometry(m, assembly=SA, step=scr['id']) if scr else {}
cs = {c['name'][:3]: c['verdict'] for c in g_s.get('geometry_checks', [])}
check('the screws driven through the jig: path clear, the G19 nut drop run, and the nut at fastening stated as a gap '
      '(not held, not verified by the jig)', scr is not None and cs.get('ins') == 'pass' and cs.get('G19') in (
          'pass', 'fail') and cs.get('nut') == 'gap', str(cs))
check('r10: the jig says how it stays put while the screws are driven (gravity / re-oriented / fence / hand-held)',
      any(c['name'].startswith('jig stays put') for c in g_fit.get('geometry_checks', [])),
      str([c['name'] for c in g_fit.get('geometry_checks', []) if 'stays put' in c['name']]))
rem = next((x for x in grp if x['kind'] == 'jig-remove' and x.get('solid')), None)
g_r = ap.step_geometry(m, assembly=SA, step=rem['id']) if rem else {}
cr = {c['name']: c['verdict'] for c in g_r.get('geometry_checks', [])}
check('the jig lifts off over the driven heads (its withdrawal sweep clear with every screw in), in the step right '
      'after', rem is not None and cr.get('insertion path (swept B-rep)') == 'pass' and grp.index(rem) == len(grp) - 1,
      str(cr))
ag.close_worker()
print()
print('%d/%d checks passed' % (sum(_results), len(_results)))
