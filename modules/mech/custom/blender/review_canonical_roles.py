"""Read-only reviewed-role sidecar bound to the frozen canonical123 scene.

Run in Blender background. Does not save or annotate the source .blend.
"""
import copy,importlib.util,json,sys
from collections import Counter
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from canonical_context import validate
ROOT=Path.home()/'collab/chassis-20261118'
REVIEW_PIN='ddc13d6b313d0c8e6d2f64560e984a3d37ae0de8d0774dc70bf93d78fdd67096'
ROWS_PIN='65dc59d227cf5b052e979e438067ebe7092b293a2cec89515b7ab8648bc6cef4'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def main():
 package=ROOT/'reviewed-role-bindings';review=ROOT/'heatset-use-review';frozen=ROOT/'econ-canonical123';source=ROOT/'late-support-rows';out=ROOT/'econ-canonical123-reviewed-roles'
 assert sha(source/'ROWS.json')==ROWS_PIN and sha(review/'MANIFEST.json')==REVIEW_PIN
 for name,h in read(package/'MANIFEST.json')['files'].items():verified(package,name,h)
 pins=read(package/'INPUT-PINS.json');assert pins['rows_sha256']==ROWS_PIN and pins['review_manifest_sha256']==REVIEW_PIN
 resolver=verified(package,'reviewed_roles.py',pins['resolver_sha256']);spec=importlib.util.spec_from_file_location('reviewed_roles',resolver);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 bundle,validation=validate(source);original=copy.deepcopy(bundle);overlay=mod.apply_roles(bundle,review,REVIEW_PIN);assert bundle==original and overlay==read(package/'BINDINGS.json')
 assert len(overlay['bindings'])==123 and overlay['corrected_count']==20 and overlay['source_scope_updated'] is False and overlay['geometry_or_quantity_changed'] is False
 frozen_manifest=read(frozen/'ARTIFACTS.json');before={}
 for name,row in frozen_manifest['files'].items():p=verified(frozen,name,row['sha256']);assert p.stat().st_size==row['bytes'];before[name]=sha(p)
 build=read(frozen/'BUILD.json');reopen=read(frozen/'REOPEN.json');blend=frozen/'canonical123-context.blend';assert reopen['passed'] is True and reopen['build_sha256']==sha(frozen/'BUILD.json') and reopen['blend_sha256']==build['blend_sha256']==sha(blend) and build['canonical_rows_sha256']==ROWS_PIN
 assert build['canonical_bindings']==bundle['geometry_bindings']
 bpy.ops.wm.open_mainfile(filepath=str(blend));objects=[o for o in bpy.data.objects if o.type=='MESH'];assert len(objects)==123
 by_ref={o['canonical_instance_ref']:o for o in objects};assert len(by_ref)==123
 bindings={b['instance_ref']:b for b in bundle['geometry_bindings']};records={r['instance_ref']:r for r in build['records']};scene_links=[]
 assert set(by_ref)==set(bindings)=={r['instance_ref'] for r in overlay['bindings']}
 for role in overlay['bindings']:
  ref=role['instance_ref'];o=by_ref[ref];b=bindings[ref];record=records[ref]
  assert o.name==record['name'] and o['source_occurrence_key']==role['source_occurrence_key']==b['source_occurrence_key']
  assert json.loads(o['canonical_binding_json'])==b and role['source_pd']==b['source_pd'] and role['prior_asset_role']==b['asset_role']
  assert role['source_scope']==b['source_scope'] and role['source_scope_updated'] is False and role['geometry_or_quantity_changed'] is False
  assert digest(o)==record['geometry_digest'];assert tuple(o.location)==(0,0,0) and tuple(o.rotation_quaternion)==(1,0,0,0) and tuple(o.scale)==(1,1,1)
  assert not o.parent and not o.constraints and not o.modifiers and not o.animation_data and not o.hide_render
  assert o['unit_conversion_count']==1 and o['source_units']=='mm' and o['mesh_units']=='m'
  if role['evidence'] is not None:assert role['evidence']['quantity_change']==0
  scene_links.append(dict(instance_ref=ref,source_occurrence_key=role['source_occurrence_key'],object_name=o.name,geometry_digest=record['geometry_digest']))
 for name,refs in build['scene_membership'].items():
  scene=bpy.data.scenes[name];actual=[o['canonical_instance_ref'] for o in scene.objects if o.type=='MESH'];assert len(actual)==len(set(actual))==len(refs) and set(actual)==set(refs)
 negative=[]
 corrected_ref=next(r['instance_ref'] for r in overlay['bindings'] if r['evidence'] is not None)
 for name in ['old role disagreement','duplicate source key','wrong PD']:
  altered=copy.deepcopy(bundle);target=next(b for b in altered['geometry_bindings'] if b['instance_ref']==corrected_ref)
  if name=='old role disagreement':target['asset_role']='not-the-old-role'
  elif name=='wrong PD':target['source_pd']=-1
  else:altered['geometry_bindings'][1]['source_occurrence_key']=altered['geometry_bindings'][0]['source_occurrence_key']
  try:mod.apply_roles(altered,review,REVIEW_PIN)
  except ValueError:negative.append(name)
  else:raise AssertionError('Expected rejection: '+name)
 try:mod.apply_roles(bundle,review,'0'*64)
 except ValueError:negative.append('wrong review pin')
 else:raise AssertionError('Expected wrong pin rejection')
 assert bundle==original
 for name,h in before.items():assert sha(frozen/name)==h
 changes=Counter(r['effective_asset_role'] for r in overlay['bindings'] if r['evidence'] is not None)
 assert changes=={'drive-half-connector-screw':4,'motor-mounting-screw':8,'drive-to-rear-upright-end-screw':2,'drive-to-frame-slot-nut-screw':6}
 out.mkdir(exist_ok=True)
 sidecar=dict(schema='blender.canonical123-reviewed-role-sidecar.v1',pins=dict(blend_sha256=sha(blend),build_sha256=sha(frozen/'BUILD.json'),reopen_sha256=sha(frozen/'REOPEN.json'),frozen_artifacts_manifest_sha256=sha(frozen/'ARTIFACTS.json'),canonical_rows_sha256=ROWS_PIN,review_manifest_sha256=REVIEW_PIN,resolver_sha256=sha(resolver)),reviewed_roles=overlay,scene_object_bindings=scene_links,scope='Effective roles are separate annotations. Frozen source roles/scopes remain original and provisional. No geometry, quantity, fit or thread-strength validation is conferred.')
 (out/'ROLE-SIDECAR.json').write_text(json.dumps(sidecar,indent=2)+'\n')
 (out/'VALIDATION.json').write_text(json.dumps(dict(passed=True,bindings=123,corrections=20,role_distribution=dict(changes),scene_geometry_digests_checked=123,scene_memberships_checked=5,frozen_artifact_hashes_unchanged=len(before),input_bundle_unchanged=True,source_scope_updated=False,negative_controls=negative,sidecar_sha256=sha(out/'ROLE-SIDECAR.json'),render_or_blend_save_performed=False),indent=2)+'\n');print('REVIEWED_ROLES_SCENE_PASS',dict(changes),flush=True)
if __name__=='__main__':main()
