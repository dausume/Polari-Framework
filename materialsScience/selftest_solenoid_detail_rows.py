"""Selftest: materialsScience.solenoid_detail_rows (mpe-18 detail): a run's parts drawn from the geometry bundle
(2-D: wires as circles) and the Blender assets (3-D: glb-part, full LOD), through the REAL scene compilers.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_detail_rows
"""
import json
import os
import tempfile
from types import SimpleNamespace

PASSED = FAILED = SKIPPED = 0
STUDY = os.path.expanduser('~/collab/solenoid-generated-20261206/gen-latch-12v-6mm-r2/electrical-steel/study.json')
ASSETS = os.path.expanduser('~/collab/solenoid-detailed-renders-final/latch-12v-6mm-r2')


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _manager():
    return SimpleNamespace(objectTables={}, objectTypingDict={}, db=SimpleNamespace(saveInstanceInDB=lambda row: None))


def main():
    global SKIPPED
    if not os.path.exists(STUDY):
        SKIPPED += 1
        print('SKIP (%s absent)' % STUDY)
        print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
        return True
    from materialsScience import solenoid_study_rows as s
    from materialsScience.solenoid_detail_rows import attach_detail_analysis
    from materialsScience.solenoid_geometry_bundle import write_bundle
    from simSpace.compilers.compile_3d import compile_3d
    from simSpace.compilers.compile_2d import compile_2d
    from simSpace.sim_space_binding_definition import SimSpaceBindingDefinition
    m = _manager()
    r = s.import_study(m, STUDY)
    for b in s.SEED_BINDINGS:
        s._upsert(m, SimSpaceBindingDefinition, b)
    run = r['run']
    tmp = tempfile.mkdtemp()
    wb = write_bundle('latch-12v-6mm-r2', tmp)
    assets = ASSETS if os.path.exists(os.path.join(ASSETS, 'assets.json')) else ''
    out = attach_detail_analysis(m, run, wb['path'], assets)
    parts = {p.part_id: p for p in m.objectTables['SolenoidStudyPart'].values() if p.simulation_run_ref == run}
    check('attached: every solid part has a true section (%d), none skipped: %s' % (out['attached2d'], out['skipped']),
          out['ok'] and out['attached2d'] == len(parts) and not out['skipped'])
    b = json.load(open(wb['path']))
    w = parts['winding']
    ud = json.loads(w.display_json)
    cx, cy = w.section_x_m, w.section_y_m
    back = sorted((round(x[0][0] + cx - ud['enamelOuterRadius_m'], 6), round(x[0][1] + cy, 6))
                  for x in ud['sectionPolygons'])
    want = sorted((round(c[0], 6), round(c[1], 6)) for c in b['sections']['parts']['winding']['wireCentres_m'])
    check('winding row: %d wire circles (= turns %d), local rings + row position = the bundle\'s absolute centres'
          % (len(ud['sectionPolygons']), b['wire']['turns']),
          len(ud['sectionPolygons']) == b['wire']['turns'] == ud['wireTurns'] and back == want)
    objs2 = compile_2d(m, next(v for v in m.objectTables['SimSpaceDefinition'].values()
                               if v.name == s.space_name(s.SPACE_2D, run)), [], [], run_filter=run)[0]
    st2 = [o for o in objs2 if o['classRef']['className'] == 'SolenoidStudyPart']
    check('2-D scene: every static part is display:section-polygon with rings (%d objects)' % len(st2),
          st2 and all(o['shapeRef'] == 'display:section-polygon' and o['userData'].get('sectionPolygons') for o in st2))
    pl2 = [o for o in objs2 if o['classRef']['className'] == 'SolenoidActuatorSimState']
    check('2-D scene: the plunger track is unchanged (envelope per step, %d steps)' % len(pl2),
          pl2 and all(o['shapeRef'] == 'display:axisymmetric-section' for o in pl2))
    if assets:
        objs3 = compile_3d(m, next(v for v in m.objectTables['SimSpaceDefinition'].values()
                                   if v.name == s.space_name(s.SPACE_3D, run)), [], [], run_filter=run)[0]
        st3 = {o['userData'].get('part_id') or o['trackKey']: o for o in objs3
               if o['classRef']['className'] == 'SolenoidStudyPart'}
        wo = next(o for o in st3.values() if o['trackKey'].endswith('/winding'))
        check('3-D winding: display:glb-part, preferred LOD full (%s triangles: the wire along every turn), envelope '
              'LOD kept, assetScale = scene scale' % wo['userData'].get('assetTriangles'),
              wo['shapeRef'] == 'display:glb-part' and wo['userData']['preferredLod'] == 'full' and
              {l['lod'] for l in wo['userData']['assetLods']} == {'full', 'envelope'} and
              wo['userData']['assetScale'] == s.SCENE_3D_SCALE and wo['userData']['assetTriangles'] > 100000 and
              wo['userData'].get('axisymmetricDisplay'))
        from materialsScience.solenoid_detail_rows import ENCLOSING_3D
        enc = [o for o in st3.values() if o['trackKey'].rsplit('/', 1)[-1] in ENCLOSING_3D]
        inner = [o for o in st3.values() if o not in enc]
        check('3-D: enclosing parts (%d) stay cut-away envelopes, the %d inner parts are glb-part with same-origin '
              'URLs; RenderPartAsset rows %d (every asset, held back or not)' % (len(enc), len(inner), out['renderAssets']),
              len(enc) == 3 and all(o['shapeRef'] == 'display:axisymmetric-solid' for o in enc) and
              all(o['shapeRef'] == 'display:glb-part' and o['userData']['assetUrl'].startswith('/solenoid-assets/')
                  for o in inner) and out['renderAssets'] >= len(st3))
        check('stale-asset honesty: assets built from another bundle are labelled (%s)' % (out['labels'] or 'none'),
              bool(out['labels']) == (out['assetsFromBundleSha256'] != out['bundleSha256']))
    else:
        SKIPPED += 1
        print('SKIP 3-D asset checks (%s absent)' % ASSETS)
    # a re-import resets to envelopes (never a section-polygon shape without its rings)
    s.import_study(m, STUDY)
    parts = {p.part_id: p for p in m.objectTables['SolenoidStudyPart'].values() if p.simulation_run_ref == run}
    check('a re-import resets every part to its envelope (shape overrides cleared, no rings)',
          all(not p.shape_ref_2d and not p.shape_ref_3d and 'sectionPolygons' not in json.loads(p.display_json)
              for p in parts.values()))
    # fail-closed: a bundle of ANOTHER geometry attaches nothing
    wb2 = write_bundle('demo-24v-40mm-fdm', tmp)
    bad = attach_detail_analysis(m, run, wb2['path'], '')
    check('a different design\'s bundle attaches nothing (partRef mismatch on every part)',
          not bad['ok'] and bad['attached2d'] == 0 and len(bad['skipped']) == len(parts))
    print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
