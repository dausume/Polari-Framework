"""Opt-in exact source context; world tessellations never receive source poses twice.

Late closure and stationary overview are deduplicated by FULL occurrence key.
Rows describe the pinned source snapshot, not a physical inventory or a jointed
simulation. Geometry solids, occurrences and procurement quantities stay distinct.
"""
import copy,json,math,re,shutil
from pathlib import Path
from .corner_rows import _j,_sha,_require,resolve_part_refs
from .representation_bindings import _rigid

ASSEMBLY='voron-v02-late-support-source-context'
SCHEMA='polari.late-support-source-rows.v1'
SOURCE_SHA='f53f595c547547cdfb0e1891052a855d045b08de872c0a5b1cdb92defba5d6bf'
NOTE='Exact source snapshot only. No procurement quantity, complete physical chassis, grounded body, joints, materials, contact or force model inferred.'


def _asset(root,record):
    rel=record['path'];_require(isinstance(rel,str) and rel and not Path(rel).is_absolute() and '..' not in Path(rel).parts,'unsafe asset path')
    path=(root/rel).resolve();_require(path.is_relative_to(root.resolve()),'asset escapes package')
    _require(path.is_file() and _sha(path)==record['sha256'],'missing or changed source asset '+rel)
    return path


def _manifest(root,name,pin):
    path=root/name;_require(_sha(path)==pin,'source manifest identity mismatch')
    data=json.loads(path.read_text());files=data.get('files',data)
    _require(isinstance(files,dict),'manifest files must be a mapping')
    for rel,value in files.items():
        digest=value['sha256'] if isinstance(value,dict) else value
        _asset(root,{'path':rel,'sha256':digest})
    return files


def _matrix(values):
    _require(isinstance(values,list) and len(values)==16,'source matrix must have16values')
    matrix=[values[i:i+4] for i in range(0,16,4)];_rigid(matrix);return matrix


def deduplicate(late,frame):
    """Pure identity check, independently testable without accepting geometry."""
    bykey={};overlaps=[]
    for label,records in [('late',late),('frame',frame)]:
        seen=set()
        for r in records:
            key=r['key'];_require(isinstance(key,str) and re.fullmatch(r'[0-9]+(?:/[0-9]+)+',key),'invalid full occurrence key')
            _require(key not in seen,'duplicate occurrence key inside '+label);seen.add(key)
            _matrix(r['matrix'])
            if key in bykey:
                old=bykey[key]
                _require(old['pd']==r['pd'],'duplicate occurrence definition disagreement')
                _require(max(abs(a-b) for a,b in zip(old['matrix'],r['matrix']))<1e-6,'duplicate occurrence pose disagreement')
                old['alternate_frame_record']=copy.deepcopy(r);overlaps.append(key)
            else:bykey[key]=copy.deepcopy(r)
    return [bykey[k] for k in sorted(bykey)],sorted(overlaps)


