"""Full pinned CAD display inventory. Imported solid bodies are not procurement quantities."""
import FreeCAD as A,Part,MeshPart,json,hashlib,re,sys
from pathlib import Path
ROOT=Path(sys.argv[1]).resolve();OUT=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else ROOT/'printer-display-package';OUT.mkdir(exist_ok=False)
def dump(path,data):
 p=OUT/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,indent=2)+'\n')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def slug(s):return re.sub('[^a-z0-9]+','-',s.lower()).strip('-')
def path_of(o):
 parents=[p for p in o.InList if p.TypeId in ('App::Part','App::DocumentObjectGroup')]
 if len(parents)>1:raise ValueError('ambiguous imported ownership: '+o.Name)
 return path_of(parents[0])+[o.Label] if parents else [o.Label]
def bb(s):
 b=s.optimalBoundingBox();return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
source=json.loads((ROOT/'SOURCE.json').read_text());assert sha(ROOT/'master.step')==source['source_sha256'],'source STEP changed'
assert sha(ROOT/'master.FCStd')==json.loads((ROOT/'IMPORT-PIN.json').read_text())['native_document_sha256'],'imported native document changed'
doc=A.openDocument(str(ROOT/'master.FCStd'))
raw=[];excluded=[]
for o in doc.Objects:
 if o.TypeId!='Part::Feature' or not hasattr(o,'Shape') or not o.Shape.Solids:continue
 path=path_of(o)
 if len(path)<2:raise ValueError('missing root ownership '+o.Name)
 if path[1]=='Banana' or re.fullmatch(r'Pulley Jig\d*',path[1]):
  excluded.append({'name':o.Name,'path':path,'reason':'reference object / assembly tool, not installed printer geometry'});continue
 shape=o.Shape.copy();shape.Placement=o.getGlobalPlacement()
 raw.append({'object':o,'path':path,'shape':shape})
# Preserve purchased electronic boards as rigid display units, not loose chip assembly recipes.
units={}
for r in raw:
 path=r['path'];key=('purchased:'+path[2]) if path[1]=='Electronics' else r['object'].Name
 units.setdefault(key,[]).append(r)
objects={};binding_index={};labels=[];nodes={};groups={};inventory=[]
root_ref='voron-full-directory-root'
def node(ref,label):
 if ref not in nodes:nodes[ref]={'record_type':'polari-object','id':ref,'class_name':'CompositionNode','row':{'name':ref,'display_name':label,'members_json':[],'notes':'Pinned source display composition; not a manufacturing BOM or installation method.'}}
 return nodes[ref]['row']['members_json']
node(root_ref,'Complete pinned Voron 0.2 CAD snapshot')
for k,(key,items) in enumerate(units.items()):
 first=items[0];path=first['path'];top=path[1]
 # Source top-level assembly and next-level preassembly form repeatable visual stages.
 group=path[2] if len(path)>3 else top+' direct parts'
 if top=='Gantry' and group in ('A/B Drives','Idlers') and len(path)>4:group += ' / '+path[3]
 topref='voron-full-directory-'+slug(top);leafref=topref+'-'+slug(group)
 if topref not in nodes:node(root_ref,'').append({'ref':topref,'kind':'node','quantity':1})
 node(topref,top)
 if leafref not in nodes:node(topref,top).append({'ref':leafref,'kind':'node','quantity':1})
 members=node(leafref,top+'/'+group)
 ref='voron-full-body-'+slug(key);comp='pc-'+ref
 shape=first['shape'] if len(items)==1 else Part.makeCompound([r['shape'] for r in items])
 # Geometry is retained verbatim; no collision repair or target-pose changes here.
 native=OUT/'assets'/(ref+'.brep');native.parent.mkdir(exist_ok=True);shape.exportBrep(str(native))
 mesh=MeshPart.meshFromShape(Shape=shape,LinearDeflection=.08,AngularDeflection=.15,Relative=False)
 meshpath=OUT/'assets'/(ref+'.stl');mesh.write(str(meshpath))
 record={'instance_ref':ref,'component_ref':comp,'source_pd':None,'variant_ref':'variant-'+ref,
         'representations':[{'kind':'mesh','asset':{'path':str(meshpath.relative_to(OUT)),'sha256':sha(meshpath),'format':'STL'},'frame':{'transform_policy':'world-mesh-identity'},'units':'mm'},
         {'kind':'native-cad','asset':{'path':str(native.relative_to(OUT)),'sha256':sha(native),'format':'BREP'},'frame':{'transform_policy':'world-mesh-identity','to_component':[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]},'units':'mm'}]}
 binding_path='bindings/occurrences/'+ref+'.json';dump(binding_path,record);binding_index[ref]=binding_path
 label=path if len(items)==1 else path[:3]+['Purchased unit; internal source bodies retained rigidly']
 labels.append({'instance_ref':ref,'source_label_path':label})
 members.append({'ref':comp,'kind':'component','quantity':1})
 inventory.append({'instance_ref':ref,'imported_objects':[r['object'].Name for r in items],'source_paths':[r['path'] for r in items],
                   'solid_count':len(shape.Solids),'valid':shape.isValid(),'bounds_mm':bb(shape),'purchased_unit':len(items)>1,
                   'source_step_sha256':source['source_sha256']})
 if k%50==0:print('EXPORTED',k,len(units),flush=True)
for ref,n in nodes.items():
 n['row']['members_json']=json.dumps(n['row']['members_json']);path='composition/nodes/'+ref+'.json';dump(path,n);objects[ref]=path
baseline=Path('/home/dausume/collab/voron-assembly-model-20261121')
tree=json.loads((baseline/'workflows/assembly-tree.json').read_text());tree['composition_root_ref']=root_ref
# Explicit crosswalk of source display branches to workflow scopes; no completion effects.
scope_map={'Frame':['structure','rear-z','y-rails','z-rails'],'Gantry':['motion','drives','idlers','gantry','belts','toolhead','extruder'],
 'Z Axis':['rear-z','carrier','bed'],'Skirts':['enclosure'],'Panels & Clips':['enclosure'],'Extrusion Tophat':['top-hat'],'Electronics':['enclosure'],'Filament Spool':['printer']}
for w in tree['nodes']:
 w['source_scope_directory_refs']=['directory:'+top for top,refs in scope_map.items() if w['id'] in refs]
dump('workflows/assembly-tree.json',tree);dump('workflows/plan.json',json.loads((baseline/'workflows/plan.json').read_text()))
dump('sources/asset-indices/full.json',{'geometry_bindings':labels})
dump('sources/imported-geometry.json',{'source':source,'included_imported_objects':len(raw),'display_units':len(units),'occurrences':inventory,'excluded_objects':excluded,
 'coverage':'All solid-bearing Part::Feature occurrences in pinned full source except explicitly listed reference/tool objects.',
 'identity_policy':'Full-source FreeCAD import object identities scoped by STEP hash; no silent substitution for earlier canonical occurrences.',
 'counts_are_procurement_quantities':False})
revision=hashlib.sha256(json.dumps({'source':source,'inventory':inventory,'bindings':binding_index},sort_keys=True).encode()).hexdigest()
dump('model.json',{'schema':'polari.source-display-package.v1','object_index':objects,'occurrence_binding_index':binding_index,
 'definition_revision':revision,'tree_ref':'workflows/assembly-tree.json','plan_ref':'workflows/plan.json',
 'source_ownership_authority':'Pinned full-source imported geometry tree; display composition only, not a replacement manufacturing BOM.',
 'physical_completion_verified':False})
print('PACKAGE_READY',len(units),'display units',len(raw),'imported objects',len(nodes),'stages',flush=True)
