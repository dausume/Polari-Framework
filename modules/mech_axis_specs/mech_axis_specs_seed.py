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

SEED_MAS_SPECS.append(dict(
    name='mas-spec-bin-lift-25', display_name='Heavy bin lift, vertical, up to 25 kg',
    what_moves='a gripper with a loaded crate, 1 - 25 kg, lifted slowly and then held on a lock (mas-6 / mas-7)',
    mass_kg_json=_j({'min': 1, 'max': 25}), process_force_N_json=_j({'min': 0, 'max': 0}),
    normal_force_N_json=_j({'min': 0, 'max': 0}), guide_friction_json=_j({}), incline_deg=90.0,
    com_offset_mm_json=_j({'along': 0, 'lateral': 30, 'height': 60}), travel_mm=400.0, speed_max_mm_s=150.0,
    accel_max_m_s2=0.5, duty_json=_j({'strokes_per_min': 6, 'hours_per_day': 24}), life_h=168.0, is_prior=True,
    provenance_id='mas-7', notes='the 25 kg bin lift worked in MECH_AXIS_SPECS_PLAN section 5'))

_K = ('name', 'display_name', 'holds_by', 'fail_safe', 'checks_json', 'geometry_keys_json', 'derivation',
      'failure_modes_json')
SEED_MAS_LOCK_KINDS = [dict(zip(_K, (
    n, dn, hb, fs, _j(ch), _j(gk), dv, _j(fm))), is_prior=True, provenance_id='mas-7',
    _converge=('display_name', 'holds_by', 'fail_safe', 'checks_json', 'geometry_keys_json', 'derivation',
               'failure_modes_json'), notes='') for n, dn, hb, fs, ch, gk, dv, fm in [
    ('mas-lock-pin-index', 'Pin into an index hole', 'form',
     'a spring pushes the pin into the next hole; a solenoid or cam pulls it out',
     ['pin shear', 'seat bearing', 'pin bending (single shear)', 'fail-safe', 'week hold', 'catch'],
     ['pins', 'shear_planes', 'pin_d_mm', 'seat_thickness_mm'], 'derived',
     ['pin shear', 'hole elongation', 'pin jams under load', 'misses the hole on a fast drop']),
    ('mas-lock-pawl-ratchet', 'Pawl and ratchet', 'form',
     'a spring holds the pawl on the ratchet teeth; the pawl rides the teeth on the way up and a solenoid lifts it '
     'to lower', ['ratchet tooth bending', 'ratchet tooth shear', 'pawl tip bending', 'pivot shear', 'fail-safe',
                  'week hold', 'catch'],
     ['teeth_engaged', 'face_width_mm', 'tooth_root_mm', 'tooth_height_mm'], 'derived',
     ['tooth shear', 'pawl tip breaks', 'pawl bounces off on a fast catch', 'pivot wear']),
    ('mas-lock-self-locking-screw', 'Self-locking screw or worm', 'friction',
     'holds by thread friction with no power; nothing to engage',
     ['self-locking margin', 'thread strength'], ['lead_mm', 'mean_d_mm'], 'derived',
     ['back-drives under vibration', 'friction falls when lubricated', 'nut thread wear']),
    ('mas-lock-hook', 'Hook or latch onto a shelf bar', 'form',
     'gravity or a spring swings the hook over the bar', ['hook bending (curved beam)', 'fail-safe', 'week hold'],
     [], 'owed', ['hook opens', 'bar bends', 'unhooks on a bounce']),
    ('mas-lock-spring-brake', 'Spring-applied brake', 'friction',
     'springs clamp the brake; power releases it', ['clamp force x friction x radius vs torque', 'fail-safe',
                                                    'wear'], [], 'owed',
     ['lining wear', 'friction falls with oil or heat', 'spring relaxes']),
    ('mas-lock-wedge-cam', 'Wedge or cam lock', 'friction',
     'a spring drives the wedge or cam into the gap; load tightens it',
     ['self-tightening angle vs friction', 'contact stress', 'fail-safe'], [], 'owed',
     ['slips when friction falls', 'jams and will not release', 'contact indentation']),
]]

