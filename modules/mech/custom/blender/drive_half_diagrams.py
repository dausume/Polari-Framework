"""Data-consumed planning diagrams, not assembly playback or driver trajectories."""
import json,textwrap
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from contracts import read,sha,verified
from source131_contracts import validate,root_helper
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-drive-half-planning'
def main():
 OUT.mkdir(exist_ok=True);inputs={}
 for folder in ['drive-half-plan','drive-half-driver-access']:
  root=ROOT/folder;m=read(root/'MANIFEST.json');inputs[str(root/'MANIFEST.json')]=sha(root/'MANIFEST.json')
  for name,row in m['files'].items():
   p=verified(root,name,row if isinstance(row,str) else row['sha256']);inputs[str(p)]=sha(p)
 plan=read(ROOT/'drive-half-plan/PLAN.json');access=read(ROOT/'drive-half-driver-access/REPORT.json');bundle,validation=validate(ROOT/'frame-hardware-rows');refs={b['instance_ref']:b for b in bundle['geometry_bindings']}
 recipe=plan['recipe'];assert len(recipe['part_refs'])==12 and set(recipe['part_refs'])<=set(refs)
 assert plan['new_instances']==0 and plan['physical_completion_verified'] is False
 gates=plan['physical_evidence_requirements'];assert len(gates)==10 and all(g['status']=='unverified' and g['report_ref'] is None for g in gates)
 process=root_helper(ROOT/'frame-hardware-rows','process');process.validate(recipe)
 prepared=process.replay(recipe,selected=[o['id'] for o in recipe['operations'] if o['kind']=='prepare'])
 assert prepared==read(ROOT/'drive-half-plan/PREPARATION-PLAN-REPLAY.json')
 try:process.replay(recipe)
 except ValueError as exc:refusal=str(exc)
 else:raise AssertionError('Physical gates must refuse replay')
 assert refusal==read(ROOT/'drive-half-plan/PHYSICAL-GATE-REFUSAL.json')['expected_refusal']
 for drive in plan['drives'].values():
  for row in drive['source_instances']:
   binding=refs[row['instance_ref']];assert row['source_occurrence_key']==binding['source_occurrence_key'] and row['source_pd']==binding['source_pd']
  for pair in drive['screw_receiver_pairs']:assert pair['usable_engagement_mm'] is None
 assert len(access['approaches'])==4 and all(a['path_verified'] is False for a in access['approaches'])
 colors={'prepare':'#316277','position':'#936c29','engage':'#8c4d47'}
 fig,ax=plt.subplots(figsize=(16,9));fig.patch.set_facecolor('#f3f6f8');ax.set(xlim=(0,16),ylim=(0,9));ax.axis('off')
 ax.text(.35,8.6,'A / B DRIVE HALVES — PLANNING ONLY',fontsize=22,weight='bold',color='#163c4a')
 ax.text(.35,8.12,'12 existing source instances • 10 physical gates unresolved • arrows show dependencies, not movement',fontsize=12)
 names={'thermal-installation':'Lower heat-set installation','upper-bearing-stack-preparation':'Upper bearing-stack preparation','half-seat-path':'Half seating path','driver-access':'Driver access','thread-engagement':'Usable thread engagement'}
 for row,side in enumerate(['A','B']):
  y=6.7-row*3.1;ax.text(.35,y+.35,side+' DRIVE',fontsize=16,weight='bold');ops=[o for o in recipe['operations'] if '.%s.'%side in o['id']]
  assert [o['kind'] for o in ops]==['prepare','position','engage']
  for col,op in enumerate(ops):
   x=2.1+col*4.55;ax.add_patch(FancyBboxPatch((x,y-1.85),4.15,2.4,boxstyle='round,pad=.1',facecolor='white',edgecolor=colors[op['kind']],linewidth=2))
   ax.text(x+.15,y+.18,op['kind'].upper(),fontsize=16,color=colors[op['kind']],weight='bold')
   if col==0:lines=['Record preparation plan only','Lower heat sets: UNVERIFIED','Upper bearing stack: UNVERIFIED']
   else:lines=['BLOCKED — physical evidence missing']+[names[g.rsplit('.',1)[-1]]+': unresolved' for g in op['required_evidence']]
   ax.text(x+.15,y-.25,'\n'.join(lines),fontsize=10.2,va='top',linespacing=1.6)
   ax.text(x+.15,y-1.62,'Manual page '+str(op['evidence']['manual_page'])+' | 6 existing source parts',fontsize=9,color='#475b66')
   if col<2:ax.annotate('',xy=(x+4.48,y-.6),xytext=(x+4.23,y-.6),arrowprops=dict(arrowstyle='->',lw=1.5,color='#687982'))
 ax.text(.35,.75,'Original final source poses are references—not initial or zero-engagement poses. No trajectory, screw rotation or thermal process supplied.',fontsize=11)
 ax.text(.35,.3,'Nominal 2.8 mm axial overlap does not establish usable engagement, full-thread coverage, preload or strength.',fontsize=11)
 fig.savefig(OUT/'drive-half-stages.png',dpi=150,bbox_inches='tight');fig.savefig(OUT/'drive-half-stages.svg',bbox_inches='tight');plt.close(fig)
 fig,axes=plt.subplots(1,2,figsize=(14,7));fig.suptitle('Static driver-axis study — stops at socket mouth; access NOT verified',fontsize=16,weight='bold')
 bykey={b['source_occurrence_key']:b for b in bundle['geometry_bindings']}
 for ax,side in zip(axes,['A','B']):
  keys={p['source_axis_evidence']['screw_occurrence'] for p in plan['drives'][side]['screw_receiver_pairs']}
  for a in access['approaches']:
   if a['screw_occurrence'] not in keys:continue
   assert a['screw_occurrence'] in bykey
   mouth=a['shaft_start_mouth_world_mm'];far=a['shaft_far_world_mm'];bounds=a['swept_AABB_mm']
   ax.plot([mouth[1],far[1]],[mouth[2],far[2]],lw=3,label='Source screw …'+a['screw_occurrence'].split('/')[-1]);ax.scatter(mouth[1],mouth[2],marker='s',s=55)
   from matplotlib.patches import Rectangle
   ax.add_patch(Rectangle((bounds[1],bounds[2]),bounds[4]-bounds[1],bounds[5]-bounds[2],fill=False,linestyle='--',color='#ad6b36'))
  ax.set_title(side+' drive | Y–Z source projection');ax.set_xlabel('Source world Y (mm)');ax.set_ylabel('Source world Z (mm)');ax.set_aspect('equal',adjustable='datalim');ax.grid(alpha=.2);ax.legend(fontsize=9,loc='upper center')
 fig.text(.05,.16,'25 mm shaft length and 2 mm AF are study knobs. Dashed boxes are conservative bounds, not swept collision proofs.',fontsize=10)
 fig.text(.05,.12,'Each upper half is an AABB candidate obstacle; empty counterbore/air is possible. No narrow-phase or insertion test.',fontsize=10)
 fig.text(.05,.08,'Source socket: 2.000 mm AF gives zero nominal clearance to a 2 mm tool; flat-floor depth is 1.155 mm.',fontsize=10)
 fig.text(.05,.04,'WB candidate: 2.03 mm AF; its deeper bottom is not usable full-hex depth. No automatic source/candidate substitution.',fontsize=10)
 fig.subplots_adjust(bottom=.28,top=.88,wspace=.25);fig.savefig(OUT/'driver-axis-study.png',dpi=150);fig.savefig(OUT/'driver-axis-study.svg');plt.close(fig)
 result=dict(passed=True,inputs=inputs,canonical_rows_sha256=sha(ROOT/'frame-hardware-rows/ROWS.json'),part_refs=recipe['part_refs'],physical_gates=gates,preparation_replay=prepared,full_replay_refusal=refusal,source_instances_unchanged=True,new_instances=0,physical_completion_verified=False,driver_approaches=access['approaches'],source_socket_qualification=access['source_local_sockets'],scope='Planning diagrams only. Source final poses not initial poses; plotted static shaft is not a motion path or fit proof.')
 (OUT/'DIAGRAM-REVIEW.json').write_text(json.dumps(result,indent=2)+'\n');print('DRIVE_HALF_DIAGRAM_PASS')
if __name__=='__main__':main()
