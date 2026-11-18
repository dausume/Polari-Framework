"""Extend source123 by eight original rear-joint parts; missing screws stay requirements."""
import copy,json,shutil
from pathlib import Path
from . import late_support_rows as base
from .corner_rows import _j,_require,_sha

EXTENSION_SCHEMA='polari.frame-hardware-source-extension.v1'
NOTE='Exact original source hardware pose, not certified seated fit; source B/nut overlap remains. No procurement or physics approval.'


def _scope(bundle, count, variants_count):
    """Structural source-count invariants, independent of file provenance."""
    rows=bundle['rows'];bindings=bundle['geometry_bindings'];counts=bundle['counts']
    _require(type(counts['unique_source_occurrences']) is int and counts['unique_source_occurrences']==count,'source occurrence count mismatch')
    _require(type(counts['variant_definitions']) is int and counts['variant_definitions']==variants_count,'source variant count mismatch')
    variants={v['name']:v for v in rows['MechPartVariant']}
    _require(len(variants)==len(rows['MechPartVariant'])==variants_count,'missing/duplicate source variant')
    _require(len(rows['MechPartInstance'])==len(rows['PartComponentDefinition'])==len(bindings)==count,'source row counts disagree')
    for cls in ['MechPartInstance','PartComponentDefinition']:
        _require(all(type(x['quantity']) is int and x['quantity']==1 for x in rows[cls]),'source row quantity must be integer1')
    _require(all(i['variant_ref'] in variants for i in rows['MechPartInstance']),'unresolved source variant reference')
    pds=set()
    for b in bindings:
        pd=b['source_pd'];_require(type(pd) is int,'source PD must be integer')
        pds.add(pd);name='voron-v02-exact-source-pd'+str(pd)
        _require(b['variant_ref']==name and name in variants and variants[name]['size_key']==str(pd),'source PD/variant identity mismatch')
        _require(type(b['source_occurrence_count']) is int and b['source_occurrence_count']==1,'source binding quantity must be integer1')
    _require(len(pds)==variants_count,'source PD count disagrees with variants')


def _manifest_asset(root, files, record):
    """Consumed files must belong to the verified manifest, not merely exist."""
    relative=record['path'];_require(relative in files,'consumed asset missing from manifest: '+relative)
    entry=files[relative];digest=entry['sha256'] if isinstance(entry,dict) else entry
    _require(digest==record['sha256'],'consumed asset manifest hash mismatch: '+relative)
    return base._asset(root,record)


