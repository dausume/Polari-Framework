"""
@module mech.custom.contact_forces

cft-3 (CONTACT_AND_FASTENING_PLAN, levels C2-curved and C3): insertion
forces and Hertz contact. "How hard do I push to assemble this, and is
the surface crushed where a ball or roller touches?"

Every function is PURE: numbers in, one dict out. No rows, no manager,
no I/O. Units are SI throughout — metres, newtons, pascals, newton-
metres, radians — and every result carries its `units` map. The
assembly-step wiring (reading fits, materials and the tool's capability
rows) is a later slice (cft-7); nothing here is seeded as an analysis.

Result shape (every function):
  {'check':       what was computed,
   'status':      'evaluated' | 'not-evaluated',
   'missing':     [names of inputs that were None]   (not-evaluated),
   'why':         reason it was not evaluated        (not-evaluated),
   'inputs':      every input as given,
   'formula':     the formula(s) used, as text,
   'assumptions': list of the assumptions the formula needs,
   'basis':       the textbook source,
   'units':       {result key: unit},
   ...results}

A missing input (None) is NEVER replaced by a default modulus, Poisson
ratio, friction coefficient, strength or force limit: the result is
`not-evaluated` and names what is missing. An out-of-range input (a
negative modulus, a hub thinner than nothing) is also `not-evaluated`,
with the reason. The ONLY defaulted input is geometric: a shaft inner
diameter of 0 means a solid shaft.

Sources:
  LAME   Shigley's Mechanical Engineering Design, 10th ed., §3-16
         "Press and shrink fits", eqs. 3-56, 3-57 (thick-walled
         cylinders, Lamé); Roark's Formulas for Stress and Strain,
         7th ed., table 13.5 (thick-walled cylinders).
  SNAP   Bayer MaterialScience "Snap-Fit Joints for Plastics — A Design
         Guide" (cantilever: ε = 1.5·h·y/l², P = (b·h²/6)·E·ε/l, mating
         force W = P·(μ + tan α)/(1 − μ·tan α)); the same forms are in
         BASF / Covestro snap-fit guides.
  HERTZ  K. L. Johnson, Contact Mechanics (1985), §4.2 eqs. 4.22-4.23
         (sphere, point contact) and §4.3 eqs. 4.43-4.45 (parallel
         cylinders, line contact); E* and R as in §4.2.
  COUL   Coulomb friction, F = μ·N (any statics text).

@consumers mech.mech_contact_selftest; the cft-7 step checks
"""

import math

BASIS_LAME = ("Shigley's Mechanical Engineering Design 10th ed. §3-16 "
              "eqs. 3-56/3-57 (Lamé thick-walled cylinders); Roark 7th ed. "
              "table 13.5")
BASIS_SNAP = ("Bayer MaterialScience 'Snap-Fit Joints for Plastics — A "
              "Design Guide', straight cantilever, constant section")
BASIS_HERTZ_POINT = "Johnson, Contact Mechanics (1985) §4.2 eqs. 4.22-4.23"
BASIS_HERTZ_LINE = "Johnson, Contact Mechanics (1985) §4.3 eqs. 4.43-4.45"
BASIS_COULOMB = "Coulomb friction F = μ·N"


# ── shared helpers ────────────────────────────────────────────────


def _missing(**named):
    """Names of the inputs that are None (order kept)."""
    return [k for k, v in named.items() if v is None]


def _not_evaluated(check, inputs, formula, basis, missing=None, why=''):
    missing = list(missing or [])
    if missing and not why:
        why = 'missing input(s): ' + ', '.join(missing)
    return {'check': check, 'status': 'not-evaluated', 'missing': missing,
            'why': why, 'inputs': inputs, 'formula': formula,
            'assumptions': [], 'basis': basis, 'units': {}}


