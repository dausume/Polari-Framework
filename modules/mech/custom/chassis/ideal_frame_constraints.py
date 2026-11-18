"""Separate ideal fixed13beam fixture; no physical fastening or source mutation.

Actual MechJoint/InterfaceDefinition rows feed existing labeled-axis DOF solver.
Independent rigid-frame residuals and graph closure detect errors it cannot.
World-mesh body coordinates are preserved; source placement matrices must NOT
be reapplied. All joint frames are arbitrary engineering datums, not surfaces.
"""
import copy,json,math,hashlib
from types import SimpleNamespace
from pathlib import Path
NAME='voron-v02-early13-ideal-rigid-fixture'
NOTE='Engineering assumption: ideal fixed joint, no fasteners/contact/compliance/seat/thread/retention or physical completion; ground is an external fixture assumption.'
def j(v):return json.dumps(v,sort_keys=True,allow_nan=False)
def req(x,s):
 if not x:raise ValueError(s)
def ident():return [[float(a==b) for b in range(4)] for a in range(4)]
def mul(a,b):return [[sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
def inv(a):
 b=ident()
 for i in range(3):
  for k in range(3):b[i][k]=a[k][i]
  b[i][3]=-sum(b[i][k]*a[k][3] for k in range(3))
 return b

def transform(origin,q):
 req(len(origin)==3 and len(q)==4 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in origin+q),'Finite xyz/wxyz required')
 req(abs(sum(v*v for v in q)-1)<1e-8,'Unit quaternion required')
 w,x,y,z=q;m=ident();r=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
 for i in range(3):m[i][:3]=r[i];m[i][3]=origin[i]
 return m

def errors(a,b):return dict(translation_mm=math.sqrt(sum((a[i][3]-b[i][3])**2 for i in range(3))),rotation_matrix_max=max(abs(a[i][k]-b[i][k]) for i in range(3) for k in range(3)))
def manager(rows):return SimpleNamespace(objectTables={k:{r['name']:SimpleNamespace(**r) for r in v} for k,v in rows.items()})

def build(context,audit):
 from .frame_hardware_rows import validate
 from .frame_joint_plan import build as validate_manual_plan
 validate_manual_plan(context,audit)  # same structural/manual requirements contract
 from mech.custom.joint_interface import interface_spec
 validate(context);req(context['source']['upstream_master_sha256']==audit['source_sha256'],'Source mismatch')
 pairs=[]
 for item in audit['manual_blind_corner_joints']:pairs.append((item,item['threaded_end_beam'],item['head_capture_and_access_beam']))
 for item in audit['rear_source_slot_joints']:pairs.append((item,item['B_beam'],item['C_support']))
 req(len(pairs)==18 and len({x[0]['id'] for x in pairs})==18,'Expected18unique joints')
 bindings={b['source_occurrence_key']:b for b in context['geometry_bindings']};keys=sorted({a['source_occurrence_key'] for _,a,b in pairs}|{b['source_occurrence_key'] for _,a,b in pairs});req(len(keys)==13,'Expected13early beams')
 for _,a,b in pairs:
  for record in [a,b]:req(record['source_occurrence_key'] in bindings and bindings[record['source_occurrence_key']]['source_pd']==record['source_pd'],'Joint/source identity mismatch')
 srcinst={r['name']:r for r in context['rows']['MechPartInstance']};srcc={r['name']:r for r in context['rows']['PartComponentDefinition']};srcv={r['name']:r for r in context['rows']['MechPartVariant']}
 rows={k:[] for k in ['MechAssembly','MechPartInstance','MechPartVariant','MechFeature','MechJoint','InterfaceDefinition','PartComponentDefinition','CompositionNode']};mapping={};outputbindings=[]
 for key in keys:
  binding=bindings[key];req(binding['asset_role']=='beam' and binding['source_scope']=='early-frame','Not early source beam');original=srcinst[binding['instance_ref']];pose=json.loads(original['placement_json']);req(pose['origin']==[0,0,0] and pose['rotation']==[1,0,0,0],'Requires world-mesh identity source')
  ref=NAME+'-'+key.replace('/','-');mapping[key]=ref
  instance=copy.deepcopy(original);instance.update(name=ref,assembly_ref=NAME,component_ref=ref+'-component',variant_ref=ref+'-variant',notes=NOTE)
  component=copy.deepcopy(srcc[original['component_ref']]);component.update(name=instance['component_ref'],notes=NOTE)
  variant=copy.deepcopy(srcv[original['variant_ref']]);variant.update(name=instance['variant_ref'],notes=NOTE,interfaces_json='[]')
  rows['MechPartInstance'].append(instance);rows['PartComponentDefinition'].append(component);rows['MechPartVariant'].append(variant)
  b=copy.deepcopy(binding);b.update(instance_ref=ref,component_ref=component['name'],variant_ref=variant['name'],source_instance_ref=original['name']);outputbindings.append(b)
 ckeys=sorted({b['source_occurrence_key'] for _,a,b in pairs if b.get('manual_designation')=='C'});req(ckeys,'Manual C ground missing');ground=ckeys[0]
 assembly=dict(name=NAME,kind='frame',node_ref=NAME+'-node',ground_instance=mapping[ground],parameters_json=j({'assumption':NOTE,'units':'mm','ground_source_occurrence':ground,'ground_manual_designation':'C'}),notes=NOTE);rows['MechAssembly']=[assembly]
 rows['CompositionNode']=[dict(name=NAME+'-node',members_json=j([dict(ref=c['name'],kind='component',quantity=1) for c in rows['PartComponentDefinition']]),notes=NOTE)]
 refs={r['name']:r for r in rows['MechPartInstance']};features={};provenance=[]
 for item,a,b in pairs:
  ak,bk=a['source_occurrence_key'],b['source_occurrence_key'];ar,br=mapping[ak],mapping[bk]
  # Midpoint of source definition origins is a convenient shared datum only.
  matrices=[bindings[k]['source_matrix_rowmajor'] for k in [ak,bk]];origin=[sum(m[n] for m in matrices)/2 for n in [3,7,11]]
  jointname=NAME+'-'+item['id'];frefs=[]
  for side,ref in [('a',ar),('b',br)]:
   f=dict(name=jointname+'-'+side,variant_ref=refs[ref]['variant_ref'],kind='face',key='ideal-fixture:'+item['id'],role='plane',origin_json=j(origin),axis_json='[0,0,1]',extent_mm=-1,dims_json=j({'reference_only':True,'frame_rotation_wxyz':[1,0,0,0],'datum_basis':'shared source-origin midpoint, not mating surface'}),dof_free_json='[]',basis='knob',notes=NOTE)
   features[f['name']]=f;frefs.append(f['name']);rows['MechFeature'].append(f)
  joint=dict(name=jointname,assembly_ref=NAME,kind='fixed',instance_a=ar,instance_b=br,feature_a=frefs[0],feature_b=frefs[1],interface_ref=jointname+'-interface',dof_json='[]',limits_json='{}',preload_json='{}',fastener_refs_json='[]',valid=True,notes=NOTE)
  rows['MechJoint'].append(joint);rows['InterfaceDefinition'].append(interface_spec(joint,assembly,refs,features));provenance.append(dict(joint_ref=jointname,manual_joint_id=item['id'],manual_pages=copy.deepcopy(item['manual_pages']),source_pair=[ak,bk]))
 for v in rows['MechPartVariant']:v['interfaces_json']=j([f['name'] for f in rows['MechFeature'] if f['variant_ref']==v['name']])
 return dict(schema='polari.ideal-early-frame.v1',rows=rows,geometry_bindings=outputbindings,joint_provenance=provenance,ground_assumption={'source_occurrence':ground,'manual_designation':'C','note':NOTE},source_mutated=False,physics_ready=False,physical_completion=False)

def validate_rows(rows):
 from mech.custom.joint_interface import interface_spec
 tables={}
 for kind,records in rows.items():
  req(all(isinstance(r.get('name'),str) and r['name'] for r in records),'Named rows required')
  req(len({r['name'] for r in records})==len(records),'Duplicate row identity: '+kind)
  tables[kind]={r['name']:r for r in records}
 req(len(rows['MechAssembly'])==1,'One fixture assembly required')
 asm=rows['MechAssembly'][0];instances=tables['MechPartInstance'];features=tables['MechFeature']
 req(asm['ground_instance'] in instances,'Ground instance missing')
 req(asm['node_ref'] in tables['CompositionNode'],'Composition node missing')
 members=json.loads(tables['CompositionNode'][asm['node_ref']]['members_json'])
 req(all(m.get('kind')=='component' and type(m.get('quantity')) is int and m['quantity']==1 for m in members),'Composition requires component members with integer quantity one')
 req(len({m['ref'] for m in members})==len(members),'Duplicate composition membership')
 req(len({i['component_ref'] for i in instances.values()})==len(instances),'Instances must own distinct components')
 req(set(tables['PartComponentDefinition'])=={i['component_ref'] for i in instances.values()},'Component rows must match instance ownership')
 req({m['ref'] for m in members}=={i['component_ref'] for i in instances.values()},'Composition membership mismatch')
 for i in instances.values():
  req(i['assembly_ref']==asm['name'],'Instance assembly mismatch')
  req(i['variant_ref'] in tables['MechPartVariant'] and i['component_ref'] in tables['PartComponentDefinition'],'Instance variant/component unresolved')
  req(i['quantity_role']=='body' and type(i['quantity']) is int and i['quantity']==1,'Ideal body quantity must be integer one')
  component=tables['PartComponentDefinition'][i['component_ref']]
  req(type(component.get('quantity')) is int and component['quantity']==1,'Owned component quantity must be integer one')
 for f in features.values():req(f['variant_ref'] in tables['MechPartVariant'],'Feature variant unresolved')
 used=set()
 for joint in rows['MechJoint']:
  req(joint['assembly_ref']==asm['name'],'Joint assembly mismatch')
  req(joint['instance_a'] in instances and joint['instance_b'] in instances and joint['instance_a']!=joint['instance_b'],'Joint endpoints invalid')
  for side in ['a','b']:
   ref=joint['feature_'+side];req(ref in features,'Joint feature missing')
   req(features[ref]['variant_ref']==instances[joint['instance_'+side]]['variant_ref'],'Feature belongs to another instance variant')
  ref=joint['interface_ref'];req(ref in tables['InterfaceDefinition'],'Joint interface missing')
  req(ref not in used,'Interface reused by another joint');used.add(ref)
  expected=interface_spec(joint,asm,instances,features);actual=tables['InterfaceDefinition'][ref]
  req(all(actual.get(k)==v for k,v in expected.items()),'Interface differs from joint/interface_spec contract')
 return True

def assess(bundle):
 from mech.custom.dof_solver import solve_dof
 rows=bundle['rows'];validate_rows(rows);asm=rows['MechAssembly'][0];instances={r['name']:r for r in rows['MechPartInstance']};features={r['name']:r for r in rows['MechFeature']}
 poses={n:transform(json.loads(r['placement_json'])['origin'],json.loads(r['placement_json'])['rotation']) for n,r in instances.items()}
 def frame(name):
  f=features[name];return transform(json.loads(f['origin_json']),json.loads(f['dims_json'])['frame_rotation_wxyz'])
 edges=[];residuals=[];adj={n:[] for n in instances}
 for joint in rows['MechJoint']:
  req(joint['kind']=='fixed' and json.loads(joint.get('dof_json','[]'))==[] and joint.get('valid') is True,'Frame checker supports valid ideal fixed constraints only')
  a,b=joint['instance_a'],joint['instance_b'];fa,fb=frame(joint['feature_a']),frame(joint['feature_b']);relative=mul(fa,inv(fb));edges.append((a,b,relative,joint['name']));adj[a].append((b,relative));adj[b].append((a,inv(relative)));residuals.append(dict(joint=joint['name'],**errors(mul(poses[a],fa),mul(poses[b],fb))))
 assigned={};components=0
 for start in instances:
  if start in assigned:continue
  components+=1;assigned[start]=ident();queue=[start]
  for a in queue:
   for b,relative in adj[a]:
    if b not in assigned:assigned[b]=mul(assigned[a],relative);queue.append(b)
 closure=[dict(joint=name,**errors(mul(assigned[a],relative),assigned[b])) for a,b,relative,name in edges]
 def passed(r):return r['translation_mm']<=1e-7 and r['rotation_matrix_max']<=1e-9
 dof=solve_dof(SimpleNamespace(**asm),manager(rows))
 return dict(dof_result=dof,graph=dict(vertices=len(instances),edges=len(edges),connected_components=components,cycle_rank=len(edges)-len(instances)+components),pose_frame_residuals=residuals,loop_closure_residuals=closure,pose_frames_consistent=all(map(passed,residuals)),loop_frames_consistent=all(map(passed,closure)),kinematic_ideal_only=True,physical_fit_approved=False,limits='DOF solver counts labeled constraints and collapses fixed groups; independent frame checks are algebraic reference consistency, not Jacobian rank, contact, compliance or load validation.')

def build_pinned(context_path,context_sha256,audit_path,audit_sha256):
 from .frame_joint_plan import build_pinned as validate_pinned_plan
 validate_pinned_plan(context_path,context_sha256,audit_path,audit_sha256)
 def read(path,expected):
  data=Path(path).read_bytes();req(hashlib.sha256(data).hexdigest()==expected,'Pinned source hash mismatch');return json.loads(data)
 result=build(read(context_path,context_sha256),read(audit_path,audit_sha256));result['input_hashes']=dict(context=context_sha256,audit=audit_sha256);return result
