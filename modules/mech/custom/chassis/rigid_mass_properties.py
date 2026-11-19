"""Volume-additive rigid-body geometric inertia; explicit common density only.

Not a fused union. Overlapping source solids are counted once per physical
occurrence, including any overlapping volume. No material/default density.
"""
import math
from .helical_dynamics import _finite

def number(x,name,positive=False):return _finite({name:x},name,positive)
def vector(v):
 if not isinstance(v,(list,tuple)) or len(v)!=3:raise ValueError('Three-vector required')
 return [number(x,'vector entry') for x in v]
def matrix(m):
 if not isinstance(m,(list,tuple)) or len(m)!=3:raise ValueError('3x3 matrix required')
 return [vector(row) for row in m]
def transpose(m):return [list(r) for r in zip(*m)]
def multiply(a,b):return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def determinant(m):return m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1])-m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0])+m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0])
def _symmetric_eigenvalues(m):
 # Bounded Jacobi diagonalization of a normalized symmetric3x3 matrix.
 a=[row[:] for row in m]
 for _ in range(32):
  p,q=max([(0,1),(0,2),(1,2)],key=lambda pair:abs(a[pair[0]][pair[1]]))
  if abs(a[p][q])<1e-15:break
  angle=.5*math.atan2(2*a[p][q],a[q][q]-a[p][p]);c=math.cos(angle);s=math.sin(angle)
  R=[[float(i==j) for j in range(3)] for i in range(3)];R[p][p]=R[q][q]=c;R[p][q]=s;R[q][p]=-s
  a=multiply(multiply(transpose(R),a),R)
 if max(abs(a[i][j]) for i in range(3) for j in range(i+1,3))>1e-12:raise ValueError('Tensor eigensolve did not converge')
 return [a[i][i] for i in range(3)]

def tensor(m):
 m=matrix(m);scale=max(abs(x) for row in m for x in row)
 if scale<=0:raise ValueError('Positive inertia required')
 if max(abs(m[i][j]-m[j][i]) for i in range(3) for j in range(3))>scale*1e-10:raise ValueError('Symmetric inertia required')
 n=[[x/scale for x in row] for row in m]
 if not(n[0][0]>0 and n[0][0]*n[1][1]-n[0][1]**2>0 and determinant(n)>0):raise ValueError('Positive definite inertia required')
 # C=integral rr^T dV must be PSD: inertia principal moments obey
 # triangle inequalities. SPD inertia alone is insufficient. Tolerance is
 # numerical1e-12 relative to max inertia entry, not a physical allowance.
 trace=sum(n[i][i] for i in range(3))
 C=[[(trace/2 if i==j else 0)-(n[i][j]+n[j][i])/2 for j in range(3)] for i in range(3)]
 if min(_symmetric_eigenvalues(C)) < -1e-12:raise ValueError('Inertia is not physically realizable: second moment tensor is not positive semidefinite')
 return m

def transform_body(body,world_matrix_rowmajor):
 if body.get('units')!={'volume':'mm3','centroid':'mm','inertia':'mm5'} or body.get('inertia_basis')!='centroid':raise ValueError('Explicit geometric mm units and centroid basis required')
 v=number(body['volume_mm3'],'volume_mm3',True);c=vector(body['centroid_mm']);I=tensor(body['inertia_centroid_mm5'])
 if len(world_matrix_rowmajor)!=16:raise ValueError('4x4 rigid transform required')
 a=[number(x,'transform entry') for x in world_matrix_rowmajor]
 if max(abs(x-y) for x,y in zip(a[12:],[0,0,0,1]))>1e-10:raise ValueError('Rigid homogeneous bottom row required')
 R=[a[i*4:i*4+3] for i in range(3)];check=multiply(R,transpose(R))
 if max(abs(check[i][j]-(i==j)) for i in range(3) for j in range(3))>1e-9 or abs(determinant(R)-1)>1e-9:raise ValueError('Proper rigid rotation required')
 centroid=vector([sum(R[i][k]*c[k] for k in range(3))+a[i*4+3] for i in range(3)]);inertia=tensor(multiply(multiply(R,I),transpose(R)))
 return dict(body,centroid_mm=centroid,inertia_centroid_mm5=inertia,coordinates='world',world_matrix_rowmajor=a)

def aggregate(bodies,*,density_kg_m3=None):
 if not bodies:raise ValueError('Bodies required')
 ids=[b['occurrence_ref'] for b in bodies]
 if any(not isinstance(x,str) or not x for x in ids) or len(set(ids))!=len(ids):raise ValueError('Unique occurrence identities required')
 validated=[]
 for b in bodies:
  if b.get('coordinates')!='world':raise ValueError('All bodies must be in common world frame')
  validated.append(transform_body(b,[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]))
 total=number(math.fsum(b['volume_mm3'] for b in validated),'total volume',True)
 c=vector([math.fsum(b['volume_mm3']*b['centroid_mm'][i] for b in validated)/total for i in range(3)])
 I=[[0.]*3 for _ in range(3)]
 for b in validated:
  d=[b['centroid_mm'][i]-c[i] for i in range(3)];d2=sum(x*x for x in d)
  for i in range(3):
   for j in range(3):I[i][j]+=b['inertia_centroid_mm5'][i][j]+b['volume_mm3']*((d2 if i==j else 0)-d[i]*d[j])
 I=tensor(I)
 result=dict(occurrence_refs=ids,body_count=len(ids),units={'volume':'mm3','centroid':'mm','inertia':'mm5'},inertia_basis='centroid',volume_mm3=total,centroid_mm=c,inertia_centroid_mm5=I,common_uniform_density_required=True,density_kg_m3=None,material_assignment=None,mass_kg=None,inertia_centroid_kg_m2=None,symbolic={'density_symbol':'rho','density_units':'kg/m3','mass_kg_coefficient_per_rho':total*1e-9,'inertia_kg_m2_coefficients_per_rho':[[x*1e-15 for x in row] for row in I]},scope='Volume-additive source bodies, not fused union, physical fit or complete chassis mass')
 if density_kg_m3 is not None:
  rho=number(density_kg_m3,'density_kg_m3',True);result.update(density_kg_m3=rho,mass_kg=number(rho*(total*1e-9),'mass_kg',True),inertia_centroid_kg_m2=tensor([[rho*(x*1e-15) for x in row] for row in I]))
 return result
