"""
@module mech_gearbox.mech_gearbox_seed

Seed rows of the mech_gearbox module (arc mdg, mdg-2): the two published YHorizon-JM gearboxes as reference rows, the
space the sizing search looks in, what teeth are rated against (GearRatingBasis rows of the gears module), and the
analyses.

Source of the reference gearboxes: YHorizon-Robot/YHorizon-JM @ f201eae4 (mechanical/: CERN-OHL-S-2.0, strongly
reciprocal). Facts read from drawings, file names and STEP models; nothing copied.

@consumers polari-app.json (seedPairs), mech_gearbox.custom.gearbox, motors.spm_radial_seed
"""
import json

from polariNoCode import graph_builder as gb

from gears.gear_rating_seed import SEED_GEAR_RATING_BASES
from mech_gearbox.custom.yhorizon_gear_profiles import JM1_STAGE_1, JM2_STAGE_1, JM2_STAGE_2

PROV = 'mdg-2'
YH_SOURCE = {'repo': 'https://github.com/YHorizon-Robot/YHorizon-JM',
             'commit': 'f201eae4cb254a01fddb4b22d09b783da300e7ea', 'commit_date': '2026-12-17', 'read': '2026-12-27',
             'licences': {'mechanical/, hardware/, images/, docs': 'CERN-OHL-S-2.0'},
             'reciprocity': 'strongly reciprocal: derivatives we distribute carry the same licence'}
_JM1_GEAR_DRAWINGS = 'mechanical/JM1/gears/YH-JM{太阳轮,行星轮,内齿圈}开源版本.pdf (kit gear set)'

SEED_GEARBOXES = [
    dict(name='gbx-yh-jm1', display_name='YH-JM1 gearbox, one planetary stage 8:1',
         stages_json=json.dumps([dict(
             kind='planetary', configuration='ring-fixed', sun_teeth=12, planet_teeth=36, ring_teeth=84, planets=3,
             module_mm=0.5, sun_shift=0.38, planet_shift=-0.38, ring_shift=0.38, face_width_mm=5.0,
             tooth_profiles=JM1_STAGE_1,
             material='45 steel, hardened; profile-modified; wire-EDM cut to the drawing',
             basis='%s: tooth counts, module 0.5, profile shifts +0.38 / -0.38 / +0.38, face 5 +/-0.02; three planets '
                   '= three identical 943 mm3 solids in the kit assembly STEP' % _JM1_GEAR_DRAWINGS)]),
         source_json=json.dumps(YH_SOURCE), is_prior=True, provenance_id='mdg-0'),
    dict(name='gbx-yh-jm2', display_name='YH-JM2 gearbox, two planetary stages 240/7',
         stages_json=json.dumps([
             dict(kind='planetary', configuration='ring-fixed', sun_teeth=14, planet_teeth=16, ring_teeth=46,
                  planets=3, module_mm=0.5, face_width_mm=5.0, material=None, tooth_profiles=JM2_STAGE_1,
                  basis='mechanical/JM2/gears file names (teeth x module) and README; three planets = three identical '
                        'solids in the assembly STEP; face 5 mm measured from the gear STEPs; material not stated'),
             dict(kind='planetary', configuration='ring-fixed', sun_teeth=15, planet_teeth=45, ring_teeth=105,
                  planets=3, module_mm=0.6, face_width_mm=9.0, material=None, tooth_profiles=JM2_STAGE_2,
                  basis='as stage 1; face = the narrowest member (planet 9, ring 9.5, sun 10 mm); the product 4.2857 x 8 = 240/7 matches CFG_GEAR_RATIO')]),
         source_json=json.dumps(YH_SOURCE), is_prior=True, provenance_id='mdg-0'),
]

_KNOB = 'KNOB: '

