"""@module mech.custom.freecad.flat_step_compare
Compare actual raw/timestamp-normalized GUI/headless flattened STEP artifacts.
Run using framework Python after both flat_step_probe processes finish.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,difflib
source=Path(__file__).resolve();root=source.parents[1]/'reference/flat-step-parity'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a,b=[json.loads((root/d/'REFERENCE.json').read_text()) for d in ['gui','headless']]
assert a['gui_up']==1 and b['gui_up']==0
assert a['engine_version']==b['engine_version']
assert a['script_sha256']==b['script_sha256']==sha(source.with_name('flat_step_probe.py'))
for mode,ref in [('gui',a),('headless',b)]:
 for file,data in ref['files'].items():assert sha(root/mode/file)==data['sha256']
rows=[]
for g,h in zip(a['rows'],b['rows']):
 assert g['name']==h['name'] and g['input_sha256']==h['input_sha256']
 name=g['name'];raw=[(root/d/(name+'.step')).read_bytes() for d in ['gui','headless']]
 norm=[(root/d/(name+'.normalized.step')).read_bytes() for d in ['gui','headless']]
 assert g['valid'] and h['valid'] and g['solids']==h['solids']
 rows.append(dict(fixture=name,gui=g,headless=h,raw_byte_equality=raw[0]==raw[1],timestamp_normalized_equality=norm[0]==norm[1],raw_sha256=[hashlib.sha256(x).hexdigest() for x in raw],normalized_sha256=[hashlib.sha256(x).hexdigest() for x in norm]))
data=dict(date=datetime.now(timezone.utc).isoformat(),engine_version=a['engine_version'],script_sha256=sha(source),reference_sha256=[sha(root/d/'REFERENCE.json') for d in ['gui','headless']],cases=rows,scope='Same geometry-only exporter and reopened models isolate runtime differences; not native colored Std_Export or clean builder equality. Raw-byte acceptance remains separate from timestamp-only normalized content.')
(root/'COMPARE.json').write_text(json.dumps(data,indent=2)+'\n')
print([(r['fixture'],r['raw_byte_equality'],r['timestamp_normalized_equality']) for r in rows])
