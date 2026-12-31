"""
@module material_origami.material_origami_seed

Seed rows of the material_origami module (arc mor, mor-1). Every value is copied from the two surveys with their labels:
  suite AI-Notes/plans/METAL_FOLD_AND_MERGE_SURVEY.md (§A)  and  MODULAR_SHEET_JOINING_SURVEY.md (§1, B register).
Rulings: D-plw-11..15 (plywood plan §7.6), D-msj-1..7 (joining survey §5).

Basis (D-plw-13 + D-msj-1): fee-lapsed patents count once their full-term date has passed; abandoned applications
(revivable) do not. Patent rows have uspto_confirmed False: the one-time USPTO check is owed before commercial use.
"""
import json

from polariNoCode import graph_builder as gb

from material_origami.objects.origami._shared import PROV

CHECKED = '2026-12-10'
FOLD_SURVEY = 'suite AI-Notes/plans/METAL_FOLD_AND_MERGE_SURVEY.md'
JOIN_SURVEY = 'suite AI-Notes/plans/MODULAR_SHEET_JOINING_SURVEY.md'


def _j(x):
    return json.dumps(x)


# ---- fold physics as equation rows (part-math-models rule): plastic-hinge fold model, fold survey §A.6 [I] --------
SEED_ORIGAMI_EQUATIONS_SPEC = [
    {'name': 'eq-origami-plastic-moment-per-width',
     'description': 'Full plastic moment per unit fold width of a sheet: m = sigma_f t^2 / 4 (N mm per mm).',
     'latex': r'\frac{S \cdot t^{2}}{4}', 'symbols': {'S': 'flow stress sigma_f, MPa', 't': 'thickness, mm'},
     'returns': 'm, N mm/mm', 'basis': 'standard plastic-hinge result [I], fold survey §A.6'},
    {'name': 'eq-origami-fold-torque',
     'description': 'Torque to fold a line: M = 1.5 m b phi. 1.5 allows for strain hardening, friction and '
                    'overbend; phi is the uncut (bridge) fraction of the line, 1 for plain sheet.',
     'latex': r'\frac{3}{2} \cdot m \cdot b \cdot f',
     'symbols': {'m': 'plastic moment per width, N mm/mm', 'b': 'fold width, mm', 'f': 'bridge fraction phi'},
     'returns': 'M, N mm', 'basis': '[I] fold survey §A.6; phi scaling overstates the benefit for poor cut topology'},
    {'name': 'eq-origami-hand-force',
     'description': 'Hand force at the end of a fold lever: F = M / L.',
     'latex': r'\frac{M}{L}', 'symbols': {'M': 'fold torque, N mm', 'L': 'lever length, mm'},
     'returns': 'F, N', 'basis': 'statics'},
    {'name': 'eq-origami-max-hand-thickness',
     'description': 'Thickest sheet a hand route can fold: t = sqrt(4 F L / (1.5 sigma_f b phi)).',
     'latex': r'\sqrt{\frac{4 \cdot F \cdot L}{\frac{3}{2} \cdot S \cdot b \cdot f}}',
     'symbols': {'F': 'hand force limit, N', 'L': 'lever length, mm', 'S': 'flow stress, MPa',
                 'b': 'fold width, mm', 'f': 'bridge fraction phi'},
     'returns': 't, mm', 'basis': 'the three rows above solved for t; reproduces the fold survey §A.6 table'},
]

SEED_ORIGAMI_EQUATIONS = [
    {'name': e['name'], 'description': e['description'], 'source_class': 'OrigamiFoldLine',
     'definition': _j({'latexExpression': e['latex'], 'operationType': 'evaluate',
                       'variableBindings': [{'symbol': s, 'source': {'type': 'runtime'}, 'meaning': m}
                                            for s, m in e['symbols'].items()],
                       'resultSpec': {'type': 'scalar'}, 'returns': e['returns'], 'basis': e['basis'],
                       'provenance': PROV})}
    for e in SEED_ORIGAMI_EQUATIONS_SPEC]


# ---- line patterns -------------------------------------------------------------------------------------------------
def _lp(name, display, kind, sheets, description, params, phi, basis_kind, basis_ref, basis_note, source,
        label='V', licence='', status='allowed', uspto=False, notes=''):
    return dict(name=name, display_name=display, kind=kind, sheet_kinds_json=_j(sheets), description=description,
                params_json=_j(params), bridge_fraction_default=phi, basis_kind=basis_kind, basis_ref=basis_ref,
                basis_status=status, basis_note=basis_note, status_checked_on=CHECKED, uspto_confirmed=uspto,
                licence=licence, source=source, source_label=label,
                equation_refs_json=_j(['eq-origami-fold-torque', 'eq-origami-hand-force']), is_prior=True,
                provenance_id=PROV, notes=notes)