def merge(bundle, inventory, audit, selected):
    """Pure merge after package hash verification; preserves all original canonical refs."""
    base.validate(bundle)
    _scope(bundle,123,50)
    _require(bundle['counts']['unique_source_occurrences']==123 and len(bundle['geometry_bindings'])==123,'expected frozen123 base')
    _require(bundle['source']['upstream_master_sha256']==inventory['upstream_source_sha256']==audit['source_sha256']==selected['source_sha256']==base.SOURCE_SHA,'upstream source mismatch')
    original={x['source_occurrence_key']:x for x in bundle['geometry_bindings']}
    expected={x['source_occurrence_key']:x for x in selected['occurrences']}
    additions=inventory['occurrences'];defs={x['source_pd']:x for x in inventory['definitions']}
    _require(len(expected)==len(selected['occurrences'])==len(additions)==8 and len(defs)==len(inventory['definitions'])==2,'expected eight occurrences/two definitions')
    _require({x['source_occurrence_key'] for x in additions}==set(expected),'missing/duplicate/wrong source hardware keys')
    result=copy.deepcopy(bundle);rows=result['rows'];bindings=result['geometry_bindings']
    instance_template=copy.deepcopy(rows['MechPartInstance'][0]);component_template=copy.deepcopy(rows['PartComponentDefinition'][0]);variant_template=copy.deepcopy(rows['MechPartVariant'][0])
    variants={x['name'] for x in rows['MechPartVariant']};members=json.loads(rows['CompositionNode'][0]['members_json'])
    for rec in additions:
        key=rec['source_occurrence_key'];pd=rec['source_pd'];source=expected[key]
        _require(key not in original,'source hardware already present in base')
        _require(type(pd) is int and pd==source['source_pd'] and pd in defs,'source PD mismatch')
        matrix=rec['matrix_global_rowmajor'];base._matrix(matrix)
        _require(max(abs(a-b) for a,b in zip(matrix,source['matrix_global_rowmajor']))<1e-7,'original source pose mismatch')
        _require(rec['valid'] is True and rec['solids']==1 and rec['collision_approved'] is False,'unqualified source geometry')
        mesh=rec['world_mesh'];_require(mesh['units']=='mm' and mesh['placement_baked'] is True and mesh['closed'] is True and bool(mesh['qualification']),'world mesh frame/qualification mismatch')
        _require(rec['physical_source_occurrence_count']==1 and rec['procurement_quantity'] is None,'source quantity scope changed')
        suffix='pd'+str(pd)+'-occ'+key.replace('/','-');inst=base.ASSEMBLY+'-'+suffix;component='pc-'+inst;variant='voron-v02-exact-source-pd'+str(pd)
        if variant not in variants:
            v=copy.deepcopy(variant_template);v.update(name=variant,size_key=str(pd),designation='Exact source product definition '+str(pd),notes=NOTE)
            rows['MechPartVariant'].append(v);variants.add(variant)
        i=copy.deepcopy(instance_template);i.update(name=inst,variant_ref=variant,component_ref=component,notes=NOTE)
        c=copy.deepcopy(component_template);c.update(name=component,notes=NOTE)
        rows['MechPartInstance'].append(i);rows['PartComponentDefinition'].append(c);members.append(dict(ref=component,kind='component',quantity=1))
        definition=defs[pd]
        bindings.append(dict(instance_ref=inst,component_ref=component,variant_ref=variant,source_occurrence_key=key,source_pd=pd,
            source_label_path=rec['label_path'],asset_role='rear-frame-slot-screw' if pd==2452814 else 'rear-frame-fastening-nut',source_scope='early-rear-B-C-joints',
            world_mesh=dict(mesh,package='early-hardware'),source_matrix_rowmajor=copy.deepcopy(matrix),placement_policy='world-mesh-identity',
            geometric_solid_count=1,source_occurrence_count=1,procurement_quantity=None,qualification=mesh['qualification'],collision_approved=False,
            local_native=dict(asset=copy.deepcopy(definition['local_step']),package='early-hardware',format='STEP',units='mm',coordinates='definition-local',
                              to_source_world=base._matrix(matrix),transform_policy='apply source matrix once only to definition-local asset',
                              local_bounds_mm=definition['bounds_local_mm'],automatic_replacement_allowed=False),alternate_frame_record=None))
    rows['CompositionNode'][0]['members_json']=_j(members);rows['CompositionNode'][0]['notes']='131 exact source occurrence bodies, including eight rear-joint hardware additions; not procurement BOM. '+NOTE
    result['counts'].update(unique_source_occurrences=131,variant_definitions=len(variants),early_frame_hardware_additions=8,base_source_occurrences=123,manual_unplaced_requirements=14)
    result['context_revision']=2;result['extension_schema']=EXTENSION_SCHEMA
    result['source_pose_warning']='Original upper negative-X rear B/nut overlap12.324013974mm3 is documented; none of these source poses is certified seated fit.'
    requirements=[];allkeys={x['source_occurrence_key']:x for x in bindings}
    joints=audit['manual_blind_corner_joints'];_require(len(joints)==14 and len({j['id'] for j in joints})==14,'expected fourteen distinct manual requirements')
    for joint in joints:
        _require(joint['fastener']=='M3x10 BHCS' and type(joint['count']) is int and joint['count']==1 and joint['fastener_source_occurrence'] is None and joint['proposed_pose'] is None,'manual requirement must remain unplaced and source-absent')
        pair=[]
        for role in ['threaded_end_beam','head_capture_and_access_beam']:
            b=joint[role];k=b['source_occurrence_key'];_require(k in allkeys and allkeys[k]['source_pd']==b['source_pd'],'manual beam identity mismatch')
            pair.append(dict(role=role,instance_ref=allkeys[k]['instance_ref'],source_occurrence_key=k,source_pd=b['source_pd'],manual_designation=b['manual_designation']))
        requirements.append(dict(id=joint['id'],classification='manual-missing-source-fastener-requirement',count_in_this_manual_scope=1,
            candidate_variant_ref='iso7380-1-M3x10',candidate_qualification='Nominal existing catalogue counterpart only; no installed instance or fit equivalence.',
            beam_pair=pair,placement=None,new_canonical_instances=0,installed_instance_ref=None,manual_pages=copy.deepcopy(joint['manual_pages']),
            page_dependencies=joint['page_dependencies'],physical_fit_verified=False))
    result['manual_unplaced_requirements']=requirements
    result['reserved_nuts_policy']='37baseline/39with5Vsupply reserves and optionalBowden2 remain separate manual planning quantities; not added to composition.'
    result['scope']=bundle['scope']+' Eight exact source rear-joint hardware added; fourteen absent blind-corner screws remain unplaced requirements only.'
    validate(result);return result


