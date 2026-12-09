"""
@module mech.mech_physics_equations_selftest
arc mpm-0: the simple parts' math models as rows. Checks: every equation evaluates to its hand value; every archetype
cites only equations that exist, with legal levels and roles; the families that point at these archetypes find them;
and the point of the exercise: EDITING a live EquationDefinition row changes the drivetrain check, the network and the
simulation with no code change.
"""
import json
import math
import types

from mech.mech_physics_equations_seed import (
    SEED_MECH_EQUATION_ROWS, SEED_MECH_PART_ARCHETYPES, SEED_MECH_PHYSICS_EQUATIONS, mech_eq, mech_part_math_seed_pairs,
)

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def near(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(abs(b), 1e-300)


#: (equation, bindings, hand value)
HAND = [
    ('eq-mech-trapezoidal-mean-diameter', {'d': 8, 'P': 2}, 7.0),
    ('eq-mech-trapezoidal-root-diameter', {'d': 8, 'P': 2, 'a': 0.25}, 5.5),
    ('eq-mech-lead-angle-tangent', {'L': 8, 'D': 7}, 8 / (math.pi * 7)),
    ('eq-mech-thread-flank-friction', {'mu': 0.15, 'alpha': math.radians(15)}, 0.15 / math.cos(math.radians(15))),
    ('eq-mech-leadscrew-efficiency', {'t': 0.3638, 'mu': 0.1553}, 0.3638 * (1 - 0.1553 * 0.3638) / (0.3638 + 0.1553)),
    ('eq-mech-leadscrew-backdrive-margin', {'t': 0.3638, 'mu': 0.1553}, 0.3638 - 0.1553),
    ('eq-mech-axial-stiffness-round-bar', {'E': 2e11, 'd': 0.0055, 'L': 0.3}, 2e11 * math.pi * 0.0055 ** 2 / 4 / 0.3),
    ('eq-mech-pulley-travel-per-rev', {'z': 20, 'p': 2}, 40.0),
    ('eq-mech-solid-cylinder-inertia', {'rho': 2700, 'r': 0.006, 'w': 0.0075},
     0.5 * (2700 * math.pi * 0.006 ** 2 * 0.0075) * 0.006 ** 2),
    ('eq-mech-linear-force-from-torque', {'k': 1, 'T': 0.45, 'i': 16, 'eta': 0.741, 's': 0.04},
     2 * math.pi * 0.45 * 16 * 0.741 / 0.04),
    ('eq-mech-linear-speed', {'n': 10, 's': 0.04, 'i': 16}, 0.025),
    ('eq-mech-reflected-mass', {'k': 1, 'J': 8.2e-6, 'i': 16, 's': 0.04}, 8.2e-6 * (2 * math.pi * 16 / 0.04) ** 2),
    ('eq-mech-axis-force-needed', {'m': 5, 'g': 9.80665, 'v': 1, 'M': 51.8, 'a': 1}, 5 * 9.80665 + 56.8),
    ('eq-mech-stepper-rotor-teeth', {'theta': 1.8}, 50.0),
    ('eq-mech-stepper-torque-angle', {'T_{a}': 0.63, 'N': 50, 'e': 0.003}, 0.63 * math.sin(0.15)),
    ('eq-mech-stepper-own-frequency', {'N': 50, 'T_{h}': 0.63, 'J': 8.2e-6}, math.sqrt(50 * 0.63 / 8.2e-6) / 2 / math.pi),
    ('eq-mech-damping-from-ratio', {'zeta': 0.05, 'N': 50, 'T_{h}': 0.63, 'J': 8.2e-6},
     2 * 0.05 * math.sqrt(50 * 0.63 * 8.2e-6)),
    ('eq-mech-stepper-copper-power', {'I': 1.7, 'R': 1.5}, 2 * 1.7 ** 2 * 1.5),
    ('eq-mech-motor-plate-pilot-bore', {'D_{p}': 22.0, 'c': 0.2}, 22.2),
    ('eq-mech-motor-plate-side', {'S_{f}': 42.3, 'm': 6.0}, 54.3),
    ('eq-mech-screw-length-max-blind', {'t': 5.0, 'h': 3.8, 'g': 0.5}, 8.3),
    ('eq-mech-screw-length-min-engaged', {'t': 5.0, 'k': 1.0, 'd': 3.0}, 8.0),
]


def main():
    names = {e['name'] for e in SEED_MECH_PHYSICS_EQUATIONS}
    check('every equation has a hand check', names == {h[0] for h in HAND}, names ^ {h[0] for h in HAND})
    for n, b, want in HAND:
        got = mech_eq(n, **b)
        check('%s = %.6g (hand)' % (n, want), near(got, want), got)
    check('equation names are mech-prefixed (eq-mech-*)', all(n.startswith('eq-mech-') for n in names))
    check('every equation row carries its symbols with meanings and a basis',
          all(json.loads(r['definition'])['variableBindings'] and json.loads(r['definition'])['basis']
              for r in SEED_MECH_EQUATION_ROWS))
    # archetypes: refs resolve, levels legal, roles known (composition's own report)
    from composition.objects.archetype._shared import EQUATION_LEVELS
    from composition.custom.part_roles import ROLE_REQUIREMENTS
    from motors.physics_equations_seed import SEED_PHYSICS_EQUATIONS
    known = names | {e['name'] for e in SEED_PHYSICS_EQUATIONS}
    refs = [e for a in SEED_MECH_PART_ARCHETYPES for e in json.loads(a['equation_refs_json'])]
    check('every archetype equation ref exists', all(e['name'] in known for e in refs),
          [e['name'] for e in refs if e['name'] not in known])
    check('every archetype ref has a legal level', all(e['level'] in EQUATION_LEVELS for e in refs))
    check('every archetype role is a known composition role',
          all(r in ROLE_REQUIREMENTS for a in SEED_MECH_PART_ARCHETYPES for r in json.loads(a['role_refs_json'])))
    used = {e['name'] for e in refs}
    check('every mech equation is used by at least one part model', names <= used, names - used)
    from mech.mech_motion_seed import mech_seed_pairs
    pairs = mech_seed_pairs()
    fams = {r['name']: r for c, _, rows in pairs if c == 'MechPartFamily' for r in rows}
    arch = {r['name'] for c, _, rows in pairs if c == 'PartArchetypeDefinition' for r in rows}
    for f in ('leadscrew-tr8', 'belt-gt2', 'pulley-gt2', 'rail-mgn'):
        check('family %s finds its math model %s' % (f, fams[f]['archetype_ref']), fams[f]['archetype_ref'] in arch)
    check('the seed pairs carry 22 equations and 8 archetypes (+ motor plate, shaft coupling, 2026-12-08)',
          [len(r) for _, _, r in mech_part_math_seed_pairs()] == [22, 8])
    # ADJUSTABLE: an edited live row changes the results with no code change
    from mech import mech_network_sim_selftest as S
    from mech.custom.mech_drivetrain import drivetrain_check
    from mech.custom import mech_network as MN
    m = S._mgr()
    base = drivetrain_check(m, 'mech-train:z-tr8-4118m')
    k0 = MN._screw_k(m, 'mech-drive:lead-screw', {'d': 8, 'pitch': 2, 'lead': 8}, 300)[0]
    eff = next(r for r in SEED_MECH_EQUATION_ROWS if r['name'] == 'eq-mech-leadscrew-efficiency')
    blob = json.loads(eff['definition'])
    blob['latexExpression'] = r'\frac{t \cdot (1 - \mu \cdot t)}{t + \mu} \cdot \frac{1}{2}'   # a halving edit
    m.objectTables['EquationDefinition'] = {eff['name']: types.SimpleNamespace(name=eff['name'],
                                                                                definition=json.dumps(blob))}
    edited = drivetrain_check(m, 'mech-train:z-tr8-4118m')
    check('editing the live efficiency row halves the lead screw efficiency in the drivetrain check',
          near(edited['mech_axis_drive_efficiency'], base['mech_axis_drive_efficiency'] / 2),
          (base['mech_axis_drive_efficiency'], edited['mech_axis_drive_efficiency']))
    check('... and the carriage force with it',
          near(edited['table'][0]['axis_force_n'], base['table'][0]['axis_force_n'] / 2))
    stiff = next(r for r in SEED_MECH_EQUATION_ROWS if r['name'] == 'eq-mech-axial-stiffness-round-bar')
    b2 = json.loads(stiff['definition'])
    b2['latexExpression'] = r'\frac{\pi \cdot E \cdot d^{2}}{4 \cdot L} \cdot 2'
    m.objectTables['EquationDefinition'][stiff['name']] = types.SimpleNamespace(name=stiff['name'],
                                                                               definition=json.dumps(b2))
    k1 = MN._screw_k(m, 'mech-drive:lead-screw', {'d': 8, 'pitch': 2, 'lead': 8}, 300)[0]
    check('editing the live stiffness row doubles the screw spring in the network', near(k1, 2 * k0), (k0, k1))
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
