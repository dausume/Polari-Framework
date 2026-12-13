"""
@module mech_axis_specs.mech_axis_specs_seed

Seed rows of mech_axis_specs (arc mas-1): the axis equation rows, two example specs with a concept each, the derive
and match analyses with one-node run solutions, and the page.
"""
import json

from polariNoCode import graph_builder as gb

from mech_axis_specs.custom.axis_equations import SEED_AXIS_EQUATION_ROWS
from mech_axis_specs.objects.axis._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


_SPEC_CONVERGE = ()        # specs are design input: a person may edit them, so the seed never overwrites
SEED_MAS_SPECS = [
    dict(name='mas-spec-tool-head-x', display_name='Tool head, horizontal X axis',
         what_moves='a printed tool head (0.5 - 2 kg) on a horizontal axis; light machining pushes back up to 20 N',
         mass_kg_json=_j({'min': 0.5, 'max': 2.0}), process_force_N_json=_j({'min': -5, 'max': 20}),
         normal_force_N_json=_j({'min': 0, 'max': 10}), guide_friction_json=_j({}), incline_deg=0.0,
         com_offset_mm_json=_j({'along': 0, 'lateral': 15, 'height': 40}), travel_mm=300.0, speed_max_mm_s=200.0,
         accel_max_m_s2=3.0, duty_json=_j({'strokes_per_min': 20, 'hours_per_day': 24}), life_h=168.0,
         is_prior=True, provenance_id=PROV, notes='example spec (mas-1)'),
    dict(name='mas-spec-bin-lift', display_name='Kit bin lift, vertical',
         what_moves='a gripper carrying one loaded kit bin up and down a shelf (0.5 - 3.5 kg with the gripper)',
         mass_kg_json=_j({'min': 0.5, 'max': 3.5}), process_force_N_json=_j({'min': 0, 'max': 0}),
         normal_force_N_json=_j({'min': 0, 'max': 0}), guide_friction_json=_j({}), incline_deg=90.0,
         com_offset_mm_json=_j({'along': 0, 'lateral': 30, 'height': 60}), travel_mm=400.0, speed_max_mm_s=150.0,
         accel_max_m_s2=2.0, duty_json=_j({'strokes_per_min': 6, 'hours_per_day': 24}), life_h=168.0,
         is_prior=True, provenance_id=PROV, notes='example spec (mas-1); kit-1e top-lift bins are the heavy ones'),
]

SEED_MAS_CONCEPTS = [
    dict(name='mas-concept-tool-head-x-rail', display_name='Tool head X: one profile rail, one carriage, belt',
         spec_ref='mas-spec-tool-head-x', guide_kind='mech-guide:profile-rail', rails=1, carriages_per_rail=1,
         carriage_spacing_mm=0.0, rail_spacing_mm=0.0, drive_kind='mech-drive:belt-linear',
         belt_layout='open-ends-clamped', drive_wrap_deg=180.0, idler_wrap_deg=180.0, pretension_factor=1.25,
         static_safety_factor=2.0, is_prior=True, provenance_id=PROV, notes='example concept (mas-1)'),
    dict(name='mas-concept-bin-lift-rods', display_name='Bin lift: two rods, two bushings each, belt',
         spec_ref='mas-spec-bin-lift', guide_kind='mech-guide:round-rod-bushing', rails=2, carriages_per_rail=2,
         carriage_spacing_mm=60.0, rail_spacing_mm=120.0, drive_kind='mech-drive:belt-linear',
         belt_layout='open-ends-clamped', drive_wrap_deg=180.0, idler_wrap_deg=180.0, pretension_factor=1.25,
         static_safety_factor=2.0, is_prior=True, provenance_id=PROV, notes='example concept (mas-1)'),
]

_A = [
    ('mas-derive', 'axis_derive:derive', {"concept": "MechAxisConcept name, e.g. mas-concept-tool-head-x-rail"},
     'Derive the load envelope of every element of an axis concept (belt, drive pulley, idler, guide) from its '
     'spec ranges, through equation rows; writes MechConceptElement rows.'),
    ('mas-match', 'axis_match:match', {"concept": "MechAxisConcept name"},
     'Derive, then check every open candidate row against each element: fails / unknown / derived-ok, with the '
     'proof test each needs; writes MechCandidateMatch rows and the concept summary.'),
]

SEED_MAS_ANALYSES = [dict(name=n, domain='mech_axis_specs', callable_ref='mech_axis_specs.custom.' + fn,
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          _converge=('callable_ref', 'description', 'params_json'), notes='arc mas-1')
                     for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('mas-', 'mas-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m}
                                            for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': '', '_converge': ('definition', 'contract_json')}


SEED_MAS_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.equationDefinition import EquationDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech_axis_specs.mech_axis_specs_basis import MechAxisConcept, MechMotionSpec
    from mech_axis_specs.mech_axis_specs_page import SEED_MAS_PAGE_DISPLAYS
    return [('EquationDefinition', EquationDefinition, SEED_AXIS_EQUATION_ROWS),
            ('MechMotionSpec', MechMotionSpec, SEED_MAS_SPECS),
            ('MechAxisConcept', MechAxisConcept, SEED_MAS_CONCEPTS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MAS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MAS_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_MAS_PAGE_DISPLAYS)]


MECH_AXIS_SPECS_SEED_PAIRS = _pairs()