def _range(value):
    """A scalar or a (min, max) pair -> (lo, hi, is_range). None stays
    None. Raises ValueError for a pair with lo > hi."""
    if value is None:
        return None, None, False
    if isinstance(value, (tuple, list)):
        if len(value) != 2 or value[0] is None or value[1] is None:
            return None, None, True
        lo, hi = float(value[0]), float(value[1])
        if lo > hi:
            raise ValueError(f'range min {lo} > max {hi}')
        return lo, hi, True
    v = float(value)
    return v, v, False


def combined_modulus(E1, nu1, E2, nu2):
    """Hertz contact modulus E* [Pa]:
        1/E* = (1 − ν₁²)/E₁ + (1 − ν₂²)/E₂        (Johnson eq. 4.17 form)
    E1, E2 in Pa; nu1, nu2 dimensionless. -> dict with 'E_star_pa'."""
    inputs = {'E1_pa': E1, 'nu1': nu1, 'E2_pa': E2, 'nu2': nu2}
    formula = '1/E* = (1 − ν1²)/E1 + (1 − ν2²)/E2'
    miss = _missing(E1=E1, nu1=nu1, E2=E2, nu2=nu2)
    if miss:
        return _not_evaluated('combined-modulus', inputs, formula,
                              BASIS_HERTZ_POINT, miss)
    if E1 <= 0 or E2 <= 0 or not (-1 < nu1 < 0.5 + 1e-12) \
            or not (-1 < nu2 < 0.5 + 1e-12):
        return _not_evaluated('combined-modulus', inputs, formula,
                              BASIS_HERTZ_POINT,
                              why='E must be > 0 and −1 < ν ≤ 0.5')
    inv = (1 - nu1 ** 2) / E1 + (1 - nu2 ** 2) / E2
    return {'check': 'combined-modulus', 'status': 'evaluated',
            'inputs': inputs, 'formula': formula,
            'assumptions': ['linear elastic, isotropic bodies'],
            'basis': BASIS_HERTZ_POINT, 'units': {'E_star_pa': 'Pa'},
            'E_star_pa': 1.0 / inv}


def effective_radius(R1, R2=None):
    """Effective (relative) radius R [m] for two curved bodies:
        1/R = 1/R1 + 1/R2
    R2 None or math.inf = a flat. A CONCAVE surface (ball in a race
    groove, pin in a bore) is given a NEGATIVE radius; R must come out
    positive or the bodies conform and Hertz does not apply."""
    inputs = {'R1_m': R1, 'R2_m': R2}
    formula = '1/R = 1/R1 + 1/R2 (R2 = ∞ for a flat; concave radius < 0)'
    if R1 is None:
        return _not_evaluated('effective-radius', inputs, formula,
                              BASIS_HERTZ_POINT, ['R1'])
    if R1 == 0 or R2 == 0:
        return _not_evaluated('effective-radius', inputs, formula,
                              BASIS_HERTZ_POINT, why='a radius of 0 is a '
                              'sharp edge, not a Hertz contact')
    inv = 1.0 / R1 + (0.0 if R2 is None or math.isinf(R2) else 1.0 / R2)
    if inv <= 0:
        return _not_evaluated('effective-radius', inputs, formula,
                              BASIS_HERTZ_POINT, why='1/R ≤ 0: the surfaces '
                              'conform (concave radius ≤ convex radius); '
                              'Hertz does not apply')
    return {'check': 'effective-radius', 'status': 'evaluated',
            'inputs': inputs, 'formula': formula,
            'assumptions': ['smooth, non-conforming surfaces'],
            'basis': BASIS_HERTZ_POINT, 'units': {'R_eff_m': 'm'},
            'R_eff_m': 1.0 / inv}


# ── C3 press fit ──────────────────────────────────────────────────


