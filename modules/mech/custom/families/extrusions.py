"""Pinned NopSCADlib extrusion adapter; never aliases the Voron CAD profile."""
import hashlib
import json
import math
from ..profiles import makerbeam_field, makerbeam_xl

VERSION='extrusion-family-adapters-1'
FAMILY='nop-makerbeam-xl'


def definitions():
    return [dict(family_id=FAMILY,category_id='extrusions',title='NopSCADlib MakerBeam XL profile',
        parameter_schema=dict(type='object',additionalProperties=False,required=['length_mm','units'],properties={
            'length_mm':dict(type='number',minimum=.01,maximum=10000,title='Length (mm)'), 'units':dict(const='mm')}),
        default_parameters=dict(length_mm=200,units='mm'),
        generator=dict(entrypoint=__name__+'.build',version=VERSION),native_generation_supported=False,
        note='Final composed field with source-specific profile. Actual Voron 1515 is a separate imported profile, not an alias.')]


def _parameters(parameters):
    if not isinstance(parameters,dict) or set(parameters)!={'length_mm','units'} or parameters['units']!='mm':
        raise ValueError('Explicit length_mm and mm units required')
    value=parameters['length_mm']
    if isinstance(value,bool) or not isinstance(value,(int,float)):
        raise ValueError('Finite numeric length required')
    try:value=float(value)
    except OverflowError as exc:raise ValueError('Length outside supported range') from exc
    if not math.isfinite(value) or not .01<=value<=10000:raise ValueError('Length outside supported range')
    return dict(length_mm=value,units='mm')


def build(family_id,parameters):
    if family_id!=FAMILY:raise ValueError('Only pinned Nop MakerBeam XL supported; Voron profile cannot be substituted')
    p=_parameters(parameters)
    identity=hashlib.sha256(json.dumps(dict(family=FAMILY,parameters=p,version=VERSION),sort_keys=True).encode()).hexdigest()
    bundle=makerbeam_field.field_rows(p['length_mm'],name='extrusion-'+identity,units=p['units'])
    spec=bundle['profile_spec']
    return dict(schema='polari.family-math-definition.v1',family_id=FAMILY,category_id='extrusions',
        generator=dict(entrypoint='mech.custom.profiles.makerbeam_field.field_rows',version=makerbeam_field.VERSION,adapter_version=VERSION),
        parameters=p,units='mm',coverage=dict(kind='whole-part-nominal-profile',region='Uniform pinned Nop profile extruded along local +Z.',
            omitted=['end taps','cross drilling','machining','tolerances','actual Voron profile identity']),
        source_refs=[spec['source'],spec['geometry_source']],math_bundle=bundle,
        native_reference=dict(engine='FreeCAD',route=__name__+'.build_native',status='existing native_extrusions adapter',equivalence=False),
        qualification=dict(final_field_required=True,blank_is_not_part=True,fit_certified=False,physical_qualification=False,
            native_geometry_equivalence=False,voron_source_equivalence=False,
            limits=spec['limitations']))


def build_native(doc,parameters):
    """Reuse native_extrusions with the same verified profile tuple; no new CAD formula."""
    from ..freecad.native_extrusions import build as native_build
    p=_parameters(parameters);spec=makerbeam_xl.profile_spec(p['length_mm'])
    group=doc.addObject('App::Part','NopMakerbeamXL')
    dimensions={key:str(value) for key,value in spec['dimensions_mm'].items()}
    return native_build(doc,group,dimensions)
