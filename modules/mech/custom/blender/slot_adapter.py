"""Load the root-owned canonical helper and keep presentation timing separate."""
import copy,importlib,importlib.util,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'modules'))


def canonical_helper(path=None):
    name='mech.custom.chassis.slot_loading'
    if path is None:return importlib.import_module(name)
    # Optional unmodified reference file for an isolated consumer worktree.
    importlib.import_module('mech.custom.chassis')
    spec=importlib.util.spec_from_file_location(name,Path(path));module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module);return module


def timeline(contract,helper,evidence):
    ops=contract['recipe']['operations']
    if len(ops)!=2 or ops[0]['kind']!='inspect' or ops[1]['kind']!='insert':raise ValueError('Unsupported operation presentation')
    motion=contract['animation_plan']['bounded_translation'];frames=[]
    for frame in range(1,145):
        u=0 if frame<=24 else (frame-25)/119
        z=motion['start_source_z_mm']+(motion['end_source_z_mm']-motion['start_source_z_mm'])*u
        pose=helper.sample_motion(contract,z,verified_evidence=evidence)
        frames.append(dict(frame=frame,operation_id=ops[0]['id'] if frame<=24 else ops[1]['id'],source_z_mm=z,pose=pose))
    return frames


def refusal_checks(contract,root,helper,evidence):
    passed=[]
    def refuse(name,call):
        try:call()
        except ValueError:passed.append(name);return
        raise ValueError('Negative control accepted: '+name)
    m=contract['animation_plan']['bounded_translation'];z=m['start_source_z_mm']
    refuse('missing-evidence',lambda:helper.sample_motion(contract,z))
    for value in [m['source_z_interval_mm'][0]-.001,m['source_z_interval_mm'][1]+.001,float('nan')]:
        refuse('no-extrapolation-'+str(value),lambda v=value:helper.sample_motion(contract,v,verified_evidence=evidence))
    refuse('roll',lambda:helper.sample_motion(contract,z,verified_evidence=evidence,roll_degrees=3))
    refuse('double-transform',lambda:helper.sample_motion(contract,z,verified_evidence=evidence,apply_source_pose_again=True))
    for name,field,value in [('wrong-units','units','m'),('wrong-frame','coordinates','world'),('path-traversal','path','../outside.stl')]:
        bad=copy.deepcopy(contract);next(b for b in bad['geometry_bindings'] if b['asset']['coordinates']=='local')['asset'][field]=value
        refuse(name,lambda c=bad:helper.validate_contract(c,root))
    return passed
