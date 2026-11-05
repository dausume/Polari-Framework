"""@module mech.custom.freecad.gridfinity_workbench
CX-035 actual Stu142 workbench measurements, not a replacement geometry generator.
CX035_GRIDFINITY_OUT=dir [CX035_GRIDFINITY_INPUT=file] FreeCADCmd this.py.
Install the pinned workbench under FreeCAD's user Mod/Gridfinity directory first.
"""
import hashlib,json,os,platform,re,sys
from pathlib import Path
from datetime import datetime,timezone


def main():
    import FreeCAD as A
    import Part,freecad
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from native_step import regenerate,export_shapes
    root=Path(A.getUserAppDataDir())/'Mod/Gridfinity'
    source=json.loads((root/'SOURCE.json').read_text())
    if source['commit']!='6caeb02812bf3b389110c205c6fd48638353e957':raise RuntimeError('Workbench commit differs')
    for name,meta in source['files'].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=meta['sha256']:raise RuntimeError('Modified workbench file '+name)
    if str(root/'freecad') not in freecad.__path__:freecad.__path__.append(str(root/'freecad'))
    from freecad.gridfinity_workbench import features
    out=Path(os.environ['CX035_GRIDFINITY_OUT']);out.mkdir(parents=True,exist_ok=True)
    inp=Path(os.environ.get('CX035_GRIDFINITY_INPUT',str(Path(__file__).parent.parent/'reference/gridfinity/INPUT.json')))
    input_data=json.loads(inp.read_text());gf=input_data['constants'];(out/'INPUT.json').write_bytes(inp.read_bytes());(out/'SOURCE.json').write_bytes((root/'SOURCE.json').read_bytes())
    doc=A.newDocument('GridfinityWorkbench');objects=[];records={}
    props=['xGridSize','yGridSize','xGridUnits','yGridUnits','xTotalWidth','yTotalWidth','HeightUnits','HeightUnitValue','TotalHeight','UsableHeight','WallThickness','Clearance','BaseProfileHeight','BaseProfileBottomChamfer','BaseProfileVerticalSection','BaseProfileTopChamfer','BinOuterRadius','BinVerticalRadius','BinBottomRadius','MagnetHoles','MagnetHoleDiameter','MagnetHoleDepth','ScrewHoles','ScrewHoleDiameter','ScrewHoleDepth','StackingLip','StackingLipTopChamfer','StackingLipVerticalSection','StackingLipBottomChamfer','StackingLipTopLedge','BaseThickness','MagnetBase','MagnetBaseHole','version']
    def value(v):
        if isinstance(v,(str,bool,int,float)):return v
        if hasattr(v,'Value'):return v.Value
        return str(v)
    def record(o):
        doc.recompute();s=o.Shape;b=s.BoundBox
        if s.isNull() or not s.isValid() or len(s.Solids)!=1:raise RuntimeError('Invalid workbench solid '+o.Name)
        return {'properties':{p:value(getattr(o,p)) for p in props if p in o.PropertiesList},'bbox_mm':[b.XLength,b.YLength,b.ZLength],'z_range_mm':[b.ZMin,b.ZMax],'volume_mm3':s.Volume,'solid_count':len(s.Solids),'valid':s.isValid()}
    for x,y,h in [(1,1,3),(2,2,6),(3,2,6)]:
        o=doc.addObject('Part::FeaturePython',f'Bin{x}x{y}x{h}');features.SimpleStorageBin(o);o.xGridUnits=x;o.yGridUnits=y;o.HeightUnits=h
        records[o.Name]=record(o);objects.append(o)
    for x,y in [(2,2),(3,2)]:
        o=doc.addObject('Part::FeaturePython',f'Plate{x}x{y}');features.Baseplate(o);o.xGridUnits=x;o.yGridUnits=y
        records[o.Name]=record(o);objects.append(o)
    o=doc.addObject('Part::FeaturePython','MagnetPlate2x2');features.MagnetBaseplate(o);o.xGridUnits=2;o.yGridUnits=2;records[o.Name]=record(o);objects.append(o)
    # Same workbench topology, with explicit catalogue knobs, distinguishes parameter differences from missing features.
    fixture=json.loads((Path(__file__).parent.parent/'reference/mfx-2/INPUT.json').read_text())
    screw_depths={f['dims_json']['depth'] for f in fixture['variants']['gridfinity-bin-2x2x6']['features'] if f['kind']=='counterbore'}
    if len(screw_depths)!=1:raise RuntimeError('Catalogue screw depths differ')
    o=doc.addObject('Part::FeaturePython','CatalogueBin2x2x6');features.SimpleStorageBin(o);o.WallThickness=gf['wall'];o.MagnetHoleDiameter=gf['magnet_d'];o.MagnetHoleDepth=gf['magnet_hole_depth'];o.ScrewHoles=True;o.ScrewHoleDiameter=gf['screw_d'];o.ScrewHoleDepth=screw_depths.pop()
    records[o.Name]=record(o);objects.append(o)
    o.StackingLip=False;without_lip=record(o)
    o.StackingLip=True;assert abs(record(o)['volume_mm3']-records[o.Name]['volume_mm3'])<1e-7
    rows=[]
    def compare(name,polari,wb,note=''):
        err=abs(polari-wb);rows.append({'field':name,'polari':polari,'workbench':wb,'abs_error':err,'tolerance':1e-7,'verdict':'match' if err<=1e-7 else 'different','note':note})
    bp=records['Bin2x2x6']['properties'];pp=records['Plate2x2']['properties']
    compare('lip_height',gf['lip_h'],sum(bp[n] for n in ['StackingLipBottomChamfer','StackingLipVerticalSection','StackingLipTopChamfer']),
            'Catalogue polygon rises 4.4 mm; WB top ledge reduces its top chamfer and total rise to 4.0 mm.')
    for key,p in [('grid','xGridSize'),('height_unit','HeightUnitValue'),('base_profile_h','BaseProfileHeight'),('base_top_radius','BinOuterRadius'),('wall','WallThickness'),('magnet_d','MagnetHoleDiameter'),('magnet_hole_depth','MagnetHoleDepth'),('screw_d','ScrewHoleDiameter')]:compare(key,gf[key],bp[p])
    compare('base_top',gf['base_top'],records['Bin1x1x3']['bbox_mm'][0])
    for key,wb in zip(['bottom_chamfer','vertical_section','top_chamfer'],[bp['BaseProfileBottomChamfer'],bp['BaseProfileVerticalSection'],bp['BaseProfileTopChamfer']]):
        steps=gf['base_profile_steps'];steps=json.loads(steps) if isinstance(steps,str) else steps;compare('bin_profile_'+key,steps[['bottom_chamfer','vertical_section','top_chamfer'].index(key)],wb)
    compare('plain_plate_thickness',gf['base_profile_h'],records['Plate2x2']['bbox_mm'][2],'Workbench has a distinct mating pocket profile, not the bin base profile.')
    for x,y,h in [(1,1,3),(2,2,6),(3,2,6)]:
        rec=records[f'Bin{x}x{y}x{h}'];compare(f'bin_{x}x{y}x{h}_width',x*gf['grid']-gf['base_gap'],rec['bbox_mm'][0]);compare(f'bin_{x}x{y}x{h}_depth',y*gf['grid']-gf['base_gap'],rec['bbox_mm'][1]);compare(f'bin_{x}x{y}x{h}_height',h*gf['height_unit'],rec['bbox_mm'][2],'Workbench TotalHeight excludes the lip projecting above z=0; bounding box includes it.')
    for x,y in [(2,2),(3,2)]:
        rec=records[f'Plate{x}x{y}'];compare(f'plate_{x}x{y}_width',x*gf['grid'],rec['bbox_mm'][0]);compare(f'plate_{x}x{y}_depth',y*gf['grid'],rec['bbox_mm'][1])
    mfx=json.loads((Path(__file__).parent.parent/'reference/mfx-2/COMPARE.json').read_text());native=mfx['geometry']['bin'];wb=records['CatalogueBin2x2x6']
    volume_error=abs(native['volume_mm3']-wb['volume_mm3'])/wb['volume_mm3']
    report={'engine':'Stu142 Gridfinity Workbench','version':bp['version'],'records':records,'constant_comparisons':rows,
        'catalogue_knob_bin_vs_mfx2':{'polari_parameter_model':native,'workbench':wb,'relative_volume_error':volume_error,'tolerance':0.01,'verdict':'match' if volume_error<=0.01 else 'different','note':'Volume-only gate. Native sharp catalogue lip rises 4.4 mm; WB lip rises 4.0 mm. Finishing fillets/profile differences remain; a volume match does not establish complete shape equivalence.'},
        'lip_isolation':{'workbench_without_lip':without_lip,'workbench_lip_added_volume_mm3':wb['volume_mm3']-without_lip['volume_mm3'],
                         'native_without_lip_volume_mm3':mfx['bin_without_lip_volume_mm3'],'native_lip_added_volume_mm3':mfx['lip_added_volume_mm3'],
                         'without_lip_relative_volume_error':abs(mfx['bin_without_lip_volume_mm3']-without_lip['volume_mm3'])/without_lip['volume_mm3']},
        'baseplate_3x2':{'basis':'derived','dimensions_mm':records['Plate3x2']['bbox_mm'],'generator':'Baseplate; plain skeleton, no magnet sockets'},
        'lid':{'verdict':'no-workbench-generator','evidence':'features.py exports no lid class; commands.py has no lid command; source hashes in SOURCE.json','catalogue_status':'hand-derived design still unverified'},
        'magnet_depth_note':'Catalogue magnet_h=2 is magnet thickness; magnet_hole_depth=2.4 is the socket depth. Handoff shorthand 2 must not be substituted for the pocket depth.',
        'corrections_applied':[],'gui_verified':False}
    for obj in objects:
        for key,v in [('PolariRow','reference:gridfinity:'+obj.Name),('PolariVariant',''),('PolariFeature','')]:obj.addProperty('App::PropertyString',key,'Polari');setattr(obj,key,v)
    regenerate(doc);doc.saveAs(str(out/'gridfinity.FCStd'))
    step=out/'gridfinity.step'
    step_export=export_shapes([(o.PolariRow,o.Shape) for o in objects],step)
    part_dir=Path(os.environ.get('CX035_GRIDFINITY_PART_STEPS',str(out/'part-steps')));part_dir.mkdir(parents=True,exist_ok=True)
    part_exports={}
    for obj in objects:
        if obj.Name not in ['Bin1x1x3','Bin2x2x6','Bin3x2x6','Plate2x2','Plate3x2']:continue
        path=part_dir/(obj.Name+'.step')
        part_exports[obj.Name]=dict(path=str(path),export=export_shapes([(obj.PolariRow,obj.Shape)],path))
    shape=Part.Shape();shape.read(str(step));report['step_reimport']={'valid':shape.isValid(),'solids':len(shape.Solids),'volume_mm3':shape.Volume,'sum_parts_mm3':sum(r['volume_mm3'] for r in records.values())}
    A.closeDocument(doc.Name);doc=A.openDocument(str(out/'gridfinity.FCStd'));doc.recompute();report['restored_volumes_match']=all(abs(doc.getObject(n).Shape.Volume-r['volume_mm3'])<1e-7 for n,r in records.items());assert report['restored_volumes_match'];A.closeDocument(doc.Name)
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    ref={'engine_version':A.Version(),'date':datetime.now(timezone.utc).isoformat(),'machine':platform.node(),'workbench_commit':source['commit'],'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'mfx2_compare_sha256':hashlib.sha256((Path(__file__).parent.parent/'reference/mfx-2/COMPARE.json').read_bytes()).hexdigest(),'gui_verified':False,'step_normalization':'none','step_export':step_export,'part_step_exports':part_exports,'step_helper_sha256':hashlib.sha256(Path(__file__).with_name('native_step.py').read_bytes()).hexdigest(),'files':{p.name:{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in out.iterdir() if p.name in ['INPUT.json','SOURCE.json','COMPARE.json','gridfinity.FCStd','gridfinity.step']}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n');print('GRIDFINITY_COMPLETE',json.dumps({'rows':rows,'volume_error':volume_error}))

if os.environ.get('CX035_GRIDFINITY_OUT'):main()
