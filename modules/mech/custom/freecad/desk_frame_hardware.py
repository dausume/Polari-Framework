"""@module mech.custom.freecad.desk_frame_hardware
Native catalogue angle-bracket hardware for the parametric desk frame.
The washer bore operation is an explicit prototype machining choice.
"""
import hashlib,json,sys
from pathlib import Path

def build(doc, finals):
    import FreeCAD as A
    from native_corner_hardware import bracket,tnut
    root=Path(__file__).resolve().parent.parent
    source=root/'reference/corner-hardware/CATALOGUE_INPUT.json'
    rows=json.loads(source.read_text())['variants']
    wb=Path(A.getUserAppDataDir())/'Mod/Fasteners'
    provenance=json.loads((wb/'SOURCE.json').read_text())
    assert provenance['commit']=='fddd07af422b7d3a69098b32333711c5eeae184c'
    for name,meta in provenance['files'].items():assert hashlib.sha256((wb/name).read_bytes()).hexdigest()==meta['sha256']
    sys.path.insert(0,str(wb));from FastenersCmd import FSScrewObject
    def identity(obj,variant):
        for prop,value in [('PolariRow','MechPartVariant:'+variant),('PolariVariant',variant),('PolariFeature','')]:
            obj.addProperty('App::PropertyString',prop,'Polari');setattr(obj,prop,value)
    b=rows['bracket-corner-20']['variant']['dims_json']
    n=rows['tnut-hammer-slot6-M4']['variant']['dims_json']
    g=doc.addObject('App::Part','AngleBracketTemplate')
    body=bracket(doc,g,dict(length=b['size_x'],width=b['size_z'],base_thickness=b['base_thickness'],side_thickness=b['side_thickness'],hole_offset=b['hole_offset'],hole_radius=b['hole_d']/2))
    identity(body,'bracket-corner-20');components=[body]
    for index,rotation in enumerate([A.Rotation(A.Vector(0,1,0),90),A.Rotation(A.Vector(0,1,0),-90)*A.Rotation(A.Vector(1,0,0),-90)]):
        feature=next(f for f in rows['bracket-corner-20']['features'] if f['name'].endswith(':hole:'+str(index)))
        seat=A.Vector(*feature['origin_json']);normal=-A.Vector(*feature['axis_json'])
        washer=doc.addObject('Part::FeaturePython','HardwareWasherBlank');FSScrewObject(washer,'ISO7089',None);washer.Diameter='M4';doc.recompute()
        wh=rows['iso7089-M4']['variant']['dims_json']['h'];assert abs(washer.Shape.BoundBox.ZLength-wh)<1e-7
        washer.Placement=A.Placement(seat,rotation);identity(washer,'iso7089-M4')
        tool=doc.addObject('Part::Cylinder','HardwareWasherBore');tool.Radius=2.25;tool.Height=wh;tool.Placement=washer.Placement
        finished=doc.addObject('Part::Cut','HardwareWasher');finished.Base=washer;finished.Tool=tool;finished.Refine=True
        identity(finished,'iso7089-M4');finished.addProperty('App::PropertyString','ManufacturingNote','Manufacturing');finished.ManufacturingNote='ISO7089 M4 blank; bore machined to 4.5 mm (prototype knob)';components.append(finished)
        screw=doc.addObject('Part::FeaturePython','HardwareScrew');FSScrewObject(screw,'ISO4762',None);screw.Diameter='M4';doc.recompute();screw.Length=str(rows['iso4762-M4x8']['variant']['dims_json']['L']);screw.Thread=False
        screw.Placement=A.Placement(seat+normal*wh,rotation);identity(screw,'iso4762-M4x8');components.append(screw)
        ng=doc.addObject('App::Part','HammerNutTemplate')
        nut=tnut(doc,ng,dict(length=n['length'],stem_width=n['width_top'],tab_width=n['width_bottom'],tab_height=n['thickness'],height=n['height'],diameter=n['d'],hammer=True,csg_epsilon=1/128))
        # Both selected frame profiles retain the source 2 mm outer lip.
        nut.Placement=A.Placement(seat-normal*(b['base_thickness']+2),rotation*A.Rotation(A.Vector(1,0,0),180)*A.Rotation(A.Vector(0,0,1),90))
        identity(nut,'tnut-hammer-slot6-M4');components.append(nut)
    template=doc.addObject('Part::Compound','FrameHardwareTemplate');template.Links=components;doc.recompute()
    assert len(template.Shape.Solids)==7 and template.Shape.isValid()
    links=[]
    def instance(name,origin,direction):
        local_x=A.Vector(0,0,-1);local_y=A.Vector(*direction);local_z=local_x.cross(local_y)
        obj=doc.addObject('App::Link',name);obj.setLink(template)
        obj.Placement.Rotation=A.Rotation(local_x,local_y,local_z,'ZXY')
        for key,value in zip(['x','y','z'],origin):obj.setExpression('Placement.Base.'+key,value)
        obj.addProperty('App::PropertyInteger','HardwareSetQuantity','Manufacturing');obj.HardwareSetQuantity=1
        obj.addProperty('App::PropertyString','HardwareSpecification','Manufacturing');obj.HardwareSpecification='angle20-hammerM4-cap8-washer-relieved4.5'
        links.append(obj);finals.append(obj)
    for level in ['lower','upper']:
        long_z='90' if level=='lower' else 'Parameters.LegLength-Parameters.FrameWidth'
        cross_z='100-Parameters.FrameDepth/2' if level=='lower' else 'Parameters.LegLength-Parameters.FrameDepth'
        for y in ['Parameters.FrameDepth-Parameters.FrameWidth/2','Parameters.DeskDepth-Parameters.FrameDepth+Parameters.FrameWidth/2']:
            for x,sign in [('Parameters.FrameWidth',1),('Parameters.DeskWidth-Parameters.FrameWidth',-1)]:
                instance('LongRailHardware',[x,y,long_z],(sign,0,0))
        for x in ['Parameters.FrameWidth/2','Parameters.DeskWidth-Parameters.FrameWidth/2']:
            for y,sign in [('Parameters.FrameDepth',1),('Parameters.DeskDepth-Parameters.FrameDepth',-1)]:
                instance('CrossRailHardware',[x,y,cross_z],(0,sign,0))
    doc.recompute()
    return {'links':links,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'fasteners_source_sha256':hashlib.sha256((wb/'SOURCE.json').read_bytes()).hexdigest()}
