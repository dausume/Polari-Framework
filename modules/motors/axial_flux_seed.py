"""
@module motors.axial_flux_seed

Arc axf (axf-2): the coreless dual-rotor axial-flux designs (MotorDesignDefinition rows), their physics as
EquationDefinition rows, and the card analyses + direct-invocation solutions. Cards are DERIVED state
(MotorModelEntry rows written by the analyses), never seeded.

Sources (D-axf-1 revised 2026-12-13: Dustin asserted CC BY-SA 4.0 for the OSE axial-flux sources that carry no
listed licence; sources with their own listed licence keep it):
- Michel Dhoore / Open Source Ecology, Axial Flux Motor v1909, FreeCAD parts, gitlab.com/mi_shell/ose_freecad_models
  @ 76cfc994 (dimensions read from the part sketches; plan MECH_AXIS_SPECS_PLAN.md §12c).
- Dirk, "Dirk's Electric Motor", OSE wiki (CC BY-SA 4.0 / GPLv3 / DIN SPEC 3105): 0.2 mm wire, N50 magnets,
  30 W stack.
- Richard Randazzo, 3d Printed Axial Flux BLDC Motor (2020), github.com/dazzor/3dPrintedAxialFluxMotor @ 2ef1a8a3:
  4 magnets : 3 coils, N32 1/2 x 1/4 in magnets, 28 AWG x 26 ft per coil, ~1 mm gap each side, tested at 12 V.
"""
import json

from polariApiServer.equationDefinition import EquationDefinition
from polariApiServer.solutionDefinition import SolutionDefinition
from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import AnalysisDefinition

from motors.custom.axf_equations import SEED_AXF_EQUATION_ROWS
from motors.objects.motor.MotorDesignDefinition import MotorDesignDefinition

PROV = 'axf-2'
PLA_LIMIT = ('PLA body: glass transition 60-65 C (Wikipedia "Polylactic acid", CC BY-SA 4.0) less a 10 K margin; '
             'the winding sits in printed plates')

#: v1909's mechanical parts as its FreeCAD files draw them (gitlab mi_shell/ose_freecad_models, af_motor_v1909_main,
#: read 2026-12-16: pad lengths and sketch radii from each .fcstd, cylinder radii and extents from the ordered-part
#: STEP files). Diameters mm. The files are parts only: v1909 has no assembly file, so the ORDER of the parts along
#: the shaft is not drawn and is not stated here (axial_arrangement 'not drawn').
V1909_MECHANICAL = {
    'source': 'Michel Dhoore v1909 FreeCAD parts (casing/, rotor/, stator/, rotor/fan/, ordered_parts/metric/)',
    'shaft': {'d_mm': 12.0, 'basis': 'the bearing, collar and steel rotor plate bores are all 12 mm', 'length_mm': None,
              'length_note': 'cut from the 300 mm rod; the length is not derived (positions along the shaft are not '
                             'drawn)',
              'tolerance_class': 'h6', 'part_ref': 'rod-12-L300',
              'decision': 'mech rod-12-L300, 12 h6 (the owner, 2026-12-16)'},
    'bearings': {'count': 2, 'designation': '6001', 'd_mm': 12.0, 'D_mm': 28.0, 'B_mm': 8.0,
                 'source': 'ordered_parts/metric/ball_bearing_12x28x8mm.STEP (McMaster 5972K323: R6 / R14, 8 wide)',
                 'inner_land_d_mm': 18.242, 'outer_ring_id_mm': 21.758, 'sealing': 'open (no shield in the model)',
                 'model_basis': 'cylinders R9.121 (inner ring land) and R10.879 (outer ring bore) of the same STEP'},
    'bearing_seat': {'part': 'bearing_plate', 'bore_d_mm': 28.0, 'seat_length_mm': 7.0,
                     'source': 'bearing_plate.fcstd: plate R42 / R14 x 4 + bearing_rim R14 / R18 x 3 (no shoulder)',
                     'made_by': 'print',
                     # design options (knobs): kept side by side, never applied until a design selects one
                     'selected_option': 'ream-h7',
                     'default_decision': 'ream-h7 with the shoulder is the default (the owner, 2026-12-16: "make it '
                                         'default to something so it does not fail"); the compound stays an option',
                     'options': [
                         {'key': 'ream-h7', 'label': 'print the bore undersize, ream it to 28 H7',
                          'tolerance_class': 'H7', 'tool': 'reamer 28 H7',
                          'axial_stop': 'printed shoulder on each plate\'s inner face, bore Da max 26 less the level '
                                        'tolerance (25.8 FDM, 25.95 resin; Schaeffler / NTN / NSK 6001 data)',
                          'axial_stop_note': 'the v1909 bearing plate has no shoulder; an H7 seat is a slip fit and '
                                             'holds the ring radially only'},
                         {'key': 'retaining-compound', 'label': 'clearance seat, the bearing bonded with a retaining '
                                                                'compound',
                          'compound': 'LOCTITE 638', 'max_bond_gap_mm': 0.25,
                          'gap_basis': 'LOCTITE 638 TDS: designed for cylindrical fits where bond gaps can approach '
                                       '0.25 mm (read as the radial bondline)',
                          'plastics': 'LOCTITE 603 / 638 / 641 TDS: not normally recommended on plastics '
                                      '(thermoplastics may stress-crack); 638 cures between close-fitting metal '
                                      'surfaces - confirm by trial on the printed seat',
                          'sources': {'LOCTITE-638-en_GL.pdf': '97faf38d72c32704eef9602e9d18335317597b8408ab6d2039881a45ce43d13a',
                                      'LOCTITE-603-en_GL.pdf': '4bca2e52549fb93f221c5826af6c2cd195c4e5e8a862ae71e96cc04db26a5329',
                                      'LOCTITE-641-en_GL.pdf': '6a9ea4cb8de3b5c4cb39b2f467e4e894cbc56ef59da22b41f591211838d1bbf8'},
                          'source_url': 'https://datasheets.tdx.henkel.com/'}],
                     'options_decision': 'both kept as design options (the owner, 2026-12-16)'},
    'axial_retention': {'kind': 'set-screw-collar', 'collar_bore_mm': 12.0, 'collar_od_mm': 22.0,
                        'collar_width_mm': 12.0, 'set_screw': 'M6',
                        'source': 'ordered_parts/metric/shaft_collar_12_mm.STEP (McMaster 57485K69: R6 / R11 x 12, '
                                  'a R3 set-screw hole)',
                        'decision': 'set-screw collars kept (the owner, 2026-12-16: more secure than printed spacer '
                                    'tubes; v1909 itself orders them); four of them',
                        'count': 4,
                        'spacer': {'bore_mm': 12.0, 'od_mm': 15.0, 'at': 'between each outboard collar and its bearing',
                                   'basis': 'OD inside da min 14 .. the tightest da max 15.5 (Schaeffler / NTN / NSK '
                                            '6001); the 22 mm collar alone reaches the outer ring bore 21.758',
                                   'decision': 'default (the owner, 2026-12-16)'},
                        'placement': [{'at': 'outboard of bearing A', 'role': 'locates the shaft on bearing A\'s inner '
                                                                          'ring'},
                                      {'at': 'rotor A fan core', 'role': 'holds rotor A; sets gap A'},
                                      {'at': 'rotor B fan core', 'role': 'holds rotor B; sets gap B'},
                                      {'at': 'outboard of bearing B', 'role': 'locates the shaft on bearing B\'s inner '
                                                                          'ring'}]},
    'rotor_mount': {'kind': 'rotor plate bolted to a fan core around a collar', 'fan_core_length_mm': 12.0,
                    'screws': 5, 'source': 'fan_core.FCStd: pad 12, five R0.8 holes on R16, a R3.15 collar-screw '
                                           'access hole; rotor plates: five attach holes on R16'},
    'rotor': {'od_mm': 70.0, 'bore_d_mm': {'steel': 12.0, 'printed': 12.3},
              'source': 'rotor_plate_metal: R35 / R6 x 1; rotor_plate_plastic_3mm: R35 / R6.15 x 3'},
    'stator': {'od_mm': 82.0, 'bore_d_mm': 28.0, 'source': 'stator_plate_front / _back: R41 / R14'},
    'casing': {'od_mm': 84.0, 'bore_d_mm': 72.0, 'spacer_t_mm': 16.0, 'lip': {'id_mm': 82.0, 'od_mm': 84.0, 't_mm': 5.0},
               'shims_mm': [1.0, 2.0], 'plate_t_mm': 4.0,
               'source': 'bearing_plate_spacer: R36 / R42 x 16 + rim R41 / R42 x 5; spacer_thin_1mm / _2mm'},
    'axial_arrangement': {
        'order': ['collar (outboard A)', 'bearing A in bearing plate A', 'rotor A on its fan core + collar',
                  'stator (in the casing spacer lip)', 'rotor B on its fan core + collar',
                  'bearing B in bearing plate B', 'collar (outboard B)'],
        'positions': 'not drawn',
        'basis': 'the order follows from the four-collar placement (the owner, 2026-12-16) and v1909\'s parts; the '
                 'positions along the shaft are set at assembly'},
}