#: the ways of generating a gear tooth: the generator, the check and the sizing search name one of these rows
SEED_GEAR_TOOTH_GENERATORS = [
    dict(name='mgt-involute-clear', label='Involute, kept clear of undercut', tooth_kind='involute',
         applies_to_json=json.dumps(['external', 'internal']), status='built', is_default=True,
         member_ref='mech_gearbox.custom.gear_generator:involute_clear_member',
         profile_ref='mech_gearbox.custom.gear_generator:involute_clear_profile',
         fit_ref='mech_gearbox.custom.gearbox:involute_clear_fit',
         parameters_json=json.dumps(dict(
             root_fillet_coeff=dict(default=0.38, meaning='root fillet of an external gear, in modules',
                                    basis='ISO 53 basic rack, as mathshapes.custom.gear_root states it'),
             rim_modules=dict(default=2.5, meaning='wall of a ring beyond its tooth roots, in modules',
                              basis='KNOB: no published value'),
             sun_shift_rule=dict(default='clear-undercut', meaning='sun shift when none is given: the least that '
                                 'clears undercut, the planet the opposite, the ring with the planet',
                                 basis='how the YHorizon-JM1 set is cut (+0.38 / -0.38 / +0.38)'))),
         refuses='a gear whose flank would be undercut (teeth under 2 (1 - x) / sin^2 a) and a tooth sharpened to '
                 'nothing; names the profile shift that clears it',
         source='mathshapes.custom.gear_geometry (the gear math object)',
         gaps_json=json.dumps(['backlash allowance', 'tip relief and crowning', 'helix']),
         basis='MODEL. The same math object that makes the 3-D gear shape.', provenance_id=PROV),
    dict(name='mgt-involute-rack-cut', label='Involute as a rack cuts it, undercut drawn', tooth_kind='involute',
         applies_to_json=json.dumps(['external']), status='built', is_default=False,
         member_ref='mech_gearbox.custom.gear_generator:rack_cut_member',
         profile_ref='mech_gearbox.custom.gear_generator:rack_cut_profile',
         fit_ref='mech_gearbox.custom.gearbox:rack_cut_fit',
         parameters_json=json.dumps(dict(
             tip_round_coeff=dict(default=0.38, meaning='round on the cutter tip, in modules (0 = sharp)',
                                  basis='ISO 53 basic rack; the measured YHorizon-JM2 teeth lie between 0.25 and 0.38'),
             dedendum_coeff=dict(default=1.25, meaning='depth of the cutter under the reference line, in modules',
                                 basis='standard full-depth tooth'),
             addendum_coeff=dict(default=1.0, meaning='tooth height over the pitch circle, in modules',
                                 basis='standard full-depth tooth'),
             sun_shift_rule=dict(default='zero', meaning='sun shift when none is given: none',
                                 basis='how the YHorizon-JM2 sets are cut (no shift on 14, 15 and 16 teeth)'))),
         refuses='only a tooth cut through or sharpened to nothing; an undercut gear is drawn and its loss stated',
         source='gears.custom.rack_cut_tooth; equal to pygears (FreeCAD Gears, GPL-3.0-or-later) for a sharp cutter; '
                'within 0.035 mm of the measured YHorizon-JM2 gears (14, 15, 16 teeth at zero shift), which are cut '
                'this way',
         gaps_json=json.dumps(['a pinion-shaped cutter (cuts less undercut than a rack)', 'backlash allowance',
                               'tip relief and crowning', 'helix', 'no 3-D shape row: the gear math object refuses '
                               'an undercut gear; the DXF outline is the cut path']),
         basis='MODEL. Each part of the rack leaves one curve; the tooth is what lies inside all of them.',
         provenance_id=PROV),
    dict(name='mgt-cycloidal', label='Cycloidal (clock) tooth', tooth_kind='cycloidal',
         applies_to_json=json.dumps(['external']), status='not-built', is_default=False, member_ref='', profile_ref='',
         parameters_json='{}', refuses='everything: not built',
         source='named by mathshapes.custom.gear_geometry as the answer for low tooth counts',
         gaps_json=json.dumps(['the whole generator']), basis='A named seam, not built.', provenance_id=PROV),
]
# the screwdriver's gears (Dustin 2027-01-01): three speeds by two sliding rings; stages 2 and 3 are the same parts
_DRV = [dict(kind='planetary', configuration='ring-fixed', sun_teeth=18, planet_teeth=36, ring_teeth=90, planets=3, module_mm=0.5, face_width_mm=4.0, sun_shift=0.0, planet_shift=0.0, ring_shift=0.0)] + 2 * [
    dict(kind='planetary', configuration='ring-fixed', sun_teeth=18, planet_teeth=18, ring_teeth=54, planets=3, module_mm=0.8, face_width_mm=7.0, sun_shift=0.0, planet_shift=0.0, ring_shift=0.0)]
