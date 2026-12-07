"""Reuse existing flanged bearing material field; retain envelope-only scope."""
import math
from ..profiles.flanged_bearing import shape_rows
VERSION='rotating-envelope-adapter-1'
KEYS=('inner_diameter_mm','outer_diameter_mm','width_mm','flange_diameter_mm','flange_thickness_mm')


def definition():
    fields={k:dict(type='number',minimum=.01,maximum=10000,title=k.replace('_',' ')) for k in KEYS}
    fields['units']=dict(const='mm')
    return dict(family_id='flanged-bearing-envelope',category_id='rotating-drive',title='Flanged bearing envelope',
                generator=dict(entrypoint=__name__+'.build',version=VERSION),parameter_schema=dict(type='object',additionalProperties=False,required=list(fields),properties=fields),
                native_generation_supported=False)


def build(parameters):
    if not isinstance(parameters,dict) or set(parameters)!=set(KEYS)|{'units'}:raise ValueError('Exact envelope dimensions and units required')
    if parameters['units']!='mm':raise ValueError('Explicit mm required')
    for key in KEYS:
        v=parameters[key]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not .01<=v<=10000:raise ValueError('Invalid '+key)
    bundle=shape_rows(name='flanged-bearing-envelope',**parameters)
    return dict(schema='polari.mechanical-family-definition.v1',family_id='flanged-bearing-envelope',category_id='rotating-drive',
                generator=definition()['generator'],parameters=dict(parameters),units='mm',coverage='envelope-only',math_bundle=bundle,
                limits=[bundle['spec']['limits'],'Source two-ring bearing geometry and physical mass are not reproduced.'],source_equivalent=False)
