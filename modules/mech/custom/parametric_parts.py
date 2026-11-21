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
# Pin each family independently: extending the registry must not invalidate
# existing spacer/plate recipes or their already-generated representations.
FAMILY_GENERATORS = {
    'annular-spacer': VERSION,
    'drilled-plate': VERSION,
    'solid-round-rod': 'compact-round-rod-1',
    'rectangular-tube': 'compact-rectangular-tube-1',
    'voron-deck-panel': 'compact-voron-deck-1',
    'voron-mgn7-rail': 'compact-voron-rail-1',
}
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
        ('solid-round-rod', 'Solid round rod', ['diameter_mm', 'length_mm'], [8, 100]),
        ('rectangular-tube', 'Rectangular tube', ['width_mm', 'height_mm', 'wall_mm', 'length_mm'], [20, 10, 1, 100]),
    ]:
        feature = dict(type='object', additionalProperties=False,
            required=['id', 'kind', 'x_mm', 'y_mm', 'diameter_mm'], properties={
                'id': dict(type='string', pattern='^[A-Za-z][A-Za-z0-9_-]{0,47}$'),
                'kind': dict(const='through-hole'),
                'x_mm': _number_schema('X position (mm)', False),
                'y_mm': _number_schema('Y position (mm)', False),
                'diameter_mm': _number_schema('Diameter (mm)')})
        constraints = {
            'annular-spacer': ['Dimensions 0.01 to 10000 mm; wall at least 0.01 mm.', 'Bore smaller than outer diameter.'],
            'drilled-plate': ['Holes need at least 0.01 mm edge clearance.', 'Holes need at least 0.01 mm separation.', 'Feature IDs unique and stable.'],
            'solid-round-rod': ['Diameter and length 0.01 to 10000 mm.', 'No additional features in v1.'],
            'rectangular-tube': ['Dimensions 0.01 to 10000 mm.', 'Uniform wall; inner width and height each at least 0.01 mm.', 'No additional features in v1.'],
        }
        result.append(dict(id=family, title=title, generator=FAMILY_GENERATORS[family],
            schema=dict(type='object', additionalProperties=False,
                required=['schema', 'family', 'units', 'parameters', 'features'], properties={
                    'schema': dict(const=SCHEMA), 'family': dict(const=family), 'units': dict(const='mm'),
                    'parameters': dict(type='object', additionalProperties=False, required=dims,
                        properties={d: _number_schema(d.replace('_mm','').replace('_',' ').capitalize()+' (mm)') for d in dims}),
                    'features': dict(type='array', maxItems=MAX_HOLES if family=='drilled-plate' else 0, items=feature)}),
            default=dict(schema=SCHEMA, family=family, units='mm', parameters=dict(zip(dims, defaults)), features=[]),
            constraints=constraints[family],
            frame='Centered XY; bottom face Z=0; through-holes parallel to +Z.',
            qualification='Ideal sharp geometry; no manufacturing tolerance or physical qualification.'))
    result.append(dict(id='voron-deck-panel', title='Voron 0.2 deck panel', generator=FAMILY_GENERATORS['voron-deck-panel'],
        schema=dict(type='object',additionalProperties=False,required=['schema','family','units','parameters','features'],
            properties=dict(schema=dict(const=SCHEMA),family=dict(const='voron-deck-panel'),units=dict(const='mm'),
                parameters=dict(type='object',additionalProperties=False,required=['thickness_mm'],properties=dict(thickness_mm=dict(type='number',title='Thickness (mm)',minimum=0.5,maximum=12))),
                features=dict(type='array',maxItems=0))),
        default=dict(schema=SCHEMA,family='voron-deck-panel',units='mm',parameters=dict(thickness_mm=3),features=[]),
        constraints=['Fixed source outline; thickness 0.5 to 12 mm.', 'Edited thickness is a new design, not source-qualified.'],
        frame='Source XZ outline at Y=0; thickness along +Y.',
        qualification='Exact native profile; source comparison and physical qualification are separate.'))
    from .families.voron_profiles import definitions
    rail=next(d for d in definitions() if d['family_id']=='voron-mgn7-rail')
    props=copy.deepcopy(rail['parameter_schema']['properties'])
    for key,field in props.items():
        field['title']=key.replace('_mm','').replace('_',' ').capitalize()+(' (mm)' if key.endswith('_mm') else '')
    result.append(dict(id='voron-mgn7-rail',title='Voron MGN7 rail',generator=FAMILY_GENERATORS['voron-mgn7-rail'],
        schema=dict(type='object',additionalProperties=False,required=['schema','family','units','parameters','features'],
            properties=dict(schema=dict(const=SCHEMA),family=dict(const='voron-mgn7-rail'),units=dict(const='mm'),
                parameters=dict(type='object',additionalProperties=False,required=list(props),properties=props),features=dict(type='array',maxItems=0))),
        default=dict(schema=SCHEMA,family='voron-mgn7-rail',units='mm',parameters=rail['default_recipe']['parameters'],features=[]),
        constraints=['Fixed grooved section and hole diameters; length 10 to 500 mm.',
            'Hole count is an integer from 1 to 32; entries must fit inside the rail and cannot overlap.',
            'Station i = first hole + i × pitch. Edited designs are not source-qualified.'],
        frame=rail['frame'],qualification='Full native rail; carriage mechanics, fit and physical qualification are separate.'))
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
    if recipe['family']=='voron-mgn7-rail':
        from .families import voron_profiles
        if fs:raise ValueError('Rail supports only its bounded mounting pattern')
        r=voron_profiles.default_recipe('voron-mgn7-rail');r['parameters']=p
        p=voron_profiles.normalize(r)['parameters']
    elif recipe['family']=='voron-deck-panel':
        if fs or not 0.5<=p['thickness_mm']<=12:
            raise ValueError('Deck supports only thickness 0.5 to 12 mm and no added features')
    elif recipe['family']=='annular-spacer':
        from .profiles.annular_spacer import specification
        specification(**p, units='mm')
        if (p['outer_diameter_mm']-p['inner_diameter_mm'])/2 < MIN_DIMENSION_MM:
            raise ValueError('Spacer wall must be at least 0.01 mm')
        if fs:
            raise ValueError('Spacer does not support additional features in v1')
    elif recipe['family'] in ('solid-round-rod', 'rectangular-tube'):
        if fs:
            raise ValueError('Rod and tube do not support additional features in v1')
        if recipe['family']=='rectangular-tube':
            if min(p['width_mm']-2*p['wall_mm'], p['height_mm']-2*p['wall_mm']) < MIN_DIMENSION_MM:
                raise ValueError('Tube inner width and height must each be at least 0.01 mm')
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
    recipe=normalize(recipe)
    identity=dict(generator=FAMILY_GENERATORS[recipe['family']],recipe=recipe)
    if recipe['family']=='voron-deck-panel':identity['analytic_profile']=deck_profile(recipe)
    if recipe['family']=='voron-mgn7-rail':identity['rail_definition']=rail_definition(recipe)
    return hashlib.sha256(canonical_json(identity).encode()).hexdigest()


