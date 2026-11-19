"""Local XY projection of the four supplied triangles; not a native-face comparison."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from contracts import read,sha
ROOT=Path.home()/'collab/chassis-20261118';SOURCE=ROOT/'native-D12-display-candidate';OUT=ROOT/'econ-D12-display-review'
assert sha(SOURCE/'MANIFEST.json')=='a7f8f5115f1ed7c2bea0e91541018db535c036cf48e9884f382725f83262222b'
patch=read(SOURCE/'PATCH.json');summary=read(SOURCE/'SUMMARY.json');build=read(OUT/'BUILD.json');assert build['qualification']==summary
fig,axes=plt.subplots(1,2,figsize=(14,8));fig.patch.set_facecolor('#111b29')
for ax,face in zip(axes,[226,251]):
    records=[r for r in patch['patch_triangle_records'] if r['native_face_index']==face];points={tuple(p) for r in records for p in r['points_mm']};mean_y=sum(p[1] for p in points)/len(points)
    for index,r in enumerate(records,1):
        xy=[(p[0]*1000,(p[1]-mean_y)*1000) for p in r['points_mm']]
        ax.add_patch(Polygon(xy,closed=True,facecolor=['#e8a13f','#df7c5a'][index-1],edgecolor='#f2e9d8',linewidth=1.5))
        ax.text(sum(p[0] for p in xy)/3,sum(p[1] for p in xy)/3,f'T{index}',ha='center',va='center',color='#151b25',fontsize=13)
    ax.set_facecolor('#182638');ax.autoscale_view();ax.margins(.15);ax.grid(alpha=.15);ax.tick_params(colors='#d5e4f4')
    for spine in ax.spines.values():spine.set_color('#56677a')
    ax.set_xlabel('Definition-local X (micrometres)',color='#e5edf7');ax.set_ylabel('Y minus local mean (micrometres)',color='#e5edf7')
    ax.set_title(f'Native face index {face}: two added planar triangles',color='#e5edf7',fontsize=12)
    ax.text(.02,.02,f'Y mean {mean_y:.6f} mm\nZ range {min(p[2] for p in points):.6f} to {max(p[2] for p in points):.6f} mm',transform=ax.transAxes,fontsize=10,color='#e5edf7',va='bottom')
fig.suptitle('D12 local patches — approximate DISPLAY ONLY',fontsize=22,color='white',y=.96)
fig.text(.07,.87,'Actual supplied triangle coordinates, XY projection; independent axis scales for visibility. Native curved faces are not drawn.',fontsize=11,color='#cedcec')
fig.text(.07,.16,'Local normal deviation 29.907–30.132 degrees; curved-face area shortfall about 20% (about 8.45e-5 mm² per face).',fontsize=11,color='#ffd088')
fig.text(.07,.11,'Sampled face deviation 1.068 µm / edge chord deviation 1.670 µm are NOT global error bounds. Not contact/fit ready.',fontsize=11,color='#e5edf7')
fig.text(.07,.06,'Four triangles added; no vertices moved. Original STL stays rejected, 8 mm edit stays UNQUALIFIED; no canonical replacement.',fontsize=11,color='#e5edf7')
fig.subplots_adjust(top=.79,bottom=.27,wspace=.3)
for ext in ['png','svg']:fig.savefig(OUT/('Local-patch-projections.'+ext),dpi=150,facecolor=fig.get_facecolor())
(OUT/'PATCH-DIAGRAM.json').write_text(json.dumps(dict(passed=True,patch_sha256=sha(SOURCE/'PATCH.json'),summary_sha256=sha(SOURCE/'SUMMARY.json'),build_sha256=sha(OUT/'BUILD.json'),faces=[226,251],triangle_records=patch['patch_triangle_records'],projection='XY in micrometres, per-face Y mean subtracted; independent axis scales for visibility; native curved faces not drawn',global_error_bound=None,physical_fit_approved=False),indent=2)+'\n')
print('D12_PATCH_DIAGRAM_PASS')