SEED_LINE_PATTERNS = [
    _lp('line-plain', 'Plain fold (no cut)', 'plain', ['metal'],
        'An uncut fold line, bent on a brake or a hand-brake jig.', {}, 1.0, 'prior-art', 'prior-art: press brake',
        'sheet bending is long-standing trade practice', FOLD_SURVEY + ' §A.3'),
    _lp('line-slot-row', 'Straight slot row', 'slot-row', ['metal'],
        'Through-cut slots along the line, joined by bridges; needs only the cutting step, so slots are the default '
        'for laser routes. Gives an inside radius under 2/3 t; not for heavily loaded bends. Approach the final '
        'angle from one side only (overbending and returning cracks the bridges).',
        {'bridge_t': {'min': 1.0, 'note': 'SendCutSend: bridges >= t; Hackaday: >= 0.75t for steel <= 3.2 mm'},
         'bridge_fraction': {'pref': 0.2, 'note': 'bridges total ~20 % of the line (bridge ~ 1/4 slot length)'},
         'relief_gap_t': {'min': 0.5}, 'slots_per_bend': {'pref': 6},
         'inside_radius_t': {'max': 0.667}},
        0.3, 'prior-art', 'prior-art: Hackaday 2016-05-18; SendCutSend hand-bend guide',
        'practitioner rules published by fabricators', 'https://hackaday.com/2016/05/18/the-art-and-science-of-bending-sheet-metal/ ; https://sendcutsend.com/blog/hand-bend-laser-cut-metal/'),
    _lp('line-lanced-strap', 'Stepped-slit (lanced) fold line', 'lanced-strap', ['metal'],
        'Two parallel slit segments on opposite sides of the bend line joined by a transverse jog; end stress-relief '
        'holes wider than t. Patent example: 1.78 mm Al, 0.38 mm kerf, 3.56 mm end holes.',
        {'kerf_t': {'min': 0.0, 'max': 0.99}, 'end_hole_t': {'min': 1.0}},
        0.5, 'expired-patent', 'US6481259B1',
        'priority 2000-08-17; Expired - Lifetime 2020-08-17 (Google Patents)',
        'https://patents.google.com/patent/US6481259B1/en',
        notes='phi default 0.5 is a placeholder for the check when the cut fraction is not given [I]'),
    _lp('line-smile-slit', 'Arcuate (smile) slit fold line', 'lanced-strap', ['metal'],
        'Arcuate slits offset from the bend line by a jog, leaving straps at <= 26 deg to the line. Claims: bend '
        'within +/-0.13 mm, foldable with hand tools, 5-10 re-bend cycles (claims, not tests).',
        {'jog_t': {'max': 1.0, 'pref': 0.3, 'note': '< 0.5t preferred'}, 'kerf_t': {'max': 0.3},
         'strap_t': {'min': 0.5, 'max': 4.0, 'pref': [0.7, 2.5]}, 'strap_angle_deg': {'max': 26}},
        0.5, 'expired-patent', 'US6877349B2 (with US7032426B2, US7152449)',
        'earliest priority 2000-08-17; Expired - fee related, full term 2020-08-17 passed; admitted by D-msj-1',
        'https://patents.google.com/patent/US6877349B2/en'),
    _lp('line-groove', 'Grooved fold line (Durney groove version)', 'groove', ['metal'],
        'A partial-depth groove along the line, with rib ends set back from the bend line. Needs a milling or '
        'grooving step, not a through cut.',
        {'groove_width_t': {'pref': 1.0}, 'groove_depth_frac': {'min': 0.8, 'max': 0.9},
         'rib_end_offset_t': {'min': 5, 'max': 10}},
        1.0, 'expired-patent', 'US7263869',
        'Durney family, priority 2000-08-17; fee related, full term passed; admitted by D-msj-1',
        'https://patents.google.com/patent/US7263869',
        notes='phi 1.0: the groove thins the line rather than cutting it; the torque model does not cover it [I]'),
    _lp('line-v-groove-tape', 'V-groove cut through, tape as hinge, glued (plywood)', 'groove', ['plywood'],
        'A 90 degree V cut from the inside right through the sheet along the fold; tape on the outside holds the parts as a hinge; glue in the V, fold shut, hold until dry. '
        'Works whatever way the outer grain runs. Leaving a wood skin instead of tape is only sensible where the outer grain runs ALONG the fold; across it the skin has to break.',
        {'v_deg': {'pref': 90}, 'skin_mm': {'pref': 0, 'note': '0 = cut through, tape as hinge; a skin is untested here'}}, 0.0, 'prior-art', 'DE3032180A1 (published 1981-09-10)',
        'milled mitre groove, glue, fold shut: described in 1981, application withdrawn (Google Patents); do NOT take its two-glue timing or US20160332322A1\'s blade without a look',
        'https://patents.google.com/patent/DE3032180A1/en', notes='no open strength test of such a corner in thin plywood was found: strips are to be tested; the torque model does not apply (nothing is bent)'),
    _lp('line-kerf-hinge', 'Kerf-bent plywood (living hinge)', 'kerf-hinge', ['plywood'],
        'Straight parallel kerfs across the bend. Denser kerfs give a smaller radius and lower stiffness. MOR falls '
        '77-92 % (8 mm 5-ply poplar, 6-10 mm pitch): non-structural bends only.',
        {'pitch_mm': {'min': 6, 'max': 10, 'note': 'tested range'}}, 1.0, 'prior-art',
        'Condoroteanu et al. 2022, Appl. Sci. 12:4303', 'published and tested pattern; kerfing is old practice',
        'https://www.mdpi.com/2076-3417/12/9/4303', label='D', licence='article CC BY 4.0'),
    _lp('line-kerf-dense-linear', 'Dense linear kerfs in thin plywood (mor-2)', 'kerf-hinge', ['plywood'],
        'Laser-cut straight kerfs at about 3 mm spacing in 3-4 mm birch plywood: the densest linear pattern of 56 '
        'tested; bend radius as low as 50 mm. One specimen per pattern, peak load varied ~80 % between patterns, no '
        'fatigue test: non-structural bends only, cyclic use needs its own tests.',
        {'pitch_mm': {'note': 'about 3 mm (densest linear pattern tested)'}}, 1.0, 'prior-art',
        'Grasos, Ntalos & Ninikas 2026, Appl. Sci. 16:3897', 'published and tested pattern; kerfing is old practice',
        'https://www.mdpi.com/2076-3417/16/8/3897', label='D', licence='article CC BY 4.0'),
    # bent plywood that is GLUED RIGID, from expired patents (Dustin's list 2026-12-30; each read on Google Patents that day). None states a thickness, a radius or a test:
    # curves, not sharp folds, and every radius is unknown until bent here
    _lp('line-kerf-mated', 'Two kerfed sheets glued kerf to kerf, bent cold (plywood)', 'kerf-hinge', ['plywood'],
        'Two plywood strips, each kerfed on one face through the core, kerfs along the outer grain and parallel to the bend, stopping short of the front edge. The kerfed faces are '
        'glued together, bent without steam or heat and held until the glue sets.', {}, 1.0, 'expired-patent', 'US2365334A',
        'filed 1943-09-28, granted 1944-12-19; Expired - Lifetime 1961-12-19 (Google Patents)', 'https://patents.google.com/patent/US2365334A/en',
        notes='kerfs of a set depth: a saw or router, not our laser. That it keeps its shape is asserted, not tested'),
    _lp('line-slit-back-slide', 'Back ply slit, slides and closes while the glue is wet (plywood)', 'kerf-hinge', ['plywood'],
        'The back ply is loosened from the core across the bend and slit, leaving a gap; glue goes in; while it is wet the board is bent, the back slides and closes the gap; held until set.',
        {}, 1.0, 'expired-patent', 'US2074854A', 'filed 1936-10-27, granted 1937-03-23; Expired - Lifetime 1954-03-23 (Google Patents)',
        'https://patents.google.com/patent/US2074854A/en', notes='the ply must be loosened inside the board: easiest when the plywood is pressed here'),
    _lp('line-kerf-filled', 'Slanted kerfs, steamed, bent, dried and filled (plywood)', 'kerf-hinge', ['plywood'],
        'Parallel saw kerfs through the full thickness, about 45 degrees to the plank and 45 to 20 degrees to its face, ending 3 to 4 in before the edges; bent on a form with wet steam or hot water, '
        'dried with warm air, then the kerfs filled with a setting waterproof plastic. For curves in two directions (boat planking).', {}, 1.0, 'expired-patent', 'US2980153A',
        'filed 1958-11-12, granted 1961-04-18; Expired - Lifetime 1978-04-18 (Google Patents)', 'https://patents.google.com/patent/US2980153A/en'),
    _lp('line-j-section-joinder', 'J-section joinder tab (excluded)', 'lanced-strap', ['metal'],
        'Industrial Origami J-tab with ramped snap.', {}, 1.0, 'expired-patent', 'US2006/0277965A1',
        'abandoned application (2010) - abandoned applications can be revived by petition, so not "cannot be '
        'reopened"', 'https://patents.google.com/patent/US20060277965A1/en', status='excluded',
        notes='kept so a check can say why it is refused (D-msj-5)'),
]


