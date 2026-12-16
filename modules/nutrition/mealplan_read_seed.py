"""
@module nutrition.mealplan_read_seed

The meal-plan view pages (Today / Cook now / Shopping trip / Weekly review) read their panels through solutions, not
through the /api/mealplanning/* doors (Dustin 2026-12-09: no custom APIs where a no-code equivalent can serve; the
doors go once the pages are proven on these). One solution per read analysis: DirectInvocation -> AnalysisCall ->
ReturnValue, inputs passed by name - the same shape as mech's `mech-run-*` solutions. A page panel reads one with the
generic data path `solution:<name>?input=value` (cpc A3).
"""
import json

from polariNoCode import graph_builder as gb


def read_solution(name, analysis, params, description):
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall',
                {'analysis': analysis, 'params': {p: gb.var_src(p) for p in params}, 'resultVariable': 'result'},
                outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({
                'description': description,
                'inputs': [{'name': p, 'required': False, 'description': meaning} for p, meaning in params.items()],
                'returns': [{'name': 'result', 'description': 'the analysis payload (what the door answered)'}],
                'executionRights': 'invoker'}),
            'category': ''}


def path(name, **inputs):
    """`solution:<name>?k=v` for a page panel; `{object}`-style placeholders pass through unescaped."""
    q = '&'.join('%s=%s' % (k, v) for k, v in inputs.items() if v is not None)
    return 'solution:%s%s' % (name, ('?' + q) if q else '')


def panel_problems(panels, solutions, analyses):
    """For a page's api-structured-panels: every path is `solution:<name>?..`, that solution is seeded, it calls a
    seeded analysis whose callable_ref resolves, and every input the panel passes is one the solution declares.
    Returns the list of problems ([] = all panels read through no-code rows)."""
    import importlib
    from urllib.parse import parse_qsl
    sols = {s['name']: s for s in solutions}
    ans = {a['name']: a for a in analyses}
    out = []
    for it in panels:
        p = it['componentProps']['inputs']['path']
        if not p.startswith('solution:'):
            out.append('%s reads %s, not a solution' % (it['id'], p))
            continue
        name, _, q = p[len('solution:'):].partition('?')
        sol = sols.get(name)
        if sol is None:
            out.append('%s: solution %s not seeded' % (it['id'], name))
            continue
        graph = json.loads(sol['definition'])
        calls = [s for s in json.dumps(graph).split('"analysis": "')[1:]]
        aname = calls[0].split('"', 1)[0] if calls else ''
        a = ans.get(aname)
        if a is None:
            out.append('%s: %s calls analysis %r, not seeded' % (it['id'], name, aname))
            continue
        mod, _, fn = a['callable_ref'].partition(':')
        try:
            if not callable(getattr(importlib.import_module(mod), fn)):
                raise AttributeError(fn)
        except Exception as e:                             # noqa: BLE001
            out.append('%s: %s does not resolve (%s)' % (it['id'], a['callable_ref'], e))
            continue
        declared = {i['name'] for i in json.loads(sol['contract_json'])['inputs']}
        extra = [k for k, _ in parse_qsl(q.split('#')[0]) if k not in declared]
        if extra:
            out.append('%s: inputs %s not declared by %s' % (it['id'], extra, name))
    return out
