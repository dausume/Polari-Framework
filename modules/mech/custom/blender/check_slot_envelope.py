"""Read-only independent cached-BRep square slot sweep and witness controls."""
import os,sys,json,math
from pathlib import Path
import FreeCAD as A,Part
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified

def main():
    root=Path(os.environ['CHASSIS_ROOT']);directory=root/'slot-nut-study';out=root/'econ-slot-review';out.mkdir(exist_ok=True)
    manifest=read(directory/'MANIFEST.json')
    for name,e in manifest['files'].items():verified(directory,name,e['sha256'])
    for name,digest in manifest['supplemental_manifests'].items():verified(directory,name,digest)
    sm=read(directory/'sweep/MANIFEST.json')
    for name,e in sm['files'].items():verified(directory/'sweep',name,e['sha256'])
    report=read(directory/'sweep/SWEEP_REPORT.json');prior=read(directory/'REPORT.json')
    if report['prior_sample_report_sha256']!=sha(directory/'REPORT.json') or report['source_sha256']!=prior['source']['sha256']:raise ValueError('Source/report lineage mismatch')
    sys.path.insert(0,str(root/'fasteners/FastenersWB'));import FastenersCmd
    native=root/'fasteners/square-nut/din562-M3.FCStd'
    if sha(native)!=report['nut_sha256']:raise ValueError('Square native hash mismatch')
    doc=A.openDocument(str(directory/'Slot_nut_study.FCStd'));beam=doc.getObject('SourceB003').Shape.copy();A.closeDocument(doc.Name)
    doc=A.openDocument(str(native));nut=doc.getObject('Fastener').Shape.copy();A.closeDocument(doc.Name)
    bounds=report['swept_bounds_mm'];box=Part.makeBox(*[bounds[i+3]-bounds[i] for i in range(3)],A.Vector(*bounds[:3]));cases=[]
    for name,shift in [('nominal',0),('outward_interference',-report['positive_shift_control']['outward_shift_mm']),('outside_clear',-report['negative_control']['outward_shift_mm'])]:
        posed=box.copy();posed.translate(A.Vector(shift,0,0));common=beam.common(posed)
        witnesses=[]
        if name=='outward_interference':
            for xyz in report['positive_shift_control']['strict_interior_witnesses']:
                p=A.Vector(*xyz);witnesses.append(dict(point_mm=xyz,inside_beam=beam.isInside(p,1e-8,False),inside_envelope=posed.isInside(p,1e-8,False)))
        cases.append(dict(case=name,intersection_volume_mm3=common.Volume,common_valid=common.isValid(),minimum_distance_mm=beam.distToShape(posed)[0],witnesses=witnesses))
    endpoint_checks=[]
    for z in (report['start_z_mm'],report['end_z_mm']):
        posed=nut.copy();posed.Placement=A.Placement(A.Vector(report['base_x_mm'],report['fixed_y_mm'],z),A.Rotation(A.Vector(0,1,0),-90));b=posed.optimalBoundingBox(False,False)
        values=[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
        endpoint_checks.append(dict(z_mm=z,bounds_mm=values,contained=all(values[i]>=bounds[i] and values[i+3]<=bounds[i+3] for i in range(3))))
    passed=all(e['contained'] for e in endpoint_checks) and all(c['common_valid'] for c in cases) and cases[0]['intersection_volume_mm3']<1e-6 and cases[0]['minimum_distance_mm']>1e-5 and cases[1]['intersection_volume_mm3']>1 and all(w['inside_beam'] and w['inside_envelope'] for w in cases[1]['witnesses']) and cases[2]['intersection_volume_mm3']<1e-6 and cases[2]['minimum_distance_mm']>1
    result=dict(schema='polari.blender-independent-slot-envelope/1',passed=passed,FreeCAD=A.Version(),OCC=Part.OCC_VERSION,cases=cases,native_endpoint_bounds_contained=all(e['contained'] for e in endpoint_checks),endpoint_checks=endpoint_checks,bounds_method='optimalBoundingBox(False,False); ordinary BoundBox may include spline control-point overbounds',source_cached_document_sha256=sha(directory/'Slot_nut_study.FCStd'),square_native_sha256=sha(native),sweep_report_sha256=sha(directory/'sweep/SWEEP_REPORT.json'),physical_installation_certified=False,scope='Isolated cached source BRep and conservative fixed-orientation translation box; no scene motion chosen, neighboring obstacles, force or torque claim')
    (out/'INDEPENDENT-SWEEP.json').write_text(json.dumps(result,indent=2)+'\n');print('SLOT_ENVELOPE_PASS',passed,flush=True)
    if not passed:raise ValueError('Sweep control check failed')
main()
