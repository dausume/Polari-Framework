"""Compact recipe -> native FreeCAD primitives/CSG, without a Python proxy.

Reopening/recomputing needs FreeCAD, not Polari. Equivalence is explicitly
bounded geometric + interface equivalence, not manufacturing/physics approval.
"""
import json
import hashlib
from pathlib import Path
import math
import re
from ..parametric_parts import compile_recipe, canonical_json


def build(doc, recipe):
    import FreeCAD as A
    compiled=compile_recipe(recipe); p=compiled['recipe']['parameters']; t=p.get('thickness_mm',p.get('length_mm'))
    if 'analytic_profile' in compiled or 'rail_definition' in compiled:
        from ..families.analytic_profile import shape
        result=doc.addObject('Part::Feature','CompactPart')
        if 'rail_definition' in compiled:
            from ..families.voron_profiles import native_shape
            result.Shape=native_shape(compiled['rail_definition']['recipe'])
        else:result.Shape=shape(compiled['analytic_profile'])
        for key,value in [('CompactRecipe',canonical_json(compiled['recipe'])),('GeometryRevision',compiled['revision']),('InterfacesJSON',canonical_json(compiled['interfaces']))]:
            result.addProperty('App::PropertyString',key,'Polari');setattr(result,key,value);result.setEditorMode(key,1)
        doc.recompute()
        return result
    group=doc.addObject('App::Part','CompactPart')
    group.Label=compiled['recipe']['family']
    def cylinder(label, radius, x=0, y=0):
        obj=doc.addObject('Part::Cylinder',label); group.addObject(obj)
        obj.Radius=radius; obj.Height=t; obj.Placement.Base=A.Vector(x,y,0)
        return obj
    def box(label, width, height):
        obj=doc.addObject('Part::Box',label); group.addObject(obj)
        obj.Length=width; obj.Width=height; obj.Height=t
        obj.Placement.Base=A.Vector(-width/2,-height/2,0)
        return obj
    if compiled['recipe']['family']=='angle-section':     # mpm-4: two legs fused at the heel (origin)
        L=p['length_mm']; legs=[]
        for label,(dx,dy) in (('LegA',(p['leg_a_mm'],p['thickness_mm'])),('LegB',(p['thickness_mm'],p['leg_b_mm']))):
            obj=doc.addObject('Part::Box',label); group.addObject(obj)
            obj.Length=dx; obj.Width=dy; obj.Height=L; legs.append(obj)
        result=doc.addObject('Part::MultiFuse','Fuse'); group.addObject(result)
        result.Shapes=legs; result.Refine=True
        tools=[]
    elif compiled['recipe']['family']=='annular-spacer':
        result=cylinder('Blank',p['outer_diameter_mm']/2)
        tools=[cylinder('Bore',p['inner_diameter_mm']/2)]
    elif compiled['recipe']['family']=='solid-round-rod':
        result=cylinder('Blank',p['diameter_mm']/2)
        tools=[]
    elif compiled['recipe']['family']=='rectangular-tube':
        result=box('Blank',p['width_mm'],p['height_mm'])
        tools=[box('Interior',p['width_mm']-2*p['wall_mm'],p['height_mm']-2*p['wall_mm'])]
    elif compiled['recipe']['family']=='hex-nut-carrier':
        result = box('Blank',p['width_mm'],p['length_mm'])
        track = box('NutTrack',p['track_width_mm'],p['length_mm'])
        track.Height = t-p['floor_mm']
        track.Placement.Base = A.Vector(-p['track_width_mm']/2,-p['length_mm']/2,p['floor_mm'])
        tools = [track,cylinder('Clearance',p['hole_mm']/2)]
    else:
        result=box('Blank',p['width_mm'],p['height_mm'])
        tools=[]
        for f in compiled['recipe']['features']:
            tool=cylinder('Hole',f['diameter_mm']/2,f['x_mm'],f['y_mm'])
            tool.addProperty('App::PropertyString','SemanticId','Polari'); tool.SemanticId=f['id']
            tools.append(tool)
    for tool in tools:
        cut=doc.addObject('Part::Cut','Cut');group.addObject(cut)
        cut.Base=result;cut.Tool=tool;cut.Refine=True;result=cut
    result.Label='Generated solid'
    for key,value in [('CompactRecipe',canonical_json(compiled['recipe'])),('GeometryRevision',compiled['revision']),
                      ('InterfacesJSON',canonical_json(compiled['interfaces']))]:
        result.addProperty('App::PropertyString',key,'Polari');setattr(result,key,value);result.setEditorMode(key,1)
    doc.recompute()
    if not result.Shape.isValid() or len(result.Shape.Solids)!=1:
        raise ValueError('FreeCAD did not generate one valid solid')
    return result


