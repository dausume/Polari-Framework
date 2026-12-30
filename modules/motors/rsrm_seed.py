"""
@module motors.rsrm_seed

Arc srx (Dustin 2026-12-22: "ensuring we have both radial and axial variants for the switch reluctance"): radial
6/4 switched-reluctance design rows beside the axial ones (motors.axial_flux_seed), in the SAME envelope so the cards
compare: 80 mm stator OD (the axial stator_d_mm), a 30 mm stack whose body with end turns (about 43 mm) matches the
axial body (41 mm), 0.5 mm gap (the axial gap), AWG 24, fill 0.5, PLA formers (50 C, family mfam-mpsrs), 24 V bus.
The same three steels as the axial set: solid low-carbon (model curve), 0.5 mm low-carbon laminations, 0.5 mm
M400-50A. Laminations stack axially (sheets in the r-theta plane): the in-plane flux runs along them everywhere,
the usual radial-machine stack (no tape winding needed).

Proportions (knobs, stated): split ratio rotor OD / stator OD 0.5 (the usual SRM range is about 0.4-0.6), stator
yoke 6 mm (the axial back disc), rotor pole depth 7 mm, 8 mm shaft, tooth arc 30 deg (= the 6/4 stroke, the
smallest the arc rule allows) and rotor arc 32 deg (>= the tooth arc).
Bases (MotorBaseSource rows): US3956678 (Byrne), US5545938, NASA Pillay SRM basics.

@consumers motors.stepper_seed (MOTORS_SEED_PAIRS), motors.rsrm_selftest
"""
import json
import math

PROV = 'srx-1'

BASE = dict(stator_teeth=6, rotor_poles=4, phases=3, stator_od_mm=80.0, stator_yoke_mm=6.0, rotor_od_mm=40.0,
            rotor_pole_depth_mm=7.0, shaft_d_mm=8.0, gap_mm=0.5, stack_mm=30.0, tooth_arc_deg=30.0,
            rotor_arc_deg=32.0, coil_clearance_mm=0.5, wire_awg=24, fill=0.5, t_winding_max_c=50.0,
            t_winding_max_basis='PLA coil formers (MPSRS, as the axial set)', h_w_m2k=10.0,
            proportions_basis='knobs: split ratio 0.5, yoke 6 mm, pole depth 7 mm, shaft 8 mm, arcs 30 / 32 deg '
                              '(rsrm_seed docstring)')


def _design(name, display, steel, extra_P, material, note, hours):
    P = dict(BASE, **extra_P)
    P['assumed'] = ['radial-sided (wedge) teeth and rotor poles of the stated arcs (log-polar section)', steel,
                    '0.5 mm air gap', 'steel shaft taken as air (conservative)']
    return dict(
        name=name, display_name=display,
        description='Magnet-free radial switched-reluctance motor: a %s stator ring with six inward teeth (three '
                    'phases, one coil per tooth) and a four-pole salient rotor inside it, in the axial SRM\'s envelope '
                    '(80 mm OD) so the two topologies compare. %s' % (steel, note),
        motor_kind='switched-reluctance', topology='radial-dual-salient', ladder_rung='M3', tolerance_tier='T1',
        params_json=json.dumps(P),
        drive_json=json.dumps({'bus_v': 24.0, 'kind': 'srm-asymmetric-half-bridge', 't_ambient_c': 25.0}),
        build_requirements_json=json.dumps({
            'tools': ['for laminations: a printed stacking jig + a profile template, tin snips / nibbler, file',
                      'drill press', 'FDM printer (coil bobbins, end caps)',
                      'SRM converter: 3 asymmetric half bridges + rotor position sensing'],
            'materials': [{'ref': material, 'note': 'stator ring with 6 teeth and a 4-pole rotor, 30 mm stack'},
                          {'ref': 'magnet-wire-copper', 'note': '6 tooth coils, AWG 24 (pre-wound on bobbins, slid '
                                                                'on the teeth)'}],
            'skills': ['sheet or bar cutting and filing', 'winding x6', 'converter setup'],
            'rough_hours': hours,
            'basis': 'rough_hours: knob (no cited build time), stated beside the axial rows\' 30 / 40'}),
        is_prior=True, provenance_id=PROV, notes='srx-1: radial SRM on the axial card pipeline.')