# ---- fold capabilities ---------------------------------------------------------------------------------------------
_AL = 'Aircraft Spruce catalogue p.41 (Aluminum Association-style table), aircraftspruce.com/pdf/2026Individual/Cat26041.pdf'
_AL_RADIUS = {  # temper -> {t: (low, high)} in multiples of t, 90 deg cold bend
    ('al-1100', 'O'): {0.8: (0, 0), 1.6: (0, 0), 3.2: (0, 0)},
    ('al-3003', 'H14'): {0.8: (0, 0), 1.6: (0, 0), 3.2: (0, 1)},
    ('al-5052', 'H32'): {0.8: (0, 0), 1.6: (0, 0), 3.2: (0, 1)},
    ('al-5052', 'H34'): {0.8: (0, 0), 1.6: (0, 1), 3.2: (0.5, 1.5)},
    ('al-6061', 'O'): {0.8: (0, 0), 1.6: (0, 0), 3.2: (0, 0)},
    ('al-6061', 'T4'): {0.8: (0, 1), 1.6: (0.5, 1.5), 3.2: (1, 2)},
    ('al-6061', 'T6'): {0.8: (0.5, 1.5), 1.6: (1, 2), 3.2: (1.5, 3), 4.8: (2, 4)},
}
_CU = 'Aurubis datasheets C11000 / C26000 (r/t, 90 deg, GW = bend axis across rolling, BW = along)'
_SLOTS = 'https://hackaday.com/2016/05/18/the-art-and-science-of-bending-sheet-metal/ ; https://sendcutsend.com/blog/hand-bend-laser-cut-metal/'
_K = 'Kalpakjian & Schmid, Manufacturing Engineering and Technology, Table 7.2 (soft condition) [handbook]'


