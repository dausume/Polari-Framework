"""Axisymmetric annulus with four equal45degree end chamfers; no fit claim."""
import json,math
from .annular_spacer import specification as annulus,shape_rows as annular_rows
from ..threads.metric_basic import _number,manager_from_rows
NOTE='Ideal axisymmetric four45degree end chamfers; no manufacturing tolerance, material, mass, strength or whole-source geometry equivalence inferred.'

def specification(*,inner_diameter_mm,outer_diameter_mm,length_mm,chamfer_mm,units):
 base=annulus(inner_diameter_mm=inner_diameter_mm,outer_diameter_mm=outer_diameter_mm,thickness_mm=length_mm,units=units)
 c=_number(chamfer_mm,'chamfer_mm');r=base['inner_diameter_mm']/2;R=base['outer_diameter_mm']/2;L=base['thickness_mm']
 if c<0 or c>=L/2 or 2*c>=R-r:raise ValueError('Chamfer must leave straight middle and nonzero annular end')
 # Radial area difference is R²-r²-2(R+r)t: quadratic t² terms cancel.
 # Each end integrates triangular trim t(z), integral c²/2.
 volume=math.pi*((R*R-r*r)*L-2*(R+r)*c*c)
 if not math.isfinite(volume) or volume<=0:raise ValueError('Nonfinite chamfered volume')
 return dict(inner_diameter_mm=2*r,outer_diameter_mm=2*R,length_mm=L,chamfer_mm=c,units='mm',straight_length_mm=L-2*c,end_inner_radius_mm=r+c,end_outer_radius_mm=R-c,volume_mm3=volume,material=None,mass_kg=None,fit_certified=False,source_geometry_equivalent=False,limits=NOTE)

def radial_section(spec,z_mm):
 s=specification(**{k:spec[k] for k in ['inner_diameter_mm','outer_diameter_mm','length_mm','chamfer_mm','units']});z=_number(z_mm,'z_mm')
 if z<0 or z>s['length_mm']:return None
 trim=max(0,s['chamfer_mm']-z,s['chamfer_mm']-(s['length_mm']-z))
 return [s['inner_diameter_mm']/2+trim,s['outer_diameter_mm']/2-trim]

def shape_rows(*,name,**dimensions):
 from mathshapes.custom.shape_anchor import offset_equation_rows
 s=specification(**dimensions);b=annular_rows(name=name,inner_diameter_mm=s['inner_diameter_mm'],outer_diameter_mm=s['outer_diameter_mm'],thickness_mm=s['length_mm'],units='mm')
 o=b['rows']['AnchoredOffset'][0];o['op']='intersect';o['parameters_json']=json.dumps({'inner':s['inner_diameter_mm']/20,'outer':s['outer_diameter_mm']/20,'length':s['length_mm']/10,'chamfer':s['chamfer_mm']/10},allow_nan=False)
 trim='lmax(0,lmax(chamfer-w,chamfer-(length-w)))';rho='sqrt(u*u+v*v)'
 o['surface_eq_json']=json.dumps({'expr':'lmax('+rho+'-outer+'+trim+',inner+'+trim+'-'+rho+')','operands':{}})
 for cls in ['MathShapeDefinition','ShapeAnchor','AnchoredOffset']:
  for row in b['rows'][cls]:row['notes']=NOTE
 emitted=offset_equation_rows(manager_from_rows(b['rows']),o['name'])
 if not emitted.get('ok'):raise ValueError('Chamfered spacer field emission refused')
 b['rows'].update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows']);b.update(spec=s,field_ref=emitted['equationRefs']['field'],representation=NOTE)
 return b
