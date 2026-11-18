"""Frozen prepared-B/screw geometric phase study; no physical fit approval.

Run under FreeCADCmd with CHASSIS_PREPARED_JOINT_ROOT set to the chassis
artifact root and CHASSIS_PREPARED_JOINT_OUT to a new output directory.
Uses the original B occurrence matrix (a cyclic axis permutation), not an
inferred90-degree rotation. Never mutates frozen inputs or their manifests.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from datetime import datetime, timezone


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(root_path, out_path):
    import FreeCAD as A
    import Part
    root=Path(root_path).resolve();out=Path(out_path).resolve();out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from chassis_fasteners import bounds, setup_workbench
    setup_workbench(root/'fasteners/FastenersWB')
    import FastenersCmd
    inputs={}
    def checked(folder,name):
        manifest=json.loads((root/folder/'MANIFEST.json').read_text())
        p=root/folder/name
        if sha(p)!=manifest['files'][name]['sha256']:raise ValueError('Frozen input hash mismatch: '+str(p))
        inputs[str(p.relative_to(root))]=sha(p)
        return p
    def load(p):
        sh=Part.Shape();sh.read(str(p));assert sh.isValid() and len(sh.Solids)==1
        return sh
    def native(folder,name,object_name):
        p=checked(folder,name);doc=A.openDocument(str(p))
        sh=doc.getObject(object_name).Shape.copy()
        assert sh.isValid() and len(sh.Solids)==1
        A.closeDocument(doc.Name)
        return sh
    b12=native('prepared-beams','B200-bothends-M3-depth12-study.FCStd','PreparedBeam')
    b8=native('prepared-beams','B200-bothends-M3-depth8-study.FCStd','PreparedBeam')
    screwlocal=native('fasteners','iso7380-1-M3x10.FCStd','Fastener')
    b12step=load(checked('prepared-beams','B200-bothends-M3-depth12-study.step'))
    occurrences=json.loads((root/'source/OCCURRENCES.json').read_text())['occurrences']
    recon=json.loads((root/'source/BEAM_RECONCILIATION.json').read_text())
    brow=next(r for r in recon['beams'] if r['freecad_object']=='Part__Feature011')
    erow=next(r for r in recon['beams'] if r['freecad_object']=='Part__Feature010')
    occ=next(r for r in occurrences if r['name']==brow['freecad_object'])
    assert brow['source_product_definition']==2452808 and brow['source_occurrence_key']=='22725/20500/20328'
    assert max(abs(x-y) for x,y in zip(occ['matrix_global_rowmajor'],brow['matrix_global_rowmajor']))<1e-12
    transform=A.Placement(A.Matrix(*occ['matrix_global_rowmajor']))
    matrix=transform.toMatrix()
    assert abs(matrix.determinant()-1)<1e-12
    local_axes=[A.Vector(1,0,0),A.Vector(0,1,0),A.Vector(0,0,1)]
    mapped_axes=[list(transform.Rotation.multVec(v)) for v in local_axes]
    expected_axes=[[0,1,0],[0,0,1],[1,0,0]]
    assert max(abs(a-b) for vv,ww in zip(mapped_axes,expected_axes) for a,b in zip(vv,ww))<1e-10
    end=transform.multVec(A.Vector(0,0,100))
    inward=transform.Rotation.multVec(A.Vector(0,0,-1))
    lower_inward=transform.Rotation.multVec(A.Vector(0,0,1))
    def place(sh):
        result=sh.copy();result.Placement=transform.multiply(sh.Placement);return result
    local_bounds_before=bounds(b12)
    b12global,b8global=place(b12),place(b8)
    assert bounds(b12)==local_bounds_before, 'copy placement mutated original localshape'
    source_b_path=root/'source'/brow['source_local_step']
    source_b=place(load(source_b_path));inputs[str(source_b_path.relative_to(root))]=sha(source_b_path)
    e_path=root/'source'/erow['source_local_step'];E=load(e_path)
    E.Placement=A.Placement(A.Matrix(*erow['matrix_global_rowmajor']))
    inputs[str(e_path.relative_to(root))]=sha(e_path)
    max_bound_error=max(abs(x-y) for x,y in zip(bounds(b12global),brow['bounds_global_mm']))
    assert max_bound_error<1e-5
    joint=json.loads((root/'joint-fit/CONTINUOUS_BOUND.json').read_text())
    underhead=A.Vector(*joint['underhead_point_mm'])
    common_screw_path=root/'joint-fit/WB_M3x10_loose_insertion_common_frame.step'
    frozen_screw_step=load(common_screw_path);inputs[str(common_screw_path.relative_to(root))]=sha(common_screw_path)
    # The prior fit report records actual screw orientation. Its loose-pose
    # translation comes from CONTINUOUS_BOUND; no beamrotation inference.
    fit_report=json.loads((root/'joint-fit/REPORT.json').read_text())
    fitrow=next(r for r in fit_report['results'] if r['model']=='fasteners-wb')
    screwplace=A.Placement(underhead,A.Rotation(*fitrow['placement_quaternion_xyzw']))
    screw=screwlocal.copy();screw.Placement=screwplace.multiply(screwlocal.Placement)
    assert max(abs(x-y) for x,y in zip(bounds(screw),bounds(frozen_screw_step)))<1e-5
    assert abs(screw.Volume-frozen_screw_step.Volume)/screw.Volume<1e-4
    inverse=transform.inverse()
    underhead_in_b=inverse.multVec(underhead)
    assert abs(underhead_in_b.x)<1e-5 and abs(underhead_in_b.y)<1e-5
    insertion=100-(underhead_in_b.z-10)
    assert abs(insertion-8.6)<1e-6
    # Clip only a compact upper-end neighborhood for Boolean performance.
    # Every posed screw remains inside this neighborhood longitudinally.
    local_window=Part.makeBox(20,20,22,A.Vector(-10,-10,80))
    b12end=place(b12.common(local_window));b8end=place(b8.common(local_window))
    assert b12end.isValid() and b8end.isValid()
    assert len(b12end.Solids)==1 and len(b8end.Solids)==1 and b12end.Volume>2000 and b8end.Volume>2000
    mapping={'source_product_definition':2452808,'occurrence_key':brow['source_occurrence_key'],
             'source_object':brow['freecad_object'],'matrix_global_rowmajor':list(matrix.A),
             'rotation_determinant':matrix.determinant(),'local_xyz_to_global':mapped_axes,
             'upper_end_axis_point_mm':list(end),'upper_inward_axis':list(inward),
             'lower_inward_axis':list(lower_inward),'lower_tap_note':'180degree proper rotation, not reflection; RH is defined about each inwardaxis, opposite ends therefore have opposite globalaxis directions',
             'bounds_after_mapping_mm':bounds(b12global),'source_bounds_mm':brow['bounds_global_mm'],
             'max_bound_difference_mm':max_bound_error,'screw_underhead_mm':list(underhead),
             'screw_underhead_in_B_local_mm':list(underhead_in_b),'nominal_insertion_mm':insertion,
             'screw_placement_basis':'FCStd native fastener + quaternion recorded in joint-fitREPORT + looseunderhead inCONTINUOUS_BOUND; bounds/volume checked against frozencommonframeSTEP',
             'phase_convention':'positive degrees right-hand rotation about actual inward screwaxis(-X); initial0 is frozen looseplacement'}
    (out/'TRANSFORM.json').write_text(json.dumps(mapping,indent=2)+'\n')
    print('TRANSFORM_PASS',json.dumps(mapping),flush=True)
    # World-frame exports retain the recorded occurrence exactly. Numerical
    # measurements use native B-local geometry, with the same relative pose.
    relative = inverse.multiply(screw.Placement)
    canonical = A.Placement(A.Vector(0, 0, 101.4), A.Rotation(A.Vector(0, 0, 1), -90))
    normalization_error = max(abs(a-b) for a,b in zip(relative.toMatrix().A, canonical.toMatrix().A))
    assert normalization_error < 1e-9
    source_local = load(source_b_path)
    def measure(a, b):
        try:
            shape = a.common(b)
            return {'is_valid': shape.isValid(), 'volume_mm3': shape.Volume,
                    'solid_count': len(shape.Solids)}
        except Exception as error:
            return {'is_valid': False, 'volume_mm3': None, 'error': str(error)}
    controls = {'local_bounds_before_placement': local_bounds_before,
        'local_bounds_after_placement': bounds(b12), 'copy_preserves_local_bounds': True,
        'B12_native_end_clip': measure(b12, local_window),
        'B12_STEP_end_clip': measure(b12step, local_window),
        'untapped_source_end_clip': measure(source_local, local_window),
        'local_pose_normalization_max_matrix_error': normalization_error,
        'normalization_basis': 'exact cyclic source rotation and recorded screw orientation; eliminate only <1e-9 numerical matrix noise'}
    # Independent membership witnesses can falsify an empty intersection. They
    # do not estimate overlap volume or establish fit when no witness is found.
    grid = []
    for region, z0 in [('middle_thread', 95.0125), ('near_tip_depth_comparison', 91.5125)]:
        for radius in [1.3, 1.4, 1.48]:
            for theta in range(0, 360, 30):
                for index in range(10):
                    z = z0 + index * .05
                    point = A.Vector(radius*math.cos(math.radians(theta)), radius*math.sin(math.radians(theta)), z)
                    in12 = b12.isInside(point, 1e-7, False)
                    in8 = b8.isInside(point, 1e-7, False)
                    if in12 or in8:
                        grid.append((region, point, in12, in8))
    print('POINT_GRID_READY', len(grid), flush=True)
    def witnesses(placement, beam_index):
        inv = placement.inverse()
        found = []
        # Limit witnesses, not a claimed minimum or volume. Strict interior.
        for region, point, in12, in8 in grid:
            if not (in12 if beam_index == 12 else in8):
                continue
            local_point = inv.multVec(point)
            if screwlocal.isInside(local_point, 1e-7, False):
                found.append({'region': region, 'B_local_mm': list(point), 'screw_local_mm': list(local_point)})
                if len(found) == 3:
                    break
        return found
    def sample(phase, advance=0):
        # Positive phase is RH rotation about the inward -Z B-local axis.
        placement = A.Placement(A.Vector(0, 0, 101.4-advance), A.Rotation(A.Vector(0, 0, 1), -90-phase))
        shaped = screwlocal.copy(); shaped.Placement = placement
        untapped = measure(shaped, source_local)
        result = {'phase_about_inward_axis_deg': phase, 'axial_advance_mm': advance,
                  'local_positive_Z_angle_deg': -90-phase, 'untapped_positive_control': untapped}
        for depth, beam in [(12, b12), (8, b8)]:
            raw = measure(shaped, beam)
            points = witnesses(placement, depth)
            control_pass = untapped['is_valid'] and untapped['volume_mm3'] is not None and untapped['volume_mm3'] > 1
            contradiction = bool(points) and raw['volume_mm3'] == 0
            valid_measurement = control_pass and raw['is_valid'] and raw['volume_mm3'] is not None and raw['volume_mm3'] >= 0 and not contradiction
            result['B'+str(depth)] = {'raw_common': raw, 'strict_interior_overlap_witnesses': points,
                'empty_common_contradicted_by_witness': contradiction,
                'measurement_valid': valid_measurement,
                'accepted_overlap_mm3': raw['volume_mm3'] if valid_measurement else None,
                'fit_certified': False}
        print('SAMPLE', json.dumps(result), flush=True)
        return result
    samples = []
    for phase in [0, 30, 60, 90, 180, 240, 270, 300, .001, -.001]:
        samples.append(sample(phase))
        (out/'PHASE_SCAN.partial.json').write_text(json.dumps(samples, indent=2)+'\n')
    # A fixed diagnostic phase is not selected as a fit candidate. The actual
    # pitch relation is tested in both directions without a contact claim.
    trajectory = []
    for sign in [1, -1]:
        for delta in [90, 360]:
            row = sample(270+delta, sign*.5*delta/360)
            row.update({'diagnostic_start_phase_deg': 270, 'delta_rotation_deg': delta,
                        'lead_sign': sign, 'pitch_mm': .5})
            trajectory.append(row)
    # This run demonstrates a kernel failure, so even a phase whose local
    # spot checks pass cannot furnish an accepted overlap measurement. Keep
    # raw diagnostics while refusing all contact results for this study.
    for row in samples + trajectory:
        for key in ['B12', 'B8']:
            row[key]['local_diagnostic_checks_pass'] = row[key]['measurement_valid']
            row[key]['measurement_valid'] = False
            row[key]['accepted_overlap_mm3'] = None
            row[key]['rejection_basis'] = 'Study-level contact kernel failure demonstrated independently'
    doc = A.newDocument('PreparedBJointKernelDiagnostic')
    for name, shape in [('SourceB', source_b), ('PreparedB12Study', b12global),
                        ('PreparedB8Study', b8global), ('SourceE', E), ('LooseScrewRecordedPose', screw)]:
        obj = doc.addObject('Part::Feature', name); obj.Shape = shape
        obj.addProperty('App::PropertyString', 'StudyStatus', 'Provenance')
        obj.StudyStatus = 'Geometry comparison only; contact kernel controls fail; no fit approval'
    doc.recompute(); doc.saveAs(str(out/'Prepared_joint_diagnostic.FCStd'))
    for name in ['PreparedB12Study', 'PreparedB8Study', 'LooseScrewRecordedPose']:
        Part.export([doc.getObject(name)], str(out/(name+'_display_only.step')))
    volumes = {name: doc.getObject(name).Shape.Volume for name in ['PreparedB12Study','PreparedB8Study','LooseScrewRecordedPose']}
    A.closeDocument(doc.Name)
    reopened = A.openDocument(str(out/'Prepared_joint_diagnostic.FCStd'))
    assert all(abs(reopened.getObject(name).Shape.Volume-volume)<1e-6 for name,volume in volumes.items())
    A.closeDocument(reopened.Name)
    for path in [root/'joint-fit/REPORT.json', root/'source/OCCURRENCES.json', root/'source/BEAM_RECONCILIATION.json', root/'joint-fit/CONTINUOUS_BOUND.json']:
        inputs[str(path.relative_to(root))] = sha(path)
    status = {'status': 'blocked-contact-kernel-controls', 'consumable_fit_result': False,
              'reason': 'Negative/empty Boolean intersections conflict with known-positive geometry or independent interior witnesses; no fit phase selected'}
    report = {'schema':'polari.prepared-joint-kernel-diagnostic.v1', 'FreeCAD': A.Version(), 'OCC': Part.OCC_VERSION,
        'status':status, 'mapping':mapping, 'controls':controls, 'fixed_position_samples':samples,
        'pitch_relation_diagnostics':trajectory, 'selected_fit_phase':None, 'fit_certified':False,
        'grid_basis':{'radii_mm':[1.3,1.4,1.48], 'theta_step_deg':30, 'z_starts_mm':[95.0125,91.5125],
            'z_step_mm':.05, 'z_count':10, 'isInside_tolerance_mm':1e-7, 'include_boundary':False,
            'limit_witnesses_per_measurement':3, 'no_witness_does_not_prove_clearance':True},
        'depth_basis':'12mm and 8mm chosen studies; manual depth unspecified; nominal insertion 8.6mm',
        'depth_comparison_conclusion':'Both depths were sampled, but contact kernel controls failed; insertion minus nominal depth alone does not establish a collision because screw tip and thread runout geometry matter',
        'E_head_status':'Prior joint-fit evidence: nominal 5.7mm head and 5.7mm cavity, zero tolerance clearance; B thread phase cannot resolve E clearance',
        'limitations':['No contact forces, torque, friction, preload or tolerance model',
            'Point witnesses prove sampled interference only, never overlap volume or continuous clearance',
            'Native valid-solid checks and STEP volume roundtrip do not establish Boolean reliability',
            'Opposite end has a proper rotation and opposite inward axis; its engagement is not scanned'],
        'frozen_inputs':inputs}
    (out/'STATUS.json').write_text(json.dumps(status, indent=2)+'\n')
    (out/'REPORT.json').write_text(json.dumps(report, indent=2)+'\n')
    files = {p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir()
             if p.suffix.lower() in ('.fcstd','.step') or p.name in ('TRANSFORM.json','REPORT.json','STATUS.json')}
    (out/'MANIFEST.json').write_text(json.dumps({'generator_sha256':sha(__file__),'files':files},indent=2)+'\n')
    print('PREPARED_JOINT_DIAGNOSTIC_COMPLETE', json.dumps(status), flush=True)


if os.environ.get('CHASSIS_PREPARED_JOINT_OUT'):
    main(os.environ['CHASSIS_PREPARED_JOINT_ROOT'], os.environ['CHASSIS_PREPARED_JOINT_OUT'])
