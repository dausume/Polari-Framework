"""@module mech.custom.freecad.fixture_identity_audit
CX035_IDENTITY_OUT=dir FreeCADCmd this.py.
Audit persisted Polari identity fields and their survival through model reopen.
"""
import hashlib,json,os,platform,zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime,timezone
import FreeCAD as A
root=Path(__file__).parent.parent/'reference'
out=Path(os.environ['CX035_IDENTITY_OUT']);out.mkdir(parents=True,exist_ok=True)
fields=['PolariRow','PolariVariant','PolariFeature'];records={};dependencies={}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for short in ['mfx-1','mfx-2','mfx-3']:
    model=root/short/(short+'.FCStd');inp=root/short/'INPUT.json';data=json.loads(inp.read_text())
    with zipfile.ZipFile(model) as z:tree=ET.fromstring(z.read('Document.xml'))
    saved={};issues=[]
    for o in tree.find('ObjectData'):
        props={p.get('name'):p for p in o.find('Properties')};identity={}
        for key in fields:
            p=props.get(key)
            if p is None:issues.append({'object':o.get('name'),'missing':key});continue
            identity[key]=p.find('String').get('value')
        saved[o.get('name')]=identity
    classes={'MechAssembly':{data['assembly']['name']},'MechPartInstance':{i['name'] for i in data['instances']},
             'MechJoint':{j['name'] for j in data['joints']}}
    variants=set(data['variants']);feature_variants={f['name']:name for name,v in data['variants'].items() for f in v['features']}
    for name,identity in saved.items():
        row=identity.get('PolariRow','');cls,sep,key=row.partition(':')
        if not sep or key not in classes.get(cls,set()):issues.append({'object':name,'unresolved_row':row})
        variant=identity.get('PolariVariant','');feature=identity.get('PolariFeature','')
        if variant and variant not in variants:issues.append({'object':name,'unresolved_variant':variant})
        if feature and (feature not in feature_variants or feature_variants[feature]!=variant):
            issues.append({'object':name,'feature_variant_mismatch':feature,'variant':variant})
    doc=A.openDocument(str(model));doc.recompute();reopened={};types={}
    for o in doc.Objects:
        types[o.TypeId]=types.get(o.TypeId,0)+1
        reopened[o.Name]={key:str(getattr(o,key)) for key in fields if key in o.PropertiesList}
        for key in fields:
            if key not in o.PropertiesList or o.getGroupOfProperty(key)!='Polari':issues.append({'object':o.Name,'wrong_property_group':key})
    if saved!=reopened:issues.append({'identity_changed_after_reopen':True})
    assert not issues,(short,issues)
    identity_bytes=json.dumps(saved,sort_keys=True,separators=(',',':')).encode()
    records[short]={'objects':len(saved),'object_types':types,'identity_sha256':hashlib.sha256(identity_bytes).hexdigest(),
                    'required_fields':fields,'missing_or_unresolved':issues,'reopened_identity_equal':saved==reopened,
                    'feature_identity_objects':sum(bool(v['PolariFeature']) for v in saved.values()),
                    'variant_identity_objects':sum(bool(v['PolariVariant']) for v in saved.values()),'verdict':'match'}
    dependencies[short]={'model_sha256':sha(model),'input_sha256':sha(inp)};A.closeDocument(doc.Name)
report={'engine_version':A.Version(),'fixtures':records,'gui_verified':False,
        'scope':'Saved and reopened identity coverage against each recorded fixture input. Not an importer, solver-rank report, physical fit proof or GUI export comparison.'}
(out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),
     'script_sha256':sha(Path(__file__)),'inputs':dependencies,
     'files':{'COMPARE.json':{'sha256':sha(out/'COMPARE.json'),'bytes':(out/'COMPARE.json').stat().st_size}}}
(out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n')
print('FIXTURE_IDENTITY_PASS',json.dumps(records))
