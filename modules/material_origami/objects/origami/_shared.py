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
