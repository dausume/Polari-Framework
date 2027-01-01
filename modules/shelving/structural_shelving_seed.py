"""
@module shelving.structural_shelving_seed

Rows, analysis and page of the Structural Shelving case studies. The rows come from custom.case_studies, which computes every figure from the design modules.

@consumers shelving.shelving_seed (seed pairs), shelving.structural_shelving_selftest
"""
import json

from shelving.shelving_seed import _solution

_NAME, _DOC = 'shelving-strip-result', 'A strip measured on two supports: its stiffness in MPa, and how far it lies from the figure our searches use.'
_PARAMS = {'grams': 'weight hung in the middle, g', 'sag_mm': 'how far it sagged, mm', 'width_mm': 'measured width, mm', 'thickness_mm': 'measured thickness, mm', 'span_mm': 'between the supports, mm (300)',
           'sample': 'StructuralSample name, to compare with the figure in use'}
SEED_STRUCTURAL_SHELVING_ANALYSES = [dict(name=_NAME, domain='shelving', callable_ref='shelving.custom.case_studies:strip_result', description=_DOC, params_json=json.dumps(_PARAMS), enabled=True, is_prior=False,
                                          provenance_id='structural-shelving', notes='')]
_CAB, _CAB_DOC = 'shelving-cabinet-build', 'A cabinet to order: a height and a load for each drawer in, whether it fits, its pieces, whole sheets, weight, foot and margins out, or why it cannot be built.'
_CAB_PARAMS = {'order_json': 'one order, or a list of them to be cut as one lot: JSON {inside_mm [wide, deep], columns [[{high_mm, kg, heaviest {kg, size_mm} or null}, ...from the bottom up]], load_factor, tip_margin, open_rule one|all, form kit|bench}',
               'builder': 'name of a builder (plywood-cabinet)'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_CAB, domain='shelving', callable_ref='shelving.custom.plywood_cabinet:cabinet_build', description=_CAB_DOC, params_json=json.dumps(_CAB_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_FRAME, _FRAME_DOC = 'shelving-bench-frame', 'The frame of a bench from slotted bars: loads and sizes in, the lightest bar and bracing that carries them out, with its cut list and what the others lack.'
_FRAME_PARAMS = {'order_json': 'JSON {bays_mm [..], deep_mm, high_mm, lift_mm, cabinet_kg [..], top_kg, press_n, push_n, sway_mm, sag_mm, load_factor, machines [{name, kg, moving_kg, reach_mm, held_kg, jolt_n, jam_n, shares_top}], place_mm, hz_least or null}'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_FRAME, domain='shelving', callable_ref='shelving.custom.bench_frame:frame_build', description=_FRAME_DOC, params_json=json.dumps(_FRAME_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_TRAY, _TRAY_DOC = 'shelving-part-trays', 'Trays that lift out of a drawer: parts in, a place for each one out, where it lies, how it is gripped, and what only a hand can take.'
_TRAY_PARAMS = {'order_json': 'one order, or a list of them to be cut as one lot: JSON {drawer_mm [wide, deep, high], parts [{name, size_mm, g, count, need body|board|small, screw {shank_mm, head_mm, long_mm} or null, shape (optional) {high_mm, outline_mm, grips [{opens_mm, along_deg, touch_mm}]}}], jaw {opens_mm, thick_mm, wide_mm, deep_mm}, carry_kg}', 'printer_name': 'voron-0.2-fdm | voron-2.4-250-fdm | voron-2.4-300-fdm | voron-2.4-350-fdm (the one taken when left out)', 'made': 'printed (when left out) | laser: plywood layers'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_TRAY, domain='shelving', callable_ref='shelving.custom.part_trays:trays_build', description=_TRAY_DOC, params_json=json.dumps(_TRAY_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_TOP, _TOP_DOC = 'shelving-bench-top', 'The top of an assembly bench from laser-cut plywood tiles glued in layers: how many layers carry the loads, with no two joints at one place.'
_TOP_PARAMS = {'order_json': 'JSON {wide_mm, deep_mm, bay_mm, span_mm, press_n, patch_mm, top_kg, sag_mm, load_factor, grid_mm (0 = no holes), arms (optional) [{arm, bolts_mm, shoulder_mm, nearest_mm}], opening (optional) {x_mm, y_mm, wide_mm, deep_mm, over_mm, across_n}}'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_TOP, domain='shelving', callable_ref='shelving.custom.bench_top:top_build', description=_TOP_DOC, params_json=json.dumps(_TOP_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_POST, _POST_DOC = 'shelving-arm-post', 'The post a robot arm hangs from, held twice by the frame of the bench: the lightest bar that bears a jammed arm and keeps the hand where it should be.'
_POST_PARAMS = {'order_json': 'JSON {arm, shoulder_mm, nearest_mm, hold_mm, across_mm, shift_mm, load_factor, middle (optional) {bar, span_mm, lift_mm, leg_mm, top_mm}}'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_POST, domain='shelving', callable_ref='shelving.custom.arm_post:post_build', description=_POST_DOC, params_json=json.dumps(_POST_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_MNT, _MNT_DOC = 'shelving-arm-mounts', 'Where the arms of a bench are mounted: posts, walls and rails above or below the top, mixed as the configuration allows, by what they reach and weigh; only the arm enters the airspace over the work.'
_MNT_PARAMS = {'order_json': 'JSON {work_mm [wide, deep], levels_mm [..], air_mm or null, arm, shoulders_mm [..], allow {place y-|y+|x-|x+: [post|wall|hanging|standing], top: [plate|turning plate]}, mounts_most, on_rail_most, jigs [{name, on bottom|side, box_mm, works_mm}], side_mm, plate {arms_apart_mm, lift_kg} or null, off_mm, offset_mm, carriage_mm, gap_mm, span_mm, nearest_mm, hold_mm, across_mm, shift_mm, load_factor, bench_mm, door_mm [wide, high]}'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_MNT, domain='shelving', callable_ref='shelving.custom.arm_mounts:mounts_build', description=_MNT_DOC, params_json=json.dumps(_MNT_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_HVY, _HVY_DOC = 'shelving-heavy-lift', 'Pieces too heavy for an arm: pulley hoists from the plate above and lifts in the jigs below carry them until they are bolted; the fewest falls of rope, and the steps with what must be true before each.'
_HVY_PARAMS = {'order_json': 'JSON {arm {name, holds_kg, hand_bears_n (optional)}, hoists [{name, pull_n, falls_most, loss, loss_basis, rope_breaks_n, block_kg, hand_kg, hook_mm [low, high], fences [{what, side motor|load, rope_n}], even_pull (optional)}], lifts {jig: {capacity_n, low_mm, high_mm, holds, hand_kg}}, pieces [{name, kg, jig, bolt_mm, lug_mm, arrives_mm, over_mm, on_lift, jig_bears_n, lugs_mm, clamps_mm, bolts_mm}]}'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_HVY, domain='shelving', callable_ref='shelving.custom.heavy_lift:lift_build', description=_HVY_DOC, params_json=json.dumps(_HVY_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_BRK, _BRK_DOC = 'shelving-motor-brake', 'A brake that springs shut when the power goes, for the motor shaft of a hoist: springs, disc and magnet for the torque and room given.'
_BRK_PARAMS = {'order_json': 'JSON {torque_nm, mu_low, mu_basis, gap_mm, wear_mm, across_mm, deep_mm, shaft_mm, supply_v, plate_mm, mu_high, ratio}'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_BRK, domain='shelving', callable_ref='shelving.custom.motor_brake:brake_build', description=_BRK_DOC, params_json=json.dumps(_BRK_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_BKS, _BKS_DOC = 'shelving-brakes', 'Several kinds of brakes for one shaft side by side: springs, a disc with pads squeezed over ball ramps, magnets over a turning disc, the motor as a generator; which hold with the power off, where the energy goes.'
_BKS_PARAMS = {'order_json': 'JSON {job {inertia_kgm2, speed_rad_s, hang_nm, least_stop_s or null, hold_nm}, kinds {spring|pads|eddy|regen: its own figures, see the module}}'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_BKS, domain='shelving', callable_ref='shelving.custom.brakes:brakes_compare', description=_BKS_DOC, params_json=json.dumps(_BKS_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_TRN, _TRN_DOC = 'shelving-turning-cradle', 'A cradle that turns a half-made machine over: the best axis through its changing middles of weight, a drag that holds it wherever it is let go, a pin at each working place, the push an arm needs.'
_TRN_PARAMS = {'order_json': 'JSON {stages [{name, kg, middle_mm [back, up], stops_deg}], axis_mm [back, up] or null, swing_mm, across_mm, gap_mm, over_mm, drag_over, drag_part, lever_mm, arm_push_n, jam_n, jam_mm, pin_mm, pin_r_mm, trunnion_mm, board_mm, screws_mm [[back, up] of one side, from the axis], slip_n, slip_basis, sunk_axis_mm, factor}'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_TRN, domain='shelving', callable_ref='shelving.custom.turning_cradle:cradle_build', description=_TRN_DOC, params_json=json.dumps(_TRN_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_KND, _KND_DOC = 'shelving-storage-kinds', 'One set of parts kept five ways, piled, in lanes, lying, on edge or standing: the best cabinet for each, its room and weight, and for every part whether a hand and a gripper get at it and what is moved first.'
_KND_PARAMS = {'order_json': 'JSON {parts [{name, size_mm, g, count, shape {grips [{opens_mm}]} or null}], hand {finger_mm} or null, jaw {opens_mm, thick_mm, wide_mm, deep_mm} or null, wides [mm], deeps [mm], columns [1, 2, ..], pile_mm, by litres|empty_kg, load_factor, tip_margin, open_rule one|all}', 'way': 'piled | lanes | lying | on edge | standing; all when left out'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_KND, domain='shelving', callable_ref='shelving.custom.storage_kinds:kinds_store', description=_KND_DOC, params_json=json.dumps(_KND_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
_KLY, _KLY_DOC = 'shelving-storage-layout', 'The drawers alone for a set of parts kept piled, in lanes, lying, on edge or standing, at each inside size asked: height, load, a place and the access for every part.'
_KLY_PARAMS = {'order_json': 'JSON {parts, hand, jaw, pile_mm as in shelving-storage-kinds, insides [[wide, deep], ...], kg_most (may be left out): the parts one drawer may hold, level_tops (may be left out): low parts on edge raised until all tops are level}', 'way': 'piled | lanes | lying | on edge | standing; all when left out'}
SEED_STRUCTURAL_SHELVING_ANALYSES.append(dict(name=_KLY, domain='shelving', callable_ref='shelving.custom.storage_kinds:kinds_layout', description=_KLY_DOC, params_json=json.dumps(_KLY_PARAMS), enabled=True,
                                              is_prior=False, provenance_id='structural-shelving', notes=''))
SEED_STRUCTURAL_SHELVING_SOLUTIONS = [_solution(_NAME, _PARAMS, _DOC), _solution(_CAB, _CAB_PARAMS, _CAB_DOC), _solution(_FRAME, _FRAME_PARAMS, _FRAME_DOC), _solution(_TRAY, _TRAY_PARAMS, _TRAY_DOC), _solution(_TOP, _TOP_PARAMS, _TOP_DOC), _solution(_POST, _POST_PARAMS, _POST_DOC), _solution(_MNT, _MNT_PARAMS, _MNT_DOC), _solution(_HVY, _HVY_PARAMS, _HVY_DOC), _solution(_BRK, _BRK_PARAMS, _BRK_DOC), _solution(_BKS, _BKS_PARAMS, _BKS_DOC), _solution(_TRN, _TRN_PARAMS, _TRN_DOC), _solution(_KND, _KND_PARAMS, _KND_DOC), _solution(_KLY, _KLY_PARAMS, _KLY_DOC)]


#: what people enter: the boot must not write over it
_ENTERED = {'StructuralCaseStudy': ('state', 'measured_json', 'notes'), 'StructuralSample': ('state', 'measured_value', 'notes'), 'StructuralParameterRange': ('notes',), 'StructuralSourceStudy': ('notes',), 'StructuralSizePoint': ('notes',)}


def _follow(cname, rows):
    """computed fields follow the code at each boot, entered ones do not"""
    return [dict(r, _converge=tuple(k for k in r if k not in ('name', 'is_prior', 'provenance_id') + _ENTERED[cname])) for r in rows]


def structural_shelving_seed_pairs():
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from shelving.custom import case_studies as c
    from shelving.objects.shelving.StructuralCaseStudy import StructuralCaseStudy
    from shelving.objects.shelving.StructuralParameterRange import StructuralParameterRange
    from shelving.objects.shelving.StructuralSample import StructuralSample
    from shelving.objects.shelving.StructuralSizePoint import StructuralSizePoint
    from shelving.objects.shelving.StructuralSourceStudy import StructuralSourceStudy
    from shelving.custom.structural_size_points import SIZE_POINTS
    from shelving.structural_shelving_page import SEED_STRUCTURAL_SHELVING_PAGE_DISPLAYS
    return [('AnalysisDefinition', AnalysisDefinition, [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_STRUCTURAL_SHELVING_ANALYSES]), ('SolutionDefinition', SolutionDefinition, [dict(r, _converge=('definition', 'contract_json')) for r in SEED_STRUCTURAL_SHELVING_SOLUTIONS]),
            ('StructuralCaseStudy', StructuralCaseStudy, _follow('StructuralCaseStudy', c.case_rows())), ('StructuralSample', StructuralSample, _follow('StructuralSample', c.sample_rows())), ('StructuralParameterRange', StructuralParameterRange, _follow('StructuralParameterRange', c.range_rows())),
            ('StructuralSourceStudy', StructuralSourceStudy, _follow('StructuralSourceStudy', c.source_rows())),
            ('StructuralSizePoint', StructuralSizePoint, _follow('StructuralSizePoint', SIZE_POINTS)),
            ('DisplayDefinition', DisplayDefinition, SEED_STRUCTURAL_SHELVING_PAGE_DISPLAYS)]
