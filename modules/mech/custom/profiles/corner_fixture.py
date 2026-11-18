"""Opt-in two-beam ideal kinematic fixture, not a fastening design.

CLI: python -m mech.custom.profiles.corner_fixture --output PATH
Only the named output file is written; no runtime manager mutation.
"""
import argparse
import json
import math
from pathlib import Path
from types import SimpleNamespace
from .makerbeam_xl import opt_in_rows, profile_spec

NAME='makerbeam-xl-nop-corner-ideal'
ASSUMPTION=('Ideal fixed constraint assumed for kinematic demonstration only; no bolt, '
            'nut, preload, friction, physical retention or load capacity model. NopSCADlib '
            'profile abstraction is not exact Voron/vendor geometry. Contact references '
            'are datum frames, not a verified touching material surface at the slot opening.')

def _j(x):return json.dumps(x,sort_keys=True,allow_nan=False)


def fixture_rows():
    from mech.custom.joint_interface import interface_spec
    rows=opt_in_rows(200)
    variant=rows['MechPartVariant'][0]['name']
    second=opt_in_rows(100)
    variant_b=second['MechPartVariant'][0]['name']
    rows['MechPartVariant']+=second['MechPartVariant']
    rows['MechFeature']+=second['MechFeature']
    components=[dict(name=NAME+'-component-'+s,display_name='Beam '+s,
                     material_ref='',shape_ref='',shape_units='mm',quantity=1,
                     notes=ASSUMPTION) for s in ['A','B']]
    node=dict(name=NAME+'-node',members_json=_j([dict(ref=c['name'],kind='component',quantity=1) for c in components]),notes=ASSUMPTION)
    asm=dict(name=NAME,kind='frame',node_ref=node['name'],ground_instance=NAME+'-A',
             parameters_json=_j({'assumption':ASSUMPTION,'beam_lengths_mm':{'A':200,'B':100},'slot_axial_position_mm':100,
                                 'profile_source':profile_spec(200)['source']}),notes=ASSUMPTION)
    poses=[{'origin':[0,0,0],'rotation':[1,0,0,0],'placement_basis':'given'},
           {'origin':[7.5,0,100],'rotation':[math.sqrt(.5),0,math.sqrt(.5),0],'placement_basis':'given'}]
    instances=[dict(name=NAME+'-'+s,assembly_ref=NAME,variant_ref=variant if s=='A' else variant_b,
                    component_ref=c['name'],placement_json=_j(p),quantity_role='body',quantity=1,
                    notes=ASSUMPTION) for s,c,p in zip(['A','B'],components,poses)]
    # Dedicated theoretical reference faces keep slot/end classification distinct
    # from an assertion that a physical channel and bare end form a fixed joint.
    features=[]
    for side,origin,normal in [('A',[7.5,0,100],[1,0,0]),('B',[0,0,0],[0,0,-1])]:
        feature_variant=variant if side=='A' else variant_b
        features.append(dict(name=feature_variant+':ideal-corner-'+side,variant_ref=feature_variant,
                             kind='face',key='ideal-fixture:makerbeam-xl-nop-corner',role='plane',
                             origin_json=_j(origin),axis_json=_j(normal),extent_mm=-1,
                             dims_json=_j({'reference_only':True,'normal':normal}),
                             dof_free_json='["tx","ty","rz"]',basis='knob',notes=ASSUMPTION))
    rows['MechFeature']+=features
    for v in rows['MechPartVariant']:
        v['interfaces_json']=_j([f['name'] for f in rows['MechFeature'] if f['variant_ref']==v['name']])
    joint=dict(name=NAME+'-fixed',assembly_ref=NAME,kind='fixed',instance_a=instances[0]['name'],
               instance_b=instances[1]['name'],feature_a=features[0]['name'],feature_b=features[1]['name'],
               interface_ref=NAME+'-interface',dof_json='[]',limits_json='{}',preload_json='{}',
               fastener_refs_json='[]',valid=True,notes=ASSUMPTION)
    interface=interface_spec(joint,asm,{i['name']:i for i in instances},{f['name']:f for f in features})
    rows.update(PartComponentDefinition=components,CompositionNode=[node],MechAssembly=[asm],
                MechPartInstance=instances,MechJoint=[joint],InterfaceDefinition=[interface])
    return rows


def manager_from_rows(rows):
    return SimpleNamespace(objectTables={k:{r['name']:SimpleNamespace(**r) for r in values} for k,values in rows.items()})


def world_reference(instance,feature):
    """Quaternion rigid transform; permits independent geometric checks."""
    pose=json.loads(instance['placement_json']);q=pose['rotation'];w=q[0];v=q[1:]
    def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
    def rotate(p):
        t=[2*x for x in cross(v,p)];c=cross(v,t)
        return [p[i]+w*t[i]+c[i] for i in range(3)]
    point=rotate(json.loads(feature['origin_json']))
    return {'origin_mm':[point[i]+pose['origin'][i] for i in range(3)],
            'normal':rotate(json.loads(feature['axis_json']))}


def fixture_report(rows=None):
    from mech.custom.analyses import assembly_dof
    rows=fixture_rows() if rows is None else rows
    by_feature={r['name']:r for r in rows['MechFeature']}
    joint=rows['MechJoint'][0]
    refs=[world_reference(inst,by_feature[joint['feature_'+side]]) for side,inst in zip(['a','b'],rows['MechPartInstance'])]
    separation=math.dist(refs[0]['origin_mm'],refs[1]['origin_mm'])
    dot=sum(a*b for a,b in zip(refs[0]['normal'],refs[1]['normal']))
    return {'schema':'polari.ideal-corner-fixture.v1','assumption':ASSUMPTION,'rows':rows,
            'contact_reference_frames':refs,'reference_separation_mm':separation,'normal_dot':dot,
            'analysis_definition':'mech-assembly-dof','analysis_callable':'mech.custom.analyses.assembly_dof',
            'dof_report':assembly_dof(manager_from_rows(rows),assembly=NAME),
            'limits':['DOF engine counts labeled axes/rigid groups; not a geometric rank or load test.',
                      'Contact datum alignment alone is not physical mating/retention validation.']}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);args=parser.parse_args()
    path=Path(args.output);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(fixture_report(),indent=2,allow_nan=False)+'\n')

if __name__=='__main__':main()
