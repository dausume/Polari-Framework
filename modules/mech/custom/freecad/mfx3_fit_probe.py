"""@module mech.custom.freecad.mfx3_fit_probe
Sample native drawer-fixture interference over the declared 0..250 mm travel.
CX035_MFX3_MODEL / CX035_MFX3_FIT_OUT override the saved input and output paths.
Uses Assembly Motion; sampled clearance is not a continuous swept-volume proof.
"""
import csv, hashlib, itertools, json, os, platform, sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    import FreeCAD as A
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from freecad_motion import run_motion
    model = Path(os.environ.get('CX035_MFX3_MODEL', str(Path(__file__).resolve().parents[1]/'reference/mfx-3/mfx-3.FCStd')))
    out = Path(os.environ.get('CX035_MFX3_FIT_OUT', str(model.parent/'fit')))
    out.mkdir(parents=True, exist_ok=True)
    doc = A.openDocument(str(model)); asm = doc.Assembly
    parts = {p.PolariRow.split(':',1)[1]:p for p in asm.Group if p.TypeId=='App::Part'}
    assert set(parts)=={'cabinet','slide-left','slide-right','drawer-box','baseplate'}
    # Saved App::Part child order is not a tip: extrusion union dependencies can
    # follow the final cut after reopening. Select the generator's final features.
    shapes = {'cabinet':doc.ExtrusionProfile,'baseplate':doc.Cut,
              'slide-left':doc.Block,'slide-right':doc.Block001,'drawer-box':doc.DrawerShell}
    assert all(s.Shape.isValid() and len(s.Shape.Solids)==1 for s in shapes.values())
    start = parts['drawer-box'].Placement.Base.z
    run_motion(doc, asm, doc.mfx_3_slide, parts['drawer-box'], '100*time', 2.5, .1)
    assert asm.numberOfFrames()==27
    samples=[]; summaries={}
    for frame in range(1,asm.numberOfFrames()):
        asm.updateForFrame(frame)
        travel = parts['drawer-box'].Placement.Base.z-start
        assert abs(travel-(frame-1)*10)<1e-9
        world={}
        for name,obj in shapes.items():
            shape=obj.Shape.copy();shape.Placement=parts[name].Placement*shape.Placement;world[name]=shape
        for a,b in itertools.combinations(sorted(world),2):
            gap=world[a].distToShape(world[b])[0]
            volume=world[a].common(world[b]).Volume if gap<1e-7 else 0.0
            sample={'frame':frame,'t_s':(frame-1)*.1,'travel_mm':travel,'a':a,'b':b,'gap_mm':gap,'overlap_mm3':volume}
            samples.append(sample)
            key=a+' / '+b
            summary=summaries.setdefault(key,{'a':a,'b':b,'representation':'includes-slide-envelope' if a.startswith('slide') or b.startswith('slide') else 'native-solid-pair',
                'samples':0,'overlapping_samples':0,'max_overlap_mm3':0.0,'min_gap_mm':gap,'first_overlap_travel_mm':None,'last_overlap_travel_mm':None})
            summary['samples']+=1;summary['min_gap_mm']=min(summary['min_gap_mm'],gap)
            summary['max_overlap_mm3']=max(summary['max_overlap_mm3'],volume)
            if volume>1e-7:
                summary['overlapping_samples']+=1
                if summary['first_overlap_travel_mm'] is None:summary['first_overlap_travel_mm']=travel
                summary['last_overlap_travel_mm']=travel
        print('MFX3_FIT_FRAME',frame,travel,flush=True)
    report={'pairs':summaries,'travel_mm':[0,250],'step_mm':10,'position_samples':26,'pair_samples':len(samples),
            'overlap_tolerance_mm3':1e-7,'native_overlapping_pairs':sum(s['overlapping_samples']>0 and s['representation']=='native-solid-pair' for s in summaries.values()),
            'scope':'Saved row placements and native drawer dimensional knobs; slide envelopes are not raceways. Discrete samples, not continuous swept-volume or remaining-DOF evidence.',
            'engine_version':A.Version(),'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest()}
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    with (out/'samples.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(samples[0]));w.writeheader();w.writerows(samples)
    reference={'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'engine_version':A.Version(),
               'model_sha256':report['model_sha256'],'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               'motion_helper_sha256':hashlib.sha256((Path(__file__).resolve().parents[1]/'freecad_motion.py').read_bytes()).hexdigest(),
               'gui_verified':False,'files':{p.name:{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in (out/'COMPARE.json',out/'samples.csv')}}
    (out/'REFERENCE.json').write_text(json.dumps(reference,indent=2,sort_keys=True)+'\n')
    A.closeDocument(doc.Name)
    print('MFX3_FIT_PASS',json.dumps(report),flush=True)


main()