def build(*,late_dir,frame_dir,late_manifest_sha256,frame_manifest_sha256):
    late_root=Path(late_dir).resolve();frame_root=Path(frame_dir).resolve()
    lm=_manifest(late_root,'MANIFEST.json',late_manifest_sha256);fm=_manifest(frame_root,'SHA256.json',frame_manifest_sha256)
    for name in ['INVENTORY.json','DEFINITIONS.json']:_require(name in lm,'late manifest omits required evidence '+name)
    _require('INVENTORY.json' in fm,'frame manifest omits inventory')
    late=json.loads((late_root/'INVENTORY.json').read_text());frame=json.loads((frame_root/'INVENTORY.json').read_text())
    _require(late['schema']=='polari.late-support-source-assets.v1','unexpected late inventory schema')
    _require(late['upstream_master_sha256']==frame['source_step_sha256']==SOURCE_SHA,'different upstream source identity')
    definitions=json.loads((late_root/'DEFINITIONS.json').read_text());defs={d['pd']:d for d in definitions}
    _require(len(defs)==len(definitions),'duplicate definition identity')
    normalized=[]
    for r in late['occurrences']:
        mesh=r['world_mesh'];_require(mesh['units']=='mm' and mesh.get('placement_baked') is True,'late mesh must have baked mm world placement')
        _require(isinstance(mesh.get('closed'),bool) and bool(mesh.get('qualification')),'missing mesh closure/qualification')
        _require(r['source_pd'] in defs,'missing local source definition')
        definition=defs[r['source_pd']];_require(definition['valid'] is True,'invalid source definition')
        _asset(late_root,mesh);_asset(late_root,definition['local_step'])
        normalized.append(dict(key=r['source_occurrence_key'],pd=r['source_pd'],matrix=r['world_matrix_rowmajor'],label_path=r['source_label_path'],
            role=r['asset_role'],scope=r['source_scope'],mesh=copy.deepcopy(mesh),package='late',solids=r['solids'],
            native_object=r['native_object'],local_step=copy.deepcopy(definition['local_step']),local_bounds_mm=definition['local_bounds_mm']))
    fn=[]
    for r in frame['assets']:
        mesh=r['mesh'];_require(mesh['units']=='mm' and mesh['coordinates']=='whole-printer source frame; object global placement already applied','frame mesh placement policy changed')
        _require(r['valid'] is True and bool(r.get('geometry_status')),'missing frame geometry qualification')
        _asset(frame_root,mesh)
        fn.append(dict(key=r['source_occurrence_key'],pd=r['source_product_definition'],matrix=r['matrix_global_rowmajor'],label_path=[r['source_label']],
            role=r['kind'],scope=r['assembly_stage'],mesh=dict(mesh,closed=None,qualification=r['geometry_status']+' Mesh closure unqualified by overview inventory; visualization only.'),
            package='frame',solids=r['solid_count'],native_object=r['source_object_name'],local_step=None,local_bounds_mm=None))
    _require(len(normalized)==108 and len(fn)==19,'source closure counts changed; review selection')
    merged,overlaps=deduplicate(normalized,fn)
    _require(len(overlaps)==4 and len(merged)==123,'deduplicated context count changed; review selection')
    _require(sum(r['package']=='frame' and r['role']=='beam' for r in merged)==15,'stationary beam scope changed')
    rows={k:[] for k in ['MechAssembly','CompositionNode','PartComponentDefinition','MechPartVariant','MechPartInstance']};members=[];bindings=[];variants=set()
    for r in merged:
        suffix='pd'+str(r['pd'])+'-occ'+r['key'].replace('/','-');inst=ASSEMBLY+'-'+suffix;component='pc-'+inst;variant='voron-v02-exact-source-pd'+str(r['pd'])
        if variant not in variants:
            variants.add(variant);rows['MechPartVariant'].append(dict(name=variant,family_ref='',size_key=str(r['pd']),designation='Exact source product definition '+str(r['pd']),dims_json='{}',interfaces_json='[]',mass_g=-1,mass_g_basis='undetermined',item_ref='',provenance_id=SOURCE_SHA,notes=NOTE+' Source geometry identity, not nominal catalog fit.'))
        rows['PartComponentDefinition'].append(dict(name=component,shape_ref='',shape_units='mm',material_ref='',quantity=1,notes=NOTE))
        rows['MechPartInstance'].append(dict(name=inst,assembly_ref=ASSEMBLY,variant_ref=variant,component_ref=component,
            placement_json=_j({'origin':[0,0,0],'rotation':[1,0,0,0],'placement_basis':'given'}),quantity_role='body',quantity=1,material_option_ref='',notes=NOTE+' Source occurrence represented once; identity is for world-mesh rendering, not a solved physical placement.'))
        members.append(dict(ref=component,kind='component',quantity=1))
        binding=dict(instance_ref=inst,component_ref=component,variant_ref=variant,source_occurrence_key=r['key'],source_pd=r['pd'],source_label_path=r['label_path'],asset_role=r['role'],source_scope=r['scope'],
            world_mesh=dict(r['mesh'],package=r['package']),source_matrix_rowmajor=r['matrix'],placement_policy='world-mesh-identity',
            geometric_solid_count=r['solids'],source_occurrence_count=1,procurement_quantity=None,qualification=r['mesh']['qualification'],collision_approved=False,
            local_native=None,alternate_frame_record=r.get('alternate_frame_record'))
        if r['local_step']:
            binding['local_native']=dict(asset=r['local_step'],package='late',format='STEP',units='mm',coordinates='definition-local',
                to_source_world=_matrix(r['matrix']),transform_policy='apply source matrix once only to definition-local asset',
                local_bounds_mm=r['local_bounds_mm'],automatic_replacement_allowed=False)
        bindings.append(binding)
    rows['CompositionNode'].append(dict(name=ASSEMBLY+'-node',members_json=_j(members),notes='123 selected deduplicated source occurrence bodies; not procurement BOM. '+NOTE))
    rows['MechAssembly'].append(dict(name=ASSEMBLY,kind='frame',node_ref=ASSEMBLY+'-node',ground_instance='',parameters_json=_j({'geometry_coordinate_policy':'world-mesh-identity','source_sha256':SOURCE_SHA}),notes=NOTE))
    result=dict(schema=SCHEMA,rows=rows,geometry_bindings=bindings,source=dict(late_manifest_sha256=late_manifest_sha256,frame_manifest_sha256=frame_manifest_sha256,upstream_master_sha256=SOURCE_SHA),
        counts=dict(late_source_occurrences=len(normalized),frame_overview_occurrences=len(fn),overlap_occurrences=len(overlaps),unique_source_occurrences=len(merged),stationary_beams=15,variant_definitions=len(variants)),
        overlap_keys=overlaps,scope=NOTE+' Drive/idler contexts include motors, pulleys and tensioners; not all are stationary frame requirements.',
        roots={'late':str(late_root),'frame':str(frame_root)},geometry_equivalence_claimed=False,physics_ready=False)
    validate(result)
    return result


