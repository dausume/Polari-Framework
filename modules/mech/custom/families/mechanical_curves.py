"""Mechanical helical-path math configuration using the existing matrix engine.

A curve is not a spring solid or stiffness model. Source curves can be compared
against this ideal helix without substituting it for their full CAD geometry.
"""
import json
import math
import hashlib
from types import SimpleNamespace

VERSION='mechanical-helix-curve-1'
KEYS=('radius_mm','pitch_mm','turns','start_mm','phase_rad','handedness','units')


def definition():
    def number(title,minimum=.01,maximum=10000):return dict(type='number',title=title,minimum=minimum,maximum=maximum)
    properties={k:number(k.replace('_',' '),0 if k=='start_mm' else .01) for k in KEYS[:4]}
    properties.update(phase_rad=number('Phase (rad)',-2*math.pi,2*math.pi),handedness=dict(enum=['RH','LH']),units=dict(const='mm'))
    properties['turns']['maximum']=1000
    return dict(family_id='mechanical-helix-curve',category_id='compliant-articulated',title='Mechanical helix path (curve only)',
                parameter_schema=dict(type='object',additionalProperties=False,required=list(KEYS),properties=properties),
                default_parameters=dict(radius_mm=2.5,pitch_mm=2,turns=10,start_mm=2,phase_rad=0,handedness='LH',units='mm'),
                generator=dict(entrypoint=__name__+'.build',version=VERSION),native_generation_supported=False)


def build(parameters):
    if not isinstance(parameters,dict) or set(parameters)!=set(KEYS):raise ValueError('Exact helix parameter fields required')
    p=dict(parameters)
    if p['units']!='mm' or p['handedness'] not in ('RH','LH'):raise ValueError('Explicit mm units and RH/LH required')
    for key,schema in definition()['parameter_schema']['properties'].items():
        if schema.get('type')!='number':continue
        v=p[key]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not schema['minimum']<=v<=schema['maximum']:
            raise ValueError('Parameter outside finite supported range: '+key)
        p[key]=float(v)
    if p['pitch_mm']*p['turns']>10000:raise ValueError('Helix axial extent exceeds supported range')
    digest=hashlib.sha256(json.dumps(dict(version=VERSION,parameters=p),sort_keys=True,allow_nan=False).encode()).hexdigest()
    # Axis+X convention matches the audited source spring definition-local frame.
    # t is turns; hand changes angular direction, never axial progression.
    row=dict(name='mechanical-helix-'+digest,description='Ideal mechanical helix along +X; curve only, not a spring solid.',
             latex=r'p(t)=(x_0+Pt, R\cos(\phi+s2\pi t), R\sin(\phi+s2\pi t))',
             operation_json=json.dumps(dict(kind='expr',expr='np.stack([start+pitch*t, radius*np.cos(phase+hand*2*np.pi*t), radius*np.sin(phase+hand*2*np.pi*t)], -1)')),
             operands_json=json.dumps(dict(t='t',start=p['start_mm'],pitch=p['pitch_mm'],radius=p['radius_mm'],phase=p['phase_rad'],hand=1 if p['handedness']=='RH' else -1)),tags='mechanical,curve,partial')
    return dict(schema='polari.mechanical-curve-definition.v1',family_id='mechanical-helix-curve',category_id='compliant-articulated',
                generator=definition()['generator'],parameters=p,units='mm',coverage='curve-only',
                domain_turns=[0,p['turns']],rows={'MatrixEquationDefinition':[row]},curve_ref=row['name'],
                limits=['Parametric curve only; no wire section, end conditions, solid volume, stiffness, preload, fatigue or contact model.',
                        'An ideal helix need not equal a source CAD B-spline approximation; retain measured residuals.'],source_equivalent=False)


def evaluate(bundle,turn_samples):
    import numpy as np
    from matrices.matrix_equation_executor import evaluate_equation
    # Rebuild allowlisted equation from validated parameters, not caller code.
    canonical=build(bundle['parameters'])
    if not isinstance(turn_samples,list) or not 1<=len(turn_samples)<=100000:raise ValueError('Bounded sample list required')
    end=canonical['domain_turns'][1]
    if any(isinstance(t,bool) or not isinstance(t,(int,float)) or not math.isfinite(t) or not 0<=t<=end for t in turn_samples):
        raise ValueError('Samples must be finite and inside the curve domain')
    return evaluate_equation(SimpleNamespace(**canonical['rows']['MatrixEquationDefinition'][0]),{'t':np.asarray(turn_samples,dtype=float)}).tolist()
