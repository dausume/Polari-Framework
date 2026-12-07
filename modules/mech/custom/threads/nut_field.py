"""Regular square/hex nut envelope minus the existing basic internal thread.

Actual supported MathShapeDefinition blank + custom AnchoredOffset + emitted
Matrix field, not a new primitive. Public inputs mm/radians; emitted rows cm.
Flat faces, sharp corners and finite caps; no WB chamfers, rounded roots,
tolerances, thread fit, strength, torque or manufacturing certification.
"""
import copy
import csv
import hashlib
import json
import math
from pathlib import Path
from .metric_basic import (thread_spec,shape_rows,manager_from_rows,
                           boundary_radius_mm,_number,_validate)

VERSION='polygon-nut-basic-1'
NOTE=('Sharp regular polygon envelope with basic flat-truncated internal thread. '
      'Not geometrically equivalent to chamfered/rounded FastenersWB nut; no '
      'standard compliance, fit, material, clearance, strength or preload certification.')
PROFILES={'square':4,'hex':6}
COMMIT='fddd07af422b7d3a69098b32333711c5eeae184c'
TABLES={
 'ISO4035-M3':{'profile':'hex','file':'FsData/iso4035def.csv','block':'ISO4035def','af_column':'s_nom','height_column':'m','sha256':'5da0b145ecba41968f8157fd9dd0323eb8176a3285431719a34fb11bbce79556','af_mm':5.5,'height_mm':1.8},
 'ISO4032-M3':{'profile':'hex','file':'FsData/iso4032def.csv','block':'ISO4032def','af_column':'s_nom','height_column':'m','sha256':'f932277db18b95ad519689f5b61114b4160209dcc1e59a2f20048c15b9c9de71','af_mm':5.5,'height_mm':2.4},
 'DIN562-M3':{'profile':'square','file':'FsData/square_nut_def.csv','block':'DIN562def','af_column':'s','height_column':'m','sha256':'63712fad1fbca4b58d77ab3b470a949342ab9c2e18e751a6bf8c642bbae914ef','af_mm':5.5,'height_mm':1.8},
}


def nut_spec(profile,*,size,pitch_mm,af_mm,height_mm,phase_rad,units,handedness):
    if profile not in PROFILES:raise ValueError('Supported profiles: square or hex')
    af=_number(af_mm,'af_mm',True);height=_number(height_mm,'height_mm',True)
    phase=_number(phase_rad,'phase_rad')
    thread=thread_spec(size,pitch_mm=pitch_mm,length_mm=height,gender='internal',handedness=handedness,units=units)
    if af<=thread['diameter_mm']:raise ValueError('Across flats must exceed thread major diameter')
    return {'version':VERSION,'profile':profile,'sides':PROFILES[profile],'af_mm':af,'height_mm':height,
            'phase_rad':phase,'phase_units':'rad','units':units,'thread':thread,
            'polygon_phase_convention':'outward flat normal0 has angle phase_rad counterclockwise about+Z; thread phase is unchanged from metric_basic',
            'limits':NOTE,'standard_certified':False,'fit_certified':False}


def _spec(spec):
    thread=_validate(spec['thread'])
    rebuilt=nut_spec(spec['profile'],size=thread['size'],pitch_mm=thread['pitch_mm'],af_mm=spec['af_mm'],
                     height_mm=spec['height_mm'],phase_rad=spec['phase_rad'],units=spec['units'],handedness=thread['handedness'])
    if spec.get('sides')!=rebuilt['sides'] or spec.get('phase_units')!='rad' or thread['gender']!='internal' or thread['length_mm']!=rebuilt['height_mm']:
        raise ValueError('Inconsistent nut profile or internal thread extent')
    return rebuilt


