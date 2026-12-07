"""Replay assembly planning states without claiming physical completion.

Contract v1 uses explicit facts, operation dependencies and evidence gates. It
does not mutate a Polari manager or invent a second bill of materials. References
bind to a separately supplied assembly and its MechPartInstance records.
"""
import copy
import math

SCHEMA = 'polari.assembly-process.v1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value, name):
    require(isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value), name + ' must be finite numeric')
    return value


def screw_motion(pair, angle_rad):
    """Prescribed travel from an explicitly referenced zero engagement pose.

    z is measured along the pair's declared positive axis. Right handed rotation
    is positive about that axis. This is kinematics, not friction/preload physics.
    """
    finite(angle_rad, 'angle_rad')
    a, b = pair['external'], pair['internal']
    from mech.custom.threads.metric_basic import engagement_kinematics
    kinematics = engagement_kinematics(a, b, angle_rad, units='rad')
    require(bool(pair['axis_frame_ref']) and bool(pair['zero_pose_ref']),
            'explicit axis frame and zero pose references required')
    lo, hi = pair['travel_interval_mm']
    finite(lo, 'travel minimum'); finite(hi, 'travel maximum')
    require(lo <= hi, 'reversed travel interval')
    z = kinematics['axial_advance_mm']
    require(lo <= z <= hi, 'travel exceeds declared engagement interval')
    return {'angle_rad': angle_rad, 'travel_mm': z,
            'axis_frame_ref': pair['axis_frame_ref'], 'zero_pose_ref': pair['zero_pose_ref'],
            'mode': 'prescribed screw kinematics',
            'fit_verified': False, 'preload_n': None, 'torque_nm': None}


def validate(recipe):
    require(recipe['schema'] == SCHEMA, 'unsupported process schema')
    require(bool(recipe['assembly_ref']), 'assembly reference required')
    parts = set(recipe['part_refs'])
    require(len(parts) == len(recipe['part_refs']), 'duplicate part references')
    if 'tool_refs' in recipe:
        tools = recipe['tool_refs']
        require(isinstance(tools, list) and all(isinstance(t, str) and t.strip() for t in tools),
                'tool catalog must be a list of names')
        require(len(tools) == len(set(tools)), 'duplicate tool names')
    operations = recipe['operations']
    ids = [op['id'] for op in operations]
    require(len(ids) == len(set(ids)), 'duplicate operation ids')
    seen = set()
    for op in operations:
        require(set(op['requires']) <= seen, 'missing, cyclic or out-of-order prerequisite')
        require(set(op['part_refs']) <= parts, 'unknown part reference')
        require(isinstance(op['preconditions'], dict) and isinstance(op['effects'], dict),
                'state facts must be mappings')
        require(bool(op['evidence']), 'operation evidence required')
        require(op['kind'] in ('prepare', 'insert', 'position', 'engage', 'inspect', 'close', 'remove'),
                'unknown operation kind')
        if 'tool_use' in op:
            use = op['tool_use']
            require(isinstance(use, dict), 'tool_use must be a mapping')
            require(use.get('method') in ('hand', 'tool'), 'unknown assembly method')
            refs = use.get('tool_refs')
            require(isinstance(refs, list) and all(isinstance(ref, str) and ref for ref in refs),
                    'tool references must be named')
            require(len(set(refs)) == len(refs) and set(refs) <= set(recipe.get('tool_refs', [])),
                    'unknown or duplicate tool reference')
            require(bool(refs) == (use['method'] == 'tool'), 'tool selection differs from method')
            for field in ('approach', 'workholding', 'acceptance'):
                require(isinstance(use.get(field), str) and bool(use[field].strip()),
                        'missing tool-use ' + field)
        if 'motion' in op:
            require(op['motion']['kind'] == 'screw', 'unsupported motion')
            screw_motion(op['motion']['pair'], op['motion']['angle_rad'])
        seen.add(op['id'])
    return recipe


def replay(recipe, selected=None, verified_evidence=()):
    """Return planning states; unverified geometry gates fail closed.

    A manual instruction is enough to plan an operation. A recipe may additionally
    require evidence IDs (clearance reports, fit measurements) before replay. The
    caller must supply verified IDs; this API does not validate the reports itself.
    """
    validate(recipe)
    by_id = {op['id']: op for op in recipe['operations']}
    selected = list(by_id) if selected is None else list(selected)
    facts = copy.deepcopy(recipe['initial_facts'])
    done, states = set(), []
    for name in selected:
        require(name in by_id, 'unknown operation ' + name)
        require(name not in done, 'operation already completed ' + name)
        op = by_id[name]
        require(set(op['requires']) <= done, 'prerequisite not completed: ' + name)
        for fact, value in op['preconditions'].items():
            require(fact in facts and facts[fact] == value, 'precondition failed: ' + fact)
        require(set(op.get('required_evidence', [])) <= set(verified_evidence),
                'physical evidence missing: ' + name)
        motion = None
        if 'motion' in op:
            motion = screw_motion(op['motion']['pair'], op['motion']['angle_rad'])
        facts.update(copy.deepcopy(op['effects']))
        done.add(name)
        states.append({'operation_id': name, 'facts': copy.deepcopy(facts),
                       'motion': motion, 'status': 'planned-state',
                       'physical_completion_verified': False})
    return {'schema': SCHEMA, 'assembly_ref': recipe['assembly_ref'], 'states': states,
            'completed_plan_operations': sorted(done), 'final_facts': facts}
