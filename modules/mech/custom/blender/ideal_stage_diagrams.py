"""Pinned ideal constraint activation diagrams; graph freedoms are not raw mobility."""
import csv,importlib,json,math,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from contracts import read,sha,verified
ROOT=Path.home()/'collab/chassis-20261118';SOURCE=ROOT/'ideal-frame-stages';OUT=ROOT/'econ-ideal-frame/stage-series-13a255bf'
MANIFEST='9b08b1e5c4ea17318e5d0e1c895cdd5a1e571e25c1b9d92c3c2fdc84e4e8c227'
STAGES='9e484ca0eaddbbf37231a53064d8e42d796605e2d91fb09d2e376bc4c2e13f87'
COMMIT='13a255bff87168a33228e7d652d46126ba73de57'
def write(name,data):(OUT/name).write_text(json.dumps(data,indent=2)+'\n')
def frozen():
    result={}
    for name in ['econ-canonical123','econ-canonical131','econ-frame-staging','econ-drive-half-planning','econ-H12-review','econ-frame-axis-review','econ-ideal-frame']:
        folder=ROOT/name;result[name]={'ARTIFACTS.json':sha(folder/'ARTIFACTS.json')}
        for path,entry in read(folder/'ARTIFACTS.json')['files'].items():
            pin=entry['sha256'] if isinstance(entry,dict) else entry;verified(folder,path,pin);result[name][path]=pin
    return result

