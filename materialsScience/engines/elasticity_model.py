"""Bounded object-model adapter to the existing scikit-fem elasticity solver."""
import hashlib
import json
import math
from importlib.metadata import version
from . import fem_engine

INPUT_KEYS = {'width', 'height', 'youngsModulus', 'poissonRatio', 'tractions',
              'fixedEdges', 'assumption', 'refine', 'pinRigidBody', 'includeField',
              'lengthUnit'}


def run(inputs):
    """SI rectangle only; never infer materials, supports or load from CAD."""
    try:
        if not isinstance(inputs, dict) or set(inputs)-INPUT_KEYS:
            raise ValueError('Unknown elasticity inputs; rectangle model only')
        if inputs.get('lengthUnit') != 'm':
            raise ValueError('lengthUnit must explicitly be m; convert CAD mm once')
        def numeric(v):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError('Finite numeric elasticity inputs required')
            return v
        w,h,e,nu=[numeric(inputs[k]) for k in ('width','height','youngsModulus','poissonRatio')]
        if min(w,h,e)<=0 or not -1<nu<.5:raise ValueError('Invalid dimensions or elastic constants')
        refine=inputs.get('refine',3)
        if type(refine) is not int or not 1<=refine<=5:raise ValueError('refine must be integer 1..5')
        assumption=inputs.get('assumption','plane-stress')
        if assumption not in fem_engine.ELASTIC_ASSUMPTIONS:raise ValueError('Unsupported elasticity assumption')
        for k in ('pinRigidBody','includeField'):
            if type(inputs.get(k,False)) is not bool:raise ValueError(k+' must be boolean')
        tractions=inputs.get('tractions');fixed=inputs.get('fixedEdges')
        for records in (tractions,fixed):
            if not isinstance(records,list) or not 1<=len(records)<=8:raise ValueError('Explicit nonempty loads and supports required (max 8 each)')
        for spec in tractions:
            if not isinstance(spec,dict) or set(spec)-{'edge','tx','ty'} or spec.get('edge') not in fem_engine.ELASTIC_EDGES:raise ValueError('Unsupported traction specification')
            numeric(spec.get('tx',0));numeric(spec.get('ty',0))
        for spec in fixed:
            if not isinstance(spec,dict) or set(spec)-{'edge','dof'} or spec.get('edge') not in fem_engine.ELASTIC_EDGES or spec.get('dof') not in ('x','y','xy'):raise ValueError('Unsupported support specification')
        canonical=dict(inputs,refine=refine,assumption=assumption,pinRigidBody=inputs.get('pinRigidBody',False),includeField=inputs.get('includeField',False))
        result=fem_engine.solve_elasticity_2d(width=w,height=h,youngs_modulus=e,poisson_ratio=nu,tractions=tractions,fixed_edges=fixed,assumption=assumption,refine=refine,pin_rigid_body=canonical['pinRigidBody'],include_field=canonical['includeField'])
        if not result.get('ok'):return result
        json.dumps(result,allow_nan=False)  # singular/nonfinite solves cannot become saved evidence
        result['provenance']=dict(adapter='polari.elasticity-model.v1',engine='scikit-fem',engineVersion=version('scikit-fem'),numpyVersion=version('numpy'),scipyVersion=version('scipy'),inputSha256=hashlib.sha256(json.dumps(canonical,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest(),units=dict(length='m',stress='Pa'),geometryScope='2D rectangle; no imported CAD or assembly contact',physicalQualification=False)
        return result
    except (ValueError,TypeError,KeyError) as exc:
        return {'ok':False,'error':str(exc)}


def section_errors(model):
    """Do not accept ignored CAD, holes, or unsupported boundary declarations."""
    errors=[]
    allowed={'domain_json':{'shape','width','height','lengthUnit'},
             'boundary_conditions_json':{'tractions','fixedEdges'},
             'source_terms_json':set(), 'mesh_json':{'refine'},
             'solver_json':{'assumption','pinRigidBody','includeField'}}
    for field,keys in allowed.items():
        try: data=json.loads(getattr(model,field,'{}') or '{}')
        except (ValueError,TypeError):data=None
        if not isinstance(data,dict) or set(data)-keys:
            errors.append(field+' contains unsupported elasticity configuration')
        elif field=='domain_json' and data.get('shape')!='rectangle':
            errors.append('Elasticity domain.shape must explicitly be rectangle')
    try:
        materials=json.loads(getattr(model,'materials_json','{}') or '{}')
        if not isinstance(materials,dict) or set(materials)!={'domain'} or not isinstance(materials['domain'],dict) or set(materials['domain'])-{'youngsModulus','poissonRatio'}:
            errors.append('Only domain isotropic youngsModulus/poissonRatio materials supported')
    except (ValueError,TypeError):errors.append('Invalid elasticity materials')
    return errors


_SCHEMA=[
    dict(section='domain',key='width',type='number',unit='m',required=True,min=1e-12),
    dict(section='domain',key='height',type='number',unit='m',required=True,min=1e-12),
    dict(section='domain',key='lengthUnit',type='string',required=True,description='Explicit m; convert CAD dimensions before binding'),
    dict(section='materials',key='youngsModulus',type='number',unit='Pa',required=True,min=1e-12),
    dict(section='materials',key='poissonRatio',type='number',required=True,min=-.999999,max=.499999),
    dict(section='boundaryConditions',key='tractions',type='json',required=True,description='List of edge/tx/ty surface tractions in Pa'),
    dict(section='boundaryConditions',key='fixedEdges',type='json',required=True,description='List of edge/dof supports; dof x, y or xy'),
    dict(section='solver',key='assumption',type='string',required=False,default='plane-stress'),
    dict(section='mesh',key='refine',type='integer',required=False,default=3,min=1,max=5),
    dict(section='solver',key='pinRigidBody',type='boolean',required=False,default=False),
    dict(section='solver',key='includeField',type='boolean',required=False,default=False),
]
TEMPLATE=dict(name='fem-elasticity-2d',display_name='FEM — 2D rectangular linear elasticity',
    description='Existing scikit-fem plane-stress/plane-strain solver; explicit SI geometry, material, edge loads and supports. No CAD assembly/contact claim.',
    engine_kind='fem',engine_key='fem.elasticity-2d',parameter_schema_json=json.dumps(_SCHEMA),
    section_map_json=json.dumps({e['key']:e['section']+('.domain.' if e['section']=='materials' else '.')+e['key'] for e in _SCHEMA}),
    outputs_json=json.dumps([dict(key=k,type='object',unit='Pa') for k in ('maxVonMises','maxPrincipal','meanStress')]+[dict(key='elementCount',type='integer'),dict(key='provenance',type='object')]),
    cost_class='moderate',capability_requirements_json=json.dumps(['fem']),enabled=True,
    notes='Small-strain isotropic linear elasticity, rectangle only. Local scikit-fem required; no implicit remote elasticity route. Refine 1..5. Result carries backend versions and input hash.')
