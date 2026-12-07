"""Optional frozen binary-STL interference diagnostic, in millimetres.

Optional isolated dependencies: manifold3d==3.5.5, numpy==2.5.5,
trimesh==5.2.1. No main requirements or runtime registrations are changed.
Uses Manifold Mesh64; float32 STL precision cannot be recovered. Exact duplicate
index welding only; no geometry repair. An empty intersection is NOT clearance
or manufacturing-fit certification. No force, torque or contact-law model.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import importlib.metadata
import math
import struct


@dataclass(frozen=True)
class MeshBody:
    solid: object
    metadata: dict


def _deps():
    try:
        import numpy as np
        import trimesh
        import manifold3d as manifold
    except ImportError as exc:
        raise RuntimeError('Optional mesh-contact dependencies must be installed in an isolated environment') from exc
    return np, trimesh, manifold


def rigid_matrix(matrix):
    """Validate a proper rigid 4x4 transform; translations use millimetres."""
    np, _, _ = _deps()
    value = np.asarray(matrix, dtype=np.float64)
    if value.shape != (4,4) or not np.isfinite(value).all():
        raise ValueError('Expected finite 4x4 matrix')
    if not np.allclose(value[3], [0,0,0,1], atol=1e-12, rtol=0):
        raise ValueError('Invalid homogeneous last row')
    rotation = value[:3,:3]
    if (not np.allclose(rotation.T@rotation,np.eye(3),atol=1e-10,rtol=0)
            or abs(np.linalg.det(rotation)-1)>1e-10):
        raise ValueError('Scale, shear and reflection are unsupported')
    return value


def load_stl(path, *, sha256, units, coordinates):
    """Hash-gated binary STL; coordinates name the supplied reference frame.

    Coordinates are welded only where their decoded numeric values are exactly
    equal. A mesh with open edges, bad winding, degeneracy or nonpositive volume
    is refused. No arbitrary STL normal, vertex or face repair is performed.
    """
    np, trimesh, manifold = _deps()
    if units != 'mm':
        raise ValueError('Explicit units mm required; no silent unit conversion')
    if not isinstance(coordinates,str) or not coordinates.strip():
        raise ValueError('Explicit source coordinate frame required')
    if not isinstance(sha256,str) or len(sha256)!=64:
        raise ValueError('Expected SHA256 required')
    data=Path(path).read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    if digest!=sha256:
        raise ValueError('Source hash mismatch')
    if len(data)<84:
        raise ValueError('Truncated binary STL')
    count=struct.unpack_from('<I',data,80)[0]
    if not count or len(data)!=84+50*count:
        raise ValueError('Expected nonempty exact binary STL')
    records=np.frombuffer(data,offset=84,count=count,dtype=np.dtype([
        ('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attr','<u2')]))
    raw=records['vertices'].reshape(-1,3).astype(np.float64)
    if not np.isfinite(raw).all():
        raise ValueError('Nonfinite mesh coordinates')
    vertices,index=np.unique(raw,axis=0,return_inverse=True)
    faces=index.reshape(-1,3)
    cross=np.cross(vertices[faces[:,1]]-vertices[faces[:,0]],vertices[faces[:,2]]-vertices[faces[:,0]])
    if np.any(np.linalg.norm(cross,axis=1)==0):
        raise ValueError('Degenerate triangles unsupported')
    mesh=trimesh.Trimesh(vertices=vertices,faces=faces,process=False,validate=False)
    if not mesh.is_watertight or not mesh.is_winding_consistent or not math.isfinite(mesh.volume) or mesh.volume<=0:
        raise ValueError('Mesh must have closed consistent winding and positive volume')
    solid=manifold.Manifold(manifold.Mesh64(np.ascontiguousarray(vertices),np.ascontiguousarray(faces,dtype=np.uint64)))
    if solid.status()!=manifold.Error.NoError or solid.is_empty():
        raise ValueError('Manifold rejected input: '+str(solid.status()))
    if not math.isfinite(solid.volume()) or solid.volume()<=0:
        raise ValueError('Invalid manifold volume')
    return MeshBody(solid,{'sha256':digest,'units':units,'coordinates':coordinates,
        'triangles':count,'vertices':len(vertices),'watertight':True,'winding_consistent':True,
        'manifold_status':str(solid.status()),'volume_mm3':solid.volume(),
        'bounds_mm':mesh.bounds.tolist(),'precision':'binary STL float32 promoted to Mesh64 float64; lost source precision not recovered',
        'processing':'exact duplicate vertex indexing only; no repair'})


def intersection(a, b, *, a_to_common, b_to_common, common_frame):
    """Return approximate mesh overlap, with explicit source-to-common transforms."""
    _, _, manifold = _deps()
    if not isinstance(common_frame,str) or not common_frame.strip():
        raise ValueError('Explicit common frame required')
    am,bm=rigid_matrix(a_to_common),rigid_matrix(b_to_common)
    for body in (a,b):
        if not isinstance(body,MeshBody) or body.metadata.get('units')!='mm':
            raise ValueError('Use hash-validated mm MeshBody inputs')
        if body.solid.status()!=manifold.Error.NoError or body.solid.is_empty():
            raise ValueError('Invalid input solid')
    result=a.solid.transform(am[:3,:]) ^ b.solid.transform(bm[:3,:])
    volume=result.volume()
    if result.status()!=manifold.Error.NoError or not math.isfinite(volume) or volume<0:
        raise ValueError('Boolean result invalid: '+str(result.status()))
    return {'schema':'polari.mesh-interference.v1','common_frame':common_frame,'units':'mm',
        'source_sha256':[a.metadata['sha256'],b.metadata['sha256']],
        'source_frames':[a.metadata['coordinates'],b.metadata['coordinates']],
        'engine':{'name':'manifold3d','version':importlib.metadata.version('manifold3d'),'coordinate_type':'Mesh64 double'},
        'a_to_common':am.tolist(),'b_to_common':bm.tolist(),
        'status':str(result.status()),'mesh_overlap_volume_mm3':volume,
        'mesh_intersection_empty':bool(result.is_empty()),'triangles':result.num_tri(),
        'clearance_mm':None,'fit_approved':False,'contact_forces':None,
        'scope':'Piecewise-linear frozen-mesh interference only; zero is not exact clearance or fit proof'}
