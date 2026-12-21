"""
@module motors.motor_card_seed

arc mcd: the capability-card analyses (+ their direct-invocation solutions) and the commercial stepper catalogue
(MotorCatalogEntry rows from datasheets; motor_catalog_data.CATALOG). Cards themselves are DERIVED state: written by
the analyses, never seeded.
"""
import json

from polariApiServer.solutionDefinition import SolutionDefinition
from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import AnalysisDefinition

from motors.objects.motor_card.MotorCatalogEntry import MotorCatalogEntry
from motors.objects.motor_card.MotorBaseSource import MotorBaseSource
from motors.objects.motor_card.MotorForcePrincipleDefinition import MotorForcePrincipleDefinition
from motors.objects.motor_card.MotorKindDefinition import MotorKindDefinition
from motors.objects.motor_card._shared import SEED_MOTOR_KINDS, SEED_MOTOR_PRINCIPLES
from motors.motor_base_sources_data import SEED_MOTOR_BASE_SOURCES

PROV = 'mcd-0'
_ANALYSES = (
    ('motors-capability-card', 'capability_card_analysis',
     {'subject_class': "'MotorCatalogEntry' (computed from the datasheet) or the class of an explicit card's subject",
      'subject_ref': 'the MotorCatalogEntry name',
      'card_json': 'explicit card {name, subject_class, subject_ref, motion, actuation, actuation_size, '
                   'actuation_size_unit, fields: {field: [value|null, basis, source]}, operating, holding_unit}',
      'write': "'yes' writes / updates the MotorCapabilityCard row"},
     'The standard motor card: J per actuation, J per rotation (or per metre), step and reset time, power during the '
     'step, motion-limited and sustained rate, J per second, efficiency, holding, life; every value with its basis.'),
    ('motors-capability-cards-catalog', 'all_catalog_cards',
     {'write': "'yes' writes a card row per catalogue motor"},
     'A capability card for every commercial motor in the catalogue (refusals listed).'),
)
SEED_CARD_ANALYSES, SEED_CARD_SOLUTIONS = [], []
for _name, _fn, _params, _desc in _ANALYSES:
    SEED_CARD_ANALYSES.append(dict(name=_name, domain='motors', callable_ref='motors.custom.motor_card:' + _fn,
                                   description=_desc, params_json=json.dumps(_params), enabled=True, is_prior=False,
                                   provenance_id=PROV, notes='Dustin 2026-12-07: joules as the core motor metric'))
    _sol = _name.replace('motors-', 'motors-run-', 1)
    _graph = gb.solution(_sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                         gb.node('Call', 'AnalysisCall', {'analysis': _name,
                                                          'params': {p: gb.var_src(p) for p in _params},
                                                          'resultVariable': 'result'}, outs=[['Return']]),
                         gb.ret('Return', 'result'))
    SEED_CARD_SOLUTIONS.append(dict(name=_sol, function_name=_sol.replace('-', '_'), target_runtime='python_backend',
                                    definition=json.dumps(_graph), category='',
                                    contract_json=json.dumps({'description': _desc,
                                                              'inputs': [{'name': p, 'required': False,
                                                                          'description': d}
                                                                         for p, d in _params.items()],
                                                              'returns': [{'name': 'result',
                                                                           'description': 'the card(s)'}],
                                                              'executionRights': 'invoker'})))

try:
    from motors.motor_catalog_data import CATALOG as SEED_MOTOR_CATALOG
except ImportError:          # the catalogue file lands with the datasheet survey
    SEED_MOTOR_CATALOG = []

MOTOR_CARD_SEED_PAIRS = [
    # srf-mft: principles are code-owned vocabulary rows; kinds converge so renamed/re-placed kinds reach old DBs
    ('MotorForcePrincipleDefinition', MotorForcePrincipleDefinition,
     [dict(p, _converge=('display_name', 'short_names', 'magnet_needed', 'parts', 'physics_model', 'drive',
                         'unpowered_behaviour', 'make_route', 'priority', 'priority_reason', 'description'))
      for p in SEED_MOTOR_PRINCIPLES]),
    ('MotorKindDefinition', MotorKindDefinition,
     [dict(k, _converge=('display_name', 'force_principle', 'flux_path', 'description', 'examples'))
      for k in SEED_MOTOR_KINDS]),
    # srf-mbs: the open / expired-patent / public-domain base per kind; survey-owned, so every field converges
    ('MotorBaseSource', MotorBaseSource,
     [dict(r, _converge=tuple(k for k in r if k not in ('name', 'is_prior', 'provenance_id')))
      for r in SEED_MOTOR_BASE_SOURCES]),
                         ('AnalysisDefinition', AnalysisDefinition, SEED_CARD_ANALYSES),
                         ('SolutionDefinition', SolutionDefinition, SEED_CARD_SOLUTIONS),
                         # the mount classification is code-derived: converge it onto rows already in a DB
                         ('MotorCatalogEntry', MotorCatalogEntry,
                          [dict(e, _converge=['mount_standard', 'mount_frame']) for e in SEED_MOTOR_CATALOG])]
