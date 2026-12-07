"""Unknurled IUT outer-profile envelope minus existing basic internal thread.

Outer formulas follow pinned FSmakeHeatInsert.py (Shai Seger2022, LGPL header).
The table/source hashes are verified; no new MathShapes primitive is invented.
Public dimensions are mm; supported AnchoredOffset/Matrix rows use cm. Knurls,
rounded thread roots, thermal state, retention and native/source equivalence
are deliberately unclaimed. This sign field is not a Euclidean distance field.
"""
import copy
import csv
import hashlib
import json
import math
from pathlib import Path
from .metric_basic import thread_spec, shape_rows, manager_from_rows, boundary_radius_mm, _number, _validate

VERSION='iut-outer-basic-thread-1'
COMMIT='fddd07af422b7d3a69098b32333711c5eeae184c'
PINS={
 'FsData/HeatInserts.csv':'967d69f73f9b28eec6a17258f8470f5fd7724d7412ff2880cdca26d739e9bac5',
 'FsFunctions/FSmakeHeatInsert.py':'ee7fee9688a8baf864efbfdfd2d108f923dc35aa97b8e2f9b5d19d3377ed4e5e',
 'screw_maker.py':'d3f957d0331e08ebd162c02925cb0172f5536946f737ee7bd473d9afe5488754'}
DEFAULT={'D':4.,'Length':5.74,'ExtDia':4.55,'C':3.86,'S1':.79,'S2':.79}
NOTE=('IUT unknurled revolved outer-envelope approximation with flat basic internal thread. '
      'Knurl grooves omitted, RH thread phase unregistered to WB. Neither full WB nor '
      'exact Voron source insert geometry, volume, surface, fit, thermal installation or retention equivalence.')


def _j(value):return json.dumps(value,sort_keys=True,allow_nan=False)


def _make_spec(length_mm,external_diameter_mm,units,gender,handedness):
    if units!='mm':raise ValueError('Public units must explicitly be mm; shape rows use cm')
    if gender!='internal':raise ValueError('Heat-insert cavity is internal only')
    if handedness!='RH':raise ValueError('This source-backed candidate uses RH; other hands are unassessed')
    length=_number(length_mm,'length_mm',True);diameter=_number(external_diameter_mm,'external_diameter_mm',True)
    thread=thread_spec('M3',pitch_mm=.5,length_mm=length,gender='internal',handedness='RH',units='mm')
    # The WB helper adds a0.001mm numerical epsilon to its smooth pilot
    # diameter. Preserve it in c1, rather than silently substituting basic D1.
    pilot=thread['basic_minor_diameter_mm']+.001
    d=pilot/2;A=DEFAULT['Length'];E=DEFAULT['ExtDia'];C=DEFAULT['C'];s1=DEFAULT['S1'];s2=DEFAULT['S2']
    scale=length/A;e=diameter/2;c=(diameter-E+C)/2;ch=c/3;c1=c-d/10
    k1=-(A-ch-s1-s2)*scale/2;k2=k1-s1*scale;k4=2*k1-s1*scale
    k3=k4+(e-c1)*scale;k5=k4-s2*scale
    # Source outer contour runs top0 down to-Length. Reverse its axial order
    # and translate by+Length; same-Z shoulder jumps are separate closed caps.
    segments=[{'z0_mm':0.,'z1_mm':length+k5,'r0_mm':c,'r1_mm':c},
              {'z0_mm':length+k5,'z1_mm':length+k4,'r0_mm':c1,'r1_mm':c1},
              {'z0_mm':length+k4,'z1_mm':length+k3,'r0_mm':c1,'r1_mm':e},
              {'z0_mm':length+k3,'z1_mm':length+k2,'r0_mm':e,'r1_mm':e},
              {'z0_mm':length+k2,'z1_mm':length+k1,'r0_mm':c,'r1_mm':c},
              {'z0_mm':length+k1,'z1_mm':length,'r0_mm':e,'r1_mm':e}]
    for i,segment in enumerate(segments):
        vals=list(segment.values())
        if not all(math.isfinite(v) for v in vals):raise ValueError('Profile arithmetic must remain finite')
        if not (0<=segment['z0_mm']<segment['z1_mm']<=length):raise ValueError('IUT shoulder/segment order is invalid for these dimensions')
        if min(segment['r0_mm'],segment['r1_mm'])<=1.5:raise ValueError('Outer profile must contain the M3 major-radius cavity')
        if i and abs(segments[i-1]['z1_mm']-segment['z0_mm'])>1e-10:raise ValueError('Profile segments are not contiguous')
    return {'version':VERSION,'units':'mm','size':'M3','length_mm':length,'external_diameter_mm':diameter,
            'thread':thread,'default_table':copy.deepcopy(DEFAULT),'profile_segments':segments,
            'source_formula_values_mm':{'d':d,'e':e,'c':c,'c1':c1,'k1':k1,'k2':k2,'k3':k3,'k4':k4,'k5':k5},
            'profile_scale':scale,'smooth_WB_pilot_diameter_mm':pilot,'WB_pilot_numerical_epsilon_mm':.001,
            'sources':{'commit':COMMIT,'files':copy.deepcopy(PINS)},
            'math_frame':'section axisXY0, bottomZ0, topZLength',
            'math_to_WB_native':{'translation_mm':[0,0,-length],'rotation_wxyz':[1,0,0,0]},
            'knurl_grooves_omitted':True,'thread_phase_registered_to_WB':False,
            'WB_geometry_equivalence':False,'exact_source_insert_PD_equivalence':False,'fit_certified':False,'limits':NOTE}


