"""Revision-bound source slider datums and ideal motion, not contact qualification.

Uses the existing rigid-frame utilities, joint/interface writer and labeled DOF
solver. The envelope interval means only axial containment of the whole carriage;
it is not rated travel, ball engagement, retainer clearance or collision-free motion.
"""
import copy
import hashlib
import json
import math
from types import SimpleNamespace
from .ideal_frame_constraints import ident,mul,inv,manager
from .representation_bindings import _rigid

VERSION='source-slider-datums-1'


def require(condition,message):
    if not condition:raise ValueError(message)


def number(value):
    require(not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value),'Finite numeric value required')
    return float(value)


def bounds(value):
    require(isinstance(value,list) and len(value)==3,'Three bound intervals required')
    for pair in value:
        require(isinstance(pair,list) and len(pair)==2,'Bound interval required')
        require(number(pair[0])<number(pair[1]),'Nonempty ordered interval required')
    return value


def translation(z):
    result=ident();result[2][3]=number(z);return result


def build(measured):
    """Consume source-hashed native measurements in the rail local frame."""
    from mech.custom.joint_interface import interface_spec
    from mech.custom.dof_solver import solve_dof
    m=copy.deepcopy(measured);rail=m['rail'];carriage=m['carriage']
    for b in [rail,carriage]:
        require(isinstance(b['instance_ref'],str) and b['instance_ref'],'Source occurrence identity required')
        digest=b['local_native']['asset']['sha256']
        require(isinstance(digest,str) and len(digest)==64 and all(c in '0123456789abcdef' for c in digest),'Source hash required')
        _rigid(b['local_native']['to_source_world'])
    require(rail['instance_ref']!=carriage['instance_ref'],'Distinct rail/carriage required')
    require(m['rail_solids']==1 and m['carriage_solids']>=1,'Native source solids required')
    rb=bounds(m['rail_bounds_mm']);cb=bounds(m['carriage_in_rail_bounds_mm'])
    require(rb[2][1]-rb[2][0]>max(rb[0][1]-rb[0][0],rb[1][1]-rb[1][0]),'Rail extrusion must be local Z')
    lo=rb[2][0]-cb[2][0];hi=rb[2][1]-cb[2][1]
    require(lo<=0<=hi,'Source carriage must be axially contained at q=0')
    tr=rail['local_native']['to_source_world'];tc=carriage['local_native']['to_source_world']
    relative=mul(inv(tr),tc)
    # Independent measured transform is checked, preventing mixed-source bounds.
    observed=m['relative_matrix']
    require(isinstance(observed,list) and len(observed)==16,'Measured relative frame required')
    require(max(abs(number(observed[i*4+j])-relative[i][j]) for i in range(4) for j in range(4))<1e-7,'Measured carriage frame differs from source bindings')
    fr=translation((cb[2][0]+cb[2][1])/2);fc=mul(inv(relative),fr)
    name='source-slider-'+str(rail['source_pd'])
    assembly=dict(name=name,node_ref=name+'-node',ground_instance=rail['instance_ref'])
    instances={b['instance_ref']:dict(name=b['instance_ref'],assembly_ref=name,component_ref=b['component_ref'],variant_ref=b['variant_ref'],quantity_role='body',quantity=1) for b in [rail,carriage]}
    joint=dict(name=name+'-joint',assembly_ref=name,kind='slider',instance_a=rail['instance_ref'],instance_b=carriage['instance_ref'],feature_a=name+'-rail-axis',feature_b=name+'-carriage-axis',interface_ref=name+'-interface',dof_json='["tz"]',limits_json='{}',fastener_refs_json='[]',valid=True,notes='Ideal source-pose slider assumption only; operating limits/retention/contact unqualified.')
    features={}
    for side,b,frame,role in [('a',rail,fr,'channel'),('b',carriage,fc,'rider')]:
        key=joint['feature_'+side]
        features[key]=dict(name=key,variant_ref=b['variant_ref'],kind='rail',key=name+'-matched-pair',role=role,
            origin_json=json.dumps([frame[i][3] for i in range(3)]),axis_json=json.dumps([frame[i][2] for i in range(3)]),
            dims_json=json.dumps(dict(reference_only=True,frame_matrix=frame)),dof_free_json='["tz"]',basis='derived',
            notes='Source-pose ideal axis datum; not a measured bearing contact or interchangeable carriage interface.')
    interface=interface_spec(joint,assembly,instances,features)
    rows=dict(MechAssembly=[assembly],MechPartInstance=list(instances.values()),MechFeature=list(features.values()),MechJoint=[joint],InterfaceDefinition=[interface])
    dof=solve_dof(SimpleNamespace(**assembly),manager(rows))
    require(dof['ok'] and dof['assembly_mobility']==1,'Existing solver did not return one ideal DOF')
    identity=dict(version=VERSION,measurement=m)
    revision=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    return dict(schema='polari.source-slider-datums.v1',version=VERSION,revision=revision,source_measurement=m,
        rail_joint_frame=fr,carriage_joint_frame=fc,world_axis=[tr[i][2] for i in range(3)],
        source_q_mm=0,axial_containment_interval_mm=[lo,hi],operating_limits_mm=None,
        equations=dict(carriage_pose='T_C(q) = T_R * TransZ(q) * inverse(T_R) * T_C(0)',
            frame_constraint='inverse(T_R*F_R) * T_C(q)*F_C = TransZ(q)',
            containment='rail_min - carriage_min <= q <= rail_max - carriage_max'),
        rows=rows,rows_scope='Isolated labeled-DOF fixture only; source-world poses are explicit in source_measurement. Not a canonical assembly import.',dof_result=dof,qualification=dict(ideal_kinematics_only=True,physical_fit=False,collision_free_travel=False,
            contact=False,retention=False,paired_carriages_interchangeable=False),
        baseline_overlap_mm3=number(m['source_common_mm3']))


def validate(definition):
    expected=build(definition['source_measurement'])
    require(definition==expected,'Slider definition or source revision changed; rebuild before evaluation')


def pose(definition,q):
    """Return source-world carriage transform for an ideal displacement in mm."""
    validate(definition)
    q=number(q);lo,hi=definition['axial_containment_interval_mm']
    require(lo<=q<=hi,'Displacement outside geometric axial containment interval')
    m=definition['source_measurement'];tr=m['rail']['local_native']['to_source_world'];tc=m['carriage']['local_native']['to_source_world']
    return mul(mul(mul(tr,translation(q)),inv(tr)),tc)


def residual(definition,carriage_world,q):
    validate(definition)
    _rigid(carriage_world);q=number(q)
    tr=definition['source_measurement']['rail']['local_native']['to_source_world']
    actual=mul(inv(mul(tr,definition['rail_joint_frame'])),mul(carriage_world,definition['carriage_joint_frame']))
    expected=translation(q)
    return dict(transverse_mm=math.hypot(actual[0][3],actual[1][3]),axial_error_mm=abs(actual[2][3]-q),
        rotation_max=max(abs(actual[i][j]-expected[i][j]) for i in range(3) for j in range(3)))
