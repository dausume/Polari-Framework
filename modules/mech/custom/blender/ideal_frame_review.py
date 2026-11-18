"""Separate ideal13 fixture overview; source meshes and physical gates stay frozen."""
import json,sys,importlib
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from build_scenes import setup,material,curve
from engineering_display import caption,frozen_inventory,write
ROOT=Path.home()/'collab/chassis-20261118';SOURCE=ROOT/'ideal-frame-constraints';OUT=ROOT/'econ-ideal-frame';NATIVE=OUT/'ideal-frame-overview.blend'
MANIFEST='74c036b9de38bc52e7274786cf7fddf513b83299fc23e5ee268371a77394cad9'
SCENARIO='af691196ceb696cad7c26413c686858c71d1a8ca9f82e32de9f78c706ad279cf'
COMMIT='683e3dd715a1282a89c6307a5a43a619a0302f22'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def load():
    assert sha(SOURCE/'MANIFEST.json')==MANIFEST and sha(SOURCE/'SCENARIO.json')==SCENARIO
    files=read(SOURCE/'MANIFEST.json')['files']
    for name,pin in files.items():verified(SOURCE,name,pin)
    data=read(SOURCE/'SCENARIO.json');rows=data['rows'];bindings=data['geometry_bindings']
    assert len(bindings)==len(rows['MechPartInstance'])==len(rows['MechPartVariant'])==13 and len(rows['MechJoint'])==18
    assert len({b['instance_ref'] for b in bindings})==len({b['source_instance_ref'] for b in bindings})==len({b['variant_ref'] for b in bindings})==13
    assert not data['source_mutated'] and not data['physics_ready'] and not data['physical_completion']
    source=read(ROOT/'frame-hardware-rows/ROWS.json');original={b['instance_ref']:b for b in source['geometry_bindings']}
    for b in bindings:
        src=original[b['source_instance_ref']]
        assert b['instance_ref'] not in original and b['source_occurrence_key']==src['source_occurrence_key'] and b['source_pd']==src['source_pd']
        assert b['world_mesh']==src['world_mesh'] and files[b['world_mesh']['path']]==b['world_mesh']['sha256'] and b['placement_policy']=='world-mesh-identity'
        assert b['collision_approved'] is False and b['source_matrix_rowmajor']==src['source_matrix_rowmajor']
    for instance in rows['MechPartInstance']:
        pose=json.loads(instance['placement_json']);assert pose['origin']==[0,0,0] and pose['rotation']==[1,0,0,0]
    provenance=read(OUT/'root-reference/PROVENANCE.json');assert provenance['commit']==COMMIT
    for name,pin in provenance['files'].items():verified(OUT/'root-reference',name,pin)
    sys.path.insert(0,str(OUT/'root-reference'));helper=importlib.import_module('mech.custom.chassis.ideal_frame_constraints')
    assert Path(helper.__file__).resolve().is_relative_to((OUT/'root-reference').resolve())
    pins=data['input_hashes'];rebuilt=helper.build_pinned(ROOT/'frame-hardware-rows/ROWS.json',pins['context'],ROOT/'early-frame-joint-audit/JOINT-AUDIT.json',pins['audit']);assert rebuilt==data
    assessment=helper.assess(data);assert assessment==read(SOURCE/'REPORT.json')['baseline']
    assert assessment['graph']==dict(vertices=13,edges=18,connected_components=1,cycle_rank=6)
    assert assessment['pose_frames_consistent'] and assessment['loop_frames_consistent'] and not assessment['physical_fit_approved']
    assert all(i['free_count']==0 for i in assessment['dof_result']['instances'].values())
    return data,assessment,provenance