def press_fit_pressure(interference_m, d_m, hub_outer_d_m,
                       E_shaft_pa, nu_shaft, E_hub_pa, nu_hub,
                       shaft_inner_d_m=0.0):
    """Interface pressure p [Pa] for a DIAMETRAL interference δ [m] at
    nominal diameter d [m], hub outer diameter D [m], shaft inner
    diameter d_i [m] (0 = solid). Lamé (Shigley eq. 3-56, written with
    diametral δ and diameters, which is the same as radial δ over R):

        p = δ / ( d·[ (1/E_hub)·((D² + d²)/(D² − d²) + ν_hub)
                    + (1/E_shaft)·((d² + d_i²)/(d² − d_i²) − ν_shaft) ] )

    Same material, solid shaft, this reduces to p = E·δ·(D² − d²)/(2·d·D²).
    δ ≤ 0 is a clearance (or line-to-line) fit: p = 0.
    -> dict with 'pressure_pa'."""
    inputs = {'interference_m': interference_m, 'd_m': d_m,
              'hub_outer_d_m': hub_outer_d_m, 'shaft_inner_d_m':
              shaft_inner_d_m, 'E_shaft_pa': E_shaft_pa,
              'nu_shaft': nu_shaft, 'E_hub_pa': E_hub_pa, 'nu_hub': nu_hub}
    formula = ('p = δ / (d·[(1/Eo)((D²+d²)/(D²−d²) + νo) + '
               '(1/Ei)((d²+di²)/(d²−di²) − νi)])')
    miss = _missing(interference=interference_m, d=d_m,
                    hub_outer_d=hub_outer_d_m, shaft_inner_d=shaft_inner_d_m,
                    E_shaft=E_shaft_pa, nu_shaft=nu_shaft, E_hub=E_hub_pa,
                    nu_hub=nu_hub)
    if miss:
        return _not_evaluated('press-fit-pressure', inputs, formula,
                              BASIS_LAME, miss)
    d, D, di = float(d_m), float(hub_outer_d_m), float(shaft_inner_d_m)
    if not (0 <= di < d < D):
        return _not_evaluated('press-fit-pressure', inputs, formula,
                              BASIS_LAME, why='need 0 ≤ shaft inner d < d < '
                              'hub outer D')
    if E_shaft_pa <= 0 or E_hub_pa <= 0:
        return _not_evaluated('press-fit-pressure', inputs, formula,
                              BASIS_LAME, why='moduli must be > 0')
    hub_term = ((D ** 2 + d ** 2) / (D ** 2 - d ** 2) + nu_hub) / E_hub_pa
    shaft_term = ((d ** 2 + di ** 2) / (d ** 2 - di ** 2) - nu_shaft) \
        / E_shaft_pa
    delta = float(interference_m)
    p = max(delta, 0.0) / (d * (hub_term + shaft_term))
    return {'check': 'press-fit-pressure', 'status': 'evaluated',
            'inputs': inputs, 'formula': formula,
            'assumptions': ['linear elastic, isotropic; no yielding',
                            'plane stress, hub and shaft the same length',
                            'δ ≤ 0 (clearance) gives p = 0'],
            'basis': BASIS_LAME, 'units': {'pressure_pa': 'Pa'},
            'clearance': delta <= 0, 'pressure_pa': p}