def _fc(material_key, temper, t, key, value, low, high, unit, label, source, notes=''):
    tag = ('%g' % t).replace('.', 'p') if t else 'any'
    return dict(name='fold-%s-%s-%s-%s' % (material_key, temper.lower() or 'any', tag, key.replace('_', '-')),
                material_key=material_key, material_ref='', temper=temper, thickness_mm=t, line_pattern_ref='',
                key=key, value=value, low=low, high=high, unit=unit, source_label=label, source=source,
                is_prior=True, provenance_id=PROV, notes=notes)


SEED_FOLD_CAPABILITIES = (
    [_fc(mk, tp, t, 'min_radius_t', hi, lo, hi, 't', 'V', _AL,
         'use the high end: the table says the small end only "with extreme caution"')
     for (mk, tp), byt in _AL_RADIUS.items() for t, (lo, hi) in byt.items()]
    + [_fc('cu-c110', 'soft', 0, 'min_radius_t', 0, 0, 0, 't', 'V', _CU),
       _fc('cu-c110', 'H02', 0, 'min_radius_t', 0.5, 0, 0.5, 't', 'V', _CU, 'GW 0 / BW 0.5: high = along the rolling direction'),
       _fc('brass-c260', 'soft', 0, 'min_radius_t', 0, 0, 0, 't', 'V', _CU),
       _fc('brass-c260', 'H02', 0, 'min_radius_t', 0, 0, 0, 't', 'V', _CU),
       _fc('steel-dc01', 'annealed', 0, 'min_radius_t', 0.5, 0.5, 0.5, 't', 'V', _K, 'low-carbon steel, soft'),
       _fc('ss-304', 'annealed', 0, 'min_radius_t', 0.5, 0.5, 0.5, 't', 'V', _K,
           'austenitic stainless, soft; Protocase stocks ~0.8-1t for 304 2B 1.27 mm'),
       # flow stress sigma_f = midpoint of yield and UTS [I], fold survey §A.6 table
       ]
    + [_fc(mk, tp, 0, 'flow_stress_MPa', s, s, s, 'MPa', 'I', FOLD_SURVEY + ' §A.6 (midpoint of yield and UTS)')
       for mk, tp, s in (('steel-dc01', 'annealed', 300), ('ss-304', 'annealed', 400), ('ss-430', 'annealed', 380),
                         ('al-5052', 'H32', 225), ('al-6061', 'O', 110), ('al-6061', 'T6', 290),
                         ('cu-c110', 'soft', 150), ('cu-c110', 'H02', 285),
                         ('brass-c260', 'soft', 260), ('brass-c260', 'H02', 390))]
    # mor-2: kerf-bent birch plywood (PF-bonded), only for the dense linear kerf pattern it was measured with
    + [dict(_fc('plywood-birch', 'pf-bonded', t, 'min_radius_t', 50.0 / t, 50.0 / t, 50.0 / t, 't', 'D',
                'Grasos, Ntalos & Ninikas 2026, Appl. Sci. 16:3897 (CC BY 4.0)',
                '"as low as 50 mm" with ~3 mm linear kerfs; one specimen per pattern'),
            line_pattern_ref='line-kerf-dense-linear',
            name='fold-plywood-birch-pf-bonded-%s-min-radius-t-kerf-dense' % ('%g' % t))
       for t in (3.0, 4.0)]
    # where slotting the line is published practice (read 2026-12-30). Trade guides: no strength or fatigue test in either, and Hackaday calls it "a no-no for heavy load-bearing parts"
    + [_fc('steel-dc01', 'annealed', 3.2, 'slots_allowed', 1, 1, 1, 'bool', 'V', _SLOTS, 'Hackaday: "a density of 20% for up to 1/8\" steel"; thicker is not covered. Low-carbon steel taken for its "steel"'),
       _fc('al-5052', 'H32', 3.2, 'slots_allowed', 1, 1, 1, 'bool', 'V', _SLOTS, 'SendCutSend: 5052 "better for forming than many other aluminum alloys"; its temper is not named; its aluminum example is 0.125 in')]
    + [_fc('al-6061', 'T6', 0, 'slots_allowed', 0, 0, 0, 'bool', 'I', FOLD_SURVEY + ' §A.3',
           'slotted lines force a radius under 2/3 t, below the T6 minimum: fold 6061 in O or T4 and age after')]
)


