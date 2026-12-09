"""
@module materialsScience.engines.analytic_references

mpe-1 (MULTIPHYSICS_ENGINE_PLAN.md §2.8, §7.1): closed-form T0 cells. Each one is BOTH a runnable analytic cell (the
cheapest answer the resolver can give) and the reference check a numerical cell is compared against. Pure Python,
always available, SI units in and out (the unit is in every key).

Every function takes one inputs dict (the ENGINE_REGISTRY calling convention) and returns
    {'ok': True, <outputs with units in the key>, 'formula', 'basis', 'validity': [conditions the formula assumes],
     'warnings': [a stated condition the inputs break]}
or {'ok': False, 'error', 'missing': [...]} - a missing or non-physical input is refused, never defaulted.

Basis: each closed form is derived in the docstring from the governing law named there (derive-or-cite); the
textbook it matches is named so a reader can check it.
"""
import math

MU0 = 4.0e-7 * math.pi      # H/m. The classical defined value; the SI 2019 measured value differs by ~1e-10 relative.


def _need(inputs, *keys, positive=(), nonneg=()):
    """(values, refusal). Every key must be present and numeric; `positive` keys > 0, `nonneg` keys >= 0."""
    missing = [k for k in keys if inputs.get(k) is None or inputs.get(k) == '']
    if missing:
        return None, {'ok': False, 'error': 'missing input(s): ' + ', '.join(missing), 'missing': missing}
    vals = {}
    for k in keys:
        try:
            vals[k] = float(inputs[k])
        except (TypeError, ValueError):
            return None, {'ok': False, 'error': '%s must be a number, got %r' % (k, inputs[k]), 'missing': []}
        if not math.isfinite(vals[k]):
            return None, {'ok': False, 'error': '%s must be finite' % k, 'missing': []}
    bad = [k for k in positive if vals[k] <= 0] + [k for k in nonneg if vals[k] < 0]
    if bad:
        return None, {'ok': False, 'error': 'must be %s: %s' % ('> 0' if bad[0] in positive else '>= 0', ', '.join(bad)),
                      'missing': []}
    return vals, None


def _out(formula, basis, validity, warnings=(), **values):
    return {'ok': True, **values, 'formula': formula, 'basis': basis, 'validity': list(validity),
            'warnings': list(warnings)}


# ------------------------------------------------------------------------------------------------------------------
# magnetostatics

def long_solenoid_b(inputs):
    """B inside a solenoid. Ampere's law on a rectangle half inside an ideal (infinitely long) winding:
    B L = mu0 N I  ->  B = mu0 N I / L. With a radius given, the exact on-axis value at the centre of a FINITE solenoid
    (Biot-Savart summed over the turns as a current sheet) is B_c = mu0 N I / sqrt(L^2 + 4 R^2); the ratio B_c / B says
    how far the long-solenoid idealization is off. (Griffiths, Introduction to Electrodynamics, ex. 5.9 and prob. 5.11.)
    inputs: turns, current_a, length_m [, radius_m]"""
    v, refuse = _need(inputs, 'turns', 'current_a', 'length_m', positive=('turns', 'length_m'))
    if refuse:
        return refuse
    b = MU0 * v['turns'] * v['current_a'] / v['length_m']
    out = {'B_T': b, 'n_per_m': v['turns'] / v['length_m']}
    warn = []
    if inputs.get('radius_m') not in (None, ''):
        r, refuse = _need(inputs, 'radius_m', positive=('radius_m',))
        if refuse:
            return refuse
        bc = MU0 * v['turns'] * v['current_a'] / math.sqrt(v['length_m'] ** 2 + 4 * r['radius_m'] ** 2)
        out.update(B_centre_finite_T=bc, finite_over_ideal=bc / b if b else 1.0)
        if v['length_m'] < 10 * r['radius_m']:
            warn.append('length < 10 x radius: the long-solenoid B is %.1f %% above the finite centre value'
                        % (100 * (b / bc - 1) if bc else 0.0))
    return _out('B = mu0 N I / L', 'derived: Ampere loop on an ideal winding (Griffiths ex. 5.9)',
                ['length >> radius', 'uniform close winding', 'no core (mu_r = 1)'], warn, **out)


