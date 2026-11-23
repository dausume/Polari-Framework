"""Named implementation groups anchored to existing component/variant identities.

File-backed opt-in catalog adapter; no new BOM, class registration or automatic
substitution. Derivation lineage and numerical comparison are separate facts.
Evidence is a local record with checked identity/hashes, not a signed attestation.
"""
import copy
import hashlib
import itertools
import json
import math
import re
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile
from .chassis.representation_bindings import _file, _rigid, _table
from .parametric_parts import canonical_json, compile_recipe

SCHEMA='polari.part-implementation-group.v1'
ID=re.compile(r'[A-Za-z][A-Za-z0-9_-]{0,79}\Z')
KINDS={'source-cad','recipe','derived-cad'}
SCOPE='nominal-solid-and-interfaces'
SOLID_SCOPE='nominal-solid-only'
SCOPES={SCOPE,SOLID_SCOPE}


def _require(condition,message):
    if not condition:raise ValueError(message)


def _id(value):
    _require(isinstance(value,str) and ID.fullmatch(value),'Invalid identifier')
    return value


def _digest(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def _hash(value):
    _require(isinstance(value,str) and re.fullmatch(r'[a-f0-9]{64}',value),'Expected SHA-256 revision')
    return value


def _text(value):
    _require(isinstance(value,str) and 0<len(value.strip())<=500,'Nonempty bounded text required')
    return value


def _cad_object(path, object_ref):
    # Reuse the native document identity check from the existing bindings
    # contract; never execute a document or Python proxy while listing cards.
    try:
        with zipfile.ZipFile(path) as z:
            info=z.getinfo('Document.xml')
            _require(info.file_size<=16*1024*1024,'Native document metadata too large')
            tree=ET.fromstring(z.read('Document.xml'))
    except (zipfile.BadZipFile,ET.ParseError,KeyError) as exc:
        raise ValueError('Invalid native document metadata') from exc
    objects={o.attrib.get('name'):o.attrib.get('type','') for o in tree.find('Objects')}
    _require(object_ref in objects and objects[object_ref].startswith(('Part::','PartDesign::','App::Part')),'Native object_ref not found or not geometry')
    data=next((o for o in tree.find('ObjectData') if o.attrib.get('name')==object_ref),None)
    metadata={}
    if data is not None:
        for prop in data.findall('Properties/Property'):
            value=prop.find('String')
            if value is not None:metadata[prop.attrib['name']]=value.attrib.get('value','')
    return metadata


def _report(path,left,right,scope=SCOPE):
    report=json.loads(path.read_text())
    _require(report.get('schema')=='polari.native-comparison-record.v1','Unsupported comparison record')
    _require(scope in SCOPES and report.get('scope')==scope,'Comparison scope unsupported')
    _require(report.get('left_revision')==left and report.get('right_revision')==right,'Evidence revision pins differ from comparison')
    result=report.get('result',{})
    _require(type(result.get('equivalent')) is bool,'Comparison result missing')
    _require(result.get('physical_qualification') is False,'This contract cannot qualify physics')
    metrics=['bounds_max_delta_mm','volume_delta_mm3','reference_minus_candidate_mm3','candidate_minus_reference_mm3']
    for key in metrics+['length_tolerance_mm','volume_tolerance_mm3']:
        v=result.get(key)
        _require(not isinstance(v,bool) and isinstance(v,(int,float)) and math.isfinite(v) and v>=0,'Invalid comparison metric '+key)
    _require(result['length_tolerance_mm']>0 and result['volume_tolerance_mm3']>0,'Positive comparison tolerances required')
    _require(type(result.get('valid_single_solids')) is bool,'Comparison solid checks missing')
    if scope==SCOPE:
        _require(type(result.get('interfaces_equal')) is bool,'Comparison semantic checks missing')
        interfaces_pass=result['interfaces_equal']
    else:
        _require(result.get('semantic_interfaces_checked') is False and result.get('interfaces_equal') is not True,'Solid-only evidence cannot claim interface equivalence')
        _require(result['length_tolerance_mm']<=1e-6 and result['volume_tolerance_mm3']<=1e-6,'Solid-only source comparison tolerances exceed supported limits')
        interfaces_pass=True
    passes=(result['valid_single_solids'] and interfaces_pass and
            result['bounds_max_delta_mm']<=result['length_tolerance_mm'] and
            all(result[k]<=result['volume_tolerance_mm3'] for k in metrics[1:]))
    _require(result['equivalent']==bool(passes),'Evidence result contradicts its metrics')
    return result


def evaluate_group(group, *, rows, package_dir):
    """Resolve current revisions and comparisons; stale pins never become passes."""
    root=Path(package_dir).resolve();g=copy.deepcopy(group)
    _require(g.get('schema')==SCHEMA,'Unsupported implementation group schema')
    _id(g.get('id'));_text(g.get('name'))
    variants=_table(rows,'MechPartVariant');components=_table(rows,'PartComponentDefinition');families=_table(rows,'MechPartFamily')
    _require(g.get('variant_ref') in variants and g.get('component_ref') in components,'Unknown existing variant/component reference')
    family=variants[g['variant_ref']].get('family_ref','')
    _require(g.get('family_ref')==family and (family=='' or family in families),'Family/variant mismatch')
    # An assembly occurrence cannot silently associate this component with a
    # different variant. Definition-local data is shared independently of poses.
    for inst in rows.get('MechPartInstance',[]):
        if inst.get('component_ref')==g['component_ref']:
            _require(inst.get('variant_ref')==g['variant_ref'],'Installed component/variant mismatch')
    _require(g.get('catalog_scope') in ('reference-fixture','catalog-part'),'Explicit catalog scope required')
    nodes=g.get('implementations')
    _require(isinstance(nodes,list) and 1<=len(nodes)<=32,'Expected 1 to 32 implementations')
    by_id={};native_metadata={};compiled_recipes={}
    for n in nodes:
        key=_id(n.get('id'));_require(key not in by_id,'Duplicate implementation ID');_text(n.get('label'))
        _require(n.get('kind') in KINDS,'Unsupported implementation kind')
        _require(n.get('units') in ('mm','cm','m'),'Explicit implementation units required')
        _rigid(n.get('to_part'))
        _require(n.get('coverage') in ('whole-part','envelope','partial'),'Explicit geometry coverage required')
        # UI labels are not identity. Content, local frame and coverage are.
        identity={k:n[k] for k in ['kind','units','to_part','coverage']}
        if n['kind']=='recipe':
            _require(n['units']=='mm','Compact recipe inputs use mm')
            compiled=compile_recipe(n.get('recipe'))
            compiled_recipes[key]=compiled
            n['recipe']=compiled['recipe'];n['geometry_revision']=compiled['revision']
            n['generator']={'id':n['recipe']['family'],'version':compiled['generator']}
            identity.update(recipe=n['recipe'],generator=n['generator'],geometry_revision=n['geometry_revision'])
            _require('asset' not in n,'Recipe is inline, not an arbitrary file reference')
        else:
            fmt=n.get('asset',{}).get('format')
            _require(fmt=='FreeCAD' or (fmt=='STEP' and n['kind']=='source-cad'),'Only native FreeCAD or isolated source STEP supported')
            path=_file(root,n['asset'])
            if fmt=='FreeCAD':native_metadata[key]=_cad_object(path,_text(n.get('object_ref')))
            else:
                _require(n.get('object_ref')=='whole-file','Source STEP uses whole-file identity')
                _require(path.stat().st_size<=16*1024*1024,'Source STEP too large')
                raw=path.read_bytes().strip()
                _require(raw.startswith(b'ISO-10303-21;') and raw.endswith(b'END-ISO-10303-21;'),'Invalid STEP exchange signature')
                identity['format']='STEP'
            if n['kind']=='source-cad':
                _require(n.get('authorship') in ('manual','imported','reference-fixture'),'Explicit CAD source authorship required')
                identity['authorship']=n['authorship']
            identity.update(asset_sha256=n['asset']['sha256'],object_ref=n['object_ref'])
        n['revision']=_digest(identity)
        by_id[key]=n
    relations=g.get('relations',[]);_require(isinstance(relations,list) and len(relations)<=64,'Too many relations')
    adjacency={k:[] for k in by_id};edges=set()
    for r in relations:
        kind=r.get('kind');a=r.get('source');b=r.get('target')
        _require(a in by_id and b in by_id and a!=b,'Unknown/self relation endpoint')
        _require((kind,a,b) not in edges,'Duplicate relation');edges.add((kind,a,b))
        expected={'parameterized-from':('source-cad','recipe'),'generated-from':('recipe','derived-cad')}
        _require(kind in expected and (by_id[a]['kind'],by_id[b]['kind'])==expected[kind],'Invalid implementation route')
        _text(r.get('basis'));_hash(r.get('source_revision'));_hash(r.get('target_revision'))
        r['status']='current' if r['source_revision']==by_id[a]['revision'] and r['target_revision']==by_id[b]['revision'] else 'stale'
        if kind=='generated-from' and r['status']=='current':
            _require(by_id[a]['units']==by_id[b]['units']=='mm' and by_id[a]['to_part']==by_id[b]['to_part'] and by_id[a]['coverage']==by_id[b]['coverage']=='whole-part','Current generated route requires common mm units, frame and whole-part coverage')
            metadata=native_metadata[b];compiled=compiled_recipes[a]
            _require(metadata.get('GeometryRevision')==compiled['revision'] and json.loads(metadata.get('CompactRecipe','null'))==compiled['recipe'],'Native generation metadata does not match current recipe')
            _require(json.loads(metadata.get('InterfacesJSON','null'))==compiled['interfaces'],'Native generation interfaces do not match recipe')
        adjacency[a].append(b)
    # The allowed kinds already make this a DAG. Keep derivation separate from
    # comparisons: comparisons are not edges granting substitution or proof.
    comparisons=g.get('comparisons',[]);_require(isinstance(comparisons,list) and len(comparisons)<=128,'Too many comparisons')
    seen=set();summaries=[];pairs=set()
    for c in comparisons:
        cid=_id(c.get('id'));_require(cid not in seen,'Duplicate comparison ID');seen.add(cid)
        a,b=c.get('left'),c.get('right');_require(a in by_id and b in by_id and a!=b,'Unknown comparison endpoints')
        _require(by_id[a]['kind']!='recipe' and by_id[b]['kind']!='recipe','Numerical solid comparisons require two CAD representations')
        _require(c.get('scope') in SCOPES,'Unsupported comparison scope')
        left,right=_hash(c.get('left_revision')),_hash(c.get('right_revision'))
        result=_report(_file(root,c.get('evidence',{})),left,right,c['scope'])
        stale=left!=by_id[a]['revision'] or right!=by_id[b]['revision']
        scope_matches=by_id[a]['coverage']==by_id[b]['coverage']=='whole-part'
        same_frame=by_id[a]['units']==by_id[b]['units'] and by_id[a]['to_part']==by_id[b]['to_part']
        status='stale' if stale else ('reported-equivalent' if result['equivalent'] else 'reported-different')
        if not stale:_require(scope_matches and same_frame,'Whole-part comparison requires common units/frame and coverage')
        summaries.append(dict(id=cid,left=a,right=b,status=status,scope=c['scope'],report=result,
            reason='Input revision changed; rerun comparison.' if stale else 'Recorded numerical comparison; local evidence, not signed certification.'))
        pairs.add(frozenset((a,b)))
    for a,b in itertools.combinations(by_id,2):
        if frozenset((a,b)) not in pairs:
            summaries.append(dict(id='unchecked-'+a+'-'+b,left=a,right=b,status='unchecked',scope=SCOPE,
                                  reason='No direct numerical comparison recorded. Derivation alone is not equivalence.'))
    reproductions=[]
    for edge in relations:
        if edge['kind']!='generated-from':continue
        recipe_id,derived_id=edge['source'],edge['target']
        sources=[r for r in relations if r['kind']=='parameterized-from' and r['target']==recipe_id]
        for source in sources:
            pair=frozenset((source['source'],derived_id))
            evidence=[c for c in summaries if frozenset((c['left'],c['right']))==pair]
            current=edge['status']==source['status']=='current'
            current_evidence=[c for c in evidence if c['status'] in ('reported-equivalent','reported-different')]
            status='recorded-reproduction' if current and current_evidence and all(c['status']=='reported-equivalent' for c in current_evidence) else 'not-established'
            if status=='recorded-reproduction' and not any(c['scope']==SCOPE for c in current_evidence):
                status='recorded-solid-reproduction'
            reproductions.append(dict(recipe=recipe_id,source=source['source'],derived=derived_id,status=status,
                                      scope=('Nominal solid only; interfaces not checked. ' if status=='recorded-solid-reproduction' else '')+'This parameter set only; numerical reference reproduction, not a general mathematical proof.'))
    g.update(comparison_summary=summaries,reproductions=reproductions,automatic_substitution_allowed=False,
             proof_scope='Finite reference comparisons only; no proof over all parameters or material physics.',
             canonical_rows_mutated=False)
    return g


def load_library(package_dir):
    """Read an administrator-selected catalog root; no request-supplied paths."""
    root=Path(package_dir).resolve()
    manifest=json.loads((root/'library.json').read_text())
    _require(manifest.get('schema')=='polari.part-implementation-library.v1','Unsupported library')
    rows=manifest.get('rows',{});files=manifest.get('groups',[])
    _require(isinstance(files,list) and len(files)<=256,'Library group limit exceeded')
    groups=[evaluate_group(json.loads(_file(root,asset).read_text()),rows=rows,package_dir=root) for asset in files]
    _require(len({g['id'] for g in groups})==len(groups),'Duplicate group IDs')
    return dict(ok=True,configured=True,groups=groups)
