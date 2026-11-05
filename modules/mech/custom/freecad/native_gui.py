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
    manufacturing=[o for o in doc.Objects if getattr(o,'ManufacturingFinal',False)]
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
    for obj in manufacturing:obj.ViewObject.Visibility=True
    for part in parts:
        part.ViewObject.Visibility=True
        final[part.Name].ViewObject.Visibility=True
    for obj in doc.Objects:
        if obj.TypeId=='Assembly::AssemblyObject':obj.ViewObject.Visibility=True
    doc.recompute()
    return {'finished_shapes':{k:v.Name for k,v in final.items()},'manufacturing_finals':[o.Name for o in manufacturing],'joint_view_providers':providers}


def write_headless_view_state(doc, filename):
    """Write native GUI metadata into a just-saved, headless FCStd archive.

    Schema/proxy encoding is taken from pinned 1.1.4 GUI-produced documents.
    Only GuiDocument.xml is added; geometry and Document.xml are preserved.
    Refuse existing GUI metadata so user styling is never silently overwritten.
    """
    import FreeCAD as App
    import JointObject
    from pathlib import Path
    import zipfile
    import xml.etree.ElementTree as ET
    import os
    if App.GuiUp:
        raise RuntimeError('Use prepare() before GUI save instead')
    parts=[o for o in doc.Objects if o.TypeId=='App::Part' and getattr(o,'PolariRow','').startswith('MechPartInstance:')]
    manufacturing=[o for o in doc.Objects if getattr(o,'ManufacturingFinal',False)]
    if not parts and not manufacturing:raise RuntimeError('No declared final parts for GUI state')
    bounds=App.BoundBox()
    visible={o.Name for o in doc.Objects if o.TypeId=='Assembly::AssemblyObject'}
    for part in parts:
        candidates=[o for o in part.Group if hasattr(o,'Shape') and not o.Shape.isNull() and len(o.Shape.Solids)>0]
        tips=[o for o in candidates if not any(parent in candidates for parent in o.InList)]
        if len(tips)!=1:raise RuntimeError('Ambiguous finished shape: '+part.Name)
        visible.update([part.Name,tips[0].Name])
        shape=tips[0].Shape.copy()
        shape.Placement=part.getGlobalPlacement()*shape.Placement
        bounds.add(shape.BoundBox)
    for obj in manufacturing:
        visible.add(obj.Name)
        bounds.add(obj.Shape.BoundBox)
    root=ET.Element('Document',SchemaVersion='1',HasExpansion='1')
    ET.SubElement(root,'Expand')
    providers=ET.SubElement(root,'ViewProviderData',Count=str(len(doc.Objects)))
    for obj in doc.Objects:
        node=ET.SubElement(providers,'ViewProvider',name=obj.Name,expanded='0',treeRank='-1')
        proxy=getattr(obj,'Proxy',None)
        joint=isinstance(proxy,JointObject.Joint)
        grounded=isinstance(proxy,JointObject.GroundedJoint)
        if joint:
            node.set('Extensions','True')
            ext=ET.SubElement(node,'Extensions',Count='1')
            ET.SubElement(ext,'Extension',type='Gui::ViewProviderSuppressibleExtensionPython',name='ViewProviderSuppressibleExtensionPython')
        props=ET.SubElement(node,'Properties',Count=str(3 if joint or grounded else 2),TransientCount='0')
        for name,value in [('ShowInTree','true'),('Visibility','true' if obj.Name in visible else 'false')]:
            prop=ET.SubElement(props,'Property',name=name,type='App::PropertyBool',status='1')
            ET.SubElement(prop,'Bool',value=value)
        if joint or grounded:
            prop=ET.SubElement(props,'Property',name='Proxy',type='App::PropertyPythonObject',status='1')
            ET.SubElement(prop,'Python',value='bnVsbA==',encoded='yes',module='JointObject',
                          **{'class':'ViewProviderJoint' if joint else 'ViewProviderGroundedJoint'})
    # Native reader expects a Camera element after ViewProviderData.
    center=bounds.Center
    extent=max(bounds.XLength,bounds.YLength,bounds.ZLength,1.0)
    camera=(f'OrthographicCamera {{ position {center.x} {center.y} {center.z+3*extent} '
            f'orientation 0 0 1 0 nearDistance 0 farDistance {6*extent} '
            f'focalDistance {3*extent} height {2*extent} }}')
    ET.SubElement(root,'Camera',settings=camera)
    payload=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    filename=Path(filename);tmp=filename.with_suffix('.gui-state.tmp')
    try:
        with zipfile.ZipFile(filename) as src:
            if 'GuiDocument.xml' in src.namelist():raise RuntimeError('Refusing to overwrite existing GUI metadata')
            with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as dest:
                for info in src.infolist():dest.writestr(info,src.read(info.filename))
                dest.writestr('GuiDocument.xml',payload)
        os.replace(tmp,filename)
    finally:
        if tmp.exists():tmp.unlink()
    return {'schema':1,'visible_objects':sorted(visible),'view_provider_count':len(doc.Objects)}


def save_document(doc, filename):
    """Common fixture save path for GUI and FreeCADCmd builds."""
    import FreeCAD as App
    if App.GuiUp:
        state=prepare(doc)
        doc.saveAs(str(filename))
        return {'mode':'native GUI save','state':state}
    doc.saveAs(str(filename))
    return {'mode':'headless native GUI metadata','state':write_headless_view_state(doc,filename)}
