"""@module mech.custom.freecad.gui_relay_probe
CX-035 native Simulation task-panel probe, run by a FreeCAD GUI macro.
Set CX035_GUI_OUT, then exec(compile(script.read_text(), str(script), 'exec'))
with __file__ set to this script. Requires a real Qt xcb display; a private
Xvfb display is supported and recorded distinctly from physical desktop use.
"""
import FreeCAD as App, FreeCADGui as Gui
from PySide import QtCore, QtWidgets
from pathlib import Path
import sys,traceback,json,os,hashlib
from datetime import datetime, timezone
out=Path(os.environ['CX035_GUI_OUT']); out.mkdir(parents=True,exist_ok=True)
source=Path(__file__).resolve()
shots=Path(os.environ.get('CX035_GUI_SHOTS',str(Path.home()/'collab/mech-freecad/shots/gui-relay')))
shots.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(source.parents[1]))
def start():
    global doc,asm,rail,slide,joint,command,panel
    try:
        import freecad_motion
        import CommandCreateSimulation as C
        Gui.activateWorkbench('AssemblyWorkbench')
        doc=App.newDocument('NativeGuiRelay')
        asm,rail,slide,joint=freecad_motion.build_slider_fixture(doc)
        Gui.activeDocument().setEdit(asm.Name)
        command=C.CommandCreateSimulation()
        if not command.IsActive(): raise RuntimeError('Native Simulation command inactive')
        command.Activated()
        panel=command.panel
        panel.createMotionObject('Linear',joint,'100*time')
        panel.form.TimeEndSpinBox.setProperty('rawValue',3.0)
        panel.form.TimeStepOutputSpinBox.setProperty('rawValue',0.1)
        panel.form.RunKinematicsButton.click()
        Gui.activeDocument().activeView().viewAxonometric()
        Gui.activeDocument().activeView().fitAll()
        QtCore.QTimer.singleShot(1500,capture)
    except Exception:
        (out/'ERROR.txt').write_text(traceback.format_exc())
def capture():
    try:
        rows=[]
        for f in [0,1,2,31]:
            panel.form.frameSlider.setValue(f)
            Gui.updateGui()
            rows.append({'frame':f,'label':panel.form.FrameTimeLabel.text(),'z_mm':slide.Placement.Base.z,'distance_mm':joint.Distance.Value})
        Gui.getMainWindow().grab().save(str(shots/'native-simulation.png'))
        data={'engine_version':App.Version(),'display':os.environ.get('DISPLAY'), 'platform':QtWidgets.QApplication.platformName(), 'observation_method':os.environ.get('CX035_GUI_METHOD','unspecified GUI display'),'frames':asm.numberOfFrames(),'samples':rows,'max_enabled':joint.EnableLengthMax,'max_mm':joint.LengthMax.Value}
        def props(obj):
            return {p:{'type':obj.getTypeIdOfProperty(p),'value':str(getattr(obj,p)),
                       'status':obj.getPropertyStatus(p)} for p in obj.PropertiesList}
        data['native_simulation_properties']=props(panel.simFeaturePy)
        data['native_motion_properties']=props(panel.simFeaturePy.Group[0])
        panel.accept()
        Gui.activeDocument().resetEdit()
        doc.recompute()
        doc.saveAs(str(out/'native-relay.FCStd'))
        import freecad_motion
        expected=freecad_motion.run_motion(doc,asm,joint,slide,'100*time',3,0.1)
        data['scripted_simulation_properties']=props(doc.getObject('Simulation001'))
        data['headless_helper_samples']=expected
        data['date']=datetime.now(timezone.utc).isoformat()
        data['script_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
        data['helper_sha256']=hashlib.sha256((source.parents[1]/'freecad_motion.py').read_bytes()).hexdigest()
        data['files']={p.name:{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
                       for p in [shots/'native-simulation.png',out/'native-relay.FCStd']}
        (out/'REFERENCE.json').write_text(json.dumps(data,indent=2)+'\n')
        App.closeDocument(doc.Name)
        QtCore.QTimer.singleShot(100,Gui.getMainWindow().close)
    except Exception:
        (out/'ERROR.txt').write_text(traceback.format_exc())
QtCore.QTimer.singleShot(1500,start)
