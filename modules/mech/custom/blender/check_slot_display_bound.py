"""Check the explicitly enlarged float32 display envelope, separate from native proof."""
import os,sys,json,math
from pathlib import Path
import FreeCAD as A,Part
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified

def main():
    root=Path(os.environ['CHASSIS_ROOT']);out=root/'econ-slot-loading';report=read(out/'LOADING-REOPEN.json');contract=read(root/'assembly/SLOT-LOADING.json')
    if report['blend_sha256']!=sha(out/'square-slot-loading.blend') or report['contract_sha256']!=sha(root/'assembly/SLOT-LOADING.json'):raise ValueError('Stale rendered geometry evidence')
    budget=report['display_precision_budget_mm'];escape=report['max_envelope_escape_mm']
    if not math.isfinite(budget) or not 0<=escape<=budget<.001:raise ValueError('Unsupported display precision allowance')
    directory=root/'slot-nut-study';manifest=read(directory/'MANIFEST.json');path=verified(directory,'Slot_nut_study.FCStd',manifest['files']['Slot_nut_study.FCStd']['sha256'])
    doc=A.openDocument(str(path));beam=doc.getObject('SourceB003').Shape.copy();A.closeDocument(doc.Name)
    bounds=contract['qualification']['swept_bounds_source_local_mm'];expanded=[bounds[i]+(-budget if i<3 else budget) for i in range(6)]
    box=Part.makeBox(*[expanded[i+3]-expanded[i] for i in range(3)],A.Vector(*expanded[:3]));common=beam.common(box);distance=beam.distToShape(box)[0]
    passed=common.isValid() and common.Volume<1e-6 and distance>.09
    result=dict(schema='polari.blender-slot-display-bound/1',passed=passed,expanded_bounds_source_local_mm=expanded,display_precision_allowance_mm=budget,common_volume_mm3=common.Volume,minimum_distance_mm=distance,source_cached_document_sha256=sha(path),reopen_report_sha256=sha(out/'LOADING-REOPEN.json'),contract_sha256=sha(root/'assembly/SLOT-LOADING.json'),OCC=Part.OCC_VERSION,scope='Float32 display envelope only; original native proof and mesh remain unchanged; not manufacturing tolerance',physical_completion_verified=False)
    (out/'DISPLAY-BOUND.json').write_text(json.dumps(result,indent=2)+'\n');print('DISPLAY_BOUND_PASS',passed,distance,flush=True)
    if not passed:raise ValueError('Expanded display envelope not clear')
main()
