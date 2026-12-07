"""Static nineteen-occurrence source overview, without inferred assembly joints."""
import argparse,json,sys
from pathlib import Path
from collections import Counter
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,verified,sha,geometry_digest,bounds_check
from build_scenes import setup,material,finish_view,mesh_bounds
from build_chassis import mesh

def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--render',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root;out=args.out
    hashes=read(root/'SHA256.json')
    for path,digest in hashes.items():verified(root,path,digest)
    package=read(root/'ROWS.json');inventory=read(root/'INVENTORY.json')
    if package['schema']!='polari.stationary-frame-source-rows.v1':raise ValueError('Unsupported frame rows')
    rows={r['name']:r for r in package['rows']['MechPartInstance']};bindings=package['geometry_bindings']
    if len(bindings)!=19 or len(rows)!=19 or set(rows)!={r['instance_ref'] for r in bindings}:raise ValueError('Physical occurrence mismatch')
    scene=setup('Stationary source frame - 19 parts',.49,(0,0,.17),(.48,-.64,.46))
    mats={'early-frame':material('Early frame cosmetic metal',(.2,.32,.4),.8,.35),'late':material('Late brace cosmetic metal',(.5,.27,.08),.75,.32),'support':material('Printed support cosmetic finish',(.16,.19,.22),.05,.65)}
    records=[]
    for binding in bindings:
        row=rows[binding['instance_ref']];pose=json.loads(row['placement_json'])
        if pose['origin']!=[0,0,0] or pose['rotation']!=[1,0,0,0] or row['quantity']!=1:raise ValueError('World pose/quantity changed')
        a=binding['mesh'];verified(root,a['path'],a['sha256'])
        if a['units']!='mm' or 'already applied' not in a['coordinates']:raise ValueError('Unknown source frame')
        stage=binding['assembly_stage'];mat=mats['early-frame'] if stage=='early-frame' else mats['late'] if 'late' in stage else mats['support']
        adapter=dict(binding,final_pose=dict(origin_mm=[0,0,0],quaternion_wxyz=[1,0,0,0]),status='stationary source snapshot')
        obj=mesh(root,adapter,mat,binding['instance_ref']);obj['assembly_stage']=stage
        error=bounds_check(mesh_bounds(obj),binding['bounds_global_mm'])
        records.append(dict(name=obj.name,stage=stage,bounds_error_mm=error,geometry_digest=geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])))
    scene['source_rows_sha256']=sha(root/'ROWS.json');scene['physical_scope']='Source snapshot only; no hardware, constraints or prepared-variant substitutions'
    finish_view(scene);target=out/'stationary-frame-19.blend';bpy.ops.wm.save_as_mainfile(filepath=str(target))
    # Reopen before accepting the export and verify exact vertices/faces and identity transforms.
    bpy.ops.wm.open_mainfile(filepath=str(target))
    for r in records:
        obj=bpy.data.objects[r['name']]
        if geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])!=r['geometry_digest'] or tuple(obj.location)!=(0,0,0) or tuple(obj.rotation_quaternion)!=(1,0,0,0):raise ValueError('Reopened source changed')
    result=dict(physical_occurrences=19,stage_counts=dict(Counter(r['stage'] for r in records)),objects=records,reopened=True,source_rows_sha256=sha(root/'ROWS.json'),blend_sha256=sha(target),physical_completion_verified=False)
    (out/'FRAME-OVERVIEW.json').write_text(json.dumps(result,indent=2)+'\n')
    if args.render:
        bpy.context.scene.render.filepath=str(out/'stationary-frame-19.png');bpy.ops.render.render(write_still=True)
    print('FRAME_OVERVIEW_PASS',flush=True)
if __name__=='__main__':main()
