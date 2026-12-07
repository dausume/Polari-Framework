import bpy,bmesh,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from visualization_fidelity import compare,holes

def triangles(obj):
 bm=bmesh.new();bm.from_mesh(obj.data);bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(obj.data);bm.free();return obj.data
bpy.ops.mesh.primitive_torus_add(major_radius=.01,minor_radius=.003,major_segments=48,minor_segments=12)
ring=triangles(bpy.context.object).copy();identical=compare(ring,ring,96)
assert identical['passed'] and identical['source_visible_holes']==1
bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.013,depth=.006)
filled=triangles(bpy.context.object);result=compare(ring,filled,96)
assert not result['passed'] and result['display_visible_holes']==0
shifted=ring.copy()
for v in shifted.vertices:v.co.x+=.002
assert not compare(ring,shifted,96)['passed']
assert holes([True]*25,5)==[]
mask=[True]*25;mask[12]=False;assert len(holes(mask,5,min_pixels=1))==1
print('FIDELITY_TESTS_PASSED: identity, preserved hole, lost hole, displaced surface, raster hole classification')
