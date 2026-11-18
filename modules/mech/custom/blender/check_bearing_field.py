"""Evaluate actual final Matrix field at independently chosen geometric probes."""
import json,math
from pathlib import Path
from contracts import read,sha,verified
from nut_contracts import manager_from_rows,evaluate_equation
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-bearing-review'
def main():
 OUT.mkdir(exist_ok=True);folder=ROOT/'flanged-bearing';manifest=read(folder/'MANIFEST.json');results=[]
 for name,width in [('F623-source-dimension-envelope',4),('width5-edit-envelope',5)]:
  path=verified(folder,name+'-math.json',manifest['files'][name+'-math.json']);b=read(path)
  assert b['shape_units']=='cm' and b['mm_per_shape_unit']==10 and b['field_ref']==b['offset_ref']+'--field'
  mgr=manager_from_rows(b['rows']);field=mgr.objectTables['MatrixEquationDefinition'][b['field_ref']]
  probes=[('bore void',(1.4,0,2),1),('bore material',(1.6,0,2),-1),('bore wall',(1.5,0,2),0),('flange inside',(5.7,0,.5),-1),('flange outside',(5.95,0,.5),1),('flange surface',(5.85,0,.5),0),('above flange void',(5.7,0,1.1),1),('shoulder',(5.7,0,1),0),('body inside',(4.9,0,2),-1),('body outside',(5.1,0,2),1),('below cap',(2,0,-.1),1),('base cap',(2,0,0),0),('top cap',(2,0,width),0),('above cap',(2,0,width+.1),1),('filled source cavity',(3.25,0,2),-1)]
  evaluated=[]
  for label,p,expected in probes:
   value=float(evaluate_equation(field,{'p':[v/10 for v in p]+[1]},manager=mgr));assert math.isfinite(value)
   assert abs(value)<1e-10 if expected==0 else value*expected>1e-8
   evaluated.append(dict(label=label,point_mm=p,field_value=value,expected_sign=expected))
  results.append(dict(name=name,math_sha256=sha(path),field_ref=b['field_ref'],probes=evaluated))
 (OUT/'FIELD-REVIEW.json').write_text(json.dumps(dict(passed=True,examples=results,scope='Actual final Matrix field; finite sample checks, not a whole-domain equivalence proof.'),indent=2)+'\n');print('BEARING_FIELD_PASS',sum(len(r['probes']) for r in results))
if __name__=='__main__':main()
