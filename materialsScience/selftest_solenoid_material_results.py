"""
@module materialsScience.selftest_solenoid_material_results

Parity: the page's solenoid comparison read from design-space rows (solenoid_material_results) equals Codex's file
reader (solenoid_material_compare.saved_comparison). The file reader may be retired only when this passes.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_material_results
"""
import json
import sys
from types import SimpleNamespace

from materialsScience import solenoid_material_compare as old
from materialsScience import solenoid_material_results as new
from materialsScience.solenoid_material_results_seed import SEED_SOLENOID_STUDIES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


mgr = SimpleNamespace(objectTables={cls: {r['name']: SimpleNamespace(**r) for r in rows}
                                    for cls, rows in SEED_SOLENOID_STUDIES.items()})
o, n = old.saved_comparison(None), new.saved_comparison(mgr)
check('rows rebuild the identical page result (every key, every number)', json.dumps(o, sort_keys=True) == json.dumps(n, sort_keys=True),
      sorted(k for k in set(o) | set(n) if o.get(k) != n.get(k)))
check('3 studies, 4 + %d + 1 points' % len(o['thermal_alternatives']),
      len(SEED_SOLENOID_STUDIES['DesignSpaceRun']) == 3
      and len(SEED_SOLENOID_STUDIES['DesignSpacePoint']) == 4 + len(o['thermal_alternatives']) + 1)
check('no point claims a pass, and the comparison run says certified: false',
      not any(p['ok'] for p in SEED_SOLENOID_STUDIES['DesignSpacePoint'])
      and json.loads(SEED_SOLENOID_STUDIES['DesignSpaceRun'][0]['report_json'])['certified'] is False)
check('limitations and blocked candidates travel with the run', len(n['limitations']) >= 5 and len(n['blocked_candidates']) == 5)
check('a cooler result from another source plan is still refused', (lambda m: (
    m.objectTables['DesignSpacePoint']['solenoid-cooler-candidate--saved--p0'].__setattr__(
        'extra_json', json.dumps(dict(json.loads(m.objectTables['DesignSpacePoint']['solenoid-cooler-candidate--saved--p0'].extra_json),
                                      source_sha256='other'))),
    new.saved_comparison(m))[1])(mgr)['cooler_candidate'] == [])
from moduleService.door_reads import reachable_writes                       # noqa: E402
from polariNoCode.analysis_calls import is_read_only                        # noqa: E402
check('saved_comparison is read-only and reaches no write', is_read_only(new.saved_comparison)
      and not reachable_writes(new.saved_comparison))
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
