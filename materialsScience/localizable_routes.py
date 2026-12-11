"""Evidence-gated material route screening. No locality, affordability or qualification is inferred.
Research catalog is repository-owned; runtime assessments are explicit scenario inputs.
"""
import json
import math
from pathlib import Path

DATA = Path(__file__).parent / 'data' / 'localizable_materials.json'
COST_KEYS = ('feedstock', 'energy', 'water', 'reagents', 'tooling_amortization', 'labor', 'qa', 'waste_treatment')
GATES = ('feedstock_identity', 'process_control', 'tool_capability', 'output_qualification')


def catalog():
    return json.loads(DATA.read_text())


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(label + ' must be a finite non-negative number')
    return value


def batch_cost(costs=None):
    """Costs in one explicit currency, one batch; no missing-as-zero or assumed yield."""
    if not isinstance(costs, dict):
        return {'status': 'unknown', 'missing': list(COST_KEYS), 'per_accepted_part': None}
    missing = [k for k in (*COST_KEYS, 'recovery_credit', 'accepted_parts', 'currency', 'evidence_ref') if costs.get(k) is None or costs.get(k) == '']
    if missing:
        return {'status': 'unknown', 'missing': missing, 'per_accepted_part': None}
    for k in (*COST_KEYS, 'recovery_credit', 'accepted_parts'):
        _number(costs[k], k)
    if costs['accepted_parts'] <= 0 or int(costs['accepted_parts']) != costs['accepted_parts']:
        raise ValueError('accepted_parts must be a positive integer')
    if not isinstance(costs['currency'], str) or len(costs['currency']) != 3:
        raise ValueError('one three-letter currency required; no conversion inferred')
    gross = sum(costs[k] for k in COST_KEYS)
    if costs['recovery_credit'] > gross:
        raise ValueError('recovery credit exceeds batch cost; account for coproduct business separately')
    return {'status': 'scenario-estimate', 'currency': costs['currency'], 'batch_cost': gross-costs['recovery_credit'],
            'per_accepted_part': (gross-costs['recovery_credit'])/costs['accepted_parts'],
            'evidence_ref': costs['evidence_ref'], 'missing': []}


def assess_route(route, evidence=None, costs=None):
    evidence = evidence or {}
    checks=[]
    for gate in GATES:
        e=evidence.get(gate, {})
        if not isinstance(e, dict):
            raise ValueError('gate evidence must be an object')
        status=e.get('status','unknown')
        if status not in ('pass','fail','unknown'):
            raise ValueError('invalid gate status')
        applicable = e.get('route_id') == route['id'] and e.get('source_ref') and e.get('condition_ref')
        # A measured result on another recipe/material/process cannot qualify this route.
        if status != 'unknown' and not applicable:
            status='unknown'
        checks.append({'gate':gate,'status':status,'source_ref':e.get('source_ref',''),
                       'condition_ref':e.get('condition_ref',''),
                       'reason': 'evidence supplied for this route/condition' if applicable else 'missing route-specific evidence'})
    statuses={x['status'] for x in checks}
    state='fail' if 'fail' in statuses else 'pass' if statuses=={'pass'} else 'unknown'
    return dict(route_id=route['id'], feasibility=state, gates=checks,
                cost=batch_cost(costs), openness='unverified',
                scope='Evidence supplied by caller; pass is limited to the named condition, not independently certified')


def route_rows(candidate):
    return [dict(id=candidate['id']+':'+r['origin'],candidate=candidate['id'],origin=r['origin'],
                 outline=r['outline'],feasibility='unknown',openness='unverified',cost_status='not costed')
            for r in candidate['route_candidates']]


def browse(manager=None, candidate='', **_):
    data=catalog()
    candidates=[dict(id=c['id'],roles=', '.join(c['part_roles']),elements=', '.join(c['elements']),
                     status=c['performance_status'],cost_status=c['affordability_status'],
                     reference=c['existing_reference']) for c in data['candidates']]
    result={'ok':True,'mission':data['mission'],'candidates':candidates,'routes':[], 'gates':[], 'tests':[], 'technology':[], 'tools':[], 'abundance':[]}
    if not candidate:
        return result
    c=next((x for x in data['candidates'] if x['id']==candidate),None)
    if c is None:
        return {'ok':False,'error':'Unknown material candidate','candidates':[]}
    result['abundance']=[dict(element=e, **data.get('element_abundance',{}).get(e,
        {'mass_percent':None,'basis':'not yet sourced in this catalog','reservoir':'Earth crust','source_url':''}))
        for e in c['elements']]
    result.update(routes=route_rows(c),gates=[{'requirement':g,'status':'unknown'} for g in c['process_gates']],
                  tests=[{'test':t,'status':'not qualified'} for t in c['qualification_tests']],
                  tools=[{'url':u,'readiness':'reference only; design and capability audit required'} for u in c['ose_reference_urls']])
    # Resolve CURRENT dependency closure; never present copied tree snapshots as current capability.
    from techtree.techtree_seed import SEED_TECH_NODES
    live=getattr(manager,'objectTables',{}).get('TechNode',{}) if manager else {}
    ns={n['name']:n for n in SEED_TECH_NODES}
    for n in live.values() if isinstance(live,dict) else live:
        ns[n.name]={'name':n.name,'title':n.title,'depends_on_json':n.depends_on_json}
    visited=set()
    def visit(ref, ancestry):
        if ref in ancestry:
            result['technology'].append({'node':ref,'title':'Dependency cycle','status':'blocked: needs bootstrap route'})
            return
        if ref in visited:return
        visited.add(ref);n=ns.get(ref)
        result['technology'].append({'node':ref,'title':n['title'] if n else 'Missing node','status':'reference; capability unverified' if n else 'missing'})
        if n:
            for dep in json.loads(n.get('depends_on_json','[]')):visit(dep,ancestry|{ref})
    for ref in c['tech_node_refs']:visit(ref,set())
    return result


def evaluate(manager=None, route_id='', evidence=None, costs=None, **_):
    try:
        route=next((r for c in catalog()['candidates'] for r in route_rows(c) if r['id']==route_id),None)
        if not route:return {'ok':False,'error':'Unknown route'}
        if evidence is not None and not isinstance(evidence,dict):raise ValueError('evidence must be an object')
        return {'ok':True,**assess_route(route,evidence,costs)}
    except (ValueError,TypeError) as exc:
        return {'ok':False,'error':str(exc)}
