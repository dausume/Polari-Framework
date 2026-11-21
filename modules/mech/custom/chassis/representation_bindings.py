"""Opt-in representation sidecar; no canonical class/seed or shape_ref mutation.

PartComponentDefinition.shape_ref targets MathShapeDefinition, not a composed
MatrixEquationDefinition. Final fields therefore remain explicit sidecar refs.
Alternative availability NEVER establishes geometric interchangeability or fit.
"""
import copy
import json
import math
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET
from types import SimpleNamespace
from .corner_rows import _require, _sha

SCHEMA='polari.part-representation-bindings.v1'
_UNIT_MM={'mm':1.,'cm':10.,'m':1000.}


def _file(root,record):
    p=record.get('path')
    _require(isinstance(p,str) and p and not Path(p).is_absolute() and '..' not in Path(p).parts,'asset path must be package-relative')
    path=(root/p).resolve();_require(path.is_relative_to(root),'asset path escapes package')
    _require(path.is_file() and _sha(path)==record.get('sha256'),'asset missing or hash mismatch')
    return path


def _table(rows,name):
    values=rows.get(name,[]);names=[r['name'] for r in values]
    _require(len(names)==len(set(names)),'duplicate '+name+' names')
    return {r['name']:r for r in values}


def _rigid(matrix):
    _require(isinstance(matrix,list) and len(matrix)==4 and all(isinstance(row,list) and len(row)==4 for row in matrix),'frame matrix must be4x4')
    _require(all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for row in matrix for x in row),'frame matrix must be finite numeric')
    _require(all(abs(x-y)<1e-10 for x,y in zip(matrix[3],[0,0,0,1])),'frame bottom row invalid')
    for i in range(3):
        for j in range(3):_require(abs(sum(matrix[k][i]*matrix[k][j] for k in range(3))-(i==j))<1e-8,'frame rotation must be orthonormal; units scale separately')
    a=matrix;det=a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1])-a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])+a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0])
    _require(abs(det-1)<1e-8,'frame must be right-handed')


def _final_field(path,rep):
    from mathshapes.custom.shape_anchor import offset_equation_rows
    bundle=json.loads(path.read_text());rows=bundle['rows'];offset=rep.get('offset_ref');final=rep.get('final_field_ref')
    _require(offset==bundle.get('offset_ref') and final==bundle.get('field_ref'),'field/offset binding mismatch')
    _require(rep['units']==bundle.get('shape_units')=='cm','composed MathShapes field must declare cm units')
    _require(bundle.get('mm_per_shape_unit')==10,'field unit conversion metadata mismatch')
    for cls in rows:_table(rows,cls)
    manager=SimpleNamespace(objectTables={k:{r['name']:SimpleNamespace(**r) for r in rr} for k,rr in rows.items()})
    emitted=offset_equation_rows(manager,offset)
    _require(emitted.get('ok') and final==emitted['equationRefs']['field'],'binding must target final composed field, not blank')
    for cls,key in [('MatrixDefinition','matrixRows'),('MatrixEquationDefinition','equationRows')]:
        actual=_table(rows,cls)
        for expected in emitted[key]:_require(actual.get(expected['name'])==expected,'field dependency/emitter row mismatch')
    return {'final_field_ref':final,'offset_ref':offset,'canonical_shape_ref_policy':'leave empty; MatrixEquationDefinition is not MathShapeDefinition'}


