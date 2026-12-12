"""@module material_origami.objects.origami._shared - vocabularies the material-origami rows share (arc mor).

Basis rule (Dustin 2026-12-10, D-plw-13 + D-msj-1): every fold-line pattern and joint type carries its basis. Only
open source (commercial + derivatives), cited patents past their full-term date, or cited public domain / prior art.
"""
import json

#: what a row's geometry rests on
BASIS_KINDS = ('prior-art', 'expired-patent', 'open-licence', 'public-domain', 'own', 'bought-standard')
#: may the geometry be used. 'excluded' rows are kept so a check can say WHY something is refused (D-msj-5)
BASIS_STATUSES = ('allowed', 'excluded')
#: how a number was obtained (survey labels): D measured data, V vendor / handbook, I inference
SOURCE_LABELS = ('D', 'V', 'I')
LINE_PATTERN_KINDS = ('plain', 'slot-row', 'lanced-strap', 'perforated', 'kerf-hinge', 'groove')
JOINT_FAMILIES = ('seam', 'tab', 'clinch', 'rivet', 'bolt', 'finger', 'slot-together', 'merge')
#: FOLD v1.2 edge assignments (MIT spec): Mountain, Valley, Flat, Cut, Join; B boundary is the outline
FOLD_ASSIGNMENTS = ('M', 'V', 'F', 'C', 'J')
SHEET_KINDS = ('metal', 'plywood')
ROUTES = ('hand', 'machine')
#: verdicts, worst first
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')
#: D-plw-12 hand limits [I]: 200 N any operator, 400 N strong / occasional
HAND_FORCE_LIMIT_N = 200.0
HAND_FORCE_STRONG_N = 400.0
PROV = 'mor-1'


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default


# ---- mor-2: units, assemblies, joints, damping elements, crush fuses ------------------------------------------------
PROV2 = 'mor-2'
#: what a unit is for in its assembly
UNIT_ROLES = ('structure', 'damper', 'crush-fuse')
#: D-msj-4: how units register (grid / self-locating: errors do not add along a chain)
DATUM_KINDS = ('grid', 'self-locating', 'chain')
#: where a joint or element sits relative to the metal load path (research report 2026-12-11: wood goes in PARALLEL
#: or in SHEAR between metal faces, never as a clamped shim in SERIES)
LOAD_PATHS = ('primary', 'parallel', 'shear-layer', 'series')
#: how a wood-to-metal joint holds: by bearing (slots, dowels, tabs) or by clamp friction (preload decays in wood)
ATTACHMENTS = ('bearing', 'friction-clamp', 'bonded', 'fold-formed')
#: how a crushed fuse stops the machine: a coded break-wire in the hardware enable loop, a geometry lock (the
#: machine cannot reach its working position on a short fuse), or both
DETECTIONS = ('break-wire', 'geometry-lock', 'both', 'none')
FUSE_STATES = ('intact', 'crushed', 'replaced', 'unknown')
#: rigid-body DOF a joint of each family removes (Gruebler / Kutzbach count) [I]: a single clinch, rivet or bolt is
#: taken as a pin (5: rotation about its axis is left); a seam, tab, finger, slot or merge as fixed (6). Override per
#: joint instance with `constrained_dof`.
JOINT_FAMILY_DOF = {'seam': 6, 'tab': 6, 'clinch': 5, 'rivet': 5, 'bolt': 5, 'finger': 6, 'slot-together': 6,
                    'merge': 6}
#: hard limits for wood at a metal interface (research report ORIGAMI_PLYWOOD_DAMPING_RESEARCH, 2026-12-11)
WOOD_MC_CORROSION_MAX_PCT = 15.0   # Zelinka 2014 FPL-GTR-220 (public domain): no corrosion below 15 % MC (Short & Dennis 1997)
WOOD_SURFACE_MAX_C = 80.0          # Wood Handbook 2021 FPL-GTR-282 ch. 18 (public domain): keep below about 80 C
WOOD_REVERSED_FATIGUE_FRAC = 0.28  # Wood Handbook Table 5-17: R = -1 bending, 28-30 % of static at 4-30e6 cycles (low)
WOOD_FATIGUE_TESTED_CYCLES = 30e6  # the top of that table range: more cycles is extrapolation
STAINLESS_KEYS = ('stainless-304', 'stainless-316', 'stainless-300')
SRC_FPL220 = 'Zelinka 2014, FPL-GTR-220 (public domain)'
SRC_WHB = 'Wood Handbook 2021, FPL-GTR-282 (public domain)'
SRC_WAKASHIMA = 'Wakashima et al. 2019, J. Wood Sci. 65:23 (CC BY 4.0): ~15 % clamp force left at 50 years (elastic)'
SRC_MSE = 'modal strain energy: eta = sum eta_i U_i / sum U_i (Everstine & Marcus 1985, NASA NTRS 19850017578, public domain)'
