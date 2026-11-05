"""@module mech.custom.freecad.mathshapes_iso_thread
CX-035 F: actual pinned Fasteners metric ScrewTap versus MathShapes thread field.
CX035_ISO_THREAD_OUT selects the output directory. Run under FreeCADCmd.
The workbench profile is measured as implemented, not certified as an ISO gauge.
"""
import hashlib, json, math, os, platform, re, sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    import FreeCAD as A
    import Part
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from native_step import regenerate,export_shapes
    root=Path(A.getUserAppDataDir())/'Mod/Fasteners'
    source=json.loads((root/'SOURCE.json').read_text())
    assert source['commit']=='fddd07af422b7d3a69098b32333711c5eeae184c'
    for name,meta in source['files'].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==meta['sha256'],name
    sys.path.insert(0,str(root))
    from FastenersCmd import FSScrewObject
    from FastenerBase import FsData,FsTitles
    reference_root=Path(__file__).resolve().parents[1]/'reference'
    inp=reference_root/'mathshapes-thread/INPUT.json'; data=json.loads(inp.read_text())
    out=Path(os.environ.get('CX035_ISO_THREAD_OUT',str(reference_root/'mathshapes-iso-thread')))
    out.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('MathShapesMetricThread')
    tap=doc.addObject('Part::FeaturePython','MetricTap');FSScrewObject(tap,'ScrewTap',None)
    tap.Diameter='M5';tap.Length=40;tap.Thread=True;tap.LeftHanded=False
    doc.recompute()
    assert tap.Shape.isValid() and len(tap.Shape.Solids)==1
    table=dict(zip(FsTitles['ScrewTapdef'],FsData['ScrewTapdef']['M5']))
    pitch=.8;major=5.;length=40.;minor=major-1.25*math.sqrt(3)/2*pitch
    bore=doc.addObject('Part::Cylinder','MinorBore');bore.Radius=minor/2;bore.Height=length
    bore.Placement.Rotation=A.Rotation(A.Vector(1,0,0),180)
    groove=doc.addObject('Part::Cut','ThreadGroove');groove.Base=tap;groove.Tool=bore
    doc.recompute();assert groove.Shape.isValid() and not groove.Shape.isNull()
    volume=groove.Shape.Volume
    # Measure the profile in a perpendicular mid-length section.
    section=tap.Shape.section(Part.makePlane(8,8,A.Vector(-4,-4,-20)))
    radii=[math.hypot(v.x,v.y) for e in section.Edges for v in e.discretize(200)]
    assert radii
    # A line through the radial flank intersects one interval per revolution.
    ray=Part.makeLine(A.Vector((minor+major)/4,0,-length),A.Vector((minor+major)/4,0,0))
    intersections=groove.Shape.common(ray)
    centers=sorted(e.CenterOfMass.z for e in intersections.Edges)
    pitches=[centers[i+1]-centers[i] for i in range(1,len(centers)-2)]
    assert len(pitches)>40 and max(abs(p-pitch) for p in pitches)<1e-5
    seed=json.loads(data['row']['parameters_json']);scale=data['mm_per_unit']
    comparisons=[]
    for sample in data['samples']:
        polari=abs(sample['deltaVolume'])*scale**3;err=abs(polari-volume)/volume
        comparisons.append({'grid':sample['resolution'],'polari_mm3':polari,'freecad_mm3':volume,
                            'relative_error':err,'tolerance_relative':.02,'verdict':'pass' if err<=.02 else 'diverges',
                            'method':sample['method']})
    report={'workbench_type':'ScrewTap','diameter':'M5','length_mm':length,'dimension_table':table,
            'minor_diameter_mm':{'polari':2*seed['r']*scale,'freecad':2*min(radii)},
            'major_diameter_mm':{'polari':2*(seed['r']+seed['depth'])*scale,'freecad':2*max(radii)},
            'pitch_mm':{'polari':seed['P']*scale,'freecad_min':min(pitches),'freecad_max':max(pitches),'intervals':len(pitches)},
            'groove_volume_mm3':volume,'bore_volume_mm3':bore.Shape.Volume,'full_tap_volume_mm3':tap.Shape.Volume,
            'removed_volume_comparisons':comparisons,
            'profile_reason':'MathShapes uses a rectangular radial band with constant axial duty. The workbench metric tap uses sloping flanks and a rounded tip extending beyond nominal major radius; those are different fields. Grid sampling adds a separate discretization error.',
            'source_geometry':'screw_maker.py CreateInnerThreadCutter and FsFunctions/FSmakeScrewTap.py; measured as implemented, not ISO gauge certification',
            'engine_version':A.Version(),'gui_verified':False}
    for obj in (tap,bore,groove):
        obj.addProperty('App::PropertyString','PolariRow','Polari');obj.PolariRow='AnchoredOffset:demo-m5-internal-thread'
        obj.addProperty('App::PropertyString','ComparisonRole','Polari');obj.ComparisonRole='independent workbench counterpart; not the rectangular seed field'
    regenerate(doc)
    doc.saveAs(str(out/'metric-thread.FCStd'))
    step=out/'metric-thread.step'
    step_export=export_shapes([(groove.PolariRow,groove.Shape)],step)
    imported=Part.Shape();imported.read(str(step));assert imported.isValid()
    report['step_reimport_volume_delta_mm3']=abs(imported.Volume-volume)
    report['step_reimport_relative_error']=report['step_reimport_volume_delta_mm3']/volume
    report['step_reimport_tolerance_relative']=.001
    report['step_reimport_tolerance_basis']='knob: 0.1% round-trip volume check, separate from the handoff 2% field comparison'
    assert report['step_reimport_relative_error']<.001
    A.closeDocument(doc.Name);doc=A.openDocument(str(out/'metric-thread.FCStd'));doc.recompute()
    report['restore_volume_delta_mm3']=abs(doc.ThreadGroove.Shape.Volume-volume)
    assert report['restore_volume_delta_mm3']<1e-7;A.closeDocument(doc.Name)
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    (out/'SOURCE.json').write_bytes((root/'SOURCE.json').read_bytes())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    ref={'date':datetime.now(timezone.utc).isoformat(),'engine_version':A.Version(),'machine':platform.node(),
         'script_sha256':sha(Path(__file__)),'input_sha256':sha(inp),'workbench_commit':source['commit'],
         'gui_verified':False,'step_normalization':'none','step_export':step_export,'step_helper_sha256':sha(Path(__file__).with_name('native_step.py')),'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.name in ['COMPARE.json','SOURCE.json','metric-thread.FCStd','metric-thread.step']}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2,sort_keys=True)+'\n')
    print('ISO_THREAD_PASS',json.dumps(report),flush=True)


main()
