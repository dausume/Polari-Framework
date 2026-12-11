"""
@cross-cutting
@module materialsScience.material_routes

Localizable-material candidates and their make / refine / buy routes as ROWS (Dustin 2026-12-10: Claude takes over
the integration of Codex's Dec 9 localizable-materials catalogue, "just go ahead and start doing those yourself").
They replace the JSON file materialsScience/data/localizable_materials.json, which `localizable_routes.py` read at call
time. That old module stays until this one passes the parity selftest (keep-old-code rule).

  LocalizableMaterialCandidate   one candidate FAMILY for a part role (not a recipe): its elements, part roles,
                                 tech-node refs, process gates, qualification tests, OSE references and status
                                 fields. It hangs off a material family row (mfr-1) through family_ref.
  MaterialRoute                  one route outline toward a candidate: origin raw / recycled / commercial-feedstock
                                 (D-orl-2). steps_json holds the ordered step chain (mfr-5, route_chains_seed);
                                 refine steps name RefinementProcess rows (mfr-4). Every route stays unknown /
                                 unverified / not costed until evidence says otherwise; route_chains checks the chain.

Abundance is NOT stored here. It is read from ElementAvailabilityMetric (CRC 97th ed., the scorecard's source) and
ElementSourcingTier, so the catalogue and the scorecard cannot disagree.

The two analyses are read-only (`@read_only`), so their solutions run lease-free. The honesty rules of Codex's
original are kept as written:
  - unknown never becomes zero;
  - evidence counts only for the named route and condition;
  - cost is per accepted part with every term present;
  - a tech node existing is not proof that its equipment works.
"""
import json
import math

from objectTreeDecorators import treeObject, treeObjectInit
from polariNoCode.analysis_calls import read_only

ORIGINS = ('raw', 'recycled', 'commercial-feedstock')


class LocalizableMaterialCandidate(treeObject):
    """What it is: A CANDIDATE MATERIAL FAMILY FOR SOME PART ROLES, with what must be proven before it is used."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', family_ref: str = '', elements_json: str = '[]',
                 part_roles_json: str = '[]', tech_node_refs_json: str = '[]', process_gates_json: str = '[]',
                 qualification_tests_json: str = '[]', ose_reference_urls_json: str = '[]',
                 existing_reference: str = '', performance_status: str = 'unqualified',
                 affordability_status: str = 'not costed', open_route_status: str = 'unverified',
                 end_of_life_status: str = 'route-specific assessment required', basis: str = '', source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                                    #: the candidate id, e.g. 'aluminium-stock-and-conductor'
        self.display_name = display_name
        self.family_ref = family_ref                        #: a MaterialsScienceMaterial family row ('' = none yet)
        self.elements_json = elements_json                  #: element symbols the family may contain (alternatives too)
        self.part_roles_json = part_roles_json
        self.tech_node_refs_json = tech_node_refs_json      #: TechNode names; resolved live at read time
        self.process_gates_json = process_gates_json        #: what must be established (text, each one a gate)
        self.qualification_tests_json = qualification_tests_json
        self.ose_reference_urls_json = ose_reference_urls_json
        self.existing_reference = existing_reference
        self.performance_status = performance_status
        self.affordability_status = affordability_status
        self.open_route_status = open_route_status
        self.end_of_life_status = end_of_life_status
        self.basis = basis
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


class MaterialRoute(treeObject):
    """What it is: ONE WAY TO GET A CANDIDATE MATERIAL: from raw sources, from recycling, or from bought feedstock."""

    @treeObjectInit
    def __init__(self, name: str = '', candidate_ref: str = '', origin: str = '', outline: str = '',
                 status: str = 'candidate, not demonstrated', steps_json: str = '[]', feasibility: str = 'unknown',
                 openness: str = 'unverified', cost_status: str = 'not costed', source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                                    #: '<candidate>:<origin>' (the old route id)
        self.candidate_ref = candidate_ref
        self.origin = origin                                #: raw | recycled | commercial-feedstock
        self.outline = outline                              #: the step outline, as text, until mfr-4 processes exist
        self.status = status
        self.steps_json = steps_json                        #: [{stage, text, process?, alternatives?, optional?, feedstock?}] (mfr-5)
        self.feasibility = feasibility                      #: unknown until route-specific evidence passes every gate
        self.openness = openness
        self.cost_status = cost_status
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


# --- gate and cost rules (moved unchanged from Codex's localizable_routes.py, which keeps its copy until retired) ---

COST_KEYS = ('feedstock', 'energy', 'water', 'reagents', 'tooling_amortization', 'labor', 'qa', 'waste_treatment')
GATES = ('feedstock_identity', 'process_control', 'tool_capability', 'output_qualification')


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


# --- reads -------------------------------------------------------------------------------------------------------

def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values())


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _jl(t, d):
    try:
        return json.loads(t) if t else d
    except (TypeError, ValueError):
        return d


def _candidates(manager):
    return sorted(_rows(manager, 'LocalizableMaterialCandidate'), key=lambda r: _g(r, 'name'))


def _routes(manager, candidate=''):
    order = {o: i for i, o in enumerate(ORIGINS)}
    rs = [r for r in _rows(manager, 'MaterialRoute') if not candidate or _g(r, 'candidate_ref') == candidate]
    return sorted(rs, key=lambda r: (_g(r, 'candidate_ref'), order.get(_g(r, 'origin'), 9), _g(r, 'name')))


def route_row(r):
    """The page's route row (the same keys localizable_routes.route_rows produced)."""
    return dict(id=_g(r, 'name'), candidate=_g(r, 'candidate_ref'), origin=_g(r, 'origin'), outline=_g(r, 'outline'),
                feasibility=_g(r, 'feasibility'), openness=_g(r, 'openness'), cost_status=_g(r, 'cost_status'))


