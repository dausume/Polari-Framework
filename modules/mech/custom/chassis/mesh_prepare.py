"""Opt-in approximate mesh subtraction recipes; no BRep or manufacturing approval.

Shares the optional mesh_contact dependencies, strict STL loader and rigid poses.
A recipe supplies hashed assets, source/cutter transforms, dimensional study
parameters, verification tolerances and optional cylindrical void probes. Nothing
is inferred from a manual designation. No healing, remeshing or main dependencies.
"""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import math
try:
    from .mesh_contact import load_stl, rigid_matrix, _deps
except ImportError:
    from mesh_contact import load_stl, rigid_matrix, _deps


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def positive(value,name):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<=0:
        raise ValueError(name+' must be finite positive')
    return float(value)


def asset_path(root,relative):
    if not isinstance(relative,str) or not relative or Path(relative).is_absolute() or '..' in Path(relative).parts:
        raise ValueError('Asset path must be relative without parent traversal')
    result=(Path(root).resolve()/relative).resolve()
    if not result.is_relative_to(Path(root).resolve()):
        raise ValueError('Asset escapes input root')
    return result


def _body(asset,root):
    body=load_stl(asset_path(root,asset['path']),sha256=asset['sha256'],units=asset['units'],coordinates=asset['coordinates'])
    matrix=rigid_matrix(asset['to_common'])
    return body.solid.transform(matrix[:3,:]),dict(body.metadata,path=asset['path'],to_common=matrix.tolist())


def checked(solid,allow_empty=False):
    _,_,m=_deps()
    if solid.status()!=m.Error.NoError or not math.isfinite(solid.volume()) or solid.volume()<0:
        raise ValueError('Invalid Manifold result: '+str(solid.status()))
    if not allow_empty and (solid.is_empty() or solid.volume()<=0):
        raise ValueError('Unexpected empty solid')
    return solid.volume()


def containment_check(result,source,*,direct_volume_tolerance_mm3,intersection_volume_tolerance_mm3):
    """Separate strict excess-volume and shared-boundary intersection checks.

    All tolerances are explicit numerical verification knobs, not clearances.
    The secondary intersection check can lose small volume on shared boundaries;
    its observed residual is retained, never converted to exact containment.
    """
    np,_,_=_deps()
    direct_tol=positive(direct_volume_tolerance_mm3,'direct excess tolerance')
    cross_tol=positive(intersection_volume_tolerance_mm3,'intersection cross-check tolerance')
    volume=checked(result);retained=checked(result^source)
    excess=result-source;excess_volume=checked(excess,True)
    error=abs(volume-retained)
    scale=max(abs(x) for x in source.bounding_box())
    rec={'result_intersection_source_mm3':retained,'intersection_disagreement_mm3':error,
         'intersection_tolerance_mm3':cross_tol,'direct_excess_volume_mm3':excess_volume,
         'direct_excess_empty':excess.is_empty(),'direct_excess_tolerance_mm3':direct_tol,
         'source_engine_tolerance_mm':source.get_tolerance(),'result_engine_tolerance_mm':result.get_tolerance(),
         'source_max_absolute_coordinate_mm':scale,'float32_spacing_at_scale_mm':float(np.spacing(np.float32(scale))),
         'exact_containment_claim':False}
    if excess_volume>direct_tol or error>cross_tol:
        raise ValueError('Containment numerical verification failed: '+repr(rec))
    return rec