# ---- joint types (joining survey §1 + B register) ------------------------------------------------------------------
def _jt(name, display, family, retention, description, rules, materials, t_min, t_max, sheets, sealing, separable,
        adds, fold_formed, basis_kind, basis_ref, basis_note, source, label='V', licence='', status='allowed',
        standards=(), notes=''):
    return dict(name=name, display_name=display, family=family, retention_scheme=retention, description=description,
                geometry_rules_json=_j(rules), materials_json=_j(materials), t_min_mm=t_min, t_max_mm=t_max,
                sheet_kinds_json=_j(sheets), sealing=sealing, separable=separable, adds_material=adds,
                fold_formed=fold_formed, basis_kind=basis_kind, basis_ref=basis_ref, basis_status=status,
                basis_note=basis_note, status_checked_on=CHECKED, uspto_confirmed=False, licence=licence,
                source=source, source_label=label, hand_route='', machine_route='', standards_json=_j(list(standards)),
                is_prior=True, provenance_id=PROV, notes=notes)


_DUCTILE = [{'material_key': k, 'allowed': True} for k in ('steel-dc01', 'ss-304', 'al-3003', 'al-5052', 'al-6061',
                                                           'cu-c110', 'brass-c260')]
SEED_JOINT_TYPES = [
    _jt('joint-pittsburgh-lock', 'Pittsburgh lock seam', 'seam', 'seam',
        'Longitudinal corner seam: a pocket edge folded into a double hem receives a single flanged edge, which is '
        'then hammered or rolled over. Closes box sections.',
        {'pocket_allowance': '2W + 4.8 mm', 'flange_allowance': 'W - 1.6 mm', 'example': '1/4 in lock uses 17.5 mm',
         'pocket_depth_mm': [7.9, 15.9]},
        _DUCTILE, 0.45, 1.6, ['metal'], 'sealant', False, False, True, 'expired-patent',
        'US2436383 (prior art by 1946)', 'granted 1948-02-24, Expired - Lifetime; names the Pittsburgh lock as a '
        'known joint', 'https://patents.google.com/patent/US2436383', standards=['SMACNA duct construction (geometry tables not retrieved)']),
    _jt('joint-grooved-seam', 'Grooved seam (pipe / flat lock)', 'seam', 'seam',
        'Two hooked edges interlocked and grooved flat with a hand groover and hammer.',
        {'total_allowance': '3W split across the two edges', 'groover_width': 'W + 1.6 mm',
         'groover_range_mm': [2.4, 7.9]},
        _DUCTILE, 0.2, 1.0, ['metal'], 'sealant (solder or sealant only)', False, False, True, 'public-domain',
        'US Navy tinsmith training manual, fig. 12-30', 'US government work',
        'https://enginemechanics.tpub.com/14119/Figure-12-30-Layout-Of-Pittsburgh-Lock-Seam-369.html',
        notes='no strength data found (gap)'),
    _jt('joint-standing-seam', 'Standing seam (single / double lock)', 'seam', 'seam',
        'Upturned edges locked together above the panel; sheds water, not pressure-tight.',
        {'seam_height_mm': {'min': 25}, 'lock_mm': 13, 'min_slope': '1 in/ft without snow, 3 in/ft with snow'},
        _DUCTILE, 0.5, 1.0, ['metal'], 'shed', False, False, True, 'prior-art',
        'Copper Development Association, Copper in Architecture: joints and seams',
        'long-published trade practice [I: the citation shows publication, not age]',
        'https://copper.org/applications/architecture/arch_dhb/arch-details/basic_details/joints_and_seams2.php'),
    _jt('joint-snap-lock', 'Snap-lock (button punch) seam', 'seam', 'seam',
        'A pocket with punched buttons that catch a male edge pushed in. Not for aluminium or soft metals.',
        {'pocket_mm': {'min': 15.9}},
        [{'material_key': 'steel-dc01', 'allowed': True}, {'material_key': 'ss-304', 'allowed': True},
         {'material_key': 'al-*', 'allowed': False, 'why': "Machinery's Handbook: not for Al or soft metals"}],
        0.45, 0.9, ['metal'], 'sealant', False, False, True, 'prior-art', "Machinery's Handbook 31st ed., duct seams",
        'published handbook; copy only the seam profile (machine improvements may be patented)',
        'https://online.flippingbook.com/view/954192180/1609'),
    _jt('joint-tab-slot', 'Tab and slot (self-fixturing)', 'tab', 'tab-lock',
        'A tab through a slot; the parts self-register, so a compression jig only presses (D-plw-14).',
        {'slot_width': 'tab width + 2 x cut tolerance', 'slot_length': 't + thickness tolerance',
         'start_clearance_mm_per_side': 0.13, 'slip_fit_mm': 0.25, 'tab_width': '>= 2t or 3.2 mm',
         'tab_length': '<= 5 x width'},
        _DUCTILE, 0.0, 0.0, ['metal', 'plywood'], 'none', True, False, True, 'prior-art',
        'prior-art: SendCutSend / Protolabs design guides', 'published fabricator rules',
        'https://sendcutsend.com/ (tab-and-slot design blog); https://www.protolabs.com/services/sheet-metal-fabrication/design-guidelines/'),
    _jt('joint-twist-tab', 'Twist tab', 'tab', 'tab-lock',
        'A tab through an obovate slot with widened ends, twisted so its corner wings clamp. No dimensions in the '
        'patent: geometry to be set by test.',
        {}, _DUCTILE, 0.0, 0.0, ['metal'], 'none', False, False, True, 'expired-patent', 'US2722625A',
        'filed 1951-05-25, Expired - Lifetime 1972-11-01', 'https://patents.google.com/patent/US2722625A/en'),
    _jt('joint-round-clinch', 'Round clinch (lance-free)', 'clinch', 'clinch',
        'Punch and die draw both sheets into a button with a lateral interlock; no added material. Clinch 6061 in '
        'O / T4 and age afterwards (T6 cracks at the button).',
        {'stack_mm': [1, 6], 'die_dia_mm': [3, 8], 'joining_force_kN': [25, 75]},
        [{'material_key': 'al-6061', 'tempers': ['O', 'T4'], 'allowed': True},
         {'material_key': 'al-6061', 'tempers': ['T6'], 'allowed': False, 'why': 'cracks at the clinch bottom'},
         {'material_key': 'al-5052', 'allowed': True}, {'material_key': 'steel-dc01', 'allowed': True},
         {'material_key': 'ss-304', 'allowed': True, 'why': '<= 500 MPa (vendor range)'},
         {'material_key': 'cu-c110', 'allowed': True}, {'material_key': 'brass-c260', 'allowed': True}],
        0.5, 3.0, ['metal'], 'gas-tight (vendor claim)', False, False, True, 'expired-patent', 'US4459735A',
        'priority 1980-09-08, granted 1984-07-17, Expired - Lifetime 2001-07-17',
        'https://patents.google.com/patent/US4459735A/en',
        notes='range values: Boellhoff/Attexor RIVCLINCH vendor data [V]; machine tool improvements (TOX, Eckold) '
              'are excluded until checked'),
    _jt('joint-edge-joinder', 'Edge joinder (dovetails + retention folds + keeper)', 'tab', 'tab-lock',
        'Interlocking edge dovetails held by retention folds and a keeper. Geometry not yet extracted from the '
        'patent text (gap).', {}, _DUCTILE, 0.0, 0.0, ['metal'], 'none', False, False, True, 'expired-patent',
        'US7640775', 'Expired - fee related; adjusted full term ended 2021-12-29; admitted by D-msj-1',
        'https://patents.google.com/patent/US7640775'),
    _jt('joint-blind-rivet', 'Blind rivet (bought)', 'rivet', 'fastener',
        'Bought break-mandrel blind rivet; fallback or separable node only (D-msj-2). Isolate dissimilar metals.',
        {'edge_distance': '>= 1.5 d0 (EN 1993-1-3 §8)'}, _DUCTILE, 0.45, 4.0, ['metal'], 'none', False, True, False,
        'bought-standard', 'ISO 15977-15983', 'bought part; the standard forms are not in the register as geometry '
        'to reproduce', 'https://www.iso.org/', standards=['ISO 15977', 'ISO 15981', 'ISO 15983', 'EN 1993-1-3 §8']),
    _jt('joint-plywood-tie', 'Plywood TIE / bowtie joint (WikiHouse Skylark)', 'slot-together', 'tab-lock',
        'A CNC-cut bowtie key joining two plywood parts. 2-3 mm seating slop per joint: count it in stack-up. '
        'Share-alike: derived blocks stay CC BY-SA.', {'plywood_t_mm': 18, 'seating_slop_mm': [2, 3]},
        [{'material_key': 'plywood', 'allowed': True}], 18.0, 18.0, ['plywood'], 'none', True, False, False,
        'open-licence', 'WikiHouse Skylark', 'CC BY-SA 4.0 statement on the Skylark 250 drawing',
        'https://www.wikihouse.cc/guides/design', licence='CC BY-SA 4.0'),
    _jt('joint-finger', 'Finger / box joint (generated)', 'finger', 'tab-lock',
        'Generated by boxes.py run as an external engine (GPL-3.0); its outputs are our parts. Fails by '
        'delamination at the contact; no kN measured.', {}, [{'material_key': 'plywood', 'allowed': True}],
        3.0, 18.0, ['plywood'], 'none', False, False, False, 'open-licence', 'boxes.py',
        'GPL-3.0, LICENSE.txt read 2026-12-10', 'https://github.com/florianfesti/boxes/blob/master/LICENSE.txt',
        licence='GPL-3.0'),
]