def validate(bundle):
    _require(bundle['schema']==SCHEMA,'unexpected source rows schema')
    rows=bundle['rows'];bindings=bundle['geometry_bindings'];instances={i['name']:i for i in rows['MechPartInstance']}
    _require(len(instances)==len(bindings)==len(rows['MechPartInstance']),'duplicate/missing instance bindings')
    keys=[b['source_occurrence_key'] for b in bindings];_require(len(keys)==len(set(keys)),'duplicate occurrence identity')
    bound=set()
    for b in bindings:
        name=b['instance_ref'];_require(name in instances and name not in bound,'duplicate or unknown binding instance');bound.add(name)
        i=instances[name];_require(i['variant_ref']==b['variant_ref'] and i['component_ref']==b['component_ref'],'binding identity disagreement')
        pose=json.loads(i['placement_json']);_require(_j(pose)==_j({'origin':[0,0,0],'rotation':[1,0,0,0],'placement_basis':'given'}),'world mesh double transform or invalid identity pose')
        _require(b['placement_policy']=='world-mesh-identity','world mesh policy changed');_matrix(b['source_matrix_rowmajor'])
        _require(bool(b.get('qualification')) and b.get('collision_approved') is False,'missing mesh qualification or unapproved collision claim')
        mesh=b['world_mesh']
        _require(mesh.get('units')=='mm' and bool(mesh.get('qualification')),'missing world mesh units/qualification')
        _require(b['qualification']==mesh['qualification'],'mesh qualification mismatch')
        _require(b['procurement_quantity'] is None and b['source_occurrence_count']==1,'source quantity policy changed')
        if b['local_native']:
            _require(b['local_native']['to_source_world']==_matrix(b['source_matrix_rowmajor']),'local native datum mismatch')
    _require(len(rows['MechAssembly'])==1 and rows['MechAssembly'][0]['ground_instance']=='','source grounding must remain unspecified')
    _require(not any(c.get('shape_ref') or c.get('material_ref') for c in rows['PartComponentDefinition']),'source component shape/material must remain unassigned')
    _require(not any(v.get('family_ref') for v in rows['MechPartVariant']),'source variants cannot silently bind nominal catalog families')
    resolve_part_refs({'assembly_ref':ASSEMBLY,'part_refs':list(instances)},rows)
    return True


def export_bundle(bundle,out_dir):
    validate(bundle);out=Path(out_dir);out.mkdir(parents=True,exist_ok=True);result=copy.deepcopy(bundle)
    for b in result['geometry_bindings']:
        for record in [b['world_mesh'],b['local_native']]:
            if record is None:continue
            package=record['package'];asset=record['asset'] if 'asset' in record else record
            source=_asset(Path(bundle['roots'][package]),asset);dest=out/'assets'/package/asset['path'];dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():shutil.copy2(source,dest)
            asset['path']=str(dest.relative_to(out))
        # Alternate overview is provenance only; do not export/render it twice.
    result['source_evidence']=[]
    for package,names in [('late',['MANIFEST.json','INVENTORY.json','DEFINITIONS.json']),('frame',['SHA256.json','INVENTORY.json'])]:
        for name in names:
            source=Path(bundle['roots'][package])/name;dest=out/'evidence'/package/name
            dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
            result['source_evidence'].append({'path':str(dest.relative_to(out)),'sha256':_sha(dest),'package':package})
    result['alternate_frame_records_policy']='Provenance-only original inventory records; their mesh paths resolve against original frame package, never render/export them as additional bodies.'
    result['roots']={'late':'.','frame':'.'}
    (out/'ROWS.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    shutil.copy2(__file__,out/Path(__file__).name)
    (out/'MANIFEST.json').write_text(json.dumps({'files':{str(p.relative_to(out)):{'sha256':_sha(p),'bytes':p.stat().st_size} for p in sorted(out.rglob('*')) if p.is_file() and p!=out/'MANIFEST.json'}},indent=2)+'\n')
    return result
