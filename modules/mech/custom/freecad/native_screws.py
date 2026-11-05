# SPDX-License-Identifier: LGPL-2.0-or-later
# Profile/recess adaptation of Fasteners WB, Ulrich Brammer and contributors.
# Pinned source and per-file hashes: reference/fasteners/SOURCE.json.
"""@module mech.custom.freecad.native_screws
ISO4762 smooth screw: analytic native CSG, with sketch/revolution reference.
No workbench proxy or imported solid is required to edit the saved document.
"""
import math


def iso4762_sketch(doc,group,p):
    import FreeCAD as A
    import Part,Sketcher
    doc.recompute()
    def val(e):
        v=group.evalExpression(str(e));return float(v.Value if hasattr(v,'Value') else v)
    d,L,dk,k,r,s,t,v,dw=[p[n] for n in ['d','L','dk_max','k','r','s_mean','t','v','dw']]
    sk=group.newObject('Sketcher::SketchObject','ScrewProfile');sk.Placement.Rotation=A.Rotation(A.Vector(1,0,0),90)
    def coordinate(index,point,axis,e):
        value=val(e)
        if e=='0':sk.addConstraint(Sketcher.Constraint('PointOnObject',index,point,-2 if axis=='X' else -1))
        else:
            c=sk.addConstraint(Sketcher.Constraint('Distance'+axis,index,point,value));sk.setExpression(f'Constraints[{c}]',e)
    def line(a,b):
        i=sk.addGeometry(Part.LineSegment(A.Vector(val(a[0]),val(a[1]),0),A.Vector(val(b[0]),val(b[1]),0)),False)
        for point,pair in [(1,a),(2,b)]:
            for axis,e in zip('XY',pair):coordinate(i,point,axis,e)
    def arc(cx,cy,radius,start,end):
        i=sk.addGeometry(Part.ArcOfCircle(Part.Circle(A.Vector(val(cx),val(cy),0),A.Vector(0,0,1),val(radius)),start,end),False)
        c=sk.addConstraint(Sketcher.Constraint('Radius',i,val(radius)));sk.setExpression(f'Constraints[{c}]',radius)
        coordinate(i,3,'X',cx);coordinate(i,3,'Y',cy)
        for point,angle in [(1,start),(2,end)]:sk.addConstraint(Sketcher.Constraint('Horizontal' if abs(math.sin(angle))<1e-8 else 'Vertical',i,3,i,point))
    line(('0',k),(f'{dk}/2-{v}',k));arc(f'{dk}/2-{v}',f'{k}-{v}',v,0,math.pi/2)
    line((f'{dk}/2',f'{k}-{v}'),(f'{dk}/2',f'({dk}-{dw})/2'))
    line((f'{dk}/2',f'({dk}-{dw})/2'),(f'{dw}/2','0'))
    line((f'{dw}/2','0'),(f'{d}/2+{r}','0'));arc(f'{d}/2+{r}',f'-{r}',r,math.pi/2,math.pi)
    line((f'{d}/2',f'-{r}'),(f'{d}/2',f'-{L}+{d}/10'))
    line((f'{d}/2',f'-{L}+{d}/10'),(f'{d}*0.4',f'-{L}'))
    line((f'{d}*0.4',f'-{L}'),('0',f'-{L}'));line(('0',f'-{L}'),('0',k))
    doc.recompute()
    if not sk.FullyConstrained or len(sk.Shape.Wires)!=1 or not sk.Shape.Wires[0].isClosed():raise RuntimeError('Screw profile not fully constrained and closed')
    rev=group.newObject('Part::Revolution','ScrewBlank');rev.Source=sk;rev.Axis=A.Vector(0,0,1);rev.Angle=360;rev.Solid=True
    return _socket(doc,group,p,rev)


