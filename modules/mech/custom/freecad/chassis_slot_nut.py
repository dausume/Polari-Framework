"""Finite exact-source slot/nut geometry study, not a physical joint.

FreeCADCmd: CHASSIS_SLOT_NUT_ROOT, CHASSIS_SLOT_NUT_OUT. Uses pinned
B003 source and existing hex/square native assets without modifying them.
Reports native controls, independent interior witnesses and conservative
outer-envelope distances. Empty intersections alone never certify a fit.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import sys

B003_SHA = '4cf9dd7f381f56898acc0101c9ecffb2ea77c6b851e75689d3b4e31a18794972'
PDF_SHA = '69f989092ea63b60a15407ce1c4b4f9e260702330ae00416a059eb705d5170fe'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(root_path, out_path):
    import FreeCAD as A
    import Part
    root = Path(root_path).resolve(); out = Path(out_path).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from chassis_fasteners import setup_workbench, bounds
    wb, wb_source = setup_workbench(root/'fasteners/FastenersWB')
    import FastenersCmd
    from FastenerBase import FsData, FsTitles
    pdf = root.parent/'voron-20261117/upstream/VORON_V0.2_Assembly_Manual.pdf'
    assert sha(pdf) == PDF_SHA
    source_path = root/'source/beam-definitions/1515_200mm - B003.step'
    assert sha(source_path) == B003_SHA
    beam = Part.Shape(); beam.read(str(source_path))
    assert beam.isValid() and len(beam.Solids) == 1
    assert max(abs(a-b) for a,b in zip(bounds(beam),[-7.5,-7.5,-100,7.5,7.5,100]))<1e-5
    recon_path = root/'source/BEAM_RECONCILIATION.json'
    row = next(r for r in json.loads(recon_path.read_text())['beams'] if r['freecad_object']=='Part__Feature009')
    assert row['source_product_definition']==2452808 and row['import_label']=='1515_200mm - B003'
    world = A.Placement(A.Matrix(*row['matrix_global_rowmajor']))
    assert (world.Rotation.multVec(A.Vector(-1,0,0))-A.Vector(0,-1,0)).Length<1e-10
    source_faces = []
    for i,face in enumerate(beam.Faces):
        b=face.BoundBox
        if b.XMax<0 and b.YMin<3 and b.YMax>-3 and b.ZLength>199:
            source_faces.append({'face_1based':i+1,'surface':type(face.Surface).__name__,
                'bounds_xy_mm':[b.XMin,b.YMin,b.XMax,b.YMax], 'radius_mm':getattr(face.Surface,'Radius',None)})
    # Dimensions verified from the pinned planar source faces, not a generic
    # 1515 catalogue: sidewall +/-2.85, lip back -6.4, inner wall -3.9.
    def plane_at(axis,value):
        return [i+1 for i,f in enumerate(beam.Faces) if isinstance(f.Surface,Part.Plane)
                and f.BoundBox.ZLength>199 and abs(getattr(f.BoundBox,axis+'Min')-value)<1e-6
                and abs(getattr(f.BoundBox,axis+'Max')-value)<1e-6]
    plane_ids={key:plane_at(axis,value) for key,axis,value in [('side_plus','Y',2.85),('side_minus','Y',-2.85),
        ('lip_back','X',-6.4),('inner_wall','X',-3.9),('throat_plus','Y',1.5),('throat_minus','Y',-1.5)]}
    assert all(plane_ids.values())
    report={'schema':'polari.slot-nut-finite-study.v1','units':'mm','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,
        'manual':{'pdf_sha256':PDF_SHA,'pages':[23,27],
            'p23_basis':'Hex and square nuts are permitted alternatives in extrusion slots; optional no-drop accessories are not part of this study',
            'p27_basis':'Two additional M3 nuts preload the lower rear B front-facing slot for later Z motor mounting',
            'standard_ambiguity':'Manual does not uniquely mandate ISO4032 or DIN562; these are selected nominal generated representatives'},
        'source':{'path':str(source_path),'sha256':B003_SHA,'product_definition':2452808,
            'occurrence_key':row['source_occurrence_key'],'object':row['freecad_object'],
            'reconciliation_sha256':sha(recon_path),'definition_to_world_rowmajor':row['matrix_global_rowmajor'],
            'selected_slot':'source-local -X; maps to global -Y/front on lower rear B003',
            'axial_insertion_direction_local':[0,0,-1],'longitudinal_axis_local':[0,0,1],
            'slot_throat_width_mm':3.,'cavity_wall_spacing_mm':5.7,'lip_back_x_mm':-6.4,
            'inner_wall_x_mm':-3.9,'nominal_radial_midplane_x_mm':-5.15,
            'corner_fillet_radius_mm':.3,'measured_plane_face_ids':plane_ids,'selected_profile_faces':source_faces},
        'workbench':{'commit':wb_source['commit'],'manifest_sha256':sha(wb/'SOURCE.json')},
        'numerical_knobs':{'strict_membership_tolerance_mm':1e-8,'outer_bound_tolerance_mm':1e-6,
            'positive_clearance_floor_mm':1e-5,'basis':'Numerical diagnostics, not manufacturing tolerances'},
        'continuous_path_certified':False,'force_or_torque_model':False,'cases':{},
        'limitations':['Finite translations and rotations only; no general nut-family compatibility claim',
            'No friction, preload, material, tolerance class or retention-strength model',
            'No-drop carriers, other hardware and assembly access are excluded',
            'Outer envelopes fill the threaded void and omit chamfers: their overlap alone cannot establish actual-nut interference']}
    scene = A.newDocument('VoronSlotNutStudy')
    source_obj=scene.addObject('Part::Feature','SourceB003'); source_obj.Shape=beam
    saved_shapes={'SourceB003':beam}
    beam_boundary=Part.makeCompound(beam.Faces)
    def common_record(a,b):
        try:
            c=a.common(b)
            return c,{'is_valid':c.isValid(),'volume_mm3':c.Volume,'solids':len(c.Solids)}
        except Exception as error:
            return None,{'is_valid':False,'volume_mm3':None,'error':str(error)}
    base_rotation=A.Rotation(A.Vector(0,1,0),-90)
    for identity, folder, standard, height, polygon_sides in [
        ('iso4032-M3','fasteners','ISO4032',2.4,6),
        ('din562-M3','fasteners/square-nut','DIN562',1.8,4)]:
        manifest_path=root/folder/'MANIFEST.json'
        manifest=json.loads(manifest_path.read_text())
        nut_path=root/folder/(identity+'.FCStd')
        assert sha(nut_path)==manifest['files'][nut_path.name]['sha256']
        doc=A.openDocument(str(nut_path)); native=doc.Fastener.Shape.copy()
        assert doc.Fastener.Thread and not doc.Fastener.LeftHanded
        A.closeDocument(doc.Name)
        assert native.isValid() and len(native.Solids)==1
        table=dict(zip(FsTitles[standard+'def'],FsData[standard+'def']['M3']))
        af=table['s_nom'] if standard=='ISO4032' else table['s']
        assert abs(af-5.5)<1e-9 and abs(table['m']-height)<1e-9 and table['P']==.5
        # A prism is a conservative material envelope, not a replacement nut.
        if polygon_sides==6:
            radius=af/math.sqrt(3)
            points=[A.Vector(radius*math.cos(k*math.pi/3),radius*math.sin(k*math.pi/3),0) for k in range(6)]
            envelope=Part.Face(Part.makePolygon(points+[points[0]])).extrude(A.Vector(0,0,height))
            normals=[30,90,150]
        else:
            envelope=Part.makeBox(af,af,height,A.Vector(-af/2,-af/2,0)); normals=[0,90]
        projection_bounds=[]
        for angle in normals:
            copy=native.copy(); copy.rotate(A.Vector(),A.Vector(0,0,1),-angle)
            box=bounds(copy)
            assert box[0]>=-af/2-1e-6 and box[3]<=af/2+1e-6
            projection_bounds.append({'normal_angle_deg':angle,'projection_bounds_mm':[box[0],box[3]]})
        nb=bounds(native); assert nb[2]>=-1e-6 and nb[5]<=height+1e-6
        hole_point=A.Vector(0,0,height/2)
        assert not native.isInside(hole_point,1e-8,False) and envelope.isInside(hole_point,1e-8,False)
        native_boundary=Part.makeCompound(native.Faces)
        base_x=-5.15+height/2
        def pose(z=0,angle=0,radial_offset=0,lateral_offset=0):
            return A.Placement(A.Vector(base_x+radial_offset,lateral_offset,z),
                base_rotation.multiply(A.Rotation(A.Vector(0,0,1),angle)))
        def evaluate(label,z=0,angle=0,radial_offset=0,lateral_offset=0):
            placement=pose(z,angle,radial_offset,lateral_offset)
            actual=native.copy(); actual.Placement=placement
            outer=envelope.copy(); outer.Placement=placement
            distance=beam.distToShape(actual)[0]
            outer_distance=beam.distToShape(outer)[0]
            common,raw=common_record(beam,actual)
            witnesses=[]
            candidates=[]
            if common is not None:
                for solid in common.Solids:
                    center=solid.CenterOfMass
                    candidates.append(center)
                    # The centroid of an annular intersection can lie in its
                    # void. Face/vertex points nudged inward supply candidate
                    # witnesses, but both original solids must classify them.
                    for face in solid.Faces:
                        q=face.CenterOfMass
                        candidates.append(q*.98+center*.02)
            if distance<1e-5:
                for k in range(12):
                    q=A.Vector(2.3*math.cos(k*math.pi/6),2.3*math.sin(k*math.pi/6),height/2)
                    candidates.append(placement.multVec(q))
            inverse=placement.inverse()
            for point in candidates:
                q=inverse.multVec(point)
                if beam.isInside(point,1e-8,False) and native.isInside(q,1e-8,False):
                    witnesses.append({'source_local_mm':list(point),'nut_local_mm':list(q),
                        'beam_boundary_distance_mm':beam_boundary.distToShape(Part.Vertex(point))[0],
                        'nut_boundary_distance_mm':native_boundary.distToShape(Part.Vertex(q))[0]})
                    if len(witnesses)==2:break
            if witnesses: status='sampled actual-solid interference witnessed'
            elif outer_distance>1e-5 and distance>1e-5: status='sampled conservative-envelope clearance'
            elif distance>1e-5 and raw['is_valid'] and raw['volume_mm3']==0: status='sampled native positive separation; envelope inconclusive'
            else: status='unresolved contact or kernel inconsistency'
            result={'label':label,'z_mm':z,'rotation_about_nut_axis_deg':angle,
                'radial_offset_mm':radial_offset,'lateral_offset_mm':lateral_offset,
                'placement_source_local_rowmajor':list(placement.toMatrix().A),
                'native_min_distance_mm':distance,'outer_envelope_min_distance_mm':outer_distance,
                'raw_common':raw,'strict_interior_witnesses':witnesses,'status':status,'physical_fit_certified':False}
            print('SLOT_SAMPLE',identity,json.dumps(result),flush=True)
            return result,actual
        free,_=evaluate('negative_control_outside',radial_offset=-15)
        forced,_=evaluate('positive_control_into_slot_wall',lateral_offset=4)
        assert free['native_min_distance_mm']>1 and free['raw_common']['is_valid'] and free['raw_common']['volume_mm3']==0
        assert forced['strict_interior_witnesses'] and forced['raw_common']['is_valid'] and forced['raw_common']['volume_mm3']>1
        case={'source_asset':{'path':str(nut_path),'sha256':sha(nut_path),'manifest_sha256':sha(manifest_path)},
            'standard_selected':standard,'dimension_table':table,'Thread':True,'height_mm':height,'across_flats_mm':af,
            'centered_radial_placement_basis':'Nut thickness midpoint placed at source cavity midplane x=-5.15; base_x=-5.15+height/2',
            'base_x_mm':base_x,'outer_envelope':{'kind':'full unchamfered prism; thread void filled',
                'projection_bounds':projection_bounds,'native_height_bounds_mm':[nb[2],nb[5]],
                'native_is_inside_thread_axis_point':False,'envelope_is_inside_same_point':True},
            'controls':{'negative':free,'positive':forced},'axial_samples':[],'rotation_samples':[],'radial_samples':[]}
        for z in [106,103,100,97,0,-97]:
            result,shape=evaluate('axial_slide',z=z)
            case['axial_samples'].append(result)
            if z in [106,100,0]:
                name=standard+'AtZ'+str(z).replace('-','Minus')
                feature=scene.addObject('Part::Feature',name); feature.Shape=shape
                feature.addProperty('App::PropertyString','StudyStatus','Study'); feature.StudyStatus=result['status']
                saved_shapes[name]=shape
        angles=[2,4,5,10,30] if standard=='ISO4032' else [1,2,3,5,45]
        for angle in angles:
            result,shape=evaluate('rotation_probe',angle=angle);case['rotation_samples'].append(result)
            if angle in [5]:
                name=standard+'Rotated5';feature=scene.addObject('Part::Feature',name);feature.Shape=shape;saved_shapes[name]=shape
        for shift in ([.05,-.05,-.4] if standard=='ISO4032' else [-.3,-.4,-1.]):
            result,_=evaluate('radial_probe',radial_offset=shift);case['radial_samples'].append(result)
        case['assessment']='Finite sampled geometry only; assess per-sample separation/interference. No continuous insertion, arbitrary rotation or retention-force claim.'
        report['cases'][identity]=case
        (out/'REPORT.partial.json').write_text(json.dumps(report,indent=2)+'\n')
    scene.recompute();scene.saveAs(str(out/'Slot_nut_study.FCStd'))
    for name in ['SourceB003','ISO4032AtZ0','DIN562AtZ0','ISO4032Rotated5','DIN562Rotated5']:
        Part.export([scene.getObject(name)],str(out/(name+'.step')))
    A.closeDocument(scene.Name)
    reopened=A.openDocument(str(out/'Slot_nut_study.FCStd'))
    for name,shape in saved_shapes.items():
        actual=reopened.getObject(name).Shape
        assert actual.isValid() and abs(actual.Volume-shape.Volume)<1e-6
        assert max(abs(a-b) for a,b in zip(bounds(actual),bounds(shape)))<1e-5
    A.closeDocument(reopened.Name)
    report['native_cached_reopen_validated']=True
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    files={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix.lower() in ('.step','.fcstd') or p.name=='REPORT.json'}
    (out/'MANIFEST.json').write_text(json.dumps({'generator_sha256':sha(__file__),'files':files},indent=2)+'\n')
    print('SLOT_NUT_STUDY_COMPLETE',len(files),flush=True)


if os.environ.get('CHASSIS_SLOT_NUT_OUT'):
    build(os.environ['CHASSIS_SLOT_NUT_ROOT'],os.environ['CHASSIS_SLOT_NUT_OUT'])


def square_sweep_study(root_path, out_path):
    """Separate conservative straight-path certificate for the isolated B source."""
    import FreeCAD as A
    import Part
    root=Path(root_path).resolve();out=Path(out_path).resolve();out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from chassis_fasteners import setup_workbench,bounds
    setup_workbench(root/'fasteners/FastenersWB')
    import FastenersCmd
    prior_path=root/'slot-nut-study/REPORT.json';prior=json.loads(prior_path.read_text())
    case=prior['cases']['din562-M3']
    source_path=root/'source/beam-definitions/1515_200mm - B003.step'
    assert sha(source_path)==B003_SHA
    beam=Part.Shape();beam.read(str(source_path))
    nut_path=Path(case['source_asset']['path'])
    assert sha(nut_path)==case['source_asset']['sha256']
    d=A.openDocument(str(nut_path));nut=d.Fastener.Shape.copy();A.closeDocument(d.Name)
    uniform={'end_caps':[],'longitudinal_planes':[],'longitudinal_cylinders':[]}
    for i,face in enumerate(beam.Faces):
        surface=face.Surface;b=face.BoundBox
        if isinstance(surface,Part.Plane) and abs(abs(surface.Axis.z)-1)<1e-8:
            assert b.ZLength<1e-5 and min(abs(b.ZMin-100),abs(b.ZMin+100))<1e-5
            uniform['end_caps'].append(i+1)
        else:
            assert abs(b.ZMin+100)<1e-5 and abs(b.ZMax-100)<1e-5
            if isinstance(surface,Part.Plane):
                assert abs(surface.Axis.z)<1e-8;uniform['longitudinal_planes'].append(i+1)
            elif isinstance(surface,Part.Cylinder):
                assert abs(abs(surface.Axis.z)-1)<1e-8;uniform['longitudinal_cylinders'].append(i+1)
            else:raise AssertionError('Source uniformity not established for '+str(type(surface)))
    assert len(uniform['end_caps'])==2
    width=5.5;height=1.8;base_x=-5.15+height/2
    start=106.;end=-97.;margin=1e-6
    low=A.Vector(base_x-height-margin,-width/2-margin,end-width/2-margin)
    lengths=[height+2*margin,width+2*margin,start-end+width+2*margin]
    sweep=Part.makeBox(*lengths,low)
    rotation=A.Rotation(A.Vector(0,1,0),-90)
    def placed(z,angle=0,shift=0):
        p=A.Placement(A.Vector(base_x+shift,0,z),rotation.multiply(A.Rotation(A.Vector(0,0,1),angle)))
        shape=nut.copy();shape.Placement=p;return shape,p
    containment=[]
    sb=bounds(sweep)
    for z in [start,103,100,97,0,end]:
        shape,_=placed(z);nb=bounds(shape)
        assert all(nb[k]>=sb[k] and nb[k+3]<=sb[k+3] for k in range(3))
        containment.append({'translation_z_mm':z,'native_bounds_mm':nb,'inside_swept_box_bounds':True})
    # Nut orientation is constant; every coordinate varies affinely in z.
    # Thus endpoint interval enclosure bounds all intermediate translations.
    distance=beam.distToShape(sweep)[0];common=beam.common(sweep)
    assert sweep.isValid() and len(sweep.Solids)==1
    assert distance>.09 and common.isValid() and common.Volume==0 and len(common.Solids)==0
    outward=sweep.copy();outward.translate(A.Vector(-.4,0,0))
    blocked=beam.common(outward)
    assert blocked.isValid() and blocked.Volume>1
    shift_witnesses=[]
    for solid in blocked.Solids:
        p=solid.CenterOfMass
        if beam.isInside(p,1e-8,False) and outward.isInside(p,1e-8,False):shift_witnesses.append(list(p))
    assert shift_witnesses
    rolled,rp=placed(0,3)
    roll_common=beam.common(rolled)
    assert roll_common.isValid() and roll_common.Volume>0
    existing=next(r for r in case['rotation_samples'] if r['rotation_about_nut_axis_deg']==3)
    roll_witnesses=[]
    for record in existing['strict_interior_witnesses']:
        p=A.Vector(*record['source_local_mm']);q=rp.inverse().multVec(p)
        assert beam.isInside(p,1e-8,False) and nut.isInside(q,1e-8,False)
        roll_witnesses.append(record)
    assert roll_witnesses
    outside=sweep.copy();outside.translate(A.Vector(-15,0,0))
    free=beam.common(outside);free_distance=beam.distToShape(outside)[0]
    assert free.isValid() and free.Volume==0 and free_distance>1
    doc=A.newDocument('ConservativeSquareNutSweep')
    objects={}
    for name,shape in [('SourceB003',beam),('SweptEnvelope',sweep),('NutAtStart',placed(start)[0]),('NutAtEnd',placed(end)[0]),('Roll3DegreeCollision',rolled)]:
        obj=doc.addObject('Part::Feature',name);obj.Shape=shape;objects[name]=obj
        obj.addProperty('App::PropertyString','Scope','Study');obj.Scope='Isolated exact B source only; no adjacent parts, end blockers, friction or force model'
    doc.recompute();doc.saveAs(str(out/'Square_nut_swept_envelope.FCStd'))
    Part.export([objects['SweptEnvelope']],str(out/'SweptEnvelope.step'))
    A.closeDocument(doc.Name)
    doc=A.openDocument(str(out/'Square_nut_swept_envelope.FCStd'))
    assert doc.SweptEnvelope.Shape.isValid() and abs(doc.SweptEnvelope.Shape.Volume-sweep.Volume)<1e-6
    A.closeDocument(doc.Name)
    result={'schema':'polari.conservative-square-nut-sweep.v1','scope':'Exact isolated B003 source and selected nominal DIN562 M3; fixed orientation, straight source-local z106 to -97 travel',
        'continuous_geometric_envelope_clearance_established':True,'physical_installation_certified':False,
        'source_sha256':B003_SHA,'nut_sha256':sha(nut_path),'prior_sample_report_sha256':sha(prior_path),
        'FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,'source_uniformity':uniform,
        'nut_orientation':'local nut+Z maps source-X; flat sides span sourceY',
        'base_x_mm':base_x,'fixed_y_mm':0,'start_z_mm':start,'end_z_mm':end,
        'conservative_bound_margin_mm':margin,'margin_basis':'Numerical bounding allowance, not a manufacturing tolerance',
        'swept_bounds_mm':sb,'containment_samples':containment,
        'continuous_containment_basis':'Fixed orientation plus affine pure-Z translation: endpoint coordinate extrema bound all intermediate positions. Native nut projection bounds are contained in the square prism in the prior report; numerical margin enlarges every box face.',
        'swept_minimum_distance_to_beam_mm':distance,'swept_intersection_volume_mm3':common.Volume,
        'positive_shift_control':{'outward_shift_mm':.4,'intersection_mm3':blocked.Volume,'strict_interior_witnesses':shift_witnesses},
        'roll_control':{'angle_deg':3,'actual_nut_intersection_mm3':roll_common.Volume,'strict_interior_witnesses':roll_witnesses},
        'negative_control':{'outward_shift_mm':15,'distance_mm':free_distance,'intersection_mm3':free.Volume},
        'limitations':['Envelope proof applies only to the stated straight, fixed-orientation nominal geometry path',
            'No other beams, end closures, inserted nuts, screw heads, tools or assembly obstacles included',
            'No manufacturing tolerance, friction, insertion force, nut retention strength or applied torque result',
            'No extension of this result to the selected ISO4032 hex nut, which has witnessed fillet interference']}
    (out/'SWEEP_REPORT.json').write_text(json.dumps(result,indent=2)+'\n')
    files={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.name in ['SWEEP_REPORT.json','Square_nut_swept_envelope.FCStd','SweptEnvelope.step']}
    (out/'MANIFEST.json').write_text(json.dumps({'generator_sha256':sha(__file__),'files':files},indent=2)+'\n')
    print('SQUARE_SWEEP_COMPLETE',distance,blocked.Volume,roll_common.Volume,flush=True)


if os.environ.get('CHASSIS_SLOT_NUT_SWEEP_OUT'):
    square_sweep_study(os.environ['CHASSIS_SLOT_NUT_ROOT'],os.environ['CHASSIS_SLOT_NUT_SWEEP_OUT'])
