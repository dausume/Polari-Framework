"""Source-pinned fastener math definitions using existing field generators.

Final MatrixEquationDefinition fields, not their enclosing primitive blanks, are
the geometry. Component-only and whole-part study coverage are explicit.
"""
import copy
import csv
import hashlib
import json
import math
from pathlib import Path
from ..threads import metric_basic, nut_field, heat_insert_field, partial_screw_field

VERSION='fastener-family-adapters-1'
SOURCE_ROOT=metric_basic.ROOT/'custom/upstream/fasteners-wb-fddd07a'
COMMIT=nut_field.COMMIT


def _number(title,minimum=.01,maximum=10000):
    return dict(type='number',title=title,minimum=minimum,maximum=maximum)


def definitions():
    common={'units':dict(const='mm'),'handedness':dict(type='string',enum=['RH','LH'])}
    entries=[
        ('metric-thread-segment','Metric basic thread segment',dict(size=dict(type='string',enum=['M2','M3']),pitch_mm=_number('Pitch (mm)'),length_mm=_number('Length (mm)'),gender=dict(type='string',enum=['external','internal']),outer_radius_mm=dict(type=['number','null'],minimum=.01,maximum=10000)),dict(size='M2',pitch_mm=.4,length_mm=6,gender='external',outer_radius_mm=None,units='mm',handedness='RH')),
        ('polygon-nut-basic','Source-dimensioned polygon nut study',dict(standard=dict(type='string',enum=['ISO4032','ISO4035','DIN562']),size=dict(type='string',enum=['M2','M3']),phase_rad=_number('Polygon phase (rad)',-2*math.pi,2*math.pi)),dict(standard='ISO4032',size='M3',phase_rad=0,units='mm',handedness='RH')),
        ('iut-insert-basic','M3 IUT insert envelope study',dict(length_mm=_number('Length (mm)'),external_diameter_mm=_number('External diameter (mm)')),dict(length_mm=4,external_diameter_mm=5,units='mm',handedness='RH')),
        ('button-screw-basic-study','M3 partial-thread screw study',dict(length_mm=dict(type='number',enum=[30,35])),dict(length_mm=30,units='mm',handedness='RH')),
    ]
    result=[]
    for family,title,fields,default in entries:
        props=dict(common,**fields)
        if family in ('iut-insert-basic','button-screw-basic-study'):props['handedness']=dict(const='RH')
        result.append(dict(family_id=family,category_id='fasteners',title=title,
            parameter_schema=dict(type='object',additionalProperties=False,required=list(props),properties=props),default_parameters=default,
            generator=dict(entrypoint=__name__+'.build',version=VERSION),
            native_generation_supported=False,
            note='Executable composed math field; native CAD uses separate existing engine adapters, not the primitive-only compact worker.'))
    return result


def _validate(family_id,parameters):
    descriptor=next((d for d in definitions() if d['family_id']==family_id),None)
    if descriptor is None:raise ValueError('Unsupported fastener family')
    props=descriptor['parameter_schema']['properties']
    if not isinstance(parameters,dict) or set(parameters)!=set(props):raise ValueError('Exact family parameter fields required')
    p=copy.deepcopy(parameters)
    for key,s in props.items():
        value=p[key]
        if 'const' in s and value!=s['const']:raise ValueError('Unsupported '+key)
        if 'enum' in s and value not in s['enum']:raise ValueError('Unsupported '+key)
        if s.get('type')=='number' or (isinstance(s.get('type'),list) and value is not None):
            if isinstance(value,bool) or not isinstance(value,(int,float)):raise ValueError('Finite numeric '+key+' required')
            try:value=float(value)
            except OverflowError as exc:raise ValueError(key+' outside supported range') from exc
            if not math.isfinite(value):raise ValueError('Finite numeric '+key+' required')
            if value<s.get('minimum',-math.inf) or value>s.get('maximum',math.inf):raise ValueError(key+' outside supported range')
            p[key]=float(value)
        elif s.get('type')=='string' and not isinstance(value,str):raise ValueError('String '+key+' required')
    return p