# ---- joint capabilities (joining survey §1 data tables) ------------------------------------------------------------
def _jc(name, joint, a, b, ta, tb, key, value, low, high, unit, label, source, condition='', notes=''):
    return dict(name=name, joint_type_ref=joint, material_a=a, material_b=b, t_a_mm=ta, t_b_mm=tb, key=key,
                value=value, low=low, high=high, unit=unit, source_label=label, source=source, condition=condition,
                is_prior=True, provenance_id=PROV, notes=notes)


SEED_JOINT_CAPABILITIES = [
    _jc('jc-clinch-al5052-dp980-shear', 'joint-round-clinch', 'al-5052', 'steel-dp980', 1.5, 1.0, 'shear_kN',
        3.0, 2.84, 3.15, 'kN', 'D', 'Fu et al. 2024, Metals 14:767', 'Al tears'),
    _jc('jc-clinch-al5052-dp980-peel', 'joint-round-clinch', 'al-5052', 'steel-dp980', 1.5, 1.0, 'peel_kN',
        1.1, 1.08, 1.12, 'kN', 'D', 'Fu et al. 2024, Metals 14:767'),
    _jc('jc-clinch-vendor-shear', 'joint-round-clinch', '', '', 0.0, 0.0, 'shear_kN', 0.0, 1.0, 8.0, 'kN', 'V',
        'Boellhoff/Attexor RIVCLINCH range', 'stack 1-6 mm, die 3-8 mm', 'vendor range across sizes: plan with a test, not the high end'),
    _jc('jc-rivet-4p8-al-steel-shear', 'joint-blind-rivet', '', '', 0.0, 0.0, 'shear_kN', 0.0, 1.2, 1.8, 'kN', 'V',
        'Wuerth ISO 15977; GESIPA (tested to ISO 14589)', '4.8 mm Al/steel break-mandrel'),
    _jc('jc-rivet-4p8-al-steel-tension', 'joint-blind-rivet', '', '', 0.0, 0.0, 'tension_kN', 0.0, 1.7, 2.7, 'kN',
        'V', 'Wuerth ISO 15977; GESIPA (tested to ISO 14589)', '4.8 mm Al/steel break-mandrel'),
    _jc('jc-tie-radiata-18-tension', 'joint-plywood-tie', 'plywood-radiata', 'plywood-radiata', 18.0, 18.0,
        'tension_kN', 7.08, 6.36, 7.80, 'kN', 'D', 'Sandoval et al. 2025, Materials 18:4738',
        'standard panel, n = 4, mean +/- 1 sd'),
    _jc('jc-tie-radiata-18-shear', 'joint-plywood-tie', 'plywood-radiata', 'plywood-radiata', 18.0, 18.0,
        'shear_kN', 7.90, 7.27, 8.53, 'kN', 'D', 'Sandoval et al. 2025, Materials 18:4738',
        'standard panel, n = 4, mean +/- 1 sd'),
]


