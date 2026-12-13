"""
@module model_regimes.model_regimes_seed

Arc mrg (mrg-1): the first PhysicsModelApplicability rows (motor physics + material-scale checks), their regime
EquationDefinition rows, and the model-regime-check analysis with its one-node solution.

Band edges and activation points are ENGINEERING HEURISTICS (Dustin's framework 2026-12-13) unless a row says the
formula is a calculated crossover; material constants they need (electron mean free path, anisotropy, hysteresis
energy) are inputs, never stored here (D-mrg-10).
"""
import json

from model_regimes.custom.regime_equations import SEED_MRG_EQUATION_ROWS, SEED_MRG_EQUATIONS
from polariNoCode import graph_builder as gb

PROV = 'mrg-1'
FRAMEWORK = 'Dustin\'s quantitative regime framework, 2026-12-13 (plan MODEL_REGIMES_PLAN.md §4b)'


def _bands(*pairs):
    return json.dumps([{'max': m, 'classification': c} for m, c in pairs])


def _inputs(eqn):
    e = next(x for x in SEED_MRG_EQUATIONS if x['name'] == eqn)
    return json.dumps([{'symbol': s, 'meaning': m} for s, m in e['symbols'].items()])


def _m(name, display, cat, mtype, base, regime, eqn, bands, start, full, successor, hint=None, ttype='engineering-heuristic',
       basis='', esc=0.5, notes=''):
    return dict(name=name, display_name=display, category=cat, model_type=mtype, baseline_model=base,
                regime_name=regime, regime_equation=eqn, required_inputs_json=_inputs(eqn), bands_json=bands,
                activation_start=start, activation_full=full, escalate_at=esc, successor=successor,
                solver_hint_json=json.dumps(hint or {}), outputs_json='[]', threshold_type=ttype,
                validation_status='heuristic', basis=basis or FRAMEWORK, source=FRAMEWORK, is_prior=True,
                provenance_id=PROV, notes=notes,
                _converge=('bands_json', 'activation_start', 'activation_full', 'escalate_at', 'successor',
                           'solver_hint_json', 'basis', 'regime_equation', 'required_inputs_json'))


