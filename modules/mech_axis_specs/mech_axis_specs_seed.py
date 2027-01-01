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
     'gravity or a spring swings the hook over the bar', ['hook inner-fibre yield (curved beam)', 'bar bearing',
                                                          'fail-safe', 'week hold', 'catch'],
     ['hooks', 'inner_radius_mm', 'section_depth_mm', 'section_width_mm'], 'derived',
     ['hook opens', 'bar bends', 'unhooks on a bounce']),
    ('mas-lock-spring-brake', 'Spring-applied brake', 'friction',
     'springs clamp the brake; power releases it', ['holding force n mu F R / r', 'fail-safe', 'week hold',
                                                    'lining wear', 'catch'],
     ['friction_faces', 'spring_force_N', 'friction_radius_mm', 'load_radius_mm'], 'derived',
     ['lining wear', 'friction falls with oil or heat', 'spring relaxes']),
    ('mas-lock-wedge-cam', 'Wedge or cam lock', 'friction',
     'a spring drives the wedge or cam into the gap; load tightens it',
     ['self-tightening mu / tan(angle)', 'contact crush', 'fail-safe', 'week hold', 'catch'],
     ['gripping_faces', 'wedge_angle_deg', 'contact_area_mm2'], 'derived',
     ['slips when friction falls', 'jams and will not release', 'contact indentation']),
]]

_L = ('name', 'display_name', 'kind_ref', 'spec_ref', 'geometry_json', 'material_ref', 'seat_material_ref',
      'spring_engaged', 'safety_factor', 'notes')
SEED_MAS_LOCKS = [dict(zip(_L, (n, dn, k, 'mas-spec-bin-lift-25', _j(g), m, sm, sp, 2.0, nt)), hold_load_N=-1.0,
                       is_prior=True, provenance_id='mas-7') for n, dn, k, g, m, sm, sp, nt in [
    ('mas-lock-bin25-steel-pins', 'Two 6 mm steel pins in double shear through a 5 mm aluminium plate',
     'mas-lock-pin-index', {'pins': 2, 'shear_planes': 2, 'pin_d_mm': 6, 'seat_thickness_mm': 5, 'hole_pitch_mm': 20,
                            'catch_stiffness_N_per_mm': 200, 'limiter_speed_mm_s': 50},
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
     'mas-lock-self-locking-screw', {'lead_mm': 2, 'mean_d_mm': 7, 'flank_half_angle_deg': 15, 'major_d_mm': 8,
                                     'minor_d_mm': 5.5, 'nut_length_mm': 10},
     'steel_carbon', 'brass_lead_free', False, 'example: a slow lead self-locks (dry)'),
    ('mas-lock-bin25-steel-hook', 'Steel plate hook, 6 x 5 mm section, 6 mm inner radius, onto a 10 mm steel bar',
     'mas-lock-hook', {'hooks': 1, 'inner_radius_mm': 6, 'section_depth_mm': 6, 'section_width_mm': 5,
                       'bar_d_mm': 10, 'engagement_travel_mm': 5, 'catch_stiffness_N_per_mm': 200,
                       'limiter_speed_mm_s': 50},
     'steel_carbon', 'steel_carbon', True, 'example: hook lock (mas-7b)'),
    ('mas-lock-bin25-plywood-brake', 'Spring-applied brake: birch plywood pads on a steel disc on the pulley shaft',
     'mas-lock-spring-brake', {'friction_faces': 2, 'spring_force_N': 200, 'friction_radius_mm': 30,
                               'load_radius_mm': 6.366, 'engagement_travel_mm': 2},
     'birch_plywood', 'steel_carbon', True, 'example: wood-lined holding brake (mas-7b); load radius = GT2 20T '
                                             'pitch radius'),
    ('mas-lock-bin25-steel-wedge', 'Two steel wedges gripping a steel bar, 5 degree wedge angle, 20 mm^2 per face',
     'mas-lock-wedge-cam', {'gripping_faces': 2, 'wedge_angle_deg': 5, 'contact_area_mm2': 20,
                            'engagement_travel_mm': 1},
     'steel_carbon', 'steel_carbon', True, 'example: self-tightening grip, no holes needed (mas-7b)'),
]]

def _spec(name, dn, what, m, travel, speed, accel, spm, notes):
    return dict(name=name, display_name=dn, what_moves=what, mass_kg_json=_j({'min': m[0], 'max': m[1]}),
                process_force_N_json=_j({'min': 0, 'max': 0}), normal_force_N_json=_j({'min': 0, 'max': 0}),
                guide_friction_json=_j({}), incline_deg=90.0, com_offset_mm_json=_j({}), travel_mm=travel,
                speed_max_mm_s=speed, accel_max_m_s2=accel, duty_json=_j({'strokes_per_min': spm,
                                                                          'hours_per_day': 24}),
                life_h=168.0, is_prior=True, provenance_id='mas-6', notes=notes)


SEED_MAS_SPECS += [
    _spec('mas-spec-fast-picker', 'Fast light picker, vertical', 'a gripper picking small parts, 0.2 - 3 kg',
          (0.2, 3.0), 400.0, 300.0, 3.0, 20, 'scenario: light, fast, many cycles'),
    _spec('mas-spec-tall-crate-store', 'Tall crate store, vertical', 'a crate of stock up to 80 kg to a 2 m shelf',
          (5.0, 80.0), 2000.0, 50.0, 0.2, 4 / 60.0, 'scenario: heavy-ish, tall, a few lifts an hour'),
    _spec('mas-spec-shelf-unit-lift', 'Shelf unit short lift, vertical',
          'a loaded shelf unit up to 300 kg, lifted 30 mm off the floor to roll it (pallet-jack style)',
          (40.0, 300.0), 30.0, 5.0, 0.05, 2 / 60.0, 'scenario: very heavy, very short lift, rare'),
    _spec('mas-spec-platform-150', 'Work platform lift, vertical',
          'a platform with up to 100 kg raised 150 mm to working height', (10.0, 100.0), 150.0, 50.0, 0.2, 0.5,
          'scenario: short, heavy, a lift every two minutes (mas-12 scissor case)'),
]

_SCREW = {'kind': 'screw', 'lead_mm': 2, 'mean_d_mm': 7, 'flank_half_angle_deg': 15, 'screw': 'steel_carbon',
          'nut': 'brass_lead_free'}
_WORM = {'kind': 'screw', 'lead_mm': 3.1416, 'mean_d_mm': 10, 'flank_half_angle_deg': 20, 'screw': 'steel_carbon',
         'nut': 'brass_lead_free', 'note': 'module 1, single start, 10 mm pitch diameter worm on a bronze-like wheel'}
_KNOB = 'plan-knob, not derived yet'
_R = ('name', 'display_name', 'components_json', 'drive_json', 'suited_json', 'strengths_json', 'weaknesses_json',
      'wear_items_json', 'state', 'notes')
