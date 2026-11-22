"""FreeCAD native-solid final-pose interference audit. No motion/physics claim.
Run using the FreeCAD bundled Python. All inputs are pinned in the report.
"""
import hashlib,json,sys,time,subprocess,os,select,threading
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import FreeCAD as A, Part, Mesh

SOURCE=Path(sys.argv[1]).resolve(); OUTPUT=Path(sys.argv[2]).resolve(); BEAMS=Path(sys.argv[3]).resolve()
OUTPUT.mkdir(parents=True,exist_ok=True)
def read(p):return json.loads(p.read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,data):
 p=OUTPUT/name;tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(p)
def bounds(shape):
 b=shape.optimalBoundingBox() if hasattr(shape,"optimalBoundingBox") else shape.BoundBox
 return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def extents(a,b):return [min(a[i+3],b[i+3])-max(a[i],b[i]) for i in range(3)]
EPS_LENGTH=1e-7; EPS_VOLUME=1e-6
model=read(SOURCE/'model.json')
labels={}
for p in (SOURCE/'sources/asset-indices').glob('*.json'):
 for row in read(p).get('geometry_bindings',[]): labels[row['instance_ref']]=' / '.join(row.get('source_label_path',[]))
beam_rows=read(BEAMS/'BEAM_RECONCILIATION.json')['beams']
beamdoc=A.openDocument(str(BEAMS/'Chassis_source_with_beam_scopes.FCStd'))
export_inventory_path=SOURCE/'sources/imported-geometry.json'
export_inventory={r['instance_ref']:r for r in read(export_inventory_path)['occurrences']} if model['schema']=='polari.source-display-package.v1' else {}
shapes={};records={};cache={};solids=[];failures=[]
for f in sorted((SOURCE/'bindings/occurrences').glob('*.json')):
 b=read(f);ref=b['instance_ref'];mesh=next(r for r in b['representations'] if r['kind']=='mesh')
 assert digest(SOURCE/mesh['asset']['path'])==mesh['asset']['sha256']
 native=next((r for r in b['representations'] if r['kind']=='native-cad'),None)
 if native:
  path=SOURCE/native['asset']['path'];assert digest(path)==native['asset']['sha256']
  key=native['asset']['sha256']
  if key not in cache:cache[key]=Part.read(str(path))
  shape=cache[key].copy();matrix=A.Matrix(*[v for row in native['frame']['to_component'] for v in row]);shape.transformShape(matrix)
  provenance={'native_asset_sha256':key,'binding_sha256':digest(f),'transform':native['frame']['to_component']}
 else:
  matches=[r for r in beam_rows if ref.endswith('occ'+r['source_occurrence_key'].replace('/','-')) and b['source_pd']==r['source_product_definition']]
  if len(matches)!=1:failures.append({'instance_ref':ref,'reason':'no unique native mapping'});continue
  row=matches[0];obj=beamdoc.getObject(row['freecad_object']);shape=obj.Shape.copy();shape.Placement=obj.getGlobalPlacement()
  assert max(abs(x-y) for x,y in zip(bounds(shape),row['bounds_global_mm']))<1e-5
  provenance={'source_fcstd_sha256':digest(BEAMS/'Chassis_source_with_beam_scopes.FCStd'),
              'reconciliation_sha256':digest(BEAMS/'BEAM_RECONCILIATION.json'),'freecad_object':obj.Name,
              'occurrence_key':row['source_occurrence_key'],'global_transform':list(shape.Placement.toMatrix().A)}
 m=Mesh.Mesh(str(SOURCE/mesh['asset']['path']));mb=bounds(m);sb=export_inventory[ref]['bounds_mm'] if ref in export_inventory else bounds(shape)
 error=max(abs(x-y) for x,y in zip(mb,sb))
 valid=(export_inventory[ref]['valid'] and len(shape.Solids)==export_inventory[ref]['solid_count']) if ref in export_inventory else (shape.isValid() and len(shape.Solids)>0)
 if not valid or error>.2:failures.append({'instance_ref':ref,'reason':'invalid solid or native/mesh bounds mismatch','error_mm':error})
 shapes[ref]=shape
 records[ref]={'label':labels.get(ref,ref),'bounds_mm':sb,'solid_count':len(shape.Solids),
               'valid':valid,'native_mesh_bounds_error_mm':error,'mesh_sha256':mesh['asset']['sha256'],
               'native_provenance':provenance,'native_validity_basis':'hash-pinned export validation' if ref in export_inventory else 'fresh native validation'}
 for k,solid in enumerate(shape.Solids):
  box=solid.BoundBox
  solids.append((ref,k,solid,[box.XMin,box.YMin,box.ZMin,box.XMax,box.YMax,box.ZMax]))
 if len(shapes)%50==0:print('INPUTS',len(shapes),flush=True)
print('LOADED',len(shapes),'occurrences',len(solids),'solids',len(failures),'load failures',flush=True)
save('geometry-inputs.json',{'source_model_sha256':digest(SOURCE/'model.json'),'occurrences':records,'failures':failures})
candidates=[];touching_boxes=0
for i,left in enumerate(solids):
 for j in range(i+1,len(solids)):
  right=solids[j];e=extents(left[3],right[3])
  if min(e)>EPS_LENGTH:candidates.append((i,j,e))
  elif min(e)>=-EPS_LENGTH:touching_boxes+=1
