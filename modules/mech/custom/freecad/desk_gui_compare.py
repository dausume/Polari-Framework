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
    rows.append({'case':name,'gui_solids':gui['solids'],'headless_solids':headless['solids'],
                 'gui_cut_geometry_mm':gui['cut_geometry_total_mm'],'headless_cut_geometry_mm':headless['cut_geometry_total_mm'],
                 'cut_list_mm':gui['lists']['cut_total_mm'],'csv_sha256':gui['csv_sha256'],
                 'csv_byte_equality':True,'verdict':'match'})
report={'engine_versions':[a['engine_version'],b['engine_version']],
        'date':datetime.now(timezone.utc).isoformat(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'input_reference_sha256':[hashlib.sha256((p/'REFERENCE.json').read_bytes()).hexdigest() for p in paths],
        'model_sha256':a['input_sha256'],'cases':rows}
(paths[0]/'COMPARE.json').write_text(json.dumps(report,indent=2)+'\n')
print('GUI/headless desk comparisons pass:',len(rows))