def press_fit(interference_m, d_m, hub_outer_d_m, length_m,
              E_shaft_pa, nu_shaft, E_hub_pa, nu_hub, mu,
              shaft_inner_d_m=0.0):
    """Press fit of a shaft or pin into a hub or bore.

    interference_m  DIAMETRAL interference δ [m], a scalar or a
                    (min, max) pair from the fit's tolerance range
    d_m             nominal interface diameter [m]
    hub_outer_d_m   hub outer diameter D [m]
    length_m        engaged length L [m]
    E_*_pa, nu_*    Young's modulus [Pa] and Poisson ratio of each part
    mu              interface friction coefficient (axial, for pressing)
    shaft_inner_d_m 0 for a solid shaft [m]

    Per interference value (Shigley §3-16):
      p        Lamé interface pressure [Pa]          (press_fit_pressure)
      F        insertion force = μ·p·π·d·L [N]
      T        holding torque  = F·d/2 = μ·p·π·d²·L/2 [N·m]
      σ_t,hub  hub hoop stress at the bore = p·(D² + d²)/(D² − d²) [Pa]
      σ_t,sh   shaft hoop stress at the surface
               = −p·(d² + d_i²)/(d² − d_i²) [Pa] (= −p for a solid shaft)

    p is linear in δ, so a (min, max) interference gives a (min, max)
    force in the same ratio. -> dict with '*_min' / '*_max' keys (equal
    for a scalar interference)."""
    inputs = {'interference_m': interference_m, 'd_m': d_m,
              'hub_outer_d_m': hub_outer_d_m, 'length_m': length_m,
              'shaft_inner_d_m': shaft_inner_d_m, 'E_shaft_pa': E_shaft_pa,
              'nu_shaft': nu_shaft, 'E_hub_pa': E_hub_pa, 'nu_hub': nu_hub,
              'mu': mu}
    formula = ('p (Lamé, see press_fit_pressure); F = μ·p·π·d·L; '
               'T = F·d/2; σ_t,hub = p·(D²+d²)/(D²−d²); '
               'σ_t,shaft = −p·(d²+di²)/(d²−di²)')
    miss = _missing(interference=interference_m, d=d_m,
                    hub_outer_d=hub_outer_d_m, length=length_m,
                    shaft_inner_d=shaft_inner_d_m, E_shaft=E_shaft_pa,
                    nu_shaft=nu_shaft, E_hub=E_hub_pa, nu_hub=nu_hub, mu=mu)
    try:
        lo, hi, is_range = _range(interference_m)
    except ValueError as e:
        return _not_evaluated('press-fit', inputs, formula, BASIS_LAME,
                              why=str(e))
    if lo is None and 'interference' not in miss:
        miss.insert(0, 'interference (min or max)')
    if miss:
        return _not_evaluated('press-fit', inputs, formula, BASIS_LAME, miss)
    if length_m <= 0 or mu < 0:
        return _not_evaluated('press-fit', inputs, formula, BASIS_LAME,
                              why='need length > 0 and μ ≥ 0')
    out = {}
    for tag, delta in (('min', lo), ('max', hi)):
        pr = press_fit_pressure(delta, d_m, hub_outer_d_m, E_shaft_pa,
                                nu_shaft, E_hub_pa, nu_hub, shaft_inner_d_m)
        if pr['status'] != 'evaluated':
            pr['check'] = 'press-fit'
            pr['inputs'] = inputs
            return pr
        p = pr['pressure_pa']
        d, D, di = float(d_m), float(hub_outer_d_m), float(shaft_inner_d_m)
        F = mu * p * math.pi * d * length_m
        out[f'pressure_pa_{tag}'] = p
        out[f'insertion_force_n_{tag}'] = F
        out[f'holding_torque_nm_{tag}'] = F * d / 2.0
        out[f'hub_hoop_stress_pa_{tag}'] = p * (D ** 2 + d ** 2) \
            / (D ** 2 - d ** 2)
        out[f'shaft_hoop_stress_pa_{tag}'] = -p * (d ** 2 + di ** 2) \
            / (d ** 2 - di ** 2)
        out[f'clearance_{tag}'] = pr['clearance']
    units = {}
    for k in out:
        if k.startswith('pressure') or 'stress' in k:
            units[k] = 'Pa'
        elif k.startswith('insertion'):
            units[k] = 'N'
        elif k.startswith('holding'):
            units[k] = 'N·m'
    return dict({'check': 'press-fit', 'status': 'evaluated',
                 'inputs': inputs, 'formula': formula,
                 'assumptions': ['linear elastic, isotropic; no yielding — '
                                 'compare the hub hoop stress with the hub '
                                 'material\'s strength separately',
                                 'plane stress, hub and shaft the same length',
                                 'one friction coefficient for pressing and '
                                 'for torque; static breakaway is not '
                                 'separated from kinetic pressing',
                                 'no lead-in chamfer, no surface smoothing '
                                 '(real interference is reduced by '
                                 'roughness)'],
                 'basis': BASIS_LAME, 'units': units,
                 'is_range': is_range}, **out)