def prepare(recipe,root):
    """Return the validated in-memory mesh result and complete recipe report.

    The tolerances are numerical verification knobs in mm/mm3, not fits. A
    candidate must remove material, retain bounds and remain a closed solid.
    Native BRep qualification is explicitly separate and cannot be upgraded here.
    """
    np,_,m=_deps()
    if recipe.get('schema')!='polari.mesh-subtractive-recipe.v1' or recipe.get('units')!='mm':
        raise ValueError('Explicit supported recipe schema and mm units required')
    if not isinstance(recipe.get('candidate_id'),str) or not recipe['candidate_id'].strip():
        raise ValueError('Explicit separate candidate identity required')
    if not isinstance(recipe.get('common_frame'),str) or not recipe['common_frame'].strip() or any(c in recipe['common_frame'] for c in '\r\n'):
        raise ValueError('Common coordinate frame required')
    if recipe.get('preserve_source_bounds') is not True:
        raise ValueError('This adapter requires preserved source bounds')
    for name,spec in recipe.get('parameters',{}).items():
        positive(spec['value'],name)
        if spec.get('units')!='mm' or not spec.get('basis'):
            raise ValueError('Study parameters require mm and an explicit basis')
    vtol=positive(recipe['verification']['volume_tolerance_mm3'],'volume tolerance')
    btol=positive(recipe['verification']['bounds_tolerance_mm'],'bounds tolerance')
    positive(recipe['verification']['stl_volume_tolerance_mm3'],'STL volume tolerance')
    source,source_meta=_body(recipe['source'],root);source_volume=checked(source)
    if not isinstance(recipe.get('cutters'),list) or not recipe['cutters']:
        raise ValueError('At least one explicit cutter required')
    cutters=[];cutter_meta=[];intersection_volumes=[]
    for item in recipe['cutters']:
        cut,meta=_body(item,root);checked(cut)
        amount=checked(source^cut)
        if amount<=vtol:raise ValueError('Each cutter must remove measurable source material')
        cutters.append(cut);cutter_meta.append(meta);intersection_volumes.append(amount)
    if recipe.get('cutters_must_be_disjoint',False):
        for i,cut in enumerate(cutters):
            for other in cutters[:i]:
                if checked(cut^other,True)>vtol:raise ValueError('Declared disjoint cutters overlap')
    union=cutters[0]
    for cut in cutters[1:]:union=union+cut
    checked(union)
    removed=source^union;removed_volume=checked(removed)
    result=source-union;result_volume=checked(result)
    if removed_volume<=vtol:raise ValueError('No measurable subtraction')
    volume_error=abs(source_volume-result_volume-removed_volume)
    if volume_error>vtol:raise ValueError('Source/result/removed volume identity failed: '+repr(volume_error))
    containment=containment_check(result,source,direct_volume_tolerance_mm3=vtol,intersection_volume_tolerance_mm3=recipe['verification']['intersection_volume_tolerance_mm3'])
    bounds_error=float(np.max(np.abs(np.array(source.bounding_box())-np.array(result.bounding_box()))))
    if bounds_error>btol:raise ValueError('Source bounds changed')
    probes=[]
    for spec in recipe['verification'].get('void_probes',[]):
        if spec['kind']!='cylinder':raise ValueError('Unsupported verification probe')
        radius=positive(spec['radius_mm'],'probe radius');height=positive(spec['height_mm'],'probe height')
        segments=spec['segments']
        if isinstance(segments,bool) or not isinstance(segments,int) or not 8<=segments<=4096:
            raise ValueError('Cylinder probe segments must be an integer8..4096')
        pose=rigid_matrix(spec['to_common'])
        probe=m.Manifold.cylinder(height,radius,circular_segments=segments).transform(pose[:3,:])
        before,after=checked(source^probe,True),checked(result^probe,True)
        if before>vtol or after>vtol:raise ValueError('Expected void probe intersects source or result')
        probes.append(dict(spec,source_overlap_mm3=before,result_overlap_mm3=after))
    report={'schema':'polari.mesh-prepared-candidate.v1','candidate_id':recipe['candidate_id'],'qualification':'approximate manifold mesh only; native BRep qualification unchanged',
        'units':'mm','common_frame':recipe['common_frame'],'recipe':recipe,'source':source_meta,'cutters':cutter_meta,
        'engine':{'name':'manifold3d','version':importlib.metadata.version('manifold3d'),'coordinate_type':'Mesh64 double; source STL float32 precision retained'},
        'checks':{'source_volume_mm3':source_volume,'result_volume_mm3':result_volume,'removed_volume_mm3':removed_volume,
            'source_intersection_each_cutter_mm3':intersection_volumes,'volume_identity_error_mm3':volume_error,
            'containment':containment,
            'max_bounds_error_mm':bounds_error,'source_bounds_mm':list(source.bounding_box()),'result_bounds_mm':list(result.bounding_box()),
            'void_probes':probes,'result_status':str(result.status())},
        'fit_approved':False,'contact_forces':None,'limits':['No geometric repair','Piecewise-linear mesh approximation; not exact analytic threads','No manufacturing fit, material, strength, clearance or torque certification']}
    return result,report


