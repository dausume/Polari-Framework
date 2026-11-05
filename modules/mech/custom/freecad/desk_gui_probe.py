"""@module mech.custom.freecad.desk_gui_probe
Run required desk Spreadsheet edits in GUI or FreeCADCmd with identical exports.
CX035_DESK_GUI_MODEL sets input; CX035_DESK_GUI_OUT sets output.
GUI mode uses programmatic Spreadsheet.set, not simulated keyboard edits.
"""
from pathlib import Path
from datetime import datetime,timezone
import os,sys,json,hashlib,traceback
import FreeCAD as App
source=Path(__file__).resolve();sys.path.insert(0,str(source.parent))
from desk_proto import export_lists,export_step
out=Path(os.environ['CX035_DESK_GUI_OUT']);out.mkdir(parents=True,exist_ok=True)
model=Path(os.environ['CX035_DESK_GUI_MODEL'])
shots=Path.home()/'collab/mech-freecad/shots'/out.name

def run():
    doc=App.openDocument(str(model));doc.recompute();sheet=doc.Parameters
    cases={};screenshots={}
    originals={key:sheet.getContents(sheet.getCellFromAlias(key)) for key in ['DeskWidth','GridX','GridY','SlideFamily']}
    for name,changes in [('default',{}),('width',{'DeskWidth':1400}),('grid',{'GridX':3,'GridY':2}),('runner',{'SlideFamily':1}),('restored',{})]:
        reopened_model=None
        if not App.GuiUp and os.environ.get('CX035_DESK_REOPEN_GUI'):
            App.closeDocument(doc.Name)
            reopened_model=Path(os.environ['CX035_DESK_REOPEN_GUI'])/name/'desk.FCStd'
            doc=App.openDocument(str(reopened_model));sheet=doc.Parameters
        for key,value in originals.items():sheet.set(sheet.getCellFromAlias(key),value)
        for key,value in changes.items():sheet.set(sheet.getCellFromAlias(key),str(value))
        directory=out/name;lists=export_lists(doc,directory)
        finals=[o for o in doc.Objects if getattr(o,'ManufacturingFinal',False)]
        errors={o.Name:list(o.State) for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State}
        assert not errors,errors
        cut_geometry=0.0
        for obj in doc.Objects:
            if 'CutLength' not in obj.PropertiesList:continue
            if 'CutQuantity' in obj.PropertiesList:
                if int(obj.CutQuantity)>0:cut_geometry+=obj.Base.Shape.BoundBox.YLength*len(obj.Shape.Solids)
            else:cut_geometry+=obj.LinkedObject.Shape.BoundBox.ZLength
        assert abs(cut_geometry-lists['cut_total_mm'])<1e-7
        record={'cut_geometry_total_mm':cut_geometry,
                'drawer_outer_mm':[float(doc.DrawerOuter.Length),float(doc.DrawerOuter.Width),float(doc.DrawerOuter.Height)],
                'changes':changes,'parameters':{k:float(getattr(sheet,k)) for k in originals},
                'final_count':len(finals),'solids':sum(len(o.Shape.Solids) for o in finals),
                'lists':lists,'errors':errors,
                'csv_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.glob('*.csv')}}
        if os.environ.get('CX035_DESK_STEP_EXPORT')=='1':
            record['step_export']=export_step(doc,directory/'desk.step')
            if App.GuiUp:
                doc.saveAs(str(directory/'desk.FCStd'))
                record['saved_model_sha256']=hashlib.sha256((directory/'desk.FCStd').read_bytes()).hexdigest()
            if reopened_model:record['reopened_model_sha256']=hashlib.sha256(reopened_model.read_bytes()).hexdigest()
        if App.GuiUp:
            import FreeCADGui as Gui
            hidden=[o.Name for o in finals if not o.ViewObject.Visibility]
            assert not hidden,hidden
            record['hidden_finals']=hidden
            Gui.activeDocument().activeView().viewAxonometric()
            loop=QtCore.QEventLoop();QtCore.QTimer.singleShot(500,loop.quit);loop.exec()
            Gui.activeDocument().activeView().fitAll();Gui.updateGui()
            loop=QtCore.QEventLoop();QtCore.QTimer.singleShot(300,loop.quit);loop.exec()
            shots.mkdir(parents=True,exist_ok=True);picture=shots/(name+'.png')
            Gui.getMainWindow().grab().save(str(picture));screenshots[picture.name]={'path':str(picture),'sha256':hashlib.sha256(picture.read_bytes()).hexdigest()}
        cases[name]=record
        print('DESK_GUI_CASE',name,record['solids'],flush=True)
    assert cases['default']['csv_sha256']==cases['restored']['csv_sha256']
    data={'engine_version':App.Version(),'gui_up':App.GuiUp,'date':datetime.now(timezone.utc).isoformat(),
          'script_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
          'step_helper_sha256':hashlib.sha256(source.with_name('native_step.py').read_bytes()).hexdigest(),
          'exporter_sha256':hashlib.sha256(source.with_name('desk_proto.py').read_bytes()).hexdigest(),
          'input_model':str(model),'input_sha256':hashlib.sha256(model.read_bytes()).hexdigest(),'cases':cases,'screenshots':screenshots}
    (out/'REFERENCE.json').write_text(json.dumps(data,indent=2)+'\n')
    App.closeDocument(doc.Name)
    if App.GuiUp:
        import FreeCADGui as Gui
        Gui.getMainWindow().close()

if App.GuiUp:
    from PySide import QtCore
    def guarded():
        try:run()
        except Exception:(out/'ERROR.txt').write_text(traceback.format_exc())
    QtCore.QTimer.singleShot(1500,guarded)
else:run()
