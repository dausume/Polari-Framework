"""Whole-screw mathematical study: basic thread, shaft, cylindrical head, socket.

Native button-head CAD remains primary. Head cylinder, flat-bottom socket,
basic flat-root thread and abrupt joins omit native geometry. No global
conservative collision envelope or equivalence is claimed. Translation only
places the positive-axis RH thread on negative screw Z; no reflection occurs.
"""
import copy,csv,hashlib,json,math
from pathlib import Path
from .metric_basic import thread_spec,shape_rows,manager_from_rows,boundary_radius_mm,_number

PINS={'FsData/iso7380def.csv':'74fe0a67ba1a049c20e4e0bb4b0fcf20563a477c9fdad147368ddcde75782f48',
      'FsFunctions/FSmakeButtonHeadScrew.py':'20f4103d947ddcc0a7f492dbda045bbf4c50e159c6f0ff32dd69e1b587edf871',
      'screw_maker.py':'d3f957d0331e08ebd162c02925cb0172f5536946f737ee7bd473d9afe5488754'}
VERSION='partial-screw-whole-study-1'
NOTE='Wholebody mathematical study only: cylindrical head surplus, flat-bottom hex socket omits tapered drill bottom and entrance chamfer, basic thread omits rounded roots/runout/tip chamfer, abrupt shaft/thread joins. RH thread phase unregistered. No native/source equivalence, wholemodel conservative collision bound, mass, material or fit certification.'


def _j(v):return json.dumps(v,sort_keys=True,allow_nan=False)


def _spec(length_mm,units,handedness):
    length=_number(length_mm,'length_mm',True)
    if units!='mm' or handedness!='RH':raise ValueError('Explicit mm and RH required')
    if length not in (30,35):raise ValueError('This pinned study supports M3x30 standard and35 engineering only')
    return dict(version=VERSION,units='mm',length_mm=length,thread=thread_spec('M3',pitch_mm=.5,length_mm=18,gender='external',handedness='RH',units='mm'),
        nominal_thread_length_mm=18,shaft_radius_mm=1.5,head_radius_mm=2.85,head_height_mm=1.65,socket_af_mm=2.03,socket_depth_mm=1.04,socket_flat_normal_phase_rad=math.pi/6,
        thread_region_mm=[-length,-length+18],shaft_region_mm=[-length+18,0],head_region_mm=[0,1.65],
        candidate_identity='iso7380-1-M3x30' if length==30 else 'study-button-M3x35-b18',standard_length_table_member=length==30,
        coordinate_policy='underheadZ0,tip−L; thread w=z+L translation only, local+Z equals global+Z, no reflection or handedness inversion',
        sources=copy.deepcopy(PINS),thread_phase_registered=False,native_geometry_equivalence=False,whole_model_conservative_bound=False,limits=NOTE)


def specification(*,source_root,length_mm,units,handedness):
    root=Path(source_root)
    for rel,pin in PINS.items():
        if hashlib.sha256((root/rel).read_bytes()).hexdigest()!=pin:raise ValueError('Pinned source hash mismatch '+rel)
    rows=list(csv.reader((root/'FsData/iso7380def.csv').read_text().splitlines()));row=dict(zip(rows[1],rows[2]))
    if rows[0]!=['ISO7380-1def'] or row['Dia']!='M3' or any(float(row[k])!=v for k,v in {'P':.5,'b':18,'dk':5.7,'k':1.65,'s_mean':2.03,'t_min':1.04}.items()):raise ValueError('Source table mismatch')
    return _spec(length_mm,units,handedness)


def _validate(spec):
    fresh=_spec(spec['length_mm'],spec['units'],spec['thread']['handedness'])
    if _j(spec)!=_j(fresh):raise ValueError('Altered partial-screw specification')
    return fresh


def material_field_mm(spec,x_mm,y_mm,z_mm):
    s=_validate(spec);x=_number(x_mm,'x_mm');y=_number(y_mm,'y_mm');z=_number(z_mm,'z_mm');L=s['length_mm'];w=z+L;r=math.hypot(x,y)
    thread=max(-w,w-18,r-boundary_radius_mm(s['thread'],math.atan2(y,x),w))
    shaft=max(18-w,w-L,r-1.5);head=max(L-w,w-L-1.65,r-2.85)
    polygon=max(x*math.cos(math.pi/6+i*math.pi/3)+y*math.sin(math.pi/6+i*math.pi/3)-2.03/2 for i in range(6))
    socket=max(polygon,L+1.65-1.04-w,w-(L+1.65+1.04))
    return max(min(thread,shaft,head),-socket)


def screw_rows(spec,*,name):
    from mathshapes.custom.shape_anchor import offset_equation_rows
    s=_validate(spec);L=s['length_mm']/10;k=1.65/10;b=18/10
    bundle=shape_rows(s['thread'],name=name);rows=bundle['rows'];offset=rows['AnchoredOffset'][0]
    thread_expr=json.loads(offset['surface_eq_json'])['expr'];params=json.loads(offset['parameters_json'])
    params.update(L=L,b=b,k=k,hr=2.85/10,af=2.03/20,sd=1.04/10)
    thread='lmax(lmax(-w,w-b),('+thread_expr+'))'
    shaft='lmax(lmax(b-w,w-L),sqrt(u*u+v*v)-R)'
    head='lmax(lmax(L-w,w-L-k),sqrt(u*u+v*v)-hr)'
    flats=[]
    for i in range(6):
        params['nx'+str(i)]=math.cos(math.pi/6+i*math.pi/3);params['ny'+str(i)]=math.sin(math.pi/6+i*math.pi/3)
        flats.append('(u*nx'+str(i)+'+v*ny'+str(i)+'-af)')
    polygon=flats[0]
    for flat in flats[1:]:polygon='lmax('+polygon+','+flat+')'
    socket='lmax(lmax('+polygon+',L+k-sd-w),w-(L+k+sd))'
    expression='lmax(lmin(lmin('+thread+','+shaft+'),'+head+'),-('+socket+'))'
    rows['MathShapeDefinition'][0].update(parameters_json=_j({'radius':2.85/10,'height':L+k,'axis':'z','center':[0,0,(k-L)/2]}),notes=NOTE,provenance_id=VERSION)
    rows['ShapeAnchor'][0].update(ray_origin_json=_j([0,0,-L-1]),hit_json=_j([0,0,-L]),notes=NOTE)
    offset.update(surface_eq_json=_j({'expr':expression,'operands':{}}),parameters_json=_j(params),extent_json=_j({'w':[0,L+k]}),op='intersect',notes=NOTE,provenance_id=VERSION)
    emitted=offset_equation_rows(manager_from_rows(rows),offset['name'])
    if not emitted.get('ok'):raise ValueError('Partial screw field refused '+str(emitted))
    rows.update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows'])
    bundle.update(screw_spec=s,field_ref=emitted['equationRefs']['field'],outer_radius_mm=2.85,representation=NOTE,
        canonical_shape_ref_policy='empty; consume final composed Matrix field only',native_geometry_equivalence=False,whole_model_conservative_bound=False)
    return bundle
