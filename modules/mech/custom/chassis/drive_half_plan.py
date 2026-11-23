"""Manual-backed A/B drive half joining plan, with unresolved physical gates."""
import copy
import hashlib
import json
from pathlib import Path
from . import process
from .reviewed_roles import apply_roles

# Explicit physical occurrences, not labels or suffix-nearest matching.
HALVES = {
 'A': [('22726/20887/20618/20560/20513/20511',2452886),('22726/20887/20618/20560/20513/20512',2452887)],
 'B': [('22726/20887/20619/20616/20570/20569',2452917),('22726/20887/20619/20616/20570/20568',2452916)]}


def _pinned(path, expected):
    raw=Path(path).read_bytes()
    process.require(hashlib.sha256(raw).hexdigest()==expected,'report hash mismatch')
    return json.loads(raw)


def build(bundle, review_dir, review_manifest_sha256, *, fastener_report_path,
          fastener_report_sha256, grip_report_path, grip_report_sha256):
    roles=apply_roles(bundle,review_dir,review_manifest_sha256)
    review=json.loads((Path(review_dir)/'HEATSET-USE-REVIEW.json').read_text())
    fastener=_pinned(fastener_report_path,fastener_report_sha256)
    grip=_pinned(grip_report_path,grip_report_sha256)
    process.require(fastener['units']=='mm' and fastener['dimension_tables']['ISO7380-1def']['s_mean']==2.03,
                    'unexpected socket table/units')
    item=fastener['items']['iso7380-1-M3x30']
    process.require(item['workbench_type']=='ISO7380-1' and item['diameter']=='M3'
                    and item['nominal_length_mm']==30,'wrong fastener candidate')
    process.require(grip['units']=='mm' and grip['source_inventory_sha256']==review['evidence_inputs']['late-support-assets/INVENTORY.json'],
                    'grip source mismatch')
    bykey={x['source_occurrence_key']:x for x in bundle['geometry_bindings']}
    rolemap={x['source_occurrence_key']:x for x in roles['bindings']}
    uses=[x for x in review['heatset_uses'] if x['manual_pages'] in ([72],[78])]
    process.require(len(uses)==4,'expected four source half connectors')
    matchmap={(x['screw_occurrence'],x['insert_occurrence']):x for x in grip['coaxial_matches']}
    operations=[];initial={};parts=[];contexts={};requirements=[]
    for drive,page in [('A',72),('B',78)]:
        prefix='voron.v02.drive-half.'+drive
        selected=[x for x in uses if x['manual_pages']==[page]]
        process.require(len(selected)==2,'two connectors per drive required')
        keys=[]
        for key,pd in HALVES[drive]:
            process.require(bykey[key]['source_pd']==pd,'printed half source identity mismatch');keys.append(key)
        pairs=[]
        for use in selected:
            sk,ik=use['screw']['occurrence_key'],use['insert']['occurrence_key']
            process.require(rolemap[sk]['effective_asset_role']=='drive-half-connector-screw','connector role mismatch')
            for key,rec in [(sk,use['screw']),(ik,use['insert'])]:
                process.require(bykey[key]['source_pd']==rec['source_pd'],'source receiver identity mismatch');keys.append(key)
            process.require((sk,ik) in matchmap and matchmap[sk,ik]['coaxial'] is True,'missing native receiver axis evidence')
            pairs.append({'screw_ref':bykey[sk]['instance_ref'],'heatset_ref':bykey[ik]['instance_ref'],
                          'source_axis_evidence':copy.deepcopy(matchmap[sk,ik]),
                          'usable_engagement_mm':None,'engagement_acceptance':'unverified; outer insert coverage is not an acceptance criterion'})
        refs=[bykey[k]['instance_ref'] for k in keys];parts.extend(refs)
        image=next(x for x in review['manual']['page_images'] if x['page']==page)
        evidence={'manual_page':page,'manual_sha256':review['manual']['sha256'],'page_image':copy.deepcopy(image),
                  'review_manifest_sha256':review_manifest_sha256,'grip_report_sha256':grip_report_sha256}
        gate_names=['thermal-installation','upper-bearing-stack-preparation','half-seat-path','driver-access','thread-engagement']
        gates={g:prefix+'.evidence.'+g for g in gate_names}
        for g,id_ in gates.items():requirements.append({'id':id_,'kind':g,'status':'unverified','report_ref':None})
        initial.update({prefix+'.preparation-plan':'unresolved',prefix+'.halves-position-plan':'unplanned',prefix+'.connector-plan':'unplanned'})
        prepare=prefix+'.prepare';position=prefix+'.position';engage=prefix+'.engage'
        operations.append({'id':prepare,'kind':'prepare','requires':[],'part_refs':refs,
            'preconditions':{prefix+'.preparation-plan':'unresolved'},'effects':{prefix+'.preparation-plan':'documented-unverified'},
            'evidence':dict(evidence,earlier_manual_pages=[69,70,71] if drive=='A' else [75,76,77]),
            'required_evidence':[], 'description':'Record unresolved lower heatset installation and upper bearing-stack preparation; does not install or qualify either.'})
        operations.append({'id':position,'kind':'position','requires':[prepare],'part_refs':refs,
            'preconditions':{prefix+'.preparation-plan':'documented-unverified'},'effects':{prefix+'.halves-position-plan':'planned'},
            'evidence':copy.deepcopy(evidence),'required_evidence':[gates[g] for g in gate_names[:3]],
            'description':'Plan seating the prepared upper/lower drive halves; source final poses are reference metadata, not an insertion path.'})
        operations.append({'id':engage,'kind':'engage','requires':[position],'part_refs':refs,
            'preconditions':{prefix+'.halves-position-plan':'planned'},'effects':{prefix+'.connector-plan':'planned'},
            'evidence':copy.deepcopy(evidence),'required_evidence':[gates['driver-access'],gates['thread-engagement']],
            'description':'Plan two M3x30 drive-half connectors into their lower heatsets; no angle, torque, travel or physical completion assigned.'})
        contexts[drive]={'lower_half_ref':refs[0],'upper_half_ref':refs[1],'screw_receiver_pairs':pairs,
                         'source_instances':[{'instance_ref':bykey[k]['instance_ref'],'source_occurrence_key':k,'source_pd':bykey[k]['source_pd'],
                                              'source_world_matrix_rowmajor':copy.deepcopy(bykey[k]['source_matrix_rowmajor']),
                                              'pose_qualification':'Original source final pose only; not a zero-engagement or collision-free installation pose'} for k in keys],
                         'manual_page':page,'lower_heatsets_scope':'Only the two drive-half receiver inserts per lower half are included; third lower insert is outside this operation.',
                         'source_subset_counts':{'printed_halves':2,'M3x30':2,'receiver_heatsets':2},
                         'driver_trajectory':None,'screw_turn_angle_rad':None,'zero_engagement_pose':None}
    recipe={'schema':process.SCHEMA,'assembly_ref':bundle['rows']['MechAssembly'][0]['name'],'part_refs':parts,
            'initial_facts':initial,'operations':operations}
    process.validate(recipe)
    process.require(len(set(parts))==12,'expected twelve existing source instances')
    return {'schema':'polari.drive-half-plan.v1','recipe':recipe,'drives':contexts,
            'physical_evidence_requirements':requirements,
            'tools':[{'id':'nominal-2mm-AF-hex-driver','across_flats_mm':2.0,'quantity_in_assembly':None,
                      'selection_basis':'Nominal 2mm tool-selection inference from pinned ISO7380-1 M3 table socket s_mean2.03mm; not a source socket fit measurement.',
                      'table_socket_mean_af_mm':2.03,'fastener_report_sha256':fastener_report_sha256,
                      'source_socket_fit_verified':False,'trajectory':None}],
            'source_binding':{'upstream_sha256':bundle['source']['upstream_master_sha256'],
                              'source_inventory_sha256':grip['source_inventory_sha256'],
                              'review_manifest_sha256':review_manifest_sha256,'grip_report_sha256':grip_report_sha256,
                              'fastener_report_sha256':fastener_report_sha256},
            'new_instances':0,'new_procurement_quantity':0,'physical_completion_verified':False,
            'limits':['Only two drive-half joining operations; motor mounting and frame attachment excluded.',
                      'Source smooth shanks and insert bores do not define manufactured usable thread engagement.',
                      '2.8mm nominal outer-span overlap is evidence, not a minimum engagement criterion or failure threshold.',
                      'No thermal process, half seating path, tool access, thread phase, torque or preload qualified.']}
