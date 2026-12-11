"""
@module mech_screw.mech_screw_seed

Seed rows of the mech_screw module (arc msr, msr-1). Every value is copied from suite
AI-Notes/plans/SCREW_THREADS_AND_SCREW_DRIVES_SURVEY.md (B register, Q3, Q4, Q5, Q7) with its label, or from the
vendored data mech already holds (FastenersWB iso262def.csv @fddd07a, LGPL-2.1; NopSCADlib leadnuts.scad @00ec289,
GPL-3.0-or-later). Rulings D-msr-1..4 (survey §R).

The sliding-screw efficiency / back-drive rows stay in mech (eq-mech-lead*, mpm-0) and are called from here; moving
them under mech_screw waits for the rename-with-alias machinery (arc orm), keep-old-code rule.
"""
import json

from polariNoCode import graph_builder as gb

from mech_screw.objects.screw._shared import PROV

CHECKED = '2026-12-10'
SURVEY = 'suite AI-Notes/plans/SCREW_THREADS_AND_SCREW_DRIVES_SURVEY.md'
H28_1969 = 'https://nvlpubs.nist.gov/nistpubs/Legacy/hb/nbshandbook28-1969p1.pdf'
H28_21B = 'https://everyspec.com/FED-STD/FED-STD-H28_21B_40274/'
H28_1944 = 'https://nvlpubs.nist.gov/nistpubs/Legacy/hb/nbshandbook28-1944.pdf'
WIKI_TRAP = 'https://en.wikipedia.org/wiki/Trapezoidal_thread_form'
FWB = 'FreeCAD FastenersWB FsData/iso262def.csv @fddd07a (LGPL-2.1), vendored in mech'
NOP = 'NopSCADlib vitamins/leadnuts.scad @00ec289 (GPL-3.0-or-later), vendored in mech'


def _j(x):
    return json.dumps(x)


