"""
@module mech_encoders.mech_encoders_seed

Seed rows of the mech_encoders module (arc mdg, mdg-3): the position sensing of the two published YHorizon-JM actuators
as reference rows, the space the sizing search looks in, and the analyses.

Source of the reference rows: YHorizon-Robot/YHorizon-JM @ f201eae4 (mechanical/: CERN-OHL-S-2.0, strongly reciprocal).
Facts read from the README, the BOM and file names; nothing copied. The sensor parts are named as the source names
them; none of their datasheet figures is held (bought parts: no catalogue data), so counts, angle error and delay are
unknown until someone states them.

@consumers polari-app.json (seedPairs), mech_encoders.custom.encoder, motors.spm_radial_seed
"""
import json

from polariNoCode import graph_builder as gb

PROV = 'mdg-3'
YH_SOURCE = {'repo': 'https://github.com/YHorizon-Robot/YHorizon-JM',
             'commit': 'f201eae4cb254a01fddb4b22d09b783da300e7ea', 'commit_date': '2026-12-17', 'read': '2026-12-27',
             'licences': {'mechanical/, hardware/, images/, docs': 'CERN-OHL-S-2.0'},
             'reciprocity': 'strongly reciprocal: derivatives we distribute carry the same licence'}

SEED_ENCODERS = [
    dict(name='enc-yh-jm1', display_name='YH-JM1 position sensing, two sensors on a 30 / 31 vernier',
         sensing_json=json.dumps(dict(
             sensors='2 x MT6701 magnetic angle sensors', vernier_teeth=[30, 31], gear_material='POM',
             magnet='5 x 2 mm diametral disc per encoder', magnet_d_mm=5.0, magnet_t_mm=2.0,
             basis='README: 30/31-tooth vernier, 31 motor turns, 3.875 output turns span; mechanical/JM1/bom/README.md '
                   'POM encoder gears. Magnet 5 x 2 mm as recorded from the source at mdu-1 (which file: not re-checked). Gap to the sensor, magnet grade, sensor counts, '
                   'error and delay: not stated')),
         source_json=json.dumps(YH_SOURCE), is_prior=True, provenance_id='mdg-0'),
    dict(name='enc-yh-jm2', display_name='YH-JM2 position sensing, two sensors on a 30 / 31 vernier',
         sensing_json=json.dumps(dict(
             sensors='2 x KTH7812', vernier_teeth=[30, 31], vernier_module_mm=0.5,
             basis='README: +/-0.452 output turns (+/-162.75 deg) span; gear files 30 x 0.5 / 31 x 0.5')),
         source_json=json.dumps(YH_SOURCE), is_prior=True, provenance_id='mdg-0'),
]

_KNOB = 'KNOB: '
SEED_ENCODER_SPACES = [
    dict(name='mes-vernier-small', display_name='Small vernier tooth pairs beside a motor shaft',
         description='Two single-turn angle sensors on a tooth pair, the neighbourhood of the published 30 / 31 pair.',
         ranges_json=json.dumps(dict(motor_side_teeth=[12, 60], tooth_difference=[1, -1, 2, -2, 3, -3],
                                     modules_mm=[0.3, 0.4, 0.5, 0.6, 0.8])),
         rules_json=json.dumps(dict(decode_margin_min=2.0)),
         basis_json=json.dumps(dict(
             motor_side_teeth=_KNOB + 'both published units use 30; a factor of two or so either side',
             tooth_difference=_KNOB + 'the published pairs differ by one tooth; two and three give shorter ranges with '
                                      'wider steps when the counts share no factor',
             modules_mm=_KNOB + 'JM2 uses 0.5; its neighbours. The module sets the size, not the counting',
             decode_margin_min=_KNOB + 'turn count wanted to survive twice the stated error')),
         is_prior=True, provenance_id=PROV),
]

_SENSING = {
    'vernier_teeth': "tooth pair to use instead of the row's, e.g. 30,31",
    'counts_per_turn': 'counts per turn of one sensor', 'sensor_error_deg': 'angle error of one sensor, degrees',
    'pair_backlash_deg': 'backlash of the tooth pair seen at the second gear, degrees',
    'delay_s': 'age of a reading when it is used, s', 'sample_hz': 'readings per second',
    'max_speed_rad_s': 'highest speed the sensor follows', 'magnet_d_mm': 'magnet diameter',
    'magnet_t_mm': 'magnet thickness', 'air_gap_mm': 'magnet face to the sensing point',
    'remanence_t': 'remanence of the magnet, T', 'sensor_offset_mm': 'sensing point off the turning axis',
    'field_min_t': 'least field the sensor works at', 'field_max_t': 'most field the sensor works at'}
