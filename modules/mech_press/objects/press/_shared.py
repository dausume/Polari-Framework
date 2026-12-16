"""@module mech_press.objects.press._shared - words and cited limits the mech_press rows share (arc mfd, mfd-4)."""
import json

PROV = 'mfd-4'
COMPONENT_KINDS = ('hand-pump', 'electric-pump', 'cylinder', 'insulation-board')
DRIVES = ('hand', 'electric')
COOLING = ('none', 'ventilated-gap', 'water-cooled-bolster')
VERDICTS = ('fails', 'unknown', 'needs-check', 'passes')

NOTES = 'suite AI-Notes/plans/research_notes/hydraulic_hot_press_data.md'
#: cited limits (value, unit, source). Vendor restatements of standards are labelled as such; we did not read the
#: standards' own text.
LIMITS = {
    'hand_force_max_N': (200.0, 'N', 'Ohio State push/pull guidelines (Weston et al.): 2-hand push green band '
                         '214-302 N, 1-hand pull 169-196 N; 200 N for a two-hand pump stroke (toggle_press precedent)'),
    'relief_margin': (1.10, '-', 'ISO 4126-1 / PED 2014/68/EU as restated by Argo-Hytos: overpressure <= 10 % above '
                      'cracking, so working <= set / 1.1 [standard-summary]'),
    'gauge_max_fraction': (0.75, '-', 'ASME B40.100 as restated by Ashcroft: operate at <= 75 % of full scale '
                           '[standard-summary]'),
    'hose_burst_ratio': (4.0, '-', 'Semperit technical information: burst 4:1 working, per SAE / DIN / EN '
                         '[standard-summary]'),
    'oil_limit_C': (65.0, 'C', 'Enerpac L4215 Rev B (2018): hydraulic equipment and oil <= 65 C'),
    'oil_dpdt_bar_K': (17.0, 'bar/K', 'trapped oil, rigid air-free bound: alpha x B = 0.00083 /K x 2.07 GPa '
                       '(The Lee Co., MIL-H-83282) [estimate from cited inputs]'),
    'crosshead_defl_mm_per_m': (0.15, 'mm/m', 'press bed deflection field norm 0.0018 in/ft (The Fabricator, press '
                                'selection part IV)'),
    'degas_min_s': (30.0, 's', 'Xu et al. 2003, J. Wood Sci. (steam release about 30 s)'),
    'open_min_s': (5.0, 's', 'US6849322 (2005): open slowly over about 5-10 s after a degassing step'),
    'steam_ref_panel_mm': (560.0, 'mm', 'Cai et al. 2009, For. Prod. J. 59(4): peak steam pressure changes up to 3.5x '
                           'between 56 and 86 cm panels; no degas time held above 56 cm'),
}
#: judgement knobs (stated, not sourced): reported as knobs in every result
KNOBS = {
    'hand_strokes_max': (150.0, 'strokes', 'KNOB: hand pumping judged practical up to this many strokes per press '
                         'cycle (no ergonomic source for repetitive pumping held)'),
    'rod_yield_factor': (1.5, '-', 'KNOB: static tie-rod stress <= yield / 1.5 (no thread fatigue category held)'),
    'crosshead_yield_factor': (1.5, '-', 'KNOB: static crosshead bending stress <= yield / 1.5, judged as the rods '
                                          '(review 2026-12-15: it passed at stress = yield)'),
}
#: ISO 261 coarse pitch by nominal diameter (mm) for tie rods
ISO_COARSE_PITCH = {20: 2.5, 24: 3.0, 30: 3.5, 36: 4.0, 42: 4.5, 48: 5.0, 56: 5.5, 64: 6.0, 72: 6.0, 80: 6.0, 90: 6.0,
                    100: 6.0}


def loads(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default
