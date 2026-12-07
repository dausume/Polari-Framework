"""dma-8: PrintProfile.material (free text) resolves to a core material name; unknown text resolves to nothing.

Uses a stub manager holding only core material rows (no other module is imported), plus the seeded profile row.

  PYTHONPATH=<framework>:<framework>/modules python3 -m printing_suite.material_ref_selftest
"""
import json
import sys
from types import SimpleNamespace

from printing_suite.custom.material_ref import profile_material
from printing_suite.printing_suite_basis import SEED_PRINT_PROFILES

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def main():
    mats = {n: SimpleNamespace(name=n, aliases_json=json.dumps(a)) for n, a in
            (('pla', ['pla']), ('petg', []), ('abs', []), ('asa', ['acrylonitrile-styrene-acrylate']))}
    m = SimpleNamespace(objectTables={'MaterialsScienceMaterial': mats})
    before = [dict(p) for p in SEED_PRINT_PROFILES]
    seeded = SEED_PRINT_PROFILES[0]
    r = profile_material(m, seeded)
    check("seeded profile 'PLA (generic)' resolves to core 'pla'", r.get('ok') and r.get('material') == 'pla', r)
    check('the profile is named in the answer', r.get('profile') == seeded['name'], r)
    check('stored profile text unchanged', SEED_PRINT_PROFILES == before and seeded['material'] == 'PLA (generic)')
    for text, want in (('ABS', 'abs'), ('petg (standard)', 'petg'), ('Acrylonitrile Styrene Acrylate', 'asa')):
        got = profile_material(m, text)
        check('%r resolves to %r' % (text, want), got.get('material') == want, got)
    u = profile_material(m, 'Unobtainium 9000')
    check('unknown text resolves to nothing and says so', not u['ok'] and 'names no core material' in u['error'], u)
    q = profile_material(m, 'PLA (carbon fibre)')
    check('a non-generic qualifier is not dropped (no guess) and the error says why',
          not q['ok'] and 'not a generic one' in q['error'], q)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