def loop_axis_b(inputs):
    """On-axis B of one circular loop. Biot-Savart: every element is perpendicular to the line to the axis point, the
    radial parts cancel, the axial parts add: B = mu0 I R^2 / (2 (R^2 + z^2)^(3/2)). (Griffiths ex. 5.6.)
    inputs: current_a, radius_m, z_m"""
    v, refuse = _need(inputs, 'current_a', 'radius_m', 'z_m', positive=('radius_m',))
    if refuse:
        return refuse
    r, z = v['radius_m'], v['z_m']
    b = MU0 * v['current_a'] * r * r / (2 * (r * r + z * z) ** 1.5)
    return _out('B = mu0 I R^2 / (2 (R^2 + z^2)^1.5)', 'derived: Biot-Savart on the axis (Griffiths ex. 5.6)',
                ['thin filament loop', 'point on the axis'], B_T=b)


# ------------------------------------------------------------------------------------------------------------------
# magnetoquasistatics

def skin_depth(inputs):
    """Skin depth of a good conductor. The diffusion equation for J in a conductor, laplacian J = j w mu sigma J, has
    the decaying solution exp(-x/delta) with delta = sqrt(2 rho / (w mu0 mu_r)). (Griffiths eq. 9.128; Jackson 5.18.)
    inputs: resistivity_ohm_m, frequency_hz, mu_r"""
    v, refuse = _need(inputs, 'resistivity_ohm_m', 'frequency_hz', 'mu_r',
                      positive=('resistivity_ohm_m', 'frequency_hz', 'mu_r'))
    if refuse:
        return refuse
    w = 2 * math.pi * v['frequency_hz']
    d = math.sqrt(2 * v['resistivity_ohm_m'] / (w * MU0 * v['mu_r']))
    return _out('delta = sqrt(2 rho / (omega mu0 mu_r))', 'derived: 1-D field diffusion into a half-space (Griffiths 9.128)',
                ['good conductor (sigma >> omega epsilon)', 'linear material, constant mu_r',
                 'thickness >> delta (half-space)'], skin_depth_m=d)


# ------------------------------------------------------------------------------------------------------------------
# electric current

def wire_resistance(inputs):
    """DC resistance of a uniform conductor: integrating Ohm's law J = E / rho over a constant section A and length L
    gives R = rho L / A. A diameter may be given instead of the area (A = pi d^2 / 4).
    inputs: resistivity_ohm_m, length_m, area_m2 | diameter_m"""
    if inputs.get('area_m2') in (None, '') and inputs.get('diameter_m') not in (None, ''):
        d, refuse = _need(inputs, 'diameter_m', positive=('diameter_m',))
        if refuse:
            return refuse
        inputs = dict(inputs, area_m2=math.pi * d['diameter_m'] ** 2 / 4)
    v, refuse = _need(inputs, 'resistivity_ohm_m', 'length_m', 'area_m2',
                      positive=('resistivity_ohm_m', 'length_m', 'area_m2'))
    if refuse:
        return refuse
    return _out('R = rho L / A', 'derived: Ohm\'s law integrated over a uniform section',
                ['DC (section << skin depth)', 'uniform section and resistivity', 'resistivity at the stated temperature'],
                resistance_ohm=v['resistivity_ohm_m'] * v['length_m'] / v['area_m2'], area_m2=v['area_m2'])


# ------------------------------------------------------------------------------------------------------------------
# heat

