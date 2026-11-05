"""@module mech.custom.freecad.handoff_audit
Current CX-035 artifact/dependency and requirement checkpoint, not a completion
certificate. Runs existing mech checks; preserves explicit unresolved gates.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,subprocess,os,re,sys,zipfile,tempfile
import xml.etree.ElementTree as ET
source=Path(__file__).resolve();repo=source.parents[4];refs=source.parents[1]/'reference'
suite=Path(os.environ.get('CX035_SUITE',str(repo.parent/'mech-suite')))
out=refs/'handoff-audit';out.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
evidence={};verified_files={}
def read(relative):
 p=refs/relative;evidence[relative]=sha(p);return json.loads(p.read_text())
def index(relative):
 data=read(relative)
 for name,meta in data.get('files',{}).items():
  p=Path(meta['path']) if 'path' in meta else (refs/relative).parent/name
  assert sha(p)==meta['sha256'],str(p)
  if 'bytes' in meta:assert p.stat().st_size==meta['bytes'],str(p)
  verified_files[str(p)]=sha(p)
 return data
for folder in ['mfx-1','mfx-2','mfx-3','gridfinity','desk','mathshapes','mathshapes-pad','mathshapes-iso-thread','gridfinity-gui','mathshapes-gui']:
 index(folder+'/REFERENCE.json')
step=index('canonical-step-build/REFERENCE.json')
assert step['canonical_outputs_promoted'] and len(step['cases'])==3
for case in step['cases']:
 name=case['name']
 assert case['raw_step_sha256']==sha(refs/name/(name+'.step'))
 candidate=Path(step['build_root'])/name/(name+'.FCStd')
 assert sha(candidate)==sha(refs/name/(name+'.FCStd'))
 for record in case['records'].values():
  assert record['canonical_build_equal'] and record['repeat_equal']
  assert record['result']['sha256']==case['raw_step_sha256']
a=index('gui-relay/REFERENCE.json');editor=index('gui-editor/REFERENCE.json');restore=read('gui-relay-restore/REFERENCE.json')
assert a['frames']==editor['frames']==restore['frames']==32
assert editor['max_position_error_mm']<=1e-9 and not editor['timer_active_after_stop']
assert restore['kinematics_verdict']=='pass' and restore['proxy_restore_verdict']=='fail'
matrices={}
for name in ['mfx-1','mfx-2','mfx-3']:
 data=read('comparison/'+name+'/COMPARE.json')
 assert set(data['rows'])=={'dof','fit','motion','mass','bom','geometry'}
 for path,h in data['evidence_sha256'].items():assert sha(refs/path)==h,path
 matrices[name]={k:v['verdict'] for k,v in data['rows'].items()}
 assert not data['acceptance_complete']
# Rebuild matrices through current named Polari analyses, not only stored hashes.
with tempfile.TemporaryDirectory(prefix='cx035-matrix-audit-') as directory:
 command=[sys.executable,'-m','mech.custom.freecad.comparison_matrix',directory]
 result=subprocess.run(command,cwd=repo,env=dict(os.environ,PYTHONPATH='.:modules'),capture_output=True,text=True)
 assert result.returncode==0,result.stdout+result.stderr
 matrix_reproduction={}
 for name in matrices:
  rebuilt=Path(directory)/name/'COMPARE.json';canonical=refs/'comparison'/name/'COMPARE.json'
  assert rebuilt.read_bytes()==canonical.read_bytes(),name+' current analysis differs from committed matrix'
  matrix_reproduction[name]=dict(raw_bytes_equal=True,sha256=sha(canonical))
source_manifest=read('motion-grammar/SOURCE.json')
source_root=Path(os.environ.get('CX035_PINNED_SOURCE',str(repo.parent/'collab/mech-freecad/pinned-source')))
for item in source_manifest['files']:
 p=source_root/item['repo']/item['path']
 assert sha(p)==item['sha256'] and p.stat().st_size==item['bytes'],str(p)
 verified_files[str(p)]=sha(p)
identity=read('fixture-identity/COMPARE.json')
for name,record in identity['fixtures'].items():
 assert record['verdict']=='match' and not record['missing_or_unresolved'] and record['reopened_identity_equal']
grid=read('gridfinity-gui/COMPARE.json');maths=read('mathshapes-gui/COMPARE.json')
assert len(grid['cases'])==5 and len(maths['cases'])==2
assert grid['combined_raw_step_equal']
assert grid['fresh_reference_sha256']==sha(refs/'gridfinity/REFERENCE.json')
grid_fresh=read('gridfinity/REFERENCE.json')
for part in grid_fresh['part_step_exports'].values():
 p=Path(part['path']);assert sha(p)==part['export']['sha256'];verified_files[str(p)]=sha(p)
for case in grid['cases']:
 assert case['verdict']=='geometry-and-properties-match' and case['raw_step_equal']
 name=case['name'];assert case['fresh_build_step_sha256']==sha(refs/'gridfinity-gui'/(name+'.step'))==sha(refs/'gridfinity-gui'/(name+'.headless.step'))
for case in maths['cases']:
 assert case['verdict']=='native-GUI-and-headless-match' and case['raw_step_equal']
 name=case['probe'];folder,filename=('mathshapes-pad','mathshapes-pad.step') if name=='pad' else ('mathshapes-iso-thread','metric-thread.step')
 assert case['fresh_reference_sha256']==sha(refs/folder/'REFERENCE.json')
 assert case['fresh_step_sha256']==sha(refs/folder/filename)==sha(refs/'mathshapes-gui'/(name+'.gui.step'))==sha(refs/'mathshapes-gui'/(name+'.headless.step'))
desk=read('desk-dimensional-gui/COMPARE.json');refusals=read('desk-dimensional-gui/VALIDATION.json')
assert len(desk['cases'])==5 and all(c['csv_byte_equality'] for c in desk['cases'])
assert len(refusals['rejected'])==14 and refusals['existing_exports_unchanged']
desk_current=index('desk-step-parity/REFERENCE.json')
assert desk_current['canonical_outputs_promoted']
assert desk_current['script_sha256']==sha(source.with_name('desk_step_compare.py'))
assert desk_current['model_sha256']==sha(refs/'desk/desk-proto.FCStd')
assert desk_current['step_sha256']==sha(refs/'desk/desk-proto.step')
assert len(desk_current['cases'])==5 and all(c['raw_step_equal'] and c['csv_byte_equality'] for c in desk_current['cases'])
assert len(desk_current['validation']['rejected'])==14 and desk_current['validation']['existing_exports_unchanged']
assert len(desk_current['rotation_refusals']['rejected'])==7 and desk_current['rotation_refusals']['existing_step_unchanged']
assert desk_current['validation']==read('desk/VALIDATION.json')
assert desk_current['step_check']==read('desk/STEP_CHECK.json')
# The earlier dimension-list rebuild describes the archived model, not today's STEP.
previous_desk=Path(desk_current['previous_model'])
bridge=read('desk/PRINT_DIMENSIONS_REBUILD.json')
assert bridge['model_sha256']==sha(previous_desk)
assert bridge['previous_model_sha256']==sha(refs/'desk-dimensional-gui/input.FCStd')
assert bridge['unchanged_geometry_step_sha256']==sha(previous_desk.with_suffix('.step'))
# Inspect current saved parameter/joint structure independently of builder claims.
structures={}
for name in ['mfx-1','mfx-2','mfx-3']:
 model=refs/name/(name+'.FCStd');inputs=read(name+'/INPUT.json')
 with zipfile.ZipFile(model) as archive:tree=ET.fromstring(archive.read('Document.xml'))
 types={o.get('name'):o.get('type') for o in tree.find('Objects') if o.get('name')}
 objects={o.get('name'):{p.get('name'):p for p in o.find('Properties')} for o in tree.find('ObjectData')}
 sheets=[n for n,t in types.items() if t=='Spreadsheet::Sheet'];assert len(sheets)==1
 cells=objects[sheets[0]]['cells'].find('Cells')
 aliases={c.get('alias'):dict(address=c.get('address'),content=c.get('content')) for c in cells if c.get('alias')}
 assert aliases
 expressions={n:[dict(e.attrib) for e in p['ExpressionEngine'].iter('Expression')] for n,p in objects.items() if 'ExpressionEngine' in p}
 expressions={n:e for n,e in expressions.items() if e};assert expressions
 joints={}
 for row in inputs['joints']:
  expected='Slider' if row['kind']=='slider' else 'Fixed'
  matches=[]
  for obj,props in objects.items():
   if 'JointType' not in props or props['PolariRow'].find('String').get('value')!='MechJoint:'+row['name']:continue
   enum=props['JointType'];actual=enum.find('CustomEnumList')[int(enum.find('Integer').get('value'))].get('value')
   assert actual==expected
   targets=[]
   for key in ['Reference1','Reference2']:
    link=props[key].find('XLink');target=link.get('name');assert target in objects and len(link.findall('Sub'))==2
    targets.append(objects[target]['PolariRow'].find('String').get('value'))
   limits={k:float(props[k].find('Float').get('value')) for k in ['LengthMin','LengthMax']}
   enabled={k:props[k].find('Bool').get('value')=='true' for k in ['EnableLengthMin','EnableLengthMax']}
   if row['kind']=='slider':
    wanted=json.loads(row['limits_json'])
    assert limits=={'LengthMin':wanted['length_min'],'LengthMax':wanted['length_max']} and all(enabled.values())
   matches.append(dict(object=obj,type=actual,targets=targets,limits=limits,enabled=enabled))
  primary=[m for m in matches if m['targets']==['MechPartInstance:'+row['instance_a'],'MechPartInstance:'+row['instance_b']]]
  assert len(primary)==1,(name,row['name'],matches)
  joints[row['name']]=dict(input_kind=row['kind'],input_limits=json.loads(row['limits_json'] or '{}'),primary=primary[0]['object'],mapped=matches)
 structures[name]=dict(model_sha256=sha(model),sheet=sheets[0],aliases=aliases,expressions=expressions,joints=joints,
                       scope='Saved structure only: named aliases, native expression records, joint type/instance mapping and enabled slider limits. Not solved rank, connector geometry or complete parameter sensitivity.')
requirements=[]
def req(id,status,note,paths):requirements.append(dict(id=id,status=status,note=note,evidence=paths))
req('A.a','verified-difference','Native/property-built objects compared; saved native Python proxies fail headless restoration, while kinematics reproduce.',['gui-relay/REFERENCE.json','gui-relay-restore/REFERENCE.json'])
req('A.b','verified','32-frame sequence and GUI label offset observed; native editor/playback agrees within 1e-9 mm.',['gui-relay/REFERENCE.json','gui-editor/REFERENCE.json'])
req('A.c','verified-limitation','Enabled 250-mm LengthMax does not constrain the 300-mm commanded motion; Distance remains a separate property.',['gui-relay/REFERENCE.json'])
req('A.d','documented','GUI editor/help and earlier source/runtime formula probes document supported grammar and failed expressions; no new grammar probe in this audit.',['gui-editor/REFERENCE.json','relay/REFERENCE.json'])
req('B.models','verified-artifacts','Three native FCStd/STEP pairs and builders exist; their indexed output hashes verify.',['mfx-1/REFERENCE.json','mfx-2/REFERENCE.json','mfx-3/REFERENCE.json'])
req('B.spreadsheets-joints','verified-scoped','Current FCStd XML has one named-parameter sheet per fixture, native expressions, every input joint mapped to the expected native type/instance pair, and enabled slider limits 0..250 mm. Connector geometry, solved rank and full parameter sensitivity are separate.',['mfx-1/COMPARE.json','mfx-2/COMPARE.json','mfx-3/COMPARE.json'])
req('B.identities','verified-record','All saved identity checks pass and survive reopen; no missing identities in the pinned audit.',['fixture-identity/COMPARE.json'])
req('B.solved-rank','unavailable','Requested native solver remaining-DOF report is unavailable in pinned 1.1.4; mobility counts are not substituted.',['comparison/mfx-1/COMPARE.json','comparison/mfx-2/COMPARE.json','comparison/mfx-3/COMPARE.json'])
req('B.exact-STEP','verified','Promoted fresh-builder STEP equals GUI and regenerated GUI-save headless exports byte-for-byte; repeated exports also match. Native geometry-only writer sets metadata before serialization; no output rewriting.',['canonical-step-build/REFERENCE.json'])
for key in ['dof','fit','motion','mass','bom','geometry']:
 req('C.'+key,'partial' if key=='dof' else 'recorded-divergence' if key in ['fit','mass'] else 'recorded',
     'Rebuilt byte-identically through current named analyses. Per-fixture verdicts: '+json.dumps({n:v[key] for n,v in matrices.items()})+'. Divergence/no-counterpart reasons remain in each matrix.',
     ['comparison/'+n+'/COMPARE.json' for n in matrices])
req('C.negative-control','recorded','Actual threaded-bracket negative and legacy clearance coupon remain distinct; not all baseline fits meet original expectations.',['comparison/mfx-1/COMPARE.json','threaded-bracket-negative/COMPARE.json'])
req('D.sizes','verified','Five required native GUI command products match independent fresh headless generation and regenerated GUI saves in properties, geometry and raw STEP bytes; combined seven-part STEP also matches.',['gridfinity-gui/COMPARE.json'])
req('D.constants-lid','documented','Every requested constant is compared in the original report; style differences and absent lid generator are explicit.',['gridfinity/COMPARE.json'])
req('E.model-lists','verified-artifacts','Canonical model and four dimensioned lists promoted from measured fresh build; default lists remain byte-identical to prior model. Historical rebuild links to archived prior artifacts.',['desk/REFERENCE.json','desk-step-parity/REFERENCE.json','desk/PRINT_DIMENSIONS_REBUILD.json'])
req('E.edits','verified-scoped','Five GUI Spreadsheet API edit cases match reopened headless saves in raw STEP and all four CSV bytes; default/restored STEP equals fresh build. Geometry-derived cut sums match. Not keyboard/cell-editor testing.',['desk-step-parity/REFERENCE.json'])
req('E.refusals','verified','Fourteen refused exports preserve prior CSVs, including mixed-size print rows; seven malformed generated-rotation inputs preserve prior STEP.',['desk/VALIDATION.json','desk-step-parity/REFERENCE.json'])
req('E.literal-hardware','unmet','Angle-bracket candidate is not requested hidden inner bracket; source bracket/profile/fastening incompatibility requires a decision, not silent substitution.',['desk/COMPARE.json','comparison/mfx-1/COMPARE.json'])
req('E.physical-detail','documented-limitation','Mounting, stops, cassette joints, bearing internals and UHMWPE process remain unresolved. These are recorded prototype limits, not an added fabrication-certification gate beyond the handoff.',['desk/COMPARE.json'])
req('F.pad','verified-geometry','Native Pad task uses 5 mm; added 2000 mm3 matches Polari; raw STEP matches fresh build, native GUI and regenerated GUI save.',['mathshapes-gui/COMPARE.json','mathshapes/COMPARE.json'])
req('F.thread','explained-divergence','Native M5 tap/cut and regeneration match fresh workbench build in dimensions/volume and raw STEP bytes. Rectangular field and sampling differences remain named.',['mathshapes-gui/COMPARE.json','mathshapes/COMPARE.json'])
req('global.byte-reproduction','verified-scoped','Required fixture, Gridfinity, MathShapes counterpart and desk STEP exports match fresh/GUI/reopened headless paths; all four desk CSV lists match in five edit cases. This does not reclassify historical diagnostic failures or close separate solver/hardware requirements.',['canonical-step-build/REFERENCE.json','gridfinity-gui/COMPARE.json','mathshapes-gui/COMPARE.json','desk-step-parity/REFERENCE.json'])
req('G.findings-plan','blocked-handoff','Findings, corrected-row history, plan updates and explicit decision-dependent handoff are recorded. Full A-G acceptance remains prohibited by B/C native solved-rank and E literal hardware requirements.',[])
# Resolve and hash every cited artifact, including records not needed above.
for row in requirements:
 for path in row['evidence']:
  if path not in evidence:read(path)
external={}
for name in ['handoffs/MECH_FREECAD_DESKTOP_HANDOFF.md','handoffs/MECH_FREECAD_DESKTOP_FINDINGS.md','plans/MECH_FREECAD_INTERCHANGE_PLAN.md']:
 p=suite/'AI-Notes'/name;external[name]=dict(path=str(p),sha256=sha(p))
checks={}
for kind in ['catalog','assembly','motion','analysis']:
 command=[sys.executable,'-m','mech.mech_'+kind+'_selftest']
 p=subprocess.run(command,cwd=repo,env=dict(os.environ,PYTHONPATH='.:modules'),capture_output=True,text=True)
 log=out/(kind+'.txt');log.write_text(p.stdout+p.stderr)
 match=re.search(r'(\d+)/(\d+) checks passed',p.stdout)
 assert p.returncode==0 and match and match[1]==match[2],kind
 checks[kind]=dict(command=command,exit_code=p.returncode,passed=int(match[1]),total=int(match[2]),log_sha256=sha(log))
sys.path.insert(0,str(repo));from moduleService.manifests import conform
manifest=conform('mech');assert manifest['ok']
report=dict(date=datetime.now(timezone.utc).isoformat(),engine_version=a['engine_version'],script_sha256=sha(source),acceptance_complete=False,
 scope='Current artifact/dependency integrity and requirement checkpoint. Recorded historical observations are not newly reexecuted geometry tests. Unmet/unavailable/partial requirements prohibit completion.',
 requirements=requirements,current_matrix_reproduction=matrix_reproduction,saved_fixture_structure=structures,matrix_verdicts=matrices,evidence_sha256=evidence,verified_indexed_files=verified_files,external_documents=external,tests=checks,manifest=manifest,
 remaining_decisions=['D-astra-9: unavailable native solved-rank report','D-astra-10/11/12: literal hardware/profile compatibility and distinct angle candidate'])
(out/'REFERENCE.json').write_text(json.dumps(report,indent=2)+'\n')
print('CX-035 checkpoint:',len(requirements),'requirements;',sum(v['passed'] for v in checks.values()),'checks; acceptance_complete=False')
