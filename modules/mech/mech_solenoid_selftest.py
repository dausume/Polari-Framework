"""mpe-9 selftest: generated solenoid parts as catalogue parts, the 'solenoid-actuator' assembly generator, and the
native FreeCAD export of the same rows.

  PYTHONPATH=.:modules python3 -m mech.mech_solenoid_selftest          (FreeCAD part skipped if freecadcmd absent)
"""
import json
import math
import os
import tempfile
from types import SimpleNamespace

PASSED = FAILED = SKIPPED = 0
GLB = os.path.expanduser('~/collab/solenoid-generated-20261206/gen-latch-12v-6mm-r2/electrical-steel/study.glb')


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _manager():
    return SimpleNamespace(objectTables={}, db=SimpleNamespace(saveInstanceInDB=lambda row: None))


def _g(r, k):
    return r.get(k) if isinstance(r, dict) else getattr(r, k, None)


def main():
    global SKIPPED
    from mech.custom.families import revolved_parts as rp
    from mech.custom.part_source import part_from_source
    from mech.custom.parametric_assembly import parametric_assembly
    from mech.custom import solenoid_assembly as sa
    from mech.custom.solenoid_cad import native_plan, export_native, FREECADCMD
    from materialsScience import solenoid_geometry as sg

    # closed-form slotted annulus vs a fine polar integration of the same region
    part = rp.normalise(3.8, 9.0, 0.6, [dict(id='lead', width_mm=0.333)])
    n_r, n_t, area = 4000, 4000, 0.0
    for i in range(n_r):
        r = 3.8 + (i + 0.5) * 5.2 / n_r
        inside = sum(1 for j in range(n_t)
                     if not (math.cos((j + 0.5) * 2 * math.pi / n_t) > 0 and
                             abs(r * math.sin((j + 0.5) * 2 * math.pi / n_t)) < 0.333 / 2))
        area += r * (5.2 / n_r) * (2 * math.pi / n_t) * inside
    rel = abs(area * 0.6 - rp.volume_mm3(part)) / rp.volume_mm3(part)
    check('slotted-annulus closed form = polar integration (%.1e)' % rel, rel < 2e-4)
    try:
        rp.normalise(0.1, 2, 1, [dict(id='x', width_mm=0.5)])
        check('a slot wider than the bore is refused', False)
    except ValueError:
        check('a slot wider than the bore is refused', True)

    m = _manager()
    out = part_from_source(m, source='solenoid:latch-12v-6mm-r2/plunger')
    feats = {f.split(':')[-1] for f in out.get('features', [])}
    check('part_from_source solenoid: one generated variant with bottom/top faces and the axis shaft',
          out['ok'] and feats == {'bottom', 'top', 'axis'} and
          _g(m.objectTables['MechPartVariant'][out['variant']], 'source_kind') == 'generated', out)
    again = part_from_source(m, source='solenoid:latch-12v-6mm-r2/plunger')
    check('re-sourcing is idempotent (same variant, created False)', again['variant'] == out['variant']
          and again['created'] is False)
    w = part_from_source(m, source='solenoid:latch-12v-6mm-r2/winding')
    gen = sg.generate('latch-12v-6mm-r2')
    cu = gen['winding']['length_m'] * math.pi * gen['params']['wire_d_m'] ** 2 / 4 * 8890 * 1e3
    check('winding mass = its copper (wire length x area x 8890), derived (%.3f g)' % w['mass_g'],
          w['mass_g_basis'] == 'derived' and abs(w['mass_g'] - round(cu, 3)) < 1e-9)
    check('the plunger without a material: mass undetermined and says why',
          out['mass_g'] == -1 and 'no material named' in out['notes'])
    bad = part_from_source(m, source='solenoid:latch-12v-6mm-r2/spool')
    check('a group (no solid) is refused, listing the solid parts', not bad['ok'] and 'plunger' in bad['error'])

    for design in ('latch-12v-6mm-r2', 'demo-24v-40mm'):
        r = parametric_assembly(m, 'solenoid-actuator', design=design)
        T = m.objectTables
        insts = [v for v in T['MechPartInstance'].values() if _g(v, 'assembly_ref') == r['assembly']]
        joints = [v for v in T['MechJoint'].values() if _g(v, 'assembly_ref') == r['assembly']]
        g = sg.generate(design)
        rects = {p['id']: p['rect'] for p in g['parts'] if p.get('rect')}
        zok = all(abs(json.loads(_g(i, 'placement_json'))['origin'][2] - rects[_g(i, 'name').split('/')[-1]]['z0']
                      * 1e3) < 1e-9 for i in insts)
        slide = next(j for j in joints if _g(j, 'kind') == 'slider')
        lim = json.loads(_g(slide, 'limits_json'))
        check('%s: 9 instances at their study z0, 7 fixed + 1 slider joint, all valid, ground housing' % design,
              r['ok'] and len(insts) == 9 and zok and len(joints) == 8 and all(_g(j, 'valid') for j in joints)
              and r['ground'].endswith('/part/housing'), r)
        check('%s: slider travel = the design stroke (%g mm)' % (design, g['params']['stroke_m'] * 1e3),
              lim['travel_mm'] == [0.0, g['params']['stroke_m'] * 1e3] and lim['axis'] == [0, 0, 1])
    r2 = parametric_assembly(m, 'solenoid-actuator', design='latch-12v-6mm-r2')
    check('same parameters -> same assembly, not rewritten', r2['ok'] and r2['created'] is False)
    pl = dict(next(p for p in sg.generate('latch-12v-6mm-r2')['parts'] if p['id'] == 'plunger')['rect'])
    ok, why = sa._contact('face-to-face', dict(pl, z1=pl['z1'] - 1e-4), dict(pl, z0=pl['z1']))
    check('a contact the geometry does not make is detected, with the measured gap', not ok and 'apart' in why)

    plan = native_plan('latch-12v-6mm-r2')
    v = m.objectTables['MechPartVariant'][out['variant']]
    stored = [json.loads(x['parameters_json']) for x in json.loads(_g(v, 'dims_json'))['shape_rows']
              if x['family'] == 'primitive']
    planned = [json.loads(x['parameters_json']) for x in
               next(p for p in plan['parts'] if p['id'] == 'plunger')['rows']['MathShapeDefinition']
               if x['family'] == 'primitive']
    check('the CAD plan builds the SAME primitive rows the catalogue variant stores', stored == planned and stored)

    if not os.path.exists(FREECADCMD):
        SKIPPED += 1
        print('SKIP native FreeCAD export (%s absent)' % FREECADCMD)
    else:
        tmp = tempfile.mkdtemp(prefix='solenoid-native-')
        rep = export_native('latch-12v-6mm-r2', tmp, study_glb=GLB if os.path.exists(GLB) else None)
        check('FreeCAD: 9 valid solids, volumes = closed form, boxes = the rects (worst vol %.1e)'
              % max(p['volume_rel'] for p in rep.get('parts', {}).values() or [1]),
              rep.get('parts') and all(p['ok'] for p in rep['parts'].values()) and len(rep['parts']) == 9,
              rep.get('problems') or rep.get('error'))
        wr = rep.get('wire', {})
        check('FreeCAD wire: exact helices through every generator point (%.1e mm), length = exact (%.1e)'
              % (wr.get('polyline_to_helix_max_mm', -1), wr.get('helix_length_rel', -1)),
              0 <= wr.get('polyline_to_helix_max_mm', 1) < 1e-4 and abs(wr.get('helix_length_rel', 1)) < 1e-5)
        rt = rep.get('roundtrip', {})
        check('FCStd reopen and STEP re-import keep every volume', rt.get('step_solids') == 9 and
              rt.get('fcstd_volume_max_diff_mm3', 1) < 1e-9 and rt.get('step_volume_rel', 1) < 1e-6)
        if 'glb' in rep:
            check('FreeCAD parts = study.glb parts (axial %.1e m, radial %.1e m within the 96-gon)'
                  % (rep['glb']['worst_axial_m'], rep['glb']['worst_radial_m']), rep['glb']['ok'],
                  rep['glb']['problems'])
        else:
            SKIPPED += 1
            print('SKIP glb cross-check (%s absent)' % GLB)
    print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