def slab_conduction(inputs):
    """1-D steady conduction through a slab. Fourier's law q = -k dT/dx with no source: the profile is linear, so
    Q = k A dT / t and R_th = t / (k A). With a uniform volumetric source q''' and both faces held at the same
    temperature, integrating k T'' = -q''' twice gives a parabola whose peak rise at the mid-plane is q''' t^2 / (8 k).
    (Incropera, Fundamentals of Heat and Mass Transfer, 3.1 and 3.5.)
    inputs: k_w_mk, thickness_m, area_m2, delta_t_k [, q_w_m3]"""
    v, refuse = _need(inputs, 'k_w_mk', 'thickness_m', 'area_m2', 'delta_t_k',
                      positive=('k_w_mk', 'thickness_m', 'area_m2'))
    if refuse:
        return refuse
    r = v['thickness_m'] / (v['k_w_mk'] * v['area_m2'])
    out = {'heat_flow_W': v['delta_t_k'] / r, 'R_th_K_W': r}
    if inputs.get('q_w_m3') not in (None, ''):
        q, refuse = _need(inputs, 'q_w_m3')
        if refuse:
            return refuse
        out['source_peak_rise_K'] = q['q_w_m3'] * v['thickness_m'] ** 2 / (8 * v['k_w_mk'])
    return _out('Q = k A dT / t; peak rise q t^2 / (8 k)', 'derived: Fourier\'s law in 1-D (Incropera 3.1, 3.5)',
                ['1-D (faces large next to thickness)', 'constant k', 'source case: both faces at the same temperature'],
                **out)


def lumped_capacity(inputs):
    """Lumped-capacity cooling. Energy balance rho c V dT/dt = -h A (T - T_inf) gives
    theta(t) / theta_0 = exp(-t / tau), tau = rho c V / (h A). Valid when Bi = h (V/A) / k < 0.1; with k given the
    Biot number is checked and a breach is a warning. (Incropera 5.1-5.2.)
    inputs: density_kg_m3, specific_heat_j_kgk, volume_m3, h_w_m2k, area_m2, t_s [, k_w_mk]"""
    v, refuse = _need(inputs, 'density_kg_m3', 'specific_heat_j_kgk', 'volume_m3', 'h_w_m2k', 'area_m2', 't_s',
                      positive=('density_kg_m3', 'specific_heat_j_kgk', 'volume_m3', 'h_w_m2k', 'area_m2'),
                      nonneg=('t_s',))
    if refuse:
        return refuse
    tau = v['density_kg_m3'] * v['specific_heat_j_kgk'] * v['volume_m3'] / (v['h_w_m2k'] * v['area_m2'])
    out = {'tau_s': tau, 'theta_ratio': math.exp(-v['t_s'] / tau)}
    warn = []
    if inputs.get('k_w_mk') not in (None, ''):
        k, refuse = _need(inputs, 'k_w_mk', positive=('k_w_mk',))
        if refuse:
            return refuse
        bi = v['h_w_m2k'] * v['volume_m3'] / v['area_m2'] / k['k_w_mk']
        out['biot'] = bi
        if bi >= 0.1:
            warn.append('Bi = %.3g >= 0.1: the body is not isothermal, the lumped answer is outside its validity' % bi)
    return _out('theta/theta0 = exp(-t/tau), tau = rho c V / (h A)', 'derived: lumped energy balance (Incropera 5.1)',
                ['Bi < 0.1', 'constant h and properties'], warn, **out)


# ------------------------------------------------------------------------------------------------------------------
# elasticity, thermal expansion

