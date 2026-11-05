"""@module mech.custom.freecad.native_gui
Initialize native view providers and finished-part visibility in GUI documents.
No replacement geometry or custom saved proxy types are introduced.
"""
def prepare(doc):
    import FreeCAD as App
    import JointObject
    if not App.GuiUp:
        raise RuntimeError('Native view providers require the FreeCAD GUI runtime')
    parts=[o for o in doc.Objects if o.TypeId=='App::Part' and getattr(o,'PolariRow','').startswith('MechPartInstance:')]
    final={}
    for part in parts:
        candidates=[o for o in part.Group if hasattr(o,'Shape') and not o.Shape.isNull() and len(o.Shape.Solids)>0]
        tips=[o for o in candidates if not any(parent in candidates for parent in o.InList)]
        if len(tips)!=1:
            raise RuntimeError('Ambiguous finished shape for '+part.Name+': '+str([o.Name for o in tips]))
        final[part.Name]=tips[0]
    providers={}
    for obj in doc.Objects:
        proxy=getattr(obj,'Proxy',None)
        if isinstance(proxy,JointObject.Joint):
            if not isinstance(obj.ViewObject.Proxy,JointObject.ViewProviderJoint):
                provider=JointObject.ViewProviderJoint.__new__(JointObject.ViewProviderJoint)
                provider.attach(obj.ViewObject)
                JointObject.ViewProviderJoint.__init__(provider,obj.ViewObject)
            providers[obj.Name]=type(obj.ViewObject.Proxy).__name__
            obj.touch()
        elif isinstance(proxy,JointObject.GroundedJoint):
            if not isinstance(obj.ViewObject.Proxy,JointObject.ViewProviderGroundedJoint):
                provider=JointObject.ViewProviderGroundedJoint.__new__(JointObject.ViewProviderGroundedJoint)
                provider.attach(obj.ViewObject)
                JointObject.ViewProviderGroundedJoint.__init__(provider,obj.ViewObject)
            providers[obj.Name]=type(obj.ViewObject.Proxy).__name__
            obj.touch()
    for obj in doc.Objects:
        if obj.ViewObject:obj.ViewObject.Visibility=False
    for part in parts:
        part.ViewObject.Visibility=True
        final[part.Name].ViewObject.Visibility=True
    for obj in doc.Objects:
        if obj.TypeId=='Assembly::AssemblyObject':obj.ViewObject.Visibility=True
    doc.recompute()
    return {'finished_shapes':{k:v.Name for k,v in final.items()},'joint_view_providers':providers}
