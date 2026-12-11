"""
@cross-cutting
@module materialsScience.refinement_processes

Refinement process families (arc mfr, slice mfr-4; plan §2, rulings D-mfr-6..9).

Three levels:
  RefinementPhysics         the generic physics / chemistry, no materials named (carbothermic-reduction, remelting,
                            molten-salt-electrolysis, biomining (abstract, D-mfr-8) ...)
   └ RefinementProcess      the physics applied to named inputs -> named outputs, with its window, energy, model and
                            every by-product's closure (D-mfr-9)
       └ RefinementImplementation   an exact machine or method doing it: a ManufacturingCapability / EngineeredItem
                            row, a BiomineSystemDefinition, an equipment class, or "commercial service (buy it)"

These live in the materialsScience core (D-mfr-6) because refinement serves every material. They are separate from
pspp's MaterialProcessDefinition (D-mfr-7): pspp shapes a material, refinement changes which material you have.
The silicon steps of sifet (RefinementStep) are ported here with parity (same numbers, same impurity model output);
the sifet rows stay until the port is accepted (keep-old-code rule).

BYPRODUCT CLOSURE (D-mfr-9): every output with role by-product / waste / emission declares
  treatment  how it is broken down to a non-harmful state ('' = not declared), and
  fate       if it leaks: 'breaks-down' | 'non-harmful' | 'persistent' | '' (not declared).
A by-product with neither a treatment nor a benign fate FAILS closure; one not declared is `undeclared` (unqualified,
never a pass). A failing process stays only with a `warning` (Dustin 2026-12-11, D-ose-3): its closure then reads
`fails-accepted-with-warning`. Limits are process limits, never an emission allowance.
"""
import json

from objectTreeDecorators import treeObject, treeObjectInit

from materialsScience import material_families as mf
from polariNoCode.analysis_calls import read_only

INPUT_ROLES = ('feed', 'reagent', 'catalyst', 'energy-carrier')
OUTPUT_ROLES = ('product', 'by-product', 'waste', 'emission')
CLOSURE_ROLES = ('by-product', 'waste', 'emission')
FATES = ('breaks-down', 'non-harmful', 'persistent', '')
MATURITY = ('concept', 'lab', 'pilot', 'production', 'commercial-only')
MACHINE_KINDS = ('manufacturing-capability', 'engineered-item', 'biomine-system', 'equipment-class',
                 'commercial-service')
_MACHINE_TABLE = {'manufacturing-capability': 'ManufacturingCapability', 'engineered-item': 'EngineeredItem',
                  'biomine-system': 'BiomineSystemDefinition'}


class RefinementPhysics(treeObject):
    """What it is: A GENERIC REFINING PHYSICS OR CHEMISTRY (carbothermic reduction, remelting, electrolysis ...) with
    no material named: its law, model kind, typical window and the engines that can simulate it."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', description: str = '', law: str = '',
                 model_kind: str = '', equation_refs_json: str = '[]', temperature_window_c_json: str = '[]',
                 pressure_window_pa_json: str = '[]', engine_refs_json: str = '[]', pspp_process_ref: str = '',
                 abstract: bool = False, basis: str = 'estimate', source: str = '', decision_ref: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.description = description
        self.law = law                                  #: the reaction / physical law, as text
        self.model_kind = model_kind                    #: none | partition | scheil | evaporation | ... (sifet kinds)
        self.equation_refs_json = equation_refs_json    #: EquationDefinition names
        self.temperature_window_c_json = temperature_window_c_json
        self.pressure_window_pa_json = pressure_window_pa_json
        self.engine_refs_json = engine_refs_json
        self.pspp_process_ref = pspp_process_ref        #: a MaterialProcessDefinition sharing the physics (D-mfr-7)
        self.abstract = abstract                        #: D-mfr-8: biomining stays abstract for now
        self.basis = basis
        self.source = source
        self.decision_ref = decision_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


class RefinementProcess(treeObject):
    """What it is: ONE PHYSICS APPLIED TO NAMED INPUTS -> NAMED OUTPUTS (a family member such as
    carbothermic-reduction:quartz->mg-si): window, energy, impurity model, maturity, openness and the closure of every
    by-product."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', physics_ref: str = '', chemistry: str = '',
                 inputs_json: str = '[]', outputs_json: str = '[]', grade_in: str = '', grade_out: str = '',
                 temperature_c: float = 0.0, pressure_pa: float = 101325.0, energy_kwh_per_kg: float = 0.0,
                 energy_range_json: str = '[0, 0]', model_kind: str = 'none', model_params_json: str = '{}',
                 maturity: str = 'concept', openness: str = 'unverified', openness_reasoning: str = '',
                 hazards_json: str = '[]', warning: str = '', ported_from: str = '', citations: str = '[]',
                 confidence: str = 'prior', basis: str = 'estimate', source: str = '', decision_ref: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: '<physics>:<input>-><output>'
        self.display_name = display_name
        self.physics_ref = physics_ref
        self.chemistry = chemistry
        #: [{"ref", "kind": material|feedstock|source|text, "role": feed|reagent|catalyst|energy-carrier}]
        self.inputs_json = inputs_json
        #: [{"ref", "kind", "role": product|by-product|waste|emission, "grade", "treatment", "fate"}]
        self.outputs_json = outputs_json
        self.grade_in = grade_in
        self.grade_out = grade_out          #: the grade this process can reach (a limit, plan §2)
        self.temperature_c = temperature_c
        self.pressure_pa = pressure_pa
        self.energy_kwh_per_kg = energy_kwh_per_kg
        self.energy_range_json = energy_range_json
        self.model_kind = model_kind        #: the impurity model (sifet's kinds; apply_step reads these fields)
        self.model_params_json = model_params_json
        self.maturity = maturity
        self.openness = openness
        self.openness_reasoning = openness_reasoning
        self.hazards_json = hazards_json
        self.warning = warning              #: a kept-but-not-ideal process (D-ose-3 pattern)
        self.ported_from = ported_from      #: e.g. 'sifet:RefinementStep:carbothermic-reduction'
        self.citations = citations
        self.confidence = confidence
        self.basis = basis
        self.source = source
        self.decision_ref = decision_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


