"""
@module mech.custom.part_requirements

Read-only analyses over MechPartRequirement / MechPartRequirementResult rows (the part-success contract Codex wrote
2026-12-09, as rows 2026-12-10).

  upper_limit_check(demand, allowable, evidence_applicable)   Codex's rule, moved unchanged (from
                      materialsScience.solenoid_mount_screen, which keeps its copy until retired). Missing values ->
                      unknown. Applicability not established -> unknown, even when the margin is positive.
  part_requirements(subject)   each requirement with its results; the requirement's status is derived, never
                      stored-and-trusted: fail if any result fails, pass only if every listed part has an applicable
                      passing result, unknown otherwise.
"""
import json
import math

from polariNoCode.analysis_calls import read_only


def upper_limit_check(demand_max, allowable_min, evidence_applicable=False):
    """Corner bounds are caller supplied; never substitute uncertainty for tolerance.
    Values must be in the same canonical unit. Typical/assumed data cannot prove a pass.
    """
    if demand_max is None or allowable_min is None:
        return dict(status='unknown', margin=None, reason='missing demand or allowable')
    if not all(math.isfinite(x) for x in (demand_max, allowable_min)):
        raise ValueError('finite limits required')
    margin = allowable_min - demand_max
    if not evidence_applicable:
        return dict(status='unknown', margin=margin, reason='condition or evidence applicability not established')
    return dict(status='pass' if margin >= 0 else 'fail', margin=margin, reason='applicable bounded comparison only')


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values())


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _jl(t, d):
    try:
        return json.loads(t) if t else d
    except (TypeError, ValueError):
        return d


def _num(v):
    try:
        return None if v is None or v == '' else float(v)
    except (TypeError, ValueError):
        return None


def result_status(r):
    """A result's status recomputed from its own fields (a stored 'pass' without applicable bounded values is not one)."""
    return upper_limit_check(_num(_g(r, 'demand', None)), _num(_g(r, 'allowable', None)),
                             bool(_g(r, 'evidence_applicable', False)))


@read_only
def part_requirements(manager=None, subject='', **_):
    """Every requirement of `subject` (all subjects when blank) with its checked results and derived status."""
    reqs = sorted((q for q in _rows(manager, 'MechPartRequirement') if not subject or _g(q, 'subject_ref') == subject),
                  key=lambda q: (_g(q, 'subject_ref'), int(_g(q, 'order', 0) or 0), _g(q, 'name')))
    res = _rows(manager, 'MechPartRequirementResult')
    out, checks = [], []
    for q in reqs:
        parts = _jl(_g(q, 'part_refs_json'), [])
        mine = [r for r in res if _g(r, 'requirement_ref') == _g(q, 'name')]
        decided = []
        for r in mine:
            v = result_status(r)
            decided.append(v['status'])
            checks.append(dict(requirement=_g(q, 'name'), part=_g(r, 'part_ref'), failure_mode=_g(r, 'failure_mode'),
                               demand=_num(_g(r, 'demand', None)), allowable=_num(_g(r, 'allowable', None)),
                               margin=v['margin'], unit=_g(r, 'unit'), status=v['status'], reason=v['reason'],
                               stored_status=_g(r, 'status'), solver=_g(r, 'solver_ref')))
        passed = {_g(r, 'part_ref') for r, s in zip(mine, decided) if s == 'pass'}
        status = 'fail' if 'fail' in decided else 'pass' if parts and set(parts) <= passed and decided \
            and all(s in ('pass', 'not-applicable') for s in decided) else 'unknown'
        out.append(dict(name=_g(q, 'name'), subject=_g(q, 'subject_ref'), role=_g(q, 'role'), parts=', '.join(parts),
                        required_properties=', '.join(_jl(_g(q, 'required_properties_json'), [])),
                        success_criterion=_g(q, 'success_criterion'),
                        missing_evidence='; '.join(_jl(_g(q, 'missing_evidence_json'), [])),
                        engines=', '.join(_jl(_g(q, 'engine_refs_json'), [])), results=len(mine), status=status))
    return {'ok': True, 'subject': subject, 'requirements': out, 'checks': checks,
            'rules': ['Unknown or assumed applicability never becomes pass',
                      'Magnetic order, electrical class and structural class are separate axes',
                      'Compare bounded demand and allowable in canonical units',
                      'Do not treat Tg, HDT, melting point or Curie point as interchangeable service limits',
                      'Pair interactions belong in MaterialInteraction, not a scalar bulk property',
                      'Material substitution invalidates dependent simulation and mount results']}