SEED_AXF_DESIGNS = [
    {'name': 'axf-v1909-n50-2ph',
     'display_name': 'OSE axial flux v1909 (Michel Dhoore geometry), two-phase, model',
     'description': 'Michel Dhoore\'s v1909 as drawn: two 70 mm rotors of 1 mm steel each holding ten 9/16 x 1/8 '
                    'in disc magnets on a 26 mm radius; a 6.4 mm stator of two printed plates, each with ten air-core '
                    'coils, the plates turned 18 deg (90 electrical deg) apart: one phase per plate. Wire 0.2 mm as '
                    'in Dirk\'s build.',
     'motor_kind': 'axial-flux-pm', 'topology': 'axial-dual-rotor-coreless', 'ladder_rung': 'M3', 'tolerance_tier': 'T1',
     'params_json': json.dumps({
         'magnets_per_rotor': 10, 'magnet_d_mm': 14.2875, 'magnet_h_mm': 3.175, 'magnet_pitch_radius_mm': 26.0,
         'magnet_material': 'opt-ndfeb', 'magnet_grade': 'N50 (Dirk; Michel\'s grade unstated)',
         'back_iron_t_mm': 1.0, 'back_iron_material': 'opt-electrical-steel', 'back_iron_width_mm': 14.2875,
         'rotor_disc_d_mm': 70.0, 'rotor_plate_t_mm': 3.0,
         'gap_mm': 1.0, 'stator_axial_mm': 6.4, 'stator_d_mm': 82.0,
         'coil_sets': [{'count': 10, 'start_deg': 0.0, 'phase': 'A'}, {'count': 10, 'start_deg': 18.0, 'phase': 'B'}],
         'coil_od_mm': 15.3, 'coil_id_mm': 4.3, 'coil_axial_mm': 3.0, 'coil_pitch_radius_mm': 26.0,
         'wire_d_mm': 0.2, 'fill': 0.5,
         't_winding_max_c': 50.0, 't_winding_max_basis': PLA_LIMIT, 'h_w_m2k': 10.0,
         'h_basis': 'assumed natural convection, low end (v1909 has a fan, so this is conservative)',
         'casing_parts': [{'od_mm': 84, 'id_mm': 14, 't_mm': 4, 'count': 2},
                          {'od_mm': 84, 'id_mm': 72, 't_mm': 16, 'count': 1}],
         'casing_axial_mm': 8.0,
         'read_from': {'rotor': 'af_motor_v1909_rotor_plate_metal / _plastic_3mm: R35, bore R6 (12 mm; the printed '
                                'plate R6.15), 10 pockets R7.65 '
                                'at 26', 'magnets': 'ordered_parts magnetic_disc_1_8inch__9_16inch',
                       'stator': 'stator_plate_front / _back: R41, 10 pockets R7.65 at 26, Pad 3.0 / 3.4, front '
                                 'Pad001 6.4, pattern offset 0.314 rad', 'coil_inner': 'R2.15 in stator Sketch001 '
                                                                                        '(read as the coil hole)',
                       'casing': 'bearing_plate R42 x 4, spacer R42/R36 x 16'},
         'mechanical': V1909_MECHANICAL,
         'assumed': ['gap 1 mm each side (not drawn; Randazzo states ~1 mm)', 'fill 0.5 (hand winding)',
                     'coil inner radius 2.15 mm read from the stator sketch']}),
     'drive_json': json.dumps({'kind': '2-phase-bipolar', 'bus_v': 24.0, 't_ambient_c': 25.0,
                               'note': 'any two-phase stepper driver; 24 V assumed'}),
     'build_requirements_json': json.dumps({
         'tools': ['FDM printer (PLA)', '73 mm hole saw for the steel discs (Michel)', 'hand coil winder'],
         'materials': [{'ref': 'opt-ndfeb', 'note': '20 disc magnets 9/16 x 1/8 in, commercial or recycled only '
                                                     '(D-axf-3)'},
                       {'ref': 'opt-copper-magnet-wire', 'note': '0.2 mm enamelled'},
                       {'ref': 'steel sheet 1 mm', 'note': 'two rotor discs'},
                       {'ref': 'ball bearing 12x28x8', 'note': 'two'}],
         'skills': ['coil winding', 'magnet polarity layout'], 'rough_hours': 8}),
     'is_prior': True, 'provenance_id': PROV,
     'notes': 'Reference design 1 of arc axf. Geometry from Michel Dhoore / OSE v1909 (CC BY-SA 4.0 by Dustin\'s '
              'assertion); wire from Dirk\'s page (CC BY-SA 4.0). Two-phase reading: plates offset 18 deg = 90 '
              'electrical deg with 5 pole pairs.'},
    {'name': 'axf-r4to3-n32-3ph',
     'display_name': 'Coreless axial flux at Randazzo\'s 4:3 ratio, 12 magnets / 9 coils, three-phase, model',
     'description': 'Our design at Richard Randazzo\'s magnet-to-coil ratio (4:3) with his magnets (N32 1/2 x 1/4 '
                    'in), wire (28 AWG, 26 ft per coil) and gap (~1 mm a side), on printed rotors with no back '
                    'iron (none stated in his build). The count, radius and coil size are ours.',
     'motor_kind': 'axial-flux-pm', 'topology': 'axial-dual-rotor-coreless', 'ladder_rung': 'M3', 'tolerance_tier': 'T1',
     'params_json': json.dumps({
         'magnets_per_rotor': 12, 'magnet_d_mm': 12.7, 'magnet_h_mm': 6.35, 'magnet_pitch_radius_mm': 31.5,
         'magnet_material': 'opt-ndfeb', 'magnet_grade': 'N32 (Randazzo), the lowest common grade',
         'back_iron_t_mm': 0.0, 'rotor_disc_d_mm': 84.0, 'rotor_plate_t_mm': 8.0,
         'gap_mm': 1.0, 'stator_axial_mm': 6.0, 'stator_d_mm': 100.0,
         'coils': 9, 'coil_od_mm': 20.0, 'coil_id_mm': 7.0, 'coil_axial_mm': 6.0, 'coil_pitch_radius_mm': 31.5,
         'wire_awg': 28, 'coil_wire_m': 7.92,
         't_winding_max_c': 50.0, 't_winding_max_basis': PLA_LIMIT, 'h_w_m2k': 10.0,
         'h_basis': 'assumed natural convection, low end',
         'casing_parts': [{'od_mm': 100, 'id_mm': 22, 't_mm': 4, 'count': 2}], 'casing_axial_mm': 10.0,
         'assumed': ['12 magnets / 9 coils, 31.5 mm radius, 20 / 7 mm coils, 6 mm stator (ours)',
                     'no back iron (none stated)']}),
     'drive_json': json.dumps({'kind': '3-phase-sinusoidal', 'bus_v': 12.0, 't_ambient_c': 25.0,
                               'note': 'Randazzo tested on 12 V lithium; hall-sensed BLDC controller'}),
     'build_requirements_json': json.dumps({
         'tools': ['FDM printer (PLA)', 'drill-driven coil winder with printed bobbins'],
         'materials': [{'ref': 'opt-ndfeb', 'note': '24 magnets N32 1/2 x 1/4 in (D-axf-3)'},
                       {'ref': 'opt-copper-magnet-wire', 'note': '28 AWG, 9 x 26 ft'},
                       {'ref': '8 mm shaft, 22 mm OD bearings', 'note': 'Randazzo'}],
         'skills': ['coil winding', 'hall sensor placement'], 'rough_hours': 10}),
     'is_prior': True, 'provenance_id': PROV,
     'notes': 'Reference design 2 of arc axf: ratio, magnets, wire and gap from Randazzo (2020, CC BY-SA 4.0 by '
              'Dustin\'s assertion); everything else ours (D-axf-4).'},
]