def _socket(doc,group,p,rev):
    import FreeCAD as A
    k,s,t=[p[n] for n in ['k','s_mean','t']]
    # WB hex socket is a prism clipped by a pointed drill cone, plus its mouth chamfer.
    prism=group.newObject('Part::Prism','HexSocket');prism.Polygon=6
    prism.setExpression('Circumradius',f'{s}/sqrt(3)');prism.setExpression('Height',f'3*{t}');prism.setExpression('Placement.Base.z',f'{k}-2*{t}')
    def cone(name,r1,r2,h):
        o=group.newObject('Part::Cone',name)
        for key,e in [('Radius1',r1),('Radius2',r2),('Height',h),('Placement.Base.z',f'{k}+{t}')]:o.setExpression(key,e)
        o.Placement.Rotation=A.Rotation(A.Vector(1,0,0),180);return o
    drill=cone('SocketDrill',f'(3*{t}+{s})/sqrt(3)+{t}*sqrt(3)',f'{s}*0.08',f'2*{t}+{s}/3-0.08*{s}*sqrt(3)/3')
    common=group.newObject('Part::Common','SocketTip');common.Base=prism;common.Tool=drill;common.Refine=True
    mouth=cone('SocketMouth',f'{t}+1.005*{s}/sqrt(3)',f'{s}*0.49',f'{t}+1.005*{s}/sqrt(3)-{s}*0.49')
    recess=group.newObject('Part::Fuse','Socket');recess.Base=common;recess.Tool=mouth;recess.Refine=True
    final=group.newObject('Part::Cut','Screw');final.Base=rev;final.Tool=recess;final.Refine=True
    doc.recompute()
    if not final.Shape.isValid() or len(final.Shape.Solids)!=1:raise RuntimeError('Invalid native screw')
    return final


def iso4762(doc,group,p):
    """Analytic native CSG profile: same smooth surface without sketch solve residue."""
    def feature(kind,name,values):
        o=group.newObject(kind,name)
        for key,value in values.items():o.setExpression(key,str(value))
        return o
    d,L,dk,k,r,v,dw=[p[n] for n in ['d','L','dk_max','k','r','v','dw']]
    stem=feature('Part::Cylinder','Shank',{'Radius':f'{d}/2','Height':f'{L}-{r}-{d}/10','Placement.Base.z':f'-{L}+{d}/10'})
    tip=feature('Part::Cone','ShankChamfer',{'Radius1':f'{d}*0.4','Radius2':f'{d}/2','Height':f'{d}/10','Placement.Base.z':f'-{L}'})
    neck=feature('Part::Cylinder','NeckBlank',{'Radius':f'{d}/2+{r}','Height':r,'Placement.Base.z':f'-{r}'})
    fillet=feature('Part::Torus','NeckFilletTool',{'Radius1':f'{d}/2+{r}','Radius2':r,'Placement.Base.z':f'-{r}'})
    neckcut=group.newObject('Part::Cut','Neck');neckcut.Base=neck;neckcut.Tool=fillet;neckcut.Refine=True
    under=feature('Part::Cone','HeadUnderChamfer',{'Radius1':f'{dw}/2','Radius2':f'{dk}/2','Height':f'({dk}-{dw})/2'})
    head=feature('Part::Cylinder','HeadSide',{'Radius':f'{dk}/2','Height':f'{k}-{v}-({dk}-{dw})/2','Placement.Base.z':f'({dk}-{dw})/2'})
    cap=feature('Part::Cylinder','HeadCap',{'Radius':f'{dk}/2-{v}','Height':v,'Placement.Base.z':f'{k}-{v}'})
    edge=feature('Part::Torus','HeadEdge',{'Radius1':f'{dk}/2-{v}','Radius2':v,'Placement.Base.z':f'{k}-{v}'})
    # Use the outer meridian half. The other half is buried in cap/head.
    # -180..0 yields the same native exterior, but OCCT 7.8 STEP transfer
    # makes a self-intersecting toroidal wire and changes imported volume.
    # -90..90 preserves the exterior and survives STEP round-trip.
    edge.Angle1=-90;edge.Angle2=90;edge.Angle3=360
    blank=group.newObject('Part::MultiFuse','ScrewBlank');blank.Shapes=[stem,tip,neckcut,under,head,cap,edge];blank.Refine=True
    doc.recompute()
    if not blank.Shape.isValid() or len(blank.Shape.Solids)!=1:raise RuntimeError('Invalid analytic screw blank')
    return _socket(doc,group,p,blank)
