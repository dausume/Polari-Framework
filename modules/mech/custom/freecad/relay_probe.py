"""@module mech.custom.freecad.relay_probe
CX-035 relay evidence. Run with CX035_OUT set under FreeCADCmd.
Each formula uses a fresh document; raw solver coordinates are not rounded.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
from datetime import datetime, timezone


def main():
    import FreeCAD as App
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from freecad_motion import build_slider_fixture, run_motion
    out = Path(os.environ['CX035_OUT'])
    out.mkdir(parents=True, exist_ok=True)
    results = []
    formulas = ['100*time', '50*sin(time)', '10*time+20*time^2',
                'min(100*time,250)', 'max(time,0)', 'arctan(time)', 'exp(time)']
    for index, formula in enumerate(formulas):
        doc = App.newDocument('Relay%d' % index)
        asm, rail, slide, joint = build_slider_fixture(doc)
        row = {'formula': formula, 'length_max_enabled': joint.EnableLengthMax,
               'length_max_mm': joint.LengthMax.Value, 'end_s': 3, 'step_s': 0.1}
        try:
            run_motion(doc, asm, joint, slide, formula, 3, 0.1)
            raw = []
            for frame in range(asm.numberOfFrames()):
                asm.updateForFrame(frame)
                raw.append({'frame': frame, 't_s': '' if frame == 0 else (frame-1)*0.1,
                            'x': slide.Placement.Base.x, 'y': slide.Placement.Base.y,
                            'z': slide.Placement.Base.z, 'joint_distance_mm': joint.Distance.Value})
            name = 'formula-%d.csv' % index
            with (out/name).open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(raw[0]))
                writer.writeheader()
                writer.writerows(raw)
            row.update(frames=len(raw), final_z_mm=raw[-1]['z'], csv=name,
                       status='generated', final_joint_distance_mm=joint.Distance.Value)
            if index == 0:
                sim = doc.getObject('Simulation')
                row['simulation_properties'] = {p: {'type': sim.getTypeIdOfProperty(p), 'value': str(getattr(sim,p))}
                                                for p in sim.PropertiesList}
                row['assembly_dof_api_candidates'] = [p for p in dir(asm) if 'dof' in p.lower() or 'freedom' in p.lower()]
                doc.saveAs(str(out/'relay.FCStd'))
        except Exception as exc:
            row.update(status='refused', error=str(exc), frames=asm.numberOfFrames())
        results.append(row)
        App.closeDocument(doc.Name)
    script = Path(__file__).resolve()
    data = {'task': 'CX-035', 'engine_version': App.Version(), 'machine': platform.node(),
            'date': datetime.now(timezone.utc).isoformat(), 'script': script.name,
            'script_sha256': hashlib.sha256(script.read_bytes()).hexdigest(),
            'runs': results, 'gui_verified': False,
            'files': {p.name: {'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'bytes': p.stat().st_size}
                      for p in sorted(out.iterdir()) if p.is_file() and p.suffix in ('.csv', '.FCStd')}}
    (out/'REFERENCE.json').write_text(json.dumps(data, indent=2)+'\n')

if os.environ.get('CX035_OUT'):
    main()
