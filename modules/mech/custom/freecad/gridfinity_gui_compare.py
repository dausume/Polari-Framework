"""@module mech.custom.freecad.gridfinity_gui_compare
Verify Gridfinity GUI-generation/headless-regeneration references and file hashes.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,os
source=Path(__file__).resolve();refs=source.parents[1]/'reference';root=Path(os.environ.get('CX035_GRIDFINITY_GUI_OUT',str(refs/'gridfinity-gui')))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a,b=[json.loads((root/n).read_text()) for n in ['GUI_REFERENCE.json','HEADLESS_REFERENCE.json']]
fresh=json.loads((refs/'gridfinity/REFERENCE.json').read_text())
assert fresh['step_helper_sha256']==sha(source.with_name('native_step.py'))
for meta in fresh['part_step_exports'].values():assert sha(Path(meta['path']))==meta['export']['sha256']
baseline=json.loads((refs/'gridfinity/COMPARE.json').read_text())['records']
assert a['combined_step_export']['sha256']==b['combined_step_export']['sha256']==fresh['step_export']['sha256']
assert fresh['step_export']['sha256']==sha(refs/'gridfinity/gridfinity.step')==sha(root/'gridfinity-all.step')==sha(root/'gridfinity-all.headless.step')
assert a['gui_up']==1 and b['gui_up']==0 and a['engine_version']==b['engine_version']
for ref in [a,b]:
 assert ref['step_helper_sha256']==sha(source.with_name('native_step.py'))
 assert ref['script_sha256']==sha(source.with_name('gridfinity_gui_probe.py'))
 assert ref['baseline_sha256']==sha(refs/'gridfinity/COMPARE.json')
 for n,v in ref['files'].items():assert sha(root/n)==v['sha256']
 for v in ref['screenshots'].values():assert sha(Path(v['path']))==v['sha256']
rows=[]
for name,g in a['cases'].items():
 h=b['cases'][name];old=baseline[name]
 assert h['raw_step_equal']
 assert g['step_export']['sha256']==h['step_export']['sha256']==fresh['part_step_exports'][name]['export']['sha256']
 assert g['step_export']['sha256']==sha(root/(name+'.step'))==sha(root/(name+'.headless.step'))
 assert g['properties']==h['properties']==old['properties']
 assert g['visible'] and g['view_proxy']=='ViewProviderGridfinity'
 assert g['model_sha256']==h['model_sha256']
 assert abs(g['volume_mm3']-h['volume_mm3'])<1e-7
 assert max(abs(x-y) for x,y in zip(g['bbox_mm'],h['bbox_mm']))<1e-7
 rows.append(dict(name=name,original_headless=old,gui=g,regenerated_headless=h,volume_tolerance_mm3=1e-7,bbox_tolerance_mm=1e-7,fresh_build_step_sha256=fresh['part_step_exports'][name]['export']['sha256'],raw_step_equal=True,verdict='geometry-and-properties-match'))
data=dict(date=datetime.now(timezone.utc).isoformat(),engine_version=a['engine_version'],script_sha256=sha(source),reference_sha256=[sha(root/n) for n in ['GUI_REFERENCE.json','HEADLESS_REFERENCE.json']],cases=rows,combined_raw_step_equal=True,fresh_reference_sha256=sha(refs/'gridfinity/REFERENCE.json'),scope='Five requested sizes from native commands; regeneration through saved native proxies. Raw STEP bytes match independent fresh build, native GUI and regenerated saved GUI model.')
(root/'COMPARE.json').write_text(json.dumps(data,indent=2)+'\n')
index=dict(date=data['date'],engine_version=data['engine_version'],script_sha256=data['script_sha256'],method=data['scope'],files={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in root.iterdir() if p.suffix in ['.json','.FCStd','.step'] and p.name!='REFERENCE.json'})
(root/'REFERENCE.json').write_text(json.dumps(index,indent=2)+'\n')
print('Gridfinity GUI/headless cases verified:',len(rows))