def bind(rows,*,variant_ref,component_ref,representations,package_dir):
    """Validate refs/assets/frames; do not evaluate physical equivalence or fitness.

    Local coordinates: scale input coordinates into component.shape_units first,
    then apply to_component (its translation is in component units). World meshes
    require a matching identity-placed instance and cannot silently become local.
    """
    root=Path(package_dir).resolve();variants=_table(rows,'MechPartVariant');components=_table(rows,'PartComponentDefinition')
    _require(variant_ref in variants and component_ref in components,'unknown part variant or component')
    instances=_table(rows,'MechPartInstance')
    attached=[i for i in instances.values() if i.get('component_ref')==component_ref]
    _require(all(i.get('variant_ref')==variant_ref for i in attached),'component is installed with a different part variant')
    component=components[component_ref];units=component.get('shape_units')
    _require(units in _UNIT_MM,'unsupported component units')
    _require(isinstance(representations,list) and representations,'representations must be nonempty')
    names=[r.get('id') for r in representations];_require(all(isinstance(n,str) and n for n in names) and len(names)==len(set(names)),'representation IDs missing or duplicated')
    result=[]
    for raw in representations:
        rep=copy.deepcopy(raw)
        _require(rep.get('variant_ref')==variant_ref and rep.get('component_ref')==component_ref,'representation part variant/component mismatch')
        kind=rep.get('kind');_require(kind in ('composed-field','native-cad','mesh'),'unsupported representation kind')
        _require(rep.get('units') in _UNIT_MM,'unsupported representation units')
        q=rep.get('qualification',{})
        _require(all(isinstance(q.get(k),str) and q[k].strip() for k in ('geometry_model','status')),'qualification model/status required')
        _require(q.get('coverage') in ('whole-part','thread-profile-region','test-coupon'),'explicit coverage required')
        _require(isinstance(q.get('limits'),list) and q['limits'] and all(isinstance(s,str) and s for s in q['limits']),'qualification limits required')
        _require('equivalent_to' not in rep,'alternative equivalence cannot be inferred or asserted by this adapter')
        for evidence in q.get('evidence',[]):_file(root,evidence)
        path=_file(root,rep['asset']);frame=rep.get('frame',{})
        _require(isinstance(frame.get('basis'),str) and frame['basis'].strip(),'frame evidence basis required')
        if frame.get('coordinates')=='component-local':
            _require(frame.get('transform_policy')=='scale-then-rigid','local transform policy must be explicit')
            _rigid(frame.get('to_component'))
        elif frame.get('coordinates')=='world':
            _require(kind=='mesh' and frame.get('transform_policy')=='world-mesh-identity' and frame.get('to_component') is None,'world data requires mesh identity policy, no local reapplication')
            inst=_table(rows,'MechPartInstance').get(rep.get('instance_ref'))
            _require(inst is not None and inst['variant_ref']==variant_ref and inst['component_ref']==component_ref,'world mesh requires matching installed instance')
            pose=json.loads(inst['placement_json']);_require(pose.get('origin')==[0,0,0] and pose.get('rotation')==[1,0,0,0],'world mesh instance must be identity')
        else:raise ValueError('frame coordinates must be component-local or world')
        if kind=='composed-field':
            _require(frame['coordinates']=='component-local','composed field requires explicit local frame')
            _require(not component.get('shape_ref'),'composed field cannot coexist with a misleading canonical blank shape_ref')
            rep['field_binding']=_final_field(path,rep)
        elif kind=='native-cad':
            fmt=rep['asset'].get('format');_require(fmt in ('FreeCAD','STEP'),'native format must be FreeCAD or STEP')
            if fmt=='FreeCAD':
                with zipfile.ZipFile(path) as z:tree=ET.fromstring(z.read('Document.xml'))
                objects={o.attrib.get('name'):o.attrib.get('type','') for o in tree.find('Objects')}
                _require(rep.get('object_ref') in objects,'native FreeCAD object_ref not found')
                _require(objects[rep['object_ref']].startswith(('Part::','PartDesign::','App::Part')),'native object is not a supported geometry object')
        else:_require(rep['asset'].get('format') in ('STL','PLY','NPZ'),'explicit supported mesh format required')
        rep['unit_scale_to_component']=_UNIT_MM[rep['units']]/_UNIT_MM[units]
        rep['qualification_verification']='Caller-stated qualification retained; adapter checks identity, asset hash, declared units/frame and field dependency structure only.'
        rep['automatic_substitution_allowed']=False
        result.append(rep)
    return {'schema':SCHEMA,'variant_ref':variant_ref,'component_ref':component_ref,'component_units':units,'variant_component_binding_basis':'Explicit opt-in pairing; matching installed instances cross-checked when present','representations':result,'canonical_rows_mutated':False,'interchangeability_assessed':False,'selection_policy':'Explicit caller selection by geometry_model, coverage, units/frame and qualification. Availability alone never authorizes substitution.','limits':['No geometry equivalence, topology quality, contact/fit, manufacturing tolerance, material or physics certification.',
            'Native/mesh units are caller-declared; formats such as STL do not encode them. No CAD-kernel evaluation is performed.','Whole-part native/mesh geometry must not be silently replaced by a partial/basic thread-profile field.','World-space assets are instance-scoped; source pose must not be applied again.']}
