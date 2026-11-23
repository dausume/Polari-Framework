"""Pinned D/C beam sources and separate threaded cutters for mesh engines.

FreeCADCmd with CHASSIS_THREAD_MESH_ROOT and CHASSIS_THREAD_MESH_OUT.
No CAD Boolean operations, mesh repair or prepared-part acceptance occur here.
The C source is shared geometry: manual C stays untapped; manual H is a
separate preparation variant. The 12 mm tapping depth is a study choice.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(root_path, out_path):
    import FreeCAD as A
    import Part
    import Mesh
    import MeshPart
    root = Path(root_path).resolve()
    out = Path(out_path).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from chassis_fasteners import setup_workbench, bounds, geometry
    from chassis_prepared_variants import source_binding, UPSTREAM_REVISION, UPSTREAM_STEP_SHA256
    wb, wb_source = setup_workbench(root/'fasteners/FastenersWB')
    from FastenersCmd import FSScrewObject
    from FastenerBase import FSParam
    assert FSParam.GetInt('ScrewToolbarThreadGeneration', 0) == 0
    reconciliation = json.loads((root/'source/BEAM_RECONCILIATION.json').read_text())
    doc = A.newDocument('VoronThreadMeshInputs')
    params = doc.addObject('App::FeaturePython', 'Parameters')
    params.addProperty('App::PropertyFloat', 'StudyDepthMm', 'Study'); params.StudyDepthMm = 12.
    params.addProperty('App::PropertyFloat', 'EffectiveDepthMm', 'Study')
    params.setExpression('EffectiveDepthMm', 'min(max(StudyDepthMm, 0.5), 99.5)')
    params.setEditorMode('EffectiveDepthMm', 1)
    params.addProperty('App::PropertyString', 'DepthBasis', 'Study')
    params.DepthBasis = 'Chosen study depth, not a manual requirement; no tolerance or process qualification'
    report = {'schema':'polari.thread-mesh-inputs.v1', 'units':'mm', 'FreeCAD':A.Version(), 'OCC':Part.OCC_VERSION,
              'source_revision':UPSTREAM_REVISION, 'upstream_step_sha256':UPSTREAM_STEP_SHA256,
              'workbench':{'commit':wb_source['commit'], 'source_manifest_sha256':sha(wb/'SOURCE.json')},
              'mesh_settings':{'linear_deflection_mm':.025, 'angular_deflection_rad':.15, 'relative':False,
                               'repair_performed':False, 'error_bound_certified':False},
              'frame':'source definition local, longitudinal Z, centered x/y, ends z=-100/+100 mm',
              'sources':{}, 'cutters':{}, 'boolean_operations_performed':False,
              'acceptance':'Closed mesh inputs only; no prepared part, fit or contact certification'}

    def export_mesh(obj, stem):
        shape = obj.Shape
        assert shape.isValid() and len(shape.Solids) == 1
        record = {'native_geometry':geometry(shape)}
        step = out/(stem+'.step')
        Part.export([obj], str(step))
        restored = Part.Shape(); restored.read(str(step))
        assert restored.isValid() and len(restored.Solids) == 1
        record['step_roundtrip_relative_volume_error'] = abs(restored.Volume-shape.Volume)/shape.Volume
        record['step_roundtrip_max_bound_error_mm'] = max(abs(x-y) for x,y in zip(bounds(shape),bounds(restored)))
        assert record['step_roundtrip_relative_volume_error'] < 1e-4
        assert record['step_roundtrip_max_bound_error_mm'] < 1e-5
        mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=.025, AngularDeflection=.15, Relative=False)
        basis = 'native BRep tessellation'
        if not mesh.isSolid():
            mesh = MeshPart.meshFromShape(Shape=restored, LinearDeflection=.025, AngularDeflection=.15, Relative=False)
            basis = 'STEP-reimport tessellation after native tessellation failed closure; no geometry equivalence claim'
        assert mesh.isSolid(), stem+' mesh must be closed without repair'
        assert mesh.Volume > 0 and abs(mesh.Volume-shape.Volume)/shape.Volume < .01
        stl = out/(stem+'.stl'); mesh.write(str(stl))
        reopened = Mesh.Mesh(str(stl))
        assert reopened.isSolid(), stem+' STL roundtrip must remain closed without repair'
        assert reopened.Volume > 0
        record['mesh'] = {'path':stl.name, 'sha256':sha(stl), 'facets':reopened.CountFacets,
                          'watertight_native':True, 'watertight_stl_roundtrip':True,
                          'volume_mm3':reopened.Volume, 'relative_volume_error':abs(reopened.Volume-shape.Volume)/shape.Volume,
                          'geometry_basis':basis, 'repair_performed':False}
        for method in ['hasNonManifolds', 'hasNonUniformOrientedFacets']:
            if hasattr(reopened, method):
                value = getattr(reopened, method)()
                record['mesh'][method] = value
                assert not value, (stem,method)
        assert record['mesh']['relative_volume_error'] < .01
        record['step'] = {'path':step.name, 'sha256':sha(step), 'boolean_fitness_qualified':False}
        print('INPUT_MESH_PASS', stem, json.dumps(record['mesh']), flush=True)
        return record

    for manual, name, stem in [('D','SourceD','source-D200-PD2452807'), ('H','SourceC','source-C200-PD2452810')]:
        spec = source_binding(manual, root/'source')
        path = root/'source'/spec['path']
        shape = Part.Shape(); shape.read(str(path))
        assert shape.isValid() and len(shape.Solids) == 1
        assert max(abs(a-b) for a,b in zip(bounds(shape),[-7.5,-7.5,-100,7.5,7.5,100])) < 1e-5
        central = [f.Surface for f in shape.Faces if isinstance(f.Surface,Part.Cylinder)
                   and abs(abs(f.Surface.Axis.z)-1)<1e-6
                   and math.hypot(f.Surface.Center.x,f.Surface.Center.y)<1e-5
                   and abs(f.Surface.Radius-1.275)<1e-5]
        assert central, 'Pinned source must retain its 2.55 mm central pilot'
        obj = doc.addObject('Part::Feature',name); obj.Shape = shape
        obj.addProperty('App::PropertyString','SourceSha256','Provenance'); obj.SourceSha256 = spec['sha256']
        obj.addProperty('App::PropertyString','SourceProductDefinition','Provenance'); obj.SourceProductDefinition = str(spec['product_definition'])
        row = next(r for r in reconciliation['beams'] if r['freecad_object']==spec['object'])
        record = export_mesh(obj,stem)
        record.update({'binding':spec, 'source_step_path':str(path), 'source_step_sha256':sha(path),
                       'definition_to_example_world_rowmajor':row['matrix_global_rowmajor'],
                       'mesh_coordinate_transform':'identity in source definition local frame',
                       'source_central_pilot_diameter_mm':2.55,
                       'expected_access_hole_axes_and_local_z_mm':spec['holes'],
                       'variant_note':'D untapped source input for separate tapped D study' if manual=='D' else 'Source C remains untapped; tapped H is a distinct downstream variant using this geometry'})
        report['sources'][name] = record
    for name, z, rotation in [('TapUpper',100.5,0), ('TapLower',-100.5,180)]:
        tap = doc.addObject('Part::FeaturePython',name)
        FSScrewObject(tap,'ScrewTap',None)
        tap.Diameter='M3'; tap.Length=12.5; tap.Thread=True; tap.LeftHanded=False
        tap.setExpression('Length','Parameters.EffectiveDepthMm + 0.5')
        tap.Placement = A.Placement(A.Vector(0,0,z), A.Rotation(A.Vector(1,0,0),rotation))
    doc.recompute()
    for name, stem in [('TapUpper','tap-M3x0.5-L12p5-upper'),('TapLower','tap-M3x0.5-L12p5-lower')]:
        tap=doc.getObject(name)
        assert tap.Thread and not tap.LeftHanded and abs(float(tap.Length)-12.5)<1e-9
        record=export_mesh(tap,stem)
        expected_z = [88.,100.5] if name=='TapUpper' else [-100.5,-88.]
        measured=bounds(tap.Shape)
        assert abs(measured[2]-expected_z[0])<1e-5 and abs(measured[5]-expected_z[1])<1e-5
        record.update({'type':'ScrewTap','diameter':'M3','pitch_mm':.5,'pitch_basis':'pinned FastenersWB M3 ScrewTap profile; no Boolean pitch probe performed',
                       'Thread':True,'LeftHanded':False,'native_axis':'tool local -Z from origin; RH nominal profile',
                       'tool_to_source_local_rowmajor':list(tap.Placement.toMatrix().A),
                       'inward_axis_in_source_local':[0,0,-1 if name=='TapUpper' else 1],
                       'mesh_transform_required':'none; exported vertices already positioned in source definition local frame',
                       'length_mm':12.5,'outside_overrun_mm':.5,'inside_end_study_depth_mm':12.,
                       'inside_depth_basis':params.DepthBasis,'nominal_geometry_only':True,
                       'fit_class':None,'friction':None,'material_grade':None,'fluted_cutting_tool':False})
        report['cutters'][name]=record
    doc.recompute(); doc.saveAs(str(out/'Thread_mesh_inputs.FCStd'))
    expected={o.Name:o.Shape.Volume for o in doc.Objects if hasattr(o,'Shape')}
    A.closeDocument(doc.Name)
    doc=A.openDocument(str(out/'Thread_mesh_inputs.FCStd'))
    assert all(doc.getObject(name).Shape.isValid() and abs(doc.getObject(name).Shape.Volume-v)<1e-6 for name,v in expected.items())
    assert doc.TapUpper.Thread and doc.TapLower.Thread
    assert len(doc.TapUpper.ExpressionEngine)>0 and len(doc.TapLower.ExpressionEngine)>0
    A.closeDocument(doc.Name)
    report['native_cached_reopen_validated']=True
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    files={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix.lower() in ('.step','.stl','.fcstd') or p.name=='REPORT.json'}
    manifest={'schema':'polari.thread-mesh-inputs-manifest.v1','generator_sha256':sha(__file__),
              'helper_sha256':sha(Path(__file__).with_name('chassis_fasteners.py')),
              'source_binding_module_sha256':sha(Path(__file__).with_name('chassis_prepared_variants.py')),
              'files':files}
    (out/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('THREAD_MESH_INPUTS_COMPLETE',len(files),flush=True)


if os.environ.get('CHASSIS_THREAD_MESH_OUT'):
    build(os.environ['CHASSIS_THREAD_MESH_ROOT'],os.environ['CHASSIS_THREAD_MESH_OUT'])
