"""
@module mech.mech_motor_assembly_selftest
Step 5 of the NEMA plan (2026-12-08): a motor on its plate as assembly rows, one per frame with a surveyed motor.
The ordinary fit checks and DOF count run on them (fit_checks.check_assembly, dof_solver.solve_dof) over the
catalogue seed rows; what they say is asserted, gaps included.
"""
import copy
import json
import types

from mech.custom.dof_solver import solve_dof
from mech.custom.fit_checks import check_assembly
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS
from mech.mech_motor_assembly_seed import motor_assembly_rows

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def main():
    a, i, j = motor_assembly_rows()
    T = lambda s: {r['name']: types.SimpleNamespace(**copy.deepcopy(r)) for r in s}
    m = types.SimpleNamespace(objectTables={
        'MechAssembly': T(a), 'MechPartInstance': T(i), 'MechJoint': T(j), 'MechContact': {}, 'MechConflict': {},
        'MechPartVariant': T(SEED_PART_VARIANTS), 'MechFeature': T(SEED_FEATURES)}, idList=[])
    m.objectTypingDict = {k: object() for k in m.objectTables}
    res = {}
    for r in a:
        asm = m.objectTables['MechAssembly'][r['name']]
        res[r['name']] = (solve_dof(asm, m), check_assembly(asm, m))
    names = sorted(res, key=lambda n: int(n[8:]))
    check('one assembly per frame with a surveyed square-face motor (6 8 11 14 17 23 24 34 42; NEMA 16 has none)',
          names == ['mma-nema%d' % n for n in (6, 8, 11, 14, 17, 23, 24, 34, 42)], names)
    vnames = {v['name'] for v in SEED_PART_VARIANTS}
    check('every instance is a catalogue variant', all(x['variant_ref'] in vnames for x in i))
    clean = [n for n in names if not res[n][1]]
    check('NEMA 8, 11, 14, 17 pass every fit check and the DOF count with no conflict',
          clean == ['mma-nema8', 'mma-nema11', 'mma-nema14', 'mma-nema17'], clean)
    mob = {n: res[n][0].get('assembly_mobility') for n in clean}
    check('mobility: 1 where a coupling turns on the rotor (11, 14, 17: 5 mm shafts), 0 where none fits (8: 4 mm)',
          mob == {'mma-nema8': 0, 'mma-nema11': 1, 'mma-nema14': 1, 'mma-nema17': 1}, mob)
    check('four screws at four positions fix the motor (rz too: no friction-held pivot)',
          all(res[n][0]['instances']['%s:motor' % n]['free'] == [] for n in clean))
    float_ = [n for n in names if any(c['kind'] == 'under_constrained' for c in res[n][1])]
    check('where no screw was chosen the motor is reported FLOATING, not silently held (6: no M1.6; 23, 24, 34, 42: '
          'through-flange length gap)', float_ == ['mma-nema6', 'mma-nema23', 'mma-nema24', 'mma-nema34',
                                                   'mma-nema42'], float_)
    check('no feature key mismatch anywhere (pilots keyed to the frame within 0.05 mm: NEMA 34 73 / 73.025)',
          not any('key mismatch' in c['detail_json'] for n in names for c in res[n][1]))
    a17 = [r for r in a if r['name'] == 'mma-nema17'][0]
    check('the NEMA 17 assembly names its motor (a priced one: LDO 42STH48) and carries the plate\'s stated gap '
          '(engagement short)', json.loads(a17['parameters_json'])['motor'] == 'cat:ldo-motors:ldo-42sth48-2504ac'
          and 'ENGAGEMENT SHORT' in a17['notes'])
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
