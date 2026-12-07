"""Opt-in pinned-source D/E/H preparation and reusable variant catalog.

Shares pinned workbench, bounds, geometry and pitch helpers with the B study.
Native feature/validation flow follows its frozen compound-cut implementation;
B build is source-specific and intentionally is not monkey-patched or edited.
CHASSIS_VARIANTS_{OUT,SOURCE_ROOT,CASES,DEPTH_MM} and CHASSIS_FASTENERS_WB
are explicit inputs. CASES is a comma-separated subset of D,E,H.
12mm/8mm depths are study choices, not manual manufacturing requirements.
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
# Explicit source identity is independent of manual preparation letter.
BINDINGS = {
    'D': {'product_definition':2452807, 'source_label':'1515_200mm - D', 'object':'Part__Feature002', 'path':'beam-definitions/1515_200mm - D.step', 'sha256':'660de595913378757338d94f461ba5b73d5516aea99e815109f47fa9f2545496', 'page':14, 'holes':[('X',-92.5),('X',92.5),('Y',-92.5)]},
    'E': {'product_definition':2452809, 'source_label':'1515_200mm - E', 'object':'Part__Feature', 'path':'beam-definitions/1515_200mm - E.step', 'sha256':'8ccf5244d9707ad1947d888ee9650c55fddef4a2ed5599b00b86ba34e90ac5dd', 'page':14, 'holes':[('X',-70.5)]},
    'H': {'product_definition':2452810, 'source_label':'1515_200mm - C', 'object':'Part__Feature001', 'path':'beam-definitions/1515_200mm - C.step', 'sha256':'4543e1da07e7b03a041a92405c624191ffe93f91db1f89a90310d4339fb19245', 'page':15, 'holes':[('Y',-92.5),('Y',92.5)]},
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_binding(letter, source_root):
    if letter not in BINDINGS:
        raise ValueError('Supported manual preparation variants are D, E, H')
    spec = dict(BINDINGS[letter])
    root = Path(source_root).resolve()
    reconciliation = json.loads((root/'BEAM_RECONCILIATION.json').read_text())
    if reconciliation['source_sha256'] != UPSTREAM_STEP_SHA256:
        raise ValueError('Wrong original source STEP identity')
    rows = [r for r in reconciliation['beams'] if r['freecad_object'] == spec['object']]
    if len(rows) != 1:
        raise ValueError('Source occurrence binding must be unique')
    row = rows[0]
    for key, expected in [('source_product_definition',spec['product_definition']),('source_label',spec['source_label']),('source_local_step',spec['path']),('manual_designation',letter)]:
        if row[key] != expected:
            raise ValueError('Source binding mismatch: '+key)
    if sha(root/spec['path']) != spec['sha256']:
        raise ValueError('Pinned source definition hash mismatch')
    spec.update(manual_designation=letter, occurrence_key=row['source_occurrence_key'], reconciliation_sha256=sha(root/'BEAM_RECONCILIATION.json'))
    return spec


def build(letter, source_root, out_path, wb_path, depth):
    spec = source_binding(letter, source_root)
    source_path = Path(source_root)/spec['path']
    expected_sha = spec['sha256']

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
    assert central, 'Exact pinned source must retain measured2.55mm central pilot'
    length = b[5]-b[2]
    if not math.isfinite(depth) or not 5 <= depth <= length/2-.5:
        raise ValueError('Validated export depth must lie within5..(sourceLength/2-0.5)mm; pitch probe requires 5mm end zone')
    out = Path(out_path).resolve(); out.mkdir(parents=True, exist_ok=True)
    doc = A.newDocument('Voron'+letter+'200Prepared')
    params = doc.addObject('App::FeaturePython', 'Parameters')
    params.addProperty('App::PropertyFloatConstraint','ThreadDepthMm','Study')
    params.ThreadDepthMm = (depth,.5,length/2-.5,.5)
    for prop,value in [('SourceLengthMm',length),('LowerEndZMm',b[2]),('UpperEndZMm',b[5]),('PilotDiameterMm',2.55)]:
        params.addProperty('App::PropertyFloat',prop,'Source');setattr(params,prop,value);params.setEditorMode(prop,1)
    params.addProperty('App::PropertyFloat','EffectiveDepthMm','Study')
    params.setExpression('EffectiveDepthMm','min(max(ThreadDepthMm, 0.5), SourceLengthMm / 2 - 0.5)')
    params.setEditorMode('EffectiveDepthMm',1)
    for prop,value in [('DepthBasis','explicit study parameter; manual page '+str(spec['page'])+' M3x0.5 both ends, no depth specified'),
                       ('ToleranceClass','unspecified'),('MaterialGrade','unspecified'),
                       ('ThreadGeometry','pinned workbench nominal helical cutter, no flutes/runout/fit certification')]:
        params.addProperty('App::PropertyString',prop,'Study');setattr(params,prop,value)
    blank = doc.addObject('Part::Feature','ExactSourceBeam')
    blank.Shape = source
    for prop,value in [('SourceSha256',expected_sha),('UpstreamStepSha256',UPSTREAM_STEP_SHA256),
                       ('SourceProductDefinition',str(spec['product_definition'])),('SourceRevision',UPSTREAM_REVISION),
                       ('PolariVariant','voron02-source-pd'+str(spec['product_definition'])+'-manual-'+letter+'200')]:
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
    final.addProperty('App::PropertyString','PolariVariant','Polari');final.PolariVariant='voron02-manual-'+letter+'200-both-ends-M3-depth-study'
    final.addProperty('App::PropertyString','ManufacturingStatus','Polari');final.ManufacturingStatus='geometry study; no cutting process, torque, thread-fit or physical qualification'
    doc.recompute()
    report={'schema':'polari.prepared-beam-reference.v1','units':'mm','source':{'path':str(source_path),'sha256':expected_sha,
             'upstream_step_sha256':UPSTREAM_STEP_SHA256,'revision':UPSTREAM_REVISION,'product_definition':spec['product_definition'],'binding':spec,
             'source_geometry':geometry(source),'central_pilot_diameter_mm':2.55,'frame':'source definition local; longitudinalZ, centeredx/y0, endpoints−100/+100mm; not whole-printer placement'},
            'workbench':{'commit':provenance['commit'],'manifest_sha256':sha(wb/'SOURCE.json')},
            'engine_version':A.Version(),'thread':{'size':'M3','pitch_mm':.5,'handedness':'RH','ends':'both',
                'depth_mm':depth,'depth_basis':params.DepthBasis,'fit_class':None,'material':None,
                'note':'Source pilot2.55mm exceeds basic internalminor2.458734mm; retainedpilot truncates the ideal crest. Do not replace it with a2.5mm assumed drill.'},
            'numerical_construction':{'cutter_outside_overrun_mm':.5,'basis':'one-pitch external extension avoids coincident end caps; internaldepth remains uservalue','boolean_strategy':'one native Part::Cut with disconnected compound cutters; sequential cuts yielded invalid OCCT shape and were rejected'},
            'safety':{'native_constrained_depth_range_mm':[.5,length/2-.5],'keeps_end_cutters_disjoint':True,'expression_guard':'EffectiveDepthMm=min(max(ThreadDepthMm,0.5),SourceLengthMm/2-0.5); assess refuses requested/effective mismatch; FloatConstraint is UI-only'},
            'gui_verified':False,'export_contact_boolean_fitness':'unqualified: STEP volume/bounds/mesh checks do not certify arbitrary contact Booleans; shared-boundary diagnostic can fail','cases':{}}
    def assess(label):
        sh=final.Shape
        assert sh.isValid() and len(sh.Solids)==1
        rec=geometry(sh);d=float(params.ThreadDepthMm)
        assert abs(d-float(params.EffectiveDepthMm))<1e-9, 'requested depth outside safe range'
        assert d >= 5, 'Export requires validated end pitch probe window'
        rec['depth_mm']=d;rec['removed_volume_mm3']=source.Volume-sh.Volume
        assert rec['removed_volume_mm3']>0
        assert max(abs(x-y) for x,y in zip(bounds(sh),b))<1e-5
        rec['upper_pitch_probe']=pitch_probe(sh,95,98)
        rec['lower_pitch_probe']=pitch_probe(sh,-98,-95)
        difference = sh.cut(source)
        rec['shared_boundary_difference_diagnostic'] = {'valid':difference.isValid(), 'raw_volume_mm3':difference.Volume, 'usable_as_containment_proof':False, 'reason':'OCCT shared-boundary final.cut(source) returned near-whole-beam volume on D despite native subtractive dependency; retained as rejected diagnostic. Validation uses source/cutter intersection volume balance, locality and independent hole probes.'}
        print('DIFFERENCE_DIAGNOSTIC',label,json.dumps(rec['shared_boundary_difference_diagnostic']),flush=True)
        box = Part.makeBox(20,20,1,A.Vector(-10,-10,96))
        control = sh.common(box)
        rec['native_box_positive_control'] = {'valid':control.isValid(),'volume_mm3':control.Volume,'box_bounds_mm':[-10,-10,96,10,10,97],'acceptance_volume_range_mm3':[50,150],'basis':'nontrivial native final end slice; numerical sanity range, not manufacturing tolerance'}
        assert control.isValid() and 50 < control.Volume < 150, rec['native_box_positive_control']
        rec['access_holes'] = []
        for axis,z in spec['holes']:
            direction = A.Vector(1,0,0) if axis == 'X' else A.Vector(0,1,0)
            start = A.Vector(-10,0,z) if axis == 'X' else A.Vector(0,-10,z)
            # A 0.01mm radial inset avoids coincident-cylinder kernel ambiguity.
            probe = Part.makeCylinder(1.49,20,start,direction)
            before,after = source.common(probe).Volume,sh.common(probe).Volume
            assert abs(before) < 1e-6 and abs(after) < 1e-6, (axis,z,before,after)
            rec['access_holes'].append({'axis':axis,'z_mm':z,'source_radius_mm':1.5,'probe_radius_mm':1.49,'source_material_mm3':before,'prepared_material_mm3':after})
        rec['pitch_probe_scope'] = 'z95..98 and -98..-95 avoid transverse holes at +/-92.5; no continuous engagement claim across access holes'
        # Removed material must lie inside the central2mm-radius tube,
        # and cannot extend into the middle region between tapped ends.
        removed=source.common(doc.EndThreadCutters.Shape)
        assert removed.isValid()
        rec['removed_intersection_volume_mm3']=removed.Volume
        rec['removed_volume_balance_error_mm3']=abs(removed.Volume-rec['removed_volume_mm3'])
        print('VOLUME_BALANCE',label,rec['removed_intersection_volume_mm3'],rec['removed_volume_mm3'],rec['removed_volume_balance_error_mm3'],flush=True)
        assert rec['removed_volume_balance_error_mm3']<.01, rec['removed_volume_balance_error_mm3']
        tube=Part.makeCylinder(2,length,A.Vector(0,0,b[2]))
        rec['removed_outside_central_tube_mm3']=removed.cut(tube).Volume
        middle=Part.makeBox(20,20,length-2*d,A.Vector(-10,-10,b[2]+d))
        rec['removed_between_end_zones_mm3']=removed.common(middle).Volume
        print('LOCALITY',label,rec['removed_volume_balance_error_mm3'],rec['removed_outside_central_tube_mm3'],rec['removed_between_end_zones_mm3'],flush=True)
        assert abs(rec['removed_outside_central_tube_mm3'])<1e-6
        assert abs(rec['removed_between_end_zones_mm3'])<1e-6
        stem=letter+'200-sourcePD'+str(spec['product_definition'])+'-bothends-M3-depth'+format(d,'g')+'-study'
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
    print('PREPARED_VARIANT_PASS',json.dumps({k:v['removed_volume_mm3'] for k,v in report['cases'].items()}),flush=True)

    return report


def run(source_root, out_root, wb_path, letters, depth):
    """Sequential native builds; failed variants are explicit and never catalogued as usable."""
    import traceback
    if os.environ.get('CHASSIS_BEAM_OUT') or os.environ.get('CHASSIS_FASTENERS_OUT'):
        raise ValueError('Other standalone generator output variables must be unset')
    if not letters or len(set(letters)) != len(letters) or any(x not in BINDINGS for x in letters):
        raise ValueError('Choose distinct D,E,H variants')
    out = Path(out_root).resolve();out.mkdir(parents=True,exist_ok=True)
    catalog_path = out/'CATALOG.json'
    catalog = json.loads(catalog_path.read_text()) if catalog_path.exists() else {'schema':'polari.prepared-source-variants.v1','variants':{}}
    catalog.update(units='mm', frame='source definition local, longitudinal Z; source placement must be applied separately', limitations=['Derived nominal geometry, not manufacturing fit certification','Manual H maps to source C product definition; manual C stays untapped','12mm and 8mm are study depths; manual depth unknown','Transverse holes interrupt thread locally; engagement strength unassessed'])
    for letter in letters:
        variant_out=out/letter;variant_out.mkdir(exist_ok=True)
        try:
            report=build(letter,source_root,variant_out,wb_path,depth)
            if (variant_out/'FAILED.json').exists():
                (variant_out/'FAILED.json').rename(variant_out/'REJECTED-PRIOR-ATTEMPT.json')
            entry={'status':'validated','binding':report['source']['binding'],'manifest':letter+'/MANIFEST.json','manifest_sha256':sha(variant_out/'MANIFEST.json'),'cases':report['cases']}
        except Exception as exc:
            entry={'status':'failed','binding':BINDINGS[letter],'error':type(exc).__name__+': '+str(exc),'traceback':traceback.format_exc(),'usable_assets':False}
            (variant_out/'FAILED.json').write_text(json.dumps(entry,indent=2)+'\n')
            traceback.print_exc()
        catalog['variants'][letter]=entry
        catalog_path.write_text(json.dumps(catalog,indent=2)+'\n')
    # Untapped C is a direct source binding, never silently replaced by prepared H.
    cpath=Path(source_root)/'beam-definitions/1515_200mm - C002.step'
    csha='baef432ebcf83d3dbe7ee9f9dcd8c86ba78c963a2c77e9574223897541fbed48'
    if sha(cpath) != csha:
        raise ValueError('Untapped C source hash mismatch')
    catalog['untapped_manual_C']={'status':'source-direct','path':str(cpath),'sha256':csha,'product_definition':2452810,'source_object':'Part__Feature013','preparation':'no taps added; manual page13 does not specify end tapping'}
    catalog_path.write_text(json.dumps(catalog,indent=2)+'\n')
    return catalog


if os.environ.get('CHASSIS_VARIANTS_OUT'):
    run(os.environ['CHASSIS_VARIANTS_SOURCE_ROOT'],os.environ['CHASSIS_VARIANTS_OUT'],os.environ['CHASSIS_FASTENERS_WB'],os.environ['CHASSIS_VARIANTS_CASES'].split(','),float(os.environ['CHASSIS_VARIANTS_DEPTH_MM']))
