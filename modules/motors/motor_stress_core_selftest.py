"""mat-6 parity: motor_stress reads MagneticMaterialOption values through the ONE material model (core first, the
option row second) and every seeded result is what the old properties_json read gave.

  PYTHONPATH=<framework>:<framework>/modules python3 -m motors.motor_stress_core_selftest

1. For every option and every key motor_stress reads: the core read equals the old read (value and provenance), and
   it really came from the core (material_view.facet_value answered).
2. failure_criterion for all 33 options, load_cases for every seeded design, part_stress (FEM) for every seeded part:
   the result with the core tables present equals the result of the old read, field by field.
"""
import json
import types

from magnetics.custom.material_core import core_stub_manager
from materialsScience import material_view as mv
from motors.custom import motor_stress as ms

PASSED = FAILED = 0
KEYS = ('failure_class', 'tensile_mpa', 'compressive_mpa', 'b_r_t', 'youngs_modulus_mpa', 'poisson_ratio')


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _manager():
    from gears.gear_seed import SEED_GEARS, SEED_GEAR_TRAINS
    from magnetics.magnet_seed import SEED_MAGNETIC_POWDERS, SEED_USE_ROLES
    from motors import motor_shapes_seed as shapes
    from motors.motor_basis import SEED_MOTOR_DESIGNS
    from motors.motor_parts_basis import SEED_MOTOR_PARTS
    extra = {}
    try:                                    # mech's core rows (ndfeb is mech's identity) when the mech module is present
        from mech.custom.material_core import core_seed_rows as mech_rows
        from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS
        extra = mech_rows(SEED_MECH_MATERIAL_OPTIONS)
        extra['MechMaterialOption'] = SEED_MECH_MATERIAL_OPTIONS
    except ImportError:
        print('   (mech absent: opt-ndfeb reads fall back to its option row)')
    m = core_stub_manager(extra_tables=extra)

    def table(seed):
        return {s['name']: types.SimpleNamespace(**s) for s in seed}
    shape_rows = []
    for n in ('SEED_MOTOR_PART_SHAPES', 'SEED_LAVET_PART_SHAPES', 'SEED_LAVET_V2_PART_SHAPES', 'SEED_M1_PART_SHAPES',
              'SEED_M2_PART_SHAPES', 'SEED_M3_PART_SHAPES'):
        shape_rows += list(getattr(shapes, n, []))
    m.objectTables.update({'MaterialUseRole': table(SEED_USE_ROLES), 'MagneticPowderDefinition': table(SEED_MAGNETIC_POWDERS),
                           'MotorDesignDefinition': table(SEED_MOTOR_DESIGNS), 'GearTrainDefinition': table(SEED_GEAR_TRAINS),
                           'GearDefinition': table(SEED_GEARS), 'MotorPartDefinition': table(SEED_MOTOR_PARTS),
                           'MathShapeDefinition': table(shape_rows)})
    return m, SEED_MOTOR_DESIGNS, SEED_MOTOR_PARTS


def _old(fn, *a, **kw):
    """Run fn with motor_stress reading the old way (properties_json only)."""
    keep = ms._prop
    ms._prop = ms._prop_old
    try:
        return fn(*a, **kw)
    finally:
        ms._prop = keep


def _same(a, b):
    return json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


def main():
    M, designs, parts = _manager()
    opts = [o.name for o in M.objectTables['MagneticMaterialOption'].values()]
    reads = from_core = 0
    bad, missed, other = [], [], []
    for o in opts:
        for k in KEYS:
            new, old = ms._prop(M, o, k), ms._prop_old(M, o, k)
            reads += 1
            if new != old:
                bad.append((o, k, new, old))
            if old[0] is not None:
                fv = mv.facet_value(M, o, k)
                from_core += fv is not None and fv == old
                if fv != old:
                    missed.append((o, k, fv, old))
            elif mv.facet_value(M, o, k) is not None:
                other.append((o, k, mv.facet_value(M, o, k)))
    held = sum(1 for o in opts for k in KEYS if ms._prop_old(M, o, k)[0] is not None)
    print('   %d reads (%d options x %d keys); %d hold a value, %d of them answered by the core' % (
        reads, len(opts), len(KEYS), held, from_core))
    check('every motor_stress read through the core equals the old read (value and provenance)', not bad, bad[:4])
    check('every held value came from the core, not the fallback', from_core == held, missed)
    print('   reads where the option holds nothing but the core does (another contributor; not used until the mat-10 '
          'flip):', other)

    fc_bad = [o for o in opts if not _same(ms.failure_criterion(M, o), _old(ms.failure_criterion, M, o))]
    check('failure_criterion unchanged for all %d options' % len(opts), not fc_bad, fc_bad)
    lc_bad, lc_n = [], 0
    for d in designs:
        new, old = ms.load_cases(M, d['name']), _old(ms.load_cases, M, d['name'])
        lc_n += 1
        if not _same(new, old):
            lc_bad.append(d['name'])
    check('load_cases unchanged for all %d seeded designs' % lc_n, not lc_bad, lc_bad)
    ps_bad, ran, refused = [], 0, 0
    for p in parts:
        new = ms.part_stress(M, p['design_ref'], p['name'])
        old = _old(ms.part_stress, M, p['design_ref'], p['name'])
        if new.get('ok'):
            ran += 1
        else:
            refused += 1
        if not _same(new, old):
            ps_bad.append(p['name'])
    print('   part_stress: %d parts solved by FEM, %d refused honestly (same refusal both ways)' % (ran, refused))
    check('part_stress unchanged for all %d seeded parts (FEM results field by field)' % len(parts), not ps_bad, ps_bad)
    stub = types.SimpleNamespace(objectTables={k: v for k, v in M.objectTables.items()
                                               if k not in ('MaterialsScienceMaterial', 'MaterialSection', 'MaterialPropertyValue')})
    check('without the core tables the read falls back to the option row (the old stub managers)',
          ms._prop(stub, 'opt-geopolymer-ferrite', 'tensile_mpa') == (3.5, 'literature-est')
          and mv.facet_value(stub, 'opt-geopolymer-ferrite', 'tensile_mpa') is None)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
