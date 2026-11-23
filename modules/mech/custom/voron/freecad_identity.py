"""FreeCADCmd script: attach Polari identities to source-derived CAD reference.
Set VORON_SAMPLE_ROOT to extracted evidence directory; geometry never altered.
"""
import os,json,hashlib
from pathlib import Path
import FreeCAD as App
root=Path(os.environ['VORON_SAMPLE_ROOT']);cad=root/'cad-extract';out=root/'sample'
inventory=json.loads((cad/'OCCURRENCES.json').read_text())
doc=App.openDocument(str(cad/'A_Idler_source.FCStd'))
checks=[]
for row in inventory['occurrences']:
 obj=doc.getObject(row['name'])
 for name,value in [('PolariRow','MechPartInstance:source-'+row['name']),
                    ('PolariComponent','PartComponentDefinition:cad-component-'+row['name']),
                    ('SourceStepSHA256',inventory['source_sha256']),
                    ('SourceRevision','a4d02db92a7dd71e8f2c72d6f74f6bc3b9d020c8')]:
  if name not in obj.PropertiesList:obj.addProperty('App::PropertyString',name,'Polari')
  setattr(obj,name,value)
 assert obj.Shape.isValid()
 assert abs(obj.Shape.Volume-row['volume_mm3'])<1e-7
 checks.append({'name':obj.Name,'polari_row':obj.PolariRow,'volume_mm3':obj.Shape.Volume})
doc.recompute();target=out/'voron-a-idler.FCStd';doc.saveAs(str(target));App.closeDocument(doc.Name)
restored=App.openDocument(str(target))
for row in checks:assert restored.getObject(row['name']).PolariRow==row['polari_row']
(out/'freecad-identity.json').write_text(json.dumps({'freecad_version':App.Version(),'checks':checks,
 'file_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'geometry':'unchanged source imported BRep; no mass assigned'},indent=2)+'\n')
print('POLARI_CAD_IDENTITY_PASS',len(checks),flush=True)
App.closeDocument(restored.Name)
# Headless saves omit GUI state: explicitly supply native visibility/camera data
# for the reference so opening it does not show an empty document.
import xml.etree.ElementTree as ET
import zipfile
source=App.openDocument(str(target))
xml=ET.Element('Document',SchemaVersion='1',HasExpansion='1');ET.SubElement(xml,'Expand')
providers=ET.SubElement(xml,'ViewProviderData',Count=str(len(source.Objects)))
for obj in source.Objects:
 node=ET.SubElement(providers,'ViewProvider',name=obj.Name,expanded='0',treeRank='-1')
 props=ET.SubElement(node,'Properties',Count='2',TransientCount='0')
 for key,value in [('ShowInTree','true'),('Visibility','true' if obj.TypeId in ('App::Part','Part::Feature') else 'false')]:
  prop=ET.SubElement(props,'Property',name=key,type='App::PropertyBool',status='1');ET.SubElement(prop,'Bool',value=value)
points=[o['bounds_global_mm'] for o in inventory['occurrences']]
lo=[min(b[i] for b in points) for i in range(3)];hi=[max(b[i+3] for b in points) for i in range(3)]
c=[(a+b)/2 for a,b in zip(lo,hi)];extent=max(b-a for a,b in zip(lo,hi))
ET.SubElement(xml,'Camera',settings=f'OrthographicCamera {{ position {c[0]} {c[1]} {c[2]+3*extent} orientation 0 0 1 0 nearDistance 0 farDistance {6*extent} focalDistance {3*extent} height {1.5*extent} }}')
App.closeDocument(source.Name)
tmp=target.with_suffix('.gui.tmp')
with zipfile.ZipFile(target) as src,zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as dst:
 for entry in src.infolist():
  if entry.filename!='GuiDocument.xml':dst.writestr(entry,src.read(entry.filename))
 dst.writestr('GuiDocument.xml',ET.tostring(xml,encoding='utf-8',xml_declaration=True))
os.replace(tmp,target)
report=json.loads((out/'freecad-identity.json').read_text());report['file_sha256']=hashlib.sha256(target.read_bytes()).hexdigest();report['gui_state']='native visible App::Part/Part::Feature, global bounds camera'
(out/'freecad-identity.json').write_text(json.dumps(report,indent=2)+'\n')
print('GUI_STATE_READY',flush=True)
