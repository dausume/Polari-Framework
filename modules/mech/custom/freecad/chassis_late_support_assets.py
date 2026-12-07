"""Reuse exact source definitions, fill missing definitions, place108source leaves.
No source procurement counts, contact/force or manufacturing equivalence claim.
CHASSIS_LATE_ASSET_ROOT selects the chassis artifact root; FreeCADCmd, CPU2.
"""
from pathlib import Path
import json,hashlib,os,collections,shutil

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build(root):
 import FreeCAD as A,Part,Import,MeshPart,Mesh
 root=Path(root);r=root/'late-support-assets';audit=json.loads((r/'GAP_AUDIT.json').read_text());transforms=json.loads((r/'SOURCE_TRANSFORMS.json').read_text());poses={o['occurrence_key']:o for o in transforms['occurrences']}
 extraction=json.loads((r/'EXTRACTION.json').read_text());assert sha(r/extraction['output'])==extraction['output_sha256']
 fresh=A.newDocument('MissingSourceDefinitions');Import.insert(str(r/extraction['output']),fresh.Name);fresh.recompute()
 docs={};local={};definition_rows=[];models=r/'definitions';models.mkdir(exist_ok=True);meshes=r/'meshes';meshes.mkdir(exist_ok=True)
 def open_doc(path):
  if path not in docs:docs[path]=A.openDocument(path)
  return docs[path]
 def geometry_leaves(o):
  if o.TypeId not in ('App::Part','App::DocumentObjectGroup') and hasattr(o,'Shape') and len(o.Shape.Solids):return [o]
  return [leaf for child in getattr(o,'Group',[]) for leaf in geometry_leaves(child)]
 def physical_local(o):
  leaves=geometry_leaves(o);pieces=[]
  # STEP importer inserts synthetic bearing groups whose pose is the stack pose.
  # Physical product poses reside on the aligned ring features, not that group.
  matrices=[list(leaf.getGlobalPlacement().toMatrix().A) for leaf in leaves]
  assert all(max(abs(a-b) for a,b in zip(matrices[0],m))<1e-7 for m in matrices),'unaligned subfeatures require explicit source frame'
  for leaf in leaves:
   s=leaf.Shape.copy();s.Placement=A.Placement();pieces.append(s)
  assert pieces,(o.Name,'no solid geometry')
  return pieces[0] if len(pieces)==1 else Part.makeCompound(pieces)
 def bb(s):
  b=s.optimalBoundingBox();return [getattr(b,k) for k in ['XMin','YMin','ZMin','XMax','YMax','ZMax']]
 def refs_for_pd(pd):return [o for o in audit['all_occurrences'] if o['step_product_definition']==pd]
 reuse={int(k):v for k,v in audit['reuse_definitions'].items()}
 allpds=sorted({x['step_product_definition'] for x in audit['all_occurrences']})
 for pd in allpds:
  reused=pd in reuse;definition=refs_for_pd(pd)[0];label=definition['label_path'][-1]
  if reused:
   spec=reuse[pd];assert sha(spec['path'])==spec['sha256']
   if spec['mode']=='local-step':s=Part.read(spec['path'])
   else:
    doc=open_doc(spec['path'])
    if spec['mode']=='idler-native':obj=doc.getObject(spec['object']);assert obj.Label.startswith(label)
    else:
     candidates=[o for o in doc.Objects if getattr(o,'SourceDefinition',None)==str(pd)];assert len(candidates)==1;obj=candidates[0]
     assert max(abs(a-b) for a,b in zip(list(obj.Shape.Placement.toMatrix().A),spec['source_matrix']))<1e-7
    s=physical_local(obj)
   source=spec
  else:
   rep=next(x for x in audit['representatives'] if x['step_product_definition']==pd);matrix=poses[rep['occurrence_key']]['matrix_global_rowmajor']
   candidates=[o for o in fresh.Objects if hasattr(o,'Placement') and o.Label.startswith(label) and max(abs(a-b) for a,b in zip(list(o.getGlobalPlacement().toMatrix().A),matrix))<1e-7 and geometry_leaves(o)]
   # Select the physical product parent, never count each internal bearing ring as a product.
   candidates=[o for o in candidates if not any(p in candidates for p in o.InList)]
   if len(candidates)>1:
    assert definition['asset_role']=='bearing' and all(o.TypeId=='Part::Feature' for o in candidates),(pd,label,'unexpected split geometry')
    parents=[set(o.InList) for o in candidates];assert set.intersection(*parents),'unrelated ring features'
    pieces=[]
    for o in candidates:
     piece=o.Shape.copy();piece.Placement=A.Placement();pieces.append(piece)
    s=Part.makeCompound(pieces)
   else:
    assert len(candidates)==1,(pd,label,[(o.Name,o.Label) for o in candidates])
    s=physical_local(candidates[0])
   source={'mode':'new-exact-source-extraction','representative_occurrence_key':rep['occurrence_key'],'native_object':candidates[0].Name,'step_sha256':extraction['output_sha256']}
  assert s.isValid() and len(s.Solids)>0,(pd,'invalid source geometry')
  if definition['asset_role']=='bearing':
   bore=[f.Surface for f in s.Faces if isinstance(f.Surface,Part.Cylinder) and abs(f.Surface.Radius-1.5)<1e-6]
   assert bore and all(abs(abs(c.Axis.z)-1)<1e-6 and abs(c.Center.x)<1e-5 and abs(c.Center.y)<1e-5 for c in bore),(pd,'bearing product frame is not native bore-axis frame')
  local[pd]=s
  dest=models/f'pd-{pd}.step'
  if reused and reuse[pd]['mode']=='local-step':shutil.copy2(reuse[pd]['path'],dest)
  else:s.exportStep(str(dest))
  base_mesh=MeshPart.meshFromShape(Shape=s,LinearDeflection=.06,AngularDeflection=.12,Relative=False);meshpath=models/f'pd-{pd}.stl';base_mesh.write(str(meshpath))
  mesh_basis='Native source tessellation'
  if not Mesh.Mesh(str(meshpath)).isSolid():
   exchange=Part.read(str(dest));assert exchange.isValid() and abs(exchange.Volume-s.Volume)/s.Volume<.001
   candidate=MeshPart.meshFromShape(Shape=exchange,LinearDeflection=.06,AngularDeflection=.12,Relative=False)
   probe=models/f'pd-{pd}-step-reimport.stl';candidate.write(str(probe))
   if Mesh.Mesh(str(probe)).isSolid():
    shutil.copy2(probe,meshpath);base_mesh=candidate;mesh_basis='STEP-roundtrip tessellation; no geometry repair'
  local_closed=Mesh.Mesh(str(meshpath)).isSolid()
  cylinders=[]
  if definition['asset_role'] in ['bearing','stack-shim','washer','printed-spacer']:
   for f in s.Faces:
    if isinstance(f.Surface,Part.Cylinder):cylinders.append({'radius_mm':f.Surface.Radius,'axis':list(f.Surface.Axis),'center_mm':list(f.Surface.Center),'area_mm2':f.Area})
  definition_rows.append({'pd':pd,'label':label,'source_asset':source,'valid':True,'solids_per_product':len(s.Solids),'volume_mm3':s.Volume,'local_bounds_mm':bb(s),'local_step':{'path':str(dest.relative_to(r)),'sha256':sha(dest)},'local_mesh':{'path':str(meshpath.relative_to(r)),'sha256':sha(meshpath),'closed':local_closed,'meshing_basis':mesh_basis,'deflection_mm':.06,'angular_deflection_rad':.12},'cylindrical_surfaces':cylinders,'occurrence_count_in_source_closure':len(refs_for_pd(pd))})
  (r/'DEFINITIONS.json').write_text(json.dumps(definition_rows,indent=2)+'\n');print('LATE_DEF',pd,'reused',reused,'solids',len(s.Solids),flush=True)
 # Native108physical products; each compound may contain multiple geometric solids.
 doc=A.newDocument('SourceLateSupportClosure108');occurrences=[]
 for i,o in enumerate(audit['all_occurrences']):
  pd=o['step_product_definition'];e=poses[o['occurrence_key']];matrix=A.Matrix(*e['matrix_global_rowmajor']);s=local[pd].copy();s.transformShape(matrix)
  part=doc.addObject('Part::Feature','Occurrence_'+str(i+1));part.Label=o['label_path'][-1]
  part.Shape=s
  for key,value in [('SourcePD',str(pd)),('SourceOccurrence',o['occurrence_key']),('Scope',o['scope']),('AssetRole',o['asset_role'])]:part.addProperty('App::PropertyString',key,'Source');setattr(part,key,value)
  base=Mesh.Mesh(str(models/f'pd-{pd}.stl'));base.transform(matrix);path=meshes/('occ-'+o['occurrence_key'].replace('/','-')+'.stl');base.write(str(path));closed=Mesh.Mesh(str(path)).isSolid()
  qualification='Closed reload verified; visualization/reference only, collision/contact not approved' if closed else 'Open reload: visualization only; not a closed collision solid'
  occurrences.append({'source_occurrence_key':o['occurrence_key'],'source_pd':pd,'source_label_path':o['label_path'],'asset_role':o['asset_role'],'source_scope':o['scope'],'physical_source_occurrence_count':1,'procurement_quantity':None,'native_object':part.Name,'world_matrix_rowmajor':e['matrix_global_rowmajor'],'solids':len(s.Solids),'volume_mm3':s.Volume,'bounds_world_mm':bb(s),'world_mesh':{'path':str(path.relative_to(r)),'sha256':sha(path),'units':'mm','placement_baked':True,'closed':closed,'qualification':qualification}})
 doc.recompute();path=r/'Late_support_source_108.FCStd';doc.saveAs(str(path));A.closeDocument(doc.Name)
 reopened=A.openDocument(str(path));assert len(reopened.Objects)==108
 for o in occurrences:
  p=reopened.getObject(o['native_object']);assert p.Shape.isValid() and len(p.Shape.Solids)==o['solids'] and abs(p.Shape.Volume-o['volume_mm3'])<1e-5
  assert max(abs(a-b) for a,b in zip(bb(p.Shape),o['bounds_world_mm']))<1e-6
 report={'schema':'polari.late-support-source-assets.v1','FreeCAD':A.Version(),'OCC':Part.OCC_VERSION,'upstream_master_sha256':transforms['source_sha256'],'gap_audit_sha256':sha(r/'GAP_AUDIT.json'),'definition_count':46,'reused_definitions':21,'newly_extracted_definitions':25,'physical_source_occurrences':108,'geometric_solids':sum(o['solids'] for o in occurrences),'occurrences':occurrences,'native':{'path':path.name,'sha256':sha(path),'reopen_checks_passed':108},'limits':['Source graph physical leaf counts are not procurement BOM quantities.','Bearing ring solids are retained inside one source product occurrence.','Source geometry/poses, not a manufacturing-ready model or assembled fit/force/loadpath certification.','Motor and pulley context remains adjacent hardware, not automatically a stationary chassis requirement.','No contact Booleans, material assumptions, thread-fit, tolerance, thermal process or retention-strength certification.']}
 (r/'INVENTORY.json').write_text(json.dumps(report,indent=2)+'\n');print('LATE_ASSETS_COMPLETE',108,report['geometric_solids'],flush=True)
if os.environ.get('CHASSIS_LATE_ASSET_ROOT'):build(os.environ['CHASSIS_LATE_ASSET_ROOT'])
