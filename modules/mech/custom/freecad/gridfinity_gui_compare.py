"""@module mech.custom.freecad.gridfinity_gui_compare
Verify Gridfinity GUI-generation/headless-regeneration references and file hashes.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib
source=Path(__file__).resolve();refs=source.parents[1]/'reference';root=refs/'gridfinity-gui'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a,b=[json.loads((root/n).read_text()) for n in ['GUI_REFERENCE.json','HEADLESS_REFERENCE.json']]
baseline=json.loads((refs/'gridfinity/COMPARE.json').read_text())['records']
assert a['gui_up']==1 and b['gui_up']==0 and a['engine_version']==b['engine_version']
for ref in [a,b]:
 assert ref['script_sha256']==sha(source.with_name('gridfinity_gui_probe.py'))
 assert ref['baseline_sha256']==sha(refs/'gridfinity/COMPARE.json')
 for n,v in ref['files'].items():assert sha(root/n)==v['sha256']
 for v in ref['screenshots'].values():assert sha(Path(v['path']))==v['sha256']
rows=[]
for name,g in a['cases'].items():
 h=b['cases'][name];old=baseline[name]
 assert g['properties']==h['properties']==old['properties']
 assert g['visible'] and g['view_proxy']=='ViewProviderGridfinity'
 assert g['model_sha256']==h['model_sha256']
 assert abs(g['volume_mm3']-h['volume_mm3'])<1e-7
 assert max(abs(x-y) for x,y in zip(g['bbox_mm'],h['bbox_mm']))<1e-7
 rows.append(dict(name=name,original_headless=old,gui=g,regenerated_headless=h,volume_tolerance_mm3=1e-7,bbox_tolerance_mm=1e-7,verdict='geometry-and-properties-match'))
data=dict(date=datetime.now(timezone.utc).isoformat(),engine_version=a['engine_version'],script_sha256=sha(source),reference_sha256=[sha(root/n) for n in ['GUI_REFERENCE.json','HEADLESS_REFERENCE.json']],cases=rows,scope='Five requested sizes from native commands; regeneration through saved native proxies. Raw STEP equality reported separately and not inferred from geometry.')
(root/'COMPARE.json').write_text(json.dumps(data,indent=2)+'\n')
index=dict(date=data['date'],engine_version=data['engine_version'],script_sha256=data['script_sha256'],method=data['scope'],files={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in root.iterdir() if p.suffix in ['.json','.FCStd','.step'] and p.name!='REFERENCE.json'})
(root/'REFERENCE.json').write_text(json.dumps(index,indent=2)+'\n')
print('Gridfinity GUI/headless cases verified:',len(rows))
