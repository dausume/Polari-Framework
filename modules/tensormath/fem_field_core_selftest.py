"""mat-6 parity: tensormath's FEM material reads (tensor_ops.fem_case_solution and fem_field.seed_field_rows) go
through the ONE material model, and every seeded case gives what the old properties_json read gave.

  PYTHONPATH=<framework>:<framework>/modules python3 -m tensormath.fem_field_core_selftest
"""
import json
from types import SimpleNamespace

import numpy as np

from materialsScience import material_view as mv
from tensormath.custom import fem_field, tensor_ops
from tensormath.tensormath_seed import SEED_FEM_CASES

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _old(fn, *a):
    keep = tensor_ops.option_elastic
    tensor_ops.option_elastic = tensor_ops.option_elastic_old
    tensor_ops._FEM_CACHE.clear()
    try:
        return fn(*a)
    finally:
        tensor_ops.option_elastic = keep
        tensor_ops._FEM_CACHE.clear()


def main():
    from magnetics.custom.material_core import core_stub_manager
    M = core_stub_manager()
    M.objectTables['FEMModelDefinition'] = {c['name']: SimpleNamespace(**c) for c in SEED_FEM_CASES}
    cases = [c for c in SEED_FEM_CASES if any('material_option' in m for m in json.loads(c['materials_json']))]
    opts = sorted({m['material_option'] for c in cases for m in json.loads(c['materials_json'])})
    print('   %d seeded FEM case(s) naming material options %s' % (len(cases), opts))
    for o in opts:
        row = M.objectTables['MagneticMaterialOption'][o]
        new, old = tensor_ops.option_elastic(M, o, row), tensor_ops.option_elastic_old(M, o, row)
        check('%s: E and nu through the core equal the option row (value and provenance)' % o,
              (new[0]['value'], new[0]['provenance'], new[1]['value'], new[1]['provenance'])
              == (old[0]['value'], old[0]['provenance'], old[1]['value'], old[1]['provenance']), (new, old))
        check('%s: and they came from the core (facet_value answered)' % o,
              mv.facet_value(M, o, 'youngs_modulus_mpa') == (old[0]['value'], old[0]['provenance']))
    for c in cases:
        tensor_ops._FEM_CACHE.clear()
        new = tensor_ops.fem_case_solution(M, c['name'])
        old = _old(tensor_ops.fem_case_solution, M, c['name'])
        same = new['material_provenance'] == old['material_provenance'] and new['lame'] == old['lame'] and all(
            np.array_equal(new['fields'][k], old['fields'][k]) for k in ('displacement', 'stress', 'strain', 'stiffness'))
        check('fem_case_solution(%s) unchanged: provenance, Lame constants, u / strain / stress / C arrays' % c['name'], same,
              (new['material_provenance'], old['material_provenance']))
    new_rows = fem_field.seed_field_rows()
    old_rows = _old(fem_field.seed_field_rows)
    strip = lambda rows: [{k: v for k, v in r.items() if k != 'computed_at'} for r in rows]
    check('seed_field_rows() unchanged (every field but the timestamp), %d row(s)' % len(new_rows),
          new_rows and strip(new_rows) == strip(old_rows))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
