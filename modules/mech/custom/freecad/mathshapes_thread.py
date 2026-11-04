"""@module mech.custom.freecad.mathshapes_thread
CX-035 F: seed's rectangular helical groove versus a native Part::Helix sweep.
Export: PYTHONPATH=.:modules CX035_THREAD_EXPORT=input.json python3 this.py
Build: CX035_THREAD_INPUT=input.json CX035_THREAD_OUT=dir FreeCADCmd this.py
The seed is a rectangular band, not an ISO 60-degree flank profile.
"""
import hashlib
import json
import math
import os
import platform
import re
from pathlib import Path
from datetime import datetime, timezone


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def export(path):
    from types import SimpleNamespace
    from mathshapes.shape_seed import SEED_MATH_SHAPES
    from mathshapes.shape_anchor_seed import SEED_SHAPE_ANCHORS, SEED_ANCHORED_OFFSETS, SEED_SHAPE_ANCHOR_ANALYSES
    from polariNoCode.analysis_calls import call_analysis
    tables = {name: {r['name']: SimpleNamespace(**r) for r in rows} for name, rows in [
        ('MathShapeDefinition', SEED_MATH_SHAPES), ('ShapeAnchor', SEED_SHAPE_ANCHORS),
        ('AnchoredOffset', SEED_ANCHORED_OFFSETS), ('AnalysisDefinition', SEED_SHAPE_ANCHOR_ANALYSES)]}
    manager=SimpleNamespace(objectTables=tables)
    row=vars(tables['AnchoredOffset']['demo-m5-internal-thread'])
    samples=[call_analysis(manager,'ms-offset-sample',{'offset':row['name'],'grid':n}) for n in [48,64,80]]
    if not all(s['ok'] for s in samples): raise RuntimeError(samples)
    data={'row':row,'anchor':vars(tables['ShapeAnchor'][row['anchor_ref']]),
          'mm_per_unit':10,'length_unit':'cm','samples':samples,'script_sha256':sha(__file__),
          'profile_note':'The actual seed uses a constant radial band and constant axial duty: rectangular, not ISO 68-1 flanks.'}
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,indent=2)+'\n')