# ---- physics as equation rows (part-math-models rule). Symbols: plain letters; pi is bound by the evaluator ------
SEED_SCREW_EQUATIONS_SPEC = [
    {'name': 'eq-screw-pitch-diameter', 'latex': r'd - k \cdot P',
     'symbols': {'d': 'major diameter, mm', 'k': 'form pitch-diameter factor', 'P': 'pitch, mm'},
     'returns': 'd2, mm', 'description': 'Basic pitch diameter from the form factor: d2 = d - k2 P '
                                         '(60 deg: k2 = 0.649519; Acme / trapezoid: 0.5).',
     'basis': 'NBS H28 (1969) / FED-STD-H28/21B [V]; trapezoid factor [I] (D-msr-3)'},
    {'name': 'eq-screw-minor-diameter', 'latex': r'd - k \cdot P',
     'symbols': {'d': 'major diameter, mm', 'k': 'form minor-diameter factor', 'P': 'pitch, mm'},
     'returns': 'd1, mm', 'description': 'Basic external minor (root) diameter: d1 = d - k1 P (60 deg: 2 x 5H/8 = '
                                         '1.082532; trapezoid: 1 + 2 a_c / P, see the form row).',
     'basis': 'NBS H28 (1969) depth 5H/8 [V]; d1 = d - 2 x depth [I]'},
    {'name': 'eq-screw-whirl-speed',
     'latex': r'\frac{B^{2}}{2 \cdot \pi} \cdot \frac{D}{4 \cdot L^{2}} \cdot \sqrt{\frac{E}{R}}',
     'symbols': {'B': 'beta1 L of the end fixity', 'D': 'root diameter, m', 'L': 'unsupported length, m',
                 'E': 'Young modulus, Pa', 'R': 'density, kg/m3'},
     'returns': 'n1, rev/s', 'description': 'First whirl (critical) speed of a solid screw on its root section: '
                                            'n1 = (beta1 L)^2 / (2 pi) x d_r / (4 L^2) x sqrt(E / rho).',
     'basis': 'Euler-Bernoulli first mode (Young 1962 via B25) [V]; solid-root substitution I/A = d_r^2/16 [I]'},
    {'name': 'eq-screw-buckling-load',
     'latex': r'\frac{\pi^{3} \cdot E \cdot D^{4}}{64 \cdot (K \cdot L)^{2}}',
     'symbols': {'E': 'Young modulus, Pa', 'D': 'root diameter, m', 'K': 'effective-length factor',
                 'L': 'unsupported length, m'},
     'returns': 'P_cr, N', 'description': 'Euler buckling load of the screw on its root section: P_cr = pi^2 E I / '
                                          '(K L)^2 with I = pi d_r^4 / 64.',
     'basis': "Euler's critical load (B25) [V]"},
    {'name': 'eq-screw-nut-bearing-pressure',
     'latex': r'\frac{F}{\pi \cdot M \cdot H \cdot N}',
     'symbols': {'F': 'axial load, N', 'M': 'pitch diameter, mm', 'H': 'engaged thread depth, mm',
                 'N': 'engaged turns'},
     'returns': 'p, MPa', 'description': 'Mean flank bearing pressure in a plain nut: p = F / (pi d2 h N).',
     'basis': '[I] projected flank area (survey Q4)'},
    {'name': 'eq-screw-sliding-speed', 'latex': r'\frac{\pi \cdot M \cdot n}{1000 \cdot \cos(a)}',
     'symbols': {'M': 'pitch diameter, mm', 'n': 'speed, rev/s', 'a': 'lead angle, rad'},
     'returns': 'v, m/s', 'description': 'Flank sliding speed of a plain nut: v = pi d2 n / cos(lambda).',
     'basis': '[I] helix geometry (survey Q4)'},
    {'name': 'eq-screw-ball-l10-hours', 'latex': r'\frac{(\frac{C}{F})^{3} \cdot 10^{6}}{60 \cdot n}',
     'symbols': {'C': 'dynamic load rating, N (part-scoped)', 'F': 'mean equivalent axial load, N',
                 'n': 'mean speed, rev/min'},
     'returns': 'L10, h', 'description': 'Ball-screw basic rating life in hours: L10 = (C/P)^3 x 10^6 / (60 n).',
     'basis': 'Lundberg-Palmgren point contact, NASA/TP-2013-215305 eq. 48 (B22) [V]; ISO 3408-5 same form [I]'},
    {'name': 'eq-screw-thermal-growth', 'latex': r'A \cdot L \cdot T',
     'symbols': {'A': 'linear expansion, 1/K', 'L': 'length, mm', 'T': 'temperature rise, K'},
     'returns': 'dL, mm', 'description': 'Free thermal growth of the screw: dL = alpha L dT.', 'basis': '[I]'},
]
SEED_SCREW_EQUATIONS = [
    {'name': e['name'], 'description': e['description'], 'source_class': 'MechScrewShaft',
     'definition': _j({'latexExpression': e['latex'], 'operationType': 'evaluate',
                       'variableBindings': [{'symbol': s, 'source': {'type': 'runtime'}, 'meaning': m}
                                            for s, m in e['symbols'].items()],
                       'resultSpec': {'type': 'scalar'}, 'returns': e['returns'], 'basis': e['basis'],
                       'provenance': PROV})}
    for e in SEED_SCREW_EQUATIONS_SPEC]


# ---- thread forms ----------------------------------------------------------------------------------------------------
def _form(kind, display, angle, k2, k1, kh, kf, verified, basis_kind, basis_ref, note, source, label='V',
          crest=None, licence='', notes=''):
    return dict(name='thread-form:' + kind, kind=kind, display_name=display, flank_angle_deg=angle,
                pitch_dia_factor=k2, minor_dia_factor=k1, depth_factor=kh, flat_factor=kf,
                crest_clearance_json=_j(crest or []), factors_verified=verified,
                equation_refs_json=_j(['eq-screw-pitch-diameter', 'eq-screw-minor-diameter']), basis_kind=basis_kind,
                basis_ref=basis_ref, basis_status='allowed', basis_note=note, status_checked_on=CHECKED,
                uspto_confirmed=False, licence=licence, source=source, source_label=label, is_prior=True,
                provenance_id=PROV, notes=notes)


