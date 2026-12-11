"""
@module laminate_mechanics.laminate_mechanics_selftest

python3 -m laminate_mechanics.laminate_mechanics_selftest (PYTHONPATH=.:modules)

The composipy wrapper (arc lmc) against independent closed forms, not against itself:
- A / B / D of four stackings against plant_composites' own CLT (written from the textbook formulas, bpc-3);
- plate buckling against 4 pi^2 D / b^2 (isotropic, simply supported, uniaxial) and the specially orthotropic
  closed form Nx_cr = pi^2 / b^2 min_m [D11 (m b / a)^2 + 2 (D12 + 2 D66) + D22 (a / (m b))^2];
- a ply stress under bending against sigma = Qbar z kappa, kappa = D^-1 M (B = 0);
- the honesty rules: an allowable not held is unknown (never composipy's -1), round-off stresses are unloaded, the
  margin positions come from the stress table.
"""
import json
import math
import sys
from types import SimpleNamespace

PASSED, FAILED = [], []


def check(label, ok, detail=''):
    (PASSED if ok else FAILED).append(label)
    print(('\033[92mPASS\033[0m: ' if ok else '\033[91mFAIL\033[0m: ') + label + ('' if ok else '  [%s]' % (detail,)))


from laminate_mechanics.custom import composipy_bridge as cb  # noqa: E402
from laminate_mechanics.laminate_mechanics_basis import LAMINATE_MECHANICS_CLASSES  # noqa: E402
from laminate_mechanics.laminate_mechanics_seed import (LAMINATE_MECHANICS_SEED_PAIRS, SEED_LMC_ANALYSES,  # noqa: E402
                                                       SEED_LMC_SOLUTIONS, tables)

print('== engine ==')
eng = cb.engine_info()
check('composipy importable at the pinned version (1.7.5, MIT)', eng['available'] and eng['version'] == eng['pinned'], eng)
if not eng['available']:
    print('%d/%d checks passed' % (len(PASSED), len(PASSED) + len(FAILED)))
    sys.exit(1)


def mgr(extra=None):
    t = {c: {r['name']: SimpleNamespace(**r) for r in rows} for c, rows in tables().items()}
    for c, rows in (extra or {}).items():
        t.setdefault(c, {}).update({r['name']: SimpleNamespace(**r) for r in rows})
    return SimpleNamespace(idList=[], objectTables=t)


M = mgr()
EL = 1.10 * 13900.0
E1, E2, G12, NU = EL, 0.050 * EL, 0.068 * EL, 0.451

print('== rows ==')
check('five classes, one per composipy core object', [c.__name__ for c in LAMINATE_MECHANICS_CLASSES] ==
      ['LaminateOrthotropicMaterial', 'LaminateIsotropicMaterial', 'LaminateProperty', 'LaminatePlateStructure',
       'LaminateStrengthCase'])
check('seed pairs carry the five classes + analyses + solutions',
      [c for c, _k, _r in LAMINATE_MECHANICS_SEED_PAIRS][-2:] == ['AnalysisDefinition', 'SolutionDefinition'])
mat = tables()['LaminateOrthotropicMaterial'][0]
check('example ply = the birch-yellow core values (E_L 15290, E_T 764.5, G_LT 1039.72, mu_LT 0.451)',
      abs(mat['e1'] - 15290) < 1e-6 and abs(mat['e2'] - 764.5) < 1e-6 and abs(mat['g12'] - 1039.72) < 1e-6
      and mat['v12'] == 0.451)
check('example allowables: c1 56.3, t2 6.3, s 13.0 cited; t1, c2 not held (0)',
      (mat['c1'], mat['t2'], mat['s'], mat['t1'], mat['c2']) == (56.3, 6.3, 13.0, 0.0, 0.0))

print('== A / B / D against the textbook CLT (plant_composites bpc-3) ==')
from plant_composites.custom.clt import abd  # noqa: E402
for stack in ([0, 90, 0], [0, 90], [0, 45, -45, 90], [30, -30, 0]):
    name = 'lam:t-%s' % '-'.join(str(a) for a in stack)
    m_ = mgr({'LaminateProperty': [dict(name=name, stacking_json=json.dumps(stack),
                                        plies_json=json.dumps([mat['name']] * len(stack)), source_layup_ref='')]})
    r = cb.laminate_property(m_, name)
    A, B, D, h = abd([(1.0, a, (E1, E2, G12, NU)) for a in stack])
    err = max(abs(r[k][i][j] - X[i][j]) / max(1.0, max(abs(x) for row in X for x in row))
              for k, X in (('A_N_per_mm', A), ('B_N', B), ('D_N_mm', D)) for i in range(3) for j in range(3))
    check('%s: A, B, D agree with the textbook CLT (max rel. err %.1e, symmetric %s)' % (stack, err, r['symmetric']),
          err < 1e-6 and r['symmetric'] == (stack == stack[::-1]), err)
r3 = cb.laminate_property(M, 'lam:birch-0-90-0-3mm')
check('effective moduli present; the verdict is unknown (properties only)', r3['effective_MPa']['Ef_x'] > 0
      and r3['verdict'] == 'unknown')

print('== buckling against closed forms ==')
E, v, t, b = 200000.0, 0.3, 1.0, 100.0
iso = dict(name='lam-mat:t-steel', e=E, v=v, g=0.0, thickness=t, t=0.0, c=0.0, s=0.0, source_material_ref='',
           basis_json='{}')
