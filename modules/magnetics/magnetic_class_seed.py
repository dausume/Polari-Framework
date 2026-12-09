"""
@module magnetics.magnetic_class_seed

arc mcl: magnetic behaviour classes, the options' magnetic profiles, motor part slots, composite rules, and the three
analyses (+ direct-invocation solutions) over them. Appended to MAGNETICS_SEED_PAIRS (magnet_core_seed).
"""
import json

from polariApiServer.solutionDefinition import SolutionDefinition
from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import AnalysisDefinition

from magnetics.objects.magnetic_class._shared import (PROV, SEED_BEHAVIOUR_CLASSES, SEED_COMPOSITE_RULES,
                                                      SEED_MATERIAL_MAGNETIC_PROFILES, SEED_MOTOR_PART_SLOTS,
                                                      SEED_REFERENCE_PROFILES)
from magnetics.objects.magnetic_class.MagneticBehaviourClass import MagneticBehaviourClass
from magnetics.objects.magnetic_class.MagneticCompositeRule import MagneticCompositeRule
from magnetics.objects.magnetic_class.MaterialMagneticProfile import MaterialMagneticProfile
from magnetics.objects.magnetic_class.MotorPartSlot import MotorPartSlot

_ANALYSES = (
    ('magnetics-composite-check', 'composite_check',
     {'option_a': 'MagneticMaterialOption name', 'option_b': 'MagneticMaterialOption name',
      'fraction_b': 'volume fraction of B (0..1)', 'operating_temp_c': 'optional operating temperature'},
     'Can two materials be composited, and what does the composite do: ordering-class rule, Hashin-Shtrikman '
     'permeability bounds, volume-average saturation, percolation, Curie cap, exchange spring, galvanic.'),
    ('magnetics-motor-part-materials', 'part_materials',
     {'slot': 'MotorPartSlot name', 'motor_kind': 'optional MotorKindDefinition name',
      'field_change_time_s': 'optional: how fast the field at the part changes (e.g. the stroke time)',
      'wall_thickness_m': 'optional: conducting wall thickness, for the eddy time constant',
      'wall_radius_m': 'optional: mean radius when the wall is a tube',
      'eddy_tau_s': 'optional: a stated eddy time constant instead of the geometry'},
     'Which materials can make a motor part: class screen + the part\'s active-role property checks.'),
    ('magnetics-material-classes', 'material_class_table', {},
     'Every magnetic material option with its ordering, coercivity and conduction classes and Curie temperature.'),
)
SEED_MCL_ANALYSES, SEED_MCL_SOLUTIONS = [], []
for _name, _fn, _params, _desc in _ANALYSES:
    SEED_MCL_ANALYSES.append(dict(name=_name, domain='magnetics',
                                  callable_ref='magnetics.custom.magnetic_composite:' + _fn, description=_desc,
                                  params_json=json.dumps(_params), enabled=True, is_prior=False, provenance_id=PROV,
                                  notes='Dustin 2026-12-07: material and magnetic-behaviour catalogue for motor parts'))
    _sol = _name.replace('magnetics-', 'magnetics-run-', 1)
    _graph = gb.solution(_sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                         gb.node('Call', 'AnalysisCall', {'analysis': _name,
                                                          'params': {p: gb.var_src(p) for p in _params},
                                                          'resultVariable': 'result'}, outs=[['Return']]),
                         gb.ret('Return', 'result'))
    SEED_MCL_SOLUTIONS.append(dict(name=_sol, function_name=_sol.replace('-', '_'), target_runtime='python_backend',
                                   definition=json.dumps(_graph), category='',
                                   contract_json=json.dumps({'description': _desc,
                                                             'inputs': [{'name': p, 'required': False,
                                                                         'description': d}
                                                                        for p, d in _params.items()],
                                                             'returns': [{'name': 'result', 'description': _desc}],
                                                             'executionRights': 'invoker'})))

MAGNETIC_CLASS_SEED_PAIRS = [
    ('MagneticBehaviourClass', MagneticBehaviourClass, SEED_BEHAVIOUR_CLASSES),
    ('MaterialMagneticProfile', MaterialMagneticProfile, SEED_MATERIAL_MAGNETIC_PROFILES + SEED_REFERENCE_PROFILES),
    ('MotorPartSlot', MotorPartSlot, SEED_MOTOR_PART_SLOTS),
    ('MagneticCompositeRule', MagneticCompositeRule, SEED_COMPOSITE_RULES),
    ('AnalysisDefinition', AnalysisDefinition, SEED_MCL_ANALYSES),
    ('SolutionDefinition', SolutionDefinition, SEED_MCL_SOLUTIONS),
]
