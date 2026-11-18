"""Validate canonical chassis scene/evidence before building display playback."""
import math
from pathlib import Path
import sys
from contracts import read, sha, verified

sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'modules'))
from mech.custom.chassis.process import replay


def load_package(root):
    root=Path(root)
    scene=read(root/'assembly/SCENE.json')
    if scene['schema']!='polari.chassis-scene.v1' or scene['units']!={'geometry':'mm','blender_scale':.001,'rotation':'rad'}:
        raise ValueError('Unsupported chassis schema/units')
    for row in scene['objects']:
        if row['mesh_coordinates']!='source-whole-printer-global-mm':raise ValueError('Unknown world mesh convention')
        if row['final_pose']!={'origin_mm':[0,0,0],'quaternion_wxyz':[1,0,0,0]}:
            raise ValueError('World mesh already includes pose; refusing double transform')
        verified(root,row['mesh']['path'],row['mesh']['sha256'])
    ids={o['instance_ref'] for o in scene['objects']}
    if len(ids)!=len(scene['objects']) or ids!=set(scene['process']['part_refs']):
        raise ValueError('Scene/process instance mismatch')
    for row in scene['candidates']:
        if row.get('installed_instance_ref') is not None:raise ValueError('Candidate cannot be silently installed')
        verified(root,row['mesh']['path'],row['mesh']['sha256'])
    for e in scene['evidence']:
        verified(root,e['path'],e['sha256'])
    for op in scene['process']['operations']:
        for e in op['evidence']:
            verified(root,e['path'],e['sha256'])
    states=replay(scene['process'])
    datum=read(root/'source/corner/DATUMS.json')
    access=read(root/'tool-access/TOOL_ACCESS.json')
    validate_access(access,datum,root)
    return scene,states,datum,access


def validate_access(access,datum,root):
    root=Path(root)
    if access['schema']!='polari.chassis-tool-access.v1':raise ValueError('Unknown tool evidence')
    if sha(root/'source/corner/DATUMS.json')!=access['datum_sha256'] or sha(root/'source/corner/Source_rear_right_blind_corner.FCStd')!=access['source_sha256']:
        raise ValueError('Tool evidence/source binding mismatch')
    expected={r['name'] for r in datum['source_objects']}
    cases={r['case']:r for r in access['cases']}
    if set(cases)!={'coaxial','offset_2mm_negative_control'}:raise ValueError('Missing positive/negative controls')
    for row in cases.values():
        if len(row['contacts'])!=len(expected) or {c['source_object'] for c in row['contacts']}!=expected:
            raise ValueError('Incomplete collision inventory')
        values=[c[k] for c in row['contacts'] for k in ('intersection_volume_mm3','minimum_distance_mm')]
        if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in values):raise ValueError('Invalid collision measurement')
        volume=sum(c['intersection_volume_mm3'] for c in row['contacts'])
        if abs(volume-row['summed_intersection_volume_mm3'])>1e-8 or row['intersects']!=(volume>1e-6):
            raise ValueError('Collision flags disagree with measurements')
    if cases['coaxial']['intersects'] or not cases['offset_2mm_negative_control']['intersects']:
        raise ValueError('Evidence controls not satisfied')
    t=access['tool'];x=datum['datum_contact_boundary_mm'][0]
    if t['shaft_across_flats_mm']!=2 or abs(t['near_x_mm']-x-.1)>1e-7 or abs(t['far_x_mm']-datum['driver_ray_start_mm'][0])>1e-7:
        raise ValueError('Tool dimensions/datum mismatch')
    if abs(t['length_mm']-(t['far_x_mm']-t['near_x_mm']))>1e-7 or t['length_mm']<=15:
        raise ValueError('Invalid verified envelope length')
    return access


def access_timeline(scene,states,datum,access):
    """Only move a short shaft wholly inside the verified convex envelope.

    The clear report covers a single extruded hex prism. A 15mm segment of the
    same prism remains a subset at every frame, a geometric containment result.
    The unverified handle and screw are absent throughout this operation.
    """
    t=access['tool'];near=t['near_x_mm'];far=t['far_x_mm'];length=15.
    y,z=datum['datum_contact_boundary_mm'][1:]
    frames=[]
    for frame in range(1,145):
        u=max(0,min(1,(frame-25)/71)) if frame<=96 else 1-max(0,min(1,(frame-97)/47))
        tip=(far-length)*(1-u)+near*u
        if tip<near-1e-8 or tip+length>far+1e-8:raise ValueError('Shaft leaves verified envelope')
        phase='inspect' if frame<=24 else 'approach' if frame<=96 else 'withdraw'
        frames.append(dict(frame=frame,phase=phase,operation_id=('inspect-source-corner' if phase=='inspect' else 'review-driver-access-with-screw-absent'),
            tip_mm=[tip,y,z],shaft_length_mm=length,screw_present=False,handle_present=False,
            physical_scope='shaft-only subset of validated BRep envelope; not assembly completion'))
    return dict(schema='polari.blender-chassis-playback/1',assembly_ref=scene['assembly_ref'],
        canonical_process=states,source_scene=scene,frames=frames,
        final_poses={r['instance_ref']:r['final_pose'] for r in scene['objects']},
        pending_operations=scene['process']['pending_operations'],
        physical_completion_verified=False,evidence=access,
        geometry_claim='15mm shaft segment remains within the source-verified 64.9mm convex envelope',
        no_claim=['socket engagement','screw insertion','head-slot fit','handle clearance','torque','preload'])


def validate_loose_bound(root, report):
    """Bind independent bound measurements to the actual solids and study."""
    root=Path(root)
    if report['schema']!='polari.blender-loose-tool-bound/1':raise ValueError('Unknown loose bound schema')
    for key,path in [('study_sha256','assembly/LOOSE-STUDY.json'),('source_sha256','source/corner/Source_rear_right_blind_corner.FCStd'),('screw_sha256','joint-fit/WB_M3x10_loose_insertion_common_frame.step')]:
        if report[key]!=sha(root/path):raise ValueError('Stale loose bound '+key)
    if report['shaft_length_mm']!=25.0:raise ValueError('Unsupported physical shaft length')
    cases={c['case']:c for c in report['cases']}
    if len(report['cases'])!=3 or set(cases)!={'outside-roll-bound','complete-translation','wrong-roll-negative'}:raise ValueError('Missing bound controls')
    expected={'Part__Feature011','Part__Feature010','Part__Feature001','candidate-screw'}
    for name,case in cases.items():
        contacts=case['contacts']
        if len(contacts)!=4 or {c['object'] for c in contacts}!=expected:raise ValueError('Incomplete bound contact inventory')
        values=[c[k] for c in contacts for k in ('overlap_mm3','distance_mm')]+[case['total_overlap_mm3']]
        if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in values):raise ValueError('Nonfinite/negative bound measurement')
        total=sum(c['overlap_mm3'] for c in contacts)
        if abs(total-case['total_overlap_mm3'])>1e-9:raise ValueError('Incorrect bound sum')
        if (total>1e-6)!=(name=='wrong-roll-negative'):raise ValueError('Bound control failed')
    if report['passed'] is not True:raise ValueError('Bound report not passed')
    return report
