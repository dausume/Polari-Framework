"""Read-only consumer audit of frozen scenes against the hardened root helpers."""
import copy, importlib, json, sys, tempfile, types
from pathlib import Path
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parent))
from contracts import read, sha, verified, geometry_digest
ROOT = Path.home()/'collab/chassis-20261118'
OUT = ROOT/'econ-frame-hardening-a52404e0'
COMMIT = 'a52404e06e47d428b860ca59d9b9bcfe343b96a2'
ADDENDUM = '6ae07bc6e0273177f8773d9b9937ab744be2033482c4942937a6c627c4ae9a5a'
ROWS = '1c4a7f052ad3dd7a8d69aea7e5ef8b1ea463dc2f5472217858b0ab5289f8b5b3'
MANIFEST = 'b633ef0d34d39b540dd7d92ecff599edb628b25658e427b6f174138a6d6aa458'
AUDIT = 'c2f86c6c92095d2bdd4568bb37f4dea93b0832ef5e1a28fc183d1e5af2d6c3a1'
def inventory():
    result = {}
    for name in ['econ-canonical123','econ-canonical131','econ-frame-staging','econ-drive-half-planning']:
        folder = ROOT/name
        files = read(folder/'ARTIFACTS.json')['files']
        result[name] = {'ARTIFACTS.json':sha(folder/'ARTIFACTS.json')}
        for path, record in files.items():
            pin = record['sha256'] if isinstance(record,dict) else record
            verified(folder,path,pin); result[name][path] = pin
    return result

