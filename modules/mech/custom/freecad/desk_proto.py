"""@module mech.custom.freecad.desk_proto
CX-035 editable desk prototype; native Part/Sketch features and bundled Draft arrays.
CX035_FIXTURE_INPUT=fixture_rows.json CX035_DESK_OUT=dir FreeCADCmd this.py.
This is an envelope/layout prototype, not an accepted fabrication design.
"""
import csv, hashlib, json, os, platform, re, sys, math
from pathlib import Path
from datetime import datetime,timezone


def export_step(doc, path):
    """Export actual manufacturing solids with stable object/solid identities."""
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from native_step import regenerate,export_shapes
    import FreeCAD as A
    rotations=[]
    for obj in doc.Objects:
        if not hasattr(obj,'GeneratorRotationQuaternion'):continue
        q=json.loads(obj.GeneratorRotationQuaternion)
        if not isinstance(q,list) or len(q)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in q) or abs(sum(v*v for v in q)-1)>1e-12:
            raise ValueError('Invalid generated rotation parameters: '+obj.Name)
        rotations.append((obj,q))
    for obj,q in rotations:obj.Placement.Rotation=A.Rotation(*q)
    regenerate(doc)
    items=[]
    for obj in sorted(doc.Objects,key=lambda o:o.Name):
        if not getattr(obj,'ManufacturingFinal',False):continue
        if obj.Shape.isNull() or not obj.Shape.isValid():raise ValueError('Invalid final shape: '+obj.Name)
        for index,solid in enumerate(obj.Shape.Solids):
            identity=getattr(obj,'PolariRow','reference:desk')+'|'+obj.Name+'|solid-'+str(index)
            items.append((identity,solid))
    return export_shapes(items,path)