# ---- read-only analyses + one-node solutions -----------------------------------------------------------------------
_A = (
    ('mor-fold-check', 'fold_check',
     {'material_key': 'alloy family, e.g. al-6061', 'temper': 'O / T4 / T6 / H32 / annealed ...',
      'thickness_mm': 'sheet t', 'inside_radius_mm': 'planned inside radius', 'line_pattern': 'OrigamiLinePattern name',
      'fold_width_mm': 'fold length b', 'bridge_fraction': 'phi (blank = pattern default)', 'route': 'hand / machine',
      'lever_m': 'hand lever length, m', 'pattern_params': 'actual pattern values in multiples of t (JSON)'},
     'One fold checked: line-pattern basis, pattern geometry rules, minimum radius, slots allowed in this temper, '
     'and the hand force against 200 N (D-plw-12).'),
    ('mor-fold-line-check', 'fold_line_check', {'fold_line': 'OrigamiFoldLine name'},
     'A stored fold line checked against its sheet (same checks as mor-fold-check).'),
    ('mor-joint-options', 'joint_options',
     {'material_key': 'alloy family', 'temper': 'temper', 'thickness_mm': 'sheet t', 'sheet_kind': 'metal / plywood',
      'demand_kN': 'member demand per joint (optional, D-msj-3: joint low >= 2x)'},
     'Joint types usable for a material and thickness, fold-formed first (D-msj-2), with their basis and data.'),
    ('mor-basis-register', 'basis_register', {},
     'Every line pattern and joint type with its basis, status and whether the USPTO check is still owed.'),
    # mor-2 (2026-12-11)
    ('mor-unit-check', 'assembly_checks:unit_check', {'unit': 'OrigamiUnit name'},
     'Every fold of every sheet of a folded unit, through mor-fold-line-check (worst verdict).'),
    ('mor-assembly-check', 'assembly_checks:assembly_check', {'assembly': 'OrigamiAssembly name'},
     'An assembly of joined units: mobility (Gruebler 3-D), error budget and closure (D-msj-4), the wood-at-metal '
     'hard limits (MC <= 15 %, <= 80 C, aluminium isolated, stainless fasteners, bearing not clamping, never wood in '
     'series) and its units\' folds.'),
    ('mor-damping-check', 'assembly_checks:damping_check', {'element': 'OrigamiDampingElement name'},
     'A wood damping element against a ringing metal mode: placement (series refused), the mode loss factor by modal '
     'strain energy, the band\'s measured conditions, and reversed-bending fatigue (<= 28 % MOR).'),
)
SEED_MOR_ANALYSES = [dict(name=n, domain='material_origami', callable_ref='material_origami.custom.' + (fn if ':' in fn else 'origami_checks:' + fn),
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc mor') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('mor-', 'mor-run-', 1)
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


SEED_MOR_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


# the analysis / solution rows are code-owned: their callable, params and graph converge on a node that already holds
# them (`_converge`, as the motors seeds), so a changed check reaches every node (review 2026-12-15)
def _pairs():
    from material_origami.material_origami_basis import (OrigamiFoldCapability, OrigamiJointCapability,
                                                         OrigamiJointType, OrigamiLinePattern)
    from polariApiServer.equationDefinition import EquationDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('OrigamiLinePattern', OrigamiLinePattern, SEED_LINE_PATTERNS),
            ('OrigamiFoldCapability', OrigamiFoldCapability, SEED_FOLD_CAPABILITIES),
            ('OrigamiJointType', OrigamiJointType, SEED_JOINT_TYPES),
            ('OrigamiJointCapability', OrigamiJointCapability, SEED_JOINT_CAPABILITIES),
            ('EquationDefinition', EquationDefinition, SEED_ORIGAMI_EQUATIONS),
            ('AnalysisDefinition', AnalysisDefinition,
             [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_MOR_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition,
             [dict(r, _converge=('definition', 'contract_json')) for r in SEED_MOR_SOLUTIONS])]


MATERIAL_ORIGAMI_SEED_PAIRS = _pairs()
