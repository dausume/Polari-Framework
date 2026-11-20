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
    nodes=[]
    for row in compiled['rows']['MathShapeDefinition']:
        if row['family']=='primitive':
            nodes.append(dict(id=row['name'],kind=row['primitive_kind'],parameters=json.loads(row['parameters_json'])))
        elif row['family']=='csg':
            csg=json.loads(row['csg_json'])
            nodes.append(dict(id=row['name'],kind='csg',op=csg['op'],children=csg['shapes']))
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