SEED_MAS_ROUTES = [dict(zip(_R, (n, dn, _j(c), _j(d), _j(su), _j(st), _j(wk), _j(we), state, nt)), is_prior=True,
                        provenance_id='mas-6', _converge=_R[1:]) for n, dn, c, d, su, st, wk, we, state, nt in [
    ('mas-route-screw-jack', 'Screw jack (slow-lead lead screw), powered both ways',
     dict(lift='TR8x2 lead screw', hold='the screw itself (self-locking)', lower='powered descent', limiter='the '
          'screw (cannot run away)', absorber='none needed; a secondary pin lock guards nut failure'),
     dict(efficiency=[_SCREW], holds_unpowered='self-locking-screw', lowering='powered',
          transmission={'kind': 'screw', 'lead_mm': 2, 'root_d_mm': 5.5,
                                                         'end_fixity': 'fixed-pinned'}),
     dict(mass_kg_max=100, height_mm_max=600, strokes_per_hour_max=60),
     ['holds with no power', 'cannot drop', 'precise position', 'fewest parts'],
     ['slow and inefficient (most power becomes heat)', 'long screws whip', 'nut wears'],
     ['nut', 'screw flanks'], 'ready', ''),
    ('mas-route-belt-counterweight', 'Belt 2:1 with a counterweight, pin lock, shorted-winding limiter',
     dict(lift='belt over a moving pulley (2:1) plus a counterweight on its own cord', hold='mas-lock-pin-index',
          lower='motor-controlled; shorted-winding brake if power fails', limiter='shorted-winding motor brake',
          absorber='elastomer bumper under the pin'),
     dict(efficiency=[{'kind': 'sheaves', 'passes': 3, 'q': 0.95, 'basis': _KNOB}], counterweight=True,
          lowering='limiter', limiter_speed_mm_s=50, absorber_stroke_mm=5, lock_pitch_mm=20,
          transmission={'kind': 'pulley', 'pitch_radius_mm': 6.366, 'mechanical_advantage': 2,
                      'member': {'kind': 'belt', 'ref': 'GT2x6', 'falls': 2},
                      'counterweight_member': {'kind': 'rope', 'ref': 'uhmwpe-braid-3mm', 'falls': 1}}),
     dict(mass_kg_max=50, height_mm_max=2500, strokes_per_hour_max=1200),
     ['fast', 'efficient', 'long travel', 'motor only lifts the imbalance'],
     ['needs a lock and a limiter', 'counterweight doubles the moving mass', 'belt capacity unproven'],
     ['belt', 'pulley bearings', 'bumper (per catch)'], 'ready', ''),
    ('mas-route-tackle-worm', 'Block and tackle 4:1 on a self-locking worm winch, drum pawl',
     dict(lift='4-fall rope tackle wound by a worm-driven drum', hold='the worm (self-locking) + drum pawl',
          lower='powered descent through the worm', limiter='the worm', absorber='none needed for the worm; pawl '
          'catches a rope-drum slip'),
     dict(efficiency=[_WORM, {'kind': 'sheaves', 'passes': 4, 'q': 0.95, 'basis': _KNOB}],
          holds_unpowered='self-locking-screw', lowering='powered',
          transmission={'kind': 'pulley', 'pitch_radius_mm': 15, 'mechanical_advantage': 4, 'fixed_ratio': 30,
                        'note': 'worm 1-start on a 30-tooth wheel, 15 mm drum',
                      'member': {'kind': 'rope', 'ref': 'polyester-braid-6mm', 'falls': 4}}),
     dict(mass_kg_max=500, height_mm_max=5000, strokes_per_hour_max=12),
     ['very heavy and very tall', 'holds with no power', 'rope is cheap to replace'],
     ['slow', 'rope stretch and wear', 'needs headroom for the blocks'],
     ['rope', 'sheave bearings', 'worm wheel'], 'ready', ''),
    ('mas-route-scissor-screw', 'Scissor platform driven by a lead screw',
     dict(lift='single-stage scissor, 300 mm arms, 10-50 deg, pushed by a TR8x2 screw', hold='the screw',
          lower='powered descent', limiter='the screw', absorber='none needed'),
     dict(efficiency=[_SCREW, {'kind': 'factor', 'value': 0.9, 'basis': _KNOB + ' (scissor pivots)'}],
          holds_unpowered='self-locking-screw', lowering='powered',
          transmission={'kind': 'scissor', 'stages': 1, 'arm_mm': 300, 'angle_min_deg': 10, 'angle_max_deg': 50,
                        'sides': 2, 'arm_section': {'thickness_mm': 6, 'depth_mm': 30, 'material': 'steel_carbon'},
                        'pin_d_mm': 8, 'pin_material': 'steel_carbon',
                        'actuator': {'kind': 'screw', 'lead_mm': 2, 'root_d_mm': 5.5, 'end_fixity': 'fixed-pinned',
                                     'free_length_mm': 300}}),
     dict(mass_kg_max=500, height_mm_min=20, strokes_per_hour_max=30),
     ['heavy platforms', 'compact when lowered', 'holds with no power'],
     ['short travel', 'screw force peaks when closed (5.7 x the load at 10 deg)',
      'the seeded 6 x 30 mm arms reach SF 2 in buckling only to ~213 kg when closed (mas-12b)'],
     ['nut', 'pivot bushings'], 'ready', 'one stage reaches 178 mm = 300 (sin 50 - sin 10); the geometry refuses more '
     '(mas-12)'),
    ('mas-route-lever-jack', 'Lever or cam short lift, pinned (pallet-jack style)',
     dict(lift='10:1 lever pushed by a TR8x2 screw', hold='the screw, then pins drop in',
          lower='powered descent', limiter='the screw', absorber='none needed'),
     dict(efficiency=[_SCREW, {'kind': 'factor', 'value': 0.9, 'basis': _KNOB + ' (lever pivots)'}],
          holds_unpowered='self-locking-screw', lowering='powered',
          transmission={'kind': 'screw', 'lead_mm': 2, 'mechanical_advantage': 10, 'root_d_mm': 5.5,
                        'end_fixity': 'fixed-pinned', 'extra_length_mm': 60}),
     dict(mass_kg_max=1000, height_mm_max=40, strokes_per_hour_max=6),
     ['very heavy', 'tiny energy (short lift)', 'then roll it on cheap wheels'],
     ['only a few cm of lift'], ['nut', 'pivots'], 'ready', ''),
    ('mas-route-belt-eddy', 'Belt 1:1 with an eddy-current limiter and pawl',
     dict(lift='belt, drive pulley and idler', hold='mas-lock-pawl-ratchet',
          lower='motor-controlled; eddy brake (one-way clutch) always limits the descent',
          limiter='permanent-magnet eddy disc', absorber='spring pawl'),
     dict(efficiency=[{'kind': 'sheaves', 'passes': 2, 'q': 0.95, 'basis': _KNOB}], lowering='limiter',
          limiter_speed_mm_s=300, limiter_always_on=True, absorber_stroke_mm=3, lock_pitch_mm=6,
          transmission={'kind': 'pulley', 'pitch_radius_mm': 6.366, 'mechanical_advantage': 1,
                      'member': {'kind': 'belt', 'ref': 'GT2x9', 'falls': 1}}),
     dict(mass_kg_max=10, height_mm_max=2500, strokes_per_hour_max=3600),
     ['fastest', 'no-wear limiter for very many cycles', 'simple'],
     ['light loads only without a counterweight', 'eddy brake design owed'],
     ['belt', 'pulley bearings', 'pawl'], 'ready', ''),
    ('mas-route-ball-screw-eddy', 'Ball screw 16 x 10, direct or belt-reduced, eddy-current limiter and pin lock',
     dict(lift='16 mm ball screw, 10 mm lead, turning in a ball nut on the carriage', hold='mas-lock-pin-index',
          lower='motor-controlled; eddy brake (one-way clutch) always limits the descent',
          limiter='permanent-magnet eddy disc', absorber='rubber bumper'),
     dict(efficiency=[{'kind': 'factor', 'value': 0.9,
                       'basis': _KNOB + ' (rolling-ball nut; no openly licensed figure held, as mech '
                                        'MECH_LINEAR_EFFICIENCY)'}],
          lowering='limiter', limiter_speed_mm_s=50, limiter_always_on=True, absorber_stroke_mm=5, lock_pitch_mm=20,
          transmission={'kind': 'screw', 'lead_mm': 10, 'end_fixity': 'fixed-pinned', 'nominal_d_mm': 16,
                        'nut': 'ball',
                        'note': 'SFU1610 size (mech_screw); root diameter not held, so its whirl speed is unknown'}),
     dict(mass_kg_max=200, height_mm_max=1000, strokes_per_hour_max=600),
     ['efficient', 'stiff and precise', 'high force from a small torque', 'no tension member to creep'],
     ['back-drives: needs a lock and a limiter', 'long screws whip', 'ball nut needs bought balls',
      'eddy brake design owed'],
     ['ball nut', 'end bearings', 'bumper (per catch)'], 'ready',
     'arc mas-13 (Dustin 2026-12-18): direct vertical lift from one motor or a gang'),
    ('mas-route-hydraulic', 'Hydraulic cylinder, lowered through a restrictor',
     dict(lift='pump + single-acting cylinder', hold='check valve + pin lock', lower='pressure-compensated restrictor',
          limiter='hose-burst valve', absorber='none (fluid)'),
     dict(), dict(), ['very high force in a small space'], ['seals and cylinders have no open design held yet'],
     ['seals', 'fluid'], 'deferred', 'deferred until open seal and cylinder designs are held'),
]]

