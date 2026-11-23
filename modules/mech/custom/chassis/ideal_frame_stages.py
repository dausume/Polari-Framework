"""What-if ideal fixed-joint activation by manual plan; never physical evidence.

All13beams remain in final source poses throughout. Stages vary constraints,
not geometry/presence. Unconnected rigid groups carry6world freedoms each;
existing solver assembly_mobility omits disconnected groups, so keep that raw
result distinct from explicit graph-based floating rigid-group DOF.
"""
import copy,hashlib,json
from pathlib import Path
from . import ideal_frame_constraints as fixture
from . import frame_joint_plan,process
NOTE='Hypothetical completion of ideal fixed constraints only, not verified process effects, hardware installation or physical assembly.'

def build(plan,ideal):
 fixture.validate_rows(ideal['rows']);process.validate(plan['recipe'])
 req=process.require;ops=plan['recipe']['operations'];provenance=ideal['joint_provenance'];req(len(ops)==23,'Expected23manual operations')
 req(ideal['input_hashes']['context']==plan['input_pins']['context_sha256'] and ideal['input_hashes']['audit']==plan['input_pins']['audit_sha256'],'Plan/fixture input identity mismatch')
 req(plan['physical_completion_verified'] is False,'Plan promoted to physicalcompletion')
 evidence=plan['physical_evidence_requirements'];req(len(evidence)==90 and all(e['status']=='unverified' and e['report_ref'] is None for e in evidence),'Physical evidence state must remain unverified')
 joints={j['name']:j for j in ideal['rows']['MechJoint']};manual={r['manual_joint_id']:r for r in provenance};req(len(manual)==len(provenance)==len(joints)==18,'Expected18unique manual joint mappings')
 req({p['joint_ref'] for p in provenance}==set(joints),'Joint provenance coverage mismatch')
 bindings={b['instance_ref']:b for b in ideal['geometry_bindings']};mapping={}
 for op in ops:
  if op['kind']!='engage':continue
  prefix='voron.v02.early-frame.';req(op['id'].startswith(prefix),'Unknown manual operation namespace');key=op['id'][len(prefix):];req(key in manual,'Engage operation lacks exact manual joint')
  p=manual[key];joint=joints[p['joint_ref']];expected=[bindings[joint[k]] for k in ['instance_a','instance_b']]
  req([b['source_occurrence_key'] for b in expected]==p['source_pair'],'Provenance source pair mismatch')
  req(set(b['source_instance_ref'] for b in expected)<=set(op['part_refs']),'Engage operation sourcebeam membership mismatch')
  req(op['evidence']['manual_pages']==p['manual_pages'],'Manual page evidence mismatch');mapping[op['id']]=joint['name']
 req(len(mapping)==18 and len(set(mapping.values()))==18,'Engage/joint mapping must be one-to-one')
 # Preserve actual refusal; never supply synthetic evidence tokens.
 try:process.replay(plan['recipe'])
 except ValueError as error:refusal=str(error)
 else:raise ValueError('Expected actual full process replay to refuse missing evidence')
 active=[];seen=set();stages=[]
 def stage(op=None):
  b=copy.deepcopy(ideal);b['rows']['MechJoint']=[copy.deepcopy(joints[n]) for n in active];report=fixture.assess(b);groups=report['graph']['connected_components']
  return dict(index=len(stages),operation_ref=op['id'] if op else None,operation_kind=op['kind'] if op else 'initial',activated_joint=mapping.get(op['id']) if op else None,active_joint_refs=list(active),assumption=NOTE,assessment=report,floating_rigid_group_DOF=6*(groups-1),floating_DOF_basis='Six rigid-body freedoms per component unconnected to the single grounded component; counts groups, not bodies.',source_poses_unchanged=True,physical_completion_verified=False)
 stages.append(stage())
 for op in ops:
  req(set(op['requires'])<=seen,'Operation sequence is not dependency ordered')
  if op['id'] in mapping:active.append(mapping[op['id']])
  stages.append(stage(op));seen.add(op['id'])
 req(stages[-1]['assessment']['graph']==dict(vertices=13,edges=18,connected_components=1,cycle_rank=6),'Final scenario graph mismatch')
 return dict(schema='polari.ideal-frame-stages.v1',scenario_ref=fixture.NAME,assumption=NOTE,ground_assumption=copy.deepcopy(ideal['ground_assumption']),stages=stages,operation_joint_mapping=mapping,original_initial_facts=copy.deepcopy(plan['recipe']['initial_facts']),actual_full_replay_refusal=refusal,physical_evidence_requirements=copy.deepcopy(evidence),unplaced_fastener_requirements=copy.deepcopy(plan['unplaced_fastener_requirements']),physical_completion_verified=False,physics_ready=False,scope='13beam constraint activation only; no beam placement, manufactured contact, physicalstagepresence, fasteners or motion inferred.',solver_caveat='Raw assembly_mobility counts reachable joint coordinates and excludes disconnected groups. Use explicit floating_rigid_group_DOF alongside per-body free axes; do not read rawzero as grounded whole frame.')

def build_pinned(*,context_path,context_sha256,audit_path,audit_sha256,plan_path,plan_sha256,ideal_path,ideal_sha256):
 def read(path,pin):
  raw=Path(path).read_bytes();process.require(hashlib.sha256(raw).hexdigest()==pin,'Input hash mismatch');return json.loads(raw)
 expected_plan=frame_joint_plan.build_pinned(context_path,context_sha256,audit_path,audit_sha256)
 expected_ideal=fixture.build_pinned(context_path,context_sha256,audit_path,audit_sha256)
 plan=read(plan_path,plan_sha256);ideal=read(ideal_path,ideal_sha256)
 # Old frozen plan predates the crosslink-verification marker. Compare every
 # actual plan field; validate pin values separately, never allow changed ops.
 p=copy.deepcopy(plan);ep=copy.deepcopy(expected_plan);pins=p.pop('input_pins');ep.pop('input_pins')
 process.require(p==ep,'Plan differs from trusted manual/context rebuild')
 process.require(pins.get('context_sha256')==context_sha256 and pins.get('audit_sha256')==audit_sha256,'Plan pins mismatch')
 process.require(ideal==expected_ideal,'Ideal scenario differs from trusted source rebuild')
 result=build(plan,ideal);result['input_hashes']=dict(context=context_sha256,audit=audit_sha256,plan=plan_sha256,ideal=ideal_sha256);result['trusted_rebuild_verified']=True;return result
