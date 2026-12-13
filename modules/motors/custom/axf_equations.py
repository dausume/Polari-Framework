"""
@module motors.custom.axf_equations

Arc axf: the axial-flux motor physics as EquationDefinition rows (formulas are configuration, evaluated by the
no-code executor's LaTeX parser; axial_flux.py keeps only policy, geometry plumbing and the field engine).

What stays in code, and why: the off-axis field of a magnet needs complete elliptic integrals summed over hundreds
of current loops and image magnets per field point, which is a numerical field engine (Biot-Savart quadrature),
not a closed form. The engine is cross-checked on every run against the closed-form on-axis row below
(eq-axf-cylinder-axis-bz), so the formula held as data grades the code.

Bases (all open): magnetostatics of a uniformly magnetized cylinder = an ideal solenoid with surface current
K = M = B_r / mu0 (first principles); method of images for an infinitely permeable plane (first principles);
Wheeler's multilayer-coil inductance (Wheeler 1928, as given in Wikipedia "Inductor", CC BY-SA 4.0); copper
resistivity and its temperature coefficient (Wikipedia "Electrical resistivity and conductivity", CC BY-SA 4.0);
Newton's law of cooling; Maxwell stress B^2 / (2 mu0).
"""
import json

PROV = 'axf-2'

SEED_AXF_EQUATIONS = [
    {'name': 'eq-axf-cylinder-axis-bz',
     'description': 'Axial flux density on the axis of a uniformly magnetized cylinder (remanence B, radius R) '
                    'occupying a < z < b, at a point z: (B / 2) ((z - a) / sqrt(R^2 + (z - a)^2) - (z - b) / '
                    'sqrt(R^2 + (z - b)^2)). Used to cross-check the field engine on every run.',
     'latex': r'\frac{B}{2} \cdot (\frac{z - a}{\sqrt{R^{2} + (z - a)^{2}}} - \frac{z - b}{\sqrt{R^{2} + (z - b)^{2}}})',
     'symbols': {'B': 'remanence B_r, T', 'R': 'magnet radius, m', 'a': 'magnet bottom face z, m',
                 'b': 'magnet top face z, m', 'z': 'field point on the axis, m'},
     'returns': 'B_z, T', 'basis': 'ideal solenoid / surface-charge model of a permanent magnet (mu_r = 1)'},
    {'name': 'eq-axf-gap-flux-density-1d',
     'description': 'Gap flux density of two facing magnets of thickness h on ideal back iron across a magnetic gap '
                    'G, when the magnets are much wider than the gap: 2 B h / (2 h + G). The wide-magnet limit the '
                    'field engine must reach.',
     'latex': r'\frac{2 \cdot B \cdot h}{2 \cdot h + G}',
     'symbols': {'B': 'remanence B_r, T', 'h': 'magnet thickness, m', 'G': 'magnet face to face gap, m'},
     'returns': 'B_gap, T', 'basis': 'Ampere around the magnetic circuit, mu_r = 1, infinitely permeable iron'},
    {'name': 'eq-axf-coil-turns',
     'description': 'Turns that fit a coil window W at copper-plus-enamel fill f: N = f W / (pi D^2 / 4), D the '
                    'wound (enamelled) wire diameter. Same fill definition as motor_winding.',
     'latex': r'\frac{4 \cdot f \cdot W}{\pi \cdot D^{2}}',
     'symbols': {'f': 'fill (wound wire area / window), hand winding <= 0.6', 'W': 'window area, m^2',
                 'D': 'wound wire diameter, m'},
     'returns': 'N, turns', 'basis': 'geometry'},
    {'name': 'eq-axf-wire-resistance',
     'description': 'Resistance of a copper wire of length L and copper area A at temperature T: '
                    '(1 + a (T - 20)) L / (s A).',
     'latex': r'\frac{(1 + a \cdot (T - 20)) \cdot L}{s \cdot A}',
     'symbols': {'a': 'temperature coefficient, 1/K (copper 0.00393)', 'T': 'wire temperature, C',
                 'L': 'wire length, m', 's': 'conductivity at 20 C, S/m', 'A': 'copper area, m^2'},
     'returns': 'R, ohm', 'basis': 'Ohm; linear resistivity-temperature law'},
    {'name': 'eq-axf-wheeler-multilayer',
     'description': "Wheeler's multilayer air-core coil inductance: 31.6 N^2 r^2 / (6 r + 9 l + 10 c) microhenry, "
                    'r mean radius, l axial length, c radial depth, all in metres. Air core, no iron images, no '
                    'mutual coupling to the other coils: a lumped first estimate.',
     'latex': r'\frac{31.6 \cdot N^{2} \cdot r^{2}}{6 \cdot r + 9 \cdot l + 10 \cdot c} \cdot 10^{-6}',
     'symbols': {'N': 'turns', 'r': 'mean coil radius, m', 'l': 'coil axial length, m', 'c': 'radial depth, m'},
     'returns': 'L, H', 'basis': 'Wheeler 1928 multilayer formula (Wikipedia "Inductor", CC BY-SA 4.0)'},
    {'name': 'eq-axf-phase-torque-constant',
     'description': 'Per-phase torque constant of a PM machine from the fundamental of its phase flux linkage: '
                    'k = p psi_1 (N m/A, equal to peak back-EMF per rad/s).',
     'latex': r'p \cdot q', 'symbols': {'p': 'pole pairs', 'q': 'fundamental phase flux linkage psi_1, Wb'},
     'returns': 'k, N m/A', 'basis': 'co-energy: T = dW/dtheta_mech, theta_e = p theta_mech'},
    {'name': 'eq-axf-running-torque',
     'description': 'Torque of an m-phase PM machine with sinusoidal phase currents of peak I in phase with the '
                    'back-EMF: m k I / 2.',
     'latex': r'\frac{m \cdot k \cdot I}{2}',
     'symbols': {'m': 'phases', 'k': 'per-phase torque constant, N m/A', 'I': 'peak phase current, A'},
     'returns': 'T, N m', 'basis': 'sum of m phase torques k I sin^2 terms'},
    {'name': 'eq-axf-holding-torque-2ph',
     'description': 'Holding torque of a two-phase PM machine with both phases at DC current I (stepper '
                    'convention, so drive sizing recovers k = T / (sqrt 2 I)): sqrt(2) k I.',
     'latex': r'\sqrt{2} \cdot k \cdot I',
     'symbols': {'k': 'per-phase torque constant, N m/A', 'I': 'phase current, A'},
     'returns': 'T_hold, N m', 'basis': 'two phases 90 electrical degrees apart add as sqrt(2)'},
    {'name': 'eq-axf-voltage-limited-current',
     'description': 'Largest peak phase current a drive of peak phase voltage V can push at back-EMF E with phase '
                    'resistance R and reactance X (current in phase with the EMF): solves (E + R I)^2 + (X I)^2 = '
                    'V^2 for I.',
     'latex': r'\frac{\sqrt{E^{2} \cdot R^{2} - (R^{2} + X^{2}) \cdot (E^{2} - V^{2})} - E \cdot R}{R^{2} + X^{2}}',
     'symbols': {'E': 'peak back-EMF, V', 'R': 'phase resistance, ohm', 'X': 'phase reactance p w L, ohm',
                 'V': 'peak phase voltage the drive can apply, V'},
     'returns': 'I, A', 'basis': 'phasor voltage balance V = E + (R + jX) I'},
    {'name': 'eq-axf-convective-heat',
     'description': 'Heat a surface A sheds to air at coefficient h with a temperature rise T: h A T.',
     'latex': r'h \cdot A \cdot T',
     'symbols': {'h': 'heat transfer coefficient, W/(m^2 K)', 'A': 'surface area, m^2', 'T': 'temperature rise, K'},
     'returns': 'P, W', 'basis': "Newton's law of cooling"},
    {'name': 'eq-axf-loss-limited-current',
     'description': 'Phase current at which m phases each of resistance R dissipate P with DC current (holding, '
                    'the worst case): sqrt(P / (m R)).',
     'latex': r'\sqrt{\frac{P}{m \cdot R}}',
     'symbols': {'P': 'allowed copper loss, W', 'm': 'phases', 'R': 'hot phase resistance, ohm'},
     'returns': 'I, A', 'basis': 'P = m I^2 R'},
    {'name': 'eq-axf-maxwell-pull',
     'description': 'Attraction across a plane where the field is normal to it: S / (2 u), S the integral of B^2 '
                    'over the plane. At the motor midplane the tangential field vanishes by symmetry, so this is '
                    'the force pulling the two rotors together.',
     'latex': r'\frac{S}{2 \cdot u}',
     'symbols': {'S': 'integral of B_z^2 over the plane, T^2 m^2', 'u': 'mu0, H/m'},
     'returns': 'F, N', 'basis': 'Maxwell stress tensor, normal component'},
    {'name': 'eq-axf-backiron-flux-density',
     'description': 'Flux density in a flat back-iron disc carrying half of one pole flux F each way to the '
                    'neighbouring poles through a section t thick and w wide: F / (2 t w).',
     'latex': r'\frac{F}{2 \cdot t \cdot w}',
     'symbols': {'F': 'flux per pole, Wb', 't': 'back-iron thickness, m', 'w': 'width carrying the flux, m'},
     'returns': 'B, T', 'basis': 'flux continuity'},
    {'name': 'eq-axf-step-angle',
     'description': 'Stepper-convention step angle for an m-phase machine with p pole pairs: 360 / (2 m p). Drive '
                    'sizing recovers p = 360 / (2 m step).',
     'latex': r'\frac{360}{2 \cdot m \cdot p}', 'symbols': {'m': 'phases', 'p': 'pole pairs'},
     'returns': 'step, deg', 'basis': 'full-step convention'},
    {'name': 'eq-axf-no-load-speed',
     'description': 'Rotor speed at which the back-EMF k w reaches the peak phase voltage V: V / k.',
     'latex': r'\frac{V}{k}', 'symbols': {'V': 'peak phase voltage, V', 'k': 'per-phase torque constant, V s/rad'},
     'returns': 'w, rad/s', 'basis': 'E = k w'},
    {'name': 'eq-axf-disc-inertia',
     'description': 'Moment of inertia of a solid disc of mass M and radius R about its axis: M R^2 / 2.',
     'latex': r'\frac{M \cdot R^{2}}{2}', 'symbols': {'M': 'mass, kg', 'R': 'radius, m'},
     'returns': 'J, kg m^2', 'basis': 'rigid body'},
    {'name': 'eq-axf-point-inertia',
     'description': 'Moment of inertia of n small bodies of mass M each at radius r: n M r^2.',
     'latex': r'n \cdot M \cdot r^{2}', 'symbols': {'n': 'count', 'M': 'mass each, kg', 'r': 'radius, m'},
     'returns': 'J, kg m^2', 'basis': 'rigid body'},
    # axf-5: axial-flux switched reluctance (magnet-free)
    {'name': 'eq-axf-srm-stroke-angle',
     'description': 'Stroke (step) angle of a switched-reluctance machine with m phases and N rotor poles: one phase '
                    'conducts per stroke, m N strokes per revolution: 2 pi / (m N).',
     'latex': r'\frac{2 \cdot \pi}{m \cdot N}', 'symbols': {'m': 'phases', 'N': 'rotor poles (segments)'},
     'returns': 'stroke angle, rad', 'basis': 'SRM geometry (first principles)'},
    {'name': 'eq-axf-srm-mean-torque',
     'description': 'Mean torque of one stroke at a flat-topped current: the co-energy enclosed between the aligned '
                    'and unaligned flux-linkage curves up to that current, divided by the stroke angle e: '
                    '(A - U) / e. One phase conducts at a time, so this is also the machine mean torque.',
     'latex': r'\frac{A - U}{e}',
     'symbols': {'A': 'aligned co-energy at the current, J', 'U': 'unaligned co-energy at the current, J',
                 'e': 'stroke angle, rad'},
     'returns': 'T_mean, N m', 'basis': 'energy-conversion loop of a reluctance machine (virtual work, co-energy)'},
    {'name': 'eq-axf-srm-base-speed',
     'description': 'Highest speed at which the drive can build the aligned flux linkage q within one stroke e at '
                    'supply V less the resistive drop I R (single pulse): (V - I R) e / q.',
     'latex': r'\frac{(V - I \cdot R) \cdot e}{q}',
     'symbols': {'V': 'phase supply voltage, V', 'I': 'phase current, A', 'R': 'phase resistance (hot), ohm',
                 'e': 'stroke angle, rad', 'q': 'aligned flux linkage at I, Wb'},
     'returns': 'w_base, rad/s', 'basis': 'Faraday: flux linkage = integral of (V - I R) dt over the stroke time e / w'},
    {'name': 'eq-axf-srm-single-pulse-torque',
     'description': 'Torque above base speed w_b when the flux linkage a stroke can build falls as 1 / w and the '
                    'co-energy (unsaturated) as its square: T (w_b / w)^2. An ESTIMATE of the single-pulse fall-off.',
     'latex': r'T \cdot (\frac{b}{w})^{2}',
     'symbols': {'T': 'torque at base speed, N m', 'b': 'base speed, rad/s', 'w': 'speed, rad/s'},
     'returns': 'T, N m', 'basis': 'flux limited by V / w; co-energy ~ flux^2 in the unsaturated region (estimate)'},
    # arc mrg (mrg-0): regime edges of the quasi-static SRM card
    {'name': 'eq-axf-penetration-frequency',
     'description': 'Flux frequency up to which a solid conductor of thickness t (flux entering from both faces) is '
                    'fully penetrated: the skin depth sqrt(rho / (pi f mu)) equals t / 2, so f = 4 rho / (pi mu t^2). '
                    'Above it eddy currents delay and cut the flux, and a magnetostatic model no longer holds.',
     'latex': r'\frac{4 \cdot r}{\pi \cdot u \cdot t^{2}}',
     'symbols': {'r': 'resistivity, ohm m', 'u': 'absolute permeability mu0 mu_r, H/m', 't': 'thickness, m'},
     'returns': 'f, Hz', 'basis': 'skin depth of a good conductor (first principles); criterion t <= 2 delta'},
    {'name': 'eq-axf-lamination-eddy-loss',
     'description': 'Classical eddy-current loss per unit volume of a sheet (or slab) of thickness t carrying a '
                    'sinusoidal flux of peak B at frequency f, valid while the sheet is fully penetrated (t <= 2 '
                    'delta): p = pi^2 B^2 f^2 t^2 / (6 rho). Hysteresis and excess loss are separate terms.',
     'latex': r'\frac{\pi^{2} \cdot B^{2} \cdot f^{2} \cdot t^{2}}{6 \cdot r}',
     'symbols': {'B': 'peak flux density, T', 'f': 'flux frequency, Hz', 't': 'sheet thickness, m',
                 'r': 'resistivity, ohm m'},
     'returns': 'p, W/m^3', 'basis': 'first principles: induced field in a thin sheet, low-frequency limit'},
    {'name': 'eq-axf-flat-top-speed',
     'description': 'Highest rotor speed at which the stroke time e / w is still k electrical time constants L / R, so '
                    'a phase current is flat-topped over the stroke: e R / (k L).',
     'latex': r'\frac{e \cdot R}{k \cdot L}',
     'symbols': {'e': 'stroke angle, rad', 'R': 'phase resistance, ohm', 'k': 'time constants per stroke (knob, 3)',
                 'L': 'phase inductance (aligned, the slowest), H'},
     'returns': 'w, rad/s', 'basis': 'first-order R-L current rise; k = 3 reaches 95 % (knob)'},
]

