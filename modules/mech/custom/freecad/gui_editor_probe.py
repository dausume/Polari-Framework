"""@module mech.custom.freecad.gui_editor_probe
Native Add Motion, formula help and timer playback; run as a GUI macro.
CX035_GUI_OUT sets output, CX035_GUI_METHOD describes the display.
"""
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets
from pathlib import Path
from datetime import datetime, timezone
import os, sys, json, hashlib, traceback
source=Path(__file__).resolve()
shots=Path(os.environ.get('CX035_GUI_SHOTS',str(Path.home()/'collab/mech-freecad/shots/gui-editor')))
shots.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(source.parents[1]))
out=Path(os.environ['CX035_GUI_OUT']);out.mkdir(parents=True,exist_ok=True)
data={'engine_version':App.Version(),'date':datetime.now(timezone.utc).isoformat(),
      'platform':QtWidgets.QApplication.platformName(),'display':os.environ.get('DISPLAY'),
      'method':os.environ.get('CX035_GUI_METHOD'),
      'script_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'playback':[]}

def guarded(fn):
    def call():
        try:fn()
        except Exception:
            (out/'ERROR.txt').write_text(traceback.format_exc())
    return call

@guarded
def edit_dialog():
    dialogs=[w for w in QtWidgets.QApplication.topLevelWidgets()
             if isinstance(w,QtWidgets.QDialog) and w.isVisible() and w.findChild(QtWidgets.QLineEdit)]
    assert len(dialogs)==1, len(dialogs)
    dialog=dialogs[0]
    formula=dialog.findChild(QtWidgets.QLineEdit)
    formula.setText('100*time')
    help_button=next(w for w in dialog.findChildren(QtWidgets.QPushButton) if w.text()=='Help')
    help_button.click()
    Gui.updateGui()
    data['editor_labels']=[{'text':w.text(),'tooltip':w.toolTip()} for w in dialog.findChildren(QtWidgets.QLabel)]
    dialog.grab().save(str(shots/'motion-editor-help.png'))
    dialog.findChild(QtWidgets.QDialogButtonBox).button(QtWidgets.QDialogButtonBox.Ok).click()

@guarded
def start():
    global doc,asm,slide,joint,panel,command
    import freecad_motion, CommandCreateSimulation as C
    Gui.activateWorkbench('AssemblyWorkbench')
    doc=App.newDocument('EditorPlayback')
    asm,rail,slide,joint=freecad_motion.build_slider_fixture(doc)
    Gui.activeDocument().setEdit(asm.Name)
    command=C.CommandCreateSimulation();assert command.IsActive()
    command.Activated();panel=command.panel
    QtCore.QTimer.singleShot(250,edit_dialog)
    panel.form.AddButton.click()
    assert len(panel.simFeaturePy.Group)==1
    data['accepted_formula']=panel.simFeaturePy.Group[0].Formula
    assert data['accepted_formula']=='100*time'
    panel.form.TimeEndSpinBox.setProperty('rawValue',3.0)
    panel.form.TimeStepOutputSpinBox.setProperty('rawValue',0.1)
    panel.form.FramesPerSecondSpinBox.setValue(10)
    panel.form.RunKinematicsButton.click()
    data['frames']=asm.numberOfFrames()
    panel.form.frameSlider.setValue(1)
    panel.form.frameSlider.valueChanged.connect(record_frame)
    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
    panel.form.PlayForwardButton.click()
    QtCore.QTimer.singleShot(950,finish)

def record_frame(frame):
    data['playback'].append({'frame':frame,'label':panel.form.FrameTimeLabel.text(),
                             'z_mm':slide.Placement.Base.z,'distance_mm':joint.Distance.Value})

@guarded
def finish():
    panel.form.StopButton.click()
    data['timer_active_after_stop']=panel.animationTimer.isActive()
    Gui.getMainWindow().grab().save(str(shots/'playback-stopped.png'))
    assert len(data['playback'])>=3
    data['max_position_error_mm']=max(abs(r['z_mm']-(r['frame']-1)*10) for r in data['playback'])
    assert data['max_position_error_mm']<1e-9 and not data['timer_active_after_stop']
    panel.accept();Gui.activeDocument().resetEdit()
    doc.recompute();doc.saveAs(str(out/'editor-relay.FCStd'))
    data['files']={p.name:{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
                   for p in [shots/'motion-editor-help.png',shots/'playback-stopped.png',out/'editor-relay.FCStd']}
    (out/'REFERENCE.json').write_text(json.dumps(data,indent=2)+'\n')
    App.closeDocument(doc.Name)
    QtCore.QTimer.singleShot(100,Gui.getMainWindow().close)

QtCore.QTimer.singleShot(1500,start)
