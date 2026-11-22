"""Blender worker: derive each explicit level directly from source STL, one part at a time."""
import bpy
import hashlib
import json
from pathlib import Path
import sys

job=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text())
source=job['source'];policy=job['policy'];out=Path(job['output']);rows=[]
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
for item in job['parts']:
    path=Path(item['input'])
    if hashlib.sha256(path.read_bytes()).hexdigest()!=item['input_sha256']:raise ValueError('Source mesh changed during build')
    bpy.ops.import_mesh.stl(filepath=str(path))
    o=bpy.context.object
    if policy['target_ratio']<1:
        mod=o.modifiers.new('Display detail only','DECIMATE');mod.ratio=policy['target_ratio'];mod.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    o.data.calc_loop_triangles();triangles=len(o.data.loop_triangles)
    if triangles<1:raise ValueError('Derived display mesh is empty')
    filename=hashlib.sha256(item['part_ref'].encode()).hexdigest()+'.stl'
    output=out/filename
    bpy.ops.export_mesh.stl(filepath=str(output),use_selection=True)
    sha=hashlib.sha256(output.read_bytes()).hexdigest()
    rows.append(dict(name=source['name']+':'+policy['name']+':'+item['part_ref'],model_ref=source['name'],source_sha256=source['source_sha256'],part_ref=item['part_ref'],level_ref=policy['name'],asset_ref=str(output)+'#sha256='+sha,triangles=triangles,geometry_bytes=len(o.data.vertices)*32+triangles*12,download_bytes=output.stat().st_size,material_ref=item['material_ref'],transform_group='',visibility_group='',grouping_certified=False,physical_geometry_usable=False))
    bpy.data.objects.remove(o,do_unlink=True);bpy.data.orphans_purge(do_recursive=True)
Path(job['result']).write_text(json.dumps(rows))
print('DISPLAY_LEVEL_BUILT',policy['name'],len(rows),sum(r['triangles'] for r in rows))
