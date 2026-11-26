"""One Bench design through every assembly engine mech already has, as plain rows.

compile (bench_design) -> process plan -> planning replay (chassis.process) -> DOF count (dof_solver). Nothing here
re-implements a check: each engine runs unchanged and this file only flattens what it returned into table rows the
`/display/mechanical` page lists. Pure: no manager writes, no store writes.
"""
from types import SimpleNamespace

from mech.custom.bench_design import compile_design, ground_basis, process_plan
from mech.custom.chassis.process import replay
from mech.custom.dof_solver import solve_dof

#: The one sentence every result row repeats in its own words: these are counts and plans, never physical evidence.
NOT_PHYSICAL = 'Nominal kinematics and a planned sequence; fit, retention, access and load are not measured.'


def _tables(rows):
    """dof_solver reads rows through `manager.objectTables[cls]`; the compiled design is that shape already."""
    return SimpleNamespace(objectTables={cls: {r['name']: r for r in items} for cls, items in rows.items()})


def _short(name):
    return (name or '').rsplit('/', 1)[-1]


def run(catalog, design):
    """-> {rows, plan, replay, replay_refusal, dof, ground_basis}. A replay refusal (a gate failing closed) is a
    result, not an exception: the page shows WHICH gate refused."""
    rows = compile_design(catalog, design)
    plan = process_plan(rows)
    try:
        replayed, refusal = replay(plan), ''
    except ValueError as exc:
        replayed, refusal = None, str(exc)
    assembly = rows['MechAssembly'][0]
    return {'rows': rows, 'plan': plan, 'replay': replayed, 'replay_refusal': refusal,
            'dof': solve_dof(assembly, _tables(rows)), 'ground_basis': ground_basis(design),
            'ground': _short(assembly.get('ground_instance'))}


def summary_row(design_id, name, revision, result):
    dof, rp = result['dof'], result['replay']
    ops = len(result['plan']['operations'])
    return {'id': design_id, 'name': name, 'revision': revision,
            'occurrences': len(result['rows']['MechPartInstance']), 'joins': len(result['rows']['MechJoint']),
            'ground': result['ground'], 'ground_basis': result['ground_basis'],
            'planned_steps': '%d/%d' % (len(rp['states']) if rp else 0, ops),
            'mobility': dof.get('assembly_mobility') if dof.get('ok') else None,
            'dof_status': 'counted' if dof.get('ok') else 'refused: ' + dof.get('refusal', ''),
            'physically_verified': False}


def check_rows(result):
    """One row per question the assembly engines can answer about the design, with the engine that answered it."""
    dof, rows = result['dof'], result['rows']
    out = [{'check': 'Compiles to mechanical rows', 'result': 'pass',
            'detail': '%d occurrences, %d joins, %d composition nodes' % (
                len(rows['MechPartInstance']), len(rows['MechJoint']), len(rows['CompositionNode'])),
            'engine': 'mech.bench_design.compile_design'},
           {'check': 'Fixed body (ground)', 'result': result['ground'] or 'none',
            'detail': ('named by the design' if result['ground_basis'] == 'named'
                       else 'not named: the first occurrence is used; name a ground on the Bench to choose it'),
            'engine': 'mech.bench_design.ground_occurrence'}]
    if not dof.get('ok'):
        out.append({'check': 'Degrees of freedom', 'result': 'refused', 'detail': dof.get('refusal', ''),
                    'engine': 'mech.dof_solver.solve_dof'})
    else:
        invalid = dof.get('invalid_joints') or []
        out += [{'check': 'Joints valid', 'result': 'pass' if not invalid else 'fail',
                 'detail': '%d of %d joints valid%s' % (dof['valid_joint_count'], dof['joint_count'],
                                                        ''.join('; %s: %s' % (_short(i.get('joint')), i.get('reason', ''))
                                                                for i in invalid)),
                 'engine': 'mech.dof_solver.validate_joint'},
                {'check': 'Assembly mobility', 'result': str(dof['assembly_mobility']),
                 'detail': 'independent joint coordinates left free (nominal; a screw counts until it is tightened)',
                 'engine': 'mech.dof_solver.solve_dof'},
                {'check': 'Under-constrained bodies', 'result': 'none' if not dof['under_constrained'] else 'warning',
                 'detail': '; '.join('%s free %s%s' % (_short(u['instance']), ','.join(u['free']),
                                                       (' - ' + u['why']) if u.get('why') else '')
                                     for u in dof['under_constrained']) or 'every unintended freedom is removed',
                 'engine': 'mech.dof_solver.solve_dof'},
                {'check': 'Over-constrained / redundant / loops', 'result': 'none' if not (
                    dof['over_constrained'] or dof['redundant_pairs'] or dof['loops']) else 'warning',
                 'detail': '%d over-constrained, %d redundant pairs, %d closed loops' % (
                     len(dof['over_constrained']), len(dof['redundant_pairs']), len(dof['loops'])),
                 'engine': 'mech.dof_solver.solve_dof'}]
    rp = result['replay']
    out.append({'check': 'Assembly sequence replays', 'result': 'planned' if rp else 'refused',
                'detail': ('%d of %d operations reach a planned state' % (len(rp['states']), len(result['plan']['operations']))
                           if rp else result['replay_refusal']),
                'engine': 'mech.chassis.process.replay'})
    out.append({'check': 'Physically verified', 'result': 'no', 'detail': NOT_PHYSICAL, 'engine': '-'})
    return out


def step_rows(result):
    ops = {o['name']: o for o in result['rows']['RoutingOperation']}
    states = (result['replay'] or {}).get('states') or []
    by_plan = {op['id']: op for op in result['plan']['operations']}
    out = []
    for i, state in enumerate(states, 1):
        plan_op = by_plan.get(state['operation_id'], {})
        row = ops.get(state['operation_id']) or next((o for o in ops.values() if _short(o['name']) == _short(state['operation_id'])), {})
        out.append({'sequence': i, 'operation': _short(state['operation_id']),
                    'method': row.get('join_method', ''), 'summary': row.get('summary', plan_op.get('summary', '')),
                    'requires': ', '.join(_short(r) for r in plan_op.get('requires', [])),
                    'status': state['status'], 'physically_verified': state['physical_completion_verified']})
    return out


def dof_rows(result):
    dof = result['dof']
    if not dof.get('ok'):
        return []
    parts = {r['name']: r.get('variant_ref', '') for r in result['rows']['MechPartInstance']}
    return [{'occurrence': _short(name), 'part': parts.get(name, ''),
             'group': ', '.join(_short(g) for g in info.get('group') or []),
             'free': ','.join(info.get('free') or []) or 'none', 'free_count': info.get('free_count', 0),
             'unintended': ','.join(info.get('unintended') or []) or 'none', 'ground': bool(info.get('ground'))}
            for name, info in sorted(dof['instances'].items())]