def validate(bundle):
    base.validate(bundle)
    _scope(bundle,131,52)
    _require(bundle['extension_schema']==EXTENSION_SCHEMA and bundle['context_revision']==2,'wrong extension revision')
    _require(len(bundle['geometry_bindings'])==bundle['counts']['unique_source_occurrences']==131,'expected source131')
    rows=bundle['rows'];members=json.loads(rows['CompositionNode'][0]['members_json'])
    _require(len(members)==131 and len({m['ref'] for m in members})==131,'duplicate/missing composition members')
    _require({m['ref'] for m in members}=={x['name'] for x in rows['PartComponentDefinition']} and all(type(m['quantity']) is int and m['quantity']==1 for m in members),'composition quantity/reference mismatch')
    req=bundle['manual_unplaced_requirements'];_require(len(req)==14 and len({x['id'] for x in req})==14,'missing/duplicate manual requirements')
    indexed={b['source_occurrence_key']:b for b in bundle['geometry_bindings']}
    for requirement in req:
        _require(type(requirement['count_in_this_manual_scope']) is int and requirement['count_in_this_manual_scope']==1,'manual requirement count must be integer1')
        _require(requirement['candidate_variant_ref']=='iso7380-1-M3x10' and requirement['classification']=='manual-missing-source-fastener-requirement','manual requirement candidate/classification mismatch')
        _require(type(requirement['new_canonical_instances']) is int and requirement['new_canonical_instances']==0 and requirement['physical_fit_verified'] is False,'manual requirement cannot imply physical completion')
        pair=requirement['beam_pair'];_require(len(pair)==2 and {b['role'] for b in pair}=={'threaded_end_beam','head_capture_and_access_beam'} and len({b['source_occurrence_key'] for b in pair})==2,'invalid manual beam pair')
        for beam in pair:
            actual=indexed.get(beam['source_occurrence_key'])
            _require(actual is not None and type(beam['source_pd']) is int and actual['source_pd']==beam['source_pd'] and actual['instance_ref']==beam['instance_ref'],'manual requirement beam identity mismatch')
    _require(all(x['placement'] is None and x['installed_instance_ref'] is None and x['new_canonical_instances']==0 for x in req),'manual requirements cannot become placed instances')
    return True