SEED_THREAD_FORMS = [
    _form('iso-metric-60', 'ISO metric (M profile)', 60, 0.649519, 1.082532, 0.541266, 0.125, True, 'public-domain',
          'FED-STD-H28/21B (1984), adopts ANSI B1.13M = ISO basic profile', 'US government work', H28_21B,
          notes='H = 0.866025P; depth 5H/8; d1 = d - 2 x 5H/8 is [I]; flat P/8 at the crest'),
    _form('unified-60', 'Unified (UN)', 60, 0.649519, 1.082532, 0.541266, 0.125, True, 'public-domain',
          'NBS Handbook H28 (1969) Part I', 'US government work (NBS)', H28_1969),
    _form('acme-29', 'Acme (general purpose)', 29, 0.5, 1.0, 0.5, 0.3707, True, 'public-domain',
          'NBS Handbook H28 (1944) section X', 'US government work (NBS); current federal section '
          'FED-STD-H28/12A is a scan not yet read (gap)', H28_1944,
          notes='basic depth 0.5p, flat 0.3707p, pitch diameter = major - p/2; minor factor 1.0 excludes clearance'),
    _form('trapezoidal-30', 'Metric trapezoidal (Tr)', 30, 0.5, 1.0, 0.5, 0.0, False, 'open-licence',
          'Wikipedia "Trapezoidal thread form" (primary: Bhandari 2007; Machinery\'s Handbook 1996)',
          '30 deg angle and crest clearances [V]; depth 0.5P and d2 = d - 0.5P are [I] (D-msr-3, unverified)',
          WIKI_TRAP, licence='CC BY-SA 4.0 (formulas only)',
          crest=[[0, 9.99, 0.15, 'Tr8x1.5 listed'], [10, 28, 0.25], [32, 300, 0.5]],
          notes='minor d3 = d - (P + 2 a_c): k1 = 1 here, the check adds 2 a_c from crest_clearance_json'),
    _form('ball-gothic-arch', 'Ball groove, gothic arch', 0, 0.0, 0.0, 0.0, 0.0, False, 'expired-patent',
          'US610044A (Glenn): flank curved to the ball, running past its centre', 'filed 1897-10-07, Expired - '
          'Lifetime 1915-08-30', 'https://patents.google.com/patent/US610044A/en',
          notes='groove factors not held: ball-screw root diameter comes from the shaft row or measurement (gap)'),
]

# ---- thread sizes ----------------------------------------------------------------------------------------------------
_ISO262 = (('M2', 2, 0.4), ('M2.5', 2.5, 0.45), ('M3', 3, 0.5), ('M4', 4, 0.7), ('M5', 5, 0.8), ('M6', 6, 1.0),
           ('M8', 8, 1.25), ('M10', 10, 1.5), ('M12', 12, 1.75), ('M16', 16, 2.0))


def _size(designation, form, d, P, starts=1, series='', source='', label='V', notes=''):
    return dict(name='thread:' + designation, designation=designation, form_ref='thread-form:' + form, d_mm=d,
                pitch_mm=P, starts=starts, lead_mm=round(starts * P, 6), hand='right', series=series, source=source,
                source_label=label, is_prior=True, provenance_id=PROV, notes=notes)


SEED_THREAD_SIZES = (
    [_size('%sx%g' % (n, P), 'iso-metric-60', d, P, series='coarse', source=FWB) for n, d, P in _ISO262]
    + [_size('Tr8x2', 'trapezoidal-30', 8, 2, 1, 'power', NOP + ' (LSN8x2: pitch 2, lead 2)'),
       _size('Tr8x4', 'trapezoidal-30', 8, 2, 2, 'power', 'mech catalogue leadscrew-tr8 (basis knob: 2-start '
             'TR8x4 hand-entered)', label='I'),
       _size('Tr8x8', 'trapezoidal-30', 8, 2, 4, 'power', NOP + ' (LSN8x8: pitch 2, lead 8)'),
       _size('SFU1610', 'ball-gothic-arch', 16, 10, 1, 'ball', NOP + ' (SFU1610: bore 16, lead 10)',
             notes='ball-groove profile not held (gap)')]
)

# ---- end fixity (survey Q4) ------------------------------------------------------------------------------------------
_B25 = 'Euler-Bernoulli beam theory / Euler critical load (Wikipedia, CC BY-SA; primary Young 1962, Euler 1744)'
SEED_END_FIXITIES = [
    dict(name='fixity:' + n, display_name=dn, beta1L=b, beta_label=bl, K=k, K_label=kl, source=_B25,
         is_prior=True, provenance_id=PROV, notes=nt)
    for n, dn, b, bl, k, kl, nt in (
        ('fixed-free', 'Fixed - free', 1.8751, 'V', 2.0, 'I', 'K = 2 theoretical'),
        ('pinned-pinned', 'Pinned - pinned (supported both ends)', 3.141593, 'V', 1.0, 'V', ''),
        ('fixed-pinned', 'Fixed - pinned (fixed - supported)', 3.9266, 'I', 0.699, 'I',
         'beta1 L = first root of tan x = tanh x, derived not read; vendor constant ~6 % lower'),
        ('fixed-fixed', 'Fixed - fixed', 4.7300, 'I', 0.5, 'I', 'first root of cos x cosh x = 1, derived'))]


