"""Conservative display staging and prepared-mesh identity contracts."""
import json
from pathlib import Path
from collections import Counter
from contracts import read,sha,verified


def load_frame(root):
    directory=Path(root)/'frame-source';hashes=read(directory/'SHA256.json')
    for name,digest in hashes.items():verified(directory,name,digest)
    package=read(directory/'ROWS.json');inventory=read(directory/'INVENTORY.json')
    if package['schema']!='polari.stationary-frame-source-rows.v1' or inventory['length_unit']!='mm':raise ValueError('Frame schema/units mismatch')
    bindings=package['geometry_bindings'];assets=inventory['assets']
    if len(bindings)!=19 or len({b['instance_ref'] for b in bindings})!=19:raise ValueError('Occurrence inventory mismatch')
    instances={r['name']:r for r in package['rows']['MechPartInstance']}
    if set(instances)!={b['instance_ref'] for b in bindings}:raise ValueError('Frame instance binding mismatch')
    for b in bindings:
        instance=instances[b['instance_ref']];pose=json.loads(instance['placement_json'])
        if pose['origin']!=[0,0,0] or pose['rotation']!=[1,0,0,0] or instance['quantity']!=1:raise ValueError('Frame pose/quantity mismatch')
        if b['mesh']['units']!='mm' or 'already applied' not in b['mesh']['coordinates']:raise ValueError('Frame meshes require world mm coordinates')
        if b['reusable_model_status']!='source-geometry-only; generated preparation and catalogue identity not bound':raise ValueError('Prepared substitution refused')
    return package,inventory


def validate_stage(stage,known):
    assigned=set(stage['visible_source_instances'])
    if not assigned<=known:raise ValueError('Unknown staged occurrence')
    for ambiguity in stage['ambiguous_membership']:
        candidates=set(ambiguity['candidate_instances'])
        if not candidates<=known or not candidates:raise ValueError('Invalid ambiguity candidates')
        if ambiguity['resolved_instances'] or candidates & assigned:raise ValueError('Ambiguous membership cannot be assigned')
    if stage['trajectory'] is not None or stage['collision_verified']:raise ValueError('Display stages cannot assert physical motion')


def stage_plan(root,manual):
    root=Path(root);package,inventory=load_frame(root);roadmap=read(root/'process/ASSEMBLY-ROADMAP.json')
    if roadmap['schema']!='polari.assembly-manual-roadmap.v1' or sha(manual)!=roadmap['manual_sha256']:raise ValueError('Manual provenance mismatch')
    groups={}
    for b in package['geometry_bindings']:
        groups.setdefault((b['assembly_stage'],b['manual_preparation_designation']),[]).append(b['instance_ref'])
    early=lambda letter:groups.get(('early-frame',letter),[])
    allrefs={b['instance_ref'] for b in package['geometry_bindings']};visible=set();stages=[];previous=None
    def append(op,add=(),ambiguities=(),external=()):
        nonlocal previous
        visible.update(add)
        stage=dict(id=op['id'],pages=op['pages'],description=op['description'],requires=[] if previous is None else [previous],
            external_prerequisites=list(external),visible_source_instances=sorted(visible),ambiguous_membership=list(ambiguities),
            trajectory=None,collision_verified=False,mode='appearance at final source poses; not installation',
            manual_counts_observed=op.get('explicit_counts',{}),installed_hardware=[],hardware_count_policy='observations/reservations only; never converted to installed quantity',
            preparation_policy='manual requirement only; source geometry unchanged',frame=1+24*len(stages))
        validate_stage(stage,allrefs);stages.append(stage);previous=stage['id']
    def uncertain(candidates,count,reason):return dict(candidate_instances=candidates,required_count=count,resolved_instances=[],reason=reason)
    for op in roadmap['operations']:
        ident=op['id'];add=[];ambiguous=[];external=[]
        if ident=='y-rails':ambiguous=[uncertain(early('E'),2,'Two of four E beams; chapter text alone does not bind source occurrence IDs')]
        if ident=='z-rails':add=early('C');external=['Rails and nut carriers absent from nineteen-part source selection']
        if ident in ('rear-crossmembers','rear-preload'):
            ambiguous=[uncertain(early('B'),2,'Three early B occurrences; rear upper/lower assignment not established by this consumer')]
        if ident=='temporary-square':
            ambiguous=[uncertain(early('H'),2,'Temporary squaring pose differs from final source context; do not show a fabricated trajectory')]
        if ident=='side-members':add=early('E')+early('H');external=['Rear subassembly and reserved hardware require manual completion; display is conditional']
        if ident=='front-lower':ambiguous=[uncertain(early('B'),1,'Front lower B occurrence not resolved from chapter text alone')]
        if ident=='close-frame':add=[b['instance_ref'] for b in package['geometry_bindings'] if b['assembly_stage']=='early-frame'];external=['Nut audit','Deck and rear subassembly completion not represented by source geometry']
        if ident=='top-hat-frame':
            supports=[b['instance_ref'] for b in package['geometry_bindings'] if b['assembly_stage']=='gantry-support-before-upper-braces']
            braces=[b['instance_ref'] for b in package['geometry_bindings'] if b['assembly_stage']=='late-stationary-upper-brace']
            append(dict(id='upper-support-context',pages=[68,120],description='Four source printed supports shown as final context before late braces; exact installation step unresolved'),supports,external=['Drive/idler subassemblies, rails and moving gantry outside selection','Exact support installation page unresolved; range is a dependency window'])
            append(dict(id='late-upper-braces',pages=[121,123],description='Two B upper braces, supported by corrected source reconciliation and pinned manual'),braces,external=['Printed support subassemblies complete','Preload/fastener steps require manual; no installed hardware inferred'])
        if ident.startswith(('bed-','top-hat-')) or ident in ('deck','z-endstop','rail-nut-carriers'):external.append('Operation includes geometry outside stationary source selection')
        append(op,add,ambiguous,external)
    if visible!=allrefs:raise ValueError('Final stage omits source occurrence')
    return dict(schema='polari.blender-chassis-stages/1',stages=stages,final_source_instances=sorted(allrefs),
        source_hashes={'manual':sha(manual),'roadmap':sha(root/'process/ASSEMBLY-ROADMAP.json'),'frame_rows':sha(root/'frame-source/ROWS.json'),'frame_inventory':sha(root/'frame-source/INVENTORY.json')},
        stage_counts=dict(Counter(b['assembly_stage'] for b in package['geometry_bindings'])),
        roadmap_correction='Elevated B warning superseded by frame-source reconciliation v2: two late braces at original source poses',
        quantity_authority='CompositionNode.members_json; reservations and audit counts are not added',physical_completion_verified=False)


def validate_prepared_binding(asset,binding,occurrence,designation):
    if asset['units']!='mm' or asset['coordinates']!='source-definition-local':raise ValueError('Prepared frame/units mismatch')
    if Path(asset['path']).suffix!='.ply' or asset['precision']!='float64':raise ValueError('Only indexed float64 PLY accepted for this display')
    if binding['manual_designation']!=designation or occurrence['manual_preparation_designation']!=designation:raise ValueError('Variant substitution refused')
    if binding['product_definition']!=occurrence['source_product_definition'] or binding['occurrence_key']!=occurrence['source_occurrence_key']:raise ValueError('Source identity mismatch')
    if occurrence['placement_policy']!='world-space mesh + identity instance; source pose metadata only':raise ValueError('Unknown occurrence frame')
