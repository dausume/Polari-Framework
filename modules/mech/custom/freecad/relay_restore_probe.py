"""@module mech.custom.freecad.relay_restore_probe
CX-035: paired joint references and explicitly detached connector frames.
Run under FreeCADCmd with CX035_RESTORE_OUT=/path/to/reference.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone


def main():
    import FreeCAD as App
    import UtilsAssembly
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from freecad_motion import build_slider_fixture, run_motion
    out = Path(os.environ['CX035_RESTORE_OUT'])
    out.mkdir(parents=True, exist_ok=True)
    doc = App.newDocument('RestoreProbe')
    asm, rail, slide, joint = build_slider_fixture(doc)
    # Reproduce the pre-CX-035 defect independently of the repaired helper.
    joint.Detach1 = joint.Detach2 = False
    joint.Reference1 = (rail, ['Face6'])
    joint.Reference2 = (slide, ['Face5'])
    doc.recompute()
    old = {'reference1_valid': UtilsAssembly.isRefValid(joint.Reference1, 2),
           'reference2_valid': UtilsAssembly.isRefValid(joint.Reference2, 2),
           'placement1': str(joint.Placement1), 'placement2': str(joint.Placement2)}
    joint.Detach1 = joint.Detach2 = True
    joint.Reference1 = (rail, ['Face6', 'Face6'])
    joint.Reference2 = (slide, ['Face5', 'Face5'])
    # Preserve the original relay's effective connector frames, which were
    # identity because findPlacement rejects its single-subelement references.
    joint.Placement1 = App.Placement()
    joint.Placement2 = App.Placement()
    doc.recompute()
    solved = asm.solve()
    run_motion(doc, asm, joint, slide, '100*time', 3, 0.1)
    before = {'frames': asm.numberOfFrames(), 'z_mm': slide.Placement.Base.z,
              'joint_distance_mm': joint.Distance.Value,
              'max_enabled': joint.EnableLengthMax, 'max_mm': joint.LengthMax.Value}
    file = out/'paired-reference.FCStd'
    doc.saveAs(str(file))
    App.closeDocument(doc.Name)
    doc = App.openDocument(str(file))
    doc.recompute()
    joint = doc.getObject('Slider')
    asm = doc.getObject('Assembly')
    rc = asm.generateSimulation(doc.getObject('Simulation'))
    n = asm.numberOfFrames()
    if n:
        asm.updateForFrame(n-1)
    after = {'reference1_valid': UtilsAssembly.isRefValid(joint.Reference1, 2),
             'reference2_valid': UtilsAssembly.isRefValid(joint.Reference2, 2),
             'generate_return': rc, 'frames': n,
             'z_mm': doc.getObject('Slide').Placement.Base.z,
             'joint_distance_mm': joint.Distance.Value,
             'max_enabled': joint.EnableLengthMax, 'max_mm': joint.LengthMax.Value}
    data = {'engine_version': App.Version(), 'date': datetime.now(timezone.utc).isoformat(),
            'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'helper_sha256': hashlib.sha256((Path(__file__).resolve().parents[1]/'freecad_motion.py').read_bytes()).hexdigest(),
            'original': old, 'solve_return': solved, 'before_save': before, 'after_restore': after,
            'files': {file.name: {'sha256': hashlib.sha256(file.read_bytes()).hexdigest(), 'bytes': file.stat().st_size}}}
    (out/'REFERENCE.json').write_text(json.dumps(data, indent=2)+'\n')
    App.closeDocument(doc.Name)

if os.environ.get('CX035_RESTORE_OUT'):
    main()