# ---- nut mechanisms (survey Q5, Q7: Google Patents status read 2026-12-10, all Expired - Lifetime) -----------------
def _mech(key, category, display, description, patent, note, notes=''):
    return dict(name='nut-mech:' + key, display_name=display, category=category, description=description,
                design_notes_json=_j({}), basis_kind='expired-patent', basis_ref=patent, basis_status='allowed',
                basis_note=note, status_checked_on=CHECKED, uspto_confirmed=False, licence='',
                source='https://patents.google.com/patent/%sA/en' % patent.replace(',', '').replace(' ', ''),
                source_label='V', is_prior=True, provenance_id=PROV, notes=notes)


SEED_NUT_MECHANISMS = [
    _mech('return-passage-1897', 'ball-return', 'Ball passage in the nut (earliest ball screw)',
          'Spiral-grooved bore and screw with balls filling the grooves; a side passage closes the ball circuit.',
          'US601451', 'Stevenson, filed 1897-04-21, Expired - Lifetime 1915-03-29'),
    _mech('return-enclosed-glenn', 'ball-return', 'Enclosed return passage, curved flank (Glenn)',
          'Thrust flank curved to the ball past its centre; enclosed ball return passage in the nut.',
          'US610044', 'filed 1897-10-07, Expired - Lifetime 1915-08-30'),
    _mech('return-external-tube', 'ball-return', 'External transfer tubes (one per ball train)',
          'Balls split into trains, each with its own U-shaped external transfer tube.', 'US2267524',
          'Hawkins (GM) steering gear, filed 1939-08-12, Expired - Lifetime 1958-12-23',
          notes='two-part interlocking tube variant: US3143896 (Edwards, GM, expired 1981)'),
    _mech('return-through-screw', 'ball-return', 'Return grooves inside the screw',
          'Return grooves cut inside the screw, linked to the outer groove by insert deflectors.', 'US2975649',
          'Propst, filed 1959-05-18, expired 1978'),
    _mech('return-internal-insert', 'ball-return', 'Internal crossover insert (one turn)',
          'Two-half insert in a nut recess; scoops reach into the screw groove, joined by a crossover passage.',
          'US3580098', 'Goad (Rotax), filed 1969-04-25, expired 1988'),
    _mech('return-axial-deflector', 'ball-return', 'Axial deflector in a nut slot',
          'Resin deflector with return grooves in an axial nut slot, held by seals or rings.', 'US4841796',
          'Teramachi (THK), filed 1987-05-13, expired 2007'),
    _mech('return-end-cap', 'ball-return', 'End caps with an axial return hole',
          'Axial return hole through the nut, with moulded end caps turning the balls.', 'US5492036',
          'Sato (NSK), filed 1993-11-23, expired 2013 (20 years from filing)'),
    _mech('preload-double-nut', 'preload', 'Double nut, axially adjusted',
          'Two ball nuts on one screw, one set axially against the other, loading the balls in opposite directions.',
          'US2978920', 'Sears and Morris, filed 1958-10-20, expired 1978'),
    _mech('preload-offset-lead', 'preload', 'Offset lead in one nut',
          'The nut groove has a different lead in its middle section than at its ends.', 'US3258983',
          'Valenti, filed 1964-04-13, expired 1983'),
    _mech('preload-deformed-nut', 'preload', 'Offset by deforming the nut',
          'Rolling a peripheral groove deforms the nut middle, shifting its two threaded halves axially.',
          'US3722312', 'Better and Hain (Bendix), filed 1971-03-23, expired 1990'),
    _mech('preload-resin-set', 'preload', 'Resin-set double nut',
          'Two nuts pushed apart by injected thermoset resin that cures into a ring holding the preload.',
          'US4643041', 'Benton (GM / Thomson Saginaw), filed 1985-12-20, expired 2005'),
    _mech('anti-backlash-spring-split', 'anti-backlash', 'Spring split nut (plain screw)',
          'Axially split nut with a spacer; a helical spring pushes the halves onto opposite flanks.', 'US4131031',
          'Erikson (Kerk), filed 1977-07-19, Expired - Lifetime 1997'),
]