# ── C3 snap fit ───────────────────────────────────────────────────


def snap_fit_cantilever(E_pa, width_m, thickness_m, length_m,
                        deflection_m, lead_in_angle_rad, mu,
                        allowable_strain=None):
    """Straight cantilever snap hook of constant rectangular section.

    E_pa               modulus [Pa] (a polymer supplier's guide uses the
                       SECANT modulus at the strain reached; that is the
                       caller's choice and is echoed back)
    width_m (b), thickness_m (h), length_m (L), deflection_m (y) [m]
    lead_in_angle_rad  α, the hook's lead-in (mating) angle [rad]
    mu                 friction between hook and mating part
    allowable_strain   optional; when given, the peak strain is checked

    Constant-section, small-deflection forms (Bayer guide; beam theory):
      I = b·h³/12                         [m⁴]
      P = 3·E·I·y/L³                      deflection force at the tip [N]
      ε = 3·h·y/(2·L²)                    peak strain at the root [-]
      W = P·(μ + tan α)/(1 − μ·tan α)     mating (push-on) force [N]
    If 1 − μ·tan α ≤ 0 the hook is self-locking: no push can mate it,
    W = ∞ and `self_locking` is True."""
    inputs = {'E_pa': E_pa, 'width_m': width_m, 'thickness_m': thickness_m,
              'length_m': length_m, 'deflection_m': deflection_m,
              'lead_in_angle_rad': lead_in_angle_rad, 'mu': mu,
              'allowable_strain': allowable_strain}
    formula = ('I = b·h³/12; P = 3·E·I·y/L³; ε = 3·h·y/(2·L²); '
               'W = P·(μ + tan α)/(1 − μ·tan α)')
    miss = _missing(E=E_pa, width=width_m, thickness=thickness_m,
                    length=length_m, deflection=deflection_m,
                    lead_in_angle=lead_in_angle_rad, mu=mu)
    if miss:
        return _not_evaluated('snap-fit-cantilever', inputs, formula,
                              BASIS_SNAP, miss)
    if E_pa <= 0 or width_m <= 0 or thickness_m <= 0 or length_m <= 0 \
            or deflection_m < 0 or mu < 0 \
            or not (0 <= lead_in_angle_rad < math.pi / 2):
        return _not_evaluated('snap-fit-cantilever', inputs, formula,
                              BASIS_SNAP, why='need E, b, h, L > 0; y, μ ≥ 0; '
                              '0 ≤ α < π/2')
    I = width_m * thickness_m ** 3 / 12.0
    P = 3.0 * E_pa * I * deflection_m / length_m ** 3
    eps = 3.0 * thickness_m * deflection_m / (2.0 * length_m ** 2)
    t = math.tan(lead_in_angle_rad)
    denom = 1.0 - mu * t
    self_locking = denom <= 0
    W = math.inf if self_locking else P * (mu + t) / denom
    if allowable_strain is None:
        strain_check = {'status': 'not-evaluated',
                        'missing': ['allowable_strain'],
                        'why': 'no allowable strain given'}
    else:
        strain_check = {'status': 'evaluated',
                        'verdict': 'pass' if eps <= allowable_strain
                        else 'fail',
                        'strain': eps, 'allowable_strain': allowable_strain,
                        'margin': allowable_strain - eps}
    return {'check': 'snap-fit-cantilever', 'status': 'evaluated',
            'inputs': inputs, 'formula': formula,
            'assumptions': ['constant rectangular section along L',
                            'small deflection (y ≪ L), linear elastic '
                            '(Euler-Bernoulli beam), root fully fixed',
                            'a tapered hook or a root fillet changes both '
                            'P and ε; these forms do not cover them'],
            'basis': BASIS_SNAP,
            'units': {'second_moment_m4': 'm⁴', 'deflection_force_n': 'N',
                      'peak_strain': '-', 'mating_force_n': 'N'},
            'second_moment_m4': I, 'deflection_force_n': P,
            'peak_strain': eps, 'mating_force_n': W,
            'self_locking': self_locking, 'strain_check': strain_check}