mi = mgr({'LaminateIsotropicMaterial': [iso],
          'LaminateProperty': [dict(name='lam:t-steel', stacking_json='[0]', plies_json='["lam-mat:t-steel"]',
                                    source_layup_ref='')],
          'LaminatePlateStructure': [dict(name='lam-plate:t-steel', property_ref='lam:t-steel', a=b, b=b,
                                          constraints_json='"PINNED"', Nxx=-1.0, Nyy=0.0, Nxy=0.0, m=10, n=10)]})
Dp = E * t ** 3 / (12 * (1 - v * v))
ncr = 4 * math.pi ** 2 * Dp / b ** 2
pb = cb.plate_buckling(mi, 'lam-plate:t-steel')
check('isotropic square plate, simply supported: factor = 4 pi^2 D / b^2 = %.4f N/mm' % ncr,
      abs(pb['checks']['buckling']['lowest_factor'] - ncr) / ncr < 1e-6, pb.get('checks'))
check('converged between (10, 10) and (14, 14)', pb['checks']['convergence']['verdict'] == 'passes')
Dm = r3['D_N_mm']
a_ = b_ = 300.0
nx_cr = min(math.pi ** 2 / b_ ** 2 * (Dm[0][0] * (k * b_ / a_) ** 2 + 2 * (Dm[0][1] + 2 * Dm[2][2])
                                     + Dm[1][1] * (a_ / (k * b_)) ** 2) for k in range(1, 8))
pbb = cb.plate_buckling(M, 'lam-plate:birch-0-90-0-300-pinned')
check('birch [0/90/0] 300 x 300 pinned: factor = specially orthotropic closed form %.4f N/mm' % nx_cr,
      abs(pbb['checks']['buckling']['lowest_factor'] - nx_cr) / nx_cr < 1e-4, pbb['checks'])
check('the plate holds the unit load (factor > 1): passes', pbb['verdict'] == 'passes')
check('no load: refused', not cb.plate_buckling(mgr({'LaminatePlateStructure': [dict(
    name='lam-plate:t0', property_ref='lam:birch-0-90-0-3mm', a=300.0, b=300.0, constraints_json='"PINNED"',
    Nxx=0.0, Nyy=0.0, Nxy=0.0, m=10, n=10)]}), 'lam-plate:t0')['ok'])

print('== strength against sigma = Qbar z kappa ==')
from plant_composites.custom.clt import q_matrix  # noqa: E402
import numpy as np  # noqa: E402
sc = cb.strength_case(M, 'lam-case:birch-0-90-0-bend-10')
kap = np.linalg.inv(np.array(Dm)) @ np.array([10.0, 0.0, 0.0])
Q = q_matrix(E1, E2, G12, NU)
s1_bot = -1.5 * (Q[0][0] * kap[0] + Q[0][1] * kap[1])            # ply 1 (0 deg) at z = -1.5: sigma1 = sigma_x
row0 = sc['margins'][0]
check('row 0 is ply 1 at z = -1.5, labelled bottom (from the stress table)', row0['z_mm'] == -1.5
      and row0['position'] == 'bot', row0)
check('ply 1 bottom: c1 margin = 56.3 / |sigma1| - 1 with sigma1 = %.4f MPa (hand)' % s1_bot,
      abs(row0['margin_c1'] - (56.3 / abs(s1_bot) - 1)) < 1e-3, row0)
check('t1 and c2 not held: their margins are None (never -1)', all(r['margin_t1'] is None and r['margin_c2'] is None
                                                                  for r in sc['margins']))
check('round-off shear is unloaded, not a 1e18 margin', all(r['margin_s'] == 'unloaded' for r in sc['margins']))
check('a loaded mode without its allowable keeps the verdict unknown', sc['verdict'] == 'unknown'
      and 't1' in sc['loaded_modes_without_allowable'])
full = dict(mat, name='lam-mat:t-full', t1=100.0, c2=5.0)
mf = mgr({'LaminateOrthotropicMaterial': [full, dict(full, name='lam-mat:t-weak', c1=1.0)],
          'LaminateProperty': [dict(name='lam:t-full', stacking_json='[0, 90, 0]', plies_json=json.dumps(['lam-mat:t-full'] * 3),
                                    source_layup_ref=''),
                               dict(name='lam:t-weak', stacking_json='[0, 90, 0]', plies_json=json.dumps(['lam-mat:t-weak'] * 3),
                                    source_layup_ref='')],
          'LaminateStrengthCase': [dict(name='lam-case:t-full', property_ref='lam:t-full', Mxx=10.0),
                                   dict(name='lam-case:t-weak', property_ref='lam:t-weak', Mxx=10.0)]})
check('every loaded allowable held and above the stress: passes', cb.strength_case(mf, 'lam-case:t-full')['verdict'] == 'passes')
check('a 1 MPa compression allowable under 6.9 MPa: fails', cb.strength_case(mf, 'lam-case:t-weak')['verdict'] == 'fails')
check('a missing ply material is refused, the ply named', 'ply 1' in ' '.join(cb.laminate_property(mgr({'LaminateProperty': [
    dict(name='lam:t-x', stacking_json='[0, 90]', plies_json=json.dumps([mat['name'], 'lam-mat:nope']),
         source_layup_ref='')]}), 'lam:t-x').get('missing', [])))

print('== through the solution graph ==')
import importlib  # noqa: E402
from polariNoCode.analysis_calls import is_read_only  # noqa: E402
check('one solution per analysis, all callables read-only', len(SEED_LMC_SOLUTIONS) == len(SEED_LMC_ANALYSES) == 3
      and all(is_read_only(getattr(importlib.import_module(a['callable_ref'].split(':')[0]), a['callable_ref'].split(':')[1]))
              for a in SEED_LMC_ANALYSES))

print('%d/%d checks passed' % (len(PASSED), len(PASSED) + len(FAILED)))
sys.exit(1 if FAILED else 0)
