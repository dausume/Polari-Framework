"""Opt-in exact-source corner row bindings; no live manager writes.

Meshes already occupy whole-printer coordinates. Identity instance transforms
are intentional; source placements remain evidence, never reapplied to meshes.
No inferred joints, ground, materials, mathematical shapes or installed screw.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

ASSEMBLY='voron-v02-source-corner'
NAMES=('Part__Feature011','Part__Feature010','Part__Feature001')
SCHEMA='polari.source-corner-rows.v1'


def _j(x):return json.dumps(x,sort_keys=True,allow_nan=False)
def _sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def _require(c,msg):
    if not c:raise ValueError(msg)


def resolve_part_refs(recipe,rows):
    """Resolve recipe references against actual assembly/member rows, fail closed."""
    if 'rows' in rows:rows=rows['rows']
    def table(cls):
        rr=rows.get(cls,[]);names=[r['name'] for r in rr]
        _require(len(names)==len(set(names)),'duplicate '+cls+' names')
        return {r['name']:r for r in rr}
    assemblies=table('MechAssembly');instances=table('MechPartInstance')
    nodes=table('CompositionNode');components=table('PartComponentDefinition')
    ref=recipe['assembly_ref'];_require(ref in assemblies,'unknown assembly_ref')
    node=nodes.get(assemblies[ref]['node_ref']);_require(node is not None,'missing canonical composition node')
    members=json.loads(node['members_json'])
    member_refs={m['ref'] for m in members if m['kind']=='component'}
    refs=recipe['part_refs'];_require(isinstance(refs,list) and all(isinstance(r,str) and r for r in refs),'part_refs must be nonempty reference strings in a list')
    _require(len(refs)==len(set(refs)),'duplicate part_refs')
    for op in recipe.get('operations',[]):
        _require(set(op['part_refs'])<=set(refs),'operation uses undeclared part_ref')
    resolved=[]
    for name in refs:
        _require(name in instances,'unknown installed part_ref: '+name)
        inst=instances[name];_require(inst['assembly_ref']==ref,'part belongs to different assembly')
        _require(inst['component_ref'] in components and inst['component_ref'] in member_refs,'part component absent from canonical BOM')
        resolved.append(inst)
    return resolved


def build(source_dir):
    source=Path(source_dir).resolve();occ_path=source/'OCCURRENCES.json';datum_path=source/'corner/DATUMS.json'
    document=json.loads(occ_path.read_text());datums=json.loads(datum_path.read_text())
    _require(document['length_unit']=='mm','source units must be mm')
    records=document['occurrences'];names=[r['name'] for r in records]
    _require(len(names)==len(set(names)),'duplicate FreeCAD source object names')
    indexed={r['name']:r for r in records}
    _require({r['name'] for r in datums['source_objects']}==set(NAMES),'corner source selection changed; explicit review required')
    rows={k:[] for k in ['MechAssembly','CompositionNode','PartComponentDefinition','MechPartVariant','MechPartInstance']}
    bindings=[];members=[]
    for name in NAMES:
        _require(name in indexed,'missing source occurrence '+name);r=indexed[name]
        _require(r.get('valid') is True,'invalid source geometry '+name)
        mesh=r['mesh'];_require(mesh['units']=='mm','mesh units must be mm')
        _require(mesh['coordinates']=='whole-printer source frame; object global placement already applied','mesh frame not recognized')
        path=(source/mesh['path']).resolve();_require(path.is_relative_to(source),'mesh path escapes source package')
        _require(path.is_file() and _sha(path)==mesh['sha256'],'missing or changed source mesh')
        pose=r['placement_global'];q=pose['quaternion_xyzw'];xyz=pose['translation_mm']
        _require(len(q)==4 and len(xyz)==3 and all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in q+xyz),'invalid source pose')
        _require(abs(sum(x*x for x in q)-1)<1e-8,'source quaternion not normalized')
        inst=ASSEMBLY+'-'+name;component='pc-'+inst;variant='voron-v02-source-geometry-'+name
        note='Exact pinned source occurrence geometry; imported label is evidence only. Geometry family, material and stock mapping unassessed.'
        rows['MechPartVariant'].append(dict(name=variant,family_ref='',size_key=name,designation='Source geometry '+name,
             dims_json='{}',interfaces_json='[]',mass_g=-1,mass_g_basis='undetermined',item_ref='',notes=note,
             provenance_id=document['source_sha256']))
        rows['PartComponentDefinition'].append(dict(name=component,shape_ref='',shape_units='mm',material_ref='',quantity=1,notes=note))
        rows['MechPartInstance'].append(dict(name=inst,assembly_ref=ASSEMBLY,variant_ref=variant,component_ref=component,
             placement_json=_j({'origin':[0,0,0],'rotation':[1,0,0,0],'placement_basis':'given'}),
             quantity_role='body',quantity=1,material_option_ref='',notes='Identity render placement for world-space mesh. Source pose is in geometry_bindings; do not apply twice.'))
        members.append(dict(ref=component,kind='component',quantity=1))
        bindings.append(dict(instance_ref=inst,variant_ref=variant,source_object_name=name,source_label=r['label'],
             source_label_path=r.get('label_path'),mesh=mesh,mesh_absolute_path=str(path),source_placement_global=pose,
             source_pose_as_mech_convention={'origin':xyz,'rotation':[q[3],q[0],q[1],q[2]]},
             source_placement_local=r['placement_local'],source_placement_validation=r.get('placement_validation'),
             placement_policy='world-space mesh + identity instance; source pose metadata only',
             solid_count_geometry_metadata_only=r['solids'],physical_occurrence_quantity=1,
             quantity_basis='One explicitly selected beam occurrence, independent of BRep solid count.',
             exact_source_geometry=True,nominal_catalogue_match=None,source_definition_local_bounds_mm=r.get('definition_local_bounds_mm')))
    rows['CompositionNode'].append(dict(name=ASSEMBLY+'-node',members_json=_j(members),notes='Three selected source beam occurrences only, not complete chassis procurement BOM.'))
    rows['MechAssembly'].append(dict(name=ASSEMBLY,kind='frame',node_ref=ASSEMBLY+'-node',ground_instance='',
         parameters_json=_j({'geometry_coordinate_policy':'world-mesh-identity','source_sha256':document['source_sha256']}),
         notes='Source placement snapshot; grounding and joints unspecified. Not an assembled/fastened physics model.'))
    result={'schema':SCHEMA,'rows':rows,'geometry_bindings':bindings,
       'source':{'occurrences_path':str(occ_path),'occurrences_sha256':_sha(occ_path),'datums_path':str(datum_path),'datums_sha256':_sha(datum_path),'source_step_sha256':document['source_sha256']},
       'candidates_not_installed':[{'id':ASSEMBLY+'-candidate-screw','installed_quantity':None,'source_status':datums['target_screw'],
          'placement_status':datums['screw_placement_status'],'provisional_screw_placement':datums.get('provisional_screw_placement'),
          'basis':'Separate planned/derived candidate. Not a source occurrence, member, instance, joint or procurement count.'}],
       'unresolved':['Catalogue family_ref deliberately empty pending exact source-family binding; variants are occurrence geometry identities, not validated orderable catalogue entries.',
          'No MathShapeDefinition is invented: component shape_ref empty; mesh binding is sidecar evidence.',
          'No ground/joints/retention/material/stock inferred. Do not run physical assembly acceptance without these bindings.',
          'Source actual pose retained separately; replacement local geometry requires explicit datum conversion.']}
    resolve_part_refs({'assembly_ref':ASSEMBLY,'part_refs':[i['name'] for i in rows['MechPartInstance']]},rows)
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--source-dir',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    result=build(a.source_dir);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':main()
