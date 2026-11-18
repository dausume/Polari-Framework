"""Explicit M3x5x4 IUT-style heat-insert candidate from pinned workbench.

FreeCADCmd: CHASSIS_HEAT_INSERT_ROOT, CHASSIS_HEAT_INSERT_OUT. This is a
source-backed dimensional approximation, not a vendor-exact source insert.
Actual threads and opposed knurls are generated; thermal installation,
plastic deformation and retention strength are not inferred from geometry.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

BOM_SHA='93b912151c0c6791cc4f6f7e84e8c5ba76adca3bbc26aab2aa000a8739bd8fcf'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(root_path,out_path):
    import FreeCAD as A
    import Part
    import Mesh
    import MeshPart
    root=Path(root_path).resolve();out=Path(out_path).resolve();out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from chassis_fasteners import setup_workbench,bounds,pitch_probe
    wb,wb_source=setup_workbench(root/'fasteners/FastenersWB')
    from FastenersCmd import FSScrewObject
    from FastenerBase import FsData,FsTitles,FSParam,FSCacheRemoveThreaded
    assert FSParam.GetInt('ScrewToolbarThreadGeneration',0)==0
    bom_root=root.parent/'voron-20261117/bom';bom_path=bom_root/'configurator/bom_0.2.js'
    bom_manifest=json.loads((bom_root/'MANIFEST.json').read_text())
    assert sha(bom_path)==BOM_SHA==bom_manifest['files']['configurator/bom_0.2.js']['sha256']
    source_path=bom_root/'SOURCE.json';assert sha(source_path)==bom_manifest['files']['SOURCE.json']['sha256']
    source=json.loads(source_path.read_text())
    key='M3 Brass heatstake inserts - short M3x5x4'
    configs={name:json.loads(body) for name,body in re.findall(r'var\s+(\w+)\s*=\s*(\{.*?\});',bom_path.read_text(),re.S)}
    assert configs['bom']['Fasteners'][key]==50 and configs['upgrade_bom']['Fasteners'][key]==50
    table=dict(zip(FsTitles['IUTHeatInsertdef'],FsData['IUTHeatInsertdef']['M3']))
    assert table['Length']==5.74 and table['ExtDia']==4.55
    implementation=wb/'FsFunctions/FSmakeHeatInsert.py';implementation_text=implementation.read_text()
    assert 'CreateInnerThreadCutter(dia, P, A + P)' in implementation_text
    assert 'CreateKnurlCutter' in implementation_text
    doc=A.newDocument('M3x5x4IUTHeatInsertCandidate')
    insert=doc.addObject('Part::FeaturePython','HeatInsert');FSScrewObject(insert,'IUTHeatInsert',None)
    insert.Diameter='M3';insert.Thread=False;insert.LeftHanded=False
    doc.recompute()
    defaults={'Length_mm':float(insert.Length),'ExternalDiam_mm':float(insert.ExternalDiam),'bounds_mm':bounds(insert.Shape)}
    assert abs(defaults['Length_mm']-5.74)<1e-9 and abs(defaults['ExternalDiam_mm']-4.55)<1e-9
    # Set explicit overrides after the diameter-change callback has applied
    # defaults; otherwise that callback can restore the table dimensions.
    insert.Length=4.;insert.ExternalDiam=5.;insert.Thread=True;insert.LeftHanded=False
    for prop,text in [('GeometryQualification','IUT-style approximate candidate at BOM M3x5x4 dimensions, not vendor-exact source geometry'),
                      ('ThreadCutterLimitation','Pinned implementation uses default table A+P=6.24 mm cutter even with custom Length; custom lengths require coverage revalidation'),
                      ('MaterialDescription','Brass per BOM; alloy, density, strength and thermal properties unspecified'),
                      ('InstallationQualification','Heatstaking requires host thermal/deformation assessment; geometric interference alone is not installation failure')]:
        insert.addProperty('App::PropertyString',prop,'Provenance');setattr(insert,prop,text)
    doc.recompute()
    report={'schema':'polari.heat-insert-candidate.v1','units':'mm','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,
        'bom':{'path':str(bom_path),'sha256':BOM_SHA,'source_metadata_sha256':sha(source_path),
            'source_metadata':source,'description':key,'main_bom_allowance':50,'upgrade_bom_allowance':50,
            'count_scope':'Distinct configurator options, not quantities to add; eight drive-preparation/source instances are a subset and are not added to50',
            'dimension_interpretation':'M3 internal thread, nominal external diameter5mm, axial length4mm'},
        'workbench':{'commit':wb_source['commit'],'manifest_sha256':sha(wb/'SOURCE.json'),
            'implementation_path':'FsFunctions/FSmakeHeatInsert.py','implementation_sha256':sha(implementation),
            'table_path':'FsData/HeatInserts.csv','table_sha256':sha(wb/'FsData/HeatInserts.csv'),'M3_default_table':table},
        'default_M3_before_override':defaults,'explicit_candidate_properties':{'Type':'IUTHeatInsert','Diameter':'M3','Length_mm':4.,'ExternalDiam_mm':5.,'Thread':True,'LeftHanded':False},
        'thread_cutter':{'requested_body_length_mm':4.,'default_table_A_mm':5.74,'pitch_mm':.5,'implementation_cutter_length_mm':6.24,
            'basis':'Pinned factory rotates the A+P helical cutter180deg about X; length is not recomputed from the custom body length',
            'limitation':'Measured pitch and material/void samples establish finite coverage only; no manufactured engagement, end-runout or mating-fit claim'},
        'outer_profile':{'style':'IUT template, axially scaled from default5.74 to4 and external diameter explicitly5',
            'knurls':'Thread=True invokes two opposed CreateKnurlCutter calls; not vendor-specific knurl dimensions'},
        'material':{'description':'Brass','description_basis':'BOM string','alloy':None,'density_kg_m3':None,'strength':None,'thermal_properties':None},
        'source_comparison_targets':{'product_definitions':[2452904,2452933],'observed_drive_occurrences':8,
            'geometry_equivalence_established':False,'note':'Exact source profiles and host pockets are measured independently; no candidate binding to those physical occurrences'},
        'physical_installation_verified':False,'thermal_deformation_retention_verified':False,'cases':{}}
    def assess(label,length,diameter,export):
        shape=insert.Shape
        assert insert.Thread and not insert.LeftHanded
        assert abs(float(insert.Length)-length)<1e-9 and abs(float(insert.ExternalDiam)-diameter)<1e-9
        assert shape.isValid() and len(shape.Solids)==1
        b=bounds(shape)
        assert abs(b[2]+length)<1e-5 and abs(b[5])<1e-5,(label,b)
        cylinders=[f.Surface.Radius for f in shape.Faces if isinstance(f.Surface,Part.Cylinder)
            and abs(abs(f.Surface.Axis.z)-1)<1e-7 and math.hypot(f.Surface.Center.x,f.Surface.Center.y)<1e-6 and f.Area>1e-8]
        assert cylinders and abs(max(cylinders)*2-diameter)<1e-5,(label,cylinders)
        rec={'properties':{'Length_mm':float(insert.Length),'ExternalDiam_mm':float(insert.ExternalDiam),'Thread':bool(insert.Thread)},
             'valid':True,'solids':1,'volume_mm3':shape.Volume,'bounds_mm':b,
             'maximum_coaxial_cylinder_diameter_mm':max(cylinders)*2,'pitch_probe':pitch_probe(shape,-length,0)}
        coverage=[]
        # Independent point membership at an internal flank radius: each half-
        # millimetre band should contain both thread material and groove void.
        for band in range(int(length/.5)):
            start=-length+band*.5
            for angle in [0,17,90]:
                theta=math.radians(angle);samples=[]
                for offset in [.025,.125,.225,.325,.425,.475]:
                    point=A.Vector(1.35*math.cos(theta),1.35*math.sin(theta),start+offset)
                    samples.append(shape.isInside(point,1e-8,False))
                varied=any(samples) and not all(samples)
                coverage.append({'band_z_mm':[start,start+.5],'theta_deg':angle,'material_samples':samples,'material_and_void_present':varied})
                if angle!=0 and 0<band<int(length/.5)-1:assert varied,(label,'missing off-seam internal thread variation',band,angle)
        rec['thread_coverage_samples']={'radius_mm':1.35,'z_offsets_mm':[.025,.125,.225,.325,.425,.475],
            'tolerance_mm':1e-8,'boundary_included':False,'bands':coverage,
            'all_sampled_bands_have_material_and_void':all(c['material_and_void_present'] for c in coverage),
            'all_off_seam_bands_have_material_and_void':all(c['material_and_void_present'] for c in coverage if c['theta_deg']!=0),
            'axis_aligned_classifier_caveat':'Theta0 is retained as a diagnostic; native membership can disagree with line intersection at this angular seam',
            'continuous_full_thread_certified':False}
        line_checks=[]
        for angle in [0,17,90]:
            theta=math.radians(angle);xy=[1.35*math.cos(theta),1.35*math.sin(theta)]
            line=Part.makeLine(A.Vector(*xy,-length),A.Vector(*xy,0))
            intersection=shape.common(line)
            intervals=sorted([[e.BoundBox.ZMin,e.BoundBox.ZMax] for e in intersection.Edges])
            full=[v for v in intervals if v[0]>-length+1e-5 and v[1]<-1e-5]
            centers=[sum(v)/2 for v in full];gaps=[b-a for a,b in zip(centers,centers[1:])]
            assert gaps and max(abs(g-.5) for g in gaps)<1e-5
            disagreements=[]
            for band in coverage:
                if band['theta_deg']!=angle:continue
                for offset,inside in zip([.025,.125,.225,.325,.425,.475],band['material_samples']):
                    z=band['band_z_mm'][0]+offset
                    if any(abs(z-edge)<1e-6 for interval in intervals for edge in interval):continue
                    in_intervals=any(lo<z<hi for lo,hi in intervals)
                    if inside!=in_intervals:disagreements.append({'z_mm':z,'point_inside':inside,'inside_line_intersection':in_intervals})
            if angle!=0:assert not disagreements,(label,'off-seam classifier/line disagreement',angle)
            line_checks.append({'theta_deg':angle,'material_intervals_z_mm':intervals,
                'unclipped_flank_intervals_z_mm':full,'unclipped_flank_interval_span_mm':[full[0][0],full[-1][1]],
                'end_clipped_intervals_z_mm':[v for v in intervals if v not in full],
                'unclipped_interval_center_pitch_mm':gaps,'point_line_disagreements':disagreements})
        rec['independent_line_coverage']=line_checks
        rec['contact_kernel_qualification']='Not certified: angular-seam membership disagreements are explicitly retained; off-seam finite probes and line intervals agree'
        rec['thread_end_interpretation']='Material intervals truncated at the z=0 and z=-Length body caps are partial end intervals, not proof of missing interior thread; circumferential full-form/runout span remains unqualified'
        if export:
            stem='M3x5x4-IUT-style-candidate'
            doc.saveAs(str(out/(stem+'.FCStd')))
            Part.export([insert],str(out/(stem+'.step')))
            exchange=Part.Shape();exchange.read(str(out/(stem+'.step')))
            assert exchange.isValid() and len(exchange.Solids)==1
            rec['step_relative_volume_error']=abs(exchange.Volume-shape.Volume)/shape.Volume
            rec['step_max_bound_error_mm']=max(abs(x-y) for x,y in zip(bounds(exchange),b))
            assert rec['step_relative_volume_error']<1e-4 and rec['step_max_bound_error_mm']<1e-5
            mesh=MeshPart.meshFromShape(Shape=shape,LinearDeflection=.025,AngularDeflection=.15,Relative=False)
            basis='native BRep tessellation'
            if not mesh.isSolid():
                mesh=MeshPart.meshFromShape(Shape=exchange,LinearDeflection=.025,AngularDeflection=.15,Relative=False)
                basis='STEP-reimport tessellation after native closure failure; no geometry equivalence claim'
            assert mesh.isSolid(),'Unrepaired mesh closure required'
            mesh.write(str(out/(stem+'.stl')));loaded=Mesh.Mesh(str(out/(stem+'.stl')))
            assert loaded.isSolid() and not loaded.hasNonManifolds() and not loaded.hasNonUniformOrientedFacets()
            rec['mesh']={'facets':loaded.CountFacets,'closed':True,'nonmanifold_edges':False,'inconsistent_winding':False,
                'linear_deflection_mm':.025,'angular_deflection_rad':.15,'basis':basis,'repair_performed':False,
                'relative_volume_error':abs(loaded.Volume-shape.Volume)/shape.Volume}
            assert rec['mesh']['relative_volume_error']<.01
        report['cases'][label]=rec
        print('HEAT_INSERT_CASE',label,shape.Volume,b,rec['thread_coverage_samples']['all_sampled_bands_have_material_and_void'],flush=True)
        return shape.Volume
    baseline=assess('explicit_M3x5x4',4.,5.,True)
    doc_name=doc.Name;A.closeDocument(doc_name);FSCacheRemoveThreaded()
    doc=A.openDocument(str(out/'M3x5x4-IUT-style-candidate.FCStd'));insert=doc.HeatInsert
    insert.touch();doc.recompute()
    report['cache_cleared_reopen_volume_delta_mm3']=abs(insert.Shape.Volume-baseline)
    assert report['cache_cleared_reopen_volume_delta_mm3']<1e-4 and insert.Shape.isValid()
    # Reversible edits verify independent axial and radial parameters. These
    # are diagnostic knobs, not additional BOM or source variants.
    insert.Length=4.5;doc.recompute();assess('length_edit_4p5',4.5,5.,False)
    insert.ExternalDiam=5.2;doc.recompute();assess('length4p5_diameter5p2_edit',4.5,5.2,False)
    insert.Length=4.;insert.ExternalDiam=5.;doc.recompute()
    assert insert.Shape.isValid() and abs(insert.Shape.Volume-baseline)<1e-4
    doc.saveAs(str(out/'M3x5x4-restored-parameter-edit.FCStd'))
    A.closeDocument(doc.Name)
    report['parameter_edit_cycle']='Length4->4.5, external diameter5->5.2, restore4/5; changed geometry measured and restored volume within1e-4mm3 numerical knob'
    report['native_volume_comparison_tolerance_mm3']=1e-4
    report['tolerance_basis']='Numerical recompute comparison only, not physical/manufacturing clearance'
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    files={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix.lower() in ('.fcstd','.step','.stl') or p.name=='REPORT.json'}
    (out/'MANIFEST.json').write_text(json.dumps({'generator_sha256':sha(__file__),'files':files},indent=2)+'\n')
    print('HEAT_INSERT_CANDIDATE_COMPLETE',len(files),flush=True)


if os.environ.get('CHASSIS_HEAT_INSERT_OUT'):
    build(os.environ['CHASSIS_HEAT_INSERT_ROOT'],os.environ['CHASSIS_HEAT_INSERT_OUT'])