def compare(reference, candidate, *, reference_interfaces, candidate_interfaces,
            length_tolerance_mm=1e-6, volume_tolerance_mm3=1e-6):
    """Compare part-local TopoShapes and independently supplied named interfaces.

    Identity of topology indices/feature-tree history is deliberately not required.
    Both solids must be in the same declared local frame. No automatic alignment.
    Metadata alone cannot pass: both directional geometric differences are checked.
    Errors fail closed; tolerances and residuals always accompany the result.
    """
    for v in (length_tolerance_mm,volume_tolerance_mm3):
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0:
            raise ValueError('Finite positive comparison tolerances required')
    report=dict(equivalent=False,scope='nominal solid and named interface equivalence',
                length_tolerance_mm=length_tolerance_mm,volume_tolerance_mm3=volume_tolerance_mm3,
                physical_qualification=False)
    try:
        valid=all(s.isValid() and len(s.Solids)==1 and s.Volume>0 for s in (reference,candidate))
        report['valid_single_solids']=valid
        if not valid:return report
        a,b=reference.BoundBox,candidate.BoundBox
        report['bounds_max_delta_mm']=max(abs(getattr(a,k)-getattr(b,k)) for k in ['XMin','XMax','YMin','YMax','ZMin','ZMax'])
        report['volume_delta_mm3']=abs(reference.Volume-candidate.Volume)
        report['reference_minus_candidate_mm3']=reference.cut(candidate).Volume
        report['candidate_minus_reference_mm3']=candidate.cut(reference).Volume
        # Stable semantic identities and exact nominal values: these are emitted
        # from canonical parameters, not noisy surface extraction measurements.
        def interface_map(values):
            if not isinstance(values,list) or not values:
                raise ValueError('Nonempty supported interface coverage required')
            result={}
            for v in values:
                if not isinstance(v,dict) or not isinstance(v.get('id'),str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,47}',v['id']):
                    raise ValueError('Valid semantic interface ID required')
                if v['id'] in result:raise ValueError('Duplicate interface IDs')
                kind=v.get('kind')
                fields={'id','kind','origin_mm','axis'}
                if kind=='bore':fields.update(['diameter_mm','depth_mm'])
                elif kind=='axial':fields.update(['diameter_mm','length_mm'])
                elif kind!='plane':raise ValueError('Unsupported interface kind')
                if set(v)!=fields:raise ValueError('Incomplete interface definition')
                for key in ['origin_mm','axis']:
                    vec=v[key]
                    if not isinstance(vec,list) or len(vec)!=3 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in vec):
                        raise ValueError('Finite 3-vector required')
                if abs(math.hypot(*v['axis'])-1)>1e-9:raise ValueError('Unit interface axis required')
                if kind=='bore' and any(isinstance(v[k],bool) or not isinstance(v[k],(int,float)) or not math.isfinite(v[k]) or v[k]<=0 for k in ['diameter_mm','depth_mm']):
                    raise ValueError('Positive finite bore dimensions required')
                if kind=='axial' and any(isinstance(v[k],bool) or not isinstance(v[k],(int,float)) or not math.isfinite(v[k]) or v[k]<=0 for k in ['diameter_mm','length_mm']):
                    raise ValueError('Positive finite axial dimensions required')
                result[v['id']]=v
            if any(result.get(k,{}).get('kind')!='plane' for k in ['bottom','top']):
                raise ValueError('Pilot interface coverage requires bottom and top planes')
            return result
        report['interfaces_equal']=interface_map(reference_interfaces)==interface_map(candidate_interfaces)
        residuals=[report[k] for k in ['volume_delta_mm3','reference_minus_candidate_mm3','candidate_minus_reference_mm3']]
        report['equivalent']=bool(report['interfaces_equal'] and report['bounds_max_delta_mm']<=length_tolerance_mm and
            all(math.isfinite(v) and 0<=v<=volume_tolerance_mm3 for v in residuals))
    except Exception as exc:
        report['error']=str(exc)
    return report


def regenerate_file(recipe_path, output_path):
    """Create/reopen a native FCStd from compact JSON; never overwrite a file.

    Run inside FreeCAD Python. The report verifies round-trip preservation of the
    generated definition, not equivalence to an unrelated imported source model.
    Use compare with a source solid and its independently established interfaces
    for that separate claim.
    """
    import FreeCAD as A
    recipe_path=Path(recipe_path); output_path=Path(output_path)
    if output_path.suffix.lower()!='.fcstd':
        raise ValueError('Native output must use .FCStd')
    if output_path.exists():
        raise ValueError('Output exists; choose a new artifact path')
    recipe=json.loads(recipe_path.read_text())
    compiled=compile_recipe(recipe)
    doc=A.newDocument('CompactRegeneration')
    reopened=None
    try:
        result=build(doc,compiled['recipe']); name=result.Name; reference=result.Shape.copy()
        doc.saveAs(str(output_path.resolve()))
        A.closeDocument(doc.Name);doc=None
        reopened=A.openDocument(str(output_path.resolve()));reopened.recompute()
        candidate=reopened.getObject(name)
        report=compare(reference,candidate.Shape,reference_interfaces=compiled['interfaces'],
                       candidate_interfaces=json.loads(candidate.InterfacesJSON))
        report.update(geometry_revision=compiled['revision'], generator=compiled['generator'],
                      recipe_sha256=hashlib.sha256(recipe_path.read_bytes()).hexdigest(),
                      artifact_sha256=hashlib.sha256(output_path.read_bytes()).hexdigest(),
                      freecad_version=A.Version(),source_equivalence_checked=False)
        if not report['equivalent']:
            raise ValueError('Generated native file failed round-trip equivalence: '+canonical_json(report))
        return report
    finally:
        if doc is not None:A.closeDocument(doc.Name)
        if reopened is not None:A.closeDocument(reopened.Name)