SEED_AXF_DESIGNS.insert(1, {'name': 'axf-v1909-iron3-2ph',
     'display_name': 'v1909 with 3.2 mm steel rotor discs (our fix), two-phase, model',
     'description': 'axf-v1909-n50-2ph with the rotor discs thickened from 1 mm to 3.2 mm, the thickness the model '
                    'says keeps the back iron below 80 % of saturation; everything else as v1909. Ours (D-axf-4).',
     'motor_kind': 'axial-flux-pm', 'topology': 'axial-dual-rotor-coreless', 'ladder_rung': 'M3', 'tolerance_tier': 'T1',
     'params_json': json.dumps(dict(json.loads(SEED_AXF_DESIGNS[0]['params_json']), back_iron_t_mm=3.2,
                                    assumed=['as axf-v1909-n50-2ph', 'disc thickness 3.2 mm (ours)'])),
     'drive_json': SEED_AXF_DESIGNS[0]['drive_json'],
     'build_requirements_json': SEED_AXF_DESIGNS[0]['build_requirements_json'],
     'is_prior': True, 'provenance_id': PROV,
     'notes': 'Variant of reference design 1: the saturation fix the model proposes, to be confirmed by axf-3 (FEM '
              'with saturating steel) and a test.'})

for _nm, _mat, _grade, _dn, _note in (
        ('axf-ferrite-sintered-2ph', 'opt-sintered-hexaferrite', 'sintered Sr/Ba hexaferrite (commercial, abundant '
         'elements)', 'v1909 envelope, sintered ferrite discs, two-phase, model',
         'axf-4: magnet-light route 1. Ferrite is made from abundant iron and strontium or barium oxides (D-orl '
         'localizable family); bought sintered today.'),
        ('axf-ferrite-bonded-2ph', 'opt-bonded-hexaferrite-geopolymer', 'hexaferrite bonded in geopolymer (our recipe '
         'route, untested matrix)', 'v1909 envelope, our bonded ferrite discs, two-phase, model',
         'axf-4: magnet-light route 2, fully localizable: our bonded hexaferrite recipe. Remanence is the '
         'literature order for bonded magnets; our matrix is untested.')):
    SEED_AXF_DESIGNS.append({
        'name': _nm, 'display_name': _dn,
        'description': 'Michel Dhoore\'s v1909 envelope (70 mm rotors, ten poles on 26 mm, two-phase plates) with 6 mm '
                       'thick ferrite discs in place of 1/8 in NdFeB and 3.2 mm steel discs. Ours (D-axf-4).',
        'motor_kind': 'axial-flux-pm', 'topology': 'axial-dual-rotor-coreless', 'ladder_rung': 'M3', 'tolerance_tier': 'T1',
        'params_json': json.dumps(dict(json.loads(SEED_AXF_DESIGNS[0]['params_json']), magnet_material=_mat,
                                       magnet_grade=_grade, magnet_h_mm=6.0, rotor_plate_t_mm=6.0,
                                       back_iron_t_mm=3.2,
                                       assumed=['as axf-v1909-n50-2ph', '6 mm ferrite discs, 3.2 mm steel (ours)',
                                                'no demagnetisation check: ferrite\'s low coercivity must be '
                                                'checked before building'])),
        'drive_json': SEED_AXF_DESIGNS[0]['drive_json'],
        'build_requirements_json': SEED_AXF_DESIGNS[0]['build_requirements_json'].replace(
            '20 disc magnets 9/16 x 1/8 in, commercial or recycled only (D-axf-3)', '20 ferrite discs 9/16 x 6 mm'),
        'is_prior': True, 'provenance_id': 'axf-4', 'notes': _note})

