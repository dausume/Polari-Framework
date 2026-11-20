"""Versioned compact recipes; adapters to existing MathShapes primitives/CSG.

Pure preview: no catalog mutation, arbitrary code evaluation or material defaults.
Dimensions are mm, shape rows are cm. Geometry identity excludes material/finish;
those belong to separate simulation/render bindings on the containing part.
"""
import copy
import hashlib
import json
import math
import re

SCHEMA = 'polari.compact-part.v1'
VERSION = 'compact-primitives-1'
MIN_DIMENSION_MM = 0.01
MAX_DIMENSION_MM = 10000
MAX_HOLES = 32


def _number_schema(title, positive=True):
    return dict(type='number', title=title, **({'minimum': MIN_DIMENSION_MM} if positive else {'minimum': -MAX_DIMENSION_MM}), maximum=MAX_DIMENSION_MM)


def family_schemas():
    """JSON Schema plus UI hints; cross-field constraints enforced by normalize."""
    result = []
    for family, title, dims, defaults in [
        ('annular-spacer', 'Annular spacer', ['inner_diameter_mm', 'outer_diameter_mm', 'thickness_mm'], [3, 7, 2]),
        ('drilled-plate', 'Plate with through-holes', ['width_mm', 'height_mm', 'thickness_mm'], [40, 20, 6]),
    ]:
        feature = dict(type='object', additionalProperties=False,
            required=['id', 'kind', 'x_mm', 'y_mm', 'diameter_mm'], properties={
                'id': dict(type='string', pattern='^[A-Za-z][A-Za-z0-9_-]{0,47}$'),
                'kind': dict(const='through-hole'),
                'x_mm': _number_schema('X position (mm)', False),
                'y_mm': _number_schema('Y position (mm)', False),
                'diameter_mm': _number_schema('Diameter (mm)')})
        result.append(dict(id=family, title=title, generator=VERSION,
            schema=dict(type='object', additionalProperties=False,
                required=['schema', 'family', 'units', 'parameters', 'features'], properties={
                    'schema': dict(const=SCHEMA), 'family': dict(const=family), 'units': dict(const='mm'),
                    'parameters': dict(type='object', additionalProperties=False, required=dims,
                        properties={d: _number_schema(d.replace('_mm','').replace('_',' ').capitalize()+' (mm)') for d in dims}),
                    'features': dict(type='array', maxItems=MAX_HOLES if family=='drilled-plate' else 0, items=feature)}),
            default=dict(schema=SCHEMA, family=family, units='mm', parameters=dict(zip(dims, defaults)), features=[]),
            constraints=['Dimensions 0.01 to 10000 mm; wall at least 0.01 mm.', 'Bore smaller than outer diameter.'] if family=='annular-spacer' else
                ['Holes need at least 0.01 mm edge clearance.', 'Holes need at least 0.01 mm separation.', 'Feature IDs unique and stable.'],
            frame='Centered XY; bottom face Z=0; through-holes parallel to +Z.',
            qualification='Ideal sharp geometry; no manufacturing tolerance or physical qualification.'))
    return result


def _keys(obj, expected, label):
    if not isinstance(obj, dict) or set(obj) != set(expected):
        raise ValueError(label+' requires exactly: '+', '.join(expected))


def _num(value, label, positive=True):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(label+' must be a number')
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(label+' is outside supported range') from exc
    if not math.isfinite(value) or abs(value)>MAX_DIMENSION_MM or (positive and value<MIN_DIMENSION_MM):
        raise ValueError(label+' outside finite supported range')
    return 0.0 if value==0 else value