# ---- nuts (dims from vendored NopSCADlib tuples; ratings: none held, D-msr-2) --------------------------------------
_NOPKEYS = ('bore', 'shank_dia', 'height', 'flange_dia', 'flange_t', 'flange_offset', 'holes', 'hole_dia',
            'hole_pitch_r', 'screw', 'pitch', 'lead', 'flat')


def _nut(name, display, thread, kind, tup, material='', mechs=('', ''), status='bought', basis_kind='vendored-data',
         basis_ref=NOP, note='dimension tuple only', notes=''):
    return dict(name=name, display_name=display, thread_size_ref='thread:' + thread, nut_kind=kind,
                material_ref=material, engaged_turns=0.0, engaged_depth_mm=0.0, return_mechanism_ref=mechs[0],
                preload_mechanism_ref=mechs[1], ball_dia_mm=0.0, circuits=0,
                dims_json=_j(dict(zip(_NOPKEYS, tup)) if tup else {}), catalog_ref='', design_status=status,
                basis_kind=basis_kind, basis_ref=basis_ref, basis_status='allowed', basis_note=note,
                status_checked_on=CHECKED, uspto_confirmed=False,
                licence='GPL-3.0-or-later' if basis_kind == 'vendored-data' else '', source=basis_ref,
                source_label='V', is_prior=True, provenance_id=PROV, notes=notes)


SEED_NUTS = [
    _nut('nut:LSN8x2', 'Lead-screw nut 8 x 2', 'Tr8x2', 'plain-metal',
         (8, 10.2, 15, 22, 3.5, 1.5, 4, 3.5, 8, 'M3_cap_screw', 2, 2, 0), 'brass_lead_free',
         notes='material assumed brass (common practice) - not stated in the tuple [I]; engaged turns not held'),
    _nut('nut:LSN8x8', 'Lead-screw nut 8 x 8', 'Tr8x8', 'plain-metal',
         (8, 12.75, 19, 25.4, 4.1, 0, 3, 3.5, 9.525, 'M3_cap_screw', 2, 8, 0), 'brass_lead_free',
         notes='material assumed brass [I]; engaged turns not held'),
    _nut('nut:SFU1610', 'Ball nut SFU1610', 'SFU1610', 'ball-nut',
         (16, 28, 42.5, 48, 10, 0, 6, 6, 19, 'M6_cap_screw', 5, 10, 40),
         notes='return / preload mechanism, ball size and C ratings not held (gaps, D-msr-2)'),
    _nut('nut:own-anti-backlash-tr8', 'Printed spring split nut, Tr8 (own design)', 'Tr8x8', 'anti-backlash-split',
         None, 'petg', ('', 'nut-mech:anti-backlash-spring-split'), 'not-designed', 'expired-patent', 'US4131031',
         'D-msr-4: own design after the expired Kerk spring split nut', notes='geometry not generated yet (msr-2)'),
    _nut('nut:own-ball-nut-sfu1610', 'Own ball nut for a 16 x 10 ball screw', 'SFU1610', 'ball-nut', None, '',
         ('nut-mech:return-internal-insert', 'nut-mech:preload-double-nut'), 'not-designed', 'expired-patent',
         'US3580098 + US2978920', 'D-msr-4: own design from expired return / preload patents, bought balls',
         notes='not generated yet (msr-2); return kind is a first choice, open to change'),
]

# ---- shafts (from the existing catalogue / gantry rows) -------------------------------------------------------------
SEED_SHAFTS = [
    dict(name='shaft:tr8x8-300-stainless', thread_size_ref='thread:Tr8x8', material_ref='stainless_a2_a4',
         length_mm=300.0, root_dia_mm=0.0, end_machining_json=_j({}), making_route_ref='',
         catalog_ref='leadscrew-tr8 L300 (mech catalogue)', source='mech_catalog_seed leadscrew-tr8 (stainless only)',
         is_prior=True, provenance_id=PROV, notes='as mech-gantry:z-tr8-rod8 (250 mm travel)'),
    dict(name='shaft:sfu1610-600', thread_size_ref='thread:SFU1610', material_ref='', length_mm=600.0,
         root_dia_mm=0.0, end_machining_json=_j({}), making_route_ref='', catalog_ref='ballscrew-sfu (mech)',
         source='mech-gantry:bridge-sfu1610-mgn15 Y travel 600 mm', is_prior=True, provenance_id=PROV,
         notes='material and root diameter not held: whirl / buckling give unknown until stated (gap)'),
]