SEED_GEARBOXES.append(dict(
    name='gbx-driver-switched-96', display_name='Screwdriver, 6, 24 or 96 : 1, two sliding rings', stages_json=json.dumps(_DRV), is_prior=True, provenance_id=PROV,
    source_json=json.dumps(dict(ours=True, read='worked out here and by isle, 2027-01-01; teeth generated')),
    notes='Lowest gear as it stands here. Stage 1 always reduces; the ring of stage 2, of stage 3, slid back onto its carrier makes that stage 1:1: 24 and 6 : 1. Ring: 13.5 long, stroke 6.0, 2.5 deep in the case, 3.0 free of the carrier, 3.0 on it (mech_gearbox.custom.slide_ring). '
              'Eight dogs 4 wide on the outside. No profile shift anywhere, sun bores of 5, all three rings about 49 across. For four motors srx6-srm-axial-torque-s1 at scale 0.7: 0.071 N m sure in, 6.5 N m out. isle laid out the first set (12 / 24 / 60 in stage 1, undercut without a shift). TEETH ARE TO BE JUDGED AT THE MOTORS\' HIGHEST TORQUE, not the surest: at 3 A with two phases on 0.109 N m from two motors (least margin 3.4), 0.219 from four (1.7: under the 2 asked, so four motors are held below 3 A in the lowest gear). Nothing made.'))

SEED_GEARBOXES.append(dict(
    name='gbx-driver-switched-384', display_name='Screwdriver to M8: 6, 24, 96 or 384 : 1, three sliding rings', is_prior=True, provenance_id=PROV,
    stages_json=json.dumps(_DRV + [dict(_DRV[1], planets=4, face_width_mm=14.0)]),
    source_json=json.dumps(dict(ours=True, read='worked out here and by isle, 2027-01-01; M8 and one slower gear: Dustin; teeth generated')),
    notes='gbx-driver-switched-96 and one more switched stage behind it, of the same teeth: suns and planets two at a time, four planets. For TWO motors srx6-srm-axial-torque-s1 at scale 0.7 at 3 A, two phases on: 0.092 N m sure in, 33 N m out at 14 a minute; 0.109 at most, 39 N m, least tooth '
          'margin 2.3. That margin takes the load as shared evenly by four planets: let the last sun float (no bearing, a loose toothed coupling) and the ring too; with three bearing it is about 1.7. 96 : 1 is to be had with the new stage and one old one: shift the front ring first. Its dogs stand in a '
          'steel ring, not in the aluminium case (slide_ring.dog_ring). The tool needs a side handle. Nothing made.'))

