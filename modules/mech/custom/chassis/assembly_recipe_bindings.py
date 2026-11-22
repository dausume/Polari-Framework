"""Add source-native and candidate detailed-recipe bindings to a new model revision."""
import copy,json
from pathlib import Path
from .process import require
from .checklist import digest
from .representation_bindings import bind


def validate_detail(data):
    if data.get('schema')=='polari.rail-module-candidate-recipe.v1':
        from .rail_module_recipe import validate
    elif data.get('schema')=='polari.idler-source-stack-recipe.v1':
        from .idler_stack_recipe import validate
    else:raise ValueError('Unsupported detailed recipe schema')
    validate(data)
    require(data['execution_ready'] is False and data['installed'] is False,'Candidate recipe cannot install parts')


def attach(output,store,rows,source_bindings,plan,tree,*,native_binding_overlay=None,detail_recipe_files=()):
    from .assembly_package import write,key
    output=Path(output);details={};seen=set()
    if native_binding_overlay:
        path=Path(native_binding_overlay);overlay=json.loads(path.read_text())
        require(overlay['canonical_rows_mutated'] is False and overlay['physical_qualification'] is False,'Invalid native overlay scope')
        for addition in overlay['bindings']:
            ref=addition['instance_ref'];require(ref in source_bindings and ref not in seen,'Unknown or duplicate native occurrence');seen.add(ref)
            binding=json.loads((output/source_bindings[ref]).read_text())
            require(not any(r['kind']=='native-cad' for r in binding['representations']),'Native overlay may only fill missing bindings')
            for rep in addition['binding']['representations']:
                rep=copy.deepcopy(rep);asset=rep['asset'];rep['asset']=store.import_file(path.parent/asset['path'],asset['sha256'],asset['format'])
                require(rep['kind']=='native-cad','Native overlay only')
                binding['representations'].append(rep)
            bind(rows,variant_ref=binding['variant_ref'],component_ref=binding['component_ref'],representations=binding['representations'],package_dir=output)
            write(output,source_bindings[ref],binding)
    nodes={n['id']:n for n in tree['nodes']};steps={s['id']:s for s in plan['steps']}
    # Capture original prerequisites before adding independently tracked children.
    base_requires={ref:list(s['requires']) for ref,s in steps.items()}
    for filename in detail_recipe_files:
        for data in json.loads(Path(filename).read_text()):
            validate_detail(data);ref=data['module_id'];require(ref not in details,'Duplicate detailed module identity')
            members=data['recipe']['part_refs'];require(set(members)<=set(source_bindings),'Recipe refers to unknown source parts')
            if data['schema']=='polari.rail-module-candidate-recipe.v1':
                axis=data['inputs']['mounting']['observation']['pair']['axis'].lower();parent=axis+'-rails';parent_step=axis+'-rail-modules';label=axis.upper()+' rail module '+data['inputs']['mounting']['rail']['instance_ref']
            else:parent='idlers';parent_step='idler-preassemblies';label=data['side']+' idler source stack candidate'
            require(parent in nodes and parent_step in steps,'Missing existing workflow parent')
            sid='detail-'+key(ref)[:24];nid='module-'+key(ref)[:24]
            require(sid not in steps and nid not in nodes,'Detailed workflow identity collision')
            newstep=copy.deepcopy(steps[parent_step]);newstep.update(id=sid,label=label,requires=base_requires[parent_step],coverage='candidate detailed recipe; execution evidence unresolved',simulation_evidence=None)
            plan['steps'].append(newstep);steps[sid]=newstep;steps[parent_step]['requires'].append(sid)
            node=dict(id=nid,label=label,step_refs=[sid],children=[],prepared_step_ref=sid,installed_step_refs=[],source_scope_directory_refs=nodes[parent]['source_scope_directory_refs'],binding_role='Candidate recipe membership; no BOM ownership change',composition_node_ref=None,detailed_recipe_ref=ref,candidate_member_refs=members)
            tree['nodes'].append(node);nodes[nid]=node;nodes[parent]['children'].append(nid)
            record=dict(module_id=ref,parent_node_ref=parent,node_ref=nid,step_ref=sid,definition=data)
            details[ref]=write(output,'definitions/recipes/'+key(ref)+'.json',record)
    pending=list(plan['steps']);ordered=[];done=set()
    while pending:
        ready=next((s for s in pending if set(s['requires'])<=done),None)
        require(ready is not None,'Detailed recipe dependency cycle or missing prerequisite')
        ordered.append(ready);done.add(ready['id']);pending.remove(ready)
    plan['steps']=ordered
    tree['plan_sha256']=digest(plan)
    if details:tree['granularity']='Independent candidate rail-module and idler-stack preparation children; original integration milestones retained'
    return details


def check_details(model,read,plan,tree,bindings):
    nodes={n['id']:n for n in tree['nodes']};steps={s['id']:s for s in plan['steps']}
    referenced={n['detailed_recipe_ref'] for n in tree['nodes'] if n.get('detailed_recipe_ref')}
    require(referenced==set(model.get('detailed_recipe_index',{})),'Detailed recipe index incomplete')
    for ref,path in model.get('detailed_recipe_index',{}).items():
        record=read(path);data=record['definition'];validate_detail(data)
        require(record['module_id']==data['module_id']==ref,'Detailed module identity mismatch')
        require(record['node_ref'] in nodes and record['step_ref'] in steps,'Detailed workflow refs missing')
        node=nodes[record['node_ref']]
        require(node['detailed_recipe_ref']==ref and node['candidate_member_refs']==data['recipe']['part_refs'],'Detailed members changed')
        require(set(node['candidate_member_refs'])<=set(bindings),'Unbound detailed member')
        require(node['step_refs']==[record['step_ref']] and node['id'] in nodes[record['parent_node_ref']]['children'],'Detailed hierarchy mismatch')
