"""Consume frozen axial layouts; polygon annuli are explicitly ideal envelopes."""
import math
from contracts import read,sha,verified
SCENARIOS_SHA='353f10ba8934db8746024500388c28cb72e7864382185f7636a3292c8c045eb9'
def load(root):
 folder=root/'idler-stack-plans';manifest=read(folder/'MANIFEST.json');assert sha(folder/'SCENARIOS.json')==SCENARIOS_SHA
 for name,h in manifest['files'].items():verified(folder,name,h)
 addendum=read(folder/'SIGNED-DATUM-VALIDATION-ADDENDUM.json');assert addendum['frozen_manifest_sha256']==sha(folder/'MANIFEST.json') and addendum['frozen_scenarios_sha256']==SCENARIOS_SHA
 contract=read(folder/'SCENARIOS.json');assert len(contract['scenarios'])==2
 for scenario in contract['scenarios']:validate(scenario)
 evidence=contract['observed_source_validation'];assert sha(root/'econ-idler-review/NATIVE-MEASUREMENTS.json')==evidence['native_measurements_sha256'];assert sha(root/'econ-idler-review/STACK-INVENTORY.json')==evidence['stack_inventory_sha256']
 return contract

def validate(s):
 if s['units']!='mm' or s['stack_axis']!=[0,0,1] or s['fit_approved'] is not False or s['trajectory'] is not None or s['source_world_mesh_binding'] is not None or s['installed_BOM_quantity'] is not None:raise ValueError('Invalid units/scope/source binding')
 seen=set();end=s['bottom_datum_mm']
 for layer in s['layers']:
  if layer['id'] in seen:raise ValueError('Duplicate layer')
  seen.add(layer['id']);lo,hi=layer['interval_mm'];t=layer['thickness_mm'];m=layer['envelope_to_stack_rowmajor'];d=layer['dimensions_mm']
  if not all(type(v) in (int,float) and math.isfinite(v) for v in [lo,hi,t,*m,d['ID'],d['OD']]):raise ValueError('Nonfinite layer')
  if layer['placement_units']!='mm' or t<=0 or not 0<d['ID']<d['OD'] or lo!=end or abs(hi-lo-t)>1e-10 or layer['envelope_local_extent_mm']!=[0,t]:raise ValueError('Bad dimensions/interval')
  if layer['orientation']=='forward':expected=[1,0,0,0,0,1,0,0,0,0,1,lo,0,0,0,1]
  elif layer['orientation']=='flip-x-180':expected=[1,0,0,0,0,-1,0,0,0,0,-1,hi,0,0,0,1]
  else:raise ValueError('Unsupported orientation')
  if m!=expected:raise ValueError('Transform disagrees with orientation/interval')
  if layer['kind']=='bearing-envelope' and (t!=4 or d!={'ID':3,'OD':10,'flange_diameter':11.7,'flange_thickness':1}):raise ValueError('Native bearing asset dimensions mismatch')
  end=hi
 if end!=s['top_datum_mm'] or abs(end-s['bottom_datum_mm']-s['total_thickness_mm'])>1e-10:raise ValueError('Stack total mismatch')
 return True

def annulus(layer,segments=128):
 d=layer['dimensions_mm'];t=layer['thickness_mm'];vertices=[];faces=[]
 for z in (0,t):
  for radius in (d['ID']/2,d['OD']/2):
   vertices.extend((radius*math.cos(i*2*math.pi/segments)*.001,radius*math.sin(i*2*math.pi/segments)*.001,z*.001) for i in range(segments))
 for i in range(segments):
  j=(i+1)%segments;n=segments
  faces.extend([(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),(i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)])
 return vertices,faces
