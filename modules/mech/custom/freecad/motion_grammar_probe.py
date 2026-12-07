"""@module mech.custom.freecad.motion_grammar_probe
CX-035 runtime checks complementing the pinned Ondsel parser/source audit.
CX035_GRAMMAR_OUT=dir FreeCADCmd this.py. Fresh assembly for each formula.
"""
import hashlib,json,os,platform,sys
from pathlib import Path
from datetime import datetime,timezone


def main():
    import FreeCAD as A
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from freecad_motion import build_slider_fixture,run_motion
    out=Path(os.environ['CX035_GRAMMAR_OUT']);out.mkdir(parents=True,exist_ok=True);runs=[]
    formulas=['100*time','50*sin(time)','50*cos(time)','sin(pi*time)','(10+20*time)/2','time^2',
              'arctan(time)','arctan(0)','asin(time/10)','asin(0)','arcsin(time/10)','abs(time+1)',
              'exp(time)','exp(0)','min(time,1)','max(time,0)','sqrt(time+1)','tan(time)']
    for i,formula in enumerate(formulas):
        doc=A.newDocument('Grammar'+str(i));asm,rail,slide,joint=build_slider_fixture(doc);row={'formula':formula}
        try:
            frames=run_motion(doc,asm,joint,slide,formula,0.4,0.1)
            row.update(verdict='generated',frames=len(frames),last_z_mm=slide.Placement.Base.z)
        except Exception as e:row.update(verdict='refused',frames=asm.numberOfFrames(),error=str(e))
        # Capture the native return code too; zero is not evidence of a generated simulation.
        row['repeat_generate_return']=asm.generateSimulation(doc.getObject('Simulation'));row['repeat_frames']=asm.numberOfFrames()
        runs.append(row);A.closeDocument(doc.Name)
    report={'runtime_runs':runs,'note':'Recognized parser syntax and implemented motion derivatives are different capabilities. Constant folding can make arctan(0) work although arctan(time) fails. Native return 0 with zero frames is failure for this relay.','gui_verified':False}
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'motion_helper_sha256':hashlib.sha256((Path(__file__).resolve().parents[1]/'freecad_motion.py').read_bytes()).hexdigest(),'files':{'COMPARE.json':{'sha256':hashlib.sha256((out/'COMPARE.json').read_bytes()).hexdigest(),'bytes':(out/'COMPARE.json').stat().st_size}}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n');print('GRAMMAR_COMPLETE',json.dumps(runs))

if os.environ.get('CX035_GRAMMAR_OUT'):main()
