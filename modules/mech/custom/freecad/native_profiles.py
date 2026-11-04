"""@module mech.custom.freecad.native_profiles
Native constrained Sketcher profiles for the CX-035 FreeCAD generators.
No Python proxy is needed to reopen or recompute a generated document.
"""
import math


def rounded_rectangle(doc, container, name, width, height, radius, z='0', x='0', y='0'):
    import FreeCAD as A
    import Part, Sketcher
    def value(expr):
        v=container.evalExpression(str(expr));return float(v.Value if hasattr(v,'Value') else v)
    doc.recompute()
    w,h,r=value(width),value(height),value(radius)
    if not (r>0 and w>2*r and h>2*r):raise ValueError('Rounded rectangle requires positive radius and nonzero straight edges')
    obj=container.newObject('Sketcher::SketchObject',name)
    obj.setExpression('Placement.Base.x',str(x));obj.setExpression('Placement.Base.y',str(y));obj.setExpression('Placement.Base.z',str(z))
    centers=[(w/2-r,h/2-r),(-w/2+r,h/2-r),(-w/2+r,-h/2+r),(w/2-r,-h/2+r)]
    expressions=[(f'({width})/2-({radius})',f'({height})/2-({radius})'),
                 (f'-({width})/2+({radius})',f'({height})/2-({radius})'),
                 (f'-({width})/2+({radius})',f'-({height})/2+({radius})'),
                 (f'({width})/2-({radius})',f'-({height})/2+({radius})')]
    for i,(cx,cy) in enumerate(centers):
        obj.addGeometry(Part.ArcOfCircle(Part.Circle(A.Vector(cx,cy,0),A.Vector(0,0,1),r),i*math.pi/2,(i+1)*math.pi/2),False)
        k=obj.addConstraint(Sketcher.Constraint('Radius',i,r));obj.setExpression(f'Constraints[{k}]',str(radius))
        for axis,v,e in zip(['DistanceX','DistanceY'],[cx,cy],expressions[i]):
            k=obj.addConstraint(Sketcher.Constraint(axis,i,3,v));obj.setExpression(f'Constraints[{k}]',e)
        obj.addConstraint(Sketcher.Constraint('Horizontal' if i%2==0 else 'Vertical',i,3,i,1))
        obj.addConstraint(Sketcher.Constraint('Vertical' if i%2==0 else 'Horizontal',i,3,i,2))
    for i in range(4):
        start=obj.Geometry[i].EndPoint;end=obj.Geometry[(i+1)%4].StartPoint
        line=obj.addGeometry(Part.LineSegment(start,end),False)
        obj.addConstraint(Sketcher.Constraint('Coincident',line,1,i,2))
        obj.addConstraint(Sketcher.Constraint('Coincident',line,2,(i+1)%4,1))
    doc.recompute()
    if len(obj.Shape.Wires)!=1 or not obj.Shape.Wires[0].isClosed():raise RuntimeError('Profile did not close')
    return obj
