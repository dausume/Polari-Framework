# SPDX-License-Identifier: GPL-3.0-or-later
# Geometry adapted from NopSCADlib extrusion_bracket.scad and nut.scad.
# Pinned source and licence: ../upstream/nopscadlib-00ec289/.
"""@module mech.custom.freecad.native_brackets
Native inner-bracket body, source default orientation, without grub screws.
The pilot bores represent pre-tap geometry; no modelled helical thread.
"""

def build(doc, group, p):
    import FreeCAD as A
    import Part, Sketcher
    def e(o,k,v):o.setExpression(k,str(v))
    def val(s):
        v=group.evalExpression(str(s));return float(v.Value if hasattr(v,'Value') else v)
    def fuse(items):
        o=group.newObject('Part::MultiFuse','BracketUnion');o.Shapes=items;o.Refine=True;return o
    def box(l,w,h,x,y,z):
        o=group.newObject('Part::Box','Bridge')
        for k,v in zip(['Length','Width','Height','Placement.Base.x','Placement.Base.y','Placement.Base.z'],[l,w,h,x,y,z]):e(o,k,v)
        return o
    sx,sy,t,w,tab,tabz,et,oa,ob,r=[p[k] for k in ['size_x','size_y','thickness','stem_width','tab_width','tab_height','extrusion_tab','offset_a','offset_b','pilot_radius']]
    stem=f'({t})-({tabz})';th=f'({t})-2*({stem})';ch=f'({th})/4'
    legs=[];holes=[]
    for top in [False,True]:
        length=f'({sx})-10' if top else f'({sy})-4'
        # Cross-section coordinates are (local Y, local Z).
        if top:
            pts=[(f'-({w})/2',f'-({stem})'),(f'({w})/2',f'-({stem})'),(f'({w})/2','0'),
                 (f'({tab})/2-({ch})','0'),(f'({tab})/2',ch),(f'({tab})/2',f'({th})-({ch})'),
                 (f'({tab})/2-({ch})',th),(f'({w})/2',th),(f'({w})/2',tabz),
                 (f'-({w})/2',tabz),(f'-({w})/2',th),(f'-({tab})/2+({ch})',th),
                 (f'-({tab})/2',f'({th})-({ch})'),(f'-({tab})/2',ch),(f'-({tab})/2+({ch})','0'),(f'-({w})/2','0')]
        else:
            shoulder=f'({tabz})-(({tab})-({w}))/2'
            pts=[(f'-({w})/2',f'-({stem})'),(f'({w})/2',f'-({stem})'),(f'({w})/2','0'),
                 (f'({tab})/2','0'),(f'({tab})/2',shoulder),(f'({w})/2',tabz),
                 (f'-({w})/2',tabz),(f'-({tab})/2',shoulder),(f'-({tab})/2','0'),(f'-({w})/2','0')]
        sketch=group.newObject('Sketcher::SketchObject','LegSection')
        # Shift dimensional constraints away from zero; placement cancels it.
        xy=[(f'100+({a})',f'100+({b})') for a,b in pts]
        for i,(a,b) in enumerate(xy):
            c,d=xy[(i+1)%len(xy)];sketch.addGeometry(Part.LineSegment(A.Vector(val(a),val(b),0),A.Vector(val(c),val(d),0)),False)
        for i,(a,b) in enumerate(xy):
            sketch.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%len(xy),1))
            for kind,s in [('DistanceX',a),('DistanceY',b)]:
                k=sketch.addConstraint(Sketcher.Constraint(kind,i,1,val(s)));e(sketch,f'Constraints[{k}]',s)
        sketch.Placement.Rotation=A.Rotation(A.Vector(1,1,1),120)
        e(sketch,'Placement.Base.x',f'-({length})/2');sketch.Placement.Base.y=-100;sketch.Placement.Base.z=-100
        ext=group.newObject('Part::Extrusion','LegExtrusion');ext.Base=sketch;ext.DirMode='Normal';ext.Solid=True;e(ext,'LengthFwd',length)
        hole=group.newObject('Part::Cylinder','TapPilot');e(hole,'Radius',r);e(hole,'Height',t);e(hole,'Placement.Base.z',f'-({stem})')
        holeoffset=f'(({sx})-10)/2-({oa})' if top else f'(4-({sy}))/2+({ob})'
        e(hole,'Placement.Base.x',holeoffset)
        leg=group.newObject('Part::Cut','ThreadedLeg');leg.Base=ext;leg.Tool=hole;leg.Refine=True
        leg.Placement.Rotation=A.Rotation(A.Vector(0,1,0),-90 if top else 180)
        e(leg,'Placement.Base.x',tabz if top else f'(({sy})+4)/2')
        e(leg,'Placement.Base.z',f'(({sx})+10)/2' if top else tabz)
        legs.append(leg);holes.append(hole)
    body=fuse(legs+[box('4',w,t,'0',f'-({w})/2','0'),box(t,w,'10','0',f'-({w})/2','0')])
    body.Placement.Rotation=A.Rotation(A.Vector(1,0,0),-90)
    for axis in ['x','y']:e(body,'Placement.Base.'+axis,f'-(({et})+({tabz}))')
    doc.recompute()
    if body.Shape.isNull() or not body.Shape.isValid() or len(body.Shape.Solids)!=1:raise RuntimeError('Invalid inner bracket')
    for o in group.Group:
        if o.TypeId=='Sketcher::SketchObject' and not o.FullyConstrained:raise RuntimeError('Unconstrained bracket profile')
    return body