# ── C3 sliding insertion ──────────────────────────────────────────


def sliding_insertion(normal_n, mu_static, mu_kinetic):
    """Push to slide a part in against a normal force N [N]:
        F_static  = μ_s·N   breakaway [N]
        F_kinetic = μ_k·N   while moving [N]
    Both μ are inputs; a missing one is not-evaluated (never 'assume
    μ_k = μ_s')."""
    inputs = {'normal_n': normal_n, 'mu_static': mu_static,
              'mu_kinetic': mu_kinetic}
    formula = 'F_static = μ_s·N; F_kinetic = μ_k·N'
    miss = _missing(normal=normal_n, mu_static=mu_static,
                    mu_kinetic=mu_kinetic)
    if miss:
        return _not_evaluated('sliding-insertion', inputs, formula,
                              BASIS_COULOMB, miss)
    if normal_n < 0 or mu_static < 0 or mu_kinetic < 0:
        return _not_evaluated('sliding-insertion', inputs, formula,
                              BASIS_COULOMB, why='need N, μ ≥ 0')
    return {'check': 'sliding-insertion', 'status': 'evaluated',
            'inputs': inputs, 'formula': formula,
            'assumptions': ['Coulomb friction, independent of area and '
                            'speed', 'N constant along the stroke'],
            'basis': BASIS_COULOMB,
            'units': {'static_force_n': 'N', 'kinetic_force_n': 'N'},
            'static_force_n': mu_static * normal_n,
            'kinetic_force_n': mu_kinetic * normal_n}


# ── C2 Hertz contact ──────────────────────────────────────────────


def _hertz_inputs(E1, nu1, E2, nu2, R1, R2):
    """-> (E*, R, error-dict-or-None)."""
    em = combined_modulus(E1, nu1, E2, nu2)
    if em['status'] != 'evaluated':
        return None, None, em
    er = effective_radius(R1, R2)
    if er['status'] != 'evaluated':
        return None, None, er
    return em['E_star_pa'], er['R_eff_m'], None