_LM = ('name', 'display_name', 'kind', 'spec_ref', 'route_ref', 'motor_ref', 'geometry_json', 'drive_json',
       'target_speed_mm_s', 'notes')
_LDO = 'cat:ldo-motors:ldo-42sth48-2504ac'
_GT2 = 6.366
SEED_MAS_LIMITERS = [dict(zip(_LM, (n, dn, k, sp, rt, mo, _j(ge), _j(dr), tg, nt)), safety_factor=2.0,
                          is_prior=True, provenance_id='mas-10') for n, dn, k, sp, rt, mo, ge, dr, tg, nt in [
    ('mas-limiter-bin25-short-3to1', 'Shorted LDO 42STH48 stepper, 3:1 to the GT2 20T pulley, 2:1 belt',
     'shorted-winding', 'mas-spec-bin-lift-25', 'mas-route-belt-counterweight', _LDO, {},
     {'pulley_radius_mm': _GT2, 'rotor_turns_per_pulley_turn': 3, 'mechanical_advantage': 2}, 50.0,
     'example: too little reduction, near the braking peak'),
    ('mas-limiter-bin25-short-6to1', 'Shorted LDO 42STH48 stepper, 6:1 to the GT2 20T pulley, 2:1 belt',
     'shorted-winding', 'mas-spec-bin-lift-25', 'mas-route-belt-counterweight', _LDO, {},
     {'pulley_radius_mm': _GT2, 'rotor_turns_per_pulley_turn': 6, 'mechanical_advantage': 2}, 50.0,
     'example: enough reduction'),
    ('mas-limiter-arm-lift-short-6to1', 'Shorted LDO 42STH48 stepper, 6:1 to the GT2 20T pulley, 2:1 belt, under the arm\'s carriage',
     'shorted-winding', 'mas-spec-arm-lift', 'mas-route-belt-counterweight', _LDO, {},
     {'pulley_radius_mm': _GT2, 'rotor_turns_per_pulley_turn': 6, 'mechanical_advantage': 2}, 50.0,
     'gan-2: as the 25 kg bin lift; a bought stepper stands in until one of ours has its shorted-winding data'),
    ('mas-limiter-arm-lift-tray-short-6to1', 'Shorted LDO 42STH48 stepper, 6:1 to the GT2 20T pulley, 2:1 belt, under the carriage with arm and tray',
     'shorted-winding', 'mas-spec-arm-lift-tray', 'mas-route-belt-counterweight', _LDO, {},
     {'pulley_radius_mm': _GT2, 'rotor_turns_per_pulley_turn': 6, 'mechanical_advantage': 2}, 50.0,
     'gan-2: as mas-limiter-arm-lift-short-6to1, with up to 3 kg of parts riding along'),
    ('mas-limiter-arm-lift-deliver-short-6to1', 'Shorted LDO 42STH48 stepper, 6:1 to the GT2 20T pulley, 2:1 belt, under arm, tray and sliding fork',
     'shorted-winding', 'mas-spec-arm-lift-deliver', 'mas-route-belt-counterweight', _LDO, {},
     {'pulley_radius_mm': _GT2, 'rotor_turns_per_pulley_turn': 6, 'mechanical_advantage': 2}, 50.0, 'gan-2: as the one with a tray'),
    ('mas-limiter-picker-eddy-1to1', 'Hexaferrite eddy disc on the pulley shaft (1:1), 3 mm aluminium',
     'eddy-disc', 'mas-spec-fast-picker', 'mas-route-belt-eddy', '',
     {'magnet_material': 'opt-sintered-hexaferrite', 'disc_material': 'opt-aluminum-wire', 'magnet_thickness_mm': 5,
      'disc_thickness_mm': 3, 'air_gap_mm': 0.5, 'poles': 4, 'pole_area_mm2': 100, 'pole_radius_mm': 25},
     {'pulley_radius_mm': _GT2, 'rotor_turns_per_pulley_turn': 1, 'mechanical_advantage': 1}, 300.0,
     'example: too little damping direct on the shaft'),
    ('mas-limiter-picker-eddy-4to1', 'Hexaferrite eddy disc stepped up 4:1, 3 mm aluminium',
     'eddy-disc', 'mas-spec-fast-picker', 'mas-route-belt-eddy', '',
     {'magnet_material': 'opt-sintered-hexaferrite', 'disc_material': 'opt-aluminum-wire', 'magnet_thickness_mm': 5,
      'disc_thickness_mm': 3, 'air_gap_mm': 0.5, 'poles': 4, 'pole_area_mm2': 100, 'pole_radius_mm': 25},
     {'pulley_radius_mm': _GT2, 'rotor_turns_per_pulley_turn': 4, 'mechanical_advantage': 1}, 300.0,
     'example: a 4:1 step-up gives 16x the damping'),
]]

SEED_MAS_SPECS += [dict(_spec('mas-spec-bin-transfer', 'Bin transfer, horizontal', 'a locked 25 kg bin carried '
                              'sideways on its carriage', (1.0, 25.0), 1000.0, 400.0, 1.0, 3, 'scenario: mas-8 bin'),
                        incline_deg=0.0, provenance_id='mas-9'),
                   dict(_spec('mas-spec-shelf-unit-roll', 'Shelf unit roll, horizontal', 'a lifted 300 kg shelf '
                              'unit rolled to its new place', (40.0, 300.0), 3000.0, 100.0, 0.1, 2 / 60.0,
                              'scenario: mas-8 shelf'), incline_deg=0.0, provenance_id='mas-9')]

#: arc oaf (2026-12-31): the four-joint OpenArm on our own drives holds its hand straight down along one line only, so it rides on a rail along joint 1's axis
SEED_MAS_SPECS.append(dict(
    name='mas-spec-arm-rail', display_name='OpenArm (own drives, four joints) along a bench', what_moves='build arm-openarm-a-rods with its base plate, hand and up to 2 kg',
    mass_kg_json=_j({'min': 14, 'max': 18}), process_force_N_json=_j({'min': -100, 'max': 100}), normal_force_N_json=_j({'min': 0, 'max': 0}), guide_friction_json=_j({'min': 0.005, 'max': 0.02}),
    incline_deg=0.0, com_offset_mm_json=_j({'along': 0, 'lateral': 150, 'height': 170}), travel_mm=1000.0, speed_max_mm_s=300.0, accel_max_m_s2=1.0, duty_json=_j({'strokes_per_min': 4, 'hours_per_day': 24}),
    life_h=168.0, is_prior=True, provenance_id='oaf-3',
    notes='mass: drives 8.9, own brackets 2.1, the rest (seats, base plate, hand, load) ESTIMATED; 100 N along the rail: a push of the hand, chosen; offsets: arm stretched forward, about 22 N m at rest over 15 kg; travel, speed '
          'and duty chosen. NOT in the derived loads: joint 1 turning with its peak of 74 N m about the rail, 74 / rail spacing shared by the carriages of one rail: 186 N each more at 200 mm and two carriages'))
SEED_MAS_CONCEPTS.append(dict(
    name='mas-concept-arm-rail', display_name='Arm rail: two profile rails 200 apart, two carriages each, belt', spec_ref='mas-spec-arm-rail', guide_kind='mech-guide:profile-rail', rails=2, carriages_per_rail=2,
    carriage_spacing_mm=150.0, rail_spacing_mm=200.0, drive_kind='mech-drive:belt-linear', belt_layout='open-ends-clamped', drive_wrap_deg=180.0, idler_wrap_deg=180.0, pretension_factor=1.25, static_safety_factor=2.0,
    is_prior=True, provenance_id='oaf-3', notes='how it hangs on the post or the bench is open (isle)'))