# axf-5: the magnet-free axial-flux switched reluctance motor (ours, D-axf-4), on the v1909 radius for comparison
SEED_AXF_DESIGNS.append({
    'name': 'axf-srm-6s4r-steel', 'display_name': 'Axial-flux SRM 6/4, steel teeth and segments, model',
    'description': 'Magnet-free: two low-carbon steel stator discs with six wedge teeth each (three phases, one coil '
                   'per tooth) and four steel rotor segments in a printed hub between them; flux crosses both gaps '
                   'axially. Teeth on the v1909 radius band (18-34 mm) so the cards compare. Ours (D-axf-4).',
    'motor_kind': 'axial-flux-reluctance', 'topology': 'axial-dual-stator', 'ladder_rung': 'M3', 'tolerance_tier': 'T1',
    'params_json': json.dumps(dict(
        stator_teeth=6, rotor_segments=4, phases=3, tooth_ri_mm=18.0, tooth_ro_mm=34.0, tooth_arc_deg=32.0,
        segment_arc_deg=36.0, tooth_axial_mm=10.0, back_disc_mm=6.0, gap_mm=0.5, segment_axial_mm=8.0,
        wire_awg=24, fill=0.5, steel_bh='frohlich-iron', steel_mu_ri=1000.0, t_winding_max_c=50.0,
        t_winding_max_basis='PLA coil formers and hub (as axf-2)', h_w_m2k=10.0, stator_d_mm=80.0,
        assumed=['low-carbon steel teeth, discs and segments (MODEL B-H curve)', '0.5 mm gaps each side',
                 'wedge teeth so the coil window is set at the inner radius'])),
    'drive_json': json.dumps({'bus_v': 24.0, 'kind': 'srm-asymmetric-half-bridge', 't_ambient_c': 25.0}),
    'build_requirements_json': json.dumps({
        'tools': ['hacksaw or bandsaw + file for steel wedge teeth', 'drill press', 'FDM printer (hub, coil formers)',
                  'SRM converter: 3 asymmetric half bridges + rotor position sensing'],
        'materials': [{'ref': 'low-carbon steel plate', 'note': 'two 6 mm back discs, 12 teeth, 4 segments'},
                      {'ref': 'magnet-wire-copper', 'note': '12 tooth coils, AWG 24'}],
        'skills': ['steel cutting and filing', 'winding x12', 'converter setup'], 'rough_hours': 30}),
    'is_prior': True, 'provenance_id': 'axf-5',
    'notes': 'axf-5: no magnets, so no rare or commercial magnet material at all; gives NO shorted-winding braking.'})


