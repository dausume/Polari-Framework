"""@module mech.custom.freecad.rotation_roundtrip_probe
Isolate native shape save/restore drift with a rotated Part::Box.

Run with ordinary Python; each export runs in a fresh pinned FreeCADCmd process.
CX035_ROTATION_OUT selects scratch artifacts; CX035_ROTATION_REFERENCE selects
the small indexed report. No STEP bytes are edited after the native writer.
This is a geometry-only diagnostic, not an assembly-export acceptance waiver.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

source = Path(__file__).resolve()
out = Path(os.environ.get('CX035_ROTATION_OUT', str(Path.home() / 'collab/mech-freecad/rotation-roundtrip')))
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def child():
    import FreeCAD as A
    import Part
    from OCC.Core.BRepTools import breptools
    from OCC.Core.STEPControl import STEPControl_Writer, STEPControl_AsIs
    from OCC.Core.APIHeaderSection import APIHeaderSection_MakeHeader
    from OCC.Core.TCollection import TCollection_HAsciiString
    from OCC.Core.Interface import Interface_Static
    from OCC.Core.IFSelect import IFSelect_RetDone

    angle = int(os.environ['CX035_ROTATION_ANGLE'])
    phase = os.environ['CX035_ROTATION_PHASE']
    directory = out / str(angle)
    directory.mkdir(parents=True, exist_ok=True)
    if phase == 'built':
        doc = A.newDocument('RotationProbe')
        obj = doc.addObject('Part::Box', 'Block')
        obj.Length, obj.Width, obj.Height = 10, 3, 20
        obj.Placement.Rotation = A.Rotation(A.Vector(0, 0, 1), angle)
    else:
        doc = A.openDocument(str(directory / 'built.FCStd'))
        obj = doc.getObject('Block')
        if phase == 'regenerated':
            obj.touch()
    doc.recompute()
    shape = obj.Shape.copy()
    assert shape.isValid() and len(shape.Solids) == 1
    writer = STEPControl_Writer()
    assert Interface_Static.SetCVal('write.step.product.name', 'RotationProbe')
    assert writer.Transfer(breptools.ReadFromString(shape.exportBrepToString()), STEPControl_AsIs) == IFSelect_RetDone
    header = APIHeaderSection_MakeHeader(writer.Model())
    header.SetTimeStamp(TCollection_HAsciiString('2000-01-01T00:00:00'))
    header.SetName(TCollection_HAsciiString('RotationProbe'))
    header.Apply(writer.Model())
    step = directory / (phase + '.step')
    assert writer.Write(str(step)) == IFSelect_RetDone
    restored = Part.Shape()
    restored.read(str(step))
    assert restored.isValid() and len(restored.Solids) == 1
    assert abs(restored.Volume - 600) < 1e-8
    doc.saveAs(str(directory / (phase + '.FCStd')))
    report = dict(angle_deg=angle, phase=phase, engine_version=list(A.Version()),
                  object_quaternion=list(obj.Placement.Rotation.Q),
                  shape_quaternion=list(shape.Placement.Rotation.Q),
                  volume_mm3=shape.Volume, step_volume_mm3=restored.Volume,
                  step_sha256=sha(step), model_sha256=sha(directory / (phase + '.FCStd')))
    (directory / (phase + '.json')).write_text(json.dumps(report, indent=2) + '\n')
    A.closeDocument(doc.Name)


def main():
    from datetime import datetime, timezone
    # no path is written here (iwd-7b): the probe's own knob, then the device knob POLARI_FREECAD, then the PATH
    executable = Path(os.environ.get('CX035_FREECADCMD') or os.environ.get('POLARI_FREECAD') or 'freecadcmd')
    cases = []
    for angle in [0, 45, 90, 135, 180, 270]:
        records = {}
        for phase in ['built', 'restored', 'regenerated']:
            directory = out / str(angle)
            directory.mkdir(parents=True, exist_ok=True)
            marker = directory / (phase + '.json')
            marker.unlink(missing_ok=True)
            profile = directory / (phase + '.cfg')
            profile.unlink(missing_ok=True)
            env = dict(os.environ, CX035_ROTATION_ANGLE=str(angle), CX035_ROTATION_PHASE=phase,
                       CX035_ROTATION_OUT=str(out))
            result = subprocess.run([str(executable), '-u', str(profile), str(source)],
                                    env=env, capture_output=True, text=True)
            (directory / (phase + '.log')).write_text(result.stdout + result.stderr)
            # FreeCADCmd can return zero after a Python exception.
            assert result.returncode == 0 and marker.is_file(), (angle, phase)
            records[phase] = json.loads(marker.read_text())
        built, restored, regenerated = [records[p] for p in ['built', 'restored', 'regenerated']]
        cases.append(dict(angle_deg=angle, records=records,
                          restored_raw_step_equal=built['step_sha256'] == restored['step_sha256'],
                          regenerated_raw_step_equal=built['step_sha256'] == regenerated['step_sha256'],
                          restored_object_placement_equal=built['object_quaternion'] == restored['object_quaternion']))
    report = dict(date=datetime.now(timezone.utc).isoformat(), script_sha256=sha(source),
                  artifact_directory=str(out), acceptance_complete=False,
                  scope='Single rotated native box; fresh processes; fixed writer header; no post-export rewriting. Not native colored assembly export.',
                  dimensions_basis='Diagnostic knob: 10 x 3 x 20 mm; analytic volume 600 mm3.', cases=cases)
    reference = Path(os.environ.get('CX035_ROTATION_REFERENCE', str(source.parents[1] / 'reference/rotation-roundtrip/REFERENCE.json')))
    reference.parent.mkdir(parents=True, exist_ok=True)
    reference.write_text(json.dumps(report, indent=2) + '\n')
    for case in cases:
        print(case['angle_deg'], 'restored:', case['restored_raw_step_equal'], 'regenerated:', case['regenerated_raw_step_equal'])


if os.environ.get('CX035_ROTATION_PHASE'):
    child()
else:
    main()