# the gantry before a storage bench (Dustin 2026-12-31: it "should be capable of locking in place ... so it only has to lift the arm and then the arm only has to lift the load, and both do not move at the same time")
SEED_MAS_SPECS.append(dict(
    name='mas-spec-arm-lift', display_name='OpenArm (own drives, four joints) up and down before a bench', what_moves='build arm-openarm-a-rods folded, its plate and carriage, at most one tray held still',
    mass_kg_json=_j({'min': 18.8, 'max': 19.9}), process_force_N_json=_j({'min': 0, 'max': 0}), normal_force_N_json=_j({'min': 0, 'max': 0}), guide_friction_json=_j({'min': 0.005, 'max': 0.02}),
    incline_deg=90.0, com_offset_mm_json=_j({'along': 0, 'lateral': 170, 'height': 170}), travel_mm=500.0, speed_max_mm_s=100.0, accel_max_m_s2=0.5, duty_json=_j({'strokes_per_min': 2, 'hours_per_day': 24}),
    life_h=168.0, is_prior=True, provenance_id='gan-2',
    notes='mass: arm 16.8 (parts list openarm-own-a) + 2.0 for plate and carriage (ESTIMATE) + at most 1.1 held; no process force: the arm works only while the carriage is locked; travel: shoulder 800 to 1300, by poses '
          '(maker_kits.custom.arm_poses: 800 to 1200 serves the drawers of four benches, 1250 to 1350 sets a tray on the top); offsets: arm stretched out, 28 N m over 16.8 kg; speed, acceleration and duty chosen'))

SEED_MAS_SPECS.append(dict(
    name='mas-spec-arm-lift-tray', display_name='OpenArm with a tray beside it, up and down before a bench', what_moves='build arm-openarm-a-rods folded, its plate and carriage, a tray on a fork with up to 3 kg of parts',
    mass_kg_json=_j({'min': 20.0, 'max': 23.0}), process_force_N_json=_j({'min': 0, 'max': 0}), normal_force_N_json=_j({'min': 0, 'max': 0}), guide_friction_json=_j({'min': 0.005, 'max': 0.02}),
    incline_deg=90.0, com_offset_mm_json=_j({'along': 0, 'lateral': 190, 'height': 170}), travel_mm=500.0, speed_max_mm_s=100.0, accel_max_m_s2=0.5, duty_json=_j({'strokes_per_min': 2, 'hours_per_day': 24}),
    life_h=168.0, is_prior=True, provenance_id='gan-2',
    notes='mass: as mas-spec-arm-lift (16.8 arm + 2.0 plate and carriage, ESTIMATE) + 1.2 tray and fork (ESTIMATE) + at most 3.0 in it (row KitArmCarriage front-gantry-tray); the arm holds nothing while the carriage runs. offsets: (28 N m of the '
          'stretched arm + 4.2 kg x 356 mm of the tray, both taken to one side) over 23 kg; speed, acceleration and duty as there'))

SEED_MAS_SPECS.append(dict(
    name='mas-spec-arm-gantry-along', display_name='The arm\'s gantry along a bench, carriage locked', what_moves='column with its carriage on the lock, arm folded, counterweight',
    mass_kg_json=_j({'min': 45, 'max': 65}), process_force_N_json=_j({'min': 0, 'max': 0}), normal_force_N_json=_j({'min': 0, 'max': 0}), guide_friction_json=_j({'min': 0.005, 'max': 0.02}),
    incline_deg=0.0, com_offset_mm_json=_j({'along': 0, 'lateral': 170, 'height': 500}), travel_mm=2400.0, speed_max_mm_s=300.0, accel_max_m_s2=0.5, duty_json=_j({'strokes_per_min': 1, 'hours_per_day': 24}),
    life_h=168.0, is_prior=True, provenance_id='gan-2', notes='mass: 19.9 lifted + 19.4 counterweight + column 6 to 26 (ESTIMATE, not designed); travel: the bench for ten Vorons; it locks here too before the arm works'))

SEED_MAS_SPECS.append(dict(
    name='mas-spec-arm-gantry-along-tray', display_name='The arm\'s gantry with its riding tray along a bench, carriage locked', what_moves='column with its carriage on the lock, arm folded, counterweight',
    mass_kg_json=_j({'min': 47, 'max': 71}), process_force_N_json=_j({'min': 0, 'max': 0}), normal_force_N_json=_j({'min': 0, 'max': 0}), guide_friction_json=_j({'min': 0.005, 'max': 0.02}),
    incline_deg=0.0, com_offset_mm_json=_j({'along': 0, 'lateral': 170, 'height': 500}), travel_mm=2400.0, speed_max_mm_s=300.0, accel_max_m_s2=0.5, duty_json=_j({'strokes_per_min': 1, 'hours_per_day': 24}),
    life_h=168.0, is_prior=True, provenance_id='gan-2', notes='mass: 20.0 to 23.0 lifted + 21.5 counterweight + column 6 to 26 (ESTIMATE, not designed); travel: the bench for ten Vorons; it locks here too before the arm works'))

SEED_MAS_SPECS.append(dict(next(r for r in SEED_MAS_SPECS if r['name'] == 'mas-spec-arm-lift-tray'), name='mas-spec-arm-lift-deliver', display_name='OpenArm with a tray on a sliding fork, up to over the top of a bench', travel_mm=700.0,
                           mass_kg_json=_j({'min': 21.5, 'max': 24.5}), com_offset_mm_json=_j({'along': 0, 'lateral': 250, 'height': 170}),
                           notes='mass: 16.8 arm + 2.0 plate and carriage (ESTIMATE) + 0.5 tray + 2.2 fork and its slide (ESTIMATE, not designed) + at most 3.0 in it; shoulder 800 to 1500, above 1300 only to set trays on the top; offsets: fork slid in with 5.7 kg at 535 mm (30 N m) and the arm\'s 28 N m '
                                 'both to one side over 24.5 kg, which is more than happens: the arm is folded then'))
SEED_MAS_SPECS.append(dict(next(r for r in SEED_MAS_SPECS if r['name'] == 'mas-spec-arm-gantry-along-tray'), name='mas-spec-arm-gantry-along-deliver', display_name='The arm\'s overhead gantry with its tray along a bench, carriage locked', mass_kg_json=_j({'min': 50, 'max': 76}),
                           notes='mass: 21.5 to 24.5 lifted + 23.0 counterweight + column and its carriage 6 to 28 (ESTIMATE, not designed); else as mas-spec-arm-gantry-along'))

_WP = 'Wikipedia "Rolling resistance", coefficient table'
_RP = ('name', 'display_name', 'wheel', 'surface', 'crr_min', 'crr_max', 'b_mm', 'source', 'notes')
SEED_MAS_ROLLING = [dict(zip(_RP, row), licence='CC BY-SA 4.0' if row[7] else '', is_prior=True,
                         provenance_id='mas-9', _converge=_RP[1:]) for row in [
    ('mas-roll-steel-wheel-steel-rail', 'Steel wheel on steel rail', 'steel', 'steel rail', 0.0010, 0.0024, 0.5,
     _WP + ' (b from Hibbeler)', 'passenger rail car about 0.0020'),
    ('mas-roll-steel-ball-steel', 'Hardened steel balls on steel', 'hardened steel ball', 'steel', 0.0010, 0.0015,
     0.1, _WP + ' (b from Hibbeler)', 'recirculating ball carriages and ball transfer units'),
    ('mas-roll-cast-iron-wheel-steel-rail', 'Cast iron wheel on steel rail', 'cast iron', 'steel rail', 0.0019,
     0.0065, -1.0, _WP, 'mine car wheels'),
    ('mas-roll-pneumatic-concrete', 'Pneumatic tyre on concrete', 'pneumatic rubber tyre', 'concrete', 0.0100,
     0.0150, -1.0, _WP + ' (car tyres, Gillespie)', 'pneumatic caster wheels assumed similar: a pull test confirms'),
    ('mas-roll-pom-steel', 'POM wheel on steel', 'POM', 'steel', -1.0, -1.0, -1.0, '',
     'no open value held (D-mas-18): unknown until a pull test'),
    ('mas-roll-polyurethane-concrete', 'Polyurethane caster on concrete', 'polyurethane tread', 'concrete', -1.0,
     -1.0, -1.0, '', 'no open value held (D-mas-18): unknown until a pull test'),
]]

