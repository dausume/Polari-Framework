"""Fresh-process Blender reopen checks against pinned preview/FEM coordinates."""
import bpy
import json
import sys
from pathlib import Path

out=Path(sys.argv[sys.argv.index('--')+1])
r=json.loads((out/'RESULTS.json').read_text())
f=json.loads((out/'al6061-t6-reference-fem.json').read_text())['tensorField']
s=json.loads((out/'spacer-preview.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(out/'material-comparisons.blend'))
checks=[]
def check(name, value):
    if not value: raise AssertionError(name)
    checks.append(name)

check('two named comparison scenes saved', all(n in bpy.data.scenes for n in
      ['01 Material and finish comparison','02 Material physics comparison']))
expected=[(p[0]*1000-20,p[1]*1000-10,0) for p in f['nodes']]
max_error=0
for i,b in enumerate(r['appearance_examples']):
    obj=bpy.data.objects['plate-finish-'+str(i)]
    check(f'plate {i} all vertices retained',len(obj.data.vertices)==len(expected))
    error=max(abs(v.co[j]-p[j]) for v,p in zip(obj.data.vertices,expected) for j in range(3))
    max_error=max(max_error,error)
    check(f'plate {i} source positions within 0.00001mm',error<1e-5)
    check(f'plate {i} winding consistently +Z',all(p.normal.z>.999 for p in obj.data.polygons))
    check(f'plate {i} render revision matches',obj['render_revision']==b['render_revision'])
    material=obj.data.materials[0]
    check(f'plate {i} physical/render binding retained',json.loads(material['binding_json'])==b)
    spacer=bpy.data.objects['spacer-finish-'+str(i)]
    sb=json.loads(spacer.data.materials[0]['binding_json'])
    check(f'spacer {i} binding uses spacer geometry revision',sb['geometry_revision']==s['revision'])
    check(f'spacer {i} rendering revision matches',sb['render_revision']==spacer['render_revision'])
    error=max(abs(v.co[j]-p[j]*10) for v,p in zip(spacer.data.vertices,s['mesh']['points']) for j in range(3))
    check(f'spacer {i} cm to mm conversion once',error<1e-5)
    check(f'spacer {i} explicit presentation scale',tuple(spacer.scale)==(2.5,2.5,2.5))
for name,case in r['cases'].items():
    field=json.loads((out/(name+'-fem.json')).read_text())
    obj=bpy.data.objects['deformed-'+name]
    expected=[((p[0]+5000*u[0])*1000-20,(p[1]+5000*u[1])*1000-10,0)
              for p,u in zip(field['tensorField']['nodes'],field['tensorField']['displacement'])]
    error=max(abs(v.co[j]-p[j]) for v,p in zip(obj.data.vertices,expected) for j in range(3))
    check(name+' deformation uses solver vectors at 5000x',error<1e-5 and obj['deformation_scale']==5000)
    stress=bpy.data.objects['stress-'+name]
    check(name+' common stress scale matches values',all(p.material_index==min(10,int(v/3.5e6*11))
           for p,v in zip(stress.data.polygons,field['field']['vonMises'])))
check('procedural texture images packed',all(im.packed_file for im in bpy.data.images if 'albedo' in im.name))
report=dict(checks=checks,count=len(checks),max_plate_coordinate_error_mm=max_error,
            status='PASS',limits='Display validation only; no CAD/physical fit qualification')
(out/'BLENDER-REOPEN.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
