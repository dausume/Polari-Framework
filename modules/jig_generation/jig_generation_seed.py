"""
@module jig_generation.jig_generation_seed

Seed rows of the jig_generation module (arc jgn, jgn-1). Design: suite AI-Notes/plans/MODULAR_SHEET_JOINING_SURVEY.md
§4b. Rulings: D-plw-12 (hand + machine route per jig), D-plw-14 (own jigs on the existing math-defined generators),
D-msj-6 (module split), D-msj-7 (open seam / clinch tooling), D-msr-4 (thread-making tooling).

Migration (keep-old-code rule), step 1 of 4: the existing strategies and knob dicts of mech.custom.assembly_jigs are
seeded FROM the code (REGISTRY + JIG / FENCE / PIN / SADDLE / PEG), so the rows equal the code by construction; the
selftest proves the design hashes made from the rows equal the code's. assembly_jigs.py is not changed yet. Next steps:
(2) assembly_jigs reads the rows with its in-code values as fallback, (3) prove identical hashes on the shelf
assembly video build, (4) only then move the code here.
"""
import json

from polariNoCode import graph_builder as gb

from jig_generation.custom.arm_tools import ARM_TOOL, TRAY_TIPS, VERSION as ARM_TOOL_VERSION
from jig_generation.custom.fold_cover import FOLD_COVER, VERSION as FOLD_COVER_VERSION
from jig_generation.custom.hand_drive import HAND_DRIVE, VERSION as HAND_DRIVE_VERSION
from jig_generation.custom.hand_fingers import HAND_FINGER, VERSION as HAND_FINGER_VERSION
from jig_generation.custom.kit_dock import KIT, VERSION as KIT_VERSION
from jig_generation.custom.nut_loader import LOADER, VERSION as LOADER_VERSION
from jig_generation.custom.slab_mould import SLAB, VERSION as SLAB_VERSION
from jig_generation.custom.fasten_station import STATION, VERSION as STATION_VERSION
from jig_generation.objects.jig._shared import PROV

CHECKED = '2026-12-10'


def _j(x):
    return json.dumps(x)


SEED_JIG_FAMILIES = [
    dict(name='jig-family:' + n, display_name=d, stage=st, purpose=p, default_material=m, consumer_module=cm,
         is_prior=True, provenance_id=PROV, notes='')
    for n, d, st, p, m, cm in (
        ('nut-load', 'Load slide-in nuts', 'load', 'locate slide-in T-nuts at their stations before the member goes '
         'in (nut jig rule, 2026-11-29)', 'pla', 'mech'),
        ('nut-fasten', 'Hold nuts while fastening', 'fasten', 'hold each nut on its screw axis until its screw '
         'engages', 'pla', 'mech'),
        ('fold', 'Fold a sheet line', 'fold', 'clamp the fixed side and turn the flange about the fold line to its '
         'angle, by hand or by machine (D-plw-12)', 'birch_plywood', 'material_origami'),
        ('seam-close', 'Close a seam', 'join', 'form and close Pittsburgh / grooved seams (D-msj-7)', '', 'material_origami'),
        ('clinch', 'Clinch', 'join', 'press a round clinch with punch and die (D-msj-7)', '', 'material_origami'),
        ('tab-locate', 'Locate tabs', 'join', 'hold tab-and-slot units in register while they are locked', '',
         'material_origami'),
        ('merge-compression', 'Press a merge stack', 'merge', 'press self-registered sheets while they bond '
         '(D-plw-14: the tabs locate, the jig only presses)', '', 'material_origami'),
        ('unit-placement', 'Place a unit', 'place', 'register a folded unit on its neighbour or a grid datum (D-msj-4)',
         '', 'material_origami'),
        ('thread-making', 'Make or fit a thread', 'thread', 'thread cutting, whirling and own-nut assembly (D-msr-4)',
         '', 'mech_screw'),
        ('screw-station', 'Stand at each screw', 'fasten', 'one socket at every screw that takes a hand bush, a robot dock or a pin inserter '
         '(Dustin 2026-12-30: hand jigs and robot docks as alike as possible, the dock an add-on)', 'pla', 'mech_fasteners'),
        ('work-support', 'Work supports', 'support', 'benches, sawhorses and stands that hold jigs and parts during '
         'assembly and folding; every jig declares how it mounts to one (Dustin 2026-12-10)', '', 'jig_generation'))]


# ---- step 1: the existing strategies, seeded from the code ---------------------------------------------------------
def _registry_rows():
    from mech.custom import assembly_jigs as aj
    built = {'jig_bodies': 'mech.custom.assembly_jigs:jig_bodies', 'pin_bodies': 'mech.custom.assembly_jigs:pin_bodies'}
    knob = {'beam-jig-go-no-go': 'knobs:JIG@' + aj.VERSION, 'through-hole-pin': 'knobs:PIN@' + aj.VERSION,
            'beam-saddle-pin-plate': 'knobs:SADDLE@' + aj.VERSION, 'snap-fit-clamp': 'knobs:SADDLE@' + aj.VERSION}
    rows = []
    for i, r in enumerate(aj.REGISTRY):
        gen = r.get('generator') or ''
        status = ('no-jig' if r['id'] == 'friction' else 'built' if gen in built else 'designed' if gen else 'not-built')
        rows.append(dict(
            name='jig:' + r['id'], strategy_id=r['id'],
            family_ref='jig-family:nut-load' if r['stage'] == 'load' else 'jig-family:nut-fasten', order=i,
            stage=r['stage'], what=r['what'], datums=r['datums'], applies=r['applies'], proof_json=_j(r['proof']),
            physics_json=_j(r['physics']), generator=built.get(gen, gen), build_status=status,
            default_enabled=not r['id'] == 'snap-fit-clamp' or bool(aj.JIG_CLAMPS),
            flex_contract_json=_j(r.get('flex_contract', {})), knob_set_ref=knob.get(r['id'], ''),
            hand_route='by hand on the bench (the assembly steps)' if status != 'not-built' else '',
            machine_route='', basis='own design (mech assembly jigs, 2026-11-29 nut jig rule)',
            registry_json=_j(r), is_prior=True, provenance_id=PROV,
            notes='seeded from mech.custom.assembly_jigs.REGISTRY (%s)' % aj.VERSION))
    return rows


def _knob_rows():
    from mech.custom import assembly_jigs as aj
    return [dict(name='knobs:%s@%s' % (n, aj.VERSION), set_name=n, version=aj.VERSION, knobs_json=_j(getattr(aj, n)),
                 basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True, provenance_id=PROV,
                 notes='seeded from mech.custom.assembly_jigs.%s' % n)
            for n in ('JIG', 'FENCE', 'PIN', 'SADDLE', 'PEG')]


#: the fold-clamp-leaf knobs (own design, D-plw-14). Every value is a stated knob; the jig's own stiffness is NOT
#: checked yet (a named gap), so the material is a knob too.
#: jgn-fold-2 (Dustin 2026-12-10: "the jig should be built in a way to be able to be clamped to a table or to a
#: stand"): the base plate runs past the leaf at both ends as clamp lands (outside the leaf's swing), each with a bolt
#: hole for a stand. mount_lands = clamps per end x 2 ends.
FOLD_LEAF = dict(base_t_mm=12.0, base_w_mm=80.0, clamp_w_mm=40.0, clamp_h_mm=12.0, nose_r_min_mm=0.5, leaf_t_mm=12.0,
                 leaf_w_mm=60.0, end_margin_mm=15.0, lever_w_mm=30.0, flange_clear_mm=5.0, material='birch_plywood',
                 hinge='two bolts on the fold axis through end cheeks (bought)',
                 land_len_mm=60.0, clamps_per_end=1, bolt_hole_d_mm=8.5)
FOLD_LEAF_VERSION = 'jgn-fold-2'
#: work supports (jgn-sup-1): stated knobs, no sourced values. Sizes grow to carry the jig (top = footprint + margins).
SUPPORT = dict(top_height_mm=800.0, top_t_mm=18.0, leg_mm=45.0, foot_t_mm=18.0, foot_reach_mm=150.0,
               top_margin_mm=20.0, min_top_mm=300.0, beam_w_mm=45.0, beam_h_mm=90.0, roller_d_mm=50.0,
               roller_foot_mm=500.0, material='birch_plywood')