SEED_GEARBOX_SPACES = [
    dict(name='mgs-planetary-small', display_name='Small ring-fixed planetary stages, modules 0.3 to 1',
         description='The neighbourhood of the two published YHorizon-JM gearboxes: joint actuators of a few newton '
                     'metres to a few tens.',
         ranges_json=json.dumps(dict(sun_teeth=[10, 30], planet_teeth_min=12, ring_teeth_max=120, planets=[3, 4],
                                     modules_mm=[0.3, 0.4, 0.5, 0.6, 0.8, 1.0], stages_max=2)),
         rules_json=json.dumps(dict(rim_modules=2.5, carrier_plate_face_frac=0.6, axial_clearance_mm=0.5,
                                    face_min_mm=3.0, face_per_sun_diameter_max=1.0, full_checks_max=40)),
         basis_json=json.dumps(dict(
             sun_teeth=_KNOB + 'the published suns have 12, 14 and 15; under 10 the shift needed leaves a pointed tooth',
             planet_teeth_min=_KNOB + 'the smallest published planet has 16',
             ring_teeth_max=_KNOB + 'the largest published ring has 105',
             planets=_KNOB + 'both published units use 3; 4 is the next that often fits',
             modules_mm=_KNOB + 'the published units use 0.5 and 0.6; their neighbours either side',
             stages_max=_KNOB + 'JM2 uses two',
             rim_modules=_KNOB + 'ring wall beyond the tooth roots; no published value',
             carrier_plate_face_frac=_KNOB + 'no published value', axial_clearance_mm=_KNOB + 'no published value',
             face_min_mm=_KNOB + 'thinner gears are hard to hold square',
             face_per_sun_diameter_max='the widest published: JM2 stage 2, 9 mm face on a 9 mm sun (JM1: 5 on 6)',
             full_checks_max=_KNOB + 'how many of the smallest candidates get the full check')),
         is_prior=True, provenance_id=PROV),
]
_small = SEED_GEARBOX_SPACES[0]
SEED_GEARBOX_SPACES.append(dict(
    _small, name='mgs-planetary-small-three-stage',
    display_name='Small ring-fixed planetary stages, up to three, the first two alike',
    description='The same teeth as mgs-planetary-small with a third stage allowed, for reductions past what two '
                'stages make (about 169 : 1): slow joints driven by fast small motors. Three-stage sets are only '
                'those whose first two stages are the same stage.',
    ranges_json=json.dumps(dict(json.loads(_small['ranges_json']), stages_max=3, three_stage_rule='first-two-alike')),
    basis_json=json.dumps(dict(
        json.loads(_small['basis_json']),
        stages_max=_KNOB + 'one more than the published two; no published three-stage unit of this family is held',
        three_stage_rule=_KNOB + 'the same parts twice (fewer different parts to make), and the search stays the size '
                                 'of the two-stage one; other three-stage sets are not looked at'))))

_A = [
    ('mech-gearbox-check', 'mech_gearbox.custom.gearbox:gearbox_check',
     {'gearbox': 'MechanicalGearboxDefinition (default gbx-yh-jm1)', 'torque_nm': 'torque into the gearbox',
      'speed_rad_s': 'speed into the gearbox', 'min_bending_margin': 'margin asked of the weakest tooth (optional)',
      'material': 'GearRatingBasis of the teeth (default grb-medium-carbon-steel-proxy)',
      'lubricant': 'GearRatingBasis of the lubricant (default grb-lube-50cp)',
      'space': 'MechanicalGearboxSpace whose body rules estimate size and mass (default mgs-planetary-small)',
      'save_as': 'write the answer as the MechanicalGearboxCandidate row of this name'},
     'One gearbox at one load: ratio, build rules, tooth bending margins, contact pressure, sliding efficiency, and '
     'estimated diameter, length, mass and inertia at the input. MODEL, NOT MEASURED.'),
    ('mech-gearbox-size', 'mech_gearbox.custom.gearbox:gearbox_size',
     {'ratio': 'reduction wanted', 'torque_nm': 'torque into the gearbox', 'speed_rad_s': 'speed into the gearbox',
      'ratio_tol': 'how far the ratio may be off, as a fraction (default 0.02)',
      'outer_d_mm': 'largest ring outside diameter (optional)', 'length_mm': 'largest length (optional)',
      'min_bending_margin': 'margin asked of the weakest tooth (default 1)',
      'material': 'GearRatingBasis of the teeth', 'lubricant': 'GearRatingBasis of the lubricant',
      'space': 'MechanicalGearboxSpace to look in (default mgs-planetary-small)',
      'tooth_generator': 'MechanicalGearToothGenerator row the teeth are cut by (blank = the default one)',
      'limit': 'rows to list (default 60); every candidate is counted',
      'save': 'index of a listed row to save', 'save_as': 'name of the MechanicalGearboxCandidate row to write it as'},
     'Every planetary gearbox the space can make for a ratio and a load, each with its face width solved for the tooth '
     'margin, its size, mass and status; the smallest are checked in full. MODEL, NOT MEASURED.'),
    ('mech-gear-generate', 'mech_gearbox.custom.gear_generator:gear_generate',
     {'teeth': 'number of teeth', 'module_mm': 'module', 'pressure_angle_deg': 'pressure angle (default 20)',
      'profile_shift': 'profile shift, positive = thicker tooth (default 0)', 'internal': "'yes' for an internal gear",
      'face_width_mm': 'face width', 'bore_mm': 'bore diameter', 'rim_mm': 'wall of an internal gear beyond its roots',
      'fit_clearance_mm': 'every flank stepped back by this much (default 0)',
      'mate_teeth': 'teeth of a mating gear (blank = one gear)', 'mate_profile_shift': 'its profile shift',
      'mate_internal': "'yes' when the mate is a ring",
      'tooth_generator': 'MechanicalGearToothGenerator row (blank = the default one)',
      'save_as': 'MechanicalGearDrawing row to write',
      'text': "'yes' to return the SVG and DXF text in the answer too"},
     'A CAD-style gear generator: one involute gear or a pair in mesh, drawn, with its dimension table and its '
     'outline as SVG and DXF at 1 unit per mm. MODEL.'),
    ('mech-gear-planetary', 'mech_gearbox.custom.gear_generator:planetary_generate',
     {'gearbox': 'MechanicalGearboxDefinition or Candidate whose stage to draw (blank = from the counts below)',
      'stage': 'which stage, from 1', 'sun_teeth': 'sun teeth', 'ring_teeth': 'ring teeth',
      'planets': 'number of planets (default 3)', 'module_mm': 'module', 'face_width_mm': 'face width',
      'sun_shift': 'sun profile shift (blank = what the tooth generator needs: just clear of undercut, or none)',
      'tooth_generator': 'MechanicalGearToothGenerator row (blank = the default one)',
      'save_as': 'MechanicalGearDrawing row to write', 'text': "'yes' to return the SVG and DXF text too"},
     'A planetary stage placed in mesh and drawn: sun, planets and ring, with both meshes\' centre distance and '
     'contact ratio, the ring shortened where its tips would reach the planet root. MODEL.'),
]