def cantilever_tip(inputs):
    """End-loaded cantilever tip deflection. Euler-Bernoulli: E I w'''' = 0 with w(0) = w'(0) = 0, M(L) = 0,
    V(L) = F gives w(L) = F L^3 / (3 E I). With G, A and the shear coefficient kappa given, the Timoshenko shear term
    F L / (kappa G A) is added. (Timoshenko & Gere, Mechanics of Materials; Gere table D-1.)
    inputs: force_n, length_m, e_pa, i_m4 [, g_pa, area_m2, kappa]"""
    v, refuse = _need(inputs, 'force_n', 'length_m', 'e_pa', 'i_m4', positive=('length_m', 'e_pa', 'i_m4'))
    if refuse:
        return refuse
    bend = v['force_n'] * v['length_m'] ** 3 / (3 * v['e_pa'] * v['i_m4'])
    out = {'tip_deflection_m': bend, 'bending_part_m': bend, 'root_moment_Nm': v['force_n'] * v['length_m']}
    if all(inputs.get(k) not in (None, '') for k in ('g_pa', 'area_m2')):
        s, refuse = _need(dict(inputs, kappa=inputs.get('kappa', 5.0 / 6.0)), 'g_pa', 'area_m2', 'kappa',
                          positive=('g_pa', 'area_m2', 'kappa'))
        if refuse:
            return refuse
        shear = v['force_n'] * v['length_m'] / (s['kappa'] * s['g_pa'] * s['area_m2'])
        out.update(shear_part_m=shear, tip_deflection_m=bend + shear)
    return _out('w = F L^3 / (3 E I) [+ F L / (kappa G A)]',
                'derived: Euler-Bernoulli (+ Timoshenko shear) beam (Gere table D-1)',
                ['small deflection', 'linear elastic', 'prismatic beam, fixed root'], **out)


def thick_cylinder(inputs):
    """Lame thick-walled cylinder under internal pressure p (outer surface free). Equilibrium
    d sigma_r/dr + (sigma_r - sigma_t)/r = 0 with Hooke's law gives sigma = A -/+ B / r^2; the boundary conditions
    sigma_r(a) = -p, sigma_r(b) = 0 give A = p a^2 / (b^2 - a^2), B = p a^2 b^2 / (b^2 - a^2).
    sigma_r = A - B/r^2, sigma_t = A + B/r^2. (Timoshenko & Goodier, Theory of Elasticity, s. 28.)
    inputs: p_inner_pa, a_m, b_m, r_m"""
    v, refuse = _need(inputs, 'p_inner_pa', 'a_m', 'b_m', 'r_m', positive=('a_m', 'b_m', 'r_m'))
    if refuse:
        return refuse
    a, b, r = v['a_m'], v['b_m'], v['r_m']
    if not a < b:
        return {'ok': False, 'error': 'inner radius a must be below outer radius b', 'missing': []}
    if not a <= r <= b:
        return {'ok': False, 'error': 'r must lie in the wall [a, b]', 'missing': []}
    A = v['p_inner_pa'] * a * a / (b * b - a * a)
    B = A * b * b
    return _out('sigma_r = A - B/r^2, sigma_t = A + B/r^2', 'derived: Lame solution (Timoshenko & Goodier s. 28)',
                ['linear elastic, isotropic', 'long cylinder (plane strain) or open ends', 'outer surface free'],
                sigma_r_Pa=A - B / (r * r), sigma_t_Pa=A + B / (r * r))


def thermal_strain(inputs):
    """Free thermal expansion dL = alpha L dT (the definition of the linear coefficient). Fully constrained in one
    direction, the strain the restraint removes, -alpha dT, needs the stress sigma = -E alpha dT.
    inputs: alpha_per_k, length_m, delta_t_k [, e_pa]"""
    v, refuse = _need(inputs, 'alpha_per_k', 'length_m', 'delta_t_k', positive=('length_m',))
    if refuse:
        return refuse
    out = {'elongation_m': v['alpha_per_k'] * v['length_m'] * v['delta_t_k'],
           'strain': v['alpha_per_k'] * v['delta_t_k']}
    if inputs.get('e_pa') not in (None, ''):
        e, refuse = _need(inputs, 'e_pa', positive=('e_pa',))
        if refuse:
            return refuse
        out['constrained_stress_Pa'] = -e['e_pa'] * v['alpha_per_k'] * v['delta_t_k']
    return _out('dL = alpha L dT; sigma = -E alpha dT (uniaxially constrained)', 'definition of alpha + Hooke\'s law',
                ['constant alpha over dT', 'uniform temperature', 'uniaxial constraint for the stress'], **out)


