"""Isolated CAD-kernel operation; caller enforces a hard per-request timeout."""
import FreeCAD,Part,json,sys,math
from collections import OrderedDict
cache=OrderedDict()
def shape(path):
 if path not in cache:
  obj=Part.Shape();obj.read(path);cache[path]=obj
 cache.move_to_end(path)
 while len(cache)>32:cache.popitem(last=False)
 return cache[path]
def compare(left,right):
 common=shape(left).common(shape(right));volume=abs(common.Volume)
 if not math.isfinite(volume):raise ValueError('nonfinite intersection volume')
 b=common.BoundBox
 return {'volume_mm3':volume,'valid':common.isNull() or common.isValid(),
         'bounds_mm':None if common.isNull() else [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]}
if sys.argv[1]=='--server':
 for line in sys.stdin:
  request=json.loads(line)
  try:result=compare(request['left'],request['right'])
  except Exception as exc:result={'error':str(exc)}
  print(json.dumps({'request_id':request['request_id'],'result':result}),flush=True)
else:print(json.dumps(compare(sys.argv[1],sys.argv[2])),flush=True)