def normalize(recipe):
    _keys(recipe, ['schema','family','units','parameters','features'], 'Recipe')
    if recipe['schema'] != SCHEMA or recipe['units'] != 'mm':
        raise ValueError('Supported recipe schema and explicit mm units required')
    schema = next((s for s in family_schemas() if s['id']==recipe['family']), None)
    if schema is None:
        raise ValueError('Unsupported family')
    dims = schema['schema']['properties']['parameters']['required']
    _keys(recipe['parameters'], dims, 'Parameters')
    p = {k: _num(recipe['parameters'][k], k) for k in dims}
    fs = recipe['features']
    if not isinstance(fs, list) or len(fs)>MAX_HOLES:
        raise ValueError('Features must be a list with at most 32 entries')
    features = []
    if recipe['family']=='annular-spacer':
        from .profiles.annular_spacer import specification
        specification(**p, units='mm')
        if (p['outer_diameter_mm']-p['inner_diameter_mm'])/2 < MIN_DIMENSION_MM:
            raise ValueError('Spacer wall must be at least 0.01 mm')
        if fs:
            raise ValueError('Spacer does not support additional features in v1')
    else:
        for f in fs:
            _keys(f, ['id','kind','x_mm','y_mm','diameter_mm'], 'Hole')
            if not isinstance(f['id'], str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,47}', f['id']):
                raise ValueError('Invalid feature ID')
            if f['id'] in {'bottom','top','axis'} or any(h['id']==f['id'] for h in features):
                raise ValueError('Duplicate or reserved feature ID')
            if f['kind']!='through-hole':
                raise ValueError('Only through-hole supported')
            h = dict(id=f['id'], kind=f['kind'], **{k:_num(f[k],k,k=='diameter_mm') for k in ['x_mm','y_mm','diameter_mm']})
            r=h['diameter_mm']/2
            if p['width_mm']/2-abs(h['x_mm'])-r<MIN_DIMENSION_MM or p['height_mm']/2-abs(h['y_mm'])-r<MIN_DIMENSION_MM:
                raise ValueError('Hole must lie strictly inside plate')
            if any(math.hypot(h['x_mm']-o['x_mm'],h['y_mm']-o['y_mm']) < r+o['diameter_mm']/2+MIN_DIMENSION_MM for o in features):
                raise ValueError('Holes cannot overlap or touch')
            features.append(h)
    return dict(schema=SCHEMA, family=recipe['family'], units='mm', parameters=p, features=sorted(features,key=lambda f:f['id']))


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def revision(recipe):
    return hashlib.sha256(canonical_json(dict(generator=VERSION,recipe=normalize(recipe))).encode()).hexdigest()


def compile_recipe(recipe):
    """Emit real MathShapeDefinition rows plus stable part-local interfaces."""
    recipe=normalize(recipe); p=recipe['parameters']; rev=revision(recipe)
    name='compact-'+rev; rows=[]; t=p['thickness_mm']; interfaces=[
        dict(id='bottom',kind='plane',origin_mm=[0,0,0],axis=[0,0,-1]),
        dict(id='top',kind='plane',origin_mm=[0,0,t],axis=[0,0,1])]
    def primitive(suffix, kind, params):
        n=name+'-'+suffix
        rows.append(dict(name=n,family='primitive',primitive_kind=kind,parameters_json=canonical_json(params),provenance_id=VERSION))
        return n
    if recipe['family']=='annular-spacer':
        outer=p['outer_diameter_mm']; inner=p['inner_diameter_mm']
        base=primitive('base-blank','cylinder',dict(radius=outer/20,height=t/10,axis='z',center=[0,0,t/20]))
        holes=[primitive('base-bore','cylinder',dict(radius=inner/20,height=t/10,axis='z',center=[0,0,t/20]))]
        bounds=[[-outer/20,outer/20],[-outer/20,outer/20],[0,t/10]]
        interfaces.append(dict(id='axis',kind='bore',origin_mm=[0,0,0],axis=[0,0,1],diameter_mm=inner,depth_mm=t))
    else:
        w,h=p['width_mm'],p['height_mm']
        base=primitive('base-blank','box',dict(size=[w/10,h/10,t/10],center=[0,0,t/20])); holes=[]
        bounds=[[-w/20,w/20],[-h/20,h/20],[0,t/10]]
        for f in recipe['features']:
            holes.append(primitive('feature-'+f['id'],'cylinder',dict(radius=f['diameter_mm']/20,height=t/10,axis='z',center=[f['x_mm']/10,f['y_mm']/10,t/20])))
            interfaces.append(dict(id=f['id'],kind='bore',origin_mm=[f['x_mm'],f['y_mm'],0],axis=[0,0,1],diameter_mm=f['diameter_mm'],depth_mm=t))
    rows.append(dict(name=name,family='csg',csg_json=canonical_json(dict(op='difference' if holes else 'union',shapes=[base]+holes)),parameters_json='{}',bounds_json=canonical_json(bounds),provenance_id=VERSION))
    return dict(recipe=copy.deepcopy(recipe),revision=rev,generator=VERSION,shape_ref=name,
                rows={'MathShapeDefinition':rows},shape_units='cm',mm_per_shape_unit=10,interfaces=interfaces,
                verification=dict(status='not-checked',scope='Ideal nominal geometry only; material and finish are separate bindings.'))


def preview(recipe, resolution=24):
    from .threads.metric_basic import manager_from_rows
    from mathshapes.custom.shape_analysis import sample_surface
    if isinstance(resolution,bool) or not isinstance(resolution,int) or not 8<=resolution<=48:
        raise ValueError('Resolution must be an integer from 8 to 48')
    out=compile_recipe(recipe)
    mesh=sample_surface(manager_from_rows(out['rows']),out['shape_ref'],n=resolution)
    if not mesh.get('ok'):
        raise ValueError('Existing shape sampler refused: '+str(mesh))
    return dict(ok=True,**out,mesh=mesh,preview_only=True,
                preview_warnings=['Sampled display mesh: small holes or thin walls may be unresolved. Use native CAD equivalence checks for geometry verification.'])