# arc mrg (mrg-3): the same SRM with LAMINATED steel, so the eddy edge moves up. Sheets are oriented with their
# normal RADIAL, so all in-plane flux (axial in teeth and segments, circumferential in the back discs) runs along
# them: a tape-wound back ring (strip wound as a spiral), teeth and segments as radially stacked strip packs. The
# stacking factor is a KNOB (hand-stacked, varnished or oxidised strip): unmeasured.
def _srm_laminated(name, display, sheet_mm, bh, k_stack, mu_ri, steel_note, material, extra_note):
    base = json.loads([d for d in SEED_AXF_DESIGNS if d['name'] == 'axf-srm-6s4r-steel'][0]['params_json'])
    P = dict(base, steel_bh=bh, steel_lamination_mm=sheet_mm, steel_stacking_factor=k_stack,
             steel_stacking_basis='knob: hand-stacked, insulated strip, unmeasured',
             assumed=[steel_note, '%.2f mm sheet, stacking factor %.2f (knob, unmeasured)' % (sheet_mm, k_stack),
                      'sheets oriented with a radial normal (flux along the sheets everywhere in the section)',
                      'tooth-to-ring butt joints add a parasitic gap that is NOT modelled', '0.5 mm gaps each side'])
    if mu_ri:
        P['steel_mu_ri'] = mu_ri
    else:
        P.pop('steel_mu_ri', None)
    return {
        'name': name, 'display_name': display,
        'description': 'axf-srm-6s4r-steel with laminated steel (arc mrg, mrg-3): a tape-wound back ring per stator, '
                       'teeth and rotor segments as radially stacked strip packs. ' + extra_note,
        'motor_kind': 'axial-flux-reluctance', 'topology': 'axial-dual-stator', 'ladder_rung': 'M3', 'tolerance_tier': 'T1',
        'params_json': json.dumps(P),
        'drive_json': json.dumps({'bus_v': 24.0, 'kind': 'srm-asymmetric-half-bridge', 't_ambient_c': 25.0}),
        'build_requirements_json': json.dumps({
            'tools': ['tin snips or a printed strip-slitting jig + utility knife for sheet', 'printed winding mandrel '
                      '+ crank for the tape-wound back ring', 'printed stacking jigs for tooth and segment packs',
                      'FDM printer (hub, coil formers, jigs)', 'SRM converter: 3 asymmetric half bridges + rotor '
                      'position sensing'],
            'materials': [{'ref': material, 'note': '%.2f mm strip: 2 back rings, 12 tooth packs, 4 segment packs' %
                           sheet_mm},
                          {'ref': 'interlaminar insulation', 'note': 'shellac or oxide layer between strips (open, '
                           'bio-based option); its thickness sets the stacking factor'},
                          {'ref': 'magnet-wire-copper', 'note': '12 tooth coils, AWG 24'}],
            'skills': ['strip slitting', 'tape winding', 'stack gluing', 'winding x12', 'converter setup'],
            'rough_hours': 40}),
        'is_prior': True, 'provenance_id': 'mrg-3',
        'notes': 'mrg-3: laminated successor named by the solid SRM card\'s eddy edge.'}


SEED_AXF_DESIGNS += [
    _srm_laminated('axf-srm-6s4r-lam05-mild', 'Axial-flux SRM 6/4, laminated mild steel 0.5 mm, model', 0.5,
                   'frohlich-iron', 0.9, 1000.0, 'low-carbon steel sheet (MODEL B-H curve, mu_ri 1000 assumed)',
                   'low-carbon steel sheet 0.5 mm', 'Open route: ordinary low-carbon sheet, no electrical steel.'),
    _srm_laminated('axf-srm-6s4r-lam025-mild', 'Axial-flux SRM 6/4, laminated mild steel 0.25 mm shim, model', 0.25,
                   'frohlich-iron', 0.85, 1000.0, 'low-carbon steel shim (MODEL B-H curve, mu_ri 1000 assumed)',
                   'low-carbon steel shim 0.25 mm', 'Open route: shim stock; thinner sheet, more insulation layers.'),
    _srm_laminated('axf-srm-6s4r-lam05-m400', 'Axial-flux SRM 6/4, laminated M400-50A 0.5 mm, model', 0.5,
                   'M400-50A', 0.95, None, 'non-oriented electrical steel M400-50A (pyleecan curve, Apache-2.0)',
                   'electrical steel M400-50A 0.5 mm', 'Commercial electrical steel (D-mbl-7: motors may use '
                   'commercial material with no open alternative); its silicon raises the resistivity about 4x.'),
]

# arc mrg (mrg-3t + mrg-3b): the laminated SRM with the AlN cooling path and the waveform curve (D-mrg-16)
_lam = dict(next(d for d in SEED_AXF_DESIGNS if d['name'] == 'axf-srm-6s4r-lam05-mild'))
_P = json.loads(_lam['params_json'])
_P.update(curve_model='waveform', thermal_path={
    'potting': 'aln-epoxy-52', 'former': 'aln', 'former_wall_mm': 0.5, 'bond': 'aln-epoxy-52', 'bond_mm': 0.1,
    'sink': {'material': 'al-6061', 'fin_h_mm': 15, 'fin_t_mm': 1.5, 'fin_pitch_mm': 5}, 'air_speed_m_s': 3.0})
_P['assumed'] = list(_P['assumed']) + ['AlN ceramic formers, AlN-filled epoxy potting (52 vol %), finned Al-6061 '
                                       'plates on both stator faces, fan 3 m/s (D-mrg-16)']
SEED_AXF_DESIGNS.append(dict(
    _lam, name='axf-srm-6s4r-lam05-mild-aln', display_name='Axial-flux SRM 6/4, laminated mild steel, AlN-cooled, '
                                                           'fins + fan, model',
    description='axf-srm-6s4r-lam05-mild with the D-mrg-16 cooling path (AlN formers, AlN-epoxy potting, finned '
                'aluminium plates, fan) and the current-waveform torque-speed curve (mrg-3b).',
    params_json=json.dumps(_P), provenance_id='mrg-3b',
    notes='mrg-3t + mrg-3b showcase: a winding temperature sensor must derate to the fan-failed rating.'))