def hertz_point(force_n, R1_m, E1_pa, nu1, E2_pa, nu2, R2_m=None):
    """Hertz point contact: sphere on flat (R2_m None) or sphere on
    sphere (R2_m given; negative for a concave seat). Johnson §4.2:

        1/E* = (1 − ν1²)/E1 + (1 − ν2²)/E2      1/R = 1/R1 + 1/R2
        a   = (3·F·R/(4·E*))^(1/3)    contact radius [m]
        p0  = 3·F/(2·π·a²)            peak pressure [Pa]
        p_m = F/(π·a²) = p0/1.5       mean pressure [Pa]
        δ   = a²/R                    approach of distant points [m]

    force_n [N], radii [m], moduli [Pa]."""
    inputs = {'force_n': force_n, 'R1_m': R1_m, 'R2_m': R2_m,
              'E1_pa': E1_pa, 'nu1': nu1, 'E2_pa': E2_pa, 'nu2': nu2}
    formula = ('a = (3FR/(4E*))^(1/3); p0 = 3F/(2πa²); p_m = F/(πa²); '
               'δ = a²/R; 1/E* = (1−ν1²)/E1 + (1−ν2²)/E2; 1/R = 1/R1 + 1/R2')
    check = 'hertz-sphere-on-flat' if R2_m is None or math.isinf(R2_m) \
        else 'hertz-sphere-on-sphere'
    miss = _missing(force=force_n, R1=R1_m, E1=E1_pa, nu1=nu1, E2=E2_pa,
                    nu2=nu2)
    if miss:
        return _not_evaluated(check, inputs, formula, BASIS_HERTZ_POINT, miss)
    if force_n < 0:
        return _not_evaluated(check, inputs, formula, BASIS_HERTZ_POINT,
                              why='force must be ≥ 0 (compressive)')
    Es, R, err = _hertz_inputs(E1_pa, nu1, E2_pa, nu2, R1_m, R2_m)
    if err:
        return _not_evaluated(check, inputs, formula, BASIS_HERTZ_POINT,
                              err.get('missing'), err.get('why'))
    a = (3.0 * force_n * R / (4.0 * Es)) ** (1.0 / 3.0)
    if a == 0:
        p0 = pm = 0.0
    else:
        p0 = 3.0 * force_n / (2.0 * math.pi * a ** 2)
        pm = force_n / (math.pi * a ** 2)
    return {'check': check, 'status': 'evaluated', 'inputs': inputs,
            'formula': formula,
            'assumptions': ['linear elastic, isotropic, frictionless',
                            'smooth non-conforming surfaces, a ≪ R',
                            'no yielding — compare p0 with the material '
                            'separately (first yield at ≈ 0.62·p0 below '
                            'the surface for ν = 0.3, Johnson §6.2)'],
            'basis': BASIS_HERTZ_POINT,
            'units': {'E_star_pa': 'Pa', 'R_eff_m': 'm',
                      'contact_radius_m': 'm', 'peak_pressure_pa': 'Pa',
                      'mean_pressure_pa': 'Pa', 'approach_m': 'm'},
            'E_star_pa': Es, 'R_eff_m': R, 'contact_radius_m': a,
            'peak_pressure_pa': p0, 'mean_pressure_pa': pm,
            'approach_m': a ** 2 / R}


def hertz_line(force_n, length_m, R1_m, E1_pa, nu1, E2_pa, nu2, R2_m=None):
    """Hertz line contact: cylinder on flat (R2_m None) or parallel
    cylinders (R2_m given; negative for a concave groove). Johnson §4.3,
    with load per length P' = F/L:

        b   = √(4·F·R/(π·L·E*))      contact HALF-width [m]
        p0  = 2·F/(π·b·L)            peak pressure [Pa]
        p_m = F/(2·b·L) = (π/4)·p0   mean pressure [Pa]

    No approach is given: for a 2-D line contact it depends on how the
    bodies are supported far away (Johnson §4.3, the logarithmic term),
    so it is not a property of the contact alone."""
    inputs = {'force_n': force_n, 'length_m': length_m, 'R1_m': R1_m,
              'R2_m': R2_m, 'E1_pa': E1_pa, 'nu1': nu1, 'E2_pa': E2_pa,
              'nu2': nu2}
    formula = ('b = √(4FR/(πLE*)); p0 = 2F/(πbL); p_m = F/(2bL); '
               '1/E* = (1−ν1²)/E1 + (1−ν2²)/E2; 1/R = 1/R1 + 1/R2')
    check = 'hertz-cylinder-on-flat' if R2_m is None or math.isinf(R2_m) \
        else 'hertz-parallel-cylinders'
    miss = _missing(force=force_n, length=length_m, R1=R1_m, E1=E1_pa,
                    nu1=nu1, E2=E2_pa, nu2=nu2)
    if miss:
        return _not_evaluated(check, inputs, formula, BASIS_HERTZ_LINE, miss)
    if force_n < 0 or length_m <= 0:
        return _not_evaluated(check, inputs, formula, BASIS_HERTZ_LINE,
                              why='need force ≥ 0 and length > 0')
    Es, R, err = _hertz_inputs(E1_pa, nu1, E2_pa, nu2, R1_m, R2_m)
    if err:
        return _not_evaluated(check, inputs, formula, BASIS_HERTZ_LINE,
                              err.get('missing'), err.get('why'))
    b = math.sqrt(4.0 * force_n * R / (math.pi * length_m * Es))
    if b == 0:
        p0 = pm = 0.0
    else:
        p0 = 2.0 * force_n / (math.pi * b * length_m)
        pm = force_n / (2.0 * b * length_m)
    return {'check': check, 'status': 'evaluated', 'inputs': inputs,
            'formula': formula,
            'assumptions': ['linear elastic, isotropic, frictionless',
                            'smooth non-conforming surfaces, b ≪ R',
                            'uniform load along L (no edge or '
                            'misalignment effects)',
                            'plane strain; approach not given (depends on '
                            'the far-field support)',
                            'no yielding — compare p0 with the material '
                            'separately (first yield at ≈ 0.60·p0 below '
                            'the surface for ν = 0.3, Johnson §6.2)'],
            'basis': BASIS_HERTZ_LINE,
            'units': {'E_star_pa': 'Pa', 'R_eff_m': 'm',
                      'half_width_m': 'm', 'peak_pressure_pa': 'Pa',
                      'mean_pressure_pa': 'Pa'},
            'E_star_pa': Es, 'R_eff_m': R, 'half_width_m': b,
            'peak_pressure_pa': p0, 'mean_pressure_pa': pm}