def main():
    OUT.mkdir(parents=True,exist_ok=True);before=frozen()
    assert sha(SOURCE/'MANIFEST.json')==MANIFEST and sha(SOURCE/'STAGES.json')==STAGES
    for name,pin in read(SOURCE/'MANIFEST.json')['files'].items():verified(SOURCE,name,pin)
    data=read(SOURCE/'STAGES.json');provenance=read(OUT/'root-reference/PROVENANCE.json');assert provenance['commit']==COMMIT
    for name,pin in provenance['files'].items():verified(OUT/'root-reference',name,pin)
    sys.path.insert(0,str(OUT/'root-reference'));helper=importlib.import_module('mech.custom.chassis.ideal_frame_stages')
    assert Path(helper.__file__).resolve().is_relative_to((OUT/'root-reference').resolve())
    paths={'context':ROOT/'frame-hardware-rows/ROWS.json','audit':ROOT/'early-frame-joint-audit/JOINT-AUDIT.json','plan':ROOT/'frame-joint-plan/PLAN.json','ideal':ROOT/'ideal-frame-constraints/SCENARIO.json'}
    kwargs={}
    for key,path in paths.items():kwargs[key+'_path']=path;kwargs[key+'_sha256']=data['input_hashes'][key]
    assert helper.build_pinned(**kwargs)==data
    ideal=read(paths['ideal']);plan=read(paths['plan']);stages=data['stages'];assert len(stages)==24
    assert [s['operation_ref'] for s in stages[1:]]==[op['id'] for op in plan['recipe']['operations']]
    assert data['physical_evidence_requirements']==plan['physical_evidence_requirements'] and len(data['physical_evidence_requirements'])==90
    assert all(e['status']=='unverified' and e['report_ref'] is None for e in data['physical_evidence_requirements'])
    assert data['unplaced_fastener_requirements']==plan['unplaced_fastener_requirements'] and len(data['unplaced_fastener_requirements'])==14
    assert not data['physical_completion_verified'] and not data['physics_ready']
    refs=[b['instance_ref'] for b in ideal['geometry_bindings']];joints={j['name']:j for j in ideal['rows']['MechJoint']};ground=ideal['rows']['MechAssembly'][0]['ground_instance']
    assert len(refs)==13 and len(joints)==18
    partitions=[];checks=[];loops=[];active=[]
    for index,s in enumerate(stages):
        assert s['index']==index and s['source_poses_unchanged'] and not s['physical_completion_verified']
        if s['activated_joint']:active.append(s['activated_joint'])
        assert active==s['active_joint_refs'] and len(active)==len(set(active))
        adjacency={r:set() for r in refs}
        for ref in active:
            j=joints[ref];adjacency[j['instance_a']].add(j['instance_b']);adjacency[j['instance_b']].add(j['instance_a'])
        groups=[];seen=set()
        for ref in [ground]+refs:
            if ref in seen:continue
            members={ref};queue=[ref];seen.add(ref)
            for node in queue:
                for other in sorted(adjacency[node]-seen):seen.add(other);members.add(other);queue.append(other)
            groups.append(members)
        graph=s['assessment']['graph'];dof=6*(len(groups)-1);cycle=len(active)-13+len(groups)
        assert graph==dict(vertices=13,edges=len(active),connected_components=len(groups),cycle_rank=cycle)
        assert dof==s['floating_rigid_group_DOF']
        solver=s['assessment']['dof_result'];assert solver['ground']==ground
        for group in groups:
            for ref in group:
                result=solver['instances'][ref];assert set(result['group'])==group and result['ground']==(ground in group)
                assert result['free_count']==(0 if ground in group else 6)
        isloop=index>0 and cycle>checks[-1]['cycles']
        if isloop:assert s['activated_joint'] and dof==checks[-1]['graph_floating_DOF'];loops.append(index)
        checks.append(dict(index=index,operation_ref=s['operation_ref'],activated_joint=s['activated_joint'],active_joints=len(active),components=len(groups),floating_components=len(groups)-1,cycles=cycle,graph_floating_DOF=dof,raw_solver_assembly_mobility=solver['assembly_mobility'],loop_closing=isloop))
        partitions.append(groups)
    assert checks[0]['graph_floating_DOF']==72 and checks[0]['raw_solver_assembly_mobility']==0
    assert checks[-1]['graph_floating_DOF']==0 and checks[-1]['cycles']==6 and len(loops)==6
    colors=['#56cbd3','#7299ed','#c699ed','#85c9a1','#e6a0ab','#c4c776','#baaaee','#76bdd5','#d5b087','#a5c8d5','#d797d8','#8db9ea']
    plt.rcParams.update({'text.color':'#e5edf7','axes.labelcolor':'#e5edf7','xtick.color':'#c5d3e3','ytick.color':'#c5d3e3','axes.edgecolor':'#536276','font.size':10})
    x=list(range(24));fig,axes=plt.subplots(3,1,figsize=(15,10),sharex=True,gridspec_kw={'height_ratios':[2,1,1]});fig.patch.set_facecolor('#111b29')
    for ax in axes:ax.set_facecolor('#111b29');ax.grid(alpha=.15)
    axes[0].step(x,[c['graph_floating_DOF'] for c in checks],where='post',lw=2.5,color='#56cbd3',label='Graph: 6 freedoms per floating rigid group')
    axes[0].plot(x,[c['raw_solver_assembly_mobility'] for c in checks],'--',lw=2,color='#efa94b',label='Raw assembly_mobility: excludes disconnected groups')
    axes[0].scatter(loops,[checks[i]['graph_floating_DOF'] for i in loops],marker='D',s=65,color='#da84d6',zorder=4,label='Loop closure: no extra DOF reduction')
    axes[0].set_ylim(-5,78);axes[0].set_yticks(range(0,73,12));axes[0].set_ylabel('Distinct reported quantities');axes[0].legend(loc='upper right',facecolor='#18283b',labelcolor='#e5edf7')
    axes[1].step(x,[c['components'] for c in checks],where='post',color='#b49ae8',lw=2,label='All components (one grounded)')
    axes[1].step(x,[c['floating_components'] for c in checks],where='post',color='#56cbd3',lw=2,label='Floating components');axes[1].set_ylabel('Rigid groups');axes[1].legend(facecolor='#18283b',labelcolor='#e5edf7')
    axes[2].step(x,[c['active_joints'] for c in checks],where='post',color='#56cbd3',lw=2,label='Active ideal fixed joints')
    axes[2].step(x,[c['cycles'] for c in checks],where='post',color='#da84d6',lw=2,label='Independent graph cycles');axes[2].set_ylabel('Constraints / cycles');axes[2].legend(facecolor='#18283b',labelcolor='#e5edf7')
    axes[2].set_xticks(x);axes[2].set_xlim(0,23);axes[2].set_xlabel('State index: 0 initial; 1–23 exact ordered manual operations (see operation key)')
    fig.suptitle('Hypothetical ideal constraint activation — graph freedoms 72 → 0',fontsize=20,y=.97)
    fig.text(.06,.027,'All 13 beams stay at final source poses. All 90 physical gates remain unverified; actual process replay refuses. No assembly motion or contact/load claim.',fontsize=10)
    fig.subplots_adjust(top=.90,bottom=.10,hspace=.18)
    for ext in ['png','svg']:fig.savefig(OUT/('Stage-DOF-chart.'+ext),dpi=150,facecolor=fig.get_facecolor())
    plt.close(fig)
    fig,axes=plt.subplots(4,6,figsize=(21,14));fig.patch.set_facecolor('#111b29')
    positions={r:(math.cos(math.pi/2-2*math.pi*i/13),math.sin(math.pi/2-2*math.pi*i/13)) for i,r in enumerate(refs)}
    for index,ax in enumerate(axes.flat):
        ax.set_aspect('equal');ax.axis('off');s=stages[index];c=checks[index];groups=partitions[index]
        for ref in s['active_joint_refs']:
            j=joints[ref];a,b=positions[j['instance_a']],positions[j['instance_b']]
            ax.plot([a[0],b[0]],[a[1],b[1]],color='#da84d6' if ref==s['activated_joint'] else '#7694a9',lw=1.7 if ref==s['activated_joint'] else 1,zorder=1)
        for n,group in enumerate(groups):
            color='#e8ad46' if ground in group else colors[(n-1)%len(colors)]
            for ref in group:
                a=positions[ref];ax.scatter([a[0]],[a[1]],s=65 if ref==ground else 32,color=color,marker='s' if ref==ground else 'o',edgecolors='#edf6ff',linewidths=.4,zorder=3)
        ax.set_xlim(-1.15,1.15);ax.set_ylim(-1.30,1.15)
        ax.set_title(f'{index:02d} | floating DOF {c["graph_floating_DOF"]}\n{c["floating_components"]} floating groups / {c["active_joints"]} joints / {c["cycles"]} cycles',fontsize=9)
        ax.text(0,-1.26,'LOOP: no DOF reduction' if c['loop_closing'] else ('No new constraint' if not s['activated_joint'] else 'Ideal constraint added'),ha='center',fontsize=8,color='#da84d6' if c['loop_closing'] else '#b5c7db')
    fig.suptitle('24 graph states: every beam remains visible, including disconnected groups',fontsize=20,y=.98)
    fig.text(.04,.035,'Gold = component connected to assumed C ground; square = chosen C beam. Other colors = floating groups; magenta = newly activated ideal joint.',fontsize=11)
    fig.text(.04,.015,'Fixed circular display layout only. No part placement, installation, physical process state or motion is inferred.',fontsize=11)
    fig.subplots_adjust(top=.92,bottom=.085,wspace=.2,hspace=.32)
    for ext in ['png','svg']:fig.savefig(OUT/('Stage-constraint-graphs.'+ext),dpi=120,facecolor=fig.get_facecolor())
    plt.close(fig)
    with (OUT/'STAGE-OPERATION-KEY.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(checks[0]));writer.writeheader();writer.writerows(checks)
    assert frozen()==before
    write('VALIDATION.json',dict(passed=True,source_manifest_sha256=MANIFEST,stages_sha256=STAGES,root_helper_provenance=provenance,trusted_rebuild_exact=True,states=checks,loop_closing_states=loops,all_nodes_preserved_each_state=13,physical_evidence_gates_unverified=90,actual_full_replay_refusal=data['actual_full_replay_refusal'],physical_completion=False,raw_solver_caveat=data['solver_caveat'],input_hashes=data['input_hashes']))
    write('FROZEN-PRESERVATION.json',dict(passed=True,files=before))
    print('IDEAL_STAGE_DIAGRAMS_PASS',loops,flush=True)
if __name__=='__main__':main()