def heat_insert_spec(*,source_root,length_mm,external_diameter_mm,units,gender,handedness):
    root=Path(source_root)
    for relative,expected in PINS.items():
        if hashlib.sha256((root/relative).read_bytes()).hexdigest()!=expected:raise ValueError('Pinned source hash mismatch: '+relative)
    rows=list(csv.reader((root/'FsData/HeatInserts.csv').read_text().splitlines()))
    if rows[0]!=['IUTHeatInsertdef']:raise ValueError('Wrong table block')
    record=next((dict(zip(rows[1],row)) for row in rows[2:] if row and row[0]=='M3'),None)
    if record is None or any(float(record[k])!=v for k,v in DEFAULT.items()):raise ValueError('Pinned M3 table dimensions disagree')
    return _make_spec(length_mm,external_diameter_mm,units,gender,handedness)


def _spec(spec):
    if spec.get('sources')!={'commit':COMMIT,'files':PINS}:raise ValueError('Pinned source identities changed')
    t=_validate(spec['thread'])
    rebuilt=_make_spec(spec['length_mm'],spec['external_diameter_mm'],spec['units'],t['gender'],t['handedness'])
    if _j(spec)!=_j(rebuilt):raise ValueError('Inconsistent or altered heat-insert specification')
    return rebuilt


def radial_profile_field_mm(segments,x_mm,y_mm,z_mm):
    """Union of closed linear-radius frusta, including shoulder step caps."""
    x=_number(x_mm,'x_mm');y=_number(y_mm,'y_mm');z=_number(z_mm,'z_mm');r=math.hypot(x,y)
    if not isinstance(segments,list) or not segments:raise ValueError('Nonempty frustum segment list required')
    fields=[]
    for segment in segments:
        lo=_number(segment['z0_mm'],'z0_mm');hi=_number(segment['z1_mm'],'z1_mm')
        r0=_number(segment['r0_mm'],'r0_mm',True);r1=_number(segment['r1_mm'],'r1_mm',True)
        if hi<=lo:raise ValueError('Frustum height must be positive')
        radius=r0+(r1-r0)*(z-lo)/(hi-lo)
        fields.append(max(lo-z,z-hi,r-radius))
    return min(fields)


def material_field_mm(spec,x_mm,y_mm,z_mm):
    s=_spec(spec);x=_number(x_mm,'x_mm');y=_number(y_mm,'y_mm');z=_number(z_mm,'z_mm')
    outer=radial_profile_field_mm(s['profile_segments'],x,y,z)
    cavity=boundary_radius_mm(s['thread'],math.atan2(y,x),z)-math.hypot(x,y)
    return max(outer,cavity)


def heat_insert_rows(spec,*,name):
    from mathshapes.custom.shape_anchor import offset_equation_rows
    s=_spec(spec)
    if not isinstance(name,str) or not name.strip():raise ValueError('Nonempty row name required')
    outer=max(max(v['r0_mm'],v['r1_mm']) for v in s['profile_segments'])
    bundle=shape_rows(s['thread'],name=name,outer_radius_mm=outer)
    offset=bundle['rows']['AnchoredOffset'][0]
    thread_expr=json.loads(offset['surface_eq_json'])['expr']
    params=json.loads(offset['parameters_json']);terms=[]
    for i,seg in enumerate(s['profile_segments']):
        lo='lo'+str(i);hi='hi'+str(i);r0='r0'+str(i);slope='slope'+str(i)
        params.update({lo:seg['z0_mm']/10,hi:seg['z1_mm']/10,r0:seg['r0_mm']/10,
                       slope:(seg['r1_mm']-seg['r0_mm'])/(seg['z1_mm']-seg['z0_mm'])})
        radial='sqrt(u*u+v*v)-('+r0+'+'+slope+'*(w-'+lo+'))'
        terms.append('lmax(lmax('+lo+'-w,w-'+hi+'),'+radial+')')
    def union(expressions):
        if len(expressions)==1:return expressions[0]
        mid=len(expressions)//2
        return 'lmin('+union(expressions[:mid])+','+union(expressions[mid:])+')'
    expression='lmax('+union(terms)+',-('+thread_expr+'))'
    offset.update(op='intersect',surface_eq_json=_j({'expr':expression,'operands':{}}),parameters_json=_j(params),notes=NOTE,provenance_id=VERSION)
    bundle['rows']['MathShapeDefinition'][0].update(notes=NOTE,provenance_id=VERSION)
    bundle['rows']['ShapeAnchor'][0]['notes']=NOTE
    emitted=offset_equation_rows(manager_from_rows(bundle['rows']),offset['name'])
    if not emitted.get('ok'):raise ValueError('Heat insert field emission refused: '+str(emitted))
    bundle['rows'].update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows'])
    bundle.update(heat_insert_spec=copy.deepcopy(s),field_ref=emitted['equationRefs']['field'],construction_version=VERSION,
        representation='Maximum-radius finite cylinder intersect union of closed linear frusta minus existing basic internal-thread cavity',
        limitations=NOTE,knurl_grooves_omitted=True,thread_phase_registered_to_WB=False,WB_geometry_equivalence=False,
        exact_source_insert_PD_equivalence=False,math_to_WB_native=s['math_to_WB_native'])
    return bundle


def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--source-root',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    spec=heat_insert_spec(source_root=args.source_root,length_mm=4,external_diameter_mm=5,units='mm',gender='internal',handedness='RH')
    path=Path(args.output);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(heat_insert_rows(spec,name='m3x5x4-iut-envelope-basic-thread'),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
