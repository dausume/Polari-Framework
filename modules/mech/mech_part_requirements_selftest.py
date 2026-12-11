"""
@module mech.mech_part_requirements_selftest

The part-success requirement rows (Codex's 2026-12-09 contract, as rows 2026-12-10) and their read-only check.
Run: PYTHONPATH=.:modules python3 -m mech.mech_part_requirements_selftest
"""
import json
import sys
from types import SimpleNamespace

from mech.custom import part_requirements as pr
from mech.mech_part_requirements_seed import SEED_MECH_PART_REQUIREMENTS, part_requirement_seed_pairs

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


check('six requirement groups, every one unknown, none with invented bounds',
      len(SEED_MECH_PART_REQUIREMENTS) == 6 and all(r['status'] == 'unknown' and not r['tolerance_bounds_json']
                                                    and not r['uncertainty_bounds_json'] for r in SEED_MECH_PART_REQUIREMENTS))
check('Codex rule moved unchanged: missing -> unknown, not applicable -> unknown even with margin, applicable decides',
      pr.upper_limit_check(None, 5)['status'] == 'unknown'
      and pr.upper_limit_check(1, 5)['status'] == 'unknown' and pr.upper_limit_check(1, 5)['margin'] == 4
      and pr.upper_limit_check(1, 5, True)['status'] == 'pass' and pr.upper_limit_check(6, 5, True)['status'] == 'fail')
from materialsScience.solenoid_mount_screen import upper_limit_check as codex_check  # noqa: E402
cases = [(None, 5, False), (1, 5, False), (1, 5, True), (6, 5, True), (5, 5, True)]
check('parity with materialsScience.solenoid_mount_screen.upper_limit_check on 5 cases',
      all(pr.upper_limit_check(*c) == codex_check(*c) for c in cases))

req = SEED_MECH_PART_REQUIREMENTS[5]                 # mount load path: mount-adapter, mount-fasteners, housing
mk = lambda part, d, a, app, stored='pass': SimpleNamespace(
    name='r-' + part, requirement_ref=req['name'], part_ref=part, failure_mode='yield', demand=d, allowable=a,
    evidence_applicable=app, unit='MPa', status=stored, solver_ref='test')
tables = {'MechPartRequirement': {r['name']: SimpleNamespace(**r) for r in SEED_MECH_PART_REQUIREMENTS},
          'MechPartRequirementResult': {}}
mgr = SimpleNamespace(objectTables=tables)


def status():
    return next(q for q in pr.part_requirements(mgr)['requirements'] if q['name'] == req['name'])['status']


check('no results -> unknown', status() == 'unknown')
tables['MechPartRequirementResult'] = {'a': mk('mount-adapter', 10, 100, False)}
check('a stored "pass" without applicable evidence is recomputed as unknown', status() == 'unknown'
      and pr.part_requirements(mgr)['checks'][0]['stored_status'] == 'pass')
tables['MechPartRequirementResult'] = {p: mk(p, 10, 100, True) for p in ('mount-adapter', 'mount-fasteners')}
check('applicable passes on 2 of 3 parts -> still unknown (housing not shown)', status() == 'unknown')
tables['MechPartRequirementResult']['housing'] = mk('housing', 10, 100, True)
check('every listed part passes applicably -> pass', status() == 'pass')
tables['MechPartRequirementResult']['housing'] = mk('housing', 120, 100, True)
check('one applicable failure -> fail', status() == 'fail')
check('the rules travel with the result', len(pr.part_requirements(mgr)['rules']) == 6)
check('seed pairs: requirement rows, no seeded results, one analysis, one solution',
      [(a, len(c)) for a, _, c in part_requirement_seed_pairs()] ==
      [('MechPartRequirement', 6), ('MechPartRequirementResult', 0), ('AnalysisDefinition', 1), ('SolutionDefinition', 1)])
from moduleService.door_reads import reachable_writes                       # noqa: E402
from polariNoCode.analysis_calls import is_read_only                        # noqa: E402
check('part_requirements is read-only and reaches no write',
      is_read_only(pr.part_requirements) and not reachable_writes(pr.part_requirements))
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