SUPPORT_VERSION = 'jgn-sup-1'
#: fold-jig stiffness limits (jgn-fold-stiff-1): stated, not sourced. Kept apart from FOLD-LEAF so the design hash of
#: a given geometry does not change when a limit is edited.
FOLD_STIFFNESS = dict(clamp_defl_max_mm=0.1, angle_var_max_deg=1.0)
FOLD_STIFFNESS_VERSION = 'jgn-fold-stiff-1'
#: screw-thread tooling (D-msr-4): stated knobs, no sourced values.
THREAD_GAUGE = dict(plate_t_mm=1.5, plate_w_mm=20.0, min_len_mm=60.0, end_mm=5.0, min_teeth=6, notch_depth_mm=6.0,
                    notch_from_end_mm=15.0, min_feature_mm=0.3, material='steel-dc01',
                    made_by='laser or waterjet cut, or hand-filed to a printed template')
THREAD_GAUGE_VERSION = 'jgn-thr-1'
ARBOR = dict(clearance_mm=0.1, wall_mm=2.0, min_wall_mm=1.2, margin_mm=10.0, stop_over_root_mm=8.0, stop_len_mm=5.0,
             min_bore_mm=3.0, material='petg', made_by='printed or turned')
ARBOR_VERSION = 'jgn-arb-1'
#: assembly clip for the own spring split nut (D-msr-4): stated knobs, no sourced values.
NUT_CLIP = dict(material='petg', clip_w_mm=12.0, jaw_t_mm=4.0, jaw_t_max_mm=12.0, jaw_t_step_mm=0.5, spine_t_mm=6.0, spine_gap_mm=1.0, fit_clearance_mm=0.2,
                slot_clearance_mm=0.5, hand_force_max_N=200.0, opening_share=0.5)
NUT_CLIP_VERSION = 'jgn-nutclip-1'
#: whirling ring after US4278374 (expired): stated knobs. speed_ratio 50 is the patent's example; cut_speed_m_min is
#: a stated knob (no machinability rows are held).
WHIRL = dict(depth_per_plane_mm=0.25, eccentricity_mm=6.0, bit_mm=6.0, bore_clearance_mm=1.0, wall_mm=14.0,
             ring_margin_mm=8.0, overhang_max_ratio=1.5, engaged_max=0.5, cut_speed_m_min=60.0, speed_ratio=50.0,
             ring_rpm_max=3000.0, ring_material='steel-s235')
WHIRL_VERSION = 'jgn-whirl-1'
#: Pittsburgh roll pass set (jgn-seamroll-1): pass order + the angles US2436383 states (pass 1 offset 45, pass 3 90 with
#: the V at 150, pass 4 under 135 = 45 deg to the flat, pass 5 all flat); pass-2 offset 67.5 (inside Dettman's
#: 45-90 range) and the V in passes 1-2 are stated knobs. roll gap t + 0.1 and 100 mm pitch after Yang 2023 (CC BY).
SEAM_ROLL = dict(pocket_w_mm=6.35, roll_dia_mm=70.0, roll_w_mm=30.0, roll_gap_over_t_mm=0.1, stand_pitch_mm=100.0,
                 nose_radius_t=1.0, hem_radius_t=0.5, gear_ratio=4.0, crank_m=0.2, shaft_dia_mm=16.0,
                 shaft_material='carbon-steel', roll_material='carbon-steel', plate_material='steel-s235',
                 plate_t_mm=10.0, plate_end_mm=40.0,
                 passes=[dict(offset=45.0, flat=0.0, vee=60.0, under=0.0),
                         dict(offset=67.5, flat=67.5, vee=105.0, under=0.0),
                         dict(offset=90.0, flat=90.0, vee=150.0, under=0.0),
                         dict(offset=90.0, flat=90.0, vee=150.0, under=135.0),
                         dict(offset=90.0, flat=90.0, vee=180.0, under=180.0)])
SEAM_ROLL_VERSION = 'jgn-seamroll-1'
#: merge-compression caul press (jgn-merge-1): stated knobs, no sourced values. Limits (deflection, weights) are stated
#: too: the pressure non-uniformity a bond tolerates and a person's safe lift are not held.
MERGE_PRESS = dict(caul_w_mm=40.0, caul_h_mm=40.0, caul_pitch_max_mm=150.0, caul_overhang_mm=40.0, rod_inset_mm=20.0,
                   rod_hole_clear_mm=1.0, rod_stickout_mm=30.0, platen_t_mm=18.0, caul_material='steel-s235',
                   platen_material='birch_plywood', rod_thread='M8', rod_class='8.8', rod_material='carbon-steel',
                   caul_defl_max_mm=0.2, platen_defl_max_mm=0.1, weights_max_kg=100.0)
MERGE_PRESS_VERSION = 'jgn-merge-1'
#: tab locator (jgn-tab-1): stated knobs, no sourced values (the tool's size and lever are not held).
TAB_LOCATOR = dict(base_t_mm=12.0, base_depth_mm=150.0, base_margin_mm=30.0, fence_t_mm=18.0, fence_h_mm=120.0,
                   riser_w_mm=40.0, window_relief_mm=3.0, tool_clear_mm=40.0, tab_width_default_mm=10.0,
                   tab_bend_over_mm=6.0, tab_pitch_max_mm=100.0, tool_lever_m=0.15, clamp_height_mm=80.0,
                   material='birch_plywood')
TAB_LOCATOR_VERSION = 'jgn-tab-1'
#: clinch C-frame (jgn-clinch-1): stated knobs, no sourced values (bought punch / die sizes and the alignment the
#: tooling tolerates are not held).
CLINCH_CFRAME = dict(screw_thread='M16', screw_pitch_mm=2.0, screw_class='8.8', screw_material='carbon-steel',
                     frame_material='steel-s235', plate_t_mm=25.0, h_min_mm=30.0, h_max_mm=300.0, h_step_mm=5.0,
                     gap_mm=60.0, stroke_mm=10.0, punch_h_mm=20.0, die_h_mm=15.0, load_clear_mm=5.0,
                     tip_bearing_dia_mm=10.0, boss_mm=30.0, die_seat_dia_mm=20.0, die_seat_depth_mm=10.0,
                     opening_max_mm=0.1, lever_m=0.3, corner_r_mm=25.0, fatigue_detail='A', corner_fatigue_detail='C',
                    lubrication='machine-oil')
CLINCH_CFRAME_VERSION = 'jgn-clinch-1'
#: clinch toggle press (jgn-toggle-1): the C-frame knobs plus the toggle; stated knobs, no sourced values (link, pin
#: and lever sizes are design choices; the punch shank and tooling heights are bought-tooling sizes not held).
TOGGLE_PRESS = dict(variant='screw-toggle', frame_material='steel-s235', plate_t_mm=25.0, h_min_mm=30.0,
                    h_max_mm=300.0, h_step_mm=5.0, opening_max_mm=0.1, punch_h_mm=20.0, die_h_mm=15.0,
                    die_seat_dia_mm=20.0, die_seat_depth_mm=10.0, load_clear_mm=5.0, boss_mm=30.0, ram_h_mm=40.0,
                    ram_w_mm=100.0, punch_shank_dia_mm=10.0, link_material='carbon-steel', pin_material='carbon-steel',
                    pin_dia_mm=16.0, link_w_mm=40.0, link_t_mm=10.0, plates_per_link=2, link_l_mm=80.0,
                    open_angle_deg=30.0, toggle_half_spacing_mm=25.0, screw_thread='M16', screw_pitch_mm=2.0,
                    screw_class='8.8', screw_material='carbon-steel', collar_dia_mm=24.0, tommy_bar_m=0.3,
                    crank_r_mm=40.0, conrod_l_mm=120.0, hand_lever_m=0.6, lever_sweep_deg=150.0,
                    corner_r_mm=25.0, fatigue_detail='A', corner_fatigue_detail='C',
                    lubrication='machine-oil')