_TR = ('name', 'display_name', 'support', 'rolling_pair_ref', 'slide_material', 'slide_counter', 'drive_json',
       'suited_json', 'strengths_json', 'weaknesses_json', 'notes')
_WHEELS = {
    'mas-transfer-steel-wheels-track': {'count': 4, 'radius_mm': 25, 'width_mm': 10, 'wheel_material': 'steel_carbon',
                                        'rail_material': 'steel_carbon', 'contact': 'line'},
    'mas-transfer-ball-carriage-rail': {'count': 4, 'contact': 'none',
                                        'why': 'carriage balls are hardened bearing steel: no open yield held and no '
                                               'open static rating (catalogue C0 not stored, D-mbl-6)'},
    'mas-transfer-pneumatic-casters': {'count': 4, 'contact': 'none',
                                       'why': 'a tyre\'s load limit is its inflation and carcass, not Hertz: no open '
                                              'value held; load test'},
    'mas-transfer-pu-casters': {'count': 4, 'contact': 'none', 'why': 'no open PU tread data held'},
    'mas-transfer-uhmwpe-skids': {'count': 4, 'contact': 'skid', 'material': 'uhmwpe', 'area_mm2': 2500},
    'mas-transfer-pom-wheels-steel-bar': {'count': 4, 'radius_mm': 20, 'width_mm': 12, 'wheel_material': 'pom',
                                          'rail_material': 'steel_carbon', 'contact': 'line'},
}
SEED_MAS_TRANSFERS = [dict(zip(_TR, (n, dn, sup, rp, sm, sc, _j(d), _j(su), _j(st), _j(wk), nt)), state='ready',
                           wheels_json=_j(_WHEELS.get(n, {})), is_prior=True, provenance_id='mas-9',
                           _converge=_TR[1:] + ('wheels_json',))
                      for n, dn, sup, rp, sm, sc, d, su, st, wk, nt in [
    ('mas-transfer-steel-wheels-track', 'Steel wheels on a steel flat-bar track, belt pulled', 'rolling',
     'mas-roll-steel-wheel-steel-rail', '', '', {'drive': 'belt or rope pull', 'efficiency': 0.9},
     {'mass_kg_max': 1000, 'travel_mm_max': 10000}, ['lowest resistance', 'carries heavy loads on small wheels'],
     ['needs a track', 'wheel bearings add drag'], ''),
    ('mas-transfer-ball-carriage-rail', 'Recirculating ball carriages on profile rails, belt pulled', 'rolling',
     'mas-roll-steel-ball-steel', '', '', {'drive': 'belt pull', 'efficiency': 0.9},
     {'mass_kg_max': 200, 'travel_mm_max': 3000}, ['precise', 'very low drag'], ['rails cost more per metre'], ''),
    ('mas-transfer-pneumatic-casters', 'Pneumatic casters on a concrete floor, pushed or rope pulled', 'rolling',
     'mas-roll-pneumatic-concrete', '', '', {'drive': 'rope pull or hand push', 'efficiency': 0.9},
     {'mass_kg_max': 600, 'travel_mm_max': 50000}, ['no track', 'rolls over joints'], ['higher drag', 'steering'],
     ''),
    ('mas-transfer-pu-casters', 'Polyurethane casters on a concrete floor', 'rolling',
     'mas-roll-polyurethane-concrete', '', '', {'drive': 'rope pull or hand push', 'efficiency': 0.9},
     {'mass_kg_max': 600, 'travel_mm_max': 50000}, ['common', 'no track'], ['no open rolling value held'], ''),
    ('mas-transfer-pom-wheels-steel-bar', 'Printed or cut POM wheels on a steel flat bar', 'rolling',
     'mas-roll-pom-steel', '', '', {'drive': 'belt or rope pull', 'efficiency': 0.9},
     {'mass_kg_max': 300, 'travel_mm_max': 5000}, ['makeable in the microfactory', 'quiet'],
     ['no open rolling value held', 'creep under a held load'], 'mas-2a'),
    ('mas-transfer-uhmwpe-skids', 'UHMWPE skids sliding on a steel track', 'sliding', '', 'uhmwpe', 'steel_carbon',
     {'drive': 'belt or rope pull', 'efficiency': 0.9}, {'mass_kg_max': 300, 'travel_mm_max': 3000},
     ['no moving parts', 'cheap, printable or cut'], ['about 50 x the drag of steel wheels', 'breakaway force'],
     ''),
]]

SEED_MAS_LOCKS += [dict(zip(_L, ('mas-lock-shelf300-steel-pins', 'Four 8 mm steel pins, double shear, 6 mm steel '
                                 'seat', 'mas-lock-pin-index', 'mas-spec-shelf-unit-lift',
                                 _j({'pins': 4, 'shear_planes': 2, 'pin_d_mm': 8, 'seat_thickness_mm': 6,
                                     'hole_pitch_mm': 10, 'catch_stiffness_N_per_mm': 500}),
                                 'steel_carbon', 'steel_carbon', True, 'mas-8 shelf sequence lock')),
                        hold_load_N=-1.0, is_prior=True, provenance_id='mas-8')]

# along the bench nothing falls: the lock holds the stuck arm's 115 N; by poses a place every 75 mm serves the drawers (coarser not tried)
SEED_MAS_LOCKS.append(dict(zip(_L, ('mas-lock-arm-along-steel-pin', 'One 6 mm steel pin, double shear, into a 5 mm aluminium strip on the beam, holes every 75 mm', 'mas-lock-pin-index', 'mas-spec-arm-gantry-along',
                                     _j({'pins': 1, 'shear_planes': 2, 'pin_d_mm': 6, 'seat_thickness_mm': 5, 'hole_pitch_mm': 75}), 'steel_carbon', 'al_6061', True, 2.0,
                                     'hold load: the arm stuck and pushing along the bench, row openarm-own-a; turning of the carriage is borne by its wheels')), hold_load_N=115.0, is_prior=True, provenance_id='gan-2'))
# what the lock of the arm's carriage holds: 19.9 kg and an arm that sticks and pushes with all it has (115 N, row openarm-own-a), both downward
_ARM_LOCK = 'hold load = 19.9 kg x 9.80665 + 115 N of a stuck arm; the arm works only against this lock, never against the lift drive (Dustin 2026-12-31). Holes every 100 mm: by poses no drawer is lost against every 50'
SEED_MAS_LOCKS += [dict(zip(_L, (n, dn, k, 'mas-spec-arm-lift', _j(g), m, sm, sp, 2.0, _ARM_LOCK)), hold_load_N=310.2, is_prior=True, provenance_id='gan-2') for n, dn, k, g, m, sm, sp in [
    ('mas-lock-arm-lift-steel-pins', 'Two 6 mm steel pins, double shear, into a 5 mm aluminium strip with holes every 100 mm', 'mas-lock-pin-index',
     {'pins': 2, 'shear_planes': 2, 'pin_d_mm': 6, 'seat_thickness_mm': 5, 'hole_pitch_mm': 100, 'catch_stiffness_N_per_mm': 200, 'limiter_speed_mm_s': 50}, 'steel_carbon', 'al_6061', True),
    ('mas-lock-arm-lift-plywood-brake', 'Spring-applied brake, birch plywood pads on a steel disc on the lift pulley: catches at any height', 'mas-lock-spring-brake',
     {'friction_faces': 2, 'spring_force_N': 200, 'friction_radius_mm': 30, 'load_radius_mm': 6.366, 'engagement_travel_mm': 2, 'catch_stiffness_N_per_mm': 200, 'limiter_speed_mm_s': 50}, 'birch_plywood', 'steel_carbon', True),
    ('mas-lock-arm-lift-tr8x2', 'TR8x2 single-start lead screw, brass nut: the lift holds itself', 'mas-lock-self-locking-screw',
     {'lead_mm': 2, 'mean_d_mm': 7, 'flank_half_angle_deg': 15, 'major_d_mm': 8, 'minor_d_mm': 5.5, 'nut_length_mm': 10}, 'steel_carbon', 'brass_lead_free', False)]]
