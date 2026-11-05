"""@module mech.custom.freecad.desk_gui_compare
Compare independent GUI/headless desk Spreadsheet runs and actual CSV bytes.
Run with the framework Python; inputs are reference/desk-{gui,headless}-edits.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,os
root=Path(__file__).resolve().parents[1]/'reference'
paths=[Path(os.environ.get('CX035_DESK_GUI_REFERENCE',str(root/'desk-gui-edits'))),
       Path(os.environ.get('CX035_DESK_HEADLESS_REFERENCE',str(root/'desk-headless-edits')))]
a,b=[json.loads((p/'REFERENCE.json').read_text()) for p in paths]
assert a['gui_up']==1 and b['gui_up']==0 and a['input_sha256']==b['input_sha256']
rows=[]
for name,gui in a['cases'].items():
    headless=b['cases'][name]
    for directory,record in zip(paths,[gui,headless]):
        for file,h in record['csv_sha256'].items():assert hashlib.sha256((directory/name/file).read_bytes()).hexdigest()==h
    assert gui['csv_sha256']==headless['csv_sha256']
    assert gui['solids']==headless['solids'] and gui['parameters']==headless['parameters']
    assert gui['drawer_outer_mm']==headless['drawer_outer_mm']
    assert gui['cut_geometry_total_mm']==headless['cut_geometry_total_mm']==gui['lists']['cut_total_mm']
    step_evidence={}
    if 'step_export' in gui or 'step_export' in headless:
        assert gui['saved_model_sha256']==headless['reopened_model_sha256']==hashlib.sha256((paths[0]/name/'desk.FCStd').read_bytes()).hexdigest()
        assert gui['step_export']['sha256']==headless['step_export']['sha256']==hashlib.sha256((paths[0]/name/'desk.step').read_bytes()).hexdigest()==hashlib.sha256((paths[1]/name/'desk.step').read_bytes()).hexdigest()
        step_evidence={'raw_step_equal':True,'raw_step_sha256':gui['step_export']['sha256'],'gui_model_sha256':gui['saved_model_sha256']}
    rows.append(dict({'case':name,'gui_solids':gui['solids'],'headless_solids':headless['solids'],
                 'gui_cut_geometry_mm':gui['cut_geometry_total_mm'],'headless_cut_geometry_mm':headless['cut_geometry_total_mm'],
                 'cut_list_mm':gui['lists']['cut_total_mm'],'csv_sha256':gui['csv_sha256'],
                 'csv_byte_equality':True,'verdict':'match'},**step_evidence))
fresh_build=None
if any('raw_step_equal' in row for row in rows):
    assert all(row.get('raw_step_equal') for row in rows)
    for measured in [a,b]:
        assert measured['script_sha256']==hashlib.sha256(Path(__file__).with_name('desk_gui_probe.py').read_bytes()).hexdigest()
        assert measured['exporter_sha256']==hashlib.sha256(Path(__file__).with_name('desk_proto.py').read_bytes()).hexdigest()
        assert measured['step_helper_sha256']==hashlib.sha256(Path(__file__).with_name('native_step.py').read_bytes()).hexdigest()
    model=Path(a['input_model']);reference=model.parent/'REFERENCE.json'
    fresh=json.loads(reference.read_text())
    assert fresh['script_sha256']==a['exporter_sha256']
    assert fresh['files'][model.name]['sha256']==a['input_sha256']==hashlib.sha256(model.read_bytes()).hexdigest()
    digest=hashlib.sha256(model.with_suffix('.step').read_bytes()).hexdigest()
    assert fresh['step_export']['sha256']==digest
    for name in ['default','restored']:
        assert next(row for row in rows if row['case']==name)['raw_step_sha256']==digest
    fresh_build={'model':str(model),'reference_sha256':hashlib.sha256(reference.read_bytes()).hexdigest(),'step_sha256':digest}
report={'fresh_build':fresh_build,'input_directories':[str(p) for p in paths],'engine_versions':[a['engine_version'],b['engine_version']],
        'date':datetime.now(timezone.utc).isoformat(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'input_reference_sha256':[hashlib.sha256((p/'REFERENCE.json').read_bytes()).hexdigest() for p in paths],
        'model_sha256':a['input_sha256'],'cases':rows}
(paths[0]/'COMPARE.json').write_text(json.dumps(report,indent=2)+'\n')
print('GUI/headless desk comparisons pass:',len(rows))