def build():
    import FreeCAD as App
    import Part
    source=Path(os.environ['CX035_THREAD_INPUT']);data=json.loads(source.read_text())
    out=Path(os.environ['CX035_THREAD_OUT']);out.mkdir(parents=True,exist_ok=True)
    params=json.loads(data['row']['parameters_json']);scale=data['mm_per_unit']
    r=params['r']*scale;R=(params['r']+params['depth'])*scale
    pitch=params['P']*scale;half_width=params['h']*scale
    length=json.loads(data['row']['extent_json'])['w'][1]*scale
    origin=json.loads(data['anchor']['hit_json'])
    transform=App.Placement(App.Vector(*(v*scale for v in origin)),App.Rotation(App.Vector(1,0,0),180))
    doc=App.newDocument('MathShapesThread')
    helix=doc.addObject('Part::Helix','ThreadHelix');helix.Pitch=pitch;helix.Height=length+2*pitch;helix.Radius=(r+R)/2
    helix.Placement=transform*App.Placement(App.Vector(0,0,-pitch/2),App.Rotation())
    z=-pitch/2
    pts=[App.Vector(r,0,z-half_width),App.Vector(R,0,z-half_width),App.Vector(R,0,z+half_width),App.Vector(r,0,z+half_width)]
    pts=[transform.multVec(p) for p in pts]
    profile=doc.addObject('Part::Feature','RectangularGrooveProfile');profile.Shape=Part.Wire(Part.makePolygon(pts+[pts[0]]).Edges)
    sweep=doc.addObject('Part::Sweep','ThreadSweep');sweep.Sections=[profile];sweep.Spine=(helix,['Edge1']);sweep.Solid=True;sweep.Frenet=True
    clip=doc.addObject('Part::Cylinder','LengthClip');clip.Radius=R+1;clip.Height=length;clip.Placement=transform
    result=doc.addObject('Part::Common','RemovedThreadVolume');result.Base=sweep;result.Tool=clip
    doc.recompute()
    if result.Shape.isNull() or not result.Shape.isValid(): raise RuntimeError('Invalid helical sweep')
    for obj in (helix,profile,sweep,result):
        obj.addProperty('App::PropertyString','PolariRow','Polari');obj.PolariRow='AnchoredOffset:'+data['row']['name']
        obj.addProperty('App::PropertyString','PolariAnchor','Polari');obj.PolariAnchor=data['row']['anchor_ref']
    # Geometry measurements: section the swept solid, sample its boundary radii.
    section=result.Shape.section(Part.makePlane(2*(R+1),2*(R+1),App.Vector(-R-1,-R-1,0)))
    radii=[math.hypot(p.x,p.y) for e in section.Edges for p in e.discretize(100)]
    if not radii: raise RuntimeError('Empty thread cross-section')
    minor=2*min(radii);major=2*max(radii)
    edge=helix.Shape.Edges[0]
    # One revolution measured by the next y=0 crossing with positive x.
    lo,hi=edge.FirstParameter+5.5,edge.FirstParameter+7.0
    for _ in range(60):
        mid=(lo+hi)/2
        if edge.valueAt(mid).y>0: lo=mid
        else: hi=mid
    measured_pitch=abs(edge.valueAt((lo+hi)/2).z-edge.valueAt(edge.FirstParameter).z)
    volume=result.Shape.Volume
    expected=math.pi*(R*R-r*r)*length*(2*half_width/pitch)
    comparisons=[]
    for sample in data['samples']:
        polari=abs(sample['deltaVolume'])*scale**3
        error=abs(polari-volume)/volume
        comparisons.append({'grid':sample['resolution'],'polari':polari,'freecad':volume,
                            'tolerance_relative':0.02,'relative_error':error,'verdict':'pass' if error<=.02 else 'diverges',
                            'note':sample['method'],
                            'cell_edges_mm':[(b[1]-b[0])*scale/sample['resolution'] for b in sample['bounds']],
                            'groove_axial_width_mm':2*half_width,
                            'explanation':'Whole-parent grid undersamples radial depth and axial groove width; grid changes are not monotonic convergence.'})
    cmp={'removed_volume_mm3':comparisons,
         'minor_diameter_mm':{'polari':2*r,'freecad':minor,'tolerance':0.01,'verdict':'pass' if abs(minor-2*r)<=.01 else 'diverges'},
         'major_diameter_mm':{'polari':2*R,'freecad':major,'tolerance':0.01,'verdict':'pass' if abs(major-2*R)<=.01 else 'diverges'},
         'pitch_mm':{'polari':pitch,'freecad':measured_pitch,'tolerance':0.00001,'verdict':'pass' if abs(pitch-measured_pitch)<=.00001 else 'diverges'},
         'analytic_rectangular_band_mm3':expected,'sweep_vs_analytic_relative_error':abs(volume-expected)/expected,
         'iso_profile_verdict':'not-iso-profile','iso_profile_note':data['profile_note']}
    doc.saveAs(str(out/'mathshapes-thread.FCStd'))
    Part.export([result],str(out/'mathshapes-thread.step'))
    step_path=out/'mathshapes-thread.step'
    raw_step_sha=sha(step_path)
    text,count=re.subn(r"(FILE_NAME\('Open CASCADE Shape Model',')[^']+",
                       r"\g<1>2000-01-01T00:00:00",step_path.read_text(),count=1)
    if count!=1: raise RuntimeError('Unrecognized STEP header')
    step_path.write_text(text)
    reimport=Part.Shape();reimport.read(str(step_path))
    cmp['step_reimport_delta_mm3']=abs(reimport.Volume-volume)
    (out/'COMPARE.json').write_text(json.dumps(cmp,indent=2)+'\n')
    (out/'INPUT.json').write_bytes(source.read_bytes())
    ref={'engine_version':App.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),
         'script_sha256':sha(__file__),'input_sha256':sha(source),'gui_verified':False,
         'raw_step_sha256':raw_step_sha,
         'step_normalization':'FILE_NAME timestamp only -> 2000-01-01T00:00:00; DATA entities unchanged',
         'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix in ('.FCStd','.step') or p.name in ('COMPARE.json','INPUT.json')}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n');App.closeDocument(doc.Name)

if os.environ.get('CX035_THREAD_EXPORT'): export(os.environ['CX035_THREAD_EXPORT'])
if os.environ.get('CX035_THREAD_INPUT'): build()
