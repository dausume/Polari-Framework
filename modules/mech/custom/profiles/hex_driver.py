"""Ideal sharp hex shaft study; no tip chamfer, tolerance or torque certification.

Uses the existing nut_field regular-polygon half-plane convention and supported
cylinder/AnchoredOffset intersection contract. Length along local +Z, mm inputs.
"""
import math,json
from ..threads.metric_basic import _number,manager_from_rows
from ..threads.nut_field import PROFILES

def specification(*,af_mm,length_mm,phase_rad,units):
 if units!='mm':raise ValueError('Explicit mm required')
 a=_number(af_mm,'af_mm',True);l=_number(length_mm,'length_mm',True);p=_number(phase_rad,'phase_rad')
 volume=math.sqrt(3)*a*a*l/2
 if not math.isfinite(volume) or volume<=0:raise ValueError('Finite nonzero volume required')
 return dict(af_mm=a,length_mm=l,phase_rad=p,units=units,volume_mm3=volume,fit_certified=False,phase_convention='outward flat normal angle about local+Z',tip='flat sharp end; no chamfer')

def vertices(spec):
 s=specification(**{k:spec[k] for k in ['af_mm','length_mm','phase_rad','units']});n=PROFILES['hex'];r=s['af_mm']/(2*math.cos(math.pi/n))
 return [[r*math.cos(s['phase_rad']+(2*k+1)*math.pi/n),r*math.sin(s['phase_rad']+(2*k+1)*math.pi/n)] for k in range(n)]

def socket_margin_mm(spec,*,socket_af_mm):
 """Signed minimum distance of tool vertices to six nominal cavity wall planes.

 Positive means containment in transverse plane; zero boundary, negative
 intrusion. Socket flat normal0 is angle0; no axial/torque/fit certification.
 """
 a=_number(socket_af_mm,'socket_af_mm',True)/2
 return min(a-x*math.cos(k*math.pi/3)-y*math.sin(k*math.pi/3) for x,y in vertices(spec) for k in range(6))

def shape_rows(*,name,af_mm,length_mm,phase_rad,units):
 from mathshapes.custom.shape_anchor import offset_equation_rows
 s=specification(af_mm=af_mm,length_mm=length_mm,phase_rad=phase_rad,units=units)
 if not isinstance(name,str) or not name.strip():raise ValueError('Name required')
 j=lambda v:json.dumps(v,sort_keys=True,allow_nan=False)
 l=s['length_mm']/10;a=s['af_mm']/20;r=a/math.cos(math.pi/6);note='Ideal hex shaft envelope; no manufactured tolerances, chamfer, strength or fit certification.'
 blank=dict(name=name+'-blank',family='primitive',primitive_kind='cylinder',parameters_json=j(dict(radius=r,height=l,axis='z',center=[0,0,l/2])),notes=note,provenance_id='hex-driver-1')
 anchor=dict(name=name+'-axis',shape_ref=blank['name'],ray_origin_json='[0,0,-1]',ray_dir_json='[0,0,1]',hit_json='[0,0,0]',normal_json='[0,0,-1]',reference='away',basis='exact',notes=note)
 params={'apothem':a};planes=[]
 for k in range(PROFILES['hex']):
  angle=s['phase_rad']+k*math.pi/3;params['nx'+str(k)]=math.cos(angle);params['ny'+str(k)]=math.sin(angle);planes.append('(nx'+str(k)+'*u+ny'+str(k)+'*v-apothem)')
 expression=planes[0]
 for plane in planes[1:]:expression='lmax('+expression+','+plane+')'
 offset=dict(name=name+'-hex',anchor_ref=anchor['name'],mode='custom',extent_json=j({'w':[0,l]}),surface_eq_json=j({'expr':expression,'operands':{}}),parameters_json=j(params),op='intersect',result_shape_ref='',approx_reason='',notes=note,provenance_id='hex-driver-1')
 rows={'MathShapeDefinition':[blank],'ShapeAnchor':[anchor],'AnchoredOffset':[offset]};emitted=offset_equation_rows(manager_from_rows(rows),offset['name'])
 if not emitted.get('ok'):raise ValueError(str(emitted))
 rows.update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows'])
 return dict(spec=s,rows=rows,field_ref=emitted['equationRefs']['field'],offset_ref=offset['name'],shape_units='cm',mm_per_shape_unit=10,representation='Consume final intersected field, not cylindrical blank')