def _nut_spec(p,source_root):
    entry=nut_field.TABLES[p['standard']+'-M3'];path=source_root/entry['file']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Pinned nut table hash mismatch')
    rows=list(csv.reader(path.read_text().splitlines()))
    start=next(i for i,row in enumerate(rows) if row==[entry['block']]);header=rows[start+1];record=None
    for row in rows[start+2:]:
        if len(row)!=len(header):break
        if row[0]==p['size']:record=dict(zip(header,row));break
    if record is None:raise ValueError('Size absent from pinned nut table')
    spec=nut_field.nut_spec(entry['profile'],size=p['size'],pitch_mm=float(record['P']),
        af_mm=float(record[entry['af_column']]),height_mm=float(record[entry['height_column']]),phase_rad=p['phase_rad'],units=p['units'],handedness=p['handedness'])
    source=dict(path=entry['file'],sha256=entry['sha256'],commit=COMMIT,license_spdx='GPL-2.0-only',
        url='https://github.com/shaise/FreeCAD_FastenersWB/blob/'+COMMIT+'/'+entry['file'],
        scope='Nominal dimensions only; math field omits native chamfers/rounded roots.')
    return spec,source


def build(family_id,parameters,*,source_root=None):
    p=_validate(family_id,parameters);root=Path(source_root) if source_root is not None else SOURCE_ROOT
    identity=hashlib.sha256(json.dumps(dict(family=family_id,parameters=p,version=VERSION),sort_keys=True,allow_nan=False).encode()).hexdigest()
    name='fastener-'+identity
    if family_id=='metric-thread-segment':
        spec=metric_basic.thread_spec(p['size'],pitch_mm=p['pitch_mm'],length_mm=p['length_mm'],gender=p['gender'],handedness=p['handedness'],units=p['units'])
        bundle=metric_basic.shape_rows(spec,name=name,outer_radius_mm=p['outer_radius_mm'])
        sources=[spec['source']];version=metric_basic.VERSION;entry='mech.custom.threads.metric_basic.shape_rows'
        coverage=dict(kind='component-only',region='Finite threaded segment only; internal uses an explicitly supplied cylindrical test envelope.',omitted=['screw head and drive','unthreaded shaft','runout','rounded roots','tip/chamfers','manufacturing tolerances'])
        native='mech.custom.freecad.fasteners_workbench';limitations=metric_basic.NOTE
    elif family_id=='polygon-nut-basic':
        spec,source=_nut_spec(p,root);bundle=nut_field.nut_rows(spec,name=name)
        sources=[source,spec['thread']['source']];version=nut_field.VERSION;entry='mech.custom.threads.nut_field.nut_rows'
        coverage=dict(kind='whole-part-study',region='Sharp polygon envelope and basic internal thread cavity.',omitted=['native chamfers','rounded thread roots','fit allowances'])
        native='mech.custom.freecad.fasteners_workbench';limitations=nut_field.NOTE
    elif family_id=='iut-insert-basic':
        spec=heat_insert_field.heat_insert_spec(source_root=root,length_mm=p['length_mm'],external_diameter_mm=p['external_diameter_mm'],units=p['units'],gender='internal',handedness=p['handedness'])
        bundle=heat_insert_field.heat_insert_rows(spec,name=name)
        sources=[dict(path=k,sha256=v,commit=COMMIT) for k,v in heat_insert_field.PINS.items()]
        version=heat_insert_field.VERSION;entry='mech.custom.threads.heat_insert_field.heat_insert_rows'
        coverage=dict(kind='whole-part-envelope-study',region='Unknurled IUT outer profile with basic internal thread.',omitted=['knurl grooves','workbench thread phase','thermal installation','retention mechanics'])
        native='mech.custom.upstream.fasteners-wb:FsFunctions/FSmakeHeatInsert.py';limitations=heat_insert_field.NOTE
    else:
        spec=partial_screw_field.specification(source_root=root,length_mm=p['length_mm'],units=p['units'],handedness=p['handedness'])
        bundle=partial_screw_field.screw_rows(spec,name=name)
        sources=[dict(path=k,sha256=v,commit=COMMIT) for k,v in partial_screw_field.PINS.items()]
        version=partial_screw_field.VERSION;entry='mech.custom.threads.partial_screw_field.screw_rows'
        coverage=dict(kind='whole-part-study',region='Threaded segment, shaft, cylindrical head and flat-bottom hex socket.',omitted=['true button-head contour','drill-bottom cone','runout and root rounding','tip chamfer'])
        native='mech.custom.upstream.fasteners-wb:FsFunctions/FSmakeButtonHeadScrew.py';limitations=partial_screw_field.NOTE
    return dict(schema='polari.family-math-definition.v1',family_id=family_id,category_id='fasteners',
        generator=dict(entrypoint=entry,version=version,adapter_version=VERSION),parameters=p,units='mm',coverage=coverage,source_refs=sources,
        math_bundle=bundle,native_reference=dict(engine='FreeCAD/FastenersWorkbench',route=native,status='separate existing native route',equivalence=False),
        qualification=dict(final_field_required=True,blank_is_not_part=True,fit_certified=False,physical_qualification=False,native_geometry_equivalence=False,limits=limitations))