TOGGLE_PRESS_VERSION = 'jgn-toggle-1'
#: unit-placement datum (jgn-place-1): stated knobs, no sourced values (the drilling machine's accuracy, the pin fit and
#: the shop's temperature swing are not held).
UNIT_PLACEMENT = dict(datum_material='birch-plywood', plate_t_mm=18.0, margin_mm=30.0, hole_position_tol_mm=0.1,
                      pin_dia_mm=6.0, pin_clearance_mm=0.02, pin_length_mm=20.0, slot_length_mm=12.0,
                      slot_offset_mm=40.0, delta_T_K=20.0, plate_ply_species='birch-yellow',
                      cross_ply_fraction=0.5, delta_MC_pct=4.0)
UNIT_PLACEMENT_VERSION = 'jgn-place-1'
SEED_OWN_KNOB_SETS = [
    dict(name='knobs:FOLD-LEAF@' + FOLD_LEAF_VERSION, set_name='FOLD-LEAF', version=FOLD_LEAF_VERSION,
         knobs_json=_j(FOLD_LEAF), basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='own design, D-plw-14'),
    dict(name='knobs:SUPPORT@' + SUPPORT_VERSION, set_name='SUPPORT', version=SUPPORT_VERSION, knobs_json=_j(SUPPORT),
         basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True, provenance_id=PROV,
         notes='work supports: assembly stand, sawhorse pair, roller stand (Dustin 2026-12-10)'),
    dict(name='knobs:FOLD-STIFFNESS@' + FOLD_STIFFNESS_VERSION, set_name='FOLD-STIFFNESS', version=FOLD_STIFFNESS_VERSION,
         knobs_json=_j(FOLD_STIFFNESS), basis='knob (stated limits; no sourced value)', supersedes_ref='',
         is_prior=True, provenance_id=PROV, notes='clamp-bar sag and leaf angle variation limits for the fold jig'),
    dict(name='knobs:THREAD-GAUGE@' + THREAD_GAUGE_VERSION, set_name='THREAD-GAUGE', version=THREAD_GAUGE_VERSION,
         knobs_json=_j(THREAD_GAUGE), basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='centre gauge + pitch comb for single-point threading (D-msr-4)'),
    dict(name='knobs:MERGE-PRESS@' + MERGE_PRESS_VERSION, set_name='MERGE-PRESS', version=MERGE_PRESS_VERSION,
         knobs_json=_j(MERGE_PRESS), basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='merge-compression caul press (D-plw-14); the pressure comes from the bond recipe'),
    dict(name='knobs:UNIT-PLACEMENT@' + UNIT_PLACEMENT_VERSION, set_name='UNIT-PLACEMENT',
         version=UNIT_PLACEMENT_VERSION, knobs_json=_j(UNIT_PLACEMENT), basis='knob (stated; no sourced value)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='pin-and-slot grid datum plate (D-msj-4)'),
    dict(name='knobs:CLINCH-CFRAME@' + CLINCH_CFRAME_VERSION, set_name='CLINCH-CFRAME', version=CLINCH_CFRAME_VERSION,
         knobs_json=_j(CLINCH_CFRAME), basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='screw-driven C-frame for round clinching'),
    dict(name='knobs:TOGGLE-PRESS@' + TOGGLE_PRESS_VERSION, set_name='TOGGLE-PRESS', version=TOGGLE_PRESS_VERSION,
         knobs_json=_j(TOGGLE_PRESS), basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='toggle press for round clinching: screw-toggle (US161751A) or lever-toggle '
                                   '(US3222913A hand stage), both expired'),
    dict(name='knobs:TAB-LOCATOR@' + TAB_LOCATOR_VERSION, set_name='TAB-LOCATOR', version=TAB_LOCATOR_VERSION,
         knobs_json=_j(TAB_LOCATOR), basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='tab locator for joint-tab-slot corners (90 degrees)'),
    dict(name='knobs:SEAM-ROLL@' + SEAM_ROLL_VERSION, set_name='SEAM-ROLL', version=SEAM_ROLL_VERSION,
         knobs_json=_j(SEAM_ROLL), basis='knob; pass order / angles US2436383, gap + pitch Yang 2023 (CC BY 4.0)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='Pittsburgh roll pass set (D-msj-7)'),
    dict(name='knobs:WHIRL@' + WHIRL_VERSION, set_name='WHIRL', version=WHIRL_VERSION, knobs_json=_j(WHIRL),
         basis='knob (stated); speed ratio from US4278374 example', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='whirling ring (D-msr-4)'),
    dict(name='knobs:NUT-CLIP@' + NUT_CLIP_VERSION, set_name='NUT-CLIP', version=NUT_CLIP_VERSION,
         knobs_json=_j(NUT_CLIP), basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True,
         provenance_id=PROV, notes='assembly clip for the own spring split nut (D-msr-4)'),
    dict(name='knobs:STATION@' + STATION_VERSION, set_name='STATION', version=STATION_VERSION, knobs_json=_j(STATION),
         basis='knob (stated). arm_miss_mm 3 and arm_tilt_deg 3 are isle\'s design targets, 2026-12-30, not measurements; entry_runs and turn_catch_deg are isle\'s MuJoCo runs, 2026-12-30; the reaction factor is D-mfc-1',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='screw stations: socket, bush, dock, inserter'),
    dict(name='knobs:ARM-TOOL@' + ARM_TOOL_VERSION, set_name='ARM-TOOL', version=ARM_TOOL_VERSION, knobs_json=_j(ARM_TOOL),
         basis='the jaw: openarm_description of Enactic (Apache-2.0), its pinch gripper; reach, thickness and width: isle, 2026-12-30; the rest knobs (stated)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='finger tips and driver head for an arm'),
    dict(name='knobs:TRAY-TIPS@' + ARM_TOOL_VERSION, set_name='TRAY-TIPS', version=ARM_TOOL_VERSION, knobs_json=_j(TRAY_TIPS),
         basis='width, depth and opening: the trays of kit storage (isle and econ, 2026-12-31); the round face: worked out from the swing of the maker\'s jaw; the rest knobs (stated)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='narrow finger tips for parts in trays'),
    dict(name='knobs:FOLD-COVER@' + FOLD_COVER_VERSION, set_name='FOLD-COVER', version=FOLD_COVER_VERSION, knobs_json=_j(FOLD_COVER),
         basis='radii and angles: the gap at the wrist of our plan A arm, 2027-01-02; leaves, height, thickness and the angle it is printed in: searched with jgn-fold-cover-bend; the rest knobs (stated)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='soft folding cover over a gap round a joint'),
    dict(name='knobs:HAND-DRIVE@' + HAND_DRIVE_VERSION, set_name='HAND-DRIVE', version=HAND_DRIVE_VERSION, knobs_json=_j(HAND_DRIVE),
         basis='feet, posts, pins and room: measured on OpenArm 2.0\'s hand (CERN-OHL-S-2.0); gears: our worm drive by calculation; forearm side: isle, 2027-01-02; the rest knobs (stated)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='housing, finger plate and covers of our own gripper drive'),
    dict(name='knobs:HAND-FINGER@' + HAND_FINGER_VERSION, set_name='HAND-FINGER', version=HAND_FINGER_VERSION, knobs_json=_j(HAND_FINGER),
         basis='pivot, tip and room: measured on OpenArm 2.0\'s hand (CERN-OHL-S-2.0), 2027-01-02; forces: our worm drive by calculation; friction assumed; the rest knobs (stated)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='swappable fingers of our own gripper on rg-finger-mount-1'),
    dict(name='knobs:NUT-LOADER@' + LOADER_VERSION, set_name='NUT-LOADER', version=LOADER_VERSION, knobs_json=_j(LOADER), basis='slot: isle\'s panel shelf, 2026-12-30; ribs, chute and tray: knobs (stated)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='tray, guide and stick for nuts in side slots'),
    dict(name='knobs:SLAB@' + SLAB_VERSION, set_name='SLAB', version=SLAB_VERSION, knobs_json=_j(SLAB), basis='chosen: 12 mm walls, one 6 mm cutter, sand up to 2 mm with 2.5 grains round a hole (rule of thumb), 10 C spare',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='wax moulds for cast slabs'),
    dict(name='knobs:KIT@' + KIT_VERSION, set_name='KIT', version=KIT_VERSION, knobs_json=_j(KIT), basis='bed adhesion: Spitaels et al. 2024 (CC BY 3.0); the pull on a bin: accessible use, 22.2 N; the rest knobs (stated)',
         supersedes_ref='', is_prior=True, provenance_id=PROV, notes='part release, kit dock, screw tray'),
    dict(name='knobs:ARBOR@' + ARBOR_VERSION, set_name='ARBOR', version=ARBOR_VERSION, knobs_json=_j(ARBOR),
         basis='knob (stated; no sourced value)', supersedes_ref='', is_prior=True, provenance_id=PROV,
         notes='ball-nut loading arbor (D-msr-4)')]


def _planned(sid, family, order, stage, what, datums, applies, hand, machine, basis, generator='', status='not-built',
             knob='', physics=None, proof=None):
    return dict(name='jig:' + sid, strategy_id=sid, family_ref='jig-family:' + family, order=order, stage=stage,
                what=what, datums=datums, applies=applies, proof_json=_j(proof or []), physics_json=_j(physics or {}),
                generator=generator, build_status=status, default_enabled=True, flex_contract_json='{}',
                knob_set_ref=knob, hand_route=hand, machine_route=machine, basis=basis, registry_json='{}',
                is_prior=True, provenance_id=PROV, notes='')


SEED_PLANNED_STRATEGIES = [
    _planned('fold-clamp-leaf', 'fold', 0, 'fold',
             'a base plate and clamp bar hold the fixed side flat; a hinged leaf on the fold axis turns the flange; the '
             'clamp bar nose sets the inside radius; the base runs past the leaf as clamp lands with bolt holes, so it '
             'clamps to a bench edge or bolts to a stand', 'the fold line (clamp bar nose) + the sheet edge against an end '
             'stop', 'a straight fold line whose flange fits the leaf',
             'a lever on the leaf, length from the fold line row; force = fold torque / lever (<= 200 N, D-plw-12)',
             'a motor on the hinge axis supplying the fold torque through a reducer (drive not designed; torque given)',
             'own design (D-plw-14); folding-leaf brakes are long-standing practice',
             generator='jig_generation.custom.fold_jig:fold_clamp_leaf', status='designed',
             knob='knobs:FOLD-LEAF@' + FOLD_LEAF_VERSION,
             physics=dict(dof='fixed side by clamp friction + end stop; flange by the leaf',
                          torque='fold torque from the origami plastic-hinge rows',
                          not_covered='jig stiffness / leaf deflection; springback (overbend is a fold-line field)'),
             proof=['clamp holds the fixed side (no slip): not checked', 'leaf turns to the target angle + overbend',
                    'hand force <= 200 N (origami fold check)', 'withdrawal: the folded part lifts out']),
    _planned('seam-roll-pass-set', 'seam-close', 0, 'join', 'a hand-cranked roll pass set forming the Pittsburgh '
             'pocket (D-msj-7; grooved-seam hooks not yet)', 'the sheet edge against a guide', 'Pittsburgh lock',
             'hand crank', 'motor on the crank', 'own design on US2436383 (expired) / US Navy manual (public domain)',
             generator='jig_generation.custom.seam_roll:seam_roll', status='designed',
             knob='knobs:SEAM-ROLL@' + SEAM_ROLL_VERSION),
    _planned('clinch-screw-cframe', 'clinch', 0, 'join', 'a screw-driven C-frame pressing a round-clinch punch into '
             'its die (D-msj-7)', 'the punch axis on the clinch point', 'round clinch in an allowed material / temper',
             'hand screw (force from the joining-force range)', 'motor on the screw',
             'own design on US4459735 (expired)',
             generator='jig_generation.custom.clinch_cframe:clinch_cframe', status='designed',
             knob='knobs:CLINCH-CFRAME@' + CLINCH_CFRAME_VERSION,
             physics=dict(joint='joint-round-clinch row: material / temper allowed, stack and force ranges',
                          screw='VDI 2230 R8 von Mises while driving vs the ISO 898-1 class limit; Euler K = 2',
                          torque='ISO 16047 with the swivel-tip term; hand force = T / lever <= 200 N',
                          frame='throat section F e / Z + F / A <= yield; opening by Castigliano <= the knob',
                          fatigue='peak stress vs enduranceLimitRatio x UTS; unknown when no row is held',
                          not_covered='punch / die design, thread wear, the tapped thread, welds'),
             proof=['the material and stack suit round clinching', 'the screw holds the force while driven',
                    'the hand force at the bar (or the machine torque)', 'the frame holds stress and opening',
                    'the frame survives repeated clinching (needs an endurance row)']),
    _planned('clinch-toggle-press', 'clinch', 1, 'join', 'the clinch C-frame with a toggle driving a guided ram: '
             'force multiplied near straight, so a hand can reach clinching forces (D-msj-7)',
             'the punch axis on the clinch point', 'round clinch in an allowed material / temper',
             'tommy bar on the toggle screw, or a hand lever', 'motor on the screw / actuator on the lever',
             'own design on US161751A (screw-toggle, expired 1892) and US3222913A (lever-toggle hand stage, expired '
             '1982); US4459735 (clinch, expired)',
             generator='jig_generation.custom.toggle_press:toggle_press', status='designed',
             knob='knobs:TOGGLE-PRESS@' + TOGGLE_PRESS_VERSION,
             physics=dict(joint='joint-round-clinch row (as the C-frame)',
                          toggle='virtual work: screw tension F tan(alpha) / slider-crank torque, + pin friction',
                          stroke='hand force <= 200 N with the full force from w + delta (passes), only at delta '
                                 '(needs-check: the force-stroke curve is not held), else fails',
                          links='net section <= yield, Euler K = 1; pins double shear <= 0.577 yield',
                          screw='VDI 2230 R8 while driving, ISO 16047 torque with the collar; self-locking reported',
                          frame='clinch_cframe.frame_checks (stress, opening, fatigue)',
                          not_covered='ram guide, clevis lugs, lever bending, punch / die, wear'),
             proof=['the material and stack suit round clinching', 'the hand force over the work stroke',
                    'the links, pins and screw hold the force', 'the frame holds stress and opening',
                    'the frame survives repeated clinching (needs an endurance row)']),
    _planned('tab-locator', 'tab-locate', 0, 'join', 'holds tab-and-slot units in register while tabs are locked',
             'the slots along the joint; the fence for squareness', 'tab-and-slot joints at 90 degrees (twist tab: '
             'not yet)', 'hand placement; tabs bent over one at a time with a lever tool (force from the fold check)',
             'pick-and-place + tab bender (not designed; torque per tab given)',
             'own design (tab-and-slot rules are prior art)',
             generator='jig_generation.custom.tab_locator:tab_locator', status='designed',
             knob='knobs:TAB-LOCATOR@' + TAB_LOCATOR_VERSION,
             physics=dict(rules='joint-tab-slot geometry rules (tab width, length, slot clearance)',
                          bend='material_origami fold check per tab (plastic hinge, hand force <= 200 N)',
                          hold='clamp force F = M / h at the fence', not_covered='springback, twist tabs, '
                          'non-90 degree corners, fence deflection'),
             proof=['tab and slot sizes follow the joint rules', 'each tab bends within the hand-force limit',
                    'B stays square on the fence while a tab is bent', 'the tool reaches the tab ends']),
    _planned('merge-compression', 'merge-compression', 0, 'merge', 'presses a self-registered sheet stack while it '
             'bonds; it presses only, the tabs locate (D-plw-14)', 'the stack faces', 'a merge post-process',
             'hand screws (caul pairs drawn together by threaded rods) or dead weights',
             'screw press driving the upper platen (frame not designed; force given)',
             'own design (D-plw-14); the caul press is long-standing practice',
             generator='jig_generation.custom.merge_press:merge_press', status='designed',
             knob='knobs:MERGE-PRESS@' + MERGE_PRESS_VERSION,
             physics=dict(force='F = p X Y from the bond recipe pressure (input, no default)',
                          rod='ISO 898-1 stress area vs the property-class limit; VDI 2230 R8 while tightening; '
                              'ISO 16047 torque',
                          caul='Roark simply supported beam, centred partial UDL: stress and deflection',
                          platen='unit strip over the caul pitch', not_covered='pressure loss over time (rod creep, '
                          'nut relaxation), stack compliance, heated bonds'),
             proof=['pressure reaches the stack (force = p A)', 'rods within their class limit while tightening',
                    'caul deflection within the stated limit (uniform pressure)', 'platen sag between cauls',
                    'hand torque: stated, capability not held']),
    _planned('unit-placement-datum', 'unit-placement', 0, 'place', 'registers a folded unit on its neighbour or a '
             'grid datum (D-msj-4)', 'grid datum / neighbour ports', 'joined folded units', 'hand placement',
             'gantry placement', 'own design',
             generator='jig_generation.custom.unit_placement:unit_placement', status='designed',
             knob='knobs:UNIT-PLACEMENT@' + UNIT_PLACEMENT_VERSION,
             physics=dict(chain='worst case n e and RSS sqrt(n) e along the longest run (shown: what the grid avoids)',
                          grid='hole position tolerance + pin radial clearance + thermal mismatch at the farthest node',
                          thermal='|alpha_plate - alpha_unit| dT r_max from the CTE rows; unknown without them',
                          not_covered='plate flatness, pin wear, joining loads on the pins, out-of-plane placement'),
             proof=['each unit lands within the allowed error, independent of the count',
                    'the thermal mismatch is bounded (needs both CTE rows)', 'the slot takes up growth over a pitch']),
    _planned('anti-backlash-nut-preload', 'thread-making', 0, 'thread', 'assembly clip that holds the two halves of '
             'the own spring split nut closed on the spigot against the spring while the nut is threaded on (D-msr-4)',
             'the nut end faces', 'nut:own-anti-backlash-tr8', 'squeeze the halves, slide the clip on, thread on, '
             'slide it off', 'none needed (one-off assembly step)', 'own design on US4131031 (expired)',
             generator='jig_generation.custom.screw_tooling:split_nut_clip', status='designed',
             knob='knobs:NUT-CLIP@' + NUT_CLIP_VERSION),
    _planned('ball-nut-loading-arbor', 'thread-making', 1, 'thread', 'an arbor that holds the balls in the own ball '
             'nut while it is moved onto the screw (D-msr-4)', 'the nut bore', 'nut:own-ball-nut-sfu1610',
             'butt the arbor to the screw end and wind the nut across by hand',
             'the arbor held coaxial on the axis; the screw turned by its own motor winds the nut across',
             'own design; return / preload from US3580098 / US2978920 (expired); arbor transfer is common practice',
             generator='jig_generation.custom.screw_tooling:ball_nut_arbor', status='designed',
             knob='knobs:ARBOR@' + ARBOR_VERSION),
    _planned('els-single-point-threading', 'thread-making', 2, 'thread', 'single-point thread cutting on a lathe '
             'driven by an open electronic leadscrew (D-msr-4)', 'lathe centres', 'a screw thread on a lathe',
             'change gears and the 1914 method (Jones, public domain)', 'Clough42 / NanoELS electronic leadscrew (MIT)',
             'Jones 1914 (public domain); Clough42 / NanoELS (MIT); the generated jig is the centre gauge + pitch comb',
             generator='jig_generation.custom.screw_tooling:thread_gauge', status='designed',
             knob='knobs:THREAD-GAUGE@' + THREAD_GAUGE_VERSION),
    _planned('whirling-ring', 'thread-making', 3, 'thread', 'a lathe-mounted eccentric whirling ring with staged '
             'cutters for long lead screws (D-msr-4)', 'lathe spindle axis', 'long external threads',
             'hand-fed carriage (slow)', 'ELS-synchronised carriage', 'own design on US4278374 / US3209652 (expired)',
             generator='jig_generation.custom.screw_tooling:whirling_ring', status='designed',
             knob='knobs:WHIRL@' + WHIRL_VERSION),
]

# ---- workholding: supports and mount interfaces (grouped with the jigs, Dustin 2026-12-10) ------------------------
SEED_MOUNT_INTERFACES = [
    dict(name='mount:clamp-edge', display_name='Clamp on a land at the support edge', kind='clamp-edge',
         params_json=_j({'note': 'jig carries flat lands clear of its moving parts; one C- / F-clamp per land'}),
         clamp_rating_N=0.0, clamp_rating_source='', basis='common workshop practice', is_prior=True,
         provenance_id=PROV, notes='clamp force rating: only from the clamp\'s own data (part-scoped), else unknown'),
    dict(name='mount:bolt-pattern', display_name='Bolts through the jig lands into a stand', kind='bolt-pattern',
         params_json=_j({'note': 'one hole per land; hole diameter is a FOLD-LEAF knob'}), clamp_rating_N=0.0,
         clamp_rating_source='', basis='common workshop practice', is_prior=True, provenance_id=PROV,
         notes='bolt preload / strength: mech fastening checks (custom/fastening.py) once a bolt is chosen'),
    dict(name='mount:dog-holes', display_name='Bench dog holes', kind='dog-holes', params_json=_j({}),
         clamp_rating_N=0.0, clamp_rating_source='', basis='', is_prior=True, provenance_id=PROV,
         notes='no hole size / grid held (no cited open standard yet): not used by any jig'),
    dict(name='mount:t-track', display_name='T-track', kind='t-track', params_json=_j({}), clamp_rating_N=0.0,
         clamp_rating_source='', basis='', is_prior=True, provenance_id=PROV,
         notes='no profile held: not used by any jig'),
]
SEED_WORK_SUPPORTS = [
    dict(name='support:bench-edge', display_name='Any flat bench or table edge', kind='bench', top_height_mm=0.0,
         top_size_json=_j({}), mount_refs_json=_j(['mount:clamp-edge']), load_rating_N=0.0, load_rating_source='',
         design_status='any', basis='the minimal workshop (D-plw-12)', strategy_ref='', is_prior=True,
         provenance_id=PROV, notes='the user states the top size and edge overhang; height and rating unknown'),
    dict(name='support:sawhorse-pair', display_name='Sawhorse pair', kind='sawhorse', top_height_mm=0.0,
         top_size_json=_j({}), mount_refs_json=_j(['mount:clamp-edge', 'mount:bolt-pattern']), load_rating_N=0.0,
         load_rating_source='', design_status='own-design', basis='own design (jgn-sup-1 generator)',
         strategy_ref='jig:support-sawhorse', is_prior=True, provenance_id=PROV, notes=''),
    dict(name='support:assembly-stand', display_name='Assembly stand (jig bolts on)', kind='assembly-stand',
         top_height_mm=0.0, top_size_json=_j({}), mount_refs_json=_j(['mount:bolt-pattern', 'mount:clamp-edge']),
         load_rating_N=0.0, load_rating_source='', design_status='own-design', basis='own design (jgn-sup-1 generator)',
         strategy_ref='jig:support-assembly-stand', is_prior=True, provenance_id=PROV,
         notes='the same stand carries the machine variant (motor on the jig) as the hand variant'),
    dict(name='support:roller-stand', display_name='Roller stand (outfeed for long sheets)', kind='roller-stand',
         top_height_mm=0.0, top_size_json=_j({}), mount_refs_json=_j([]), load_rating_N=0.0, load_rating_source='',
         design_status='own-design', basis='own design (jgn-sup-1 generator)', strategy_ref='jig:support-roller-stand',
         is_prior=True, provenance_id=PROV, notes='holds the free end of a long sheet level with the jig'),
]
_OWN = 'own design; quarter-turn lugs are long-standing practice; nothing patented'
SEED_STATION_STRATEGIES = [
    _planned('screw-station', 'screw-station', 0, 'fasten', 'a plate with fences and a two-lug socket at every screw; a guide bush keeps the driver '
             'square by hand, the dock added to the same socket catches a robot\'s miss', 'the outer side face and the front edge of the part',
             'flat parts with a row of screws along each side; screws too close for two sockets go to a second plate', 'guide bush turned by its paddle, any '
             'screwdriver through it', 'dock on the same socket; the arm\'s head locks by a quarter turn', _OWN,
             generator='jig_generation.custom.fasten_station:fasten_jig', status='designed', knob='knobs:STATION@' + STATION_VERSION,
             physics=dict(covers=['stops, lugs and lock peg against the tightening torque', 'what the cone catches, wedging', 'error at the screw'],
                          not_covered=['the arm\'s springiness', 'wear', 'warping'])),
    _planned('drill-sleeve', 'screw-station', 2, 'fasten', 'a sleeve on the bit of any hand drill that drops into the same socket or dock and lets the bit slide '
             'out of the screw before it is home', 'the socket', 'driving many screws by hand; not for tightening', 'any hand drill, last turn by hand',
             'an arm uses its own driver head in the same dock', _OWN + '; letting go by depth is how plasterboard screwdrivers work',
             generator='jig_generation.custom.fasten_station:drill_adapter', status='designed', knob='knobs:STATION@' + STATION_VERSION,
             physics=dict(covers=['reach of the bit, where it lets go'], not_covered=['the drill\'s torque on a screw that binds'])),
    _planned('nut-loader', 'nut-load', 9, 'load', 'a guide plate with a chute over every side slot, a stick with a shoulder, and a tray of square nuts; ribs in the slot keep them', 'two edges of the part',
             'nuts that go into slots from the side before parts are joined', 'drop the nuts into the chutes, push them home with the stick', 'the same guide and stick, taken by the arm\'s finger tips', _OWN,
             generator='jig_generation.custom.nut_loader:nut_loader', status='designed', knob='knobs:NUT-LOADER@' + LOADER_VERSION, physics=dict(covers=['push past the ribs and hold after it, over the printing error', 'what the chute catches'],
             not_covered=['ribs used twice'])),
    _planned('pin-inserter', 'screw-station', 1, 'fasten', 'a barrel with the same two lugs carries two pegs or one pin; a screw pushes them out to a '
             'fixed depth', 'the socket: its stop sets the angle', 'pegs in a screw\'s rim, locating pins', 'turned by a hand screwdriver',
             'the same barrel on the arm\'s coupling, turned by its driver', _OWN, generator='jig_generation.custom.fasten_station:pin_inserter',
             status='designed', knob='knobs:STATION@' + STATION_VERSION,
             physics=dict(covers=['push, lift on the socket, error at the hole'], not_covered=['the push a printed pin really needs', 'what keeps the pins in']))]


SEED_SUPPORT_STRATEGIES = [
    _planned('support-sawhorse', 'work-support', 0, 'support', 'a pair of sawhorses with flat clamping edges and a '
             'bolt pattern matching the jig lands', 'the floor', 'jigs and long parts',
             'set up by a person', 'the same stand under a machine-driven jig', 'own design', generator='jig_generation.custom.support_jig:work_support', status='designed',
             knob='knobs:SUPPORT@' + SUPPORT_VERSION),
    _planned('support-assembly-stand', 'work-support', 1, 'support', 'a stand the jig bolts to, at working height, '
             'stiff against the jig reaction', 'the floor', 'jigs needing a rigid mount (machine variants)',
             'set up by a person', 'carries the motor-driven variant', 'own design', generator='jig_generation.custom.support_jig:work_support', status='designed',
             knob='knobs:SUPPORT@' + SUPPORT_VERSION),
    _planned('support-roller-stand', 'work-support', 2, 'support', 'a roller stand holding a long sheet level with '
             'the jig', 'the floor', 'sheets longer than the jig base', 'set up by a person',
             'outfeed for a machine-driven jig', 'own design', generator='jig_generation.custom.support_jig:work_support', status='designed',
             knob='knobs:SUPPORT@' + SUPPORT_VERSION),
]


# ---- read-only analyses -------------------------------------------------------------------------------------------
_A = (
    ('jgn-coverage', 'coverage', {'family': 'JigFamily name (blank = all)'},
     'Every jig family with its strategies, build status and whether each has a hand AND a machine route '
     '(D-plw-12); missing routes are named gaps.'),
    ('jgn-fold-clamp-leaf', 'fold_clamp_leaf',
     {'fold_line': 'OrigamiFoldLine name (or give the values below)', 'support': 'JigWorkSupport name (default '
      'support:bench-edge)', 'mount': 'JigMountInterface name (default mount:clamp-edge)', 'material_key': 'alloy family',
      'temper': 'temper', 'thickness_mm': 't', 'fold_width_mm': 'b', 'inside_radius_mm': 'r', 'flange_mm': 'flange '
      'length on the leaf side', 'lever_m': 'hand lever length', 'line_pattern': 'OrigamiLinePattern'},
     'The fold-clamp-leaf jig for one fold: MathShape spec + design hash, its hand and machine variants with the '
     'force / torque each must supply, and its mounting: the clamp / bolt force that holds it to its support.'),
    ('jgn-work-support', 'work_support',
     {'kind': 'assembly-stand / sawhorse / roller-stand (default assembly-stand)', 'top_height_mm': 'working height '
      '(default the SUPPORT knob)', 'top_x_mm': 'top length (grown to the jig)', 'top_y_mm': 'top depth',
      'material_key': 'carried fold jig: alloy family', 'temper': 'temper', 'thickness_mm': 't',
      'fold_width_mm': 'b', 'inside_radius_mm': 'r', 'flange_mm': 'flange', 'lever_m': 'hand lever length',
      'fold_angle_deg': 'fold angle the leaf turns through (default 90)'},
     'A generated work support (assembly stand, sawhorse pair, roller stand) sized to carry a fold jig: MathShape '
     'spec + design hash, mass, and the tipping checks for the hand and machine variants.'),
    ('jgn-thread-gauge', 'thread_gauge', {'thread': 'MechThreadSize name (default thread:Tr8x8)'},
     'A centre gauge with a pitch comb for one thread (sets and checks the single-point tool, ELS threading): '
     'MathShape prism + design hash; fails when its crest or root flat is too fine to make.'),
    ('jgn-ball-nut-arbor', 'ball_nut_arbor',
     {'nut': 'MechScrewNut name (default nut:SFU1610)', 'root_dia_mm': 'measured screw root diameter (not held)'},
     'An arbor that keeps the balls in a ball nut while it is wound off or onto the screw: tube at the root diameter '
     'less clearance, with a stop; no design without a root diameter.'),
    ('jgn-split-nut-clip', 'split_nut_clip',
     {'nut': 'MechScrewNut name (default nut:own-anti-backlash-tr8)', 'axial_load_N': 'reversing load for the nut '
      'design (default 0: the clip only needs the spring)'},
     'The assembly clip for the own spring split nut: holds the halves closed against the spring while it is threaded '
     'on; hand force, jaw stress and opening.'),
    ('jgn-whirling-ring', 'whirling_ring',
     {'thread': 'MechThreadSize name (default thread:Tr8x8)', 'work_length_mm': 'threaded length (for the cut time)'},
     'The whirling ring for one external thread after US4278374 (expired): cutter planes, tip radii, bore, tilt at the '
     'helix angle, ring / work speeds and carriage feed; cutting force unknown (no cutting-energy rows).'),
    ('jgn-seam-roll', 'seam_roll',
     {'material_key': 'alloy family (origami rows)', 'temper': 'temper', 'thickness_mm': 't',
      'pocket_w_mm': 'Pittsburgh pocket width W (default the knob, 1/4 in)', 'sheet_len_mm': 'seam length (crank turns)'},
     'The hand-cranked Pittsburgh roll pass set (US2436383 pass order): stands, roll gap, pocket allowance, fold radii, '
     'the crank force lower bound from plastic work, shaft torsion.'),
    ('jgn-merge-press', 'merge_press',
     {'stack_x_mm': 'stack length', 'stack_y_mm': 'stack width (across the cauls)', 'stack_h_mm': 'stack height',
      'pressure_MPa': 'pressing pressure from the bond recipe (required for the load checks; no default)',
      'rod_thread': 'ISO coarse thread (default the MERGE-PRESS knob)', 'rod_class': 'property class',
      'caul_material': 'core material of the cauls', 'rod_material': 'core material of rods and nuts'},
     'The merge-compression caul press for one stack: cauls, platens and threaded rods as MathShape + design hash, '
     'the force, per-rod load, rod stress and tightening torque, caul bending and deflection, platen sag, and the '
     'hand / weights / screw-press routes.'),
    ('jgn-unit-placement', 'unit_placement',
     {'units_x': 'units along x', 'units_y': 'units along y (default 1)', 'pitch_x_mm': 'grid pitch x',
      'pitch_y_mm': 'grid pitch y', 'per_joint_error_mm': 'per-joint error, for the chain comparison',
      'allowed_error_mm': 'allowed placement error (default the joint-tab-slot slip fit)',
      'unit_material': 'unit material (core name, for its CTE)', 'datum_material': 'plate material (core name)',
      'delta_T_K': 'temperature swing'},
     'The grid datum plate: a round pin and a slotted pin per unit; the per-unit error against the allowed error, '
     'the chain error it avoids, and the thermal mismatch.'),
    ('jgn-clinch-cframe', 'clinch_cframe',
     {'material_key': 'alloy family', 'temper': 'temper', 'stack_mm': 'total sheet stack', 'throat_mm': 'reach from '
      'the sheet edge to the clinch point', 'joining_force_kN': 'joining force (default: the joint row upper bound)',
      'screw_thread': 'ISO metric size, e.g. M16', 'screw_class': 'ISO 898-1 property class',
      'frame_material': 'frame plate material', 'lever_m': 'tommy bar length'},
     'The clinch C-frame for a round-clinch point: plate C sized for stress and opening, the screw checked while '
     'driven, the torque and hand force at the bar, fatigue against a held endurance value.'),
    ('jgn-toggle-press', 'toggle_press',
     {'material_key': 'alloy family', 'temper': 'temper', 'stack_mm': 'total sheet stack', 'throat_mm': 'reach from '
      'the sheet edge to the clinch point', 'joining_force_kN': 'joining force (default: the joint row upper bound)',
      'variant': 'screw-toggle (default) or lever-toggle', 'work_stroke_mm': 'punch travel after contact (default '
      'the stack: an upper bound)', 'frame_material': 'frame plate material', 'lever_m': 'tommy bar / hand lever'},
     'The clinch toggle press: the C-frame plus a screw-driven double toggle (US161751A) or a hand-lever slider-crank '
     '(US3222913A hand stage); hand force over the work stroke including the frame\'s elastic take-up, links, pins, '
     'screw, frame, fatigue, retraction.'),
    ('jgn-tab-locator', 'tab_locator',
     {'material_key': 'alloy family', 'temper': 'temper', 'thickness_mm': 't', 'joint_length_mm': 'joint length',
      'tab_count': 'tabs (default from the pitch knob)', 'tab_width_mm': 'tab width (default the larger of the rule '
      'minimum and the knob)', 'tab_length_mm': 'tab length (default t + bend-over knob)', 'inside_radius_mm': 'tab '
      'bend radius', 'joint_angle_deg': '90 only (jgn-tab-1)', 'lever_m': 'bending tool lever'},
     'The tab locator for one tab-and-slot corner: base with relief windows on risers, fence; tab and slot sizes '
     'from the joint rules, the hand force to bend each tab, the clamp force holding the corner square.'),
    ('jgn-fasten-station', 'fasten_station',
     {'size_mm': 'screw size, e.g. 6', 'head_d_mm': 'its head (blank = the printed screw\'s)', 'bore_d_mm': 'free hole wanted, e.g. the sunk hole\'s',
      'pegs': 'yes: wide enough for two pegs in the head\'s rim', 'torque_nm': 'tightening (blank = the printed screw\'s allowed)',
      'arm_miss_mm': 'how far the arm may miss (blank = the knob)', 'arm_tilt_deg': 'and lean', 'arm_turn_deg': 'and be turned', 'arm_push_n': 'its push down', 'arm_stiffness_n_mm': 'itssideways stiffness (with the push: can the cone shove it over)'},
     'The one socket for hand and robot at a screw: its measures, what it holds, what the dock catches, the error at the screw by hand and by arm, the '
     'least distance between screws, and the guide bush, dock and pegs as solids.'),
    ('jgn-fasten-jig', 'fasten_jig',
     {'size_mm': 'screw size', 'stations': 'JSON list, mm from the front edge', 'width_mm': 'part width', 'edge_in_mm': 'screw row to side edge, one row along each side',
      'rows': 'or where the rows lie: JSON list, mm from the fence side',
      'sole_mm': 'part thickness', 'head_d_mm': 'head', 'bore_d_mm': 'free hole', 'pegs': 'yes | no', 'torque_nm': 'tightening', 'mirror': 'yes: the twin '
      'for the other hand', 'fence': 'both (default): over the part and the one below | own-edge', 'deck': 'yes: closed plate, a place for a weight'},
     'The jig plates for a flat part with a row of screws along each side: fences, a socket per screw, split where screws are too close.'),
    ('jgn-drill-sleeve', 'drill_adapter',
     {'size_mm': 'screw size', 'head_d_mm': 'head', 'bore_d_mm': 'free hole', 'hand_miss_mm': 'how far a hand misses (optional)', 'hand_tilt_deg': 'and leans'},
     'A sleeve that rides on the bit of any hand drill and fits the same socket and dock: how far the bit must stand out, where it lets go of the screw, '
     'what it catches, and a test of whether the dock helps by hand.'),
    ('jgn-tray-tips', 'tray_tips',
     {'widths_mm': 'JSON list of the widths to be gripped, mm', 'mass_kg': 'the heaviest part', 'knobs_json': 'JSON of TRAY_TIPS knobs to change: reach, width, bar, rubber, how round the face is, how far it opens'},
     'Narrow finger tips for parts in trays, on sleeves over the arm\'s own fingers: a bar with a rubber face rounded along its length, so that a swinging jaw meets a part squarely at every width. MODEL, not made.'),
    ('jgn-fold-cover', 'fold_cover',
     {'inner_r_mm': 'radius of the inner folds from the joint\'s axis', 'outer_r_mm': 'of the outer folds, fully open', 'long_mm': 'along the axis', 'closed_deg': 'between its ends when closed', 'open_deg': 'and when open', 'leaves': 'even number', 'leaf_mm': 'thickness of a leaf',
      'material': 'tpu-mdi', 'knobs_json': 'JSON of FOLD_COVER knobs to change'},
     'A soft printed accordion over a gap that opens and closes round a joint: whether it folds up in the room there is, how far the folds bend, the cover and two holders to test it by hand. How long it lasts is never said to pass. MODEL, not made.'),
    ('jgn-fold-cover-bend', 'fold_cover_bend',
     {'knobs_json': 'JSON of FOLD_COVER knobs to change', 'stiffness_mpa': 'of the soft plastic; empty: from the material\'s row', 'material': 'tpu-mdi'},
     'The same cover bent for real: thin beams with large turns, led from closed to open round the joint, resting on what lies inside. How far it stretches, whether it bows out of its place, how hard it pulls. MODEL, NOT MEASURED.'),
    ('jgn-hand-drive', 'hand_drive', {'knobs_json': 'JSON of HAND_DRIVE knobs to change'},
     'Housing, hub, finger plate and covers of our own gripper drive in OpenArm\'s hand, from numbers: whether worm, wheel and spurs still find each other, the walls left, and the solids. Teeth and thread are not in it. MODEL, not made.'),
    ('jgn-hand-finger', 'hand_finger',
     {'size': 'one drawn so far: jaw-20, jaw-60, jaw-70, jaw-100, soft-20, soft-60, soft-100, rib-15, rib-20, rib-20-at-70, round-55; or state kind and width', 'kind': 'flat | rib | vee', 'width_mm': 'the width the jaws are parallel at; vee: the diameter',
      'soft_mm': 'thickness of a soft pad on flat jaws (0: none)', 'rib_high_mm': 'rib: across the groove', 'rib_deep_mm': 'rib: into the groove', 'material': 'of the finger (abs)', 'knobs_json': 'JSON of HAND_FINGER knobs to change'},
     'A pair of swappable fingers for our own gripper at any width: flat, with a soft pad, with a rib for beam grooves, or with a V for round parts; what widths they serve, how hard they are loaded, and the solids. MODEL, not made.'),
    ('jgn-grip-tips', 'grip_tips',
     {'thickness_mm': 'JSON list of the plates to be held', 'holes_apart_mm': 'two sunk holes to hold a part by, spreading', 'hole_d_mm': 'their size', 'hole_deep_mm': 'their depth', 'mass_kg': 'heaviest part',
      'offset_mm': 'its middle to the side of the pads', 'reach_beyond_mm': 'beyond the jaw\'s own point (90)', 'thick_mm': 'of a tip, pad included (6)', 'wide_mm': '(14)', 'material': 'of the bar', 'torque_nm': 'of the jaw\'s finger (its limit)'},
     'A pair of long thin finger tips for a jaw that swings on two pivots: toed in, padded, with ends that also hold a part in two sunk holes; what they carry, how they bend, bar and saddle as solids.'),
    ('jgn-driver-head', 'driver_head',
     {'torque_nm': 'tightening torque', 'screw_breaks_at_nm': 'blank = a printed M6', 'motor': 'MotorCatalogEntry (blank = the lightest that will do)', 'slim_mm': 'across the front part', 'slim_long_mm': 'its length'},
     'A screwdriver head for an arm: a small stepper whose current is its clutch, chosen so that even its full torque breaks no screw; its size and mass.'),
    ('jgn-nut-loader', 'nut_loader',
     {'places': 'JSON list of [x, y] of the slots on the face, mm from its two fenced edges', 'long_mm': 'of the face, along x', 'wide_mm': 'of the face, along y', 'count': 'nuts in the tray (blank = one for each slot)',
      'nut_g': 'mass of a nut (0.9)', 'push_n': 'push at hand (20)', 'mirror': 'yes: the twin for the other face', 'catch_mm': 'how far a nut may miss the chute (3); less where slots are near each other'},
     'Square nuts into side slots, by hand or by an arm alike: a tray that holds them ready, a guide with a chute over each slot, a stick that seats them all at one depth, the rib that keeps them in, and a small block to try it on.'),
    ('jgn-part-release', 'part_release', {'foot_a_mm': 'what touches the plate, one way', 'foot_b_mm': 'the other way', 'high_mm': 'of the part', 'arm_n': 'what the arm may push (20)'},
     'Can an arm take this printed part off its plate: by tilting it, by pushing it, or only once the plate has let go; from published tests on a hot glass bed.'),
    ('jgn-kit-dock', 'kit_dock', {'long_mm': 'kit, along x', 'wide_mm': 'along y, the way its bins are pulled', 'high_mm': 'its height', 'mass_kg': 'its mass', 'pull_at_mm': 'height of the highest bin pulled (blank = the top)', 'pull_n': 'pull on a bin (22.2)', 'off_mm': 'how roughly it is put down (optional)', 'turned_deg': 'and turned'},
     'A dock in which a kit put down roughly slides home: how far off and turned it may be, or how it is pushed home from farther off; whether pulling a bin tips it; corner pieces, posts, stops and buttons as solids.'),
    ('jgn-screw-tray', 'screw_tray', {'size_mm': 'screw size', 'length_mm': 'under the head', 'count': 'screws', 'columns': 'blank = near square'},
     'A tray of printed screws, standing, heads up, each kept from turning by its flat, with room for an arm\'s finger tips.'),
    ('jgn-slab-mould', 'slab_mould', {'long_mm': 'the way the holes run', 'wide_mm': 'of the slab', 'thick_mm': 'of the slab', 'holes_at_mm': '[y, ...] from one long edge', 'hole_mm': '8',
                                      'mix': 'geopolymer or mortar', 'cure_c': 'curing temperature of a geopolymer (40)',
                                      'through_at': '[[x, y], ...]: holes through the thickness, x the way the long holes run', 'through_mm': 'their size (8)'},
     'A mould of wax composite, milled or printed, for a slab of mortar or geopolymer with long straight holes and holes through its thickness: which wax stands the curing heat, and tray, rods, saddles and pins as solids.'),
    ('jgn-pin-inserter', 'pin_inserter',
     {'size_mm': 'screw size of the station', 'kind': 'pegs (default) | pin', 'pin_d_mm': 'pin', 'pin_long_mm': 'pin', 'push_n': 'wanted push (blank = the knob)',
      'dock_on': 'yes: longer snout, through a dock', 'head_d_mm': 'head', 'bore_d_mm': 'free hole'},
     'The head that puts in two pegs or one pin, by hand screwdriver or by a robot\'s driver: barrel and pusher as solids, torque, push, lift on the jig, '
     'and whether the pins find their holes.'),
    ('jgn-knob-parity', 'knob_parity', {},
     'Migration step 1 proof: the seeded knob sets and strategies equal mech.custom.assembly_jigs, and design hashes '
     'made from the rows equal the code\'s.'),
)
SEED_JGN_ANALYSES = [dict(name=n, domain='jig_generation', callable_ref={'fold_clamp_leaf': 'jig_generation.custom.fold_jig:fold_clamp_leaf',
                                                                    'work_support': 'jig_generation.custom.support_jig:work_support',
                                                                    'thread_gauge': 'jig_generation.custom.screw_tooling:thread_gauge',
                                                                    'ball_nut_arbor': 'jig_generation.custom.screw_tooling:ball_nut_arbor',
                                                                    'split_nut_clip': 'jig_generation.custom.screw_tooling:split_nut_clip',
                                                                    'whirling_ring': 'jig_generation.custom.screw_tooling:whirling_ring',
                                                                    'seam_roll': 'jig_generation.custom.seam_roll:seam_roll',
                                                                    'merge_press': 'jig_generation.custom.merge_press:merge_press',
                                                                    'tab_locator': 'jig_generation.custom.tab_locator:tab_locator',
                                                                    'clinch_cframe': 'jig_generation.custom.clinch_cframe:clinch_cframe',
                                                                    'toggle_press': 'jig_generation.custom.toggle_press:toggle_press',
                                                                    'unit_placement': 'jig_generation.custom.unit_placement:unit_placement',
                                                                    **{f: 'jig_generation.custom.fasten_station:' + f for f in ('fasten_station', 'fasten_jig', 'pin_inserter', 'drill_adapter')},
                                                                    **{f: 'jig_generation.custom.arm_tools:' + f for f in ('grip_tips', 'driver_head', 'tray_tips')}, 'hand_finger': 'jig_generation.custom.hand_fingers:hand_finger', 'hand_drive': 'jig_generation.custom.hand_drive:hand_drive', 'fold_cover': 'jig_generation.custom.fold_cover:fold_cover', 'fold_cover_bend': 'jig_generation.custom.fold_cover_bend:fold_cover_bend', 'nut_loader': 'jig_generation.custom.nut_loader:nut_loader', **{f: 'jig_generation.custom.kit_dock:' + f for f in ('part_release', 'kit_dock', 'screw_tray')}, 'slab_mould': 'jig_generation.custom.slab_mould:slab_mould'}
                          .get(fn, 'jig_generation.custom.jig_checks:' + fn),
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          _converge=('callable_ref', 'description', 'params_json'), notes='arc jgn') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('jgn-', 'jgn-run-', 1)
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
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': ''}


SEED_JGN_SOLUTIONS = [dict(_solution(n, p, d), _converge=('definition', 'contract_json')) for n, fn, p, d in _A]


def tables():
    from jig_generation import clock_jig_seed as cjg, motor_jig_seed as mjg
    return {'JigFamily': SEED_JIG_FAMILIES + [cjg.FAMILY, mjg.FAMILY],
            'JigStrategy': _registry_rows() + SEED_PLANNED_STRATEGIES + SEED_SUPPORT_STRATEGIES + SEED_STATION_STRATEGIES + cjg.strategy_rows()
            + mjg.strategy_rows(),
            'JigKnobSet': _knob_rows() + SEED_OWN_KNOB_SETS, 'JigWorkSupport': SEED_WORK_SUPPORTS,
            'JigMountInterface': SEED_MOUNT_INTERFACES}


# Code-owned strategy fields: on an instance whose DB already holds the row, boot converges these to the seed (the
# seed loop's `_converge`), so a newly built generator reaches old DBs. Knobs, notes, enabled flags and registry_json
# stay as the instance has them (people edit those). Added on the boot path only - tables() stays plain rows.
STRATEGY_CONVERGE = ('generator', 'build_status', 'physics_json', 'proof_json')


def _boot_rows(cls_name, rows):
    if cls_name == 'JigStrategy':
        return [dict(r, _converge=STRATEGY_CONVERGE) for r in rows]
    return rows


def _pairs():
    import jig_generation.jig_generation_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return ([(c, getattr(b, c), _boot_rows(c, rows)) for c, rows in tables().items()]
            + [('AnalysisDefinition', AnalysisDefinition, SEED_JGN_ANALYSES),
               ('SolutionDefinition', SolutionDefinition, SEED_JGN_SOLUTIONS)])


JIG_GENERATION_SEED_PAIRS = _pairs()