_A = [
    ('mech-encoder-check', 'mech_encoders.custom.encoder:encoder_check',
     dict({'encoder': 'MechanicalEncoderDefinition (default enc-yh-jm1)',
           'ratio': 'turns of the sensed shaft per output turn', 'absolute_output_turns': 'absolute range wanted',
           'output_resolution_deg': 'resolution wanted at the output',
           'output_error_max_deg': 'most angle error at the output from the sensor',
           'speed_rad_s': 'speed of the sensed shaft', 'pole_pairs': 'motor pole pairs, for the commutation lag',
           'electrical_lag_max_deg': 'most commutation lag', 'decode_margin_min': 'turn-count margin wanted',
           'stray_field_t': 'in-plane stray field at the sensor, T'}, **dict(_SENSING, **{
               'save_as': 'write the answer as the MechanicalEncoderCandidate row of this name'})),
     'One position sensing set against a need: absolute range, turn-count margin, resolution and angle lag at the '
     'output, the magnet field at the sensor. A sensor figure nobody states stays unknown. MODEL, NOT MEASURED.'),
    ('mech-encoder-size', 'mech_encoders.custom.encoder:encoder_size',
     {'ratio': 'turns of the sensed shaft per output turn', 'absolute_output_turns': 'absolute range wanted',
      'sensor_error_deg': 'angle error of one sensor, degrees (optional)',
      'pair_backlash_deg': 'backlash of the tooth pair at the second gear, degrees (optional)',
      'counts_per_turn': 'counts per turn of one sensor (optional)',
      'output_resolution_deg': 'resolution wanted at the output (optional)',
      'decode_margin_min': "turn-count margin wanted (default: the space's)",
      'space': 'MechanicalEncoderSpace to look in (default mes-vernier-small)',
      'limit': 'rows to list (default 40); every pair is counted', 'save': 'index of a listed row to save',
      'save_as': 'name of the MechanicalEncoderCandidate row to write it as'},
     'Every vernier tooth pair the space holds against an absolute range wanted at the output, each with the range it '
     'gives and the sensor error its turn count survives. MODEL, NOT MEASURED.'),
]


def _solution(name, params, desc):
    sol = name.replace('mech-encoder-', 'mech-encoder-run-', 1)
    graph = gb.solution(sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                        gb.node('Call', 'AnalysisCall', {'analysis': name, 'params': {p: gb.var_src(p) for p in params},
                                                         'resultVariable': 'result'}, outs=[['Return']]),
                        gb.ret('Return', 'result'))
    return dict(name=sol, function_name=sol.replace('-', '_'), target_runtime='python_backend',
                definition=json.dumps(graph), category='', _converge=('definition', 'contract_json'),
                contract_json=json.dumps({'description': desc,
                                          'inputs': [{'name': p, 'required': False, 'description': d}
                                                     for p, d in params.items()],
                                          'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                          'executionRights': 'invoker'}))


SEED_ANALYSES = [dict(name=n, domain='mech_encoders', callable_ref=fn, description=d, params_json=json.dumps(p),
                      enabled=True, is_prior=True, provenance_id=PROV, notes='arc mdg',
                      _converge=('callable_ref', 'description', 'params_json')) for n, fn, p, d in _A]
SEED_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

#: seed rows by class, for the analyses when no manager holds them
SEEDS = {'MechanicalEncoderDefinition': SEED_ENCODERS, 'MechanicalEncoderSpace': SEED_ENCODER_SPACES}


def _all(rows):
    return [dict(r, _converge=tuple(k for k in r if k not in ('name', 'provenance_id', 'is_prior'))) for r in rows]


def _pairs():
    import mech_encoders.mech_encoders_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MechanicalEncoderDefinition', b.MechanicalEncoderDefinition, _all(SEED_ENCODERS)),
            ('MechanicalEncoderSpace', b.MechanicalEncoderSpace, _all(SEED_ENCODER_SPACES)),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_SOLUTIONS)]


MECH_ENCODERS_SEED_PAIRS = _pairs()
