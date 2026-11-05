"""@module mech.custom.freecad.mathshapes_gui_compare
Verify MathShapes native-command and forced-headless-regeneration evidence.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,os
source=Path(__file__).resolve();refs=source.parents[1]/'reference';root=Path(os.environ.get('CX035_MATHSHAPES_GUI_OUT',str(refs/'mathshapes-gui')))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a,b=[json.loads((root/n).read_text()) for n in ['GUI_REFERENCE.json','HEADLESS_REFERENCE.json']]
assert a['gui_up']==1 and b['gui_up']==0 and a['engine_version']==b['engine_version']
for ref in [a,b]:
 assert ref['step_helper_sha256']==sha(source.with_name('native_step.py'))
 assert ref['script_sha256']==sha(source.with_name('mathshapes_gui_probe.py'))
 for n,h in ref['baseline_sha256'].items():assert sha(refs/n/'COMPARE.json')==h
 for n,v in ref['files'].items():assert sha(root/n)==v['sha256']
 for v in ref['screenshots'].values():assert sha(Path(v['path']))==v['sha256']
rows=[]
for name,g in a['cases'].items():
 h=b['cases'][name]
 folder,filename=('mathshapes-pad','mathshapes-pad.step') if name=='pad' else ('mathshapes-iso-thread','metric-thread.step')
 fresh=json.loads((refs/folder/'REFERENCE.json').read_text())
 assert fresh['script_sha256']==sha(source.with_name('mathshapes_pad.py' if name=='pad' else 'mathshapes_iso_thread.py'))
 assert fresh['step_helper_sha256']==sha(source.with_name('native_step.py'))
 assert h['raw_step_equal']
 assert g['step_export']['sha256']==h['step_export']['sha256']==fresh['step_export']['sha256']==sha(refs/folder/filename)==sha(root/(name+'.gui.step'))==sha(root/(name+'.headless.step'))
 assert g['model_sha256']==h['model_sha256'] and g['visible']
 assert g['valid'] and h['valid'] and g['solids']==h['solids']==1
 assert abs(g['volume_mm3']-h['volume_mm3'])<1e-7
 if name=='pad':
  assert abs(g['delta_volume_mm3']-h['delta_volume_mm3'])<1e-8
 else:
  assert g['tap_proxy']==h['tap_proxy']=='FSScrewObject'
  for key in ['minor_diameter_mm','major_diameter_mm','pitch_min_mm','pitch_max_mm']:
   assert abs(g[key]-h[key])<1e-7
 rows.append(dict(probe=name,gui=g,regenerated_headless=h,volume_tolerance_mm3=1e-7,fresh_reference_sha256=sha(refs/folder/'REFERENCE.json'),fresh_step_sha256=fresh['step_export']['sha256'],raw_step_equal=True,verdict='native-GUI-and-headless-match'))
data=dict(date=datetime.now(timezone.utc).isoformat(),engine_version=a['engine_version'],script_sha256=sha(source),reference_sha256=[sha(root/n) for n in ['GUI_REFERENCE.json','HEADLESS_REFERENCE.json']],cases=rows,scope='Native command/edit/geometry observations supplement original Polari comparison. Raw STEP bytes match fresh builds and GUI/headless paths. Thread field divergence remains explicit.')
(root/'COMPARE.json').write_text(json.dumps(data,indent=2)+'\n')
index=dict(date=data['date'],engine_version=data['engine_version'],script_sha256=data['script_sha256'],scope=data['scope'],files={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in root.iterdir() if p.suffix in ['.json','.FCStd','.step'] and p.name!='REFERENCE.json'})
(root/'REFERENCE.json').write_text(json.dumps(index,indent=2)+'\n')
print('MathShapes GUI/headless probes verified:',len(rows))
