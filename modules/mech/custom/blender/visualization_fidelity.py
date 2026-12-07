"""Sampled display-error checks, not manufacturing tolerance certification."""
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from collections import deque

def holes(mask,n,min_pixels=4):
    unseen={i for i,v in enumerate(mask) if not v};inside=[]
    while unseen:
        seed=unseen.pop();q=[seed];component=[seed];boundary=False
        while q:
            i=q.pop();x,y=i%n,i//n
            if x==0 or y==0 or x==n-1 or y==n-1:boundary=True
            for xx,yy in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                j=yy*n+xx
                if 0<=xx<n and 0<=yy<n and j in unseen:unseen.remove(j);q.append(j);component.append(j)
        if not boundary and len(component)>=min_pixels:inside.append(component)
    return inside

def tree(mesh):return BVHTree.FromPolygons([v.co[:] for v in mesh.vertices],[p.vertices[:] for p in mesh.polygons],all_triangles=True)
def sample(mesh,limit=2048):
    step=max(1,len(mesh.vertices)//limit)
    points=[v.co.copy() for v in (mesh.vertices[i] for i in range(0,len(mesh.vertices),step))][:limit]
    step=max(1,len(mesh.polygons)//limit)
    points += [sum((mesh.vertices[i].co for i in p.vertices),Vector())/len(p.vertices) for p in (mesh.polygons[i] for i in range(0,len(mesh.polygons),step))][:limit]
    return points

def compare(source,display,resolution=192):
    a,b=tree(source),tree(display)
    distances=[]
    for points,target in ((sample(source),b),(sample(display),a)):
        for point in points:
            result=target.find_nearest(point)
            if result[0] is None:raise ValueError('empty comparison surface')
            distances.append(result[3]*1000)
    distances.sort()
    lo=[min(v.co[k] for v in source.vertices) for k in range(3)];hi=[max(v.co[k] for v in source.vertices) for k in range(3)]
    axis=min(range(3),key=lambda k:hi[k]-lo[k]);uv=[k for k in range(3) if k!=axis]
    n=resolution;masks=[];direction=Vector([1 if k==axis else 0 for k in range(3)])
    for target in (a,b):
        mask=[]
        for y in range(n):
            for x in range(n):
                point=Vector(lo);point[axis]-=.002
                for k,t in zip(uv,(x,y)):point[k]=lo[k]+((t+.5)/n*1.04-.02)*(hi[k]-lo[k])
                mask.append(target.ray_cast(point,direction,(hi[axis]-lo[axis])+.004)[0] is not None)
        masks.append(mask)
    source_holes=holes(masks[0],n);display_holes=holes(masks[1],n)
    intersection=sum(x and y for x,y in zip(*masks));union=sum(x or y for x,y in zip(*masks))
    void_pixels={i for h in source_holes for i in h}
    occluded=sum(masks[1][i] for i in void_pixels)
    result={'validation_domain':'visual_appearance', 'clearance_validation':'not_applicable', 'physical_geometry_usable':False, 'sampled_max_surface_error_mm':max(distances),'sampled_p95_surface_error_mm':distances[int(.95*(len(distances)-1))],
      'surface_samples':len(distances),'projection_axis':axis,'projection_resolution':n,'silhouette_iou':intersection/union if union else 1,
      'source_visible_holes':len(source_holes),'display_visible_holes':len(display_holes),
      'source_hole_pixels_occluded_fraction':occluded/len(void_pixels) if void_pixels else 0,
      'scope':'sampled bidirectional surface error and one orthographic projection; not an exact Hausdorff bound or a manufacturing check'}
    result['passed']=result['sampled_max_surface_error_mm']<=.35 and result['silhouette_iou']>=.98 and len(source_holes)==len(display_holes) and result['source_hole_pixels_occluded_fraction']<=.08
    return result