def export_lists(doc, out):
    """Recompute and export current model values; call again after spreadsheet edits."""
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from desk_validation import INPUT_NAMES,validate
    doc.Parameters.recompute()
    validation=validate({name:float(getattr(doc.Parameters,name)) for name in INPUT_NAMES})
    if validation['issues']:raise ValueError('Desk parameters refused: '+json.dumps(validation['issues']))
    doc.recompute(); out=Path(out)
    for obj in doc.Objects:
        if 'ManufacturingFinal' in obj.PropertiesList and obj.ManufacturingFinal:
            if obj.Shape.isNull() or not obj.Shape.isValid():raise ValueError('Invalid manufacturing shape: '+obj.Name)
            if 'PrintQuantity' in obj.PropertiesList:
                quantity=int(obj.PrintQuantity)
                if quantity<0 or (quantity>0 and quantity!=len(obj.Shape.Solids)):raise ValueError('Print quantity differs from modeled solids: '+obj.Name)
    hardware_sets=[o for o in doc.Objects if 'HardwareSetQuantity' in o.PropertiesList]
    for o in hardware_sets:
        if int(o.HardwareSetQuantity)!=1 or len(o.Shape.Solids)!=7:
            raise ValueError('Hardware set quantity differs from modeled solids: '+o.Name)
    # Panel blanks reproduce the current solid envelopes. No kerf/joinery allowance.
    def dims(obj):return [float(obj.Length),float(obj.Width),float(obj.Height)]
    top=dims(doc.Desktop);side=dims(doc.CassetteSide)
    panels=[['Desktop','birch plywood' if int(doc.Parameters.TopMaterial)==0 else 'MDF',*top,1,'rectangular blank; mounting unresolved'],
            ['Cassette sides','birch plywood (prototype choice)',side[1],side[2],side[0],2,'envelope blank; joints unresolved']]
    shell_panel_volume=0.0
    if int(doc.Parameters.BoxMaterial)==1:
        width,depth,height=dims(doc.DrawerOuter);wall=float(doc.Parameters.BoxWall);rows=int(doc.Parameters.CassetteRows)
        drawer_panels=[['Drawer bottoms','plywood',width,depth,wall,rows,'full footprint; butt-joint layout'],
                       ['Drawer sides','plywood',depth,height-wall,wall,2*rows,'above bottom; butt-joint layout'],
                       ['Drawer ends','plywood',width-2*wall,height-wall,wall,2*rows,'between sides; butt-joint layout']]
        shell_panel_volume=sum(p[2]*p[3]*p[4]*p[5] for p in drawer_panels)
        modeled_volume=doc.DrawerShell.Shape.Volume*rows
        if abs(shell_panel_volume-modeled_volume)>1e-6:raise ValueError('Panel blanks differ from modeled drawer-shell volume')
        panels.extend(drawer_panels)
    out.mkdir(parents=True,exist_ok=True)
    cut=[];prints=[]
    for o in doc.Objects:
        if 'CutLength' in o.PropertiesList:
            quantity=int(o.CutQuantity) if 'CutQuantity' in o.PropertiesList else 1
            if quantity<0:raise ValueError('Negative cut quantity: '+o.Name)
            if quantity and 'CutQuantity' in o.PropertiesList:
                if quantity!=len(o.Shape.Solids):raise ValueError('Cut quantity differs from modeled solids: '+o.Name)
                if abs(o.Base.Shape.BoundBox.YLength-float(o.CutLength))>1e-7:raise ValueError('Runner cut length differs from geometry: '+o.Name)
            if quantity:cut.append([o.Label,o.Profile,float(o.CutLength),quantity])
        if 'PrintQuantity' in o.PropertiesList:
            if int(o.PrintQuantity)<0:raise ValueError('Negative print quantity: '+o.Name)
            if int(o.PrintQuantity)>0 and int(o.PrintQuantity)!=len(o.Shape.Solids):raise ValueError('Print quantity differs from modeled solids: '+o.Name)
            # Each row describes one repeated solid in model axes, not the
            # bounding box of an array spanning several cassette rows.
            solids=o.Shape.Solids
            if not solids:raise ValueError('Print geometry has no solid: '+o.Name)
            measures=[]
            for solid in solids:
                bb=solid.BoundBox
                measures.append([bb.XLength,bb.YLength,bb.ZLength,solid.Volume])
            first=measures[0]
            if any(abs(a-b)>1e-6 for row in measures[1:] for a,b in zip(first,row)):
                raise ValueError('Print row contains unequal solid dimensions/volumes: '+o.Name)
            # Report measured dimensions/volume at 1e-6 mm / mm3 precision;
            # do not serialize sub-tolerance recomputation noise as a new part.
            prints.append([o.Label,o.PrintMaterial,int(o.PrintQuantity),o.Name,*[round(v,6) for v in first]])
    for name,header,rows in [('CUT_LIST.csv',['part','profile','length_mm','quantity'],cut),('PRINT_LIST.csv',['part','material','quantity','source_object','size_x_mm','size_y_mm','size_z_mm','solid_volume_mm3'],prints)]:
        with (out/name).open('w',newline='') as f:w=csv.writer(f);w.writerow(header);w.writerows(rows)
    with (out/'PANEL_LIST.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['part','material','length_mm','width_mm','thickness_mm','quantity','basis']);w.writerows(panels)
    sets=sum(int(o.HardwareSetQuantity) for o in doc.Objects if 'HardwareSetQuantity' in o.PropertiesList)
    hardware=[['bracket-corner-20',sets,'source gusseted angle bracket'],['tnut-hammer-slot6-M4',2*sets,'nominal threaded native geometry'],['iso4762-M4x8',2*sets,'ISO4762 M4x8'],['iso7089-M4',2*sets,'ISO7089 M4 blank; machine bore to 4.5 mm (prototype knob)']]
    with (out/'HARDWARE_LIST.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['variant','quantity','operation_or_basis']);w.writerows(hardware)
    return {'hardware':hardware,'cut_total_mm':sum(r[2]*r[3] for r in cut),'cut_parts':sum(r[3] for r in cut),'prints':prints,'panels':panels,'drawer_panel_volume_mm3':shell_panel_volume,'parameter_validation':validation}


def main():
    import FreeCAD as A
    import Part,freecad
    wb_root=Path(A.getUserAppDataDir())/'Mod/Gridfinity'
    wb_source=json.loads((wb_root/'SOURCE.json').read_text())
    assert wb_source['commit']=='6caeb02812bf3b389110c205c6fd48638353e957'
    for name,meta in wb_source['files'].items():assert hashlib.sha256((wb_root/name).read_bytes()).hexdigest()==meta['sha256'],name
    if str(wb_root/'freecad') not in freecad.__path__:freecad.__path__.append(str(wb_root/'freecad'))
    from freecad.gridfinity_workbench.features import SimpleStorageBin
    from draftmake.make_orthoarray import _make_ortho_array
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from native_profiles import rounded_rectangle
    from native_extrusions import build
    from native_runner import build as build_runner
    src=Path(os.environ['CX035_FIXTURE_INPUT']); data=json.loads(src.read_text())
    dims_by_family={0:data['fixtures'][0]['variants']['extrusion-2020-L300']['variant']['dims_json'],1:next(f for f in data['fixtures'] if f['assembly']['name']=='mfx-3-drawer-cassette')['variants']['extrusion-2040-L300']['variant']['dims_json']}
    bin_rows=next(f for f in data['fixtures'] if f['assembly']['name']=='mfx-2')['variants']['gridfinity-bin-2x2x6']
    bin_dims=bin_rows['variant']['dims_json']
    magnet=next(f['dims_json'] for f in bin_rows['features'] if f['kind']=='magnet')
    screw=next(f['dims_json'] for f in bin_rows['features'] if f['kind']=='counterbore')
    out=Path(os.environ['CX035_DESK_OUT']);out.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('DeskPrototype');sheet=doc.addObject('Spreadsheet::Sheet','Parameters')
    defaults={'DeskWidth':1200,'DeskDepth':600,'DeskHeight':750,'GridX':2,'GridY':3,'CassetteRows':3,'HeightUnits':6,
              'FrameFamily':0,'SlideFamily':0,'TopMaterial':0,'BoxMaterial':0,'TopThickness':18,'Pitch':42,'PlateHeight':4.75,
              'RowClearance':20,'SlideLength':300,'BearingWidth':12.7,'SlideHeight':45,
              'RunnerRailWidth':20,'RunnerClearance':.5,'RunnerHeadWidth':8,'RunnerHeadThickness':1,'RunnerShoeWidth':14,'RunnerShoeThickness':2.5,
              'BinWall':bin_dims['wall'],'MagnetDiameter':magnet['d'],'MagnetDepth':magnet['depth'],'ScrewDiameter':screw['d'],'ScrewDepth':screw['depth'],
              'RunningClearance':0.5,'CassetteMargin':10,'FrontThickness':3,'BaseClearance':0.25}
    for i,(key,v) in enumerate(defaults.items(),1):sheet.set('A'+str(i),key);sheet.set('B'+str(i),str(v));sheet.setAlias('B'+str(i),key)
    formulas={'BoxWall':'BoxMaterial == 0 ? 3 : 6','SlideWidth':'SlideFamily == 0 ? BearingWidth : RunnerWidth',
              'RunnerWidth':'RunnerRailWidth + RunnerClearance + RunnerShoeThickness','RunnerHeight':'RunnerRailWidth',
              'ActualSlideHeight':'SlideFamily == 0 ? SlideHeight : RunnerHeight','DrawerHeight':'HeightUnits * 7 + PlateHeight + BoxWall',
              'RowPitch':'DrawerHeight + RowClearance','DrawerWidth':'Pitch * GridX + 2 * BoxWall + 2 * RunningClearance',
              'DrawerDepth':'Pitch * GridY + 2 * BoxWall + 2 * RunningClearance','CassetteWidth':'DrawerWidth + 2 * SlideWidth + 2 * CassetteMargin',
              'CassetteHeight':'RowPitch * CassetteRows','FrameWidth':'20','FrameDepth':'FrameFamily == 0 ? 20 : 40','LegLength':'DeskHeight - TopThickness','LongLength':'DeskWidth - 2*FrameWidth','CrossLength':'DeskDepth - 2*FrameDepth'}
    for i,(key,v) in enumerate(formulas.items(),len(defaults)+1):sheet.set('A'+str(i),key);sheet.set('B'+str(i),'='+v);sheet.setAlias('B'+str(i),key)
    doc.recompute()
    def expr(o,key,v):o.setExpression(key,str(v));return o
    def box(name,l,w,h,x='0',y='0',z='0'):
        o=doc.addObject('Part::Box',name)
        for key,v in [('Length',l),('Width',w),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:expr(o,key,v)
        return o
    def cut(name,a,b):o=doc.addObject('Part::Cut',name);o.Base=a;o.Tool=b;o.Refine=True;return o
    def arr(name,base,nx='1',ny='1',nz='1',dx='0',dy='0',dz='0'):
        o=_make_ortho_array(base,n_x=1,n_y=1,n_z=1,use_link=False);o.Label=name
        for key,v in [('NumberX',nx),('NumberY',ny),('NumberZ',nz),('IntervalX.x',dx),('IntervalY.y',dy),('IntervalZ.z',dz)]:expr(o,key,v)
        return o
    def print_item(o,quantity,material='PLA'):
        o.addProperty('App::PropertyInteger','PrintQuantity','Manufacturing');expr(o,'PrintQuantity',quantity)
        o.addProperty('App::PropertyString','PrintMaterial','Manufacturing');o.PrintMaterial=material
    finals=[];profiles=[];profile_templates={}
    def beam(name,length,pos,rotation):
        # Three cut lengths, each with both catalogue cross sections. Links select
        # the actual native solid; hidden templates never enter exported lists.
        if length not in profile_templates:
            options=[]
            for family,dims in dims_by_family.items():
                g=doc.addObject('App::Part','ProfileTemplate');p={k:str(dims[k]) for k in ['W','H','sq','cw','cwi','t','st','f','d1']};p['L']=length
                options.append(build(doc,g,p,cells=int(dims['cells_y'])))
            profile_templates[length]=options
        a,b=profile_templates[length];link=doc.addObject('App::Link',name);link.setLink(a)
        expr(link,'LinkedObject',f'Parameters.FrameFamily == 0 ? {a.Name}._self : {b.Name}._self')
        for key,v in zip(['x','y','z'],pos):expr(link,'Placement.Base.'+key,v)
        link.Placement.Rotation=rotation;link.addProperty('App::PropertyLength','CutLength','Manufacturing');expr(link,'CutLength',length)
        link.addProperty('App::PropertyString','Profile','Manufacturing');expr(link,'Profile','Parameters.FrameFamily == 0 ? <<extrusion-2020>> : <<extrusion-2040>>')
        profiles.append(link);finals.append(link)
    identity=A.Rotation();along_x=A.Rotation(A.Vector(0,0,1),A.Vector(1,0,0));along_y=A.Rotation(A.Vector(0,0,1),A.Vector(0,1,0))
    for x in ['Parameters.FrameWidth/2','Parameters.DeskWidth-Parameters.FrameWidth/2']:
        for y in ['Parameters.FrameDepth/2','Parameters.DeskDepth-Parameters.FrameDepth/2']:beam('Leg','Parameters.LegLength',[x,y,'0'],identity)
    for level in ['lower','upper']:
        long_z='100' if level=='lower' else 'Parameters.LegLength-Parameters.FrameWidth/2'
        cross_z='100' if level=='lower' else 'Parameters.LegLength-Parameters.FrameDepth/2'
        for y in ['Parameters.FrameDepth/2','Parameters.DeskDepth-Parameters.FrameDepth/2']:beam('LongRail','Parameters.LongLength',['Parameters.FrameWidth',y,long_z],along_x)
        for x in ['Parameters.FrameWidth/2','Parameters.DeskWidth-Parameters.FrameWidth/2']:beam('CrossRail','Parameters.CrossLength',[x,'Parameters.FrameDepth',cross_z],along_y)
    from desk_frame_hardware import build as build_frame_hardware
    hardware=build_frame_hardware(doc,finals)
    top=box('Desktop','Parameters.DeskWidth','Parameters.DeskDepth','Parameters.TopThickness','0','0','Parameters.LegLength');finals.append(top)
    # Drawer grows from front-left frame clearance; arrays create any number of rows.
    x='40+Parameters.SlideWidth';y='40';z='120'
    outer=box('DrawerOuter','Parameters.DrawerWidth','Parameters.DrawerDepth','Parameters.DrawerHeight',x,y,z)
    inner=box('DrawerVoid','Parameters.DrawerWidth-2*Parameters.BoxWall','Parameters.DrawerDepth-2*Parameters.BoxWall','Parameters.DrawerHeight',f'{x}+Parameters.BoxWall',f'{y}+Parameters.BoxWall',f'{z}+Parameters.BoxWall')
    shell=cut('DrawerShell',outer,inner);shells=arr('Drawer shells',shell,nz='Parameters.CassetteRows',dz='Parameters.RowPitch');finals.append(shells)
    print_item(shells,'Parameters.BoxMaterial == 0 ? Parameters.CassetteRows : 0')
    front=box('Front','Parameters.DrawerWidth+2*Parameters.SlideWidth','Parameters.FrontThickness','Parameters.DrawerHeight','40','40-Parameters.FrontThickness',z)
    fronts=arr('Drawer fronts',front,nz='Parameters.CassetteRows',dz='Parameters.RowPitch');finals.append(fronts);print_item(fronts,'Parameters.CassetteRows')
    slide=box('SlideEnvelope','Parameters.BearingWidth','Parameters.SlideLength','Parameters.SlideHeight','40','40',f'{z}+Parameters.BoxWall')
    slides=arr('Bearing slide envelopes',slide,nx='2',nz='Parameters.CassetteRows',dx='Parameters.DrawerWidth+Parameters.SlideWidth',dz='Parameters.RowPitch')
    # Actual native rail/rider pairs. Hidden templates feed oriented links; a
    # single final link selects the bearing array or the complete runner set.
    rail_group=doc.addObject('App::Part','RunnerRailTemplate')
    rp={k:str(dims_by_family[0][k]) for k in ['W','H','sq','cw','cwi','t','st','f','d1']};rp['L']='Parameters.SlideLength'
    rail_template=build(doc,rail_group,rp)
    rider_group=doc.addObject('App::Part','RunnerTemplate')
    pp={'W':'Parameters.RunnerRailWidth','cw':str(dims_by_family[0]['cw']),'t':str(dims_by_family[0]['t']),'L':'Parameters.DrawerDepth',
        'clearance':'Parameters.RunnerClearance','head_width':'Parameters.RunnerHeadWidth','head_thickness':'Parameters.RunnerHeadThickness',
        'shoe_width':'Parameters.RunnerShoeWidth','shoe_thickness':'Parameters.RunnerShoeThickness'}
    rider_template=build_runner(doc,rider_group,pp)
    runner_components=[];runner_rails=[];runner_riders=[]
    left_rotation=A.Rotation(A.Vector(1,1,1),-120)
    for side,rail_x,rotation in [('left','40+Parameters.RunnerRailWidth/2',left_rotation),
                                ('right','40+2*Parameters.SlideWidth+Parameters.DrawerWidth-Parameters.RunnerRailWidth/2',A.Rotation(A.Vector(0,1,0),180)*left_rotation)]:
        links=[]
        for label,template in [('Rail',rail_template),('Rider',rider_template)]:
            link=doc.addObject('App::Link','Runner'+label+side.title());link.setLink(template);link.Placement.Rotation=rotation
            for axis,value in [('x',rail_x),('y','40'),('z',f'{z}+Parameters.BoxWall+Parameters.RunnerRailWidth/2')]:expr(link,'Placement.Base.'+axis,value)
            array=arr('Runner '+label.lower()+' '+side,link,nz='Parameters.CassetteRows',dz='Parameters.RowPitch')
            runner_components.append(array);links.append(link)
            if label=='Rail':
                array.addProperty('App::PropertyLength','CutLength','Manufacturing');expr(array,'CutLength','Parameters.SlideLength')
                array.addProperty('App::PropertyInteger','CutQuantity','Manufacturing');expr(array,'CutQuantity','Parameters.SlideFamily == 1 ? Parameters.CassetteRows : 0')
                array.addProperty('App::PropertyString','Profile','Manufacturing');array.Profile='extrusion-2020'
                runner_rails.append(array)
            else:
                print_item(array,'Parameters.SlideFamily == 1 ? Parameters.CassetteRows : 0','UHMWPE; process unresolved');runner_riders.append(array)
        # A pair at row zero is retained for geometric checks below.
        if side=='left':left_rail,left_rider=links
        else:right_rail,right_rider=links
    runner_set=doc.addObject('Part::Compound','RunnerSet');runner_set.Links=runner_components
    selected_slides=doc.addObject('App::Link','SelectedSlides');selected_slides.setLink(slides)
    expr(selected_slides,'LinkedObject',f'Parameters.SlideFamily == 0 ? {slides.Name}._self : {runner_set.Name}._self');finals.append(selected_slides)
    # Explicit side-panel cassette envelopes. Mounting hardware remains unresolved.
    panel=box('CassetteSide','Parameters.CassetteMargin','Parameters.SlideLength','Parameters.CassetteHeight','40-Parameters.CassetteMargin','40','120')
    panels=arr('Cassette side panels',panel,nx='2',dx='Parameters.CassetteMargin+Parameters.DrawerWidth+2*Parameters.SlideWidth');finals.append(panels)
    # Skeleton baseplate with native four-section pockets and a spreadsheet-sized Draft array.
    group=doc.addObject('App::DocumentObjectGroup','PlateFeatures')
    px=f'{x}+Parameters.BoxWall+Parameters.RunningClearance';py=f'{y}+Parameters.BoxWall+Parameters.RunningClearance';pz=f'{z}+Parameters.BoxWall'
    blank=box('PlateBlank','Parameters.Pitch*Parameters.GridX','Parameters.Pitch*Parameters.GridY','Parameters.PlateHeight',px,py,pz)
    sections=[]
    for inset,level in [('2.95','0'),('2.15','0.8'),('2.15','2.6'),('0','Parameters.PlateHeight')]:
        sections.append(rounded_rectangle(doc,group,'PocketSection',f'41.5-2*{inset}+2*Parameters.BaseClearance',f'41.5-2*{inset}+2*Parameters.BaseClearance',f'3.75-{inset}+Parameters.BaseClearance',f'{pz}+{level}',f'{px}+21',f'{py}+21'))
    loft=group.newObject('Part::Loft','Pocket');loft.Sections=sections;loft.Ruled=True;loft.Solid=True
    pockets=arr('Grid pockets',loft,nx='Parameters.GridX',ny='Parameters.GridY',dx='Parameters.Pitch',dy='Parameters.Pitch')
    plate=cut('Baseplate',blank,pockets);plates=arr('Baseplates',plate,nz='Parameters.CassetteRows',dz='Parameters.RowPitch');finals.append(plates);print_item(plates,'Parameters.CassetteRows')
    # One actual WB 1x1 bin, arrayed across the grid and cassette rows.
    # WB bin bottom is at -HeightUnits*7; placement makes it rest on the drawer floor.
    bin_part=doc.addObject('Part::FeaturePython','GridfinityBin');SimpleStorageBin(bin_part)
    bin_part.xGridUnits=1;bin_part.yGridUnits=1;bin_part.ScrewHoles=True
    for prop,e in [('HeightUnits','Parameters.HeightUnits'),('WallThickness','Parameters.BinWall'),('MagnetHoleDiameter','Parameters.MagnetDiameter'),('MagnetHoleDepth','Parameters.MagnetDepth'),('ScrewHoleDiameter','Parameters.ScrewDiameter'),('ScrewHoleDepth','Parameters.ScrewDepth'),('Placement.Base.x',px),('Placement.Base.y',py),('Placement.Base.z',f'{pz}+Parameters.HeightUnits*7')]:expr(bin_part,prop,e)
    bins=arr('Gridfinity bins 1x1',bin_part,nx='Parameters.GridX',ny='Parameters.GridY',nz='Parameters.CassetteRows',dx='Parameters.Pitch',dy='Parameters.Pitch',dz='Parameters.RowPitch');finals.append(bins)
    print_item(bins,'Parameters.GridX*Parameters.GridY*Parameters.CassetteRows')
    plates.addProperty('App::PropertyInteger','BinDemand','Manufacturing');expr(plates,'BinDemand','Parameters.GridX*Parameters.GridY*Parameters.CassetteRows')
    doc.recompute()
    for o in doc.Objects:
        for key,val in [('PolariRow','proposed:MechSystemDefinition:desk-proto'),('PolariVariant',''),('PolariFeature','')]:
            if key not in o.PropertiesList:o.addProperty('App::PropertyString',key,'Polari');setattr(o,key,val)
        if o.ViewObject:o.ViewObject.Visibility=False
    bin_part.PolariRow='MechPartFamily:gridfinity-bin'
    bins.PolariRow='MechPartFamily:gridfinity-bin'
    for o in finals:
        o.addProperty('App::PropertyBool','ManufacturingFinal','Manufacturing');o.ManufacturingFinal=True
        if o.ViewObject:o.ViewObject.Visibility=True
    for link in profiles:link.PolariRow='MechPartFamily:extrusion';expr(link,'PolariVariant','Parameters.FrameFamily == 0 ? <<extrusion-2020-parametric>> : <<extrusion-2040-parametric>>')
    for obj in runner_rails+[rail_template,left_rail,right_rail]:obj.PolariRow='MechPartFamily:extrusion';obj.PolariVariant='extrusion-2020-parametric'
    for obj in runner_riders+[rider_template,left_rider,right_rider]:obj.PolariRow='proposed:UHMWPE-slot-runner'
    def measure():
        doc.recompute()
        invalid=[o.Name for o in finals if o.Shape.isNull() or not o.Shape.isValid()]
        if invalid:raise RuntimeError('Invalid final shapes '+str(invalid))
        lengths=[link.LinkedObject.Shape.BoundBox.ZLength for link in profiles]
        for link in profiles:
            bound=link.LinkedObject.Shape.optimalBoundingBox()
            if abs(bound.XLength-20)>1e-7 or abs(bound.YLength-float(sheet.FrameDepth))>1e-7:raise RuntimeError('Selected frame geometry disagrees with spreadsheet')
        frame_bound=Part.makeCompound([link.Shape for link in profiles]).BoundBox
        frame_envelope=[frame_bound.XLength,frame_bound.YLength,frame_bound.ZLength]
        if any(abs(a-b)>1e-7 for a,b in zip(frame_envelope,[float(sheet.DeskWidth),float(sheet.DeskDepth),float(sheet.LegLength)])):raise RuntimeError('Selected frame does not preserve desk envelope')
        lists=export_lists(doc,out)
        runner_cut=sum(float(a.CutLength)*int(a.CutQuantity) for a in runner_rails)
        if abs(sum(lengths)+runner_cut-lists['cut_total_mm'])>1e-7:raise RuntimeError('Cut list differs from geometry')
        runner_fit=[]
        if int(sheet.SlideFamily)==1:
            for rail_link,rider_link in [(left_rail,left_rider),(right_rail,right_rider)]:
                gap=rail_link.Shape.distToShape(rider_link.Shape)[0];collision=rail_link.Shape.common(rider_link.Shape).Volume
                if collision>1e-7 or abs(gap-float(sheet.RunnerClearance))>1e-7:raise RuntimeError('Runner slot geometry disagrees with clearance')
                runner_fit.append({'gap_mm':gap,'overlap_mm3':collision})
            for rail_array in runner_rails:
                if len(rail_array.Shape.Solids)!=int(rail_array.CutQuantity):raise RuntimeError('Runner cut quantity differs from solids')
            if abs(rail_template.Shape.BoundBox.ZLength-float(sheet.SlideLength))>1e-7:raise RuntimeError('Runner cut length differs from geometry')
        demand=int(bins.PrintQuantity)
        if len(bins.Shape.Solids)!=demand:raise RuntimeError('Bin print count differs from modeled solids')
        overlap=bin_part.Shape.common(plate.Shape).Volume
        shell_overlap=bin_part.Shape.common(shell.Shape).Volume
        if overlap>1e-7 or shell_overlap>1e-7:raise RuntimeError(f'Bin interference: plate {overlap}, shell {shell_overlap}')
        gap_to_next=float(sheet.RowPitch)-bin_part.Shape.optimalBoundingBox().ZLength
        if gap_to_next<0:raise RuntimeError('Bin overlaps next cassette row')
        return dict(lists,frame_family=int(sheet.FrameFamily),frame_section_mm=[20,float(sheet.FrameDepth)],frame_profile_labels=sorted({link.Profile for link in profiles}),frame_envelope_mm=frame_envelope,profile_geometry_total_mm=sum(lengths),runner_cut_total_mm=runner_cut,runner_fit=runner_fit,selected_slide_solids=len(selected_slides.Shape.Solids),plate_solids=len(plates.Shape.Solids),plate_bbox_mm=[plate.Shape.BoundBox.XLength,plate.Shape.BoundBox.YLength],slide_width_mm=float(sheet.SlideWidth),bin_demand=demand,bin_solids=len(bins.Shape.Solids),bin_height_mm=bin_part.Shape.optimalBoundingBox().ZLength,bin_plate_overlap_mm3=overlap,bin_shell_overlap_mm3=shell_overlap,bin_gap_to_next_row_mm=gap_to_next)
    report={'default':measure(),'acceptance':'partial layout prototype; no fabrication or GUI acceptance'}
    scenarios=[('mdf',{'TopMaterial':1}),('frame2040',{'FrameFamily':1}),('width',{'DeskWidth':1400}),('grid',{'GridX':3,'GridY':2}),('runner',{'SlideFamily':1}),('runner_combined',{'SlideFamily':1,'FrameFamily':1,'GridX':3,'GridY':2,'BoxMaterial':1,'CassetteRows':2}),('runner_clearance',{'SlideFamily':1,'RunnerClearance':.25}),('rows',{'CassetteRows':2}),('plywood',{'BoxMaterial':1}),('small_grid',{'GridX':1,'GridY':2}),('short_bins',{'HeightUnits':3})]
    for name,changes in scenarios:
        for key,v in changes.items():sheet.set(sheet.getCellFromAlias(key),str(v))
        report[name]=measure()
        for key in changes:sheet.set(sheet.getCellFromAlias(key),str(defaults[key]))
        doc.recompute()
    report['restored']=measure();assert report['restored']==report['default']
    report['limitations']=['Frame has 16 angle brackets and 32 M4 stacks; strength, preload and insertion access unverified; desktop/cassette fastenings remain unresolved','Bearing slides remain envelopes; runner capture geometry modeled but fastenings, end stops, friction and UHMWPE process unresolved','Cassette side panels are envelopes without joint design','Bin/plate/shell and runner slot interference checked; other assembly fits, solver and fabrication verification remain open','Plain plate omits magnet support; bin stacking lip is modeled by pinned WB','TopMaterial changes specification only; both choices retain 18 mm','Print lists need export_lists rerun after editing; no automatic file writes from GUI']
    doc.recompute()
    from native_gui import save_document
    # The native Placement XML rounds/restores composed quaternions differently.
    # Preserve generated parameters, not rounded or rewritten output geometry.
    for obj in doc.Objects:
        if not hasattr(obj,'Placement'):continue
        obj.addProperty('App::PropertyString','GeneratorRotationQuaternion','Generator','Generated rotation parameters preserved at full precision for regeneration')
        obj.GeneratorRotationQuaternion=json.dumps(list(obj.Placement.Rotation.Q))
    step_export=export_step(doc,out/'desk-proto.step')
    gui_state=save_document(doc,out/'desk-proto.FCStd')
    (out/'COMPARE.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    reference={'step_export':step_export,'step_normalization':'none','gui_state':gui_state,'date':datetime.now(timezone.utc).isoformat(),'engine_version':A.Version(),'machine':platform.node(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'input_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'gridfinity_source_reference':'../gridfinity/SOURCE.json','gridfinity_workbench_commit':wb_source['commit'],'gridfinity_source_sha256':hashlib.sha256((wb_root/'SOURCE.json').read_bytes()).hexdigest(),'hardware_catalogue_sha256':hardware['source_sha256'],'fasteners_source_sha256':hardware['fasteners_source_sha256'],'dependencies_sha256':{n:hashlib.sha256((Path(__file__).parent/n).read_bytes()).hexdigest() for n in ['native_profiles.py','native_extrusions.py','native_runner.py','desk_validation.py','native_corner_hardware.py','desk_frame_hardware.py','native_gui.py','native_step.py']},'files':{p.name:{'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size} for p in sorted(out.iterdir()) if p.name in ['desk-proto.FCStd','desk-proto.step','CUT_LIST.csv','PRINT_LIST.csv','PANEL_LIST.csv','HARDWARE_LIST.csv','COMPARE.json']}}
    (out/'REFERENCE.json').write_text(json.dumps(reference,indent=2,sort_keys=True)+'\n');print(json.dumps(report))

if os.environ.get('CX035_DESK_OUT'):main()