_ANALYSES = (
    ('motors-axf-pm-card', 'axf_pm_card',
     {'design': "a MotorDesignDefinition of topology 'axial-dual-rotor-coreless' (default axf-v1909-n50-2ph)",
      'bus_v': 'drive bus voltage override, V', 'h_w_m2k': 'cooling coefficient override, W/m2K',
      'fem': "'yes' (default) corrects saturating back iron with the 2-D FEM (axf-3); 'no' = analytic bounds only",
      'bh': "steel B-H curve for the FEM: 'frohlich-iron' (default, MODEL) or 'M400-50A'",
      'mu_ri': 'initial relative permeability for frohlich-iron (default 1000, assumed)',
      'write': "'yes' writes / updates the MotorModelEntry row"},
     'Coreless dual-rotor axial-flux PM motor card from first principles: field (loop + image engine, checked '
     'against the closed form), flux linkage, torque constant, winding R and L, thermal rating, torque-speed curve, '
     'back-iron saturation and rotor pull. MODEL, NOT MEASURED.'),
    ('motors-axf-pm-cards', 'axf_pm_cards',
     {'write': "'yes' writes a MotorModelEntry per design", 'fem': "'yes' (default) / 'no': as motors-axf-pm-card"},
     'The model card of every coreless axial-flux design (refusals listed).'),
)
_ANALYSES += (
    ('motors-axf-test-plan', 'motors.custom.axf_tests:axf_test_plan',
     {'design': "an axial-flux MotorDesignDefinition, PM or SRM (default axf-v1909-n50-2ph)"},
     'Writes the four low-tech tests that let a model card leave model-not-measured (back-EMF with a drill and a '
     'multimeter, resistance, holding torque with a lever and a luggage scale, temperature rise) as planned '
     'MotorVerificationRun rows with the card\'s predictions, and compares any measured runs (+-15 %).'),
)
_ANALYSES += (
    ('motors-axf-srm-card', 'motors.custom.axf_srm:axf_srm_card',
     {'design': 'an axial-dual-stator SRM MotorDesignDefinition (default axf-srm-6s4r-steel)',
      'bus_v': 'drive bus voltage override, V', 'h_w_m2k': 'cooling coefficient override, W/m2K',
      'write': "'yes' writes / updates the MotorModelEntry row",
      'curve_model': "'waveform' runs the current-waveform simulation (mrg-3b) for the torque-speed curve; default "
                     "the design's curve_model or flat-top"},
     'Magnet-free axial-flux switched reluctance motor card (axf-5): aligned and unaligned flux linkage from the '
     'saturating planar FEM, stroke-mean torque from the co-energy loop, rated current from cooling, base speed and '
     'single-pulse fall-off. Records that it gives no shorted-winding braking and no unpowered holding.'),
)
_ANALYSES += (
    ('motors-axf-regime-check', 'motors.custom.axf_regimes:axf_regime_check',
     {'design': 'an axial-flux MotorDesignDefinition, PM or SRM (default axf-v1909-n50-2ph)'},
     'Checks a model card against the physics-model registry (arc mrg): skin and proximity effect, core '
     'permeability, saturation, eddy diffusion, hot resistance, coil Biot number, fringing, winding tolerance; each '
     'with its regime number, band, activation and whether the card already applies the successor, needs it, or '
     'leaves a named gap.'),
)
_ANALYSES += (
    ('motors-axf-sensitivity', 'motors.custom.axf_sensitivity:axf_sensitivity',
     {'design': 'an axial-flux MotorDesignDefinition, PM or SRM (default axf-v1909-n50-2ph)',
      'params': 'comma list of design params (default: the manufacturing levers for the topology)',
      'output': 'card output to rank on (default holding_torque_nm; also rated_current_a, mass_kg, top_speed_rps)',
      'step': 'relative step for central differences (default 0.02)', 'check': "'yes' repeats at 2.5 x the step"},
     'Local log-sensitivities d ln y / d ln x of a model card to its design parameters, ranked, each named with the '
     'manufacturing lever it stands for (gap -> precision, fill -> winding method, plate thickness -> resin / bladed '
     'plates, lamination -> sheet stacking). Says which manufacturing improvement pays first (arc mrg, D-mrg-11).'),
)
_ANALYSES += (
    ('motors-axf-level-bands', 'motors.custom.axf_levels:axf_level_bands',
     {'design': 'an axial-flux MotorDesignDefinition, PM or SRM (default axf-v1909-iron3-2ph)',
      'levels': 'comma list of P1-fdm, P1-resin, P2-bladed-fdm (default all)'},
     'The card as a min-max band per manufacturing level: each level\'s ManufacturingLimit dimensional_tol_mm is '
     'applied to the air gap (gap - t, gap + t), and the gap-tolerance and winding-position regimes are checked. A '
     'level whose limit is undetermined gives no band and an unknown regime (arc mrg, mrg-2).'),
)
_ANALYSES += (
    ('motors-axf-gap-stack', 'motors.custom.axf_gap_stack:axf_gap_stack',
     {'design': 'an axial-flux MotorDesignDefinition (default axf-v1909-n50-2ph)',
      'stack': 'the TolStack whose closing dimension is both gaps (default axf-v1909-n50-2ph:gap-pair)',
      'levels': 'comma list of P1-fdm, P1-resin, P2-bladed-fdm (default all)'},
     'The card as a band per manufacturing level with the air gap from a tolerance stack (tolerancing module): '
     'the parts that set the gap, each held to the level\'s tolerance, worst case and RSS, then holding torque at the '
     'smallest and largest gap. A level with an undetermined tolerance gives no band (arc gdt, gdt-4).'),
)
_ANALYSES += (
    ('motors-axf-assembly-check', 'motors.custom.axf_assembly:axf_assembly_check',
     {'design': 'an axial-flux MotorDesignDefinition (default: every design)'},
     'Can the design be put together: its stated mechanical parts (shaft, bearings and seats, set-screw collars, '
     'rotor mount, casing), the fits between them per manufacturing level (IS 5692 / IS 919-1 via tolerancing), '
     'radial rooms, and what sets the air gap. A design with no mechanical parts stated is unknown, never assumed '
     'buildable.'),
    ('motors-axf-mechanical-suggest', 'motors.custom.axf_mech_suggest:axf_mechanical_suggest',
     {'design': 'an axial-flux MotorDesignDefinition (default: every design)'},
     'A suggested mechanical kit for a design that states none: the bearing from the mech catalog that fits inside '
     'the design\'s free inner radius with v1909\'s 4 mm seat wall (a casing plate hole the design states is taken '
     'as its seat), the h6 rod of its bore, four set-screw collars and the two bearing-seat options; shown with what '
     'the assembly check would say if adopted. A knob: never written into the design.'),
)
_ANALYSES += (
    ('motors-axf-srm-field-study', 'motors.custom.axf_srm:axf_srm_field_study',
     {'design': 'axial-flux SRM MotorDesignDefinition',
      'current_a': 'phase current (default: the card rated current)',
      'write': "'yes' writes VTU + manifest files and FieldResultSet rows"},
     'Motor field views data (arc mfv, mfv-2): the phase-A section solved at the aligned and unaligned rotor '
     'positions with A_z (flux lines), B and |B|, H, mu_r (saturation), J_z and named regions (back discs, teeth, '
     'rotor segments, coil, air), on the unrolled-ring frame a renderer wraps round the motor (labelled: 2-D '
     'section at the mean radius).'),
    ('motors-axf-field-render', 'motors.custom.axf_field_render:axf_field_render',
     {'design': 'axial-flux SRM MotorDesignDefinition',
      'position': "'aligned' (default) or 'unaligned'",
      'blender': 'Blender program (default: the device tool lookup; needs 3.2+)',
      'stills': "'yes' also renders a still per layer"},
     'Motor field views rendered (arc mfv, mfv-8): the field result wrapped on the motor as a cutaway at the solved '
     'mean radius, one glb per layer (|B|, B axial, B circumferential, |H|, mu_r, J, regions, flux lines, B arrows, '
     'parts) for a Polari three.js page under the browser budget, plus Blender stills and colour bars; one '
     'MotorFieldRender row per asset and a FieldViewGroup.'),
    ('motors-axf-field-video-plan', 'motors.custom.axf_field_video:axf_field_video_plan',
     dict({'design': 'axial-flux SRM MotorDesignDefinition', 'position': "'aligned' (default) or 'unaligned'", 'preset': 'preview | standard | final | max (Workbench 540p .. Cycles 4K; textures 0.08 .. 0.02 mm)', 'layers': 'comma list of layers (default B_mag,B_axial,B_circ,mu_r,J_z,arrows_B)', 'seconds_per_layer': 'seconds of orbit per layer (default 6)', 'width': 'override', 'height': 'override', 'fps': 'override', 'engine': 'override: BLENDER_WORKBENCH | BLENDER_EEVEE | CYCLES', 'samples': 'override', 'texel_mm': 'override: texture texel size (finer = sharper, heavier)', 'orbit_deg': 'camera orbit sweep', 'max_hours': 'time allowance: longer estimates are not-recommended', 'blender': 'Blender program override', 'mode': "'orbit' (fixed-camera video, default) or 'view-grid' (navigable playback: full rings per elevation)", 'az_step_deg': 'view-grid azimuth step, divides 360 (default 5)', 'elevations_deg': 'view-grid ring elevations, comma list (default 10,30,55)'}, benchmark="'yes' renders 30 representative frames at these settings and assesses (default)"),
     'Recorded field video, PLAN + VIABILITY only (arc mfv, mfv-9): the chosen quality (preset or overrides) -> '
     'shots and batched segment jobs, a 30-frame benchmark on this device at exactly those settings, and the '
     'assessment (estimated hours with serial / ideal-parallel bounds and calibration, disk, RAM workers, status) '
     'in the existing RenderBenchmark / RenderAssessment rows. Renders nothing else.'),
    ('motors-axf-field-video-render', 'motors.custom.axf_field_video:axf_field_video_render', {'design': 'axial-flux SRM MotorDesignDefinition', 'position': "'aligned' (default) or 'unaligned'", 'preset': 'preview | standard | final | max (Workbench 540p .. Cycles 4K; textures 0.08 .. 0.02 mm)', 'layers': 'comma list of layers (default B_mag,B_axial,B_circ,mu_r,J_z,arrows_B)', 'seconds_per_layer': 'seconds of orbit per layer (default 6)', 'width': 'override', 'height': 'override', 'fps': 'override', 'engine': 'override: BLENDER_WORKBENCH | BLENDER_EEVEE | CYCLES', 'samples': 'override', 'texel_mm': 'override: texture texel size (finer = sharper, heavier)', 'orbit_deg': 'camera orbit sweep', 'max_hours': 'time allowance: longer estimates are not-recommended', 'blender': 'Blender program override', 'mode': "'orbit' (fixed-camera video, default) or 'view-grid' (navigable playback: full rings per elevation)", 'az_step_deg': 'view-grid azimuth step, divides 360 (default 5)', 'elevations_deg': 'view-grid ring elevations, comma list (default 10,30,55)'},
     'Recorded field video, RENDER (arc mfv, mfv-9): re-plans the same configuration, requires its feasible '
     'assessment, renders every segment as a batched Blender job (verified, retried, reused) and joins the H.264 '
     'video; a RenderRecordingJob row holds the manifest.'),
    ('motors-axf-srm-transient', 'motors.custom.axf_srm_transient:axf_srm_transient',
     {'design': 'axial-flux SRM MotorDesignDefinition',
      'speed_cmd_rps': "speed command (rev/s); default the card's waveform top speed, never past its valid edge",
      'gear_ratio': 'motor turns per output turn (default 1)', 'gear_eff': 'gearbox efficiency 0..1 (default 1)',
      'load_torque_out_nm': 'constant load torque at the output (N m)',
      'load_viscous_out': 'viscous drag at the output (N m per rad/s)',
      'load_inertia_out': 'inertia at the output (kg m^2)', 'friction_nm': 'bearing friction at the rotor (N m)',
      't_end_s': 'time limit (s, default 4)', 'write': "'yes' writes the series + MotorTransientRun row"},
     'SRM spin-up in time (arc mfv, mfv-12): the card\'s flux model per phase, angle-switched asymmetric half '
     'bridge with average current regulation, speed PI capped at the continuous-safe current for the speed, the '
     'gearbox abstracted as reflected load torque and inertia; runs from standstill until the speed settles. '
     'Writes the time series and a MotorTransientRun row. A model: gaps listed on the row.'),
    ('motors-axf-spinup-video', 'motors.custom.axf_spinup_video:axf_spinup_video',
     {'run': 'MotorTransientRun name', 'preset': 'preview | standard | final | max',
      'frames_per_stroke': 'frames per 30 deg stroke shown (default 8)',
      'max_frames': 'frame budget (default 1800): start + end strokes in full, the run-up sampled in time',
      'render': "'yes' renders when the assessment is feasible", 'max_hours': 'time allowance',
      'blender': 'Blender program override'},
     'Spin-up video of a MotorTransientRun (arc mfv, mfv-12b): rotor at the simulated angle, coils glowing with their '
     'phase current, current-direction chevrons, live speed / phase-current / torque panel; planned, benchmarked and '
     'assessed before rendering, batched like the field videos.'),
    ('motors-axf-steel-comparison', 'motors.custom.axf_steel_compare:axf_steel_comparison',
     {'base': 'axial-flux SRM MotorDesignDefinition (default axf-srm-6s4r-lam05-mild)',
      'n_speeds': 'matched speed points (default 5)'},
     'Documented commercial steel (M400-50A) vs a locally sourceable one (low-carbon mild steel) on the same SRM '
     'geometry, sheet, anneal, winding and cooling, at one matched current and matched speeds; every property '
     'carries its status (cited / model / proxy / extrapolated / missing); uncertainty and sourcing are reported '
     'separately and a lower-bound loss is never compared as complete (review 2026-12-15 item 4).'),
    ('motors-axf-variant-sweep', 'motors.custom.axf_variants:axf_variant_sweep',
     {'design': 'base axial-flux MotorDesignDefinition (default axf-srm-6s4r-lam05-mild)',
      'axes': 'comma list of variant axes to sweep (potting, former, cooling, steel, sheet; default all for the '
              'topology)',
      'options': "restrict options, e.g. 'potting=air|aln-epoxy-52;sheet=0.5|0.1'",
      'write': "'yes' writes MotorVariantRun rows and a MotorModelEntry per ok variant",
      'sweep': 'label for this sweep', 'limit': 'evaluate only the first N combinations'},
     'Every combination of design / material variant axes on a base motor design, each kept as a MotorVariantRun '
     'row (ok, unknown, refused, never dropped) with its card headline: holding torque, peak power and speed, the '
     'edge that ends its curve, fan-failed rating, mass and availability; ok variants get a MotorModelEntry so drive '
     'sizing can choose among all of them (arc mrg, mrg-3v).'),
    ('motors-axf-card', 'motors.custom.axf_page_reads:axf_card',
     {'design': 'axial-flux MotorDesignDefinition', 'write': "'yes' (default) stores it as the design's MotorModelEntry",
      'bus_v': 'bus voltage override', 'h_w_m2k': 'cooling coefficient override'},
     "One design's model card by the engine its topology needs: the PM card for the coreless dual-rotor designs, the "
     'SRM card for the dual-stator reluctance designs; stored as its MotorModelEntry (the motor page computes it from a '
     'row button).'),
    ('motors-axf-stored-card', 'motors.custom.axf_page_reads:axf_stored_card',
     {'design': 'axial-flux MotorDesignDefinition'},
     'The card a design already has (its MotorModelEntry): headline, validity, gaps and the torque-speed curve with '
     'the output power of each point (P = 2*pi*n*T). No engine runs, so a page can read it on every pick.'),
)
SEED_AXF_ANALYSES, SEED_AXF_SOLUTIONS = [], []
for _name, _fn, _params, _desc in _ANALYSES:
    SEED_AXF_ANALYSES.append(dict(name=_name, domain='motors', callable_ref=_fn if ':' in _fn else 'motors.custom.axial_flux:' + _fn,
                                  description=_desc, params_json=json.dumps(_params), enabled=True, is_prior=False,
                                  provenance_id=PROV, notes='arc axf: OSE axial-flux motors, model cards (D-axf-2/6)',
                                  _converge=('callable_ref', 'description', 'params_json')))
    _sol = _name.replace('motors-', 'motors-run-', 1)
    _graph = gb.solution(_sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                         gb.node('Call', 'AnalysisCall', {'analysis': _name,
                                                          'params': {p: gb.var_src(p) for p in _params},
                                                          'resultVariable': 'result'}, outs=[['Return']]),
                         gb.ret('Return', 'result'))
    SEED_AXF_SOLUTIONS.append(dict(name=_sol, function_name=_sol.replace('-', '_'), target_runtime='python_backend',
                                   definition=json.dumps(_graph), category='', _converge=('definition', 'contract_json'),
                                   contract_json=json.dumps({'description': _desc,
                                                             'inputs': [{'name': p, 'required': False,
                                                                         'description': d}
                                                                        for p, d in _params.items()],
                                                             'returns': [{'name': 'result',
                                                                          'description': 'the model card(s)'}],
                                                             'executionRights': 'invoker'})))

