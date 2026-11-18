"""FreeCAD read-only tessellation of exact definition-local spacer STEP assets."""
import json,sys
from pathlib import Path
import Part,MeshPart
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-axial-stack-review';folder=ROOT/'printed-spacer-representations';manifest=read(folder/'MANIFEST.json');records=[]
for pd in (2452888,2452915):
 name=f'source-pd{pd}.step';entry=manifest['files'][name];p=verified(folder,name,entry if isinstance(entry,str) else entry['sha256']);s=Part.Shape();s.read(str(p));assert s.isValid() and len(s.Solids)==1
 mesh=MeshPart.meshFromShape(Shape=s,LinearDeflection=.005,AngularDeflection=.1,Relative=False);dest=OUT/f'source-pd{pd}-definition.stl';mesh.write(str(dest))
 records.append(dict(pd=pd,source_step=str(p),source_sha256=sha(p),mesh_path=str(dest),mesh_sha256=sha(dest),volume_mm3=s.Volume,units='mm',coordinates='Exact source definition-local, unchanged offcenter datum',linear_deflection_mm=.005,angular_deflection_rad=.1))
(OUT/'SPACER-SOURCE-MESHES.json').write_text(json.dumps(records,indent=2)+'\n');print('SPACER_SOURCE_EXPORT_PASS')