def build(*,base_dir,base_manifest_sha256,hardware_dir,hardware_manifest_sha256,joint_dir,joint_manifest_sha256):
    br,hr,jr=[Path(p).resolve() for p in [base_dir,hardware_dir,joint_dir]]
    manifests={root:base._manifest(root,'MANIFEST.json',pin) for root,pin in [(br,base_manifest_sha256),(hr,hardware_manifest_sha256),(jr,joint_manifest_sha256)]}
    for root,names in [(br,['ROWS.json']),(hr,['INVENTORY.json']),(jr,['JOINT-AUDIT.json','SOURCE-HARDWARE-8.json'])]:
        for name in names:_manifest_asset(root,manifests[root],{'path':name,'sha256':_sha(root/name)})
    bundle=json.loads((br/'ROWS.json').read_text());inventory=json.loads((hr/'INVENTORY.json').read_text())
    audit=json.loads((jr/'JOINT-AUDIT.json').read_text());selected=json.loads((jr/'SOURCE-HARDWARE-8.json').read_text())
    _require(inventory['inputs']['early-frame-joint-audit/SOURCE-HARDWARE-8.json']==_sha(jr/'SOURCE-HARDWARE-8.json'),'hardware selection pin mismatch')
    _require(inventory['inputs']['late-support-rows/ROWS.json']==_sha(br/'ROWS.json')==audit['inputs']['late-support-rows/ROWS.json'],'frozen base identity mismatch')
    for binding in bundle['geometry_bindings']:
        _manifest_asset(br,manifests[br],binding['world_mesh'])
        if binding['local_native']:_manifest_asset(br,manifests[br],binding['local_native']['asset'])
    for occurrence in inventory['occurrences']:_manifest_asset(hr,manifests[hr],occurrence['world_mesh'])
    for definition in inventory['definitions']:_manifest_asset(hr,manifests[hr],definition['local_step'])
    out=merge(bundle,inventory,audit,selected)
    out['source']['joint_audit_sha256']=_sha(jr/'JOINT-AUDIT.json')
    out['source']['manual_sha256']=audit['manual_sha256']
    out['source'].update(base123_manifest_sha256=base_manifest_sha256,early_hardware_manifest_sha256=hardware_manifest_sha256,joint_audit_manifest_sha256=joint_manifest_sha256)
    out['roots']={**{k:str(br) for k in bundle['roots']},'early-hardware':str(hr)}
    out['_export_sources']={'base':str(br),'hardware':str(hr),'joint':str(jr)}
    return out


def export_bundle(bundle,out_dir):
    validate(bundle);out=Path(out_dir).resolve();out.mkdir(parents=True,exist_ok=True);result=copy.deepcopy(bundle)
    for record in result['geometry_bindings']:
        for assetrec in [record['world_mesh'],record['local_native']]:
            if assetrec is None:continue
            asset=assetrec.get('asset',assetrec);package=assetrec['package']
            src=base._asset(Path(bundle['roots'][package]),asset)
            rel=Path('assets')/'early-hardware'/asset['path'] if package=='early-hardware' else Path(asset['path'])
            dst=out/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst);asset['path']=rel.as_posix()
    # Preserve original evidence names so existing reviewed_roles remains applicable.
    evidence=copy.deepcopy(bundle['source_evidence']);sources=bundle['_export_sources']
    for rec in evidence:
        src=base._asset(Path(sources['base']),rec);dst=out/rec['path'];dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    for package,names in [('hardware',['MANIFEST.json','INVENTORY.json','INPUT-PINS.json']),('joint',['MANIFEST.json','JOINT-AUDIT.json','SOURCE-HARDWARE-8.json'])]:
        for name in names:
            src=Path(sources[package])/name;dst=out/'evidence'/('early-'+package)/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
            evidence.append({'path':dst.relative_to(out).as_posix(),'sha256':_sha(dst),'package':'early-'+package})
    for requirement in result['manual_unplaced_requirements']:
        for page in requirement['manual_pages']:
            src=Path(page['path']);_require(src.is_file() and _sha(src)==page['sha256'],'manual page image hash mismatch')
            dst=out/'evidence'/'manual'/src.name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
            page['path']=dst.relative_to(out).as_posix()
    result['source_evidence']=evidence;result['roots']={k:'.' for k in result['roots']};result.pop('_export_sources')
    (out/'ROWS.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    (out/'MANIFEST.json').write_text(json.dumps({'files':{p.relative_to(out).as_posix():{'sha256':_sha(p),'bytes':p.stat().st_size} for p in sorted(out.rglob('*')) if p.is_file() and p.name!='MANIFEST.json'}},indent=2)+'\n')
    # Evidence manifests also must be hashed, only exclude package-root manifest.
    manifest=json.loads((out/'MANIFEST.json').read_text())
    for p in out.rglob('MANIFEST.json'):
        if p!=out/'MANIFEST.json':manifest['files'][p.relative_to(out).as_posix()]={'sha256':_sha(p),'bytes':p.stat().st_size}
    (out/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return result
