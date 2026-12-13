"""
@module model_regimes.custom.regime_equations

Arc mrg: the regime numbers as EquationDefinition rows (formulas are configuration). Each returns a dimensionless
number Pi that a PhysicsModelApplicability row bands and activates on.

Bases (open): skin depth of a good conductor and the weak-skin round-wire series R_AC / R_DC = 1 + x^4 / 48
(first principles, Bessel-series expansion); low-frequency eddy loss of a round wire in a transverse field
P / l = pi d^4 w^2 B^2 / (128 rho) (first principles); magnetic-circuit reluctance R = l / (mu A); classical
lamination eddy loss pi^2 B^2 f^2 t^2 / (6 rho) and hysteresis f W_h (first principles); copper temperature
coefficient (Wikipedia "Electrical resistivity and conductivity", CC BY-SA 4.0); Biot number; electron Knudsen number
and the first-order Fuchs-Sondheimer correction 1 + 3/4 Kn (1 - p); Neel-Arrhenius barrier KV / k_B T.
"""
import json

PROV = 'mrg-1'

SEED_MRG_EQUATIONS = [
    {'name': 'eq-mrg-skin-ratio',
     'description': 'Wire radius over skin depth: r / sqrt(p / (pi f u)). Below ~0.25 the current is uniform.',
     'latex': r'\frac{r}{\sqrt{\frac{p}{\pi \cdot f \cdot u}}}',
     'symbols': {'r': 'wire radius, m', 'p': 'resistivity, ohm m', 'f': 'frequency in the wire frame, Hz',
                 'u': 'absolute permeability, H/m'},
     'returns': 'Pi_skin', 'basis': 'skin depth of a good conductor'},
    {'name': 'eq-mrg-rac-weak-skin',
     'description': 'AC / DC resistance of a round wire in the weak-skin regime (x = r / delta < 1): 1 + x^4 / 48.',
     'latex': r'1 + \frac{x^{4}}{48}', 'symbols': {'x': 'r / delta'},
     'returns': 'R_AC / R_DC', 'basis': 'low-order Bessel series of the round-wire impedance'},
    {'name': 'eq-mrg-proximity-ratio',
     'description': 'Proximity (transverse-field eddy) loss over DC copper loss for a round wire: '
                    'pi^2 d^6 w^2 B^2 / (512 p^2 I^2), from P/l = pi d^4 w^2 B^2 / (128 p) and P_DC/l = 4 p I^2 / '
                    '(pi d^2). Low-frequency (d << delta), uniform external field.',
     'latex': r'\frac{\pi^{2} \cdot d^{6} \cdot w^{2} \cdot B^{2}}{512 \cdot p^{2} \cdot I^{2}}',
     'symbols': {'d': 'wire diameter, m', 'w': 'angular frequency of the field at the wire, rad/s',
                 'B': 'peak field across the wire, T', 'p': 'resistivity, ohm m', 'I': 'wire current (peak), A'},
     'returns': 'Pi_prox', 'basis': 'eddy loss of a round conductor in a uniform transverse field'},
    {'name': 'eq-mrg-core-to-gap-reluctance',
     'description': 'Core over gap reluctance for equal areas: l / (g m). Small = the gap dominates and the core '
                    'permeability barely matters (ideal-iron models suffice); its gap weight is 1 / (1 + Pi).',
     'latex': r'\frac{l}{g \cdot m}',
     'symbols': {'l': 'core magnetic path length, m', 'g': 'total gap, m', 'm': 'core relative permeability'},
     'returns': 'Pi_core', 'basis': 'series magnetic circuit, linear core, no leakage or fringing'},
    {'name': 'eq-mrg-saturation-ratio',
     'description': 'Local flux density over the saturation flux density: B / S.',
     'latex': r'\frac{B}{S}', 'symbols': {'B': 'local flux density, T', 'S': 'saturation flux density, T'},
     'returns': 'Pi_sat', 'basis': 'screening ratio; onset comes from the B-H curve'},
    {'name': 'eq-mrg-core-skin-ratio',
     'description': 'Solid or laminated core thickness over twice the skin depth: t / (2 sqrt(p / (pi f u))). Above ~1 '
                    'the flux no longer fills the thickness and magnetostatic models fail.',
     'latex': r'\frac{t}{2 \cdot \sqrt{\frac{p}{\pi \cdot f \cdot u}}}',
     'symbols': {'t': 'thickness, m', 'p': 'resistivity, ohm m', 'f': 'flux frequency in the part frame, Hz',
                 'u': 'absolute permeability, H/m'},
     'returns': 'Pi_core_skin', 'basis': 'magnetic diffusion; skin depth of a good conductor'},
    {'name': 'eq-mrg-eddy-hysteresis-crossover',
     'description': 'Frequency at which classical lamination eddy loss equals hysteresis loss: 6 p W / (pi^2 B^2 t^2).',
     'latex': r'\frac{6 \cdot p \cdot W}{\pi^{2} \cdot B^{2} \cdot t^{2}}',
     'symbols': {'p': 'resistivity, ohm m', 'W': 'hysteresis energy per cycle, J/m3', 'B': 'peak flux density, T',
                 't': 'lamination thickness, m'},
     'returns': 'f_cross, Hz', 'basis': 'p_e = pi^2 B^2 f^2 t^2 / (6 rho) = p_h = f W_h'},
    {'name': 'eq-mrg-resistance-rise',
     'description': 'Fractional resistance increase over a temperature rise: a T.',
     'latex': r'a \cdot T', 'symbols': {'a': 'temperature coefficient, 1/K', 'T': 'temperature rise, K'},
     'returns': 'Pi_T', 'basis': 'linear resistivity-temperature law'},
    {'name': 'eq-mrg-biot',
     'description': 'Biot number h L / k: below ~0.1 one temperature node is enough.',
     'latex': r'\frac{h \cdot L}{k}',
     'symbols': {'h': 'surface coefficient, W/m2K', 'L': 'characteristic length (volume / area), m',
                 'k': 'conductivity, W/mK'},
     'returns': 'Bi', 'basis': 'Newton cooling vs conduction'},
    {'name': 'eq-mrg-fringe-ratio',
     'description': 'Gap over pole-face width g / w: above ~0.1 a uniform-gap formula fails; use a field solution.',
     'latex': r'\frac{g}{w}', 'symbols': {'g': 'gap, m', 'w': 'pole face width, m'},
     'returns': 'Pi_fringe', 'basis': 'screening heuristic'},
    {'name': 'eq-mrg-position-ratio',
     'description': 'Winding position error over wire diameter s / d (a manufacturing level\'s limit vs the wire).',
     'latex': r'\frac{s}{d}', 'symbols': {'s': 'RMS position error, m', 'd': 'wire diameter, m'},
     'returns': 'Pi_tol', 'basis': 'screening heuristic'},
    {'name': 'eq-mrg-gap-tolerance-ratio',
     'description': 'Air-gap tolerance over the nominal gap t / g (a manufacturing level\'s dimensional limit vs the '
                    'gap it must hold). Above ~0.1 a card is a band, at 1 the gap is not held (rub risk).',
     'latex': r'\frac{t}{g}', 'symbols': {'t': 'dimensional tolerance of the level, m', 'g': 'nominal air gap, m'},
     'returns': 'Pi_gap', 'basis': 'screening heuristic (MODEL_REGIMES_PLAN mrg-2)'},
    {'name': 'eq-mrg-electron-knudsen',
     'description': 'Electron mean free path over the conductor\'s smallest transverse dimension: L / d.',
     'latex': r'\frac{L}{d}', 'symbols': {'L': 'electron mean free path, m', 'd': 'transverse dimension, m'},
     'returns': 'Kn_e', 'basis': 'kinetic transport; first-order correction 1 + 3/4 Kn (1 - p_s)'},
    {'name': 'eq-mrg-thermal-magnetic',
     'description': 'Anisotropy barrier over thermal energy K V / E for a single-domain particle (E = k_B T). Low '
                    'values relax in short times (superparamagnetic): tau = tau0 exp(Pi).',
     'latex': r'\frac{K \cdot V}{E}',
     'symbols': {'K': 'effective anisotropy, J/m3', 'V': 'particle volume, m3', 'E': 'thermal energy k_B T, J'},
     'returns': 'Pi_thermal_mag', 'basis': 'Neel-Arrhenius relaxation'},
]

_BY_NAME = {e['name']: e for e in SEED_MRG_EQUATIONS}

SEED_MRG_EQUATION_ROWS = [
    {'name': e['name'], 'description': e['description'], 'source_class': 'PhysicsModelApplicability',
     'definition': json.dumps({
         'latexExpression': e['latex'], 'operationType': 'evaluate',
         'variableBindings': [{'symbol': s, 'source': {'type': 'runtime'}, 'meaning': m} for s, m in e['symbols'].items()],
         'resultSpec': {'type': 'scalar'}, 'returns': e['returns'], 'basis': e['basis'], 'provenance': PROV}),
     '_converge': ('description', 'definition')}
    for e in SEED_MRG_EQUATIONS]

_COMPILED = {}


def _latex(name, manager=None):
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
        raise KeyError('no regime equation named %r' % name)
    return _BY_NAME[name]['latex']


def symbols(name):
    return sorted(_BY_NAME[name]['symbols']) if name in _BY_NAME else []


def eq(name, manager=None, **bindings):
    """evaluate one equation row to a float (pi bound automatically)"""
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