class RefinementImplementation(treeObject):
    """What it is: AN EXACT MACHINE OR METHOD THAT RUNS ONE REFINEMENT PROCESS (an open machine design, an equipment
    class, a biomining system, or buying the output), with capacity, design licence and microfactory level."""

    @treeObjectInit
    def __init__(self, name: str = '', process_ref: str = '', machine_kind: str = '', machine_ref: str = '',
                 capacity: str = '', microfactory_level: str = '', design_licence: str = '', openness: str = '',
                 measured_json: str = '{}', warning: str = '', basis: str = 'estimate', source: str = '',
                 decision_ref: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name                    #: '<process>@<machine>'
        self.process_ref = process_ref
        self.machine_kind = machine_kind    #: one of MACHINE_KINDS
        self.machine_ref = machine_ref      #: the row name (or the equipment class / service text)
        self.capacity = capacity
        self.microfactory_level = microfactory_level
        self.design_licence = design_licence
        self.openness = openness
        self.measured_json = measured_json
        self.warning = warning
        self.basis = basis
        self.source = source
        self.decision_ref = decision_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


def _js(text, default):
    try:
        v = json.loads(text) if isinstance(text, str) else text
        return default if v is None else v
    except (TypeError, ValueError):
        return None


def _by_name(manager, cls):
    return {mf._g(r, 'name'): r for r in mf._rows(manager, cls)}


def closure(process):
    """D-mfr-9 closure of one process: (status, [per by-product verdicts]).
    status: closed | undeclared | fails | fails-accepted-with-warning | no-by-products."""
    outs = _js(mf._g(process, 'outputs_json', '[]'), []) or []
    rows = []
    for o in outs:
        if o.get('role') not in CLOSURE_ROLES:
            continue
        treat, fate = (o.get('treatment') or '').strip(), o.get('fate') or ''
        if fate in ('breaks-down', 'non-harmful') or (treat and fate != 'persistent'):
            v = 'closed'
        elif treat and fate == 'persistent':
            v = 'closed-by-treatment-only'      # must be captured: a leak would persist
        elif fate == 'persistent' or o.get('fails_closure'):
            v = 'fails'
        else:
            v = 'undeclared'
        rows.append({'output': o.get('ref'), 'role': o.get('role'), 'treatment': treat, 'fate': fate, 'verdict': v})
    if not rows:
        return 'no-by-products', rows
    if any(r['verdict'] == 'fails' for r in rows):
        return ('fails-accepted-with-warning' if mf._g(process, 'warning') else 'fails'), rows
    if any(r['verdict'] == 'undeclared' for r in rows):
        return 'undeclared', rows
    return 'closed', rows


def _endpoint_ok(manager, ref, kind):
    if kind == 'material':
        return mf._core_name(manager, ref) is not None
    if kind == 'feedstock':
        return ref in _by_name(manager, 'MaterialFeedstock')
    return None                                         # source / text: not checkable here


def check_process(manager, process):
    g = lambda k, d='': mf._g(process, k, d)  # noqa: E731
    findings, unchecked = [], []
    phys = _by_name(manager, 'RefinementPhysics')
    if g('physics_ref') not in phys:
        findings.append('physics %r is not a RefinementPhysics row' % g('physics_ref'))
    if g('maturity') not in MATURITY:
        findings.append('maturity %r is not one of %s' % (g('maturity'), ', '.join(MATURITY)))
    ins, outs = _js(g('inputs_json', '[]'), []), _js(g('outputs_json', '[]'), [])
    if ins is None or outs is None:
        findings.append('inputs_json / outputs_json is not valid JSON')
        ins, outs = ins or [], outs or []
    if not any(i.get('role') == 'feed' for i in ins):
        findings.append('no feed input')
    if not any(o.get('role') == 'product' for o in outs):
        findings.append('no product output')
    for side, items, roles in (('input', ins, INPUT_ROLES), ('output', outs, OUTPUT_ROLES)):
        for it in items:
            if it.get('role') not in roles:
                findings.append('%s %r has role %r (one of %s)' % (side, it.get('ref'), it.get('role'), ', '.join(roles)))
            ok = _endpoint_ok(manager, it.get('ref'), it.get('kind', 'text'))
            if ok is False:
                findings.append('%s %s %r does not exist' % (side, it.get('kind'), it.get('ref')))
            elif ok is None and it.get('kind') in ('source', 'text', None):
                unchecked.append('%s %r is %s, not a core row' % (side, it.get('ref'), it.get('kind') or 'text'))
    status, by = closure(process)
    if status == 'fails':
        findings.append('byproduct closure fails (D-mfr-9) and the process carries no warning')
    elif status == 'undeclared':
        unchecked.append('byproduct closure not declared for: ' +
                         ', '.join(b['output'] for b in by if b['verdict'] == 'undeclared'))
    out = {'process': g('name'), 'findings': findings, 'unchecked': unchecked, 'closure': status, 'byproducts': by}
    if g('warning'):
        out['warning'] = g('warning')
    return out


def check_implementation(manager, impl):
    g = lambda k, d='': mf._g(impl, k, d)  # noqa: E731
    findings, unchecked = [], []
    if g('process_ref') not in _by_name(manager, 'RefinementProcess'):
        findings.append('process %r is not a RefinementProcess row' % g('process_ref'))
    kind = g('machine_kind')
    if kind not in MACHINE_KINDS:
        findings.append('machine kind %r is not one of %s' % (kind, ', '.join(MACHINE_KINDS)))
    elif kind in _MACHINE_TABLE:
        table = mf._rows(manager, _MACHINE_TABLE[kind])
        if not table:
            unchecked.append('%s rows not loaded on this instance (module gated out?)' % _MACHINE_TABLE[kind])
        elif g('machine_ref') not in {mf._g(r, 'name') for r in table}:
            findings.append('%s %r does not exist' % (_MACHINE_TABLE[kind], g('machine_ref')))
    elif not g('machine_ref'):
        findings.append('no machine / method named')
    out = {'implementation': g('name'), 'findings': findings, 'unchecked': unchecked}
    if g('warning'):
        out['warning'] = g('warning')
    return out


def as_step(process):
    """A process as the dict sifet's apply_step reads (parity with RefinementStep)."""
    keys = ('name', 'model_kind', 'model_params_json', 'temperature_c', 'pressure_pa', 'energy_kwh_per_kg')
    return {k: mf._g(process, k) for k in keys}


@read_only
def refinement_family(manager, physics='', material='', **_):
    """Physics -> processes -> implementations. Filter by a physics, or by a material (as any input or output)."""
    procs = mf._rows(manager, 'RefinementProcess')
    impls = mf._rows(manager, 'RefinementImplementation')
    out = []
    for ph in sorted(mf._rows(manager, 'RefinementPhysics'), key=lambda r: mf._g(r, 'name')):
        pn = mf._g(ph, 'name')
        if physics and pn != physics:
            continue
        kids = []
        for p in procs:
            if mf._g(p, 'physics_ref') != pn:
                continue
            refs = {i.get('ref') for i in (_js(mf._g(p, 'inputs_json', '[]'), []) or [])
                    + (_js(mf._g(p, 'outputs_json', '[]'), []) or [])}
            if material and material not in refs:
                continue
            kids.append({'process': mf._g(p, 'name'), 'maturity': mf._g(p, 'maturity'), 'closure': closure(p)[0],
                         'warning': mf._g(p, 'warning'),
                         'implementations': sorted(mf._g(i, 'name') for i in impls
                                                   if mf._g(i, 'process_ref') == mf._g(p, 'name'))})
        if kids or not material:
            out.append({'physics': pn, 'abstract': bool(mf._g(ph, 'abstract')), 'processes': kids})
    if physics and not out:
        return {'ok': False, 'refusal': 'no RefinementPhysics named %r' % physics}
    return {'ok': True, 'families': out}


@read_only
def refinement_check(manager, process='', **_):
    """Findings for one process (and its implementations), or every process + implementation."""
    procs = _by_name(manager, 'RefinementProcess')
    impls = mf._rows(manager, 'RefinementImplementation')
    if process:
        if process not in procs:
            return {'ok': False, 'refusal': 'no RefinementProcess named %r' % process}
        r = check_process(manager, procs[process])
        r['implementations'] = [check_implementation(manager, i) for i in impls
                                if mf._g(i, 'process_ref') == process]
        return dict(ok=True, **r)
    pr = [check_process(manager, p) for p in procs.values()]
    ir = [check_implementation(manager, i) for i in impls]
    by_status = {}
    for r in pr:
        by_status.setdefault(r['closure'], []).append(r['process'])
    return {'ok': True, 'processes': len(pr), 'implementations': len(ir),
            'with_findings': [r for r in pr + ir if r['findings']],
            'warnings': [{'row': r.get('process') or r.get('implementation'), 'warning': r['warning']}
                         for r in pr + ir if r.get('warning')],
            'closure': by_status}