def main():
    before = inventory()
    reference = OUT/'root-reference'; provenance = read(reference/'PROVENANCE.json')
    assert provenance['commit']==COMMIT and provenance['delivered_addendum_manifest_sha256']==ADDENDUM
    for path, pin in provenance['files'].items(): verified(reference,path,pin)
    delivered = ROOT/'frame-validation-addendum'
    assert sha(delivered/'MANIFEST.json')==ADDENDUM
    for path, record in read(delivered/'MANIFEST.json')['files'].items():
        verified(delivered,path,record['sha256'] if isinstance(record,dict) else record)
    package = types.ModuleType('_hardened_frame'); package.__path__ = [str(reference)]
    sys.modules[package.__name__] = package
    frame = importlib.import_module(package.__name__+'.frame_hardware_rows')
    joint = importlib.import_module(package.__name__+'.frame_joint_plan')
    process = importlib.import_module(package.__name__+'.process')
    folder = ROOT/'frame-hardware-rows'
    assert sha(folder/'ROWS.json')==ROWS and sha(folder/'MANIFEST.json')==MANIFEST
    bundle = read(folder/'ROWS.json'); assert frame.validate(bundle)
    files = frame.base._manifest(folder,'MANIFEST.json',MANIFEST)
    for path, record in files.items():
        frame._manifest_asset(folder,files,dict(path=path,sha256=record['sha256'] if isinstance(record,dict) else record))
    frame._manifest_asset(folder,files,dict(path='ROWS.json',sha256=ROWS))
    for binding in bundle['geometry_bindings']:
        frame._manifest_asset(folder,files,binding['world_mesh'])
        if binding['local_native']: frame._manifest_asset(folder,files,binding['local_native']['asset'])
    kw = read(folder/'INPUT-PINS.json')
    for key, name in [('base','late-support-rows'),('hardware','early-frame-hardware-source'),('joint','early-frame-joint-audit')]: kw[key+'_dir'] = ROOT/name
    rebuilt = frame.build(**kw); assert frame.validate(rebuilt)
    audit_path = ROOT/'early-frame-joint-audit/JOINT-AUDIT.json'
    plan = joint.build_pinned(folder/'ROWS.json',ROWS,audit_path,AUDIT)
    assert plan['input_pins'].pop('context_audit_crosslink_verified') is True
    frozen_plan = read(ROOT/'frame-joint-plan/PLAN.json'); assert plan==frozen_plan
    controls = {}
    def rejects(name, call):
        try: call()
        except ValueError as error: controls[name] = str(error)
        else: raise AssertionError('Malformed copy accepted: '+name)
    for name, alter in [
        ('quantity_two',lambda b:b['rows']['MechPartInstance'][0].update(quantity=2)),
        ('missing_variant',lambda b:b['rows']['MechPartVariant'].pop()),
        ('wrong_candidate',lambda b:b['manual_unplaced_requirements'][0].update(candidate_variant_ref='iso7380-1-M2x99')),
        ('duplicate_requirement',lambda b:b['manual_unplaced_requirements'][1].update(id=b['manual_unplaced_requirements'][0]['id']))]:
        malformed = copy.deepcopy(bundle); alter(malformed)
        rejects(name,lambda:frame.validate(malformed))
    rejects('empty_asset_manifest',lambda:frame._manifest_asset(folder,{},bundle['geometry_bindings'][0]['world_mesh']))
    with tempfile.TemporaryDirectory() as temp:
        wrong = Path(temp)/'JOINT-AUDIT.json'; data = read(audit_path); data['consumer_negative_control'] = True
        wrong.write_text(json.dumps(data))
        rejects('wrong_linked_audit_with_matching_caller_hash',lambda:joint.build_pinned(folder/'ROWS.json',ROWS,wrong,sha(wrong)))
    rejects('unverified_full_physical_replay',lambda:process.replay(plan['recipe']))
    assert process.replay(plan['recipe'],selected=[plan['recipe']['operations'][0]['id']])==read(ROOT/'frame-joint-plan/INITIAL-PREPARATION-PLAN.json')
    records = {r['instance_ref']:r for r in read(ROOT/'econ-canonical131/BUILD.json')['records']}
    bindings = {r['instance_ref']:r for r in bundle['geometry_bindings']}
    scenes = {}
    for name, native in [('econ-canonical131','canonical131-context.blend'),('econ-frame-staging','frame-staging-highlights.blend')]:
        bpy.ops.wm.open_mainfile(filepath=str(ROOT/name/native))
        objects = [o for o in bpy.data.objects if o.type=='MESH']
        assert len(objects)==131 and {o['canonical_instance_ref'] for o in objects}==set(records)
        for o in objects:
            ref = o['canonical_instance_ref']
            digest = geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
            assert digest==records[ref]['geometry_digest'] and json.loads(o['canonical_binding_json'])==bindings[ref]
            assert not o.parent and not o.constraints and not o.modifiers
        steps = plan['staging_illustrations'] if name=='econ-frame-staging' else [None]
        for index, stage in enumerate(steps,1):
            bpy.context.scene.frame_set(index)
            for o in objects:
                assert tuple(o.location)==(0,0,0) and tuple(o.rotation_quaternion)==(1,0,0,0) and tuple(o.scale)==(1,1,1)
            if stage:
                selected = {o['canonical_instance_ref'] for o in objects if max(abs(o.color[i]-c) for i,c in enumerate((.85,.32,.035,1)))<1e-6}
                assert selected==set(stage['part_refs'])
                visible = [o for o in bpy.context.scene.objects if o.type=='FONT' and not o.hide_render]
                assert len(visible)==1 and visible[0]['operation_id']==stage['operation_id']
                assert visible[0]['unplaced_requirement_ref']==(stage['unplaced_requirement_ref'] or '')
                if stage['unplaced_requirement_ref']: assert 'UNPLACED' in visible[0].data.body
        for o in objects:
            if name=='econ-frame-staging':
                assert all(fc.data_path=='color' and all(k.interpolation=='CONSTANT' for k in fc.keyframe_points) for fc in o.animation_data.action.fcurves)
            else: assert not o.animation_data
        scenes[name] = dict(mesh_digests_checked=131,identity_pose_steps=len(steps),blend_sha256=sha(ROOT/name/native))
    assert inventory()==before
    result = dict(passed=True,root_helper_commit=COMMIT,helper_provenance=provenance,
        source_rows_sha256=ROWS,source_manifest_sha256=MANIFEST,manifest_members_verified=len(files),
        consumed_source_packages_rebuilt=True,trusted_joint_audit_sha256=AUDIT,
        frozen_plan_matches=True,context_audit_crosslink_verified=True,negative_controls=controls,
        native_scene_checks=scenes,frozen_artifacts_unchanged=before,
        scope='Static source context and ordered highlighting only; 14 screws remain unplaced annotations; no physical completion or collision approval.')
    (OUT/'AUDIT.json').write_text(json.dumps(result,indent=2)+'\n')
    paths = [OUT/'AUDIT.json',*sorted(reference.glob('*.py')),reference/'PROVENANCE.json']
    (OUT/'ARTIFACTS.json').write_text(json.dumps({'files':{str(p.relative_to(OUT)):{'sha256':sha(p),'bytes':p.stat().st_size} for p in paths}},indent=2)+'\n')
    print('FRAME_HARDENING_AUDIT_PASS',flush=True)
if __name__=='__main__': main()