SEED_RSRM_DESIGNS = [
    _design('rsrm-6s4r-steel', 'Radial SRM 6/4, solid low-carbon steel, model',
            'solid low-carbon steel (MODEL B-H curve, mu_ri 1000 assumed)',
            dict(steel_bh='frohlich-iron', steel_mu_ri=1000.0), 'low-carbon steel bar / thick plate',
            'Solid steel: the eddy edge comes early (the card says where).', 30),
    _design('rsrm-6s4r-lam05-mild', 'Radial SRM 6/4, laminated mild steel 0.5 mm, model',
            'laminated low-carbon steel sheet 0.5 mm, stacking factor 0.90 (knob, unmeasured)',
            dict(steel_bh='frohlich-iron', steel_mu_ri=1000.0, steel_lamination_mm=0.5, steel_stacking_factor=0.9,
                 steel_stacking_basis='knob: hand-stacked, insulated sheet, unmeasured'),
            'low-carbon steel sheet 0.5 mm', 'Open route: ordinary low-carbon sheet, no electrical steel.', 40),
    _design('rsrm-6s4r-lam05-m400', 'Radial SRM 6/4, laminated M400-50A 0.5 mm, model',
            'laminated non-oriented electrical steel M400-50A 0.5 mm, stacking factor 0.95 (knob)',
            dict(steel_bh='M400-50A', steel_lamination_mm=0.5, steel_stacking_factor=0.95,
                 steel_stacking_basis='knob: hand-stacked, insulated sheet, unmeasured'),
            'electrical steel M400-50A 0.5 mm', 'Commercial electrical steel (D-mbl-7: motors may use commercial '
            'material with no open alternative).', 40),
]

#: (name, callable, params, description) for motor_design_campaign_seed._rows (AnalysisDefinition + SolutionDefinition)
RSRM_ANALYSES = [
    ('motors-rsrm-card', 'motors.custom.rsrm:rsrm_card',
     {'design': 'radial SRM MotorDesignDefinition (topology radial-dual-salient)',
      'bus_v': 'override the design bus voltage', 'h_w_m2k': 'override the cooling coefficient',
      'write': "'yes' (default) stores it as the design's MotorModelEntry",
      'curve_model': "'flat-top' (default) or 'waveform'"},
     'One radial switched-reluctance design\'s model card through the axial SRM card pipeline (winding fit, thermal '
     'rating, co-energy torque from the log-polar r-theta FEM, regime edges, losses, curve).')]


# ---- srx-5: M1's material route (cast geopolymer-ferrite, the linear core path of the card) on the radial card, at the
# rsrm envelope. NOT M1's own geometry: the M1 row (reluctance-6s4p-m1) predates the radial card and holds lumped
# values only (tooth area, saliency ratio), so its full geometry is not stated anywhere to copy. A variant, kept.
_GEO = _design('rsrm-6s4r-geoferrite', 'Radial SRM 6/4, cast geopolymer-ferrite core (M1 route), model',
               'cast geopolymer-ferrite composite core (opt-geopolymer-ferrite: mu_r 2.2, B_sat 0.21 T, literature '
               'estimates), linear', dict(core_material='opt-geopolymer-ferrite'), 'opt-geopolymer-ferrite',
               'M1\'s cast-core route, every material local: honestly feeble (mu_r ~2), the card says how feeble.', 20)
_GEO['build_requirements_json'] = json.dumps(dict(
    json.loads(_GEO['build_requirements_json']),
    tools=['printed moulds for the 6-tooth stator ring + the 4-pole rotor', 'drill press', 'FDM printer (coil '
           'bobbins, end caps)', 'SRM converter: 3 asymmetric half bridges + rotor position sensing'],
    skills=['casting (geopolymer)', 'winding x6', 'converter setup'],
    basis='rough_hours: knob (no cited build time); M1 states 12 h for its smaller machine'))
SEED_RSRM_DESIGNS.append(_GEO)


# ---- srx-2: the first hybrid, a doubly-salient PM motor (DSPM) on the radial SRM's stator -------------------------
#: US5304882 (Lipo & Liao, expired): the 6/4 SRM with two magnets in the stator yoke. Same stator, rotor, winding and
#: envelope as rsrm-6s4r-*, so the hybrid's gain over the pure SRM is read straight off the two cards. Magnet arc =
#: its tangential length (the magnetisation length) at the yoke's mean radius 37 mm: 6 mm -> 9.3 deg, 12 mm -> 18.6
#: deg (knobs; the slot is 30 deg). Both ferrite routes as rows (keep every variant): sintered (commercial-order or
#: the pottery-kiln sinter rung) and bonded in geopolymer (our recipe route, untested matrix).

