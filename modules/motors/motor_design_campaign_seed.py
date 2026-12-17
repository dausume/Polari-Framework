"""
@module motors.motor_design_campaign_seed

Task 2026-12-15 (motor design campaigns + controller compatibility): the motors-side analyses and solutions. The
campaign rows themselves are seeded by experiment_optimization (motor_campaign_seed) and run through its
exo-design-campaign analysis; the adapters live in motors/custom/campaign_*.py.
"""
import json

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import AnalysisDefinition
from polariApiServer.solutionDefinition import SolutionDefinition

PROV = 'task-2026-12-15-mdc'

_ANALYSES = [
    ('motors-cold-fit-run-sheet', 'motors.custom.cold_fit_sheet:cold_fit_run_sheet',
     {'operators': 'comma list of builder names (default op-1, op-2)',
      'builds_per_process': 'builds of each former per operator (default 2)', 'awg': 'spool gauge (default 20)',
      'requested_turns': 'the same requested turns for both formers (default 24)',
      'enamel_od_mm': 'measured enamel OD of the spool (blank = nominal, labelled)'},
     'Run sheet of the paired grooved-vs-smooth cold-fit campaign: same envelope, same measured spool, same '
     'requested turns, maximum usable turns measured separately, alternating ABBA build order per operator, the '
     'derived prediction per process beside EMPTY measured columns (winding time, actual turns, envelope, room '
     'resistance, rework). Nothing in it is a measurement.'),
    ('motors-controller-compatibility', 'motors.custom.control_compat:controller_compatibility',
     {'model': 'MotorModelRevision name', 'algorithm': 'ControlAlgorithmDefinition name',
      'firmware': 'FirmwareBuildProfile name', 'binding': 'BoardPinBinding name', 'stage': 'PowerStageProfile name',
      'workload': 'JSON: speed_rpm, angle_tolerance_deg, encoder_share_deg, i_ref_a, chop_band, i_abs_max_a, '
                  'i_trip_a (optional)', 'model_quantities': 'JSON: L_min_h, bus_v, R_ohm (optional)'},
     'One motor model x control algorithm x firmware build x board binding x power stage: equation match, board '
     'binding and timing / performance reported SEPARATELY, status compatible | derated | unverified | '
     'incompatible with every reason; simulation alone never makes compatible.'),
    ('motors-srm-timing-replay', 'motors.custom.srm_timing_replay:srm_timing_replay',
     {'radii': 'baseline | wide', 'teeth': 'A | B', 'steel': 'steel recipe',
      'potting': 'air | epoxy | alumina-epoxy-31', 'rpm': 'workload speed (default 3000)',
      'load_nm': 'workload load torque (default 0.005)', 'tune_budget': 'drive runs per controller (default 8)',
      'ambient_c': 'ambient for the hot-spot-limited chop level (default 25)',
      'scale': '1.0 | 1.25 (default 1.0)', 'wire_awg': '24 | 22 (default 24)'},
     'SRM 6/4 timing replay (SIMULATED): FEM flux map of one campaign design, ideal baseline, timing requirement '
     'from the workload sensitivity, one impairment at a time (encoder, PWM, delay, jitter, ADC; angle events apart '
     'from the current loop), each seeded controller profile whole, speed / load coverage, reference policy then an '
     'equal tuning budget per controller. Minutes (FEM).'),
]


def _rows(analyses):
    an, so = [], []
    for name, fn, params, desc in analyses:
        an.append(dict(name=name, domain='motors', callable_ref=fn, description=desc, params_json=json.dumps(params),
                       enabled=True, is_prior=False, provenance_id=PROV, notes='task 2026-12-15',
                       _converge=('callable_ref', 'description', 'params_json')))
        sol = name.replace('motors-', 'motors-run-', 1)
        graph = gb.solution(sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                            gb.node('Call', 'AnalysisCall', {'analysis': name,
                                                             'params': {p: gb.var_src(p) for p in params},
                                                             'resultVariable': 'result'}, outs=[['Return']]),
                            gb.ret('Return', 'result'))
        so.append(dict(name=sol, function_name=sol.replace('-', '_'), target_runtime='python_backend',
                       definition=json.dumps(graph), category='', _converge=('definition', 'contract_json'),
                       contract_json=json.dumps({'description': desc,
                                                 'inputs': [{'name': p, 'required': False, 'description': d}
                                                            for p, d in params.items()],
                                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                                 'executionRights': 'invoker'})))
    return an, so


SEED_MDC_ANALYSES, SEED_MDC_SOLUTIONS = _rows(_ANALYSES)
from motors.motor_control_seed import MOTOR_CONTROL_SEED_PAIRS  # noqa: E402

MOTOR_DESIGN_CAMPAIGN_SEED_PAIRS = [('AnalysisDefinition', AnalysisDefinition, SEED_MDC_ANALYSES),
                                    ('SolutionDefinition', SolutionDefinition, SEED_MDC_SOLUTIONS)
                                    ] + MOTOR_CONTROL_SEED_PAIRS