def _abundance(manager, symbol):
    """Crustal abundance from the scorecard's own metric rows, plus the element's sourcing tier."""
    from materialsScience.element_sourcing import tier
    m = next((x for x in _rows(manager, 'ElementAvailabilityMetric')
              if _g(x, 'symbol') == symbol and _g(x, 'kind') == 'crustal-abundance'), None)
    t = tier(manager, symbol) or {}
    if m is None:
        return dict(element=symbol, ppm=None, mass_percent=None, tier=t.get('tier', ''), reservoir='Earth crust',
                    basis='no ElementAvailabilityMetric row: not sourced, not zero', source_url='')
    ppm = float(_g(m, 'value'))
    return dict(element=symbol, ppm=ppm, mass_percent=round(ppm / 1e4, 6), tier=t.get('tier', ''),
                reservoir=_g(m, 'reservoir') or 'Earth crust',
                basis='%s (%s); reference estimate, not ore grade or uniform distribution' % (_g(m, 'edition') or _g(m, 'source'),
                                                                                             _g(m, 'year')),
                source_url=_g(m, 'source_url'))


def _technology(manager, refs):
    """The CURRENT dependency closure of the candidate's tech nodes: live TechNode rows first, then the seed. A cycle
    is reported as needing a bootstrap route. Membership is a reference, never proof of working equipment."""
    from techtree.techtree_seed import SEED_TECH_NODES
    ns = {n['name']: n for n in SEED_TECH_NODES}
    for n in _rows(manager, 'TechNode'):
        ns[_g(n, 'name')] = {'name': _g(n, 'name'), 'title': _g(n, 'title'), 'depends_on_json': _g(n, 'depends_on_json', '[]')}
    out, visited = [], set()

    def visit(ref, ancestry):
        if ref in ancestry:
            out.append({'node': ref, 'title': 'Dependency cycle', 'status': 'blocked: needs bootstrap route'})
            return
        if ref in visited:
            return
        visited.add(ref)
        n = ns.get(ref)
        out.append({'node': ref, 'title': n['title'] if n else 'Missing node',
                    'status': 'reference; capability unverified' if n else 'missing'})
        if n:
            for dep in _jl(n.get('depends_on_json', '[]'), []):
                visit(dep, ancestry | {ref})
    for ref in refs:
        visit(ref, set())
    return out


MISSION = ('Localizable Anywhere: crust abundance, processing capability, openness, cost and part qualification are '
           'separate. Research candidates are not certified materials.')


@read_only
def browse(manager=None, candidate='', **_):
    """The candidate list; with `candidate`, its routes, gates, tests, tech prerequisites, abundance and OSE refs."""
    cands = _candidates(manager)
    rows = [dict(id=_g(c, 'name'), roles=', '.join(_jl(_g(c, 'part_roles_json'), [])),
                 elements=', '.join(_jl(_g(c, 'elements_json'), [])), status=_g(c, 'performance_status'),
                 cost_status=_g(c, 'affordability_status'), reference=_g(c, 'existing_reference'),
                 family=_g(c, 'family_ref')) for c in cands]
    result = {'ok': True, 'mission': MISSION, 'candidates': rows, 'routes': [], 'gates': [], 'tests': [],
              'technology': [], 'tools': [], 'abundance': []}
    if not candidate:
        return result
    c = next((x for x in cands if _g(x, 'name') == candidate), None)
    if c is None:
        return {'ok': False, 'error': 'Unknown material candidate', 'candidates': []}
    result['routes'] = [route_row(r) for r in _routes(manager, candidate)]
    result['gates'] = [{'requirement': g, 'status': 'unknown'} for g in _jl(_g(c, 'process_gates_json'), [])]
    result['tests'] = [{'test': t, 'status': 'not qualified'} for t in _jl(_g(c, 'qualification_tests_json'), [])]
    result['tools'] = [{'url': u, 'readiness': 'reference only; design and capability audit required'}
                       for u in _jl(_g(c, 'ose_reference_urls_json'), [])]
    result['abundance'] = [_abundance(manager, e) for e in _jl(_g(c, 'elements_json'), [])]
    result['technology'] = _technology(manager, _jl(_g(c, 'tech_node_refs_json'), []))
    return result


@read_only
def evaluate(manager=None, route_id='', evidence=None, costs=None, **_):
    """Gate-by-gate verdict for one route from explicitly supplied evidence, plus the batch-cost scenario."""
    try:
        r = next((x for x in _routes(manager) if _g(x, 'name') == route_id), None)
        if r is None:
            return {'ok': False, 'error': 'Unknown route'}
        if evidence is not None and not isinstance(evidence, dict):
            raise ValueError('evidence must be an object')
        return {'ok': True, **assess_route(route_row(r), evidence, costs)}
    except (ValueError, TypeError) as exc:
        return {'ok': False, 'error': str(exc)}
