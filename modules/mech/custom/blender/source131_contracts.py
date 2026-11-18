"""Frozen source131 adapter; execute root validator from pinned reference snapshot."""
import importlib,sys,types,json
from pathlib import Path
from collections import Counter
from contracts import read,sha,verified
PIN='b633ef0d34d39b540dd7d92ecff599edb628b25658e427b6f174138a6d6aa458'
ROWS_PIN='1c4a7f052ad3dd7a8d69aea7e5ef8b1ea463dc2f5472217858b0ab5289f8b5b3'
def root_helper(root,name):
 folder=root.parent/'econ-canonical131/root-reference';p=read(folder/'PROVENANCE.json');assert p['commit']=='558314957ac369acc33608fdc7af635a1857da96'
 for file,h in p['files'].items():verified(folder,file,h)
 namespace='_source131_root'
 if namespace not in sys.modules:
  package=types.ModuleType(namespace);package.__path__=[str(folder)];sys.modules[namespace]=package
 return importlib.import_module(namespace+'.'+name)
def validate(root):
 assert sha(root/'MANIFEST.json')==PIN and sha(root/'ROWS.json')==ROWS_PIN
 m=read(root/'MANIFEST.json');assert len(m['files'])==201
 for name,r in m['files'].items():p=verified(root,name,r['sha256']);assert p.stat().st_size==r['bytes']
 b=read(root/'ROWS.json');root_helper(root,'frame_hardware_rows').validate(b)
 old=read(root.parent/'late-support-rows/ROWS.json');assert sha(root.parent/'late-support-rows/ROWS.json')=='65dc59d227cf5b052e979e438067ebe7092b293a2cec89515b7ab8648bc6cef4'
 byref={r['instance_ref']:r for r in b['geometry_bindings']};assert len(byref)==131
 for r in old['geometry_bindings']:assert byref[r['instance_ref']]==r
 for table in ['MechAssembly','MechPartInstance','PartComponentDefinition','MechPartVariant']:
  new={r['name']:r for r in b['rows'][table]}
  for row in old['rows'][table]:assert new[row['name']]==row
 assert len({r['source_pd'] for r in byref.values()})==52
 for req in b['manual_unplaced_requirements']:
  assert req['placement'] is None and req['installed_instance_ref'] is None and req['new_canonical_instances']==0
  assert all(pair['instance_ref'] in byref for pair in req['beam_pair'])
 assert len(b['manual_unplaced_requirements'])==14
 for r in byref.values():verified(root,r['world_mesh']['path'],r['world_mesh']['sha256'])
 closure=dict(Counter(str(r['world_mesh']['closed']) for r in byref.values()));assert closure=={'None':15,'True':114,'False':2}
 return b,dict(manifest_sha256=PIN,manifest_files_verified=201,base123_bindings_unchanged=True,source_instances=131,PD_variants=52,unplaced_requirements=14,mesh_closure=closure,collision_approved=False,validator_commit='558314957ac369acc33608fdc7af635a1857da96')