from motors.custom.axf_variants import SEED_AXF_VARIANT_AXES  # noqa: E402
from motors.objects.motor_variant.MotorVariantAxis import MotorVariantAxis  # noqa: E402

from motors.custom.motor_families import SEED_MOTOR_FAMILIES  # noqa: E402
from motors.objects.motor_variant.MotorFamilyDefinition import MotorFamilyDefinition  # noqa: E402

from motors.custom.motor_gangs import SEED_MOTOR_GANGS  # noqa: E402
from motors.objects.motor_variant.MotorGangDefinition import MotorGangDefinition  # noqa: E402

AXF_SEED_PAIRS = [('EquationDefinition', EquationDefinition, SEED_AXF_EQUATION_ROWS),
                  ('MotorGangDefinition', MotorGangDefinition,
                   [dict(r, _converge=('display_name', 'unit_design_json', 'interface_json', 'acceptance_json',
                                       'description', 'notes')) for r in SEED_MOTOR_GANGS]),
                  ('MotorFamilyDefinition', MotorFamilyDefinition,
                   [dict(r, _converge=('display_name', 't_winding_max_c', 'constraints_json', 'basis', 'description',
                                       'notes')) for r in SEED_MOTOR_FAMILIES]),
                  ('MotorVariantAxis', MotorVariantAxis,
                   [dict(r, _converge=('options_json', 'topologies_json', 'description')) for r in
                    SEED_AXF_VARIANT_AXES]),
                  ('MotorDesignDefinition', MotorDesignDefinition,
                   [dict(r, _converge=('params_json', 'drive_json', 'description', 'notes', 'motor_kind'))
                    for r in SEED_AXF_DESIGNS]),
                  ('AnalysisDefinition', AnalysisDefinition, SEED_AXF_ANALYSES),
                  ('SolutionDefinition', SolutionDefinition, SEED_AXF_SOLUTIONS)]
