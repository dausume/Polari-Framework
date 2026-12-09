"""Fixed-policy preparation and bounded, resumable geometry enumeration.

All operations use AnalysisDefinition/SolutionDefinition and normal tree rows.
No numeric engineering policy or product evidence is supplied by this module.
The first preparation contract supports flat score bundles and discrete part
choices only. Unsupported policy/domain shapes refuse instead of disappearing.
"""
import hashlib
import inspect
import json
import math

from mech.custom.analyses import _g, _row
from mech.custom.belt_drive import MODEL_REVISION
from mech.mech_belt_basis import MechBeltDriveDefinition, MechBeltSearchSpec, MechBeltSearchRun
from mech.objects.catalog.MechPartVariant import MechPartVariant
from scoring.objects.scoring.ScoreTerm import ScoreTerm
from scoring.objects.scoring.ScoreContext import ScoreContext
from scoring.objects.score_concept.ScoreConcept import ScoreConcept

PREPARATION_REVISION = 'belt-search-preparation-v3'


def _dump(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_dump(value).encode()).hexdigest()


def _json(row, field, kind):
    value = json.loads(_g(row, field))
    if not isinstance(value, kind):
        raise ValueError(f'{field} must contain a {kind.__name__}')
    _dump(value)  # refuse NaN/Infinity, including nested metadata
    return value


