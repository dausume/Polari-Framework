"""Opt-in19-part stationary source snapshot, not a complete chassis assembler.

World-space mesh bindings use identity instance transforms. Original poses are
metadata only. Source product occurrences, not BRep solids, define quantities.
"""
import argparse
import json
import math
from pathlib import Path
from .corner_rows import _j, _sha, _require, resolve_part_refs

SCHEMA='polari.stationary-frame-source-rows.v1'
ASSEMBLY='voron-v02-stationary-frame-source'
SUPPORT_DEFINITIONS={2452887,2452916,2452940,2452955}
SOURCE_SHA='f53f595c547547cdfb0e1891052a855d045b08de872c0a5b1cdb92defba5d6bf'


def _bound_file(root,record):
    path=(root/record['path']).resolve()
    _require(path.is_relative_to(root),'source package path escapes package')
    _require(path.is_file() and _sha(path)==record['sha256'],'missing or changed package asset')
    return path


def build(package_dir):
    root=Path(package_dir).resolve();inventory_path=root/'INVENTORY.json'
    inv=json.loads(inventory_path.read_text())
    _require(inv.get('schema')=='polari.stationary-frame-source-inventory.v1','unknown inventory schema')
    _require(inv.get('source_step_sha256')==SOURCE_SHA and inv.get('length_unit')=='mm','source hash or units changed')
    recon=json.loads(_bound_file(root,inv['beam_reconciliation']).read_text())
    selection=json.loads(_bound_file(root,inv['support_selection']).read_text())
    expected_beams={b['source_occurrence_key']:b for b in recon['beams'] if b['scope']=='stationary-frame'}
    expected_supports={b['occurrence_key']:b for b in selection if b['step_product_definition'] in SUPPORT_DEFINITIONS}
    _require(len(expected_beams)==15 and len(expected_supports)==4,'expected15 beams and4 source support occurrences')
    assets=inv['assets'];keys=[a['source_occurrence_key'] for a in assets];ids=[a['id'] for a in assets]
    _require(len(keys)==19 and len(set(keys))==19 and len(set(ids))==19,'duplicate or missing physical source occurrences')
    _require(set(keys)==set(expected_beams)|set(expected_supports),'selected source occurrence set mismatch')
    rows={k:[] for k in ('MechAssembly','CompositionNode','PartComponentDefinition','MechPartVariant','MechPartInstance')}
    bindings=[];members=[];variants={};stage_counts={}
    for asset in assets:
        key=asset['source_occurrence_key'];pd=asset['source_product_definition'];beam=key in expected_beams
        expected=expected_beams[key] if beam else expected_supports[key]
        _require(pd==expected['source_product_definition'] if beam else pd==expected['step_product_definition'],'source definition mismatch')
        expected_stage=expected['assembly_stage'] if beam else 'gantry-support-before-upper-braces'
        _require(asset['assembly_stage']==expected_stage,'assembly stage mismatch')
        expected_label=expected['source_label'] if beam else expected['label_path'][-1]
        _require(asset['source_label']==expected_label,'source label mismatch')
        _require(asset['kind']==('beam' if beam else 'printed-support'),'physical part category mismatch')
        if beam:_require(asset['manual_designation']==expected['manual_designation'],'manual preparation designation mismatch')
        _require(asset.get('valid') is True and asset.get('physical_occurrence_quantity')==1 and not isinstance(asset.get('physical_occurrence_quantity'),bool),'source quantity or validity unconfirmed')
        solids=asset.get('solid_count');_require(isinstance(solids,int) and not isinstance(solids,bool) and solids>=1,'invalid geometric solid count')
        mesh=asset['mesh'];_require(mesh['units']=='mm' and mesh['coordinates']=='whole-printer source frame; object global placement already applied','wrong mesh units/frame')
        _bound_file(root,mesh)
        pose=asset['source_placement_global'];q=pose['quaternion_xyzw'];xyz=pose['translation_mm']
        _require(len(q)==4 and len(xyz)==3 and all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in q+xyz),'invalid pose')
        _require(abs(sum(v*v for v in q)-1)<1e-8,'unnormalized quaternion')
        identity='pd'+str(pd)+'-occ'+key.replace('/','-');_require(asset['id']==identity,'source identity key mismatch')
        instance=ASSEMBLY+'-'+identity;component='pc-'+instance;variant=ASSEMBLY+'-pd'+str(pd)
        if pd not in variants:
            variants[pd]=variant
            rows['MechPartVariant'].append(dict(name=variant,family_ref='',size_key='source-pd-'+str(pd),designation=asset['source_label'],dims_json='{}',interfaces_json='[]',mass_g=-1,mass_g_basis='undetermined',item_ref='',notes='Original source geometry identity; reusable generated/catalogue variant matching unassessed. No material or preparation certification.',provenance_id=SOURCE_SHA))
        rows['PartComponentDefinition'].append(dict(name=component,shape_ref='',shape_units='mm',material_ref='',quantity=1,notes='One confirmed physical source product occurrence; mesh binding is sidecar evidence.'))
        rows['MechPartInstance'].append(dict(name=instance,assembly_ref=ASSEMBLY,variant_ref=variant,component_ref=component,placement_json=_j({'origin':[0,0,0],'rotation':[1,0,0,0],'placement_basis':'given'}),quantity_role='body',quantity=1,material_option_ref='',notes='Identity instance for world-space source mesh; never reapply source pose.'))
        members.append(dict(ref=component,kind='component',quantity=1))
        stage_counts[expected_stage]=stage_counts.get(expected_stage,0)+1
        bindings.append(dict(instance_ref=instance,variant_ref=variant,source_occurrence_key=key,source_product_definition=pd,source_label=asset['source_label'],source_object_name=asset['source_object_name'],mesh=mesh,source_placement_global=pose,source_pose_as_mech_convention={'origin':xyz,'rotation':[q[3],q[0],q[1],q[2]]},placement_policy='world-space mesh + identity instance; source pose metadata only',physical_occurrence_quantity=1,solid_count_geometry_metadata_only=solids,assembly_stage=expected_stage,manual_preparation_designation=asset.get('manual_designation'),reusable_model_status='source-geometry-only; generated preparation and catalogue identity not bound',bounds_global_mm=asset['bounds_global_mm'],quantity_basis='Confirmed original STEP product occurrence; independent of solid count.'))
    _require(stage_counts=={'early-frame':13,'late-stationary-upper-brace':2,'gantry-support-before-upper-braces':4},'expected13early/2late/4support stage counts')
    rows['CompositionNode'].append(dict(name=ASSEMBLY+'-node',members_json=_j(members),notes='19selected stationary source physical parts; no hardware quantities inferred.'))
    rows['MechAssembly'].append(dict(name=ASSEMBLY,kind='frame',node_ref=ASSEMBLY+'-node',ground_instance='',parameters_json=_j({'source_step_sha256':SOURCE_SHA,'geometry_coordinate_policy':'world-mesh-identity','scope':'15beams+4printed-supports'}),notes='Source placement snapshot only. No joints, grounding, retention, material or complete-assembly acceptance.'))
    resolve_part_refs({'assembly_ref':ASSEMBLY,'part_refs':[r['name'] for r in rows['MechPartInstance']]},rows)
    return {'schema':SCHEMA,'rows':rows,'geometry_bindings':bindings,'source':{'inventory_path':'INVENTORY.json','inventory_sha256':_sha(inventory_path),'beam_reconciliation':inv['beam_reconciliation'],'support_selection':inv['support_selection'],'source_step_sha256':SOURCE_SHA},'stage_counts':stage_counts,'physical_part_count':19,'variant_definition_count':len(variants),'path_policy':'All mesh/provenance paths relative to package directory; source pose is metadata, not an additional transform.','unresolved':['Fasteners, nuts, rails and remaining printed/hardware parts are outside this snapshot; quantities are unknown, not zero.','Source geometry variants are not validated catalogue or prepared-part bindings.','No inferred joints, grounding, mathematical shapes, retention, materials or complete assembly claim.']}


def main():
    p=argparse.ArgumentParser();p.add_argument('--package-dir',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    result=build(a.package_dir);Path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