SEED_MRG_MODELS = [
    _m('conductor.skin_effect.round_wire', 'Skin effect in round wire', 'conductor', 'correction',
       'conductor.dc_resistance', 'wire radius / skin depth (wire frame frequency)', 'eq-mrg-skin-ratio',
       _bands((0.25, 'uniform current'), (0.5, 'minor correction'), (1, 'evaluate AC resistance'),
              (2, 'significant redistribution'), (5, 'strong skin effect'), (None, 'surface-dominated')),
       0.25, 2.0, 'R_AC = R_DC (1 + x^4/48) (eq-mrg-rac-weak-skin) while x < 1; beyond: gap: Bessel / FEM '
                  'current distribution', {'time_mode': 'frequency'}),
    _m('conductor.proximity.round_wire', 'Proximity (transverse-field eddy) loss in wire', 'conductor', 'correction',
       'conductor.dc_resistance', 'proximity loss / DC copper loss', 'eq-mrg-proximity-ratio',
       _bands((0.01, 'neglect'), (0.05, 'analytical correction'), (0.1, 'winding-layer effects'),
              (0.3, 'detailed winding model'), (1, 'strong AC optimisation'), (None, 'exceeds DC copper loss')),
       0.01, 0.3, 'add the analytical proximity loss; beyond 0.3: gap: winding-layer proximity model (Dowell)',
       {'time_mode': 'frequency'}),
    _m('magnetic.finite_core_permeability', 'Finite core permeability (core reluctance)', 'magnetic', 'correction',
       'magnetic.ideal_iron', 'core reluctance / gap reluctance l / (g mu_r)', 'eq-mrg-core-to-gap-reluctance',
       _bands((0.01, 'gap dominates: ideal iron'), (0.1, 'small core share'), (0.3, 'core matters'),
              (1, 'core and gap comparable'), (None, 'core dominates')),
       0.01, 0.3, 'include the core reluctance (B-H curve / FEM)', {'linearity': 'linear'},
       ttype='calculated-crossover',
       basis='gap weight w_g = 1 / (1 + Pi) is exact for a series linear circuit; band edges heuristic. While the gap '
             'dominates, better core material buys little and a smaller gap buys most (S_g = -2 w_g).'),
    _m('magnetic.nonlinear_bh', 'Nonlinear B-H (saturation)', 'magnetic', 'replacement', 'magnetic.linear_core',
       'peak steel flux density / saturation', 'eq-mrg-saturation-ratio',
       _bands((0.3, 'linear permeability'), (0.6, 'nonlinear B-H preferred'), (0.8, 'saturation onset'),
              (0.95, 'strong saturation'), (1.0, 'near saturation'), (None, 'saturated')),
       0.3, 0.8, 'saturating FEM (fem_planar_magnetostatic_nl; axf-3 for the coreless PM card)',
       {'linearity': 'nonlinear-material'}),
    _m('magnetic.core_eddy_diffusion', 'Eddy currents / magnetic diffusion in steel', 'magnetic', 'replacement',
       'magnetic.magnetostatic', 'part thickness / (2 x skin depth) at the part-frame flux frequency',
       'eq-mrg-core-skin-ratio',
       _bands((0.1, 'uniform through-thickness flux'), (0.5, 'classical lamination loss'), (1, 'check diffusion'),
              (3, 'through-thickness field solution'), (None, 'strong shielding')),
       0.5, 1.0, 'laminate the part; or gap: transient eddy FEM', {'time_mode': 'transient'}, esc=0.99,
       ttype='calculated-crossover',
       basis='t <= 2 delta is the edge the SRM card uses (mrg-0); escalates at Pi = 1 (a = 1)'),
    _m('thermal.temperature_resistance', 'Temperature-dependent resistance', 'thermal', 'correction',
       'conductor.dc_resistance_20c', 'alpha x temperature rise', 'eq-mrg-resistance-rise',
       _bands((0.01, 'negligible'), (0.05, 'minor'), (0.1, 'noticeable'), (0.2, 'significant'),
              (None, 'strong')),
       0.01, 0.05, 'resistance at the winding limit temperature (the axf cards use R_hot already)',
       ttype='calculated-crossover', esc=0.5),
    _m('thermal.distributed_coil', 'Distributed (non-lumped) coil temperature', 'thermal', 'replacement',
       'thermal.lumped_node', 'Biot number of the coil h L / k', 'eq-mrg-biot',
       _bands((0.01, 'strongly lumped'), (0.1, 'lumped suitable'), (1, 'internal gradients'),
              (10, 'distributed model required'), (None, 'conduction-limited')),
       0.1, 1.0, 'gap: distributed coil thermal model (hot spot above the mean)', {'time_mode': 'static'}),
    _m('geometry.gap_fringing', 'Gap fringing / field spreading', 'geometry', 'replacement',
       'magnetic.uniform_gap_1d', 'gap / pole face width', 'eq-mrg-fringe-ratio',
       _bands((0.01, 'uniform gap'), (0.05, 'small correction'), (0.1, 'analytical fringing'),
              (0.3, 'numerical field solution'), (None, '3-D spreading')),
       0.05, 0.3, 'field solution (axf-2 image model / planar FEM / 3-D)', {}),
    _m('manufacturing.winding_position', 'Winding position tolerance', 'manufacturing', 'correction',
       'winding.ideal_layout', 'RMS position error / wire diameter (level limit)', 'eq-mrg-position-ratio',
       _bands((0.01, 'extremely precise'), (0.05, 'precision'), (0.1, 'controlled'), (0.25, 'significant variation'),
              (0.5, 'overlap and packing concerns'), (None, 'poor control')),
       0.1, 0.5, 'report fill / turns as a band; consider a finer level (bladed FDM, resin)', {}),
    _m('manufacturing.gap_tolerance', 'Air-gap tolerance', 'manufacturing', 'correction', 'geometry.nominal_gap',
       'level dimensional tolerance / nominal air gap', 'eq-mrg-gap-tolerance-ratio',
       _bands((0.02, 'nominal value is enough'), (0.1, 'small spread'), (0.3, 'report the card as a band'),
              (1.0, 'wide band: consider a finer level'), (None, 'gap not held: rub risk')),
       0.1, 1.0, 'card at gap - t and gap + t (min-max band); at t / g >= 1 a finer level or a larger gap',
       {}, basis='MODEL_REGIMES_PLAN mrg-2: cards become bands when tol / g > 0.1', esc=0.5),
    _m('material.electron_surface_scattering', 'Size-dependent resistivity (electron surface scattering)',
       'material-scale', 'correction', 'conductor.bulk_resistivity', 'electron mean free path / transverse dimension',
       'eq-mrg-electron-knudsen',
       _bands((0.001, 'bulk'), (0.01, 'bulk, check material'), (0.1, 'surface-scattering correction'),
              (1, 'size-dependent resistivity'), (10, 'strong boundary effects'), (None, 'quantum transport')),
       0.01, 0.1, 'rho (1 + 3/4 Kn (1 - p_s)) first order; beyond Kn ~0.1: gap: full Fuchs-Sondheimer / '
                  'Mayadas-Shatzkes with grain size', {}),
    _m('material.superparamagnetic', 'Thermal relaxation of fine magnetic particles', 'material-scale', 'replacement',
       'magnetic.bulk_particle', 'anisotropy barrier / thermal energy KV / k_B T (low = unstable)',
       'eq-mrg-thermal-magnetic',
       _bands((1, 'relaxes in ns'), (10, 'relaxes in us'), (20, 'relaxes in ms-s'), (25, 'seconds-minutes'),
              (30, 'hours'), (40, 'years'), (None, 'stable')),
       40.0, 10.0, 'gap: Neel relaxation / micromagnetic particle model', {}, esc=0.5,
       ttype='calculated-crossover', basis='tau = tau0 exp(KV / k_B T), tau0 ~ 1 ns assumed; activates as Pi FALLS'),
]

