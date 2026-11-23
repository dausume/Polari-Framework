"""Ideal flanged annular ENVELOPE, not a bearing-internals or mass model.

Bottom flange z0..t, body z0..width; sharp shoulders, no race grooves/seals.
"""
import json,math
from .annular_spacer import specification as annulus,shape_rows as annular_rows
from ..threads.metric_basic import manager_from_rows
NOTE='Solid flanged annular envelope only; no balls, races, shields, seals, friction, actual bearing mass or load certification.'

def specification(*,inner_diameter_mm,outer_diameter_mm,width_mm,flange_diameter_mm,flange_thickness_mm,units):
 body=annulus(inner_diameter_mm=inner_diameter_mm,outer_diameter_mm=outer_diameter_mm,thickness_mm=width_mm,units=units)
 collar=annulus(inner_diameter_mm=outer_diameter_mm,outer_diameter_mm=flange_diameter_mm,thickness_mm=flange_thickness_mm,units=units)
 if flange_thickness_mm>width_mm:raise ValueError('Flange thickness exceeds bearing envelope width')
 v1,v2=body['volume_mm3'],collar['volume_mm3'];v=v1+v2
 z1,z2=width_mm/2,flange_thickness_mm/2;z=z1*(v1/v)+z2*(v2/v)
 try:
  ix=body['volume_inertia_about_centroid_mm5'][0]+collar['volume_inertia_about_centroid_mm5'][0]+v1*(z1-z)**2+v2*(z2-z)**2
  iz=body['volume_inertia_about_centroid_mm5'][2]+collar['volume_inertia_about_centroid_mm5'][2]
 except OverflowError as exc:raise ValueError('Nonfinite combined properties') from exc
 if not all(math.isfinite(x) and x>0 for x in [v,z,ix,iz]):raise ValueError('Nonfinite combined properties')
 return dict(inner_diameter_mm=inner_diameter_mm,outer_diameter_mm=outer_diameter_mm,width_mm=width_mm,flange_diameter_mm=flange_diameter_mm,flange_thickness_mm=flange_thickness_mm,units=units,volume_mm3=v,centroid_mm=[0,0,z],volume_inertia_about_centroid_mm5=[ix,ix,iz],material=None,mass_kg=None,bearing_mass_equivalent=False,fit_certified=False,limits=NOTE)

def shape_rows(*,name,**dimensions):
 from mathshapes.custom.shape_anchor import offset_equation_rows
 s=specification(**dimensions)
 b=annular_rows(name=name,inner_diameter_mm=s['inner_diameter_mm'],outer_diameter_mm=s['flange_diameter_mm'],thickness_mm=s['width_mm'],units='mm')
 o=b['rows']['AnchoredOffset'][0];o['op']='intersect';o['parameters_json']=json.dumps(dict(inner=s['inner_diameter_mm']/20,outer=s['outer_diameter_mm']/20,flange=s['flange_diameter_mm']/20,width=s['width_mm']/10,thickness=s['flange_thickness_mm']/10),allow_nan=False)
 o['surface_eq_json']=json.dumps({'expr':'lmax(inner-sqrt(u*u+v*v),lmin(lmax(sqrt(u*u+v*v)-outer,lmax(-w,w-width)),lmax(sqrt(u*u+v*v)-flange,lmax(-w,w-thickness))))','operands':{}})
 for cls in ['MathShapeDefinition','ShapeAnchor','AnchoredOffset']:
  for row in b['rows'][cls]:row['notes']=NOTE
 emitted=offset_equation_rows(manager_from_rows(b['rows']),o['name'])
 if not emitted.get('ok'):raise ValueError('Flanged envelope field refused: '+str(emitted))
 b['rows'].update(MatrixDefinition=emitted['matrixRows'],MatrixEquationDefinition=emitted['equationRows']);b.update(spec=s,field_ref=emitted['equationRefs']['field'],representation=NOTE)
 return b
