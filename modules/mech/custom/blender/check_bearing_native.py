"""Read-only native cavity witness; no Boolean or rolling-contact claim."""
import json,sys
from pathlib import Path
import FreeCAD as A,Part
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified
ROOT=Path.home()/'collab';OUT=ROOT/'chassis-20261118/econ-bearing-review'
folder=ROOT/'chassis-20261118/flanged-bearing';m=read(folder/'MANIFEST.json');p=verified(folder,'F623-source-dimension-envelope.step',m['files']['F623-source-dimension-envelope.step']);env=Part.Shape();env.read(str(p))
measure=ROOT/'chassis-20261118/econ-idler-review/NATIVE-MEASUREMENTS.json';basis=read(folder/'BASIS.json');assert sha(measure)==basis['source_measurements']['sha256']
source=ROOT/'voron-20261117/cad-extract/A_Idler_source.FCStd';assert sha(source)==read(measure)['inputs'][str(source)]
doc=A.openDocument(str(source));shapes=[]
for key in ['Part__Feature003','Part__Feature004']:
 o=doc.getObject(key);s=o.Shape.copy();s.Placement=o.getGlobalPlacement();shapes.append(s)
A.closeDocument(doc.Name)
pnt=[3.25,0,2];world=[266.4000537391508+pnt[0],133.0089161549752+pnt[2],264.3624928209237-pnt[1]]
inside=[s.isInside(A.Vector(*world),1e-8,False) for s in shapes];enclosed=env.isInside(A.Vector(*pnt),1e-8,False);assert inside==[False,False] and enclosed
result=dict(passed=True,source_sha256=sha(source),envelope_step_sha256=sha(p),source_ring_keys=['Part__Feature003','Part__Feature004'],source_ring_volumes_mm3=[s.Volume for s in shapes],envelope_volume_mm3=env.Volume,extra_envelope_volume_mm3=env.Volume-sum(s.Volume for s in shapes),probe_envelope_mm=pnt,probe_source_world_mm=world,probe_inside_source_rings=inside,probe_inside_envelope=enclosed,source_to_envelope_datum='[x-x0, -(z-z0), y-y0]; x0=266.4000537391508,y0=133.0089161549752,z0=264.3624928209237',mass_equivalent=False,scope='One strict cavity witness and native volume comparison; not internals or whole-domain equivalence.')
(OUT/'NATIVE-REVIEW.json').write_text(json.dumps(result,indent=2)+'\n');print('BEARING_NATIVE_PASS')
