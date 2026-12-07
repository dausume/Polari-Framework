"""Compact recipe generation through the existing CAD provider and metering seam.

The backend compiles supported shape rows to a bounded declarative plan; only the
CAD worker imports FreeCAD. Geometry equations remain in existing generators.
"""
import base64
import hashlib
import io
import json
import zipfile
from .parametric_parts import compile_recipe, canonical_json

PLAN_SCHEMA = 'polari.native-cad-plan.v1'
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024


def generation_plan(recipe):
    compiled=compile_recipe(recipe)
    if 'rail_definition' in compiled:
        return dict(schema='polari.native-rail-plan.v1',units='mm',rail_definition=compiled['rail_definition'],
            recipe=compiled['recipe'],generator=compiled['generator'],geometry_revision=compiled['revision'],interfaces=compiled['interfaces'])
    if 'analytic_profile' in compiled:
        return dict(schema='polari.native-profile-plan.v1',units='mm',
            analytic_profile=compiled['analytic_profile'],recipe=compiled['recipe'],generator=compiled['generator'],
            geometry_revision=compiled['revision'],interfaces=compiled['interfaces'])
    nodes=[]
    for row in compiled['rows']['MathShapeDefinition']:
        if row['family']=='primitive':
            nodes.append(dict(id=row['name'],kind=row['primitive_kind'],parameters=json.loads(row['parameters_json'])))
        elif row['family']=='csg':
            csg=json.loads(row['csg_json'])
            nodes.append(dict(id=row['name'],kind='csg',op=csg['op'],children=csg['shapes']))
        elif row['family']=='quadric':
            # flat-printable slot T-nut (tslot-nut-sloped): a plane half-space, material where p^T Q p <= 0 (cm).
            # Carried in the plan as data; the CAD worker's support for it is NOT claimed (it builds families by hand).
            nodes.append(dict(id=row['name'],kind='half-space',quadric=json.loads(row['quadric_matrix_json'])))
        else:
            raise ValueError('Unsupported native generation shape family')
    return dict(schema=PLAN_SCHEMA,units=compiled['shape_units'],nodes=nodes,root=compiled['shape_ref'],
                recipe=compiled['recipe'],generator=compiled['generator'],geometry_revision=compiled['revision'],
                interfaces=compiled['interfaces'])


def generate(recipe):
    from mathshapes import cad_remote
    payload=generation_plan(recipe)
    result=cad_remote.remote_post('/cad/generate',payload,payload_classes=('MathShapeDefinition',))
    if not isinstance(result,dict) or result.get('ok') is not True:
        return dict(ok=False,error=result.get('error','CAD worker refused generation') if isinstance(result,dict) else 'Invalid CAD worker response',
                    status='unavailable',suggestion=result.get('suggestion') if isinstance(result,dict) else None)
    try:
        if result.get('geometry_revision')!=payload['geometry_revision']:
            raise ValueError('Worker returned a different geometry revision')
        if result.get('plan_sha256')!=hashlib.sha256(canonical_json(payload).encode()).hexdigest():
            raise ValueError('Worker returned a different generation plan')
        if result.get('format')!='fcstd' or result.get('filename')!='compact-'+payload['geometry_revision']+'.FCStd' or result.get('contentType')!='application/octet-stream':
            raise ValueError('Worker did not return the expected native FCStd artifact')
        encoded=result.get('contentBase64')
        if not isinstance(encoded,str) or len(encoded)>((MAX_ARTIFACT_BYTES+2)//3)*4:
            raise ValueError('Worker artifact exceeds supported size')
        raw=base64.b64decode(encoded,validate=True)
        if len(raw)>MAX_ARTIFACT_BYTES or hashlib.sha256(raw).hexdigest()!=result.get('sha256'):
            raise ValueError('Worker artifact digest mismatch')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if 'Document.xml' not in archive.namelist():
                raise ValueError('Worker artifact is not a native FCStd document')
        verification=result.get('verification') or {}
        if not isinstance(verification,dict):
            raise ValueError('Worker verification report must be an object')
        if verification.get('status')!='roundtrip-passed' or verification.get('source_equivalence_checked') is not False or verification.get('physical_qualification') is not False:
            raise ValueError('Worker did not supply a scoped round-trip report')
        return result
    except (ValueError,TypeError,KeyError,zipfile.BadZipFile) as exc:
        return dict(ok=False,status='invalid-worker-output',error=str(exc))


def native_preview(recipe):
    """Tessellation of the generated exact native solid, expressed in renderer cm."""
    import math
    from mathshapes import cad_remote
    payload=generation_plan(recipe)
    result=cad_remote.remote_post('/cad/preview',payload,payload_classes=('MathShapeDefinition',))
    if not isinstance(result,dict) or result.get('ok') is not True:
        raise ValueError(result.get('error','Native preview unavailable') if isinstance(result,dict) else 'Invalid native preview response')
    if result.get('geometry_revision')!=payload['geometry_revision'] or result.get('plan_sha256')!=hashlib.sha256(canonical_json(payload).encode()).hexdigest():
        raise ValueError('Native preview revision/plan mismatch')
    mesh=result.get('mesh');points=mesh.get('points') if isinstance(mesh,dict) else None;triangles=mesh.get('triangles') if isinstance(mesh,dict) else None
    if result.get('shape_units')!='cm' or not isinstance(points,list) or not 3<=len(points)<=200000 or not isinstance(triangles,list) or not 1<=len(triangles)<=400000:
        raise ValueError('Invalid bounded native mesh')
    if any(not isinstance(p,list) or len(p)!=3 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or abs(x)>1000 for x in p) for p in points):
        raise ValueError('Invalid native mesh coordinates')
    if any(not isinstance(t,list) or len(t)!=3 or any(type(i) is not int or not 0<=i<len(points) for i in t) for t in triangles):
        raise ValueError('Invalid native mesh triangles')
    return dict(ok=True,**compile_recipe(recipe),mesh=mesh,preview_only=True,preview_kind='native-tessellation',
        preview_warnings=['Tessellated from the full native solid at 0.1 mm deflection; source equivalence, fit and physical suitability are not checked.'])