def _dspm(name, display, magnet, arc_deg, steel_P, steel_note, material, note):
    P = dict(BASE, **steel_P)
    P.update(magnet_material=magnet, magnet_arc_deg=arc_deg,
             magnet_arc_basis='knob: tangential magnet length %.0f mm at the yoke mean radius 37 mm' % (
                 math.radians(arc_deg) * 37.0),
             assumed=['radial-sided (wedge) teeth and rotor poles', steel_note, '0.5 mm air gap',
                      'two magnets through the full yoke depth at the slot centres, tangentially magnetised',
                      'steel shaft taken as air (conservative)'])
    return dict(
        name=name, display_name=display,
        description='Hybrid PM-reluctance (doubly-salient PM, US5304882 expired): the radial 6/4 SRM stator and rotor '
                    'with two %s magnets set into the stator yoke half a turn apart, so the magnet flux is switched '
                    'between the phases by the rotor saliency; bipolar drive. %s' % (magnet, note),
        motor_kind='doubly-salient-pm', topology='radial-dspm', ladder_rung='M3', tolerance_tier='T1',
        params_json=json.dumps(P),
        drive_json=json.dumps({'bus_v': 24.0, 'kind': 'bipolar-h-bridge-per-phase', 't_ambient_c': 25.0}),
        build_requirements_json=json.dumps({
            'tools': ['as rsrm-6s4r-*', 'a magnet insertion fixture (the magnets are pushed into the yoke slots '
                                       'magnetised, or magnetised in place: no open magnetiser is held)',
                      'motor converter: 3 full H-bridges (bipolar) + rotor position sensing'],
            'materials': [{'ref': material, 'note': 'stator ring split by two magnet slots, 4-pole rotor, 30 mm stack'},
                          {'ref': magnet, 'note': 'two blocks, yoke depth x stack x the stated arc'},
                          {'ref': 'magnet-wire-copper', 'note': '6 tooth coils, AWG 24'}],
            'skills': ['as rsrm-6s4r-*', 'magnet handling (brittle ferrite)'], 'rough_hours': 45,
            'basis': 'rough_hours: knob (no cited build time)'}),
        is_prior=True, provenance_id='srx-2', notes='srx-2: first hybrid; card motors-dspm-card.')


_MILD = dict(steel_bh='frohlich-iron', steel_mu_ri=1000.0, steel_lamination_mm=0.5, steel_stacking_factor=0.9,
             steel_stacking_basis='knob: hand-stacked, insulated sheet, unmeasured')
_M400 = dict(steel_bh='M400-50A', steel_lamination_mm=0.5, steel_stacking_factor=0.95,
             steel_stacking_basis='knob: hand-stacked, insulated sheet, unmeasured')
SEED_DSPM_DESIGNS = [
    _dspm('dspm-6s4r-sintered-lam05-mild', 'DSPM 6/4, sintered ferrite 6 mm, laminated mild steel, model',
          'opt-sintered-hexaferrite', 9.3, _MILD, 'laminated low-carbon sheet 0.5 mm, stacking 0.90 (knob)',
          'low-carbon steel sheet 0.5 mm', 'The open-steel route.'),
    _dspm('dspm-6s4r-bonded-lam05-mild', 'DSPM 6/4, geopolymer-bonded ferrite 6 mm, laminated mild steel, model',
          'opt-bonded-hexaferrite-geopolymer', 9.3, _MILD, 'laminated low-carbon sheet 0.5 mm, stacking 0.90 (knob)',
          'low-carbon steel sheet 0.5 mm', 'The fully local magnet route (bonded, weaker).'),
    _dspm('dspm-6s4r-sintered12-lam05-mild', 'DSPM 6/4, sintered ferrite 12 mm, laminated mild steel, model',
          'opt-sintered-hexaferrite', 18.6, _MILD, 'laminated low-carbon sheet 0.5 mm, stacking 0.90 (knob)',
          'low-carbon steel sheet 0.5 mm', 'Twice the magnet length: more magnet MMF against the two gaps.'),
    _dspm('dspm-6s4r-sintered-lam05-m400', 'DSPM 6/4, sintered ferrite 6 mm, laminated M400-50A, model',
          'opt-sintered-hexaferrite', 9.3, _M400, 'laminated M400-50A 0.5 mm, stacking 0.95 (knob)',
          'electrical steel M400-50A 0.5 mm', 'Commercial electrical steel (D-mbl-7).'),
]
RSRM_ANALYSES.append(
    ('motors-dspm-card', 'motors.custom.dspm:dspm_card_analysis',
     {'design': 'DSPM MotorDesignDefinition (topology radial-dspm or axial-dspm)', 'bus_v': 'override the design bus voltage',
      'write': "'yes' (default) stores it as the design's MotorModelEntry", 'refine': 'FEM refine (default 3)',
      'step_deg': 'rotor angle step (default 3)'},
     'The first hybrid PM-reluctance motor (doubly-salient PM, US5304882): torque, cogging, back-EMF, demagnetisation '
     'and battery-free holding from the planar FEM over a rotor pitch (log-polar for the radial machine, the periodic '
     'unrolled mean-radius section for the axial one), on the same SRM stator\'s thermal rating.'))