_BY_NAME = {e['name']: e for e in SEED_AXF_EQUATIONS}

SEED_AXF_EQUATION_ROWS = [
    {'name': e['name'], 'description': e['description'], 'source_class': 'MotorDesignDefinition',
     'definition': json.dumps({
         'latexExpression': e['latex'], 'operationType': 'evaluate',
         'variableBindings': [{'symbol': s, 'source': {'type': 'runtime'}, 'meaning': meaning}
                              for s, meaning in e['symbols'].items()],
         'resultSpec': {'type': 'scalar'}, 'returns': e['returns'], 'basis': e['basis'], 'provenance': PROV}),
     '_converge': ('description', 'definition')}
    for e in SEED_AXF_EQUATIONS]

_COMPILED = {}


def _latex(name, manager=None):
    """the live row's LaTeX when the instance holds one (an edit takes effect without a deploy), else the seed's"""
    for row in ((getattr(manager, 'objectTables', None) or {}).get('EquationDefinition') or {}).values():
        if (row.get('name') if isinstance(row, dict) else getattr(row, 'name', '')) == name:
            raw = row.get('definition') if isinstance(row, dict) else getattr(row, 'definition', '')
            try:
                lx = json.loads(raw or '{}').get('latexExpression')
            except (TypeError, ValueError):
                lx = None
            if lx:
                return lx
    if name not in _BY_NAME:
        raise KeyError('no axial-flux equation named %r' % name)
    return _BY_NAME[name]['latex']


def eq(name, manager=None, **bindings):
    """evaluate one equation row to a float (pi bound automatically), compiled once per LaTeX text"""
    lx = _latex(name, manager)
    args = tuple(sorted(bindings))
    key = (lx, args)
    if key not in _COMPILED:
        import sympy
        from polariNoCode.equation_executor import _parse_latex_to_sympy
        expr = _parse_latex_to_sympy(lx)
        syms = {str(s): s for s in expr.free_symbols}
        if 'pi' in syms:
            expr = expr.subs(syms.pop('pi'), sympy.pi)
        missing = set(syms) - set(args)
        if missing:
            raise KeyError('%s needs %s' % (name, sorted(missing)))
        _COMPILED[key] = sympy.lambdify([sympy.Symbol(a) for a in args], expr, modules='math')
    return float(_COMPILED[key](*[bindings[a] for a in args]))
