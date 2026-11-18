"""Generate source-pinned, genuinely threaded M3 chassis reference hardware.

Run with FreeCADCmd and CHASSIS_FASTENERS_OUT plus CHASSIS_FASTENERS_WB.
CHASSIS_FASTENERS_CASES selects comma-separated identities; default is the
original five assets. Select a separate output directory for incremental work.
The external Fasteners workbench remains outside the Polari source tree. This
adapter preserves its editable proxies and records its source hashes. Models
are nominal workbench geometry, not tolerance gauges or physical validation.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

PIN = 'fddd07af422b7d3a69098b32333711c5eeae184c'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def setup_workbench(path):
    root = Path(path).resolve()
    source = json.loads((root / 'SOURCE.json').read_text())
    if source['commit'] != PIN:
        raise ValueError('Fasteners source commit differs from pinned reference')
    for name, meta in source['files'].items():
        if sha(root / name) != meta['sha256']:
            raise ValueError('Fasteners source hash mismatch: ' + name)
    sys.path.insert(0, str(root))
    return root, source


def bounds(shape):
    b = shape.optimalBoundingBox(False, False)
    return [getattr(b, k) for k in ('XMin', 'YMin', 'ZMin', 'XMax', 'YMax', 'ZMax')]


def geometry(shape):
    return {'valid': shape.isValid(), 'solids': len(shape.Solids),
            'volume_mm3': shape.Volume, 'bounds_mm': bounds(shape)}


def pitch_probe(shape, z_min, z_max, diameter=3., pitch=.5):
    """Measure repeated helical material intervals on an axial line.

    Exclude 1.5 pitches at each end to avoid head/chamfer/cut-end transitions.
    The probe radius d/2 - 0.3P is a knob between root and crest radii.
    """
    import FreeCAD as A
    import Part
    radius = diameter / 2 - .3 * pitch
    line = Part.makeLine(A.Vector(radius, 0, z_min), A.Vector(radius, 0, z_max))
    centers = sorted(e.CenterOfMass.z for e in shape.common(line).Edges
                     if z_min + 1.5*pitch < e.CenterOfMass.z < z_max - 1.5*pitch)
    gaps = [b - a for a, b in zip(centers, centers[1:])]
    if not gaps or max(abs(x - pitch) for x in gaps) > 1e-5:
        raise AssertionError('geometric pitch check failed: ' + repr(gaps))
    return {'radius_mm': radius, 'centers_z_mm': centers,
            'pitch_mm': gaps, 'expected_mm': pitch, 'tolerance_mm': 1e-5,
            'basis': 'axial material interval repetition at a fixed radial flank; tolerance is a numerical verification knob'}


def annotate(obj, identity, kind):
    values = {'PolariRow': 'MechPartVariant:' + identity,
              'PolariVariant': identity, 'SourceCommit': PIN,
              'GeometryRole': kind,
              'PhysicalBasis': 'nominal source geometry; material, tolerance class, friction and preload unassigned'}
    for name, value in values.items():
        obj.addProperty('App::PropertyString', name, 'Polari')
        setattr(obj, name, value)


def build(out, wb):
    import FreeCAD as A
    import Part
    import MeshPart
    root, source = setup_workbench(wb)
    from FastenersCmd import FSScrewObject
    from FastenerBase import FsData, FsTitles, FSParam
    if FSParam.GetInt("ScrewToolbarThreadGeneration", 0) != 0:
        raise ValueError("Nominal reference requires standard thread mode, not user 3D-print scaling")
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    tables = {name: dict(zip(FsTitles[name], FsData[name]['M3']))
              for name in ('ISO7380-1def', 'ISO4032def', 'ISO4035def', 'ScrewTapdef', 'DIN562def')}
    assert tables['ISO7380-1def']['P'] == .5
    tables_m2 = {name: dict(zip(FsTitles[name], FsData[name]['M2']))
                 for name in ('ISO4762def', 'ISO4032def')}
    assert tables_m2['ISO4762def']['P'] == .4
    report = {'schema': 'polari.chassis-fasteners-reference.v1',
              'source_commit': PIN, 'source_project': source['url'],
              'engine_version': A.Version(), 'units': 'mm',
              'dimension_tables': {'M3': tables, 'M2': tables_m2}, 'items': {},
              'assumptions': {'material': None, 'thread_tolerance_class': None,
                  'friction_coefficient': None, 'tightening_torque_Nm': None,
                  'preload_N': None, 'manufacturing_process_validation': False},
              'scope': 'editable nominal helical geometry with source verification; not a gauge, manufacturing instruction or physical torque/preload result',
              'mesh_parameters': {'linear_deflection_mm': .025, 'angular_deflection_rad': .15, 'relative': False},
              'thread_generation_mode': 'standard, unscaled; user 3D-print compensation refused',
              'gui_verified': False}
    cases = [('iso7380-1-M3x10', 'ISO7380-1', 'M3', 10),
             ('iso7380-1-M3x12', 'ISO7380-1', 'M3', 12),
             ('iso4032-M3', 'ISO4032', 'M3', None),
             ('screwtap-M3x0.5-L12', 'ScrewTap', 'M3', 12),
             ('iso7380-1-M3x6', 'ISO7380-1', 'M3', 6),
             ('iso7380-1-M3x8', 'ISO7380-1', 'M3', 8),
             ('iso4762-M2x6', 'ISO4762', 'M2', 6),
             ('iso4032-M2', 'ISO4032', 'M2', None),
             ('din562-M3', 'DIN562', 'M3', None),
             ('iso4035-M3', 'ISO4035', 'M3', None)]
    default = [c[0] for c in cases[:4]] + ['coupon-M3x0.5-8x8x6']
    selected = set(os.environ.get('CHASSIS_FASTENERS_CASES', ','.join(default)).split(','))
    allowed = {c[0] for c in cases} | {'coupon-M3x0.5-8x8x6'}
    if not selected or selected - allowed:
        raise ValueError('unknown selected cases: ' + repr(selected - allowed))
    report['selected_cases'] = sorted(selected)
    for identity, wb_type, diameter, length in cases:
        if identity not in selected:
            continue
        table = (tables if diameter == 'M3' else tables_m2)[wb_type + 'def']
        pitch = table['P'] if 'P' in table else .5
        nominal_diameter = float(diameter[1:])
        print('BUILD', identity, flush=True)
        doc = A.newDocument('ChassisFastener')
        obj = doc.addObject('Part::FeaturePython', 'Fastener')
        # Pinned WB uses ISO7380-1; older ISO7380 is migrated by its own
        # proxy. Do not silently substitute a different standard.
        FSScrewObject(obj, wb_type, None)
        obj.Diameter = diameter
        doc.recompute()
        if length is not None:
            obj.Length = str(length) if wb_type != 'ScrewTap' else length
        obj.Thread = True
        if hasattr(obj, 'LeftHanded'):
            obj.LeftHanded = False
        role = 'internal-threaded nominal nut' if wb_type in ('ISO4032', 'ISO4035', 'DIN562') else ('nominal internal-thread cutter, not a fluted tap' if wb_type == 'ScrewTap' else 'external-threaded nominal screw')
        annotate(obj, identity, role)
        doc.recompute()
        assert obj.Type == wb_type and obj.Thread
        shape = obj.Shape
        assert shape.isValid() and len(shape.Solids) == 1
        rec = geometry(shape)
        rec.update({'workbench_type': wb_type, 'thread': bool(obj.Thread),
                    'diameter': str(obj.Diameter), 'nominal_length_mm': length,
                    'source_table': wb_type + 'def', 'right_handed': True})
        b = rec['bounds_mm']
        print('GEOMETRY', identity, json.dumps(rec), flush=True)
        if wb_type in ('ISO7380-1', 'ISO4762'):
            assert abs((b[5] - b[2]) - (length + table['k'])) < 1e-5
            dk = table['dk'] if wb_type == 'ISO7380-1' else table['dk_max']
            assert abs((b[3] - b[0]) - dk) < 1e-4
            rec['pitch_probe'] = pitch_probe(shape, -length, 0, nominal_diameter, pitch)
        elif wb_type in ('ISO4032', 'ISO4035', 'DIN562'):
            assert abs((b[5] - b[2]) - table['m']) < 1e-5
            if wb_type == 'DIN562':
                assert max(abs(b[i + 3] - b[i] - table['s']) for i in (0, 1)) < 1e-5
                rec['variant_basis'] = 'Pinned workbench DIN562 thin square nut; manual permits square or hex nuts but does not uniquely mandate this standard'
            rec['pitch_probe'] = pitch_probe(shape, b[2] - pitch, b[5] + pitch, nominal_diameter, pitch)
        else:
            assert abs((b[5] - b[2]) - length) < 1e-5
            rec['pitch_probe'] = pitch_probe(shape, -length, 0)
        _save_check(doc, obj, out, identity, rec, MeshPart, Part, A)
        report['items'][identity] = rec
    # A separate 8x8x6 mm coupon shows actual helical subtraction. These
    # dimensions and placement are explicit demonstration choices.
    if 'coupon-M3x0.5-8x8x6' in selected:
        identity = 'coupon-M3x0.5-8x8x6'
        doc = A.newDocument('ChassisThreadCoupon')
        blank = doc.addObject('Part::Box', 'Blank')
        blank.Length = 8; blank.Width = 8; blank.Height = 6
        blank.Placement.Base = A.Vector(-4, -4, -9)
        tap = doc.addObject('Part::FeaturePython', 'Tap')
        FSScrewObject(tap, 'ScrewTap', None)
        tap.Diameter = 'M3'; tap.Length = 12; tap.Thread = True; tap.LeftHanded = False
        coupon = doc.addObject('Part::Cut', 'ThreadedCoupon')
        coupon.Base = blank; coupon.Tool = tap
        annotate(coupon, identity, 'demonstration coupon, not a source Voron component')
        doc.recompute()
        assert coupon.Shape.isValid() and len(coupon.Shape.Solids) == 1
        rec = geometry(coupon.Shape)
        rec['pitch_probe'] = pitch_probe(coupon.Shape, -9, -3)
        rec['knobs'] = {'blank_dimensions_mm': [8, 8, 6], 'blank_origin_mm': [-4, -4, -9],
                        'basis': 'demonstration coupon choices; not printer dimensions'}
        rec['removed_volume_mm3'] = blank.Shape.Volume - coupon.Shape.Volume
        assert rec['removed_volume_mm3'] > 0
        _save_check(doc, coupon, out, identity, rec, MeshPart, Part, A)
        report['items'][identity] = rec
    (out / 'SOURCE.json').write_bytes((root / 'SOURCE.json').read_bytes())
    (out / 'REPORT.json').write_text(json.dumps(report, indent=2) + '\n')
    files = {p.name: {'sha256': sha(p), 'bytes': p.stat().st_size}
             for p in sorted(out.iterdir()) if p.suffix.lower() in ('.fcstd', '.step', '.stl') or p.name in ('SOURCE.json', 'REPORT.json')}
    manifest = {'generated_at': datetime.now(timezone.utc).isoformat(),
                'generator_sha256': sha(__file__), 'workbench_commit': PIN,
                'workbench_source_manifest_sha256': sha(root / 'SOURCE.json'),
                'files': files, 'step_metadata': 'native Part.export, timestamps not normalized'}
    (out / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('CHASSIS_FASTENERS_PASS', json.dumps({k: v['volume_mm3'] for k, v in report['items'].items()}), flush=True)
    return report


def _save_check(doc, obj, out, identity, rec, MeshPart, Part, A):
    name = obj.Name
    fcstd = out / (identity + '.FCStd')
    step = out / (identity + '.step')
    stl = out / (identity + '.stl')
    doc.recompute()
    doc.saveAs(str(fcstd))
    Part.export([obj], str(step))
    mesh = MeshPart.meshFromShape(Shape=obj.Shape, LinearDeflection=.025,
                                  AngularDeflection=.15, Relative=False)
    assert mesh.isSolid()
    mesh.write(str(stl))
    restored = Part.Shape(); restored.read(str(step))
    assert restored.isValid() and len(restored.Solids) == 1
    rec['step_roundtrip_relative_volume_error'] = abs(restored.Volume - rec['volume_mm3']) / rec['volume_mm3']
    print('STEP_VOLUME', identity, restored.Volume, rec['volume_mm3'], rec['step_roundtrip_relative_volume_error'], flush=True)
    rec['step_roundtrip_relative_volume_tolerance'] = .001
    rec['step_roundtrip_tolerance_basis'] = '0.1% CAD exchange numerical-volume knob, matching existing mathshapes_iso_thread comparison; not a manufacturing tolerance'
    assert rec['step_roundtrip_relative_volume_error'] < .001
    rec['step_roundtrip_max_bound_error_mm'] = max(abs(a-b) for a,b in zip(bounds(restored), rec['bounds_mm']))
    print('STEP_CHECK', identity, rec['step_roundtrip_max_bound_error_mm'], flush=True)
    assert rec['step_roundtrip_max_bound_error_mm'] < 1e-5
    rec['mesh'] = {'facets': mesh.CountFacets, 'watertight': mesh.isSolid(),
                   'volume_mm3': mesh.Volume,
                   'relative_volume_error': abs(mesh.Volume - rec['volume_mm3']) / rec['volume_mm3']}
    assert rec['mesh']['relative_volume_error'] < .01
    A.closeDocument(doc.Name)
    from FastenerBase import FSCacheRemoveThreaded
    FSCacheRemoveThreaded()
    reopened = A.openDocument(str(fcstd))
    target = reopened.getObject(name)
    # Force rebuilding the source proxy, not merely trusting restored BREP.
    for item in reopened.Objects:
        if hasattr(item, 'Shape'):
            item.touch()
    reopened.recompute()
    assert target.Shape.isValid()
    rec['native_reopen_recompute_volume_error_mm3'] = abs(target.Shape.Volume - rec['volume_mm3'])
    assert rec['native_reopen_recompute_volume_error_mm3'] < 1e-7
    rec['native_reopen_workbench_thread_cache_cleared'] = True
    A.closeDocument(reopened.Name)


if os.environ.get('CHASSIS_FASTENERS_OUT'):
    try:
        build(os.environ['CHASSIS_FASTENERS_OUT'], os.environ['CHASSIS_FASTENERS_WB'])
    except Exception:
        import traceback
        traceback.print_exc()
        raise
