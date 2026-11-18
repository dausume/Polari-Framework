# SPDX-License-Identifier: GPL-3.0-or-later
# Cross-section adaptation: NopSCADlib extrusion.scad, Chris Palmer 2020.
"""@module mech.custom.freecad.native_extrusions
Native rectangular B-slot extrusion features; expressions retain row dimensions.
Supports one column of square cells (2020, 2040, 2060, 2080).
Optional recess/recess_depth expressions reproduce the source face cuts.
Supply both for a recessed profile; omit both for existing unrecessed callers.
Optional d2 reproduces circular corner bores (negative source diameter).
Corner cuts act on corner material before the profile union, as upstream does.
Callers must validate signed dimensions: square bores/round cores are not supported.
Geometry derivation/provenance: reference/mfx-1/SOURCE.json.
"""
import math


def build(doc,group,p,cells=1):
    import FreeCAD as A
    def place(o,x,y,angle=0):
        o.setExpression('Placement.Base.x',str(x));o.setExpression('Placement.Base.y',str(y));o.Placement.Rotation=A.Rotation(A.Vector(0,0,1),angle)
    def box(l,w,x,y,angle=0):
        o=group.newObject('Part::Box','ProfileBlock')
        for key,v in [('Length',l),('Width',w),('Height',p['L'])]:o.setExpression(key,v)
        place(o,x,y,angle);return o
    def cylinder(r,x,y):
        o=group.newObject('Part::Cylinder','ProfileRound');o.setExpression('Radius',r);o.setExpression('Height',p['L']);place(o,x,y);return o
    def fuse(items):
        o=group.newObject('Part::MultiFuse','ProfileUnion');o.Shapes=items;o.Refine=True;return o
    W,H,L,sq,cw,cwi,t,st,f=[p[k] for k in ['W','H','L','sq','cw','cwi','t','st','f']]
    cs=f'({W}-{cw})/2';inner=f'({W}-{cwi})/2';pieces=[];bores=[]
    for i in range(cells):
        cy=f'{i}*{W}+({W}-{H})/2'
        pieces.append(box(sq,sq,f'-{sq}/2',f'({cy})-{sq}/2'))
        bores.append(cylinder(f'abs({p["d1"]})/2','0',cy))
        length=f'{W}/sqrt(2)-({W}-{cwi})/sqrt(2)-{sq}/2+{st}*(1+tan(22.5 deg))'
        for angle in [45,135,225,315]:
            co,si=f'cos({angle} deg)',f'sin({angle} deg)'
            x=f'({sq}/2-{st}/2)*{co}+{st}/2*{si}'
            y=f'({cy})+({sq}/2-{st}/2)*{si}-{st}/2*{co}'
            pieces.append(box(length,st,x,y,angle))
    for side in [-1,1]:
        cy=f'{side}*({W}-{H})/2'
        for angle in [0+(180 if side<0 else 0),90+(180 if side<0 else 0)]:
            co,si=f'cos({angle} deg)',f'sin({angle} deg)'
            def corner(l,w,x,y):return box(l,w,f'({x})*{co}-({y})*{si}',f'({cy})+({x})*{si}+({y})*{co}',angle)
            x=y=f'-{W}/2+{f}'
            corner_parts=[corner(f'{cs}-{f}',t,f'-{W}/2+{f}',f'-{W}/2'),corner(t,f'{cs}-{f}',f'-{W}/2',f'-{W}/2+{f}'),
                          cylinder(f,f'({x})*{co}-({y})*{si}',f'({cy})+({x})*{si}+({y})*{co}'),corner(f'{inner}-{f}',f'{inner}-{f}',x,y)]
            if 'd2' in p:
                h=f'-{W}/2+({inner})/2'
                bore=cylinder(f'abs({p["d2"]})/2',f'({h})*{co}-({h})*{si}',f'({cy})+({h})*{si}+({h})*{co}')
                cut=group.newObject('Part::Cut','CornerBore');cut.Base=fuse(corner_parts);cut.Tool=bore;cut.Refine=True
                pieces.append(cut)
            else:
                pieces.extend(corner_parts)
    for i in range(cells-1):
        cy=f'{i}*{W}+(2*{W}-{H})/2';length=f'{inner}+{st}*tan(22.5 deg)-{st}/sqrt(2)'
        for side in [-1,1]:
            pieces.append(box(t,f'{W}-{cw}',f'{side}*({W}/2-{t}/2)-{t}/2',f'({cy})-({W}-{cw})/2'))
            for end in [-1,1]:pieces.append(box(length,st,f'{side}*({W}/2-({length})/2)-({length})/2',f'({cy})+{end}*({inner}-{st}/2)-{st}/2'))
    o=group.newObject('Part::Cut','ExtrusionProfile');o.Base=fuse(pieces);o.Tool=bores[0] if len(bores)==1 else fuse(bores);o.Refine=True
    if ('recess' in p)!=('recess_depth' in p):raise ValueError('Both recess dimensions are required')
    if 'recess' in p:
        # Source extrusion.scad removes a rectangle centered on each face,
        # width recess_depth*2 normal to the face and recess along it.
        cuts=[];rw=p['recess'];rd=p['recess_depth']
        for i in range(cells):
            cy=f'{i}*{W}+({W}-{H})/2'
            for angle,co,si in [(0,1,0),(90,0,1),(180,-1,0),(270,0,-1)]:
                x=f'({W}/2-({rd}))*{co}-(-({rw})/2)*{si}'
                y=f'({cy})+({W}/2-({rd}))*{si}+(-({rw})/2)*{co}'
                cuts.append(box(f'2*({rd})',rw,x,y,angle))
        cut=group.newObject('Part::Cut','RecessedExtrusion');cut.Base=o;cut.Tool=fuse(cuts);cut.Refine=True;o=cut
    doc.recompute();return o
