# SPDX-License-Identifier: GPL-3.0-or-later
# Derived from pinned NopSCADlib extrusion_bracket.scad and nut.scad.
"""@module mech.custom.freecad.native_corner_hardware
Editable source-derived angle bracket and asymmetric sliding T-nut.
Source utility provenance: reference/corner-hardware/SOURCE.json.
"""
def triangle(doc,group,length,height,z):
    import FreeCAD as A
    import Part,Sketcher
    s=group.newObject('Sketcher::SketchObject','GussetProfile')
    points=[(0,0),(length,0),(0,length)]
    for i,(x,y) in enumerate(points):
        u,v=points[(i+1)%3];s.addGeometry(Part.LineSegment(A.Vector(x,y,0),A.Vector(u,v,0)),False)
        s.addConstraint(Sketcher.Constraint('Block',i))
    s.Placement.Base.z=z
    e=group.newObject('Part::Extrusion','Gusset');e.Base=s;e.DirMode='Normal';e.LengthFwd=height;e.Solid=True
    return e

def bracket(doc,group,d):
    import FreeCAD as A
    cb,w,bt,st,h,r=[d[k] for k in ['length','width','base_thickness','side_thickness','hole_offset','hole_radius']]
    def box(name,l,w,h,x,y,z):
        o=group.newObject('Part::Box',name);o.Length=l;o.Width=w;o.Height=h;o.Placement.Base=A.Vector(x,y,z);return o
    def fuse(name,items):
        o=group.newObject('Part::MultiFuse',name);o.Shapes=items;o.Refine=True;return o
    plates=[]
    for axis in ['x','y']:
        plate=box('Flange',bt if axis=='x' else cb,cb if axis=='x' else bt,w,0,0,-w/2)
        tools=[]
        for off in [-1.5,1.5]:
            c=group.newObject('Part::Cylinder','SlotEnd');c.Radius=r;c.Height=bt
            c.Placement=A.Placement(A.Vector(0,h+off,0) if axis=='x' else A.Vector(h+off,0,0),A.Rotation(A.Vector(0,0,1),A.Vector(1,0,0) if axis=='x' else A.Vector(0,1,0)));tools.append(c)
        tools.append(box('SlotMiddle',bt if axis=='x' else 3,3 if axis=='x' else bt,2*r,0 if axis=='x' else h-1.5,h-1.5 if axis=='x' else 0,-r))
        cut=group.newObject('Part::Cut','SlottedFlange');cut.Base=plate;cut.Tool=fuse('SlotTool',tools);cut.Refine=True;plates.append(cut)
    for z in [-w/2,w/2-st]:
        plates.extend([triangle(doc,group,cb,st,z),box('GussetStrip',5,cb,st,0,0,z),box('GussetStrip',cb,5,st,0,0,z)])
    final=fuse('CornerBracket',plates);doc.recompute();return final

def tnut(doc,group,d):
    import FreeCAD as A
    import Part,Sketcher
    length,width,tab,tab_height,total,diameter=[d[k] for k in ['length','stem_width','tab_width','tab_height','height','diameter']]
    stem=total-tab_height;shoulder=tab_height-(tab-width)/2
    points=[(-width/2,-stem),(width/2,-stem),(width/2,0),(tab/2,0),(tab/2,shoulder),(width/2,tab_height),(-width/2,tab_height),(-tab/2,shoulder),(-tab/2,0),(-width/2,0)]
    s=group.newObject('Sketcher::SketchObject','NutProfile')
    for i,(x,y) in enumerate(points):
        u,v=points[(i+1)%len(points)];s.addGeometry(Part.LineSegment(A.Vector(x,y,0),A.Vector(u,v,0)),False);s.addConstraint(Sketcher.Constraint('Block',i))
    s.Placement=A.Placement(A.Vector(-length/2,0,0),A.Rotation(A.Vector(1,1,1),120))
    e=group.newObject('Part::Extrusion','NutBlank');e.Base=s;e.DirMode='Normal';e.LengthFwd=length;e.Solid=True
    hole=group.newObject('Part::Cylinder','NutBore');hole.Radius=diameter/2;hole.Height=total;hole.Placement.Base.z=-stem
    cut=group.newObject('Part::Cut','SlidingNut');cut.Base=e;cut.Tool=hole;cut.Refine=True
    if d.get('hammer',False):
        # Pinned nut.scad clips opposite stem corners with fillet(1),
        # whose quarter-circle radius includes global_defs.scad's CSG eps.
        eps=d['csg_epsilon'];tools=[]
        for sign in [-1,1]:
            cornerx, cornery=sign*length/2,sign*width/2
            x=cornerx-1 if sign>0 else cornerx-eps
            y=cornery-1 if sign>0 else cornery-eps
            square=group.newObject('Part::Box','HammerCornerBox');square.Length=1+eps;square.Width=1+eps;square.Height=stem;square.Placement.Base=A.Vector(x,y,-stem)
            circle=group.newObject('Part::Cylinder','HammerCornerRound');circle.Radius=1+eps;circle.Height=stem;circle.Placement.Base=A.Vector(cornerx-sign,cornery-sign,-stem)
            tool=group.newObject('Part::Cut','HammerCornerTool');tool.Base=square;tool.Tool=circle;tools.append(tool)
        union=group.newObject('Part::MultiFuse','HammerCornerTools');union.Shapes=tools
        final=group.newObject('Part::Cut','HammerNut');final.Base=cut;final.Tool=union;final.Refine=True;cut=final
    doc.recompute();return cut