def export_candidate(solid,report,out_dir):
    """Write indexed float64 mesh and PLY; STL is offered only if strict roundtrip passes."""
    np,trimesh,manifold=_deps();out=Path(out_dir);out.mkdir(parents=True,exist_ok=True)
    raw=solid.to_mesh64();vertices=np.asarray(raw.vert_properties)[:,:3];faces=np.asarray(raw.tri_verts)
    # Only equal coordinates are indexed together, matching strict STL loader.
    vertices,index=np.unique(vertices,axis=0,return_inverse=True);faces=index[faces]
    tm=trimesh.Trimesh(vertices=vertices,faces=faces,process=False,validate=False)
    if not tm.is_watertight or not tm.is_winding_consistent or tm.volume<=0:
        raise ValueError('Output topology failed independent trimesh check')
    np.savez_compressed(out/'mesh.npz',vertices_mm=vertices,triangles=faces)
    with np.load(out/'mesh.npz',allow_pickle=False) as indexed:
        recovered_indexed=manifold.Manifold(manifold.Mesh64(np.ascontiguousarray(indexed['vertices_mm']),np.ascontiguousarray(indexed['triangles'],dtype=np.uint64)))
    indexed_volume=checked(recovered_indexed)
    indexed_error=abs(indexed_volume-solid.volume())
    if indexed_error>report['recipe']['verification']['volume_tolerance_mm3']:
        raise ValueError('Indexed mesh Manifold roundtrip failed')
    if len(vertices)>=2**32:raise ValueError('PLY index range exceeded')
    header=('ply\nformat binary_little_endian 1.0\ncomment coordinates '+report['common_frame']+' units mm\nelement vertex '+str(len(vertices))+'\nproperty double x\nproperty double y\nproperty double z\nelement face '+str(len(faces))+'\nproperty list uchar uint vertex_indices\nend_header\n').encode()
    records=np.empty(len(faces),dtype=[('count','u1'),('vertices','<u4',(3,))]);records['count']=3;records['vertices']=faces
    (out/'mesh.ply').write_bytes(header+vertices.astype('<f8').tobytes()+records.tobytes())
    loaded=trimesh.load(out/'mesh.ply',process=False)
    if not loaded.is_watertight or not loaded.is_winding_consistent or abs(loaded.volume-tm.volume)>report['recipe']['verification']['volume_tolerance_mm3']:
        raise ValueError('Indexed PLY roundtrip failed')
    report['exports']={'indexed_npz':{'path':'mesh.npz','sha256':digest(out/'mesh.npz'),'manifold_status':str(recovered_indexed.status()),'volume_roundtrip_error_mm3':indexed_error},'indexed_ply':{'path':'mesh.ply','sha256':digest(out/'mesh.ply'),'coordinate_precision':'float64','watertight':True,'volume_roundtrip_error_mm3':abs(loaded.volume-tm.volume)}}
    stl=out/'mesh.stl';stl.write_bytes(tm.export(file_type='stl'))
    try:
        recovered=load_stl(stl,sha256=digest(stl),units='mm',coordinates=report['common_frame'])
        error=abs(recovered.solid.volume()-solid.volume())
        if error>report['recipe']['verification']['stl_volume_tolerance_mm3']:
            raise ValueError('Float32 STL volume roundtrip tolerance exceeded')
        report['exports']['stl']={'path':'mesh.stl','sha256':digest(stl),'status':'strict-reimport-pass','volume_roundtrip_error_mm3':error}
    except ValueError as exc:
        stl.rename(out/'REJECTED-export.stl')
        report['exports']['stl']={'status':'rejected','reason':str(exc),'usable':False}
    report['exports']['triangles']=len(faces)
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    return report
