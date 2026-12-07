"""FreeCAD-side check of the corner cube family.

Inside freecadcmd, with framework and framework/modules on sys.path:
    from mech.custom.families import corner_cube_native_selftest as t
    t.run('<output dir>', '<grabcad root>/extrusion-joints-and-frame')

* Source rows (2020, 3030): the native rebuild is compared with the author's STEP-derived FCStd. Volume error must
  stay inside the stated budget, which is the sum of the omitted details measured on 2026-11-28 (bevel-side blends,
  engraved label, corner patches). Each difference piece is reported with its volume and centre.
* Derived rows: each must interpret to one valid solid with the expected bounding box. No reference exists, so
  nothing else is claimed.
"""
import json
import os

from .corner_cube import FAMILY, build, configurations, native_shape

REFERENCES = {'2020': 'corner20-1/freecad/corner20.FCStd', '3030': 'corner30-1/freecad/corner30.FCStd'}
# omitted-detail budget (% of reference volume): bevel-side blends + label + chamfer-corner patches + margin
BUDGET_PCT = {'2020': 0.70, '3030': 0.40}


def run(output_dir, reference_root):
    import FreeCAD as App
    os.makedirs(output_dir, exist_ok=True)
    report, failures = {}, []
    for key in configurations():
        d = build(FAMILY, dict(units='mm', configuration=key), emit_equations=False)
        shape = native_shape(d)
        P = d['configuration']['profile_mm']
        bb = shape.BoundBox
        entry = dict(status=d['configuration']['status'], volume_mm3=round(shape.Volume, 2), valid=shape.isValid(),
                     solids=len(shape.Solids), bbox=[round(v, 3) for v in (bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax)])
        expected_bb = [-P / 2, P / 2 + 2.5, -P / 2, P / 2, -P / 2, P / 2]
        if not entry['valid'] or entry['solids'] != 1 or max(abs(a - b) for a, b in zip(entry['bbox'], expected_bb)) > 1e-3:
            failures.append(key + ': not one valid solid with the expected bounding box')
        if key in REFERENCES:
            doc = App.openDocument(os.path.join(reference_root, REFERENCES[key]))
            try:
                ref = [o for o in doc.Objects if o.TypeId == 'Part::Feature' and not o.Shape.isNull()][0].Shape.Solids[0]
                err = 100 * (shape.Volume - ref.Volume) / ref.Volume
                entry.update(reference_volume_mm3=round(ref.Volume, 2), error_pct=round(err, 3), budget_pct=BUDGET_PCT[key])
                pieces = []
                for name, diff in (('model_not_in_reference', shape.cut(ref, 1e-3)), ('reference_not_in_model', ref.cut(shape, 1e-3))):
                    for p in sorted(diff.Solids, key=lambda s: -s.Volume)[:8]:
                        pieces.append(dict(side=name, volume_mm3=round(p.Volume, 3), centre=[round(c, 2) for c in p.CenterOfMass]))
                entry['difference_pieces'] = pieces
                if not 0 <= err <= BUDGET_PCT[key]:
                    failures.append('%s: volume error %.3f%% outside 0..%.2f%%' % (key, err, BUDGET_PCT[key]))
            finally:
                App.closeDocument(doc.Name)
        shape.exportStep(os.path.join(output_dir, 'corner-cube-%s.step' % key))
        report[key] = entry
    report['_failures'] = failures
    with open(os.path.join(output_dir, 'corner_cube_native_report.json'), 'w') as fh:
        json.dump(report, fh, indent=1)
    if failures:
        raise AssertionError('; '.join(failures))
    return report