# ---- msr-2: the own spring split nut (stated knobs; the spring is a bought part, not designed) -----------------------
SPLIT_NUT_VERSION = 'msr-split-nut-1'
SPLIT_NUT = dict(half_len_mm=10.0, gap_mm=6.0, body_od_mm=26.0, flange_od_mm=34.0, flange_t_mm=4.0, key_wall_mm=1.0,
                 spigot_wall_mm=1.5, key_pin_dia_mm=2.0, key_clearance_mm=0.1,
                 spring_rate_N_per_mm=5.0, spring_free_mm=14.0, spring_solid_mm=4.0, spring_id_mm=12.0,
                 spring_od_mm=16.0, spring_clearance_mm=0.5, solid_margin_mm=1.0, thread_width_fraction=0.5,
                 wear_takeup_min_mm=0.5, drag_torque_max_Nm=0.1, assembly_overtravel_mm=0.5, nut_material='petg',
                 screw_material='stainless-304')

# ---- read-only analyses + one-node solutions -----------------------------------------------------------------------
_A = (
    ('msr-axis-check', 'screw_axis_check',
     {'shaft': 'MechScrewShaft name (or give thread + length + material)', 'thread': 'MechThreadSize name',
      'length_mm': 'unsupported length', 'material_ref': 'mech / core material', 'end_fixity': 'MechScrewEndFixity name',
      'speed_rpm': 'max screw speed', 'axial_load_N': 'max axial load', 'compressive': 'true if the load compresses the screw',
      'nut': 'MechScrewNut name', 'mean_speed_rpm': 'for life', 'mean_load_N': 'for life', 'delta_T_K': 'temperature rise',
      'margin': 'fraction of critical allowed (default 0.8, a KNOB)', 'friction_mu': 'sliding friction (default: '
      'the nut\'s rating row, else mech\'s KNOB)'},
     'One screw axis checked: whirl speed, column buckling, sliding efficiency and back-drive (mech eq rows), nut '
     'bearing pressure and PV, ball-screw L10 life, thermal growth. Missing data -> unknown.'),
    ('msr-thread-geometry', 'thread_geometry', {'thread': 'MechThreadSize name'},
     'A thread size\'s lead, pitch diameter, minor diameter and basic depth from its form row, with the basis.'),
    ('msr-split-nut', 'split_nut',
     {'nut': 'MechScrewNut name (default nut:own-anti-backlash-tr8)', 'axial_load_N': 'reversing axial load to hold '
      'without backlash (required)', 'screw_material': 'screw material (core name, for the friction row)',
      'gap_mm': 'set gap between the halves (default the knob)'},
     'msr-2: the own spring split nut after US4131031 (expired): halves, spigot spacer, keys and a bought spring; '
     'preload against the reversing load, flank pressure, thread shear, spring fit, wear take-up, drag torque.'),
    ('msr-basis-register', 'basis_register', {},
     'Every thread form, nut and nut mechanism with its basis, status and whether the USPTO check is still owed.'),
)
SEED_MSR_ANALYSES = [dict(name=n, domain='mech_screw', callable_ref=('mech_screw.custom.split_nut:' if fn == 'split_nut'
                                                                      else 'mech_screw.custom.screw_checks:') + fn,
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc msr') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('msr-', 'msr-run-', 1)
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


SEED_MSR_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

_TABLES = {'MechThreadForm': SEED_THREAD_FORMS, 'MechThreadSize': SEED_THREAD_SIZES, 'MechScrewShaft': SEED_SHAFTS,
           'MechScrewNut': SEED_NUTS, 'MechScrewNutMechanism': SEED_NUT_MECHANISMS,
           'MechScrewEndFixity': SEED_END_FIXITIES, 'MechScrewPartRating': []}


def _pairs():
    import mech_screw.mech_screw_basis as b
    from polariApiServer.equationDefinition import EquationDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return ([(c, getattr(b, c), rows) for c, rows in _TABLES.items() if rows]
            + [('EquationDefinition', EquationDefinition, SEED_SCREW_EQUATIONS),
               ('AnalysisDefinition', AnalysisDefinition, SEED_MSR_ANALYSES),
               ('SolutionDefinition', SolutionDefinition, SEED_MSR_SOLUTIONS)])


MECH_SCREW_SEED_PAIRS = _pairs()