_A = (
    ('model-regime-check', 'model_regimes.custom.regime_check:model_regime_check',
     {'inputs_json': "{'<model id>': {symbol: value}, '*': {shared symbols}}: values in SI",
      'models': 'comma list of model ids (default all)', 'applied': 'model ids whose successor already ran',
      'category': 'conductor | magnetic | thermal | geometry | manufacturing | material-scale'},
     'Evaluates the physics-model registry (PhysicsModelApplicability) against stated values: regime number, band, '
     'log-smoothstep activation, and whether the baseline suffices, a correction applies, or the model must escalate '
     'to its successor (or a named gap). Selects models, never blends them.'),
)
SEED_MRG_ANALYSES = [dict(name=n, domain='model_regimes', callable_ref=fn, description=d, params_json=json.dumps(p),
                          enabled=True, is_prior=True, provenance_id=PROV, notes='arc mrg',
                          _converge=('callable_ref', 'description', 'params_json')) for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('model-', 'model-run-', 1)
    graph = gb.solution(name, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name,
                                                         'params': {p: gb.var_src(p) for p in params},
                                                         'resultVariable': 'result'}, outs=[['Return']]),
                        gb.ret('Return', 'result'))
    return dict(name=name, function_name=name.replace('-', '_'), target_runtime='python_backend',
                definition=json.dumps(graph), category='', _converge=('definition', 'contract_json'),
                contract_json=json.dumps({'description': description,
                                          'inputs': [{'name': p, 'required': False, 'description': m}
                                                     for p, m in params.items()],
                                          'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                          'executionRights': 'invoker'}))


SEED_MRG_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    from model_regimes.model_regimes_basis import PhysicsModelApplicability
    from polariApiServer.equationDefinition import EquationDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('EquationDefinition', EquationDefinition, SEED_MRG_EQUATION_ROWS),
            ('PhysicsModelApplicability', PhysicsModelApplicability, SEED_MRG_MODELS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MRG_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MRG_SOLUTIONS)]


MODEL_REGIMES_SEED_PAIRS = _pairs()