# ── capability comparison ─────────────────────────────────────────


def compare_to_capability(required_n, limit_n, limit_basis,
                          quantity='insertion force', units='N'):
    """Is a required force (scalar or (min, max)) within an available
    limit? The limit and its basis are ALWAYS inputs (a hand push, a
    mallet, an arbor press: a capability row's value and citation);
    there is no built-in number.

      pass  the worst case (required max) ≤ limit
      fail  the worst case exceeds the limit (when only part of the
            range exceeds, `partly_within` is True)
      not-evaluated  required, limit or its basis is missing

    margin_n = limit − required max (negative on a fail);
    margin_ratio = limit / required max (∞ for a zero requirement)."""
    inputs = {'required': required_n, 'limit': limit_n,
              'limit_basis': limit_basis, 'quantity': quantity}
    formula = 'pass ⇔ required_max ≤ limit; margin = limit − required_max'
    base = {'check': 'capability', 'inputs': inputs, 'formula': formula,
            'basis': limit_basis, 'units': {'required_min': units,
                                            'required_max': units,
                                            'limit': units,
                                            'margin': units}}
    try:
        lo, hi, _ = _range(required_n)
    except ValueError as e:
        return dict(base, status='not-evaluated', verdict='not-evaluated',
                    missing=[], why=str(e), assumptions=[])
    miss = []
    if lo is None:
        miss.append('required')
    if limit_n is None:
        miss.append('limit')
    if not limit_basis:
        miss.append('limit_basis')
    if miss:
        return dict(base, status='not-evaluated', verdict='not-evaluated',
                    missing=miss, why='missing input(s): ' + ', '.join(miss),
                    required_min=lo, required_max=hi, limit=limit_n,
                    assumptions=[])
    verdict = 'pass' if hi <= limit_n else 'fail'
    ratio = math.inf if hi == 0 else limit_n / hi
    return dict(base, status='evaluated', verdict=verdict, missing=[],
                required_min=lo, required_max=hi, limit=limit_n,
                margin=limit_n - hi, margin_ratio=ratio,
                partly_within=(verdict == 'fail' and lo <= limit_n),
                assumptions=['the worst case of the required range governs'],
                why='' if verdict == 'pass' else
                f'{quantity} up to {hi:.4g} {units} exceeds the limit '
                f'{limit_n:.4g} {units} ({limit_basis})')
