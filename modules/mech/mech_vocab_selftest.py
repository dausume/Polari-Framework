"""
@module mech.mech_vocab_selftest

dma-1 (EMBEDDED_PLAN_SET_REVIEW_R1 §2 R-12, §4): the feature-kind vocabulary as rows, and the electrical retention
schemes in composition. Hand-counted expectations; every number is written out in its check label.

  PYTHONPATH=.:modules python3 -m mech.mech_vocab_selftest
"""
import inspect
import sys

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


from mech.mech_catalog_basis import MechFeatureKind  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES  # noqa: E402
from mech.mech_part_source_seed import SEED_MECH_FEATURE_KINDS, corner_cube_rows  # noqa: E402
from mech.objects.catalog._shared import FEATURE_KINDS, RESERVED_FEATURE_KINDS  # noqa: E402
from composition.objects.interface._shared import RETENTION_SCHEMES  # noqa: E402

print('== MechFeatureKind rows ==')
kinds = {r['name']: r for r in SEED_MECH_FEATURE_KINDS}
check('MechFeatureKind is a row class whose signature starts with name',
      list(inspect.signature(MechFeatureKind.__init__).parameters)[1] == 'name')
check('the existing tuple is unchanged: 17 names, first thread, last mount_face',
      len(FEATURE_KINDS) == 17 and FEATURE_KINDS[0] == 'thread' and FEATURE_KINDS[-1] == 'mount_face',
      extra=str(FEATURE_KINDS))
check('17 existing + 4 reserved = 21 kind rows, no duplicate name',
      len(SEED_MECH_FEATURE_KINDS) == 21 and len(kinds) == 21, extra=str(len(SEED_MECH_FEATURE_KINDS)))
check('every FEATURE_KINDS name is seeded under the same name with reserved=no',
      all(kinds.get(k, {}).get('reserved') == 'no' for k in FEATURE_KINDS))
check('R-12 names kept: solder, bond, mount_face, hole_pattern, slot, bore, thread are all rows',
      all(k in kinds for k in ('solder', 'bond', 'mount_face', 'hole_pattern', 'slot', 'bore', 'thread')))
check('the four reserved kinds are electrical_contact, wire_anchor, splice_face, snap_hook, each reserved=yes',
      RESERVED_FEATURE_KINDS == ('electrical_contact', 'wire_anchor', 'splice_face', 'snap_hook')
      and all(kinds[k]['reserved'] == 'yes' for k in RESERVED_FEATURE_KINDS))
check('the plan kebab names were NOT added (mount-hole, slot-run, bore-tap)',
      not {'mount-hole', 'slot-run', 'bore-tap'} & set(kinds))
check('every kind row says what it means', all(r['meaning'] for r in SEED_MECH_FEATURE_KINDS))

print('\n== every seeded MechFeature.kind resolves to a kind row ==')
_s, _f, _v, cube_features = corner_cube_rows()
every = SEED_FEATURES + cube_features
unresolved = sorted({f['kind'] for f in every if f['kind'] not in kinds})
check('catalogue (%d) + corner cube (%d) features: no kind without a row' % (len(SEED_FEATURES), len(cube_features)),
      not unresolved, extra=str(unresolved))
users = {k: sum(1 for f in every if f['kind'] == k) for k in RESERVED_FEATURE_KINDS}
check('reserved kinds have zero users among the seeded features', all(n == 0 for n in users.values()), extra=str(users))
check('corner cube: 9 configurations x 5 features (2 faces, 2 counterbores, 1 key) = 45 features',
      len(cube_features) == 9 * 5, extra=str(len(cube_features)))

print('\n== composition retention schemes (R-12) ==')
check('crimp, header-mate, screw-terminal, press-fit-pin are retention schemes',
      all(r in RETENTION_SCHEMES for r in ('crimp', 'header-mate', 'screw-terminal', 'press-fit-pin')))
check('solder was already there and still is', 'solder' in RETENTION_SCHEMES)
check('the eleven earlier schemes keep their positions (snap first, none eleventh)',
      RETENTION_SCHEMES[:11] == ('snap', 'groove', 'fastener', 'adhesive', 'mortar', 'press', 'wound',
                                 'monolithic', 'magnetic', 'solder', 'none'))
check('the 4 electrical schemes stay at positions 12-15', RETENTION_SCHEMES[11:15] == (
    'crimp', 'header-mate', 'screw-terminal', 'press-fit-pin'))
check('join-1 appended weld, friction-weld, braze after them (no position moves)',
      RETENTION_SCHEMES[15:] == ('weld', 'friction-weld', 'braze'))
check('11 earlier + 4 electrical + 3 joining = 18 schemes, no duplicate',
      len(RETENTION_SCHEMES) == 18 == len(set(RETENTION_SCHEMES)))

n, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n))
if ok != n:
    sys.exit(1)
