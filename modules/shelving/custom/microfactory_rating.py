"""
@module shelving.custom.microfactory_rating

mfc (MICROFACTORY_CONFIG_PLAN). Rating benchmarks, solve order and load factors for microfactory configurations.

D-mfc-5 (Dustin, 2026-12-23): ratings are solved from the lowest class up, and a class is unlocked only when every
lower class is solved. Each class has a BENCHMARK sample, used for now in place of real sub-assemblies. A benchmark
is the class's full mass as a rigid point load, with no geometry yet. It names the OSE part it stands for
(openmachines_rating_samples). Its insertion force, attachment points and extent are UNKNOWN, never defaulted.

D-mfc-1 (Dustin, 2026-12-23), the load factors: every load is checked against all the standards below at once, and
each gets its own margin. A failing standard is reported, never dropped. The EU Annex I set governs by default
because it is complete and free to read. The OSHA brake rules apply alongside it. Each ganged motor actuator
survives K_MOTOR_FAULTS failed motors. That is our own declared choice, not a standard's: the remaining motors must
still meet the load times the governing static coefficient.

Pure data and pure functions; writes nothing.
"""
from openmachines import openmachines_rating_samples as RS

G_N = 9.80665  # m/s2, standard gravity (CGPM 1901)

EU = ('Directive 2006/42/EC (Machinery), Annex I, read from the EU Publications Office copy of the OJ text, '
      'http://publications.europa.eu/resource/celex/32006L0042 (read 2026-12-23); replaced by Regulation (EU) '
      '2023/1230 from 20 Jan 2027 - its coefficients not yet read')
OSHA_179 = '29 CFR 1910.179, https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.179 (read 2026-12-23)'

#: Coefficients by standard. key -> (value, what it applies to, quoted text, source).
FACTORS = {
    'eu': {
        'static_test_powered': (1.25, 'static test of machinery other than manually operated',
                                '"(b) other machinery: 1,25"', EU + ' §4.1.2.3'),
        'static_test_manual': (1.5, 'static test of manually operated machinery and lifting accessories',
                               '"(a) manually-operated machinery and lifting accessories: 1,5"', EU + ' §4.1.2.3'),
        'dynamic_test': (1.1, 'dynamic test of machinery', '"as a general rule, equal to 1,1"', EU + ' §4.1.2.3'),
        'rope': (5.0, 'ropes and their terminations in machinery', '"As a general rule, this coefficient is equal to 5"',
                 EU + ' §4.1.2.4'),
        'chain': (4.0, 'lifting chains in machinery', '"equal to 4"', EU + ' §4.1.2.4'),
        'textile_accessory': (7.0, 'textile ropes and slings used as lifting accessories',
                              '"equal to 7, provided the materials used are shown to be of very good quality"',
                              EU + ' §4.1.2.5'),
    },
    'osha': {
        'rope': (5.0, 'crane hoist rope: rated load per part of rope at most 20 % of its nominal breaking strength',
                 '"The rated load divided by the number of parts of rope shall not exceed 20 percent of the nominal '
                 'breaking strength"', OSHA_179 + ' (h)(2)(i)'),
        'load_test': (1.25, 'crane load test, at most', '"Test loads shall not be more than 125 percent of the rated '
                      'load unless otherwise recommended by the manufacturer"', OSHA_179 + ' (k)(2)'),
        'holding_brake': (1.25, 'holding brake torque vs full-load hoisting torque (non-mechanical control braking); '
                          '1.00 each when two holding brakes are fitted', 'holding brake torque 125 % of full-load '
                          'hoisting torque; "Holding brakes on hoists shall be applied automatically when power is '
                          'removed"', OSHA_179 + ' (f)(2)'),
    },
}
GOVERNING = 'eu'
#: A belt as the lifting member: none of these texts gives it a coefficient (EU §4.1.2.4 covers ropes and chains).
#: A belt hoist's factor is therefore UNKNOWN, and it is reported as a named gap.
NO_COEFFICIENT = ('belt',)

K_MOTOR_FAULTS = 1
K_BASIS = 'declared (D-mfc-1, Dustin 2026-12-23): survive one motor failure; no cited standard requires motor redundancy'


def benchmarks():
    """-> one benchmark per rating class, lowest first."""
    picks = {b['class_kg']: b for b in RS.by_class()}
    out = []
    for c in RS.CLASSES_KG:
        p = picks[c]
        out.append(dict(
            name='mfc-bench:%gkg' % c, class_kg=c, level=RS.level_of(c), mass_kg=c, weight_n=c * G_N,
            stands_for=(p['sample'] or {}).get('name'), nearest_above=(p['above'] or {}).get('name'),
            geometry=None, insertion_force_n=None, attach_points=None,
            basis='the class\'s full mass as a rigid point load (D-mfc-5); geometry, insertion force and '
                  'attachment points unknown'))
    return out


def next_to_solve(solved):
    """The lowest class not yet solved, or None when all are solved. `solved` is a set of class_kg values. A class
    with a lower class unsolved is never offered (D-mfc-5)."""
    for c in RS.CLASSES_KG:
        if c not in solved:
            return c
    return None


def may_solve(class_kg, solved):
    """True only when every lower class is solved."""
    return all(c in solved for c in RS.CLASSES_KG if c < class_kg)


def hoist_requirements(mass_kg, lifting_member=None, n_brakes=1):
    """The load-path requirements of hoisting `mass_kg`, per standard: dict standard -> {key: requirement}.
    lifting_member: 'rope' | 'chain' | 'belt' | 'screw' | None. A member with no coefficient is a named gap."""
    w = mass_kg * G_N
    out = {}
    for std, f in FACTORS.items():
        r = {}
        st = f.get('static_test_powered') or f.get('load_test')
        r['static_n'] = dict(value=w * st[0], factor=st[0], source=st[3])
        if 'dynamic_test' in f:
            r['dynamic_n'] = dict(value=w * f['dynamic_test'][0], factor=f['dynamic_test'][0], source=f['dynamic_test'][3])
        if lifting_member in ('rope', 'chain'):
            m = f.get(lifting_member)
            r['member_breaking_n'] = (dict(value=w * m[0], factor=m[0], source=m[3]) if m else
                                      dict(value=None, why='%s states no %s coefficient' % (std, lifting_member)))
        elif lifting_member in NO_COEFFICIENT:
            r['member_breaking_n'] = dict(value=None, why='no coefficient for a %s in these texts' % lifting_member)
        if 'holding_brake' in f:
            hb = f['holding_brake']
            r['holding_brake_x_full_load'] = dict(value=hb[0] if n_brakes == 1 else 1.0, source=hb[3],
                                                  note='each of %d brakes' % n_brakes)
        out[std] = r
    return out


def motors_needed(load_n, per_motor_n, k=K_MOTOR_FAULTS, factor=None):
    """Motors to gang so that with k failed, the rest meet load x factor (default: the governing static coefficient).
    -> dict(n, need_n, ...) or n None when a per-motor force is unknown or not positive."""
    f = FACTORS[GOVERNING]['static_test_powered'][0] if factor is None else factor
    need = load_n * f
    if per_motor_n is None or per_motor_n <= 0:
        return dict(n=None, need_n=need, factor=f, k=k, why='per-motor force unknown or not positive')
    import math
    working = math.ceil(need / per_motor_n - 1e-12)
    return dict(n=working + k, working=working, k=k, need_n=need, factor=f, per_motor_n=per_motor_n,
                margin_with_k_failed=working * per_motor_n / need - 1.0, k_basis=K_BASIS)
