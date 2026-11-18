"""Read-only adapter for the frozen root-owned canonical123 source contract."""
import importlib,importlib.util,json,sys
from pathlib import Path
from collections import Counter
from contracts import read,sha,verified
PIN='8491b662a2efa001ff67ef5db1ef8748bee73eaeb4be10dcd5a4954b500b77a6'
GROUPS=('A Drive','B Drive','A Idler','B Idler')
def helper(root):
 sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'modules'))
 package='mech.custom.chassis.'
 importlib.import_module(package+'corner_rows')
 name=package+'representation_bindings'
 if importlib.util.find_spec(name) is None:
  path=root.parent/'representation-bindings/source/representation_bindings.py'
  spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod;spec.loader.exec_module(mod)
 else:mod=importlib.import_module(name)
 name=package+'_frozen_late_support_rows';spec=importlib.util.spec_from_file_location(name,root/'late_support_rows.py');h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
 return h,{'representation_helper':{'path':mod.__file__,'sha256':sha(Path(mod.__file__))},'corner_helper':{'path':sys.modules[package+'corner_rows'].__file__,'sha256':sha(Path(sys.modules[package+'corner_rows'].__file__))}}
def group(binding):
 matches=[g for g in GROUPS if g in binding['source_label_path']]
 if len(matches)>1:raise ValueError('Ambiguous assembly group')
 return matches[0] if matches else 'Frame'
def validate(root):
 if sha(root/'MANIFEST.json')!=PIN:raise ValueError('Frozen manifest mismatch')
 manifest=read(root/'MANIFEST.json');assert len(manifest['files'])==179
 for name,row in manifest['files'].items():
  p=verified(root,name,row['sha256']);assert p.stat().st_size==row['bytes']
 h,deps=helper(root);b=read(root/'ROWS.json');h.validate(b)
 bindings=b['geometry_bindings'];assert len(bindings)==123
 assert len({x['source_occurrence_key'] for x in bindings})==123
 assert len({x['instance_ref'] for x in bindings})==123
 assert len({x['source_pd'] for x in bindings})==50
 for r in bindings:
  a=r['world_mesh'];verified(root,a['path'],a['sha256'])
  assert a.get('placement_baked') is True or a.get('coordinates')=='whole-printer source frame; object global placement already applied'
 counts=Counter(str(r['world_mesh']['closed']) for r in bindings);assert counts=={'True':106,'False':2,'None':15}
 assert sorted(r['source_pd'] for r in bindings if r['world_mesh']['closed'] is False)==[2452887,2452939]
 assert sum(group(r)=='Frame' for r in bindings)==15
 assert {group(r) for r in bindings}==set(GROUPS)|{'Frame'}
 return b,dict(manifest_sha256=PIN,manifest_files_verified=179,dependency_helpers=deps,groups=dict(Counter(group(r) for r in bindings)),mesh_closure=dict(counts),collision_approved=False)
