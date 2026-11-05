"""@module mech.custom.freecad.gui_step_probe
Exercise Std_Export and STEP settings for saved fixtures on a Qt xcb display.
Set CX035_GUI_OUT; screenshots remain in the authorized external shots folder.
"""
import FreeCAD as App, FreeCADGui as Gui, Part
from PySide import QtCore,QtWidgets
from pathlib import Path
from datetime import datetime,timezone
import os,json,hashlib,traceback,re,sys
source=Path(__file__).resolve();refs=source.parents[1]/'reference'
out=Path(os.environ['CX035_GUI_OUT']);out.mkdir(parents=True,exist_ok=True)
shots=Path.home()/'collab/mech-freecad/shots'/out.name;shots.mkdir(parents=True,exist_ok=True)
data={'engine_version':App.Version(),'date':datetime.now(timezone.utc).isoformat(),
      'script_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
      'method':'Native Std_Export file dialog and STEP settings; private Xvfb Qt xcb', 'fixtures':[], 'native_gui_helper_sha256':hashlib.sha256((source.parent/'native_gui.py').read_bytes()).hexdigest() if os.environ.get('CX035_GUI_PREPARE') else None}
queue=['mfx-1','mfx-2','mfx-3']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def normalize(text):
    # Compare serialization separately from volatile FILE_NAME date.
    return re.sub(r"(FILE_NAME\([^,]*,\s*')[^']+",r'\g<1>2000-01-01T00:00:00',text,count=1)
def fail():
    (out/'ERROR.txt').write_text(traceback.format_exc())
def dialogs():
    try:
        for w in QtWidgets.QApplication.topLevelWidgets():
            if not isinstance(w,QtWidgets.QDialog) or not w.isVisible():continue
            if isinstance(w,QtWidgets.QFileDialog):
                chosen=next(f for f in w.nameFilters() if f.startswith('STEP'))
                row['format']=chosen;w.selectNameFilter(chosen)
                w.selectFile(str(out/(name+'.step')))
                w.accept();return
            if w.windowTitle()=='STEP Export Settings':
                w.findChild(QtWidgets.QCheckBox,'checkBoxExportHiddenObj').setChecked(False)
                row['settings']={c.objectName():c.isChecked() for c in w.findChildren(QtWidgets.QCheckBox)}
                row['settings'].update({c.objectName():c.currentText() for c in w.findChildren(QtWidgets.QComboBox)})
                w.grab().save(str(shots/(name+'-settings.png')))
                w.findChild(QtWidgets.QDialogButtonBox).button(QtWidgets.QDialogButtonBox.Ok).click();return
    except Exception:fail();timer.stop()
def next_fixture():
    global name,doc,row,timer
    try:
        if not queue:
            data['files']={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix in ['.step','.FCStd']}
            data['screenshots']={p.name:{'path':str(p),'sha256':sha(p)} for p in shots.glob('*.png')}
            (out/'REFERENCE.json').write_text(json.dumps(data,indent=2)+'\n')
            Gui.getMainWindow().close();return
        name=queue.pop(0);file=(Path(os.environ['CX035_GUI_INPUT'])/(name+'.FCStd')) if os.environ.get('CX035_GUI_INPUT') else refs/name/(name+'.FCStd')
        doc=App.openDocument(str(file))
        preparation=None
        if os.environ.get('CX035_GUI_PREPARE'):
            sys.path.insert(0,str(source.parent))
            from native_gui import prepare
            preparation=prepare(doc)
        else:doc.recompute()
        parts=[o for o in doc.Objects if o.TypeId=='App::Part' and getattr(o,'PolariRow','').startswith('MechPartInstance:')]
        row={'preparation':preparation,'name':name,'input_sha256':sha(file),'selected_parts':[o.PolariRow for o in parts]}
        row['object_errors']={o.Name:list(o.State) for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State}
        row['visible_shapes']=[o.Name for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull() and o.ViewObject.Visibility]
        Gui.activeDocument().activeView().viewAxonometric();Gui.activeDocument().activeView().fitAll()
        if preparation:
            doc.saveAs(str(out/(name+'.FCStd')))
        Gui.Selection.clearSelection()
        for p in parts:Gui.Selection.addSelection(p)
        Gui.updateGui();Gui.getMainWindow().grab().save(str(shots/(name+'-model.png')))
        timer=QtCore.QTimer();timer.timeout.connect(dialogs);timer.start(250)
        Gui.runCommand('Std_Export',0)
        timer.stop()
        exported=out/(name+'.step');assert exported.exists(),'GUI export did not write STEP'
        baseline=refs/name/(name+'.step')
        a=Part.Shape();a.read(str(exported));b=Part.Shape();b.read(str(baseline))
        row.update({'gui_sha256':sha(exported),'headless_sha256':sha(baseline),
            'raw_bytes_equal':exported.read_bytes()==baseline.read_bytes(),
            'timestamp_normalized_equal':normalize(exported.read_text())==normalize(baseline.read_text()),
            'gui_solids':len(a.Solids),'headless_solids':len(b.Solids),
            'gui_volume_mm3':a.Volume if not a.isNull() else None,'headless_volume_mm3':b.Volume,
            'volume_relative_error':abs(a.Volume-b.Volume)/b.Volume if not a.isNull() else None,'gui_valid':not a.isNull() and a.isValid()})
        data['fixtures'].append(row)
        App.closeDocument(doc.Name)
        QtCore.QTimer.singleShot(200,next_fixture)
    except Exception:fail()
QtCore.QTimer.singleShot(1500,next_fixture)