def standard_example(name,*,source_table_path,handedness,phase_rad):
    """Verify pinned source dimensions; standard name identifies evidence only.

    Caller supplies the source table location; no machine-specific path is baked
    into the reusable module. LH is an explicit mathematical study, not a claim
    that the selected standard source specifies an LH product.
    """
    if name not in TABLES:raise ValueError('Unknown pinned nut example')
    entry=TABLES[name];path=Path(source_table_path)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Pinned nut table hash mismatch')
    records=list(csv.reader(path.read_text().splitlines()))
    start=next(i for i,row in enumerate(records) if row==[entry['block']]);header=records[start+1]
    found=None
    for row in records[start+2:]:
        if len(row)!=len(header):break
        if row[0]=='M3':found=dict(zip(header,row));break
    if found is None:raise ValueError('M3 dimensions absent from selected table block')
    af=float(found[entry['af_column']]);height=float(found[entry['height_column']]);pitch=float(found['P'])
    if (af,height,pitch)!=(entry['af_mm'],entry['height_mm'],.5):raise ValueError('Pinned nut dimension disagreement')
    spec=nut_spec(entry['profile'],size='M3',pitch_mm=pitch,af_mm=af,height_mm=height,phase_rad=phase_rad,units='mm',handedness=handedness)
    spec['source']={'example':name,'path':entry['file'],'sha256':entry['sha256'],'commit':COMMIT,'table_license':'GPL-2.0-only',
        'url':'https://github.com/shaise/FreeCAD_FastenersWB/blob/'+COMMIT+'/'+entry['file'],
        'scope':'Nominal dimension source; basic polygon/thread field is not standard-certified or full workbench geometry'}
    return spec


def material_field_mm(spec,x_mm,y_mm,z_mm):
    """Independent nonpositive material membership field in mm, not an SDF.

    Sign matches the emitted composition. Numeric magnitudes differ where the
    native cylindrical blank's quadratic radial polynomial dominates its field.
    """
    s=_spec(spec);x=_number(x_mm,'x_mm');y=_number(y_mm,'y_mm');z=_number(z_mm,'z_mm')
    n=s['sides'];a=s['af_mm']/2;r=math.hypot(x,y)
    planes=[x*math.cos(s['phase_rad']+2*math.pi*k/n)+y*math.sin(s['phase_rad']+2*math.pi*k/n)-a for k in range(n)]
    cavity=boundary_radius_mm(s['thread'],math.atan2(y,x),z)-r
    return max(*planes,cavity,-z,z-s['height_mm'],r-a/math.cos(math.pi/n))


def nut_rows(spec,*,name):
    from mathshapes.custom.shape_anchor import offset_equation_rows
    s=_spec(spec);n=s['sides'];a=s['af_mm']/2;circum=a/math.cos(math.pi/n)
    bundle=shape_rows(s['thread'],name=name,outer_radius_mm=circum)
    offset=bundle['rows']['AnchoredOffset'][0]
    original=json.loads(offset['surface_eq_json'])['expr']
    params=json.loads(offset['parameters_json']);params['apothem']=a/10
    planes=[]
    for k in range(n):
        angle=s['phase_rad']+2*math.pi*k/n
        params['nx'+str(k)]=math.cos(angle);params['ny'+str(k)]=math.sin(angle)
        planes.append('(nx'+str(k)+'*u+ny'+str(k)+'*v-apothem)')
    polygon=planes[0]
    for plane in planes[1:]:polygon='lmax('+polygon+','+plane+')'
    expression='lmax('+polygon+',-('+original+'))'
    offset.update(op='intersect',surface_eq_json=json.dumps({'expr':expression,'operands':{}},sort_keys=True,allow_nan=False),
        parameters_json=json.dumps(params,sort_keys=True,allow_nan=False),notes=NOTE,provenance_id=VERSION)
    bundle['rows']['MathShapeDefinition'][0].update(notes=NOTE,provenance_id=VERSION)
    bundle['rows']['ShapeAnchor'][0]['notes']=NOTE
    emitted=offset_equation_rows(manager_from_rows(bundle['rows']),offset['name'])
    if not emitted.get('ok'):raise ValueError('Nut field emission refused: '+str(emitted))
    bundle['rows'].update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows'])
    bundle.update(nut_spec=copy.deepcopy(spec),field_ref=emitted['equationRefs']['field'],construction_version=VERSION,
                  representation='Enclosing cylinder intersect regular polygon material minus existing basic thread cavity; finite native caps',
                  mathematical_envelope={'across_flats_mm':a*2,'corner_radius_mm':circum,'height_mm':s['height_mm']},
                  workbench_geometry_equivalence=False,standard_certified=False,fit_certified=False,limitations=NOTE)
    return bundle
