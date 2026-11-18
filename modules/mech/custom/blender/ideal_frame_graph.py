"""Static topology diagram of the pinned ideal fixture; no physical joint locations."""
import math,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from contracts import read,sha
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-ideal-frame';SOURCE=ROOT/'ideal-frame-constraints'
build=read(OUT/'BUILD.json');assert sha(SOURCE/'SCENARIO.json')==build['scenario_sha256'];data=read(SOURCE/'SCENARIO.json')
refs=[b['instance_ref'] for b in data['geometry_bindings']];bindings={b['instance_ref']:b for b in data['geometry_bindings']};ground=build['ground_instance_ref'];edges=build['edges']
assert len(refs)==13 and len(edges)==18
adj={r:set() for r in refs}
for e in edges:adj[e['instance_a']].add(e['instance_b']);adj[e['instance_b']].add(e['instance_a'])
seen={ground};queue=[ground]
for ref in queue:
 for other in adj[ref]-seen:seen.add(other);queue.append(other)
assert len(seen)==13 and len(edges)-len(refs)+1==6
fig=plt.figure(figsize=(15,9),facecolor='#111b29');ax=fig.add_axes([.03,.17,.58,.68]);legend=fig.add_axes([.65,.17,.33,.68]);legend.axis('off');ax.axis('off');ax.set_aspect('equal')
pos={ref:(math.cos(math.pi/2-2*math.pi*i/13),math.sin(math.pi/2-2*math.pi*i/13)) for i,ref in enumerate(refs)}
for i,e in enumerate(edges,1):
 a,b=pos[e['instance_a']],pos[e['instance_b']];ax.plot([a[0],b[0]],[a[1],b[1]],color='#54ced6',lw=1.5,alpha=.65,zorder=1)
 ax.text((a[0]+b[0])/2,(a[1]+b[1])/2,str(i),fontsize=8,color='white',ha='center',va='center',bbox=dict(facecolor='#111b29',edgecolor='none',pad=1),zorder=2)
 suffix=e['joint_ref'].removeprefix('voron-v02-early13-ideal-rigid-fixture-')
 legend.text(0,1-(i-1)*.052,f'{i:02d}  {suffix}',fontsize=9,color='#e3edf6',va='top')
for ref,(x,y) in pos.items():
 b=bindings[ref];isground=ref==ground;ax.scatter([x],[y],s=550,color='#e7a23b' if isground else '#294960',edgecolor='#eff6fc',zorder=3)
 label=b['source_occurrence_key'].split('/')[-1]+('\nC GROUND' if isground else '\nPD'+str(b['source_pd']))
 ax.text(x*1.19,y*1.19,label,fontsize=9,ha='center',va='center',color='#ffd58f' if isground else '#e3edf6')
ax.set_xlim(-1.4,1.4);ax.set_ylim(-1.4,1.4)
fig.text(.04,.94,'Ideal frame constraint graph',fontsize=24,color='white')
fig.text(.04,.89,'13 beams  /  18 assumed fixed joints  /  1 grounded component  /  cycle rank 6  /  ideal rigidity: 0 DOF',fontsize=12,color='#81dce1')
fig.text(.65,.87,'Edge numbers join the native scene metadata',fontsize=10,color='#c3d0df')
fig.text(.04,.095,'Circular layout shows connectivity only; node and edge positions are not physical contact coordinates.',fontsize=11,color='#e3edf6')
fig.text(.04,.06,'Gold C beam is an external fixture assumption. No seat, fastener, contact, stiffness, load or assembly certification.',fontsize=11,color='#e3edf6')
for ext in ['png','svg']:fig.savefig(OUT/('Ideal-frame-constraint-graph.'+ext),dpi=150,facecolor=fig.get_facecolor())
(OUT/'GRAPH-REVIEW.json').write_text(json.dumps(dict(passed=True,scenario_sha256=build['scenario_sha256'],build_sha256=sha(OUT/'BUILD.json'),nodes=refs,edges=edges,ground_instance=ground,connected_components=1,cycle_rank=6,layout='Circular presentation only; no physical coordinates or motion'),indent=2)+'\n')
print('IDEAL_GRAPH_PASS')
