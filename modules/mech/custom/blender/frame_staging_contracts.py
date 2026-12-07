"""Frozen manual frame highlight plan; no evidence tokens or motion synthesized."""
from contracts import read,sha,verified
from source131_contracts import validate,root_helper
PLAN_PIN='6121e96cf5ff6cf78dae8a7716d874f0f3cdef61e2b6519974d20b4c9d79791d'
def load(root):
 folder=root/'frame-joint-plan';assert sha(folder/'PLAN.json')==PLAN_PIN
 for name,h in read(folder/'MANIFEST.json')['files'].items():verified(folder,name,h)
 bundle,_=validate(root/'frame-hardware-rows');plan=read(folder/'PLAN.json')
 assert plan['input_pins']['context_sha256']==sha(root/'frame-hardware-rows/ROWS.json')
 assert plan['unplaced_fastener_requirements']==bundle['manual_unplaced_requirements']
 recipe=plan['recipe'];stages=plan['staging_illustrations'];gates=plan['physical_evidence_requirements'];refs={b['instance_ref'] for b in bundle['geometry_bindings']}
 assert len(recipe['operations'])==len(stages)==23 and len(gates)==90
 assert len(set(recipe['part_refs']))==21 and set(recipe['part_refs'])<=refs
 assert all(g['status']=='unverified' and g['report_ref'] is None for g in gates)
 requirements={r['id'] for r in plan['unplaced_fastener_requirements']};seen=[]
 for op,stage in zip(recipe['operations'],stages):
  assert op['id']==stage['operation_id'] and set(op['part_refs'])==set(stage['part_refs']) and len(stage['part_refs'])==len(set(stage['part_refs']))
  assert set(stage['part_refs'])<=refs and stage['animated_motion'] is None and stage['screw_angle_rad'] is None and stage['source_pose_is_initial_state'] is False and stage['physical_completion_verified'] is False
  req=stage['unplaced_requirement_ref'];assert req==op.get('unplaced_fastener_requirement_ref')
  if req is not None:assert req in requirements;seen.append(req)
 assert len(seen)==14 and set(seen)==requirements
 process=root_helper(root/'frame-hardware-rows','process');process.validate(recipe)
 first=process.replay(recipe,selected=[recipe['operations'][0]['id']]);assert first==read(folder/'INITIAL-PREPARATION-PLAN.json')
 try:process.replay(recipe)
 except ValueError as e:refusal=str(e)
 else:raise AssertionError('Missing physical gates must block replay')
 assert refusal==read(folder/'UNVERIFIED-REPLAY-REFUSAL.json')['expected_refusal']
 return plan,bundle,dict(plan_sha256=PLAN_PIN,operations=23,joints=18,existing_highlight_refs=21,unplaced_annotations=14,unverified_gates=90,full_replay_refusal=refusal,physical_completion_verified=False)