def deck_profile(recipe):
    from .families import voron_profiles
    r=voron_profiles.default_recipe('voron-deck-panel');r['parameters']=recipe['parameters']
    return voron_profiles.compile_recipe(r)['analytic_profile']


def rail_definition(recipe):
    from .families import voron_profiles
    r=voron_profiles.default_recipe('voron-mgn7-rail');r['parameters']=recipe['parameters']
    return voron_profiles.compile_recipe(r)


def compile_recipe(recipe):
    """Emit primitive MathShape rows or a pinned analytic profile plus local datums."""
    recipe=normalize(recipe); p=recipe['parameters']; rev=revision(recipe)
    generator=FAMILY_GENERATORS[recipe['family']]
    if recipe['family']=='voron-mgn7-rail':
        definition=rail_definition(recipe)
        return dict(recipe=recipe,revision=rev,generator=generator,shape_ref='compact-'+rev,
            rail_definition=definition,shape_units='cm',mm_per_shape_unit=10,
            interfaces=definition['features'],verification=dict(status='not-checked',scope='Full nominal rail; source equivalence, carriage interfaces and physical qualification not checked.'))
    if recipe['family']=='voron-deck-panel':
        t=p['thickness_mm']
        return dict(recipe=recipe,revision=rev,generator=generator,shape_ref='compact-'+rev,
            analytic_profile=deck_profile(recipe),shape_units='cm',mm_per_shape_unit=10,
            interfaces=[dict(id='bottom',kind='plane',origin_mm=[0,0,0],axis=[0,-1,0]),
                        dict(id='top',kind='plane',origin_mm=[0,t,0],axis=[0,1,0])],
            verification=dict(status='not-checked',scope='Nominal source profile; source equivalence and physical qualification not checked.'))
    name='compact-'+rev; rows=[]; t=p.get('thickness_mm',p.get('length_mm')); interfaces=[
        dict(id='bottom',kind='plane',origin_mm=[0,0,0],axis=[0,0,-1]),
        dict(id='top',kind='plane',origin_mm=[0,0,t],axis=[0,0,1])]
    def primitive(suffix, kind, params):
        n=name+'-'+suffix
        rows.append(dict(name=n,family='primitive',primitive_kind=kind,parameters_json=canonical_json(params),provenance_id=generator))
        return n
    if recipe['family']=='annular-spacer':
        outer=p['outer_diameter_mm']; inner=p['inner_diameter_mm']
        base=primitive('base-blank','cylinder',dict(radius=outer/20,height=t/10,axis='z',center=[0,0,t/20]))
        holes=[primitive('base-bore','cylinder',dict(radius=inner/20,height=t/10,axis='z',center=[0,0,t/20]))]
        bounds=[[-outer/20,outer/20],[-outer/20,outer/20],[0,t/10]]
        interfaces.append(dict(id='axis',kind='bore',origin_mm=[0,0,0],axis=[0,0,1],diameter_mm=inner,depth_mm=t))
    elif recipe['family']=='solid-round-rod':
        diameter=p['diameter_mm']
        base=primitive('base-blank','cylinder',dict(radius=diameter/20,height=t/10,axis='z',center=[0,0,t/20]))
        holes=[]
        bounds=[[-diameter/20,diameter/20],[-diameter/20,diameter/20],[0,t/10]]
        interfaces.append(dict(id='axis',kind='axial',origin_mm=[0,0,0],axis=[0,0,1],diameter_mm=diameter,length_mm=t))
    elif recipe['family']=='rectangular-tube':
        w,h,wall=p['width_mm'],p['height_mm'],p['wall_mm']
        iw,ih=w-2*wall,h-2*wall
        base=primitive('base-blank','box',dict(size=[w/10,h/10,t/10],center=[0,0,t/20]))
        holes=[primitive('base-interior','box',dict(size=[iw/10,ih/10,t/10],center=[0,0,t/20]))]
        bounds=[[-w/20,w/20],[-h/20,h/20],[0,t/10]]
        # Inner-wall normals point out of material into the tube cavity.
        for suffix,origin,axis in [
                ('x-positive',[iw/2,0,0],[-1,0,0]), ('x-negative',[-iw/2,0,0],[1,0,0]),
                ('y-positive',[0,ih/2,0],[0,-1,0]), ('y-negative',[0,-ih/2,0],[0,1,0])]:
            interfaces.append(dict(id='inner-'+suffix,kind='plane',origin_mm=origin,axis=axis))
    else:
        w,h=p['width_mm'],p['height_mm']
        base=primitive('base-blank','box',dict(size=[w/10,h/10,t/10],center=[0,0,t/20])); holes=[]
        bounds=[[-w/20,w/20],[-h/20,h/20],[0,t/10]]
        for f in recipe['features']:
            holes.append(primitive('feature-'+f['id'],'cylinder',dict(radius=f['diameter_mm']/20,height=t/10,axis='z',center=[f['x_mm']/10,f['y_mm']/10,t/20])))
            interfaces.append(dict(id=f['id'],kind='bore',origin_mm=[f['x_mm'],f['y_mm'],0],axis=[0,0,1],diameter_mm=f['diameter_mm'],depth_mm=t))
    rows.append(dict(name=name,family='csg',csg_json=canonical_json(dict(op='difference' if holes else 'union',shapes=[base]+holes)),parameters_json='{}',bounds_json=canonical_json(bounds),provenance_id=generator))
    return dict(recipe=copy.deepcopy(recipe),revision=rev,generator=generator,shape_ref=name,
                rows={'MathShapeDefinition':rows},shape_units='cm',mm_per_shape_unit=10,interfaces=interfaces,
                verification=dict(status='not-checked',scope='Ideal nominal geometry only; material and finish are separate bindings.'))


def preview(recipe, resolution=24):
    from .threads.metric_basic import manager_from_rows
    from mathshapes.custom.shape_analysis import sample_surface
    if isinstance(resolution,bool) or not isinstance(resolution,int) or not 8<=resolution<=48:
        raise ValueError('Resolution must be an integer from 8 to 48')
    out=compile_recipe(recipe)
    if 'analytic_profile' in out or 'rail_definition' in out:
        from .cad_generation import native_preview
        return native_preview(recipe)
    mesh=sample_surface(manager_from_rows(out['rows']),out['shape_ref'],n=resolution)
    if not mesh.get('ok'):
        raise ValueError('Existing shape sampler refused: '+str(mesh))
    return dict(ok=True,**out,mesh=mesh,preview_only=True,
                preview_warnings=['Sampled display mesh: small holes or thin walls may be unresolved. Use native CAD equivalence checks for geometry verification.'])