SEED_MAS_LOCKS.append(dict(zip(_L, ('mas-lock-arm-lift-tray-steel-pins', 'Two 6 mm steel pins, double shear, for arm and riding tray, holes every 100 mm', 'mas-lock-pin-index', 'mas-spec-arm-lift-tray',
                                     _j({'pins': 2, 'shear_planes': 2, 'pin_d_mm': 6, 'seat_thickness_mm': 5, 'hole_pitch_mm': 100, 'catch_stiffness_N_per_mm': 200, 'limiter_speed_mm_s': 50}), 'steel_carbon', 'al_6061', True, 2.0,
                                     'hold load = 23.0 kg x 9.80665 + 115 N of a stuck arm')), hold_load_N=340.6, is_prior=True, provenance_id='gan-2'))
SEED_MAS_LOCKS.append(dict(zip(_L, ('mas-lock-arm-lift-deliver-steel-pins', 'Two 6 mm steel pins, double shear, for arm, tray and sliding fork, holes every 50 mm', 'mas-lock-pin-index', 'mas-spec-arm-lift-deliver',
                                     _j({'pins': 2, 'shear_planes': 2, 'pin_d_mm': 6, 'seat_thickness_mm': 5, 'hole_pitch_mm': 50, 'catch_stiffness_N_per_mm': 200, 'limiter_speed_mm_s': 50}), 'steel_carbon', 'al_6061', True, 2.0,
                                     'hold load = 24.5 kg x 9.80665 + 115 N of a stuck arm; every 50 because a tray is set down by 50')), hold_load_N=355.3, is_prior=True, provenance_id='gan-2'))

_SQ = ('name', 'display_name', 'lift_spec_ref', 'lift_route_ref', 'lock_ref', 'limiter_ref', 'transfer_spec_ref',
       'transfer_route_ref', 'shaft_power_W', 'notes')
SEED_MAS_SEQUENCES = [dict(zip(_SQ, row), is_prior=True, provenance_id='mas-8') for row in [
    ('mas-seq-bin25', '25 kg bin: belt 2:1 + counterweight lift, pin lock, shorted stepper limiter, steel wheels',
     'mas-spec-bin-lift-25', 'mas-route-belt-counterweight', 'mas-lock-bin25-steel-pins',
     'mas-limiter-bin25-short-6to1', 'mas-spec-bin-transfer', 'mas-transfer-steel-wheels-track', 40.0,
     'mas-2a: steel wheels, since ball-carriage capacity has no open rating'),
    ('mas-seq-shelf300', '300 kg shelf unit: lever jack 30 mm, pins drop in, rolled on steel wheels on a track',
     'mas-spec-shelf-unit-lift', 'mas-route-lever-jack', 'mas-lock-shelf300-steel-pins', '',
     'mas-spec-shelf-unit-roll', 'mas-transfer-steel-wheels-track', 10.0, ''),
    ('mas-seq-shelf300-skids', '300 kg shelf unit on UHMWPE skids instead of wheels',
     'mas-spec-shelf-unit-lift', 'mas-route-lever-jack', 'mas-lock-shelf300-steel-pins', '',
     'mas-spec-shelf-unit-roll', 'mas-transfer-uhmwpe-skids', 10.0, 'example: sliding needs far more power'),
    ('mas-seq-arm-gantry', 'Arm before a bench: belt 2:1 + counterweight, pin lock every 100 mm, shorted stepper limiter, steel wheels', 'mas-spec-arm-lift', 'mas-route-belt-counterweight',
     'mas-lock-arm-lift-steel-pins', 'mas-limiter-arm-lift-short-6to1', 'mas-spec-arm-gantry-along', 'mas-transfer-steel-wheels-track', 40.0,
     'Dustin 2026-12-31: gantry and arm never move at the same time; the arm works after step 3 or 4, each time on the lock'),
    ('mas-seq-arm-gantry-tray', 'Arm and riding tray before a bench: belt 2:1 + counterweight, pin lock, shorted stepper limiter, steel wheels', 'mas-spec-arm-lift-tray', 'mas-route-belt-counterweight',
     'mas-lock-arm-lift-tray-steel-pins', 'mas-limiter-arm-lift-tray-short-6to1', 'mas-spec-arm-gantry-along-tray', 'mas-transfer-steel-wheels-track', 40.0,
     'as mas-seq-arm-gantry with up to 3 kg of parts riding along; the gantry alone sets a full tray down and takes an empty one'),
    ('mas-seq-arm-gantry-deliver', 'Arm, tray and sliding fork: belt 2:1 + counterweight, pin lock, shorted stepper limiter, steel wheels', 'mas-spec-arm-lift-deliver', 'mas-route-belt-counterweight',
     'mas-lock-arm-lift-deliver-steel-pins', 'mas-limiter-arm-lift-deliver-short-6to1', 'mas-spec-arm-gantry-along-deliver', 'mas-transfer-steel-wheels-track', 40.0,
     'the overhead gantry that sets trays on the top; the fork slides only while the carriage is locked'),
    ('mas-seq-arm-gantry-screw', 'Arm before a bench: slow lead screw that holds itself, steel wheels', 'mas-spec-arm-lift', 'mas-route-screw-jack',
     'mas-lock-arm-lift-tr8x2', '', 'mas-spec-arm-gantry-along', 'mas-transfer-steel-wheels-track', 40.0, 'the same rule with no counterweight and no pins: fewest parts, slow, about 30 times the work'),
]]

_PLY = _j(dict(e_mpa=9844.0, g_mpa=620.0, bend_mpa=13.46, shear_mpa=3.2, kg_m3=680.0,
               basis='birch plywood 6.5 mm (6.4 measured), Handbook of Finnish Plywood tables 3-2 and 3-7 (figures cited): pull and press 9844, panel shear 620; bend: as shelving bench_frame allows its glued bars, joints counted (13.46); shear: 9.5 x 0.9 (short load) x 0.75 / 2; '
                     'weight ASSUMED. Walls glued of two sheets with staggered joints (a sheet is 590 long on our laser): ONE counts'))
_ARM_WORK = _j(dict(pull_n=55.0, stuck_n=115.0, swing_nm=28.0, reach_mm=648.0, lifted_kg=19.9, counterweight_kg=19.35, basis='pull: what the arm can pull steadily by poses (maker_kits.custom.arm_poses, 2026-12-31); stuck: row openarm-own-a at full reach; swing: gravity on joint 1 stretched out; lift: mas-spec-arm-lift, mas-route-belt-counterweight'))


def _side(outer, counts=1):
    return _j(dict(outer_mm=outer, wall_mm=6.4 * counts, made_wall_mm=6.4 * (counts + 1)))


