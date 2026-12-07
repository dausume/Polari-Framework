"""Parameterize both-end M3 tapping on the exact pinned Voron B200 source.

FreeCADCmd environment: CHASSIS_BEAM_OUT, CHASSIS_BEAM_SOURCE,
CHASSIS_BEAM_SOURCE_SHA256, CHASSIS_FASTENERS_WB and explicit
CHASSIS_BEAM_DEPTH_MM. Depth is a study choice: the manual does not state it.
Uses native parameters/expressions, two pinned workbench thread cutters and
a Part::Compound cutter and Part::Cut feature. No invented profile, pilot enlargement or fit certification.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import sys
from datetime import datetime, timezone

UPSTREAM_REVISION = 'a4d02db92a7dd71e8f2c72d6f74f6bc3b9d020c8'
UPSTREAM_STEP_SHA256 = 'f53f595c547547cdfb0e1891052a855d045b08de872c0a5b1cdb92defba5d6bf'
SOURCE_B_SHA256 = '73c4569efb1dcd04f9fa639adba1162230a50d50f2489ec90232cf2c4b70608b'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(source_path, expected_sha, out_path, wb_path, depth):
    if expected_sha != SOURCE_B_SHA256:
        raise ValueError('This B-specific generator requires the pinned B product definition; other variants need their own source binding')
    import FreeCAD as A
    import Part
    import MeshPart
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    # Avoid activating the standalone fastener generator when importing it.
    if os.environ.get('CHASSIS_FASTENERS_OUT'):
        raise ValueError('CHASSIS_FASTENERS_OUT must be unset for prepared-beam generation')
    from chassis_fasteners import setup_workbench, bounds, geometry, pitch_probe
    wb, provenance = setup_workbench(wb_path)
    from FastenersCmd import FSScrewObject
    from FastenerBase import FSParam, FSCacheRemoveThreaded
    if FSParam.GetInt('ScrewToolbarThreadGeneration', 0) != 0:
        raise ValueError('Standard unscaled thread generation required')
    source_path = Path(source_path).resolve()
    if sha(source_path) != expected_sha:
        raise ValueError('Source STEP hash mismatch')
    source = Part.Shape(); source.read(str(source_path))
    assert source.isValid() and len(source.Solids) == 1
    b = bounds(source)
    assert all(abs(x-y) < 1e-5 for x,y in zip(b, [-7.5,-7.5,-100,7.5,7.5,100])), b
    cylinders = [f.Surface for f in source.Faces if isinstance(f.Surface, Part.Cylinder)
                 and abs(abs(f.Surface.Axis.z)-1) < 1e-6]
    central = [c for c in cylinders if math.hypot(c.Center.x, c.Center.y) < 1e-5
               and abs(c.Radius-1.275) < 1e-5]
    assert central, 'Exact B source must retain measured2.55mm central pilot'
    length = b[5]-b[2]
    if not math.isfinite(depth) or not .5 <= depth <= length/2-.5:
        raise ValueError('Study depth must lie within0.5..(sourceLength/2-0.5)mm')
    out = Path(out_path).resolve(); out.mkdir(parents=True, exist_ok=True)
    doc = A.newDocument('VoronB200Prepared')
    params = doc.addObject('App::FeaturePython', 'Parameters')
    params.addProperty('App::PropertyFloatConstraint','ThreadDepthMm','Study')
    params.ThreadDepthMm = (depth,.5,length/2-.5,.5)
    for prop,value in [('SourceLengthMm',length),('LowerEndZMm',b[2]),('UpperEndZMm',b[5]),('PilotDiameterMm',2.55)]:
        params.addProperty('App::PropertyFloat',prop,'Source');setattr(params,prop,value);params.setEditorMode(prop,1)
    params.addProperty('App::PropertyFloat','EffectiveDepthMm','Study')
    params.setExpression('EffectiveDepthMm','min(max(ThreadDepthMm, 0.5), SourceLengthMm / 2 - 0.5)')
    params.setEditorMode('EffectiveDepthMm',1)
    for prop,value in [('DepthBasis','explicit study parameter; manualp13 M3x0.5 bothends, no depth specified'),
                       ('ToleranceClass','unspecified'),('MaterialGrade','unspecified'),
                       ('ThreadGeometry','pinned workbench nominal helical cutter, no flutes/runout/fit certification')]:
        params.addProperty('App::PropertyString',prop,'Study');setattr(params,prop,value)
    blank = doc.addObject('Part::Feature','ExactSourceB')
    blank.Shape = source
    for prop,value in [('SourceSha256',expected_sha),('UpstreamStepSha256',UPSTREAM_STEP_SHA256),
                       ('SourceProductDefinition','2452808'),('SourceRevision',UPSTREAM_REVISION),
                       ('PolariVariant','voron02-source-exact-B200')]:
        blank.addProperty('App::PropertyString',prop,'Provenance');setattr(blank,prop,value)
    taps=[]
    for name,z,flip in [('UpperEndTap',b[5],False),('LowerEndTap',b[2],True)]:
        tap=doc.addObject('Part::FeaturePython',name);FSScrewObject(tap,'ScrewTap',None)
        tap.Diameter='M3';tap.Length=depth+.5;tap.Thread=True;tap.LeftHanded=False
        tap.setExpression('Length','Parameters.EffectiveDepthMm + 0.5')
        tap.Placement=A.Placement(A.Vector(0,0,z+(-.5 if flip else .5)),A.Rotation(A.Vector(1,0,0),180 if flip else 0))
        tap.addProperty('App::PropertyString','DepthBasis','Study');tap.DepthBasis=params.DepthBasis
        taps.append(tap)
    cutters=doc.addObject('Part::Compound','EndThreadCutters');cutters.Links=taps
    final=doc.addObject('Part::Cut','PreparedBeam');final.Base=blank;final.Tool=cutters
    final.addProperty('App::PropertyString','PolariVariant','Polari');final.PolariVariant='voron02-B200-both-ends-M3-depth-study'
    final.addProperty('App::PropertyString','ManufacturingStatus','Polari');final.ManufacturingStatus='geometry study; no cutting process, torque, thread-fit or physical qualification'
    doc.recompute()
    report={'schema':'polari.prepared-beam-reference.v1','units':'mm','source':{'path':str(source_path),'sha256':expected_sha,
             'upstream_step_sha256':UPSTREAM_STEP_SHA256,'revision':UPSTREAM_REVISION,'product_definition':2452808,
             'source_geometry':geometry(source),'central_pilot_diameter_mm':2.55,'frame':'source definition local; longitudinalZ, centeredx/y0, endpoints−100/+100mm; not whole-printer placement'},
            'workbench':{'commit':provenance['commit'],'manifest_sha256':sha(wb/'SOURCE.json')},
            'engine_version':A.Version(),'thread':{'size':'M3','pitch_mm':.5,'handedness':'RH','ends':'both',
                'depth_mm':depth,'depth_basis':params.DepthBasis,'fit_class':None,'material':None,
                'note':'Source pilot2.55mm exceeds basic internalminor2.458734mm; retainedpilot truncates the ideal crest. Do not replace it with a2.5mm assumed drill.'},
            'numerical_construction':{'cutter_outside_overrun_mm':.5,'basis':'one-pitch external extension avoids coincident end caps; internaldepth remains uservalue','boolean_strategy':'one native Part::Cut with disconnected compound cutters; sequential cuts yielded invalid OCCT shape and were rejected'},
            'safety':{'native_constrained_depth_range_mm':[.5,length/2-.5],'keeps_end_cutters_disjoint':True,'expression_guard':'EffectiveDepthMm=min(max(ThreadDepthMm,0.5),SourceLengthMm/2-0.5); assess refuses requested/effective mismatch; FloatConstraint is UI-only'},
            'gui_verified':False,'cases':{}}
    def assess(label):
        sh=final.Shape
        assert sh.isValid() and len(sh.Solids)==1
        rec=geometry(sh);d=float(params.ThreadDepthMm)
        assert abs(d-float(params.EffectiveDepthMm))<1e-9, 'requested depth outside safe range'
        rec['depth_mm']=d;rec['removed_volume_mm3']=source.Volume-sh.Volume
        assert rec['removed_volume_mm3']>0
        assert max(abs(x-y) for x,y in zip(bounds(sh),b))<1e-5
        rec['upper_pitch_probe']=pitch_probe(sh,b[5]-d,b[5])
        rec['lower_pitch_probe']=pitch_probe(sh,b[2],b[2]+d)
        # Removed material must lie inside the central2mm-radius tube,
        # and cannot extend into the middle region between tapped ends.
        removed=source.common(doc.EndThreadCutters.Shape)
        assert removed.isValid()
        rec['removed_intersection_volume_mm3']=removed.Volume
        rec['removed_volume_balance_error_mm3']=abs(removed.Volume-rec['removed_volume_mm3'])
        assert rec['removed_volume_balance_error_mm3']<.01
        tube=Part.makeCylinder(2,length,A.Vector(0,0,b[2]))
        rec['removed_outside_central_tube_mm3']=removed.cut(tube).Volume
        middle=Part.makeBox(20,20,length-2*d,A.Vector(-10,-10,b[2]+d))
        rec['removed_between_end_zones_mm3']=removed.common(middle).Volume
        print('LOCALITY',label,rec['removed_volume_balance_error_mm3'],rec['removed_outside_central_tube_mm3'],rec['removed_between_end_zones_mm3'],flush=True)
        assert abs(rec['removed_outside_central_tube_mm3'])<1e-6
        assert abs(rec['removed_between_end_zones_mm3'])<1e-6
        stem='B200-bothends-M3-depth'+format(d,'g')+'-study'
        doc.saveAs(str(out/(stem+'.FCStd')))
        Part.export([final],str(out/(stem+'.step')))
        restored=Part.Shape();restored.read(str(out/(stem+'.step')))
        assert restored.isValid() and len(restored.Solids)==1
        rec['step_relative_volume_error']=abs(restored.Volume-sh.Volume)/sh.Volume
        assert rec['step_relative_volume_error']<.001
        mesh=MeshPart.meshFromShape(Shape=restored,LinearDeflection=.025,AngularDeflection=.15,Relative=False)
        assert mesh.isSolid();mesh.write(str(out/(stem+'.stl')))
        rec['mesh']={'geometry_basis':'validated STEP reimport; direct native tessellation had boundary defects and was rejected','facets':mesh.CountFacets,'watertight':True,'linear_deflection_mm':.025,'angular_deflection_rad':.15,
                     'relative_volume_error':abs(mesh.Volume-sh.Volume)/sh.Volume}
        assert rec['mesh']['relative_volume_error']<.01
        report['cases'][label]=rec
        return stem
    stem=assess('chosen_depth')
    original_volume=final.Shape.Volume
    A.closeDocument(doc.Name);FSCacheRemoveThreaded();doc=A.openDocument(str(out/(stem+'.FCStd')))
    params=doc.Parameters;final=doc.PreparedBeam
    for obj in doc.Objects:
        if hasattr(obj,'Shape'):obj.touch()
    doc.recompute()
    report['native_reopen_recompute_volume_error_mm3']=abs(final.Shape.Volume-original_volume)
    print('NATIVE_REOPEN',report['native_reopen_recompute_volume_error_mm3'],flush=True)
    report['native_recompute_volume_tolerance_mm3']=.01
    report['native_recompute_tolerance_basis']='numerical Boolean/integration comparison knob; not manufacturing tolerance'
    assert report['native_reopen_recompute_volume_error_mm3']<.01
    assert final.Shape.isValid() and len(final.Shape.Solids)==1
    # Explicitly test source-safe property bounds, then a saved depth edit.
    params.ThreadDepthMm=length
    params.recompute()
    report['safety']['out_of_range_request_mm']=float(params.ThreadDepthMm)
    report['safety']['out_of_range_effective_depth_mm']=float(params.EffectiveDepthMm)
    print('DEPTH_GUARD',float(params.ThreadDepthMm),float(params.EffectiveDepthMm),flush=True)
    guarded_depth=float(params.EffectiveDepthMm)
    params.ThreadDepthMm=depth
    params.recompute()
    assert guarded_depth<length/2
    changed_depth=8. if abs(depth-8)>1e-6 else 10.
    params.ThreadDepthMm=changed_depth;doc.recompute();edit_stem=assess('edited_depth')
    assert (report['cases']['edited_depth']['removed_volume_mm3'] < report['cases']['chosen_depth']['removed_volume_mm3']) == (changed_depth<depth)
    edited_volume=final.Shape.Volume
    A.closeDocument(doc.Name);FSCacheRemoveThreaded();doc=A.openDocument(str(out/(edit_stem+'.FCStd')))
    assert float(doc.Parameters.ThreadDepthMm)==changed_depth
    for obj in doc.Objects:
        if hasattr(obj,'Shape'):obj.touch()
    doc.recompute()
    report['edited_native_reopen_volume_error_mm3']=abs(doc.PreparedBeam.Shape.Volume-edited_volume)
    print('EDITED_REOPEN',report['edited_native_reopen_volume_error_mm3'],flush=True)
    assert report['edited_native_reopen_volume_error_mm3']<.01
    assert doc.PreparedBeam.Shape.isValid() and len(doc.PreparedBeam.Shape.Solids)==1
    A.closeDocument(doc.Name)
    # Reuse the Polari mathematical basic thread contract as a NAMED
    # counterpart, not a claim that rounded WB roots equal its flat profile.
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    from mech.custom.threads.metric_basic import thread_spec
    report['math_counterpart']={'spec':thread_spec('M3',pitch_mm=.5,length_mm=depth,gender='internal',handedness='RH',units='mm'),
        'module':'mech.custom.threads.metric_basic','source_sha256':sha(Path(__file__).resolve().parents[1]/'threads/metric_basic.py'),
        'geometry_equivalence':False,'reason':'Polari basic flat-truncated60degree field differs from WB rounded cutter; actual sourcepilot also truncates crest',
        'source_pilot_union_required':True,'local_field_axis_mapping':{'upper':'field+w points source−Z from+100','lower':'field+w points source+Z from−100'}}
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    files={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix.lower() in ('.fcstd','.step','.stl') or p.name=='REPORT.json'}
    (out/'MANIFEST.json').write_text(json.dumps({'generated_at':datetime.now(timezone.utc).isoformat(),'generator_sha256':sha(__file__),
        'fasteners_helper_sha256':sha(Path(__file__).with_name('chassis_fasteners.py')),'files':files},indent=2)+'\n')
    print('PREPARED_BEAM_PASS',json.dumps({k:v['removed_volume_mm3'] for k,v in report['cases'].items()}),flush=True)


if os.environ.get('CHASSIS_BEAM_OUT'):
    try:
        build(os.environ['CHASSIS_BEAM_SOURCE'],os.environ['CHASSIS_BEAM_SOURCE_SHA256'],os.environ['CHASSIS_BEAM_OUT'],
              os.environ['CHASSIS_FASTENERS_WB'],float(os.environ['CHASSIS_BEAM_DEPTH_MM']))
    except Exception:
        import traceback
        traceback.print_exc()
        raise