# ---- srx-4: the AXIAL DSPM, the hybrid's axial variant (motors.custom.dspm_axial): the axial SRM rows' stator,
# segments and winding with magnets in BOTH back discs, a quarter turn either side of the A+ tooth. Magnet arc = its
# tangential length at the axial mean radius 26 mm: 6 mm -> 13.2 deg (knob; the slot is 30 deg).
def _dspm_axial(name, display, base, magnet, arc_deg, note):
    from motors.axial_flux_seed import SEED_AXF_DESIGNS
    b = next(d for d in SEED_AXF_DESIGNS if d['name'] == base)
    P = json.loads(b['params_json'])
    P.update(magnet_material=magnet, magnet_arc_deg=arc_deg,
             magnet_arc_basis='knob: tangential magnet length %.0f mm at the mean radius 26 mm' % (
                 math.radians(arc_deg) * 26.0))
    P['assumed'] = list(P.get('assumed') or []) + [
        'four magnets through the full back-disc depth (two per disc) at the slot centres, tangentially magnetised: '
        'top disc into the A+ half, bottom disc out of it (the coil flux loop)']
    req = json.loads(b.get('build_requirements_json') or '{}')
    req['tools'] = list(req.get('tools') or []) + ['a magnet insertion fixture (no open magnetiser is held)',
                                                   'motor converter: 3 full H-bridges (bipolar) + rotor position']
    req['materials'] = list(req.get('materials') or []) + [{'ref': magnet, 'note': 'four blocks, back-disc depth x '
                                                                                  'tooth length x the stated arc'}]
    req['rough_hours'] = float(req.get('rough_hours') or 0) + 5 if req.get('rough_hours') else None
    req['basis'] = 'the axial SRM row\'s, + magnet handling and insertion (rough_hours +5: knob)'
    return dict(
        name=name, display_name=display,
        description='Hybrid PM-reluctance, AXIAL (doubly-salient PM, US5304882 expired, magnets moved into the back '
                    'discs): the %s stator and segments with four %s magnets set into the two back discs; bipolar '
                    'drive. %s' % (base, magnet, note),
        motor_kind='doubly-salient-pm', topology='axial-dspm', ladder_rung='M3', tolerance_tier='T1',
        params_json=json.dumps(P),
        drive_json=json.dumps({'bus_v': 24.0, 'kind': 'bipolar-h-bridge-per-phase', 't_ambient_c': 25.0}),
        build_requirements_json=json.dumps(req), is_prior=True, provenance_id='srx-4',
        notes='srx-4: the axial hybrid; card motors-dspm-card.')


SEED_DSPM_DESIGNS += [
    _dspm_axial('dspm-axial-6s4r-sintered-lam05-mild', 'Axial DSPM 6/4, sintered ferrite 6 mm, laminated mild steel, '
                'model', 'axf-srm-6s4r-lam05-mild', 'opt-sintered-hexaferrite', 13.2, 'The open-steel route.'),
    _dspm_axial('dspm-axial-6s4r-bonded-lam05-mild', 'Axial DSPM 6/4, geopolymer-bonded ferrite 6 mm, laminated mild '
                'steel, model', 'axf-srm-6s4r-lam05-mild', 'opt-bonded-hexaferrite-geopolymer', 13.2,
                'The fully local magnet route (bonded, weaker).'),
    _dspm_axial('dspm-axial-6s4r-sintered-lam05-m400', 'Axial DSPM 6/4, sintered ferrite 6 mm, laminated M400-50A, '
                'model', 'axf-srm-6s4r-lam05-m400', 'opt-sintered-hexaferrite', 13.2, 'Commercial electrical steel '
                '(D-mbl-7).'),
]

RSRM_ANALYSES.append(
    ('motors-motor-build', 'motors.custom.motor_build:motor_build',
     {'which': 'rsrm or dspm (default rsrm): the radial SRM or the radial DSPM hand build',
      'write': 'true to write the assembly routing rows'},
     'The hand-build radial SRM or DSPM as a complete assembly (arc srx, srx-7): sheet counts, turns, wire length and '
     'winding time from the design row, the bill of parts, the jigs paired round their steps, and feasibility for one '
     'person vs an assembly microfactory.'))