#: give 3 mm: CHOSEN for fetching trays, half of the 6 mm the poses were told apart by; assembly asks 1 mm (KitStorageKnobs arm_place_mm)
SEED_MAS_GANTRY_FRAMES = [dict(name=n, display_name=dn, layout=lay, lift_spec_ref='mas-spec-arm-lift', lock_ref='mas-lock-arm-lift-steel-pins', column_json=_side(c, b[1] if isinstance(b, tuple) else 1), beam_json=_side(*b[:2]) if isinstance(b, tuple) else _side(b) if b else '{}',
                               post_json=_side(b[2]) if isinstance(b, tuple) else _side(b) if b else '{}',
                               geometry_json=_j(g), material_json=_PLY, loads_json=_ARM_WORK, give_mm=1.0 if n.endswith('-assembly') else 3.0, is_prior=True, provenance_id='gan-2', notes=nt) for n, dn, lay, c, b, g, nt in [
    ('mas-gantry-arm-hung', 'Arm gantry hung from a beam over the front of the bench, posts 2.4 m apart', 'hung', 200.0, 200.0,
     dict(shoulder_low_mm=800, shoulder_high_mm=1300, beam_z_mm=1550, posts_apart_mm=2400, hand_below_mm=500, wheels_along_mm=300, block_along_mm=150, block_across_mm=130), 'floor before the bench stays clear; beam centre 1550: shoulder 1300, half a carriage 100, half a beam 100, 50 of air; the lowest drawer is pulled some 500 below the shoulder'),
    ('mas-gantry-arm-hung-held', 'Arm gantry hung: deeper beam, slimmer posts held by the bench\'s frame', 'hung', 200.0, (240.0, 1, 140.0),
     dict(shoulder_low_mm=800, shoulder_high_mm=1300, beam_z_mm=1570, posts_apart_mm=2400, hand_below_mm=500, wheels_along_mm=300, posts_held_mm=876, block_along_mm=150, block_across_mm=130),
     'the beam\'s twist was most of the give; lighter and stiffer than mas-gantry-arm-hung. What the bench\'s frame must bear for it is NOT judged yet; posts stand 350 before the bench, so arms reach back to it'),
    ('mas-gantry-arm-hung-assembly', 'Arm gantry hung, stiff enough to assemble from (1 mm)', 'hung', 240.0, (280.0, 2, 200.0),
     dict(shoulder_low_mm=800, shoulder_high_mm=1300, beam_z_mm=1590, posts_apart_mm=2400, hand_below_mm=500, wheels_along_mm=300, posts_held_mm=876, block_along_mm=150, block_across_mm=130),
     'column and beam walls of three sheets, two count; give 1 mm as KitStorageKnobs arm_place_mm; the arm\'s own give comes on top'),
    ('mas-gantry-arm-standing', 'Arm gantry standing on floor rails before the bench', 'standing', 200.0, 0.0,
     dict(shoulder_low_mm=800, shoulder_high_mm=1300, block_along_mm=150, block_across_mm=130), 'its foot is taken as fixed: wheels and hold-down not worked out; rails on the floor where people walk')]]
SEED_MAS_GANTRY_FRAMES.append(dict(next(f for f in SEED_MAS_GANTRY_FRAMES if f['name'] == 'mas-gantry-arm-hung-held'), name='mas-gantry-arm-overhead', display_name='Overhead gantry: high enough to set trays on the top', lift_spec_ref='mas-spec-arm-lift-deliver',
                                   lock_ref='mas-lock-arm-lift-deliver-steel-pins', column_json=_side(220.0), beam_json=_side(260.0), post_json=_side(160.0),
                                   geometry_json=_j(dict(shoulder_low_mm=800, shoulder_high_mm=1500, beam_z_mm=1780, posts_apart_mm=2400, hand_below_mm=500, wheels_along_mm=300, posts_held_mm=876, block_along_mm=150, block_across_mm=130)),
                                   loads_json=_j(dict(json.loads(_ARM_WORK), swing_nm=47.9, lifted_kg=24.5, counterweight_kg=23.0, basis='as the arm alone, and 5.7 kg of tray, fork, slide and parts at 356 mm: 19.9 N m, taken to swing with the arm although it only hangs there; lift: mas-spec-arm-lift-deliver')),
                                   notes='beam from 1650 up: shoulder 1500 to set a tray on a top of 900, and the arm at its highest work place (1300) needs 1600 free. For ONE bench: over two the posts stand further apart and this must be worked out again'))
# the same boxes with the riding tray on the lift
SEED_MAS_GANTRY_FRAMES += [dict(f, name=f['name'] + '-tray', display_name=f['display_name'] + ', with a riding tray', lift_spec_ref='mas-spec-arm-lift-tray', lock_ref='mas-lock-arm-lift-tray-steel-pins',
                                loads_json=_j(dict(json.loads(_ARM_WORK), swing_nm=42.7, lifted_kg=23.0, counterweight_kg=21.5, basis='as the arm alone, and 4.2 kg of tray, fork and parts at 356 mm: 14.7 N m, taken to swing with the arm although it only hangs there (too much rather than too little); lift: mas-spec-arm-lift-tray')),
                                notes='the same boxes as %s, asked to bear the tray too' % f['name']) for f in SEED_MAS_GANTRY_FRAMES if f['name'] in ('mas-gantry-arm-hung-held', 'mas-gantry-arm-hung-assembly')]