_L = ('name', 'display_name', 'kind_ref', 'spec_ref', 'geometry_json', 'material_ref', 'seat_material_ref',
      'spring_engaged', 'safety_factor', 'notes')
SEED_MAS_LOCKS = [dict(zip(_L, (n, dn, k, 'mas-spec-bin-lift-25', _j(g), m, sm, sp, 2.0, nt)), hold_load_N=-1.0,
                       is_prior=True, provenance_id='mas-7') for n, dn, k, g, m, sm, sp, nt in [
    ('mas-lock-bin25-steel-pins', 'Two 6 mm steel pins in double shear through a 5 mm aluminium plate',
     'mas-lock-pin-index', {'pins': 2, 'shear_planes': 2, 'pin_d_mm': 6, 'seat_thickness_mm': 5, 'hole_pitch_mm': 20},
     'steel_carbon', 'al_6061', True, 'example: metal form lock'),
    ('mas-lock-bin25-pla-pawl', 'Printed PLA ratchet and pawl, 10 mm wide, steel pivot',
     'mas-lock-pawl-ratchet', {'teeth_engaged': 1, 'face_width_mm': 10, 'tooth_root_mm': 4, 'tooth_height_mm': 3,
                               'tooth_pitch_mm': 6, 'pawl_tip_root_mm': 5, 'pawl_tip_height_mm': 3, 'pivot_d_mm': 4,
                               'pivot_planes': 2, 'pivot_material': 'steel_carbon'},
     'pla', 'pla', True, 'example: printed form lock'),
    ('mas-lock-bin25-tr8x8', 'TR8x8 four-start lead screw, brass nut',
     'mas-lock-self-locking-screw', {'lead_mm': 8, 'mean_d_mm': 7, 'flank_half_angle_deg': 15},
     'steel_carbon', 'brass_lead_free', False, 'example: a fast lead does not self-lock'),
    ('mas-lock-bin25-tr8x2', 'TR8x2 single-start lead screw, brass nut',
     'mas-lock-self-locking-screw', {'lead_mm': 2, 'mean_d_mm': 7, 'flank_half_angle_deg': 15},
     'steel_carbon', 'brass_lead_free', False, 'example: a slow lead self-locks (dry)'),
]]

_A = [
    ('mas-derive', 'axis_derive:derive', {"concept": "MechAxisConcept name, e.g. mas-concept-tool-head-x-rail"},
     'Derive the load envelope of every element of an axis concept (belt, drive pulley, idler, guide) from its '
     'spec ranges, through equation rows; writes MechConceptElement rows.'),
    ('mas-match', 'axis_match:match', {"concept": "MechAxisConcept name"},
     'Derive, then check every open candidate row against each element: fails / unknown / derived-ok, with the '
     'proof test each needs; writes MechCandidateMatch rows and the concept summary.'),
    ('mas-lock-check', 'lock_check:lock_check', {"lock": "MechLockDesign name, e.g. mas-lock-bin25-steel-pins"},
     'Check a lock against the load its spec asks it to hold: strength from material yield through equation rows, '
     'fail-safe engagement, the week-long hold, and the drop a fail-safe catch must absorb; writes status and '
     'result_json on the lock row.'),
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
    from mech_axis_specs.mech_axis_specs_basis import MechAxisConcept, MechLockDesign, MechLockKind, MechMotionSpec
    from mech_axis_specs.mech_axis_specs_page import SEED_MAS_PAGE_DISPLAYS
    return [('EquationDefinition', EquationDefinition, SEED_AXIS_EQUATION_ROWS),
            ('MechMotionSpec', MechMotionSpec, SEED_MAS_SPECS),
            ('MechAxisConcept', MechAxisConcept, SEED_MAS_CONCEPTS),
            ('MechLockKind', MechLockKind, SEED_MAS_LOCK_KINDS),
            ('MechLockDesign', MechLockDesign, SEED_MAS_LOCKS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MAS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MAS_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_MAS_PAGE_DISPLAYS)]


MECH_AXIS_SPECS_SEED_PAIRS = _pairs()