def _solution(name, params, desc):
    head = 'mech-gearbox-' if name.startswith('mech-gearbox-') else 'mech-gear-'
    sol = name.replace(head, head + 'run-', 1)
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


SEED_ANALYSES = [dict(name=n, domain='mech_gearbox', callable_ref=fn, description=d, params_json=json.dumps(p),
                      enabled=True, is_prior=True, provenance_id=PROV, notes='arc mdg',
                      _converge=('callable_ref', 'description', 'params_json')) for n, fn, p, d in _A]
SEED_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

#: seed rows by class, for the analyses when no manager holds them
SEEDS = {'MechanicalGearboxDefinition': SEED_GEARBOXES, 'MechanicalGearboxSpace': SEED_GEARBOX_SPACES,
         'MechanicalGearToothGenerator': SEED_GEAR_TOOTH_GENERATORS}


def _all(rows):
    return [dict(r, _converge=tuple(k for k in r if k not in ('name', 'provenance_id', 'is_prior'))) for r in rows]


def _pairs():
    import mech_gearbox.mech_gearbox_basis as b
    from gears.objects.gear.GearRatingBasis import GearRatingBasis
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from polariApiServer.displayDefinition import DisplayDefinition
    from mech_gearbox.mech_gearbox_page import SEED_MECH_GEARBOX_PAGE_DISPLAYS
    return [('GearRatingBasis', GearRatingBasis, [dict(r, _converge=('props_json', 'standing', 'source', 'notes'))
                                                  for r in SEED_GEAR_RATING_BASES]),
            ('MechanicalGearboxDefinition', b.MechanicalGearboxDefinition, _all(SEED_GEARBOXES)),
            ('MechanicalGearboxSpace', b.MechanicalGearboxSpace, _all(SEED_GEARBOX_SPACES)),
            ('MechanicalGearToothGenerator', b.MechanicalGearToothGenerator, _all(SEED_GEAR_TOOTH_GENERATORS)),
            ('MechanicalGearDrawing', b.MechanicalGearDrawing, []),
            ('MechanicalGearboxCandidate', b.MechanicalGearboxCandidate, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_MECH_GEARBOX_PAGE_DISPLAYS)]


MECH_GEARBOX_SEED_PAIRS = _pairs()