_A = [
    ('mas-gantry-frame', 'gantry_frame:gantry_frame', {"frame": "MechGantryFrame name, e.g. mas-gantry-arm-hung", "sizes": "box sizes to try for the lightest that holds, mm, e.g. 120,160,200 ('' = only the row as it is)"},
     'An arm\'s gantry, locked, with the arm working: how far the hand gives way when it pulls a drawer or swings its weight, whether column, beam and posts bear a stuck arm, the load on a guide block; writes status and result_json on the row.'),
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
    ('mas-coupling-seat', 'coupling_seat:coupling_seat',
     {"ball_circle_mm": "circle the three balls sit on", "ball_d_mm": "ball diameter",
      "groove_half_angle_deg": "half angle of the V-grooves (45 = a 90 degree groove)",
      "preload_n": "what the lock presses the seat shut with; blank = answer only the preload needed",
      "carried_json": "[{what, mass_kg, com_m [x, y, z]}] in the coupling's frame, z from the arm side to the tool",
      "extra_loads_json": "[{what, force_n [x, y, z], at_m, moment_nm}]: a driver's reaction, a wire's pull",
      "acceleration_g": "how many g the carried masses are taken at: 1 standing still, more for a move",
      "directions": "steps over the half circle the load direction is swept in, e.g. 12",
      "groove_pin_d_mm": "each groove is two round pins of this diameter (blank: flat flanks)",
      "ball_material": "material of the balls (an option row or a core material)",
      "ball_condition": "the condition they are in, e.g. quenched-tempered-175C; blank = as the material row states",
      "groove_material": "material of the grooves or pins", "groove_condition": "the condition they are in",
      "yield_onset_factor": "peak contact pressure at first yield over yield strength: 1.60 for a point contact "
                            "(Johnson, Contact Mechanics, 1985; as eq-mech-hertz-point-capacity)"},
     'A three-ball, three-groove tool seat under what it carries, in every direction the arm may hold it: the six '
     'contact forces, the least preload that keeps every contact shut (what the lock must give), and the contact '
     'pressure at the heaviest contact, each body against its own limit: the highest pressure at which no dent was '
     'measured where its material states one, else first yield. Frictionless; what is not stated stays unknown.'),
    ('mas-coupling-seat-materials', 'coupling_seat:seat_materials',
     {"pairs": "JSON [[ball material, its condition, pin material, its condition], ...]; blank = every hard body of "
               "mech_fasteners with itself",
      "ball_d_mm": "ball diameters, a list", "groove_pin_d_mm": "pin diameters, a list",
      "least_margin": "margin wanted at the contact (default 1: no dent)",
      "ball_circle_mm": "as mas-coupling-seat", "groove_half_angle_deg": "as mas-coupling-seat",
      "preload_n": "as mas-coupling-seat", "carried_json": "as mas-coupling-seat",
      "extra_loads_json": "as mas-coupling-seat", "acceleration_g": "as mas-coupling-seat",
      "directions": "as mas-coupling-seat", "yield_onset_factor": "as mas-coupling-seat"},
     'One tool seat in several materials and ball and pin sizes: the contact pressure and the margin of each, and which '
     'keep the margin wanted. A body with no stated limit is unknown, not passed.'),
    ('mas-coupling-ramp-lock', 'coupling_seat:coupling_ramp_lock',
     {"lock_torque_nm": "torque the lock's actuator turns the wedge plate with",
      "ramp_radius_mm": "radius the pin meets the ramp at", "ramp_angle_deg": "the ramp's helix angle",
      "friction": "coefficient of the ramp pair, stated from a material row or a test",
      "preload_needed_n": "what the seat needs (mas-coupling-seat), optional"},
     'A twist lock (wedge plate): the force it presses a seat shut with from its torque, whether it stays shut with '
     'the torque taken away (ramp angle under the friction angle), the torque to open it, and its margin over the '
     'preload a seat needs.'),
    ('mas-limiter-check', 'limiter_check:limiter_check', {"limiter": "MechSpeedLimiter name"},
     'Check a passive speed limiter (shorted motor windings or an eddy disc) against the fall it must slow: '
     'runaway margin, terminal speed against the target, catch energy at that speed; writes status and result_json '
     'on the limiter row.'),
    ('mas-transfer-plan', 'transfer_plan:transfer_plan', {"spec": "horizontal MechMotionSpec name",
                                                           "shaft_power_W": "continuous shaft power, W"},
     'Check every sideways transfer route (wheels on track, ball carriages, casters, skids) against a horizontal '
     'spec: rolling or sliding resistance from open rows, move force, time and power; writes ranked MechRouteFit '
     'rows.'),
    ('mas-sequence-check', 'transfer_plan:sequence_check', {"sequence": "MechLiftSequence name"},
     'Check lift, lock, speed limiter and sideways transfer as one sequence on one shaft power: runs each part\'s '
     'analysis, enforces lock-before-transfer (D-mas-17), writes the steps with times and the worst status.'),
    ('mas-drive-size', 'drive_size:drive_size', {"spec": "MechMotionSpec name", "route": "MechLiftRoute name",
                                                  "motors": "comma list of MotorCatalogEntry or MotorModelEntry names "
                                                            "('' = all catalogue motors with a pull-out curve)",
                                                  "include_models": "'yes' adds every MotorModelEntry (model "
                                                                    "cards, never better than unknown)", "max_ganged": "most motors on one "
                                                  "shaft (4)", "units": "lift unit counts to try, e.g. 1,2,4",
                                                  "top": "options to write (10)"},
     'Size the drive for one lift route: every catalogue motor x motors ganged x distributed units x gear ratio, '
     'from the pull-out curve, with the shorted-winding limiter through the same ratio (D-mas-19); writes ranked '
     'MechDriveOption rows.'),
    ('mas-lift-capability', 'lift_capability:lift_capability',
     {"route": "MechLiftRoute name", "motor": "MotorCatalogEntry or MotorModelEntry name (its torque-speed curve)",
      "points_json": "instead of motor: [{rpm, torque_nm, basis}] for the whole shaft", "ganged": "motors on one "
      "shaft (1)", "derate": "gang derate (0.9 when ganged > 1)", "ratios": "belt reducer ratios to try, e.g. "
      "1,2,3,5", "sf": "safety factor on the lifted mass (2)", "incline_deg": "90 = straight up",
      "accel_m_s2": "acceleration to keep in hand (0)", "travel_mm": "lift height, for the screw's free length (500)",
      "lead_mm": "override the route's screw lead", "pitch_radius_mm": "override the route's pulley pitch radius"},
     'What one drive can lift on one route: per torque point and belt reducer ratio, the lift force, the mass at '
     'the safety factor, the lift speed and power; screw whirl and tension members checked, unknowns kept. The '
     'forward question to mas-drive-size.'),
    ('mas-scale-study', 'drive_size:scale_study', {"study": "MechScaleStudy name"},
     'Sweep one lift scenario over several masses: per mass and route, the fewest-motor drive that meets the duty '
     'and the fastest; writes result_json on the study row.'),
    ('mas-member-check', 'member_check:member_check', {"spec": "MechMotionSpec name", "route": "MechLiftRoute name",
                                                       "units": "lift units sharing the load (1)"},
     'Tension members of a lift route (belt, rope, counterweight cord): working tension per strand against our own '
     'measured break and one-week creep tests (D-mas-20); unknown members get a planned MechTensionTest row with '
     'the targets to test.'),
    ('mas-route-plan', 'route_plan:route_plan', {"spec": "MechMotionSpec name", "shaft_power_W": "continuous shaft "
                                                 "power the drive can deliver, W"},
     'Check every lift route (lift, hold, lower, limiter, catch) against a spec at a shaft power: efficiency, work '
     'and time up and down against the duty, the power the duty needs, holding with no power, the limiter damping '
     'and catch energy; writes MechRouteFit rows and ranks the suited routes.'),
]

SEED_MAS_STUDIES = [dict(name='mas-study-bin-5-100', display_name='Bin lift 400 mm at 6/min, 5 to 100 kg',
                         base_spec_ref='mas-spec-bin-lift-25', masses_kg_json=_j([5, 25, 50, 75, 100]),
                         routes_json=_j([]), motors_json=_j([]), max_ganged=4, units_json=_j([1, 2, 4]),
                         is_prior=True, provenance_id='mas-11',
                         notes='Dustin 2026-12-12: solve 5, 50, 75, 100 kg as well; several light motors and force '
                               'amplifiers in parallel are allowed (D-mas-19)')]

_COMPUTED = {'name', 'status', 'result_json', 'derived_json', 'steps_json', '_converge'}


def _code_owned(rows):
    """Seeded example rows are code-owned: their INPUT fields converge on old DBs (boot seeding is add-only), their
    computed fields (status, results) never do."""
    for r in rows:
        r.setdefault('_converge', tuple(k for k in r if k not in _COMPUTED))
    return rows


for _rows in (SEED_MAS_SPECS, SEED_MAS_CONCEPTS, SEED_MAS_LOCKS, SEED_MAS_LIMITERS, SEED_MAS_SEQUENCES,
              SEED_MAS_STUDIES):
    _code_owned(_rows)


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
    from mech_axis_specs.mech_axis_specs_basis import (MechAxisConcept, MechGantryFrame, MechLiftRoute, MechLiftSequence,
                                                       MechLockDesign, MechLockKind, MechMotionSpec,
                                                       MechRollingPair, MechScaleStudy, MechSpeedLimiter,
                                                       MechTensionTest, MechTransferRoute)
    from mech_axis_specs.mech_axis_specs_page import SEED_MAS_PAGE_DISPLAYS
    return [('EquationDefinition', EquationDefinition, SEED_AXIS_EQUATION_ROWS),
            ('MechMotionSpec', MechMotionSpec, SEED_MAS_SPECS),
            ('MechAxisConcept', MechAxisConcept, SEED_MAS_CONCEPTS),
            ('MechLockKind', MechLockKind, SEED_MAS_LOCK_KINDS),
            ('MechLockDesign', MechLockDesign, SEED_MAS_LOCKS),
            ('MechLiftRoute', MechLiftRoute, SEED_MAS_ROUTES),
            ('MechSpeedLimiter', MechSpeedLimiter, SEED_MAS_LIMITERS),
            ('MechRollingPair', MechRollingPair, SEED_MAS_ROLLING),
            ('MechTransferRoute', MechTransferRoute, SEED_MAS_TRANSFERS),
            ('MechLiftSequence', MechLiftSequence, SEED_MAS_SEQUENCES),
            ('MechScaleStudy', MechScaleStudy, SEED_MAS_STUDIES),
            ('MechTensionTest', MechTensionTest, []),
            ('MechGantryFrame', MechGantryFrame, SEED_MAS_GANTRY_FRAMES),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MAS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MAS_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_MAS_PAGE_DISPLAYS)]


MECH_AXIS_SPECS_SEED_PAIRS = _pairs()
