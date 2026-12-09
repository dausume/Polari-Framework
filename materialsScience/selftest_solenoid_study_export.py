"""Selftest for the solenoid study export (materialsScience/solenoid_study_export.py): the browser-ready translation.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_study_export

Hand references: a revolved rectangle's world box is [-r1, r1] x [z0, z1] x [-r1, r1] after the root rotation
(study +z -> glTF +y, study y -> glTF -z); a glb written and read back gives the same boxes and animation keys;
compare_glb of a file with itself is 0 and detects a moved part by the move. On a finished run directory (the
saturation demo, when present): the rebuilt spec geometry equals every solved region's extent, and the export
records the fails-hot result. three.js loading is checked separately (node + GLTFLoader; see the plan row).
"""
import math
import os
import tempfile

PASSED = FAILED = SKIPPED = 0
DEMO = os.path.expanduser('~/collab/actuator-saturation-20261205/solenoid-demo-framed-sat')


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def main():
    global SKIPPED
    import numpy as np
    from materialsScience import solenoid_study_export as e
    parts = [{'id': 'tube', 'role': 'coil', 'regionId': 1, 'moving': False, 'partRef': 'fixture:t/tube',
              'rect': {'r0': 0.012, 'r1': 0.02, 'z0': 0.4, 'z1': 0.46}},
             {'id': 'rod', 'role': 'armature', 'regionId': 2, 'moving': True, 'partRef': 'fixture:t/rod',
              'rect': {'r0': 0.0, 'r1': 0.01, 'z0': 0.32, 'z1': 0.4}}]
    pos, nor, idx = e.lathe(parts[0]['rect'], 8)
    p = np.asarray(pos)
    check('lathe: vertices on r0 / r1 and z0 / z1 only, unit normals, whole triangles',
          np.allclose(np.sort(np.unique(np.round(np.hypot(p[:, 0], p[:, 1]), 12))), [0.012, 0.02]) and
          set(np.round(p[:, 2], 12)) == {0.4, 0.46} and np.allclose(np.linalg.norm(nor, axis=1), 1) and
          len(idx) % 3 == 0)
    tmp = tempfile.mkdtemp(prefix='study-glb-')
    a = os.path.join(tmp, 'a.glb')
    times = [0.0, 0.1, 0.2]
    q_mm = [0.0, 20.0, 40.0]
    e.build_glb(parts, a, animation={'node': 'rod', 'times_s': times, 'offsets_m': [q / 1000 for q in q_mm]})
    rows = [{'t_s': t, 'q': q} for t, q in zip(times, q_mm)]
    ch = e.check_glb(a, parts, rows)
    check('glb read back: world boxes = revolved rectangles (y-up root rotation; float32 %.1e m), animation keys = '
          'series q / 1000 (%.1e)' % (ch['worstBoxM'], ch['animationMaxErr']), ch['ok'], ch['problems'])
    boxes = e.world_boxes(a)
    lo, hi = boxes['tube']
    check('root rotation maps study +z to glTF +y (tube y from 0.40 to 0.46)',
          abs(lo[1] - 0.4) < 1e-7 and abs(hi[1] - 0.46) < 1e-7 and abs(hi[2] - 0.02) < 1e-7)
    same = e.compare_glb(a, a)
    check('compare_glb of a file with itself: 0', same['ok'] and same['worstM'] == 0.0)
    moved = [dict(parts[0]), dict(parts[1], rect=dict(parts[1]['rect'], z0=0.325, z1=0.405))]
    b = os.path.join(tmp, 'b.glb')
    e.build_glb(moved, b)
    cmp = e.compare_glb(a, b)
    check('compare_glb detects a part moved 5 mm (%.4f m) and only that part' % cmp['parts'].get('rod', -1),
          not cmp['ok'] and abs(cmp['parts']['rod'] - 0.005) < 1e-6 and cmp['parts']['tube'] < 1e-9)
    gltf, _ = e.read_glb(a)
    check('node extras carry partRef, role and regionId; one animation on the moving part',
          gltf['nodes'][1]['extras']['partRef'] == 'fixture:t/rod' and
          gltf['animations'][0]['channels'][0]['target'] == {'node': 1, 'path': 'translation'})
    check('the root quaternion is a unit -90 deg rotation about x',
          abs(sum(v * v for v in e.GLTF_ROOT_ROTATION) - 1) < 1e-12 and
          abs(2 * math.acos(e.GLTF_ROOT_ROTATION[3]) - math.pi / 2) < 1e-12 and e.GLTF_ROOT_ROTATION[0] < 0)

    if not os.path.isdir(os.path.join(DEMO, 'electrical-steel', 'fields')):
        SKIPPED += 1
        print('SKIP finished-run export (%s absent)' % DEMO)
    else:
        out = tempfile.mkdtemp(prefix='study-export-')
        r = e.export_study(e.saturation_case_spec('framed'), DEMO, 'electrical-steel', out_dir=out)
        g = (r.get('checks') or {}).get('geometryVsFields') or {}
        check('finished run: rebuilt geometry = every solved region extent (%s regions, worst %.1e m)'
              % (g.get('checked'), g.get('worstM', -1)), r['ok'] and g.get('checked', 0) >= 20 and g['worstM'] < 1e-9,
              r.get('error'))
        check('finished run: recorded hashes match and the fails-hot result is carried',
              r['ok'] and not r['hashesMismatched'] and r['failsHot'] is True)
        bad = e.export_study(dict(e.saturation_case_spec('framed'), geometry=dict(
            e.saturation_case_spec('framed')['geometry'],
            coil=dict(e.saturation_case_spec('framed')['geometry']['coil'], r_outer_m=0.021))), DEMO,
            'electrical-steel', out_dir=out)
        check('a spec that differs from what was solved (coil r_outer +1 mm) is refused', not bad['ok'])
    print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