def _required(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{label} must be a nonempty string')
    return value


def _finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{label} must be finite numeric data')
    return value


def _fetch(manager, cls, name):
    _required(name, cls.__name__ + ' name')
    row = _row(manager, cls.__name__, name)
    if row is None:
        raise ValueError(f'No {cls.__name__} named {name!r}')
    return row


def _snapshot(row, cls):
    # Constructor fields exclude mutable tree IDs, managers and API internals.
    return {key: _g(row, key, p.default) for key, p in
            inspect.signature(cls.__init__).parameters.items()
            if key not in ('self', 'manager') and p.kind not in
            (inspect.Parameter.VAR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)}


def _policy(manager, spec):
    _required(_g(spec, 'score_revision'), 'score_revision')
    _required(_g(spec, 'policy_provenance'), 'policy_provenance')
    concept = _fetch(manager, ScoreConcept, _g(spec, 'score_concept_ref'))
    if _g(concept, 'levelize') is not False:
        raise ValueError('Fixed engineering policy requires levelize=False')
    if _g(concept, 'aggregation') != 'weighted-mean':
        raise ValueError('Only weighted-mean aggregation is supported')
    if _json(concept, 'subject_names_json', list):
        raise ValueError('Search policy must not select pre-existing subjects')
    weights = _json(concept, 'term_weights_json', list)
    if not weights:
        raise ValueError('Explicit term weights are required')
    terms, seen, total = [], set(), 0.0
    for entry in weights:
        if not isinstance(entry, dict) or set(entry) - {'term', 'weight', 'isPositive'}:
            raise ValueError('Only flat explicit term/weight entries are supported')
        name = _required(entry.get('term'), 'term')
        if name in seen:
            raise ValueError('Duplicate score term: ' + name)
        seen.add(name)
        weight = _finite(entry.get('weight'), 'weight')
        if weight <= 0:
            raise ValueError('Each term needs a positive explicit weight')
        total += weight
        term = _fetch(manager, ScoreTerm, name)
        if not isinstance(_g(term, 'is_positive'), bool) or (
                'isPositive' in entry and not isinstance(entry['isPositive'], bool)):
            raise ValueError('Term direction must be boolean')
        bounds = _json(term, 'normalization_json', dict)
        if set(bounds) != {'method', 'min', 'max'} or bounds['method'] != 'min-max':
            raise ValueError('Each term requires fixed min-max bounds; no pool normalization')
        lo = _finite(bounds['min'], 'normalization min')
        hi = _finite(bounds['max'], 'normalization max')
        if hi <= lo or not math.isfinite(hi - lo):
            raise ValueError('Normalization max must exceed min with finite span')
        _required(_g(term, 'provenance_id'), 'term provenance_id')
        terms.append(_snapshot(term, ScoreTerm))
    if not math.isfinite(total):
        raise ValueError('Total weight must be finite')
    contexts = {}

    def visit(name, path=()):
        _required(name, 'context name')
        if name in path:
            raise ValueError('ScoreContext parent cycle')
        if name in contexts:
            return
        row = _fetch(manager, ScoreContext, name)
        _json(row, 'value_json', dict)
        parent = _g(row, 'parent_name')
        if parent:
            visit(parent, path + (name,))
        contexts[name] = _snapshot(row, ScoreContext)

    for name in _json(concept, 'required_context_names_json', list):
        visit(name)
    return dict(concept=_snapshot(concept, ScoreConcept), terms=terms,
                contexts=[contexts[k] for k in sorted(contexts)])


def belt_search_policy(manager, specification=''):
    """Read-only policy audit. Valid policy is not an eligible drive."""
    try:
        spec = _fetch(manager, MechBeltSearchSpec, specification)
        policy = _policy(manager, spec)
        return dict(ok=True, policy_snapshot=policy, policy_fingerprint=_digest(policy),
                    physical_completion_verified=False)
    except (ValueError, TypeError, OverflowError) as exc:
        return dict(ok=False, error=str(exc), physical_completion_verified=False)


def _prepare(manager, specification):
    spec = _fetch(manager, MechBeltSearchSpec, specification)
    _required(_g(spec, 'revision'), 'search specification revision')
    policy = _policy(manager, spec)
    definition = _fetch(manager, MechBeltDriveDefinition, _g(spec, 'definition_ref'))
    _required(_g(definition, 'revision'), 'drive definition revision')
    budget = _g(spec, 'budget')
    if type(budget) is not int or budget <= 0:
        raise ValueError('budget must be a positive integer')
    domains = _json(spec, 'candidate_domains_json', dict)
    if set(domains) != {'driver', 'driven', 'belt'}:
        raise ValueError('Preparation v1 requires explicit driver/driven/belt domains only')
    parts, size = {}, 1
    for role, names in domains.items():
        if not isinstance(names, list) or not names:
            raise ValueError(f'{role} domain must be a nonempty list')
        for name in names:
            _required(name, role + ' variant')
        if len(set(names)) != len(names):
            raise ValueError(f'{role} domain contains duplicates')
        size *= len(names)
        for name in names:
            parts[name] = _snapshot(_fetch(manager, MechPartVariant, name), MechPartVariant)
    # Geometry preparation can preserve incomplete duties/checks, but must not
    # claim these constitute a validated engineering execution policy.
    duties = _json(spec, 'duty_cases_json', list)
    checks = _json(spec, 'required_checks_json', list)
    if any(not isinstance(x, dict) for x in duties + checks):
        raise ValueError('Duty cases and required checks must contain objects')
    # Resolve explicitly referenced operating models, including load-case data.
    from mech.objects.motion.MechLoadCase import MechLoadCase
    from motors.objects.motor.MotorDesignDefinition import MotorDesignDefinition
    references = {}
    for cls, names in (
        (MechLoadCase, [_g(definition, 'load_case_ref')] + [d.get('load_case_ref', '') for d in duties]),
        (MotorDesignDefinition, [_g(definition, 'motor_design_ref')]),
    ):
        references[cls.__name__] = [_snapshot(_fetch(manager, cls, n), cls)
                                   for n in sorted(set(n for n in names if n))]
    from mech.custom.belt_duty import freeze_envelopes
    envelopes = freeze_envelopes(manager, duties, definition)
    snapshot = dict(motor_envelopes=envelopes, preparation_revision=PREPARATION_REVISION, model_revision=MODEL_REVISION,
                    specification=_snapshot(spec, MechBeltSearchSpec),
                    definition=_snapshot(definition, MechBeltDriveDefinition), policy=policy,
                    parts=[parts[k] for k in sorted(parts)], operating_references=references,
                    domain_size=size, budget=budget,
                    execution_revision=_execution_revision(),
                    scope='geometry and optional single exact finite motor duty; no physical qualification')
    return snapshot


def prepare_belt_search(manager, specification='', run=''):
    """Create a prepared run through treeObject; never overwrite an existing run."""
    try:
        _required(run, 'run name')
        snapshot = _prepare(manager, specification)
        fingerprint = _digest(snapshot)
        old = _row(manager, 'MechBeltSearchRun', run)
        if old is not None:
            if _g(old, 'input_revision') != fingerprint or _digest(json.loads(_g(old, 'snapshot_json'))) != fingerprint:
                raise ValueError('Run exists with different or edited inputs; use a new run name')
        else:
            if not callable(getattr(manager, 'getObjectTyping', None)):
                raise ValueError('Preparing a saved run requires a Polari tree manager')
            manager.getObjectTyping(classObj=MechBeltSearchRun)
            MechBeltSearchRun(manager=manager, name=run, search_spec_ref=specification,
                              input_revision=fingerprint, model_revision=MODEL_REVISION,
                              score_revision=snapshot['specification']['score_revision'],
                              snapshot_json=_dump(snapshot), domain_size=snapshot['domain_size'])
            from polariApiServer.persist_debounce import schedule_persist
            schedule_persist(manager, reason='prepare-belt-search')
        return dict(ok=True, run=run, input_revision=fingerprint,
                    domain_size=snapshot['domain_size'], budget=snapshot['budget'],
                    created=old is None, physical_completion_verified=False,
                    limitation='Inputs prepared only; no candidates evaluated or qualified')
    except (ValueError, TypeError, OverflowError) as exc:
        return dict(ok=False, error=str(exc), physical_completion_verified=False)


# Explicit canonical units. Unknown evidence metrics may be required as gates,
# but cannot be manufactured by this geometry evaluator.
GEOMETRY_METRICS = {
    'ratio': '1', 'center_distance_m': 'm', 'belt_pitch_length_m': 'm',
    'wrap_driver_rad': 'rad', 'wrap_driven_rad': 'rad',
    'inward_adjustment_m': 'm', 'outward_adjustment_m': 'm',
}


def _execution_revision():
    """Invalidate execution on implementation drift, including shared scoring."""
    from pathlib import Path
    from mech.custom import belt_drive, belt_duty
    from motors.custom import stepper_envelope, stepper_dynamics, stepper_driver
    from scoring.custom import scoring_engine, timeframes
    return _digest({module.__name__: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                    for module in (belt_drive, belt_duty, stepper_envelope, stepper_dynamics, stepper_driver, scoring_engine, timeframes)} | {
                        'adapter': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})


def _execution_policy(snapshot):
    spec = snapshot['specification']
    if snapshot.get('preparation_revision') != PREPARATION_REVISION:
        raise ValueError('Unsupported preparation revision; prepare a new run')
    if snapshot.get('execution_revision') != _execution_revision():
        raise ValueError('Implementation revision changed; prepare a new run')
    from mech.custom.belt_duty import validate_duty, DUTY_METRICS
    duty = validate_duty(snapshot)
    metrics = GEOMETRY_METRICS | (DUTY_METRICS if duty is not None else {})
    bindings = _json(spec, 'metric_bindings_json', dict)
    terms = {t['name']: t for t in snapshot['policy']['terms']}
    if set(bindings) != set(terms):
        raise ValueError('Bind every score term exactly once to a supported physical metric')
    for name, binding in bindings.items():
        if not isinstance(binding, dict):
            raise ValueError('Metric binding must be an object')
        transform = binding.get('transform')
        fields = {'metric', 'transform'} | ({'target'} if transform == 'absolute-error' else set())
        if set(binding) != fields or transform not in ('identity', 'absolute-error'):
            raise ValueError('Declare identity or absolute-error transform explicitly')
        metric = binding['metric']
        if metric not in metrics or terms[name]['unit'] != metrics[metric]:
            raise ValueError('Unsupported metric or mismatched ScoreTerm unit')
        if metric in ('output_speed_error_rad_s','output_tracking_error_rad'):
            entry = next(e for e in json.loads(snapshot['policy']['concept']['term_weights_json']) if e['term'] == name)
            if transform != 'identity' or entry.get('isPositive',terms[name]['is_positive']):
                raise ValueError('Duty error metrics require identity transform and lower-is-better direction')
        if transform == 'absolute-error':
            _finite(binding['target'], 'absolute-error target')
            entry = next(e for e in json.loads(snapshot['policy']['concept']['term_weights_json'])
                         if e['term'] == name)
            if entry.get('isPositive', terms[name]['is_positive']):
                raise ValueError('Absolute error must use lower-is-better term direction')
    checks = _json(spec, 'required_checks_json', list)
    seen = set()
    for check in checks:
        if not isinstance(check, dict) or set(check) - {'name', 'metric', 'unit', 'min', 'max', 'provenance'}:
            raise ValueError('Unsupported required-check fields')
        name = _required(check.get('name'), 'check name')
        if name in seen or name in ('geometry','motor_duty'):
            raise ValueError('Duplicate or reserved check name')
        seen.add(name)
        metric = _required(check.get('metric'), 'check metric')
        _required(check.get('unit'), 'check unit')
        _required(check.get('provenance'), 'check provenance')
        if metric in (GEOMETRY_METRICS | DUTY_METRICS) and check['unit'] != (GEOMETRY_METRICS | DUTY_METRICS)[metric]:
            raise ValueError('Required check unit mismatch')
        if 'min' not in check and 'max' not in check:
            raise ValueError('A required check needs an explicit min or max')
        for key in ('min', 'max'):
            if key in check:
                _finite(check[key], 'check ' + key)
        if 'min' in check and 'max' in check and check['max'] < check['min']:
            raise ValueError('Check max must be >= min')
    return bindings, checks


def _candidate_parts(snapshot, index):
    domains = json.loads(snapshot['specification']['candidate_domains_json'])
    parts = {}
    for role in ('belt', 'driven', 'driver'):
        index, position = divmod(index, len(domains[role]))
        parts[role] = domains[role][position]
    return parts


def _evaluate_candidate(snapshot, index, bindings, checks):
    from types import SimpleNamespace
    from mech.custom.belt_drive import endless_belt
    from scoring.custom.scoring_engine import score_concept
    from scoring.objects.scoring.ScoreSubject import ScoreSubject
    from scoring.objects.scoring.ContextualizedValue import ContextualizedValue

    # A frozen row view for the existing engine, never live source resolution.
    tables = {'MechPartVariant': {p['name']: SimpleNamespace(**p) for p in snapshot['parts']}}
    view = SimpleNamespace(objectTables=tables)
    parts = _candidate_parts(snapshot, index)
    fields = ('center_min_m', 'center_max_m', 'installation_relief_m',
              'driver_shaft_diameter_m', 'driven_shaft_diameter_m')
    geometry = endless_belt(view, **parts, **{k: snapshot['definition'][k] for k in fields})
    from mech.custom.belt_duty import evaluate_duty, DUTY_METRICS
    duty_values, duty_gate = evaluate_duty(snapshot, geometry)
    quantities = dict(geometry, **duty_values)
    gates = [dict(name='geometry', status='pass' if geometry['ok'] else 'fail',
                  reason=geometry.get('error', 'ideal pitch geometry only'))]
    if duty_gate is not None:
        gates.append(duty_gate)
    for check in checks:
        raw = quantities.get(check['metric']) if check['metric'] in (GEOMETRY_METRICS | DUTY_METRICS) and geometry['ok'] else None
        status = 'unassessed' if raw is None else ('fail' if
                 ('min' in check and raw < check['min']) or
                 ('max' in check and raw > check['max']) else 'pass')
        gates.append(dict(check, status=status, value=raw))
    eligibility = 'failed' if any(g['status'] == 'fail' for g in gates) else 'provisional'
    # Even all geometry checks passing leaves physical capacity unassessed.
    result = dict(index=index, parts=parts, geometry=geometry, checks=gates,
                  eligibility=eligibility, physical_completion_verified=False,
                  score=None, score_breakdown=None,
                  unassessed=['motor hardware calibration', 'component ratings', 'tension', 'fatigue', 'mounting/retention'])
    if not geometry['ok']:
        return result
    policy = snapshot['policy']
    subject_name = 'belt-candidate-' + str(index)
    subject = ScoreSubject(name=subject_name, kind=policy['concept']['subject_kind'],
                           description='Derived geometry; not a qualified drive')
    context_name = 'belt-run-input-' + _digest(snapshot)
    context = ScoreContext(name=context_name, value_json=_dump({
        'input_revision': _digest(snapshot), 'model_revision': snapshot['model_revision'],
        'score_revision': snapshot['specification']['score_revision'], 'duty': duty_gate,
        'evidence_status': 'derived geometry and optional finite electrical experiment'}))
    contexts = json.loads(policy['concept']['required_context_names_json']) + [context_name]
    values = []
    for term, binding in bindings.items():
        raw = quantities.get(binding['metric'])
        if raw is None:
            continue
        if binding['transform'] == 'absolute-error':
            raw = abs(raw - binding['target'])
        _finite(raw, 'derived score value')
        values.append(ContextualizedValue(name=term + '@' + subject_name, term_name=term,
            subject_name=subject_name, context_names_json=_dump(contexts), pre_normalized_value=raw,
            source=('finite electrical experiment' if binding['metric'] in DUTY_METRICS else 'ideal pitch-line geometry'),
            provenance_id=snapshot['model_revision']))
    tables.update({
        'ScoreSubject': {subject_name: subject},
        'ScoreConcept': {policy['concept']['name']: SimpleNamespace(**policy['concept'])},
        'ScoreTerm': {t['name']: SimpleNamespace(**t) for t in policy['terms']},
        'ScoreContext': {c['name']: SimpleNamespace(**c) for c in policy['contexts']} | {context_name: context},
        'ContextualizedValue': {v.name: v for v in values},
    })
    scored = score_concept(view, policy['concept']['name'])
    if not scored['ok']:
        raise ValueError('Scoring refused: ' + scored['error'])
    breakdown = scored['subjects'][0]
    result.update(score=breakdown['initialScore'], score_breakdown=breakdown,
                  scoring_rows={'ScoreSubject': _snapshot(subject, ScoreSubject),
                                'ScoreContext': _snapshot(context, ScoreContext),
                                'ContextualizedValue': [_snapshot(v, ContextualizedValue) for v in values]})
    return result


# Serialize operation calls in this process. This is not a cross-process lock;
# the ordinary Polari manager is the single writer for these rows.
import threading
_EXECUTION_LOCK = threading.RLock()


def execute_belt_search(manager, run='', batch_size=1):
    """Evaluate a bounded prefix, resume from saved results, maximize fixed score.

    Enumeration is the correctness baseline, not adaptive refinement. Results
    and scoring-row snapshots persist inside the run through the ordinary tree.
    """
    with _EXECUTION_LOCK:
        try:
            if type(batch_size) is not int or not 1 <= batch_size <= 1000:
                raise ValueError('batch_size must be an integer between 1 and 1000')
            row = _fetch(manager, MechBeltSearchRun, run)
            snapshot = _json(row, 'snapshot_json', dict)
            if _digest(snapshot) != _g(row, 'input_revision'):
                raise ValueError('Run input snapshot integrity check failed')
            bindings, checks = _execution_policy(snapshot)
            results = _json(row, 'results_json', list)
            count = _g(row, 'evaluated_count')
            if type(count) is not int or count != len(results) or count < 0:
                raise ValueError('Run cursor does not match saved results')
            if any(not isinstance(r, dict) or r.get('index') != i for i, r in enumerate(results)):
                raise ValueError('Saved results are not a contiguous domain prefix')
            expected = _g(row, 'results_revision')
            if (results or expected) and expected != _digest(results):
                raise ValueError('Saved result integrity check failed')
            limit = min(snapshot['budget'], snapshot['domain_size'])
            if count > limit:
                raise ValueError('Saved results exceed frozen budget/domain')
            for index in range(count, min(count + batch_size, limit)):
                results.append(_evaluate_candidate(snapshot, index, bindings, checks))
            count = len(results)
            exhaustive = count == snapshot['domain_size']
            reason = 'domain_exhausted' if exhaustive else ('budget_exhausted' if count == limit else 'batch_complete')
            # Serialize before mutation: policy/numeric failures leave row untouched.
            encoded = _dump(results)
            revision = _digest(results)
            ranking = sorted((r for r in results if r['eligibility'] != 'failed' and r['score'] is not None),
                             key=lambda r: (-r['score'], r['index']))
            if encoded != _g(row, 'results_json') or count != _g(row, 'evaluated_count'):
                row.results_json = encoded
                row.results_revision = revision
                row.evaluated_count = count
                row.stop_reason = reason
                row.state = 'complete' if count == limit else 'running'
                from polariApiServer.persist_debounce import schedule_persist
                schedule_persist(manager, reason='execute-belt-search')
            return dict(ok=True, run=run, evaluated_count=count, domain_size=snapshot['domain_size'],
                        budget=snapshot['budget'], exhaustive=exhaustive, stop_reason=reason,
                        algorithm='bounded-discrete-enumeration-v1',
                        provisional_ranking=[r['index'] for r in ranking],
                        failed_candidates=[r['index'] for r in results if r['eligibility'] == 'failed'],
                        best_evaluated_candidate=ranking[0] if ranking else None,
                        qualified_candidates=[], physical_completion_verified=False,
                        qualification='no qualified candidate; geometry and optional finite motor experiment only')
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            return dict(ok=False, error=str(exc), physical_completion_verified=False)
