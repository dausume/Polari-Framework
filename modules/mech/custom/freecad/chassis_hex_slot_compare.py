"""Separate centered-slot comparison of frozen original and chamfer-derived hexes.
No input geometry is changed. Optional thin-hex consideration uses the pinned
ISO4035 M3 table to construct a conservative outer envelope only; it is not a
resized ISO4032 nut or generated threaded ISO4035 variant.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import sys


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(root_path,out_path):
    import FreeCAD as A
    import Part
    root=Path(root_path).resolve();out=Path(out_path).resolve();out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from chassis_fasteners import setup_workbench,bounds
    wb,wb_manifest=setup_workbench(root/'fasteners/FastenersWB')
    import FastenersCmd
    from FastenerBase import FsData,FsTitles
    inputs={}
    def checked(folder,name):
        manifest_path=root/folder/'MANIFEST.json'
        manifest=json.loads(manifest_path.read_text());entry=manifest['files'][name]
        expected=entry if isinstance(entry,str) else entry['sha256']
        path=root/folder/name
        assert sha(path)==expected,'Changed frozen input '+str(path)
        inputs[str(path.relative_to(root))]=sha(path)
        inputs[str(manifest_path.relative_to(root))]=sha(manifest_path)
        return path
    study_path=checked('slot-nut-study','REPORT.json');study=json.loads(study_path.read_text())
    old=study['cases']['iso4032-M3'];center=next(x for x in old['axial_samples'] if x['z_mm']==0)
    assert center['radial_offset_mm']==0 and center['lateral_offset_mm']==0 and center['rotation_about_nut_axis_deg']==0
    assert old['base_x_mm']==-3.95 and old['height_mm']==2.4
    source_path=root/'source/beam-definitions/1515_200mm - B003.step'
    assert sha(source_path)==study['source']['sha256'];inputs[str(source_path.relative_to(root))]=sha(source_path)
    beam=Part.Shape();beam.read(str(source_path));assert beam.isValid() and len(beam.Solids)==1
    beam_boundary=Part.makeCompound(beam.Faces)
    placement=A.Placement(A.Matrix(*center['placement_source_local_rowmajor']))
    assert (placement.Base-A.Vector(-3.95,0,0)).Length<1e-12
    derived_report_path=checked('hex-chamfer-study','REPORT.json');derived=json.loads(derived_report_path.read_text())
    assert derived['cases']['60deg']['angle_deg']==60 and derived['cases']['67p5deg']['angle_deg']==67.5
    def step(path):
        shape=Part.Shape();shape.read(str(path));assert shape.isValid() and len(shape.Solids)==1;return shape
    def native(path,name):
        doc=A.openDocument(str(path));shape=doc.getObject(name).Shape.copy();A.closeDocument(doc.Name)
        assert shape.isValid() and len(shape.Solids)==1;return shape
    cases=[('original_WB_native',native(checked('fasteners','iso4032-M3.FCStd'),'Fastener')),
           ('original_WB_STEP',step(checked('fasteners','iso4032-M3.step'))),
           ('derived_60_native',native(checked('hex-chamfer-study','derived-hex-60deg.FCStd'),'ChamferCandidate')),
           ('derived_60_STEP',step(checked('hex-chamfer-study','derived-hex-60deg.step'))),
           ('derived_67p5_control_native',native(checked('hex-chamfer-study','derived-hex-67p5deg.FCStd'),'ChamferCandidate'))]
    report={'schema':'polari.centered-hex-chamfer-slot-comparison.v1','units':'mm','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,
        'pose':{'source_local_rowmajor':list(placement.toMatrix().A),'base_x_mm':-3.95,'lateral_y_mm':0,'axial_z_mm':0,'nut_roll_deg':0,
                'basis':'Exact unchanged centered ISO4032 pose from frozen slot study; no alignment or clearance optimization'},
        'source':study['source'],'cases':{},'matched_position_and_phase':True,'manufacturing_fit_certified':False,
        'scope':'Selected original WB and derived chamfer candidates only; not all hex nuts; source-installed rear nut pose is not used'}
    doc=A.newDocument('CenteredHexChamferComparison');obj=doc.addObject('Part::Feature','ExactB003');obj.Shape=beam
    for name,local in cases:
        actual=local.copy();actual.Placement=placement
        common=beam.common(actual);distance=beam.distToShape(actual)[0]
        boundary=Part.makeCompound(local.Faces)
        witnesses=[]
        # Reuse the unchanged original witness locations, not new optimized
        # positions. Membership and boundary distances use each original solid.
        for old_witness in center['strict_interior_witnesses']:
            point=A.Vector(*old_witness['source_local_mm']);q=placement.inverse().multVec(point)
            inside_beam=beam.isInside(point,1e-8,False);inside_nut=local.isInside(q,1e-8,False)
            row={'source_local_mm':list(point),'nut_local_mm':list(q),'inside_beam_strict':inside_beam,'inside_nut_strict':inside_nut,
                 'nut_axis_radius_mm':math.hypot(q.x,q.y),
                 'inside_protected_radius_2p75_cylinder':math.hypot(q.x,q.y)<2.75,
                 'beam_boundary_distance_mm':beam_boundary.distToShape(Part.Vertex(point))[0],
                 'nut_boundary_distance_mm':boundary.distToShape(Part.Vertex(q))[0]}
            witnesses.append(row)
        assert any(w['inside_beam_strict'] and w['inside_nut_strict'] for w in witnesses),'Original interference witness did not survive; investigate rather than infer clearance'
        # Remote clear control and deliberate wall intersection qualify this
        # local comparison without asserting general OCCT contact reliability.
        free=actual.copy();free.translate(A.Vector(-15,0,0));free_common=beam.common(free)
        forced=actual.copy();forced.translate(A.Vector(0,4,0));forced_common=beam.common(forced)
        forced_witness=False
        fp=placement.copy();fp.Base=fp.Base+A.Vector(0,4,0)
        for k in range(12):
            q=A.Vector(2.3*math.cos(k*math.pi/6),2.3*math.sin(k*math.pi/6),1.2);p=fp.multVec(q)
            if local.isInside(q,1e-8,False) and beam.isInside(p,1e-8,False):forced_witness=True;break
        assert free_common.isValid() and free_common.Volume==0 and beam.distToShape(free)[0]>1
        assert forced_common.isValid() and forced_common.Volume>1 and forced_witness
        report['cases'][name]={'native_or_exchange_volume_mm3':local.Volume,'native_minimum_distance_mm':distance,
            'common_is_valid':common.isValid(),'common_volume_mm3':common.Volume,'common_solid_count':len(common.Solids),
            'unchanged_pose_witnesses':witnesses,'status':'Interference remains at the unchanged centered pose',
            'negative_control':{'overlap_mm3':free_common.Volume,'distance_mm':beam.distToShape(free)[0]},
            'positive_control':{'overlap_mm3':forced_common.Volume,'strict_material_witness':forced_witness}}
        feature=doc.addObject('Part::Feature',name);feature.Shape=actual
        feature.addProperty('App::PropertyString','Qualification','Study');feature.Qualification='Unchanged centered pose: witnessed interference remains; no manufacturing fit claim'
        print('HEX_SLOT_CASE',name,common.Volume,json.dumps(witnesses),flush=True)
    # A separate standard is supported by the pinned source, rather than
    # shrinking the studied ISO4032 geometry until it clears.
    table_path=wb/'FsData/iso4035def.csv';table=dict(zip(FsTitles['ISO4035def'],FsData['ISO4035def']['M3']))
    assert table['P']==.5 and table['s_nom']==5.5 and table['m']==1.8
    width=table['s_nom'];height=table['m'];radius=width/math.sqrt(3)
    points=[A.Vector(radius*math.cos(k*math.pi/3),radius*math.sin(k*math.pi/3),0) for k in range(6)]
    envelope=Part.Face(Part.makePolygon(points+[points[0]])).extrude(A.Vector(0,0,height))
    thin_pose=A.Placement(A.Vector(-5.15+height/2,0,0),placement.Rotation)
    envelope.Placement=thin_pose
    thin_common=beam.common(envelope);thin_distance=beam.distToShape(envelope)[0]
    assert thin_common.isValid() and thin_common.Volume==0 and thin_distance>.09
    feature=doc.addObject('Part::Feature','ISO4035NominalOuterEnvelopeOnly');feature.Shape=envelope
    feature.addProperty('App::PropertyString','Qualification','Study');feature.Qualification='Source-backed future-variant dimensional envelope only; actual ISO4035 threaded geometry not generated or accepted'
    report['thin_hex_future_variant']={'standard':'ISO4035','size':'M3','supported_workbench_factory':'makeHexNut',
        'table_file':str(table_path),'table_sha256':sha(table_path),'workbench_commit':wb_manifest['commit'],'dimension_row':table,
        'height_change_from_ISO4032_mm':1.8-2.4,'outer_envelope_pose_source_local_rowmajor':list(thin_pose.toMatrix().A),
        'placement_basis':'Separate1.8mm-height standard envelope centered at the same cavity midplane x=-5.15; base x=-4.25',
        'envelope_minimum_distance_mm':thin_distance,'envelope_overlap_mm3':thin_common.Volume,
        'actual_threaded_variant_generated':False,'standard_or_manufacturing_fit_certified':False,
        'next_required':'Generate and source-bind actual ISO4035 M3, verify its native outer-envelope containment and thread geometry, then assess its own path; do not relabel or resize ISO4032',
        'dimensional_feasibility_only':True}
    inputs[str(table_path.relative_to(root))]=sha(table_path)
    report['conclusion']='Changing only outer chamfer67.5deg to60deg does not clear the selected centered ISO4032 specimen: an unchanged material witness inside radius2.75 survives. A distinct source-backed ISO4035 M3 thin-hex envelope is geometrically feasible at center, pending actual variant generation and validation.'
    report['frozen_inputs']=inputs
    doc.recompute();doc.saveAs(str(out/'Centered_hex_comparison.FCStd'))
    for name in ['derived_60_native','original_WB_native','ISO4035NominalOuterEnvelopeOnly']:
        Part.export([doc.getObject(name)],str(out/(name+'.step')))
    volumes={name:doc.getObject(name).Shape.Volume for name in ['derived_60_native','original_WB_native','ISO4035NominalOuterEnvelopeOnly']}
    A.closeDocument(doc.Name);doc=A.openDocument(str(out/'Centered_hex_comparison.FCStd'))
    for name,v in volumes.items():assert doc.getObject(name).Shape.isValid() and abs(doc.getObject(name).Shape.Volume-v)<1e-6
    A.closeDocument(doc.Name)
    report['native_cached_reopen_validated']=True
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    (out/'MANIFEST.json').write_text(json.dumps({'generator_sha256':sha(__file__),'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix.lower() in ('.fcstd','.step') or p.name=='REPORT.json'}},indent=2)+'\n')
    print('HEX_SLOT_COMPARISON_COMPLETE',thin_distance,flush=True)


if os.environ.get('CHASSIS_HEX_SLOT_OUT'):
    build(os.environ['CHASSIS_HEX_SLOT_ROOT'],os.environ['CHASSIS_HEX_SLOT_OUT'])


def thin_hex_study(root_path,out_path):
    """Actual source-backed ISO4035 geometry, separate from the regular hex."""
    import FreeCAD as A
    import Part
    root=Path(root_path).resolve();out=Path(out_path).resolve();out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from chassis_fasteners import setup_workbench,bounds
    wb,wb_source=setup_workbench(root/'fasteners/FastenersWB')
    import FastenersCmd
    from FastenerBase import FsData,FsTitles
    inputs={}
    def checked(folder,name):
        mp=root/folder/'MANIFEST.json';m=json.loads(mp.read_text());v=m['files'][name]
        expected=v if isinstance(v,str) else v['sha256'];p=root/folder/name
        assert sha(p)==expected
        inputs[str(p.relative_to(root))]=sha(p);inputs[str(mp.relative_to(root))]=sha(mp)
        return p
    prior_path=checked('slot-nut-study','REPORT.json');prior=json.loads(prior_path.read_text())
    source_path=root/'source/beam-definitions/1515_200mm - B003.step'
    assert sha(source_path)==prior['source']['sha256'];inputs[str(source_path.relative_to(root))]=sha(source_path)
    beam=Part.Shape();beam.read(str(source_path));beam_boundary=Part.makeCompound(beam.Faces)
    path=checked('fasteners/thin-hex','iso4035-M3.FCStd')
    step_path=checked('fasteners/thin-hex','iso4035-M3.step')
    mesh_path=checked('fasteners/thin-hex','iso4035-M3.stl')
    d=A.openDocument(str(path));nut=d.Fastener.Shape.copy()
    assert d.Fastener.Thread and not d.Fastener.LeftHanded
    A.closeDocument(d.Name)
    assert nut.isValid() and len(nut.Solids)==1
    table=dict(zip(FsTitles['ISO4035def'],FsData['ISO4035def']['M3']))
    assert table['P']==.5 and table['s_nom']==5.5 and table['m']==1.8
    height=table['m'];width=table['s_nom'];radius=width/math.sqrt(3);base_x=-5.15+height/2
    projected=[]
    for angle in [30,90,150]:
        shape=nut.copy();shape.rotate(A.Vector(),A.Vector(0,0,1),-angle);b=bounds(shape)
        assert b[0]>=-width/2-1e-6 and b[3]<=width/2+1e-6
        projected.append({'normal_angle_deg':angle,'minimum_mm':b[0],'maximum_mm':b[3]})
    nb=bounds(nut)
    assert nb[2]>=-1e-6 and nb[5]<=height+1e-6 and nb[0]>=-radius-1e-6 and nb[3]<=radius+1e-6
    boundary=Part.makeCompound(nut.Faces);rotation=A.Rotation(A.Vector(0,1,0),-90)
    def pose(z=0,roll=0,radial=0,lateral=0):
        return A.Placement(A.Vector(base_x+radial,lateral,z),rotation.multiply(A.Rotation(A.Vector(0,0,1),roll)))
    def evaluate(label,z=0,roll=0,radial=0,lateral=0):
        p=pose(z,roll,radial,lateral);actual=nut.copy();actual.Placement=p
        common=beam.common(actual);distance=beam.distToShape(actual)[0]
        candidates=[]
        for solid in common.Solids:
            center=solid.CenterOfMass;candidates.append(center)
            candidates.extend(face.CenterOfMass*.98+center*.02 for face in solid.Faces)
        if distance<1e-5:
            candidates.extend(p.multVec(A.Vector(2.3*math.cos(k*math.pi/6),2.3*math.sin(k*math.pi/6),height/2)) for k in range(12))
        witnesses=[]
        for point in candidates:
            q=p.inverse().multVec(point)
            if beam.isInside(point,1e-8,False) and nut.isInside(q,1e-8,False):
                witnesses.append({'source_local_mm':list(point),'nut_local_mm':list(q),
                    'beam_boundary_distance_mm':beam_boundary.distToShape(Part.Vertex(point))[0],
                    'nut_boundary_distance_mm':boundary.distToShape(Part.Vertex(q))[0]})
                if len(witnesses)==2:break
        result={'label':label,'axial_z_mm':z,'roll_deg':roll,'radial_offset_mm':radial,'lateral_offset_mm':lateral,
            'placement_source_local_rowmajor':list(p.toMatrix().A),'native_minimum_distance_mm':distance,
            'common_valid':common.isValid(),'overlap_mm3':common.Volume,'strict_interior_witnesses':witnesses,
            'geometric_status':'witnessed interference' if witnesses else ('positive nominal separation' if distance>1e-5 and common.isValid() and common.Volume==0 else 'unresolved')}
        print('THIN_HEX_SAMPLE',json.dumps(result),flush=True)
        return result,actual
    free,_=evaluate('negative_control',radial=-15)
    forced,_=evaluate('positive_control',lateral=4)
    assert free['native_minimum_distance_mm']>1 and free['overlap_mm3']==0 and free['common_valid']
    assert forced['strict_interior_witnesses'] and forced['overlap_mm3']>1 and forced['common_valid']
    samples=[];center_shape=None;rolled_shape=None
    for z in [106,103,100,97,0,-97]:
        rec,shape=evaluate('axial_sample',z=z);samples.append(rec)
        assert rec['native_minimum_distance_mm']>.09 and rec['overlap_mm3']==0 and rec['common_valid']
        if z==0:center_shape=shape
    rolls=[]
    for angle in [2,3,4,5,30]:
        rec,shape=evaluate('rotation_sample',roll=angle);rolls.append(rec)
        if angle==5:rolled_shape=shape
    radials=[evaluate('radial_sample',radial=delta)[0] for delta in [-.3,-.4]]
    # Fixed thin-hex x/y envelope matches the slot-clearing square envelope,
    # but hex longitudinal halfextent is3.175426..., not2.75. Enlarge it.
    start=106.;end=-97.;margin=1e-6
    sweep=Part.makeBox(height+2*margin,width+2*margin,start-end+2*radius+2*margin,
                       A.Vector(base_x-height-margin,-width/2-margin,end-radius-margin))
    sweep_bounds=bounds(sweep);containment=[]
    for z in [start,103,100,97,0,end]:
        shape=nut.copy();shape.Placement=pose(z);b=bounds(shape)
        assert all(b[k]>=sweep_bounds[k] and b[k+3]<=sweep_bounds[k+3] for k in range(3))
        containment.append({'axial_z_mm':z,'native_bounds_mm':b,'inside_envelope':True})
    sweep_common=beam.common(sweep);sweep_distance=beam.distToShape(sweep)[0]
    assert sweep_common.isValid() and sweep_common.Volume==0 and sweep_distance>.09
    shifted=sweep.copy();shifted.translate(A.Vector(-.4,0,0));shift_common=beam.common(shifted)
    assert shift_common.isValid() and shift_common.Volume>1
    shifted_witnesses=[list(s.CenterOfMass) for s in shift_common.Solids
                       if beam.isInside(s.CenterOfMass,1e-8,False) and shifted.isInside(s.CenterOfMass,1e-8,False)]
    assert shifted_witnesses
    original_sweep_path=checked('slot-nut-study/sweep','SWEEP_REPORT.json')
    original_sweep=json.loads(original_sweep_path.read_text())
    assert original_sweep['source_sha256']==prior['source']['sha256']
    report={'schema':'polari.actual-thin-hex-slot-study.v1','units':'mm','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,
        'standard_selected':'ISO4035 M3','nominal_catalogue_variant':'iso4035-M3','Thread':True,'LeftHanded':False,
        'dimension_row':table,'workbench_commit':wb_source['commit'],'frozen_inputs':inputs,
        'placement_basis':{'cavity_midplane_x_mm':-5.15,'nut_height_mm':height,'base_x_mm':base_x,
            'regular_ISO4032_base_x_mm':-3.95,'reason':'Different source-backed1.8mm-height standard centered on the same cavity midplane, not a resized ISO4032',
            'orientation':'Same fixed RY(-90deg), no extra nut roll'},
        'native_outer_envelope_checks':{'normal_projection_bounds':projected,'local_bounds_mm':nb},
        'controls':{'negative':free,'positive':forced},'axial_samples':samples,'rotation_samples':rolls,'radial_samples':radials,
        'continuous_sweep':{'established':True,'minimum_distance_mm':sweep_distance,'intersection_mm3':sweep_common.Volume,
            'start_z_mm':start,'end_z_mm':end,'longitudinal_hex_halfextent_mm':radius,'bounds_mm':sweep_bounds,
            'numerical_margin_mm':margin,'containment_samples':containment,
            'proof_basis':'Actual native shape bounded by checked convex projections; endpoints bound all intermediate fixed-orientation pure-Z translations',
            'uniform_source_evidence_sha256':sha(original_sweep_path),'uniform_source_faces':original_sweep['source_uniformity'],
            'outward_control':{'shift_mm':.4,'overlap_mm3':shift_common.Volume,'strict_interior_witnesses':shifted_witnesses},
            'end_state_note':'Atz=-97 the hex halfextent reaches z=-100.175426..., slightly beyond the isolated beam end; this is not an installed-position or neighboring-part acceptance'},
        'physical_installation_certified':False,'force_torque_retention_model':False,
        'limits':['Only exact isolated B003 and this source-backed generated ISO4035 specimen',
            'Adjacent parts, end blockers, other nuts, tools and manufacturing tolerances excluded',
            'No extension to ISO4032 or all hex nuts; no claim of matched thread engagement or retained strength']}
    doc=A.newDocument('ActualThinHexSlotStudy')
    for name,shape in [('ExactB003',beam),('ISO4035Centered',center_shape),('ISO4035Roll5',rolled_shape),('ConservativeSweep',sweep)]:
        obj=doc.addObject('Part::Feature',name);obj.Shape=shape
        obj.addProperty('App::PropertyString','Qualification','Study');obj.Qualification='Isolated nominal geometric study; no manufacturing fit or installed source nut claim'
    doc.recompute();doc.saveAs(str(out/'Actual_thin_hex_slot.FCStd'))
    Part.export([doc.ISO4035Centered],str(out/'ISO4035_centered.step'))
    Part.export([doc.ConservativeSweep],str(out/'ConservativeSweep.step'))
    volume=center_shape.Volume
    A.closeDocument(doc.Name);doc=A.openDocument(str(out/'Actual_thin_hex_slot.FCStd'))
    assert doc.ISO4035Centered.Shape.isValid() and abs(doc.ISO4035Centered.Shape.Volume-volume)<1e-6
    A.closeDocument(doc.Name)
    report['native_cached_reopen_validated']=True
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    files={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix.lower() in ('.fcstd','.step') or p.name=='REPORT.json'}
    (out/'MANIFEST.json').write_text(json.dumps({'generator_sha256':sha(__file__),'files':files},indent=2)+'\n')
    print('ACTUAL_THIN_HEX_SLOT_COMPLETE',sweep_distance,flush=True)


if os.environ.get('CHASSIS_THIN_HEX_SLOT_OUT'):
    thin_hex_study(os.environ['CHASSIS_HEX_SLOT_ROOT'],os.environ['CHASSIS_THIN_HEX_SLOT_OUT'])