def main():
    OUT.mkdir(exist_ok=True);before=frozen_inventory(ROOT);data,assessment,provenance=load();bindings=data['geometry_bindings'];rows=data['rows'];ground=rows['MechAssembly'][0]['ground_instance']
    if '--verify' not in sys.argv and '--render' not in sys.argv:
        bpy.ops.wm.read_factory_settings(use_empty=True);scene=setup('Ideal frame constraint overview',.62,(0,0,.135),(.55,-.65,.5));scene.view_settings.exposure=-1.5
        gray=material('Source beam appearance',(.12,.18,.24),.25,.45);gold=material('Assumed C ground',(.8,.3,.025),.25,.45)
        records=[];centers={};objects={}
        for index,b in enumerate(bindings):
            bpy.ops.import_mesh.stl(filepath=str(SOURCE/b['world_mesh']['path']));o=bpy.context.object;o.name='Ideal beam %02d'%index
            for v in o.data.vertices:v.co*=.001
            o.data.update();o.data.materials.append(gold if b['instance_ref']==ground else gray)
            o['scenario_instance_ref']=b['instance_ref'];o['source_instance_ref']=b['source_instance_ref'];o['binding_json']=json.dumps(b,sort_keys=True)
            o['source_units']='mm';o['mesh_units']='m';o['unit_conversion_count']=1;o['collision_approved']=False;o['assumed_ground']=b['instance_ref']==ground
            records.append(dict(instance_ref=b['instance_ref'],source_instance_ref=b['source_instance_ref'],geometry_digest=digest(o),mesh_sha256=b['world_mesh']['sha256']))
            centers[b['instance_ref']]=[b['source_matrix_rowmajor'][i] for i in (3,7,11)];objects[b['instance_ref']]=o
        edge_mat=material('Ideal graph edge only',(.04,.75,.85),0,.4);features={f['name']:f for f in rows['MechFeature']};edges=[]
        for index,j in enumerate(rows['MechJoint']):
            datum=json.loads(features[j['feature_a']]['origin_json']);assert datum==json.loads(features[j['feature_b']]['origin_json'])
            points=[centers[j['instance_a']],datum,centers[j['instance_b']]]
            o=curve('Ideal edge %02d'%index,points,.55,edge_mat);o['joint_json']=json.dumps(j,sort_keys=True);o['presentation_edge']=True
            o['engineering_datum_mm']=datum;o['physical_contact_point']=False
            edges.append(dict(joint_ref=j['name'],instance_a=j['instance_a'],instance_b=j['instance_b'],points_mm=points))
        caption(scene,'IDEAL rigid fixture: 13 beams / 18 fixed joints / 0 DOF\nGold C beam: assumed external ground | Cyan lines: constraint graph ONLY\nShared datums are arbitrary engineering coordinates, NOT physical contact points\nNo seat, fastener, contact, load or physical-completion certification',.62)
        scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.render.resolution_percentage=75;scene.frame_start=scene.frame_end=1
        for other in list(bpy.data.scenes):
            if other!=scene:bpy.data.scenes.remove(other)
        scene['assessment_json']=json.dumps(assessment,sort_keys=True);scene['scope']='Ideal constraints only; physical gates unchanged'
        bpy.ops.wm.save_as_mainfile(filepath=str(NATIVE))
        write(OUT/'BUILD.json',dict(blend_sha256=sha(NATIVE),scenario_sha256=SCENARIO,manifest_sha256=MANIFEST,root_helper_provenance=provenance,assessment=assessment,ground_instance_ref=ground,records=records,edges=edges,canonical_replacements=0,physical_completion=False))
        print('IDEAL_FRAME_BUILD_PASS',flush=True)
    else:
        build=read(OUT/'BUILD.json');assert sha(NATIVE)==build['blend_sha256'] and build['scenario_sha256']==SCENARIO and build['assessment']==assessment;bpy.ops.wm.open_mainfile(filepath=str(NATIVE))
        if '--verify' in sys.argv:
            objects=[o for o in bpy.data.objects if o.type=='MESH'];assert len(objects)==13
            lookup={b['instance_ref']:b for b in bindings};records={r['instance_ref']:r for r in build['records']}
            assert {o['scenario_instance_ref'] for o in objects}==set(lookup)
            for o in objects:
                b=lookup[o['scenario_instance_ref']];assert json.loads(o['binding_json'])==b and o['source_instance_ref']==b['source_instance_ref']
                assert tuple(o.location)==(0,0,0) and tuple(o.rotation_euler)==(0,0,0) and tuple(o.scale)==(1,1,1)
                assert o['unit_conversion_count']==1 and not o.animation_data and not o.constraints and not o.modifiers
                assert digest(o)==records[b['instance_ref']]['geometry_digest']
                bpy.ops.import_mesh.stl(filepath=str(SOURCE/b['world_mesh']['path']));fresh=bpy.context.object
                for v in fresh.data.vertices:v.co*=.001
                fresh.data.update();assert digest(fresh)==digest(o);bpy.data.objects.remove(fresh,do_unlink=True)
            assert [o['scenario_instance_ref'] for o in objects if o['assumed_ground']]==[ground]
            edges=[o for o in bpy.data.objects if o.get('presentation_edge')];assert len(edges)==18
            joints={j['name']:j for j in rows['MechJoint']};expected={e['joint_ref']:e for e in build['edges']}
            for o in edges:
                joint=json.loads(o['joint_json']);assert joint==joints[joint['name']] and not o['physical_contact_point']
                spline=o.data.splines[0];points=expected[joint['name']]['points_mm'];assert len(spline.points)==len(points)
                for p,xyz in zip(spline.points,points):assert max(abs(p.co[i]*1000-xyz[i]) for i in range(3))<.00003
            write(OUT/'REOPEN.json',dict(passed=True,blend_sha256=sha(NATIVE),build_sha256=sha(OUT/'BUILD.json'),unique_scenario_meshes=13,fresh_mesh_reimports=13,source131_joins=13,distinct_variant_clones=13,metadata_only_joint_edges=18,assumed_ground=ground,pose='world-mesh identity',physical_fit_approved=False))
            print('IDEAL_FRAME_REOPEN_PASS',flush=True)
        if '--render' in sys.argv:
            gate=read(OUT/'REOPEN.json');assert gate['passed'] and gate['blend_sha256']==sha(NATIVE) and gate['build_sha256']==sha(OUT/'BUILD.json')
            bpy.context.scene.render.filepath=str(OUT/'Ideal-frame-overview.png');bpy.ops.render.render(write_still=True)
            print('IDEAL_FRAME_RENDER_PASS',flush=True)
    assert frozen_inventory(ROOT)==before;write(OUT/'FROZEN-PRESERVATION.json',dict(passed=True,files=before))
if __name__=='__main__':main()