# ------------------------------------------------------------------------------------------------------------------
# porous flow, circuit

def darcy_1d(inputs):
    """1-D Darcy flow through a column: q = -K dh/dx, so Q = K A dh / L. (Bear, Dynamics of Fluids in Porous Media 5.)
    inputs: hydraulic_conductivity_m_s, area_m2, head_drop_m, length_m"""
    v, refuse = _need(inputs, 'hydraulic_conductivity_m_s', 'area_m2', 'head_drop_m', 'length_m',
                      positive=('hydraulic_conductivity_m_s', 'area_m2', 'length_m'))
    if refuse:
        return refuse
    return _out('Q = K A dh / L', 'Darcy\'s law in 1-D (Bear ch. 5)', ['saturated', 'laminar (Re < ~1)', 'homogeneous'],
                flow_m3_s=v['hydraulic_conductivity_m_s'] * v['area_m2'] * v['head_drop_m'] / v['length_m'])


def rl_step(inputs):
    """Series RL switched onto a DC source at t = 0 with zero initial current. KVL V = R i + L di/dt gives
    i(t) = (V/R)(1 - exp(-t/tau)), tau = L/R.
    inputs: voltage_v, resistance_ohm, inductance_h, t_s"""
    v, refuse = _need(inputs, 'voltage_v', 'resistance_ohm', 'inductance_h', 't_s',
                      positive=('resistance_ohm', 'inductance_h'), nonneg=('t_s',))
    if refuse:
        return refuse
    tau = v['inductance_h'] / v['resistance_ohm']
    i_final = v['voltage_v'] / v['resistance_ohm']
    return _out('i = (V/R)(1 - exp(-t R/L))', 'derived: KVL on a series RL loop',
                ['ideal source', 'constant R and L (no saturation, no heating)', 'i(0) = 0'],
                current_a=i_final * (1 - math.exp(-v['t_s'] / tau)), tau_s=tau, final_current_a=i_final)