print('CANDIDATES',len(candidates),flush=True)
findings=[];errors=[];tested=0;started=time.time()
cache_dir=OUTPUT/'solid-cache';cache_dir.mkdir(exist_ok=True)
for i,entry in enumerate(solids):entry[2].exportBrep(str(cache_dir/(str(i)+'.brep')))
local=threading.local();servers=[];server_lock=threading.Lock()
probe_path=Path(__file__).with_name('native_pair_probe.py')
audit_identity=hashlib.sha256(json.dumps({'source':digest(SOURCE/'model.json'),
  'inputs':digest(OUTPUT/'geometry-inputs.json'),'probe':digest(probe_path),
  'audit':digest(Path(__file__)),'kernel':A.Version(),'volume_threshold':EPS_VOLUME},sort_keys=True).encode()).hexdigest()
checkpoint=OUTPUT/('checked-pairs-'+audit_identity+'.jsonl');previous={}
if checkpoint.exists():
 for line in checkpoint.read_text().splitlines():
  try:
   row=json.loads(line);previous[row['pair']]=(row['kind'],row['item'])
  except (ValueError,KeyError):pass

def request_kernel(i,j):
 process=getattr(local,'process',None)
 if process is None or process.poll() is not None:
  process=subprocess.Popen([sys.executable,'-u',str(probe_path),'--server'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
  local.process=process;local.buffer=b''
  with server_lock:servers.append(process)
 request_id=str(i)+':'+str(j)
 request={'request_id':request_id,'left':str(cache_dir/(str(i)+'.brep')),'right':str(cache_dir/(str(j)+'.brep'))}
 process.stdin.write((json.dumps(request)+'\n').encode());process.stdin.flush();deadline=time.monotonic()+12
 try:
  while True:
   while b'\n' in local.buffer:
    line,local.buffer=local.buffer.split(b'\n',1)
    try:response=json.loads(line)
    except ValueError:continue
    if response.get('request_id')==request_id:return response['result']
   remaining=deadline-time.monotonic()
   if remaining<=0 or not select.select([process.stdout],[],[],remaining)[0]:raise TimeoutError('native intersection exceeded 12 seconds')
   chunk=os.read(process.stdout.fileno(),65536)
   if not chunk:raise RuntimeError('CAD worker exited without a result')
   local.buffer+=chunk
 except Exception:
  process.kill();process.wait();local.process=None
  raise

def probe(item):
 i,j,e=item;left,right=solids[i],solids[j];pair=str(i)+':'+str(j)
 if pair in previous:return pair,*previous[pair]
 base={'left':left[0],'left_solid':left[1],'right':right[0],'right_solid':right[1]}
 try:
  result=request_kernel(i,j)
  if 'error' in result:raise RuntimeError(result['error'])
  if not result['valid']:raise ValueError('invalid intersection result')
  if result['volume_mm3']>EPS_VOLUME:
   return pair,'finding',dict(base,same_occurrence=left[0]==right[0],intersection_volume_mm3=result['volume_mm3'],
           intersection_bounds_mm=result['bounds_mm'],aabb_overlap_extents_mm=e,
           disposition='unresolved-interference',material_intent='unknown')
  return pair,'clear',base
 except Exception as exc:return pair,'error',dict(base,error=str(exc))
try:
 with checkpoint.open('a',buffering=1) as journal, ThreadPoolExecutor(max_workers=4) as pool:
  futures=[pool.submit(probe,candidate) for candidate in candidates]
  for future in as_completed(futures):
   pair,kind,item=future.result()
   if pair not in previous:journal.write(json.dumps({'pair':pair,'kind':kind,'item':item})+'\n')
   if kind=='finding':findings.append(item)
   if kind=='error':errors.append(item)
   tested+=1
   if tested%25==0:
    save('progress.json',{'tested':tested,'candidates':len(candidates),'findings':len(findings),'errors':len(errors),'seconds':time.time()-started})
    print('PROGRESS',tested,len(candidates),len(findings),len(errors),flush=True)
    save('interferences.partial.json',findings);save('kernel-errors.partial.json',errors)
finally:
 for process in servers:
  if process.poll() is None:process.kill();process.wait()
findings.sort(key=lambda x:x['intersection_volume_mm3'],reverse=True)
report={'schema':'polari.final-pose-native-audit.v1','audit_identity':audit_identity,'kernel_version':A.Version(),'checkpoint_ref':checkpoint.name,'source_model_sha256':digest(SOURCE/'model.json'),
 'scope':'source final poses only; phased paths excluded',
 'native_input_validation_inventory_sha256':digest(export_inventory_path) if export_inventory else None,'occurrences':len(shapes),'solids':len(solids),
 'possible_solid_pairs':len(solids)*(len(solids)-1)//2,'narrow_phase_pairs':tested,
 'aabb_touching_pairs_not_volume_candidates':touching_boxes,
 'numeric_thresholds':{'length_mm':EPS_LENGTH,'intersection_volume_mm3':EPS_VOLUME,'note':'numeric screening only, not manufacturing tolerances'},
 'unresolved_interferences':findings,'kernel_errors':errors,'input_failures':failures,
 'geometry_gate':'failed' if findings else ('inconclusive' if failures or errors else 'passed-within-scope'),
 'pair_timeout_seconds':12,'source_display_coverage_complete':model['schema']=='polari.source-display-package.v1','full_printer_complete':False,'physical_assembly_validated':False,'elapsed_seconds':time.time()-started}
save('FINAL-POSE-AUDIT.json',report)
print('AUDIT_DONE',report['geometry_gate'],len(findings),'interferences',len(errors),'errors',flush=True)
