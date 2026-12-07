"""Ordered axial layer planning; no contact, mating, installation or fit claim."""
import copy,json,math

def _number(value,name,positive=False):
 if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or (positive and value<=0):raise ValueError(name+' must be finite numeric'+(' and positive' if positive else ''))
 return float(value)

def plan(*,scenario_id,layers,units,bottom_datum_mm):
 if units!='mm':raise ValueError('Explicit mm required')
 if not isinstance(scenario_id,str) or not scenario_id.strip():raise ValueError('Nonempty scenario identity required')
 if not isinstance(layers,list) or not layers:raise ValueError('Nonempty ordered layers required')
 bottom=_number(bottom_datum_mm,'bottom datum');cursor=bottom;seen=set();result=[]
 for layer in layers:
  if not isinstance(layer,dict):raise ValueError('Each layer must be a record')
  identity=layer.get('id')
  if not isinstance(identity,str) or not identity.strip() or identity in seen:raise ValueError('Nonempty unique layer identities required')
  seen.add(identity);thickness=_number(layer.get('thickness_mm'),'layer thickness',True)
  orientation=layer.get('orientation')
  if orientation not in ['forward','flip-x-180']:raise ValueError('Explicit supported envelope orientation required')
  top=cursor+thickness
  if not math.isfinite(top) or top<=cursor:raise ValueError('Stack overflows or loses finite interval precision')
  flip=orientation=='flip-x-180';matrix=[[1,0,0,0],[0,-1 if flip else 1,0,0],[0,0,-1 if flip else 1,top if flip else cursor],[0,0,0,1]]
  row=copy.deepcopy(layer);row.update(interval_mm=[cursor,top],envelope_to_stack_rowmajor=[x for r in matrix for x in r],envelope_local_extent_mm=[0,thickness],placement_units='mm',placement_scope='Ideal local envelope only; not a source world-mesh placement')
  result.append(row);cursor=top
 try:json.dumps(result,allow_nan=False)
 except (ValueError,TypeError) as exc:raise ValueError('Layer metadata must be finite JSON') from exc
 return {'schema':'polari.axial-stack-plan.v1','scenario_id':scenario_id,'units':'mm','stack_axis':[0,0,1],'bottom_datum_mm':bottom,'top_datum_mm':cursor,'total_thickness_mm':cursor-bottom,'layers':result,'fit_approved':False,'tool_planning_verified':False,'installed_BOM_quantity':None,'source_world_mesh_binding':None,'scope':'Ordered envelope layout; no freehand trajectories, contact, preload, fit or physical assembly completion.'}

def idler_scenarios():
 """Dimensioned alternatives; source verification belongs to evidence wrapper."""
 def bearing(identity,orientation):return dict(id=identity,kind='bearing-envelope',thickness_mm=4,orientation=orientation,dimensions_mm={'ID':3,'OD':10,'flange_diameter':11.7,'flange_thickness':1})
 def washer(identity,hypothetical=False):return dict(id=identity,kind='shim' if hypothetical else 'source-washer-envelope',thickness_mm=.5,orientation='forward',dimensions_mm={'ID':3 if hypothetical else 3.2,'OD':6 if hypothetical else 7})
 observed=plan(scenario_id='observed-source-a-idler-two-washers',layers=[washer('lower-washer'),bearing('lower-bearing','forward'),bearing('upper-bearing','flip-x-180'),washer('upper-washer')],units='mm',bottom_datum_mm=0)
 hypothetical=plan(scenario_id='hypothetical-manual-a-idler-three-shims',layers=[washer('lower-shim',True),bearing('lower-bearing','forward'),washer('middle-shim',True),bearing('upper-bearing','flip-x-180'),washer('upper-shim',True)],units='mm',bottom_datum_mm=0)
 observed['basis']='Observed source intervals; ring solids grouped by physical bearing occurrence.'
 hypothetical['basis']='Hypothetical manual3shim layout; extra centerlayer and changedwasherdimensions. Not a source correction or accepted installed BOM.'
 return observed,hypothetical

def verify_observed(*,native_measurements_path,stack_inventory_path):
 import hashlib
 from pathlib import Path
 paths=[Path(native_measurements_path),Path(stack_inventory_path)]
 hashes=['268ac3a72a8ef616465b90053e7752b96bd8bf6b4736da9bca3ee121b38c785f','dde048a99752ff78f2d9c9baf9754b968645ebc3fcc8b4e8168d94bf8f8e651a']
 for p,h in zip(paths,hashes):
  if hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError('Pinned source measurement hash mismatch')
 native=json.loads(paths[0].read_text());inventory=json.loads(paths[1].read_text());records={r['occurrence_key']:r for r in inventory['source_records']};source=native['source'];observed,_=idler_scenarios()
 mapping=[('lower-washer',['Part__Feature005'],20624),('lower-bearing',['Part__Feature003','Part__Feature004'],20623),('upper-bearing',['Part__Feature006','Part__Feature007'],20625),('upper-washer',['Part__Feature008'],20626)]
 datum=source['Part__Feature005']['bounds_mm'][1];checks=[]
 for layer,(identity,objects,usage) in zip(observed['layers'],mapping):
  if layer['id']!=identity:raise ValueError('Unexpected observed layer order')
  for obj in objects:
   bounds=source[obj]['bounds_mm'];native_interval=[bounds[1]-datum,bounds[4]-datum];inventory_interval=[x-datum for x in records[obj]['axial_y_interval_mm']]
   error=max(abs(a-b) for a,b in zip(native_interval,layer['interval_mm']))
   if error>1e-8 or max(abs(a-b) for a,b in zip(inventory_interval,native_interval))>1e-8 or records[obj]['source_step_usage_entity']!=usage:raise ValueError('Source interval/physical occurrence mismatch')
   checks.append({'source_object':obj,'source_usage_entity':usage,'layer_id':identity,'interval_mm':native_interval,'error_mm':error})
 flange_checks=[]
 for index,obj in [(1,'Part__Feature003'),(2,'Part__Feature006')]:
  layer=observed['layers'][index];actual=next(f['y_interval_mm'] for f in source[obj]['cylindrical_face_axial_extents'] if abs(f['radius_mm']-5.85)<1e-8);actual=[v-datum for v in actual]
  m=layer['envelope_to_stack_rowmajor'];pred=sorted([m[11],m[10]+m[11]])
  if max(abs(a-b) for a,b in zip(actual,pred))>1e-8:raise ValueError('Outward flange orientation mismatch')
  flange_checks.append({'source_object':obj,'source_flange_interval_mm':actual,'predicted_flange_interval_mm':pred})
 return {'native_measurements_sha256':hashes[0],'stack_inventory_sha256':hashes[1],'source_lower_washer_y_datum_mm':datum,'source_frame':'Legacy reduced A-idler frame; whole-printer mapping not registered','stack_axis_maps_to_source_axis':'+Z stack → +Y legacy source; axial comparison only, no full spatial pose inferred','source_object_checks':checks,'flange_checks':flange_checks,'physical_bearings':2,'bearing_ring_solids':4,'total_mm':observed['total_thickness_mm'],'passed':True}