#: function name -> [(input key, study section path, unit, required)]. The path is where a FEMModelDefinition study keeps
#: the value (component_binding section paths; regions are NAMED, plan §2.5), so a study binds materials and sources by
#: name and the resolver can hand it to whichever cell it picks. Values may be bindings (objectRef / stageDerived).
PARAMS = {
    'long_solenoid_b': [('turns', 'sourceTerms.coil.turns', '1', True),
                        ('current_a', 'sourceTerms.coil.current_a', 'A', True),
                        ('length_m', 'domain.coil.length_m', 'm', True),
                        ('radius_m', 'domain.coil.radius_m', 'm', False)],
    'loop_axis_b': [('current_a', 'sourceTerms.loop.current_a', 'A', True),
                    ('radius_m', 'domain.loop.radius_m', 'm', True),
                    ('z_m', 'domain.probe.z_m', 'm', True)],
    'skin_depth': [('resistivity_ohm_m', 'materials.conductor.resistivity_ohm_m', 'ohm m', True),
                   ('mu_r', 'materials.conductor.mu_r', '1', True),
                   ('frequency_hz', 'sourceTerms.drive.frequency_hz', 'Hz', True)],
    'wire_resistance': [('resistivity_ohm_m', 'materials.conductor.resistivity_ohm_m', 'ohm m', True),
                        ('length_m', 'domain.conductor.length_m', 'm', True),
                        ('area_m2', 'domain.conductor.area_m2', 'm2', False),
                        ('diameter_m', 'domain.conductor.diameter_m', 'm', False)],
    'slab_conduction': [('k_w_mk', 'materials.slab.k_w_mk', 'W/(m K)', True),
                        ('thickness_m', 'domain.slab.thickness_m', 'm', True),
                        ('area_m2', 'domain.slab.area_m2', 'm2', True),
                        ('delta_t_k', 'sourceTerms.faces.delta_t_k', 'K', True),
                        ('q_w_m3', 'sourceTerms.slab.q_w_m3', 'W/m3', False)],
    'lumped_capacity': [('density_kg_m3', 'materials.body.density_kg_m3', 'kg/m3', True),
                        ('specific_heat_j_kgk', 'materials.body.specific_heat_j_kgk', 'J/(kg K)', True),
                        ('k_w_mk', 'materials.body.k_w_mk', 'W/(m K)', False),
                        ('volume_m3', 'domain.body.volume_m3', 'm3', True),
                        ('area_m2', 'domain.body.area_m2', 'm2', True),
                        ('h_w_m2k', 'sourceTerms.surface.h_w_m2k', 'W/(m2 K)', True),
                        ('t_s', 'solver.t_s', 's', True)],
    'cantilever_tip': [('force_n', 'sourceTerms.tip.force_n', 'N', True),
                       ('length_m', 'domain.beam.length_m', 'm', True),
                       ('i_m4', 'domain.beam.i_m4', 'm4', True),
                       ('area_m2', 'domain.beam.area_m2', 'm2', False),
                       ('kappa', 'domain.beam.kappa', '1', False),
                       ('e_pa', 'materials.beam.e_pa', 'Pa', True),
                       ('g_pa', 'materials.beam.g_pa', 'Pa', False)],
    'thick_cylinder': [('p_inner_pa', 'sourceTerms.bore.p_inner_pa', 'Pa', True),
                       ('a_m', 'domain.cylinder.a_m', 'm', True),
                       ('b_m', 'domain.cylinder.b_m', 'm', True),
                       ('r_m', 'domain.probe.r_m', 'm', True)],
    'thermal_strain': [('alpha_per_k', 'materials.bar.alpha_per_k', '1/K', True),
                       ('e_pa', 'materials.bar.e_pa', 'Pa', False),
                       ('length_m', 'domain.bar.length_m', 'm', True),
                       ('delta_t_k', 'sourceTerms.bar.delta_t_k', 'K', True)],
    'darcy_1d': [('hydraulic_conductivity_m_s', 'materials.medium.hydraulic_conductivity_m_s', 'm/s', True),
                 ('area_m2', 'domain.column.area_m2', 'm2', True),
                 ('length_m', 'domain.column.length_m', 'm', True),
                 ('head_drop_m', 'sourceTerms.column.head_drop_m', 'm', True)],
    'rl_step': [('voltage_v', 'sourceTerms.source.voltage_v', 'V', True),
                ('resistance_ohm', 'domain.circuit.resistance_ohm', 'ohm', True),
                ('inductance_h', 'domain.circuit.inductance_h', 'H', True),
                ('t_s', 'solver.t_s', 's', True)],
}


#: registry key -> (function, physics, dimension). The keys go into ENGINE_REGISTRY (scale_execution, additively).
ANALYTIC_CELLS = {
    'analytic.long-solenoid-b': (long_solenoid_b, 'magnetostatics', 'analytic'),
    'analytic.loop-axis-b': (loop_axis_b, 'magnetostatics', 'analytic'),
    'analytic.skin-depth': (skin_depth, 'magnetoquasistatics', 'analytic'),
    'analytic.wire-resistance': (wire_resistance, 'electric-current', 'analytic'),
    'analytic.slab-conduction': (slab_conduction, 'heat-conduction', 'analytic'),
    'analytic.lumped-capacity': (lumped_capacity, 'heat-transient', 'analytic'),
    'analytic.cantilever-tip': (cantilever_tip, 'linear-elasticity', 'analytic'),
    'analytic.thick-cylinder': (thick_cylinder, 'linear-elasticity', 'analytic'),
    'analytic.thermal-strain': (thermal_strain, 'thermal-expansion', 'analytic'),
    'analytic.darcy-1d': (darcy_1d, 'porous-flow', 'analytic'),
    'analytic.rl-step': (rl_step, 'circuit', 'analytic'),
}
