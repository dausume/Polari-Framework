"""Final-field-checked profile tessellation; explicitly not source equivalence."""
import math
from nut_contracts import manager_from_rows,evaluate_equation

def profile(bundle,n=128):
 assert bundle['shape_units']=='cm' and bundle['mm_per_shape_unit']==10 and bundle['field_ref']==bundle['offset_ref']+'--field'
 s=bundle['spec'];r=s['inner_diameter_mm']/2;R=s['outer_diameter_mm']/2;L=s['length_mm'];c=s['chamfer_mm']
 mgr=manager_from_rows(bundle['rows']);field=mgr.objectTables['MatrixEquationDefinition'][bundle['field_ref']];probes=[]
 for z in [0,c/2,c,L/2,L-c,L-c/2,L]:
  cut=max(0,c-z,c-(L-z));inner=r+cut;outer=R-cut
  for radius,sign in [(inner,0),(outer,0),(inner-.01,1),(outer+.01,1),((inner+outer)/2,0 if z in (0,L) else -1)]:
   val=float(evaluate_equation(field,{'p':[radius/10,0,z/10,1]},manager=mgr));assert math.isfinite(val)
   assert abs(val)<1e-9 if sign==0 else val*sign>1e-8
   probes.append({'radius_mm':radius,'z_mm':z,'expected_sign':sign,'value':val})
 vertices=[];faces=[]
 # Eight circular rings along the closed radial/axial cross section.
 outline=[(r+c,0),(R-c,0),(R,c),(R,L-c),(R-c,L),(r+c,L),(r,L-c),(r,c)]
 for rad,z in outline:vertices.extend((rad*math.cos(i*2*math.pi/n)*.001,rad*math.sin(i*2*math.pi/n)*.001,z*.001) for i in range(n))
 for k in range(len(outline)):
  for i in range(n):faces.append((k*n+i,k*n+(i+1)%n,((k+1)%len(outline))*n+(i+1)%n,((k+1)%len(outline))*n+i))
 return vertices,faces,probes
