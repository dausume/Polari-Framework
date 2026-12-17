"""@module tolerancing.objects.tol._shared - vocabularies the tolerancing rows share (arc gdt).

Polari GD&T: metric only (mm for sizes and zones, micrometres for ISO deviations). Every rule is cited to a FREE
published standard (TolSource rows): IS 919-1:1993 (identical to ISO 286-1:1988) for sizes and fits, IS 8000-1:1985
(identical to ISO 1101:1983) for the geometrical characteristics, IS 8000-2:1992 (identical to ISO 2692:1988) for the
maximum material principle; IS 14962-1/-2:2001 (identical to ISO 965-1/-2:1998) for ISO metric screw thread tolerances
(gdt-2). No paid standard is read or quoted; the numbers are facts restated, never the text.
A missing tolerance makes a check 'unknown', never 'passes'.
"""
import json

PROV = 'gdt-1'
UNITS = 'mm'
VERDICTS = ('fails', 'refused', 'unknown', 'passes')
FEATURE_KINDS = ('hole', 'shaft', 'other')
DATUM_KINDS = ('plane', 'axis', 'median-plane', 'point', 'common-axis')
MATERIAL_MODIFIERS = ('', 'MMC', 'LMC')
ZONE_SHAPES = ('width', 'diameter')
FIT_INTENTS = ('', 'clearance', 'transition', 'interference')
STACK_METHODS = ('worst-case', 'rss')
CAPABILITY_BASES = ('knob', 'measured', 'cited')
THREAD_KINDS = ('internal', 'external')
GENERAL_SCOPES = ('family', 'variant', 'machine-project')

#: IS 8000-1:1985 Table 1 (p.4): characteristic -> (group, features, unicode symbol, subclause).
#: features: 'single' = never a datum; 'single-or-related' = a datum is optional; 'related' = a datum is required.
CHARACTERISTICS = {
    'straightness': ('form', 'single', '⏤', '14.1'),
    'flatness': ('form', 'single', '⏥', '14.2'),
    'circularity': ('form', 'single', '○', '14.3'),
    'cylindricity': ('form', 'single', '⌭', '14.4'),
    'profile-line': ('form', 'single-or-related', '⌒', '14.5'),
    'profile-surface': ('form', 'single-or-related', '⌓', '14.6'),
    'parallelism': ('orientation', 'related', '∥', '14.7'),
    'perpendicularity': ('orientation', 'related', '⟂', '14.8'),
    'angularity': ('orientation', 'related', '∠', '14.9'),
    'position': ('location', 'related', '⌖', '14.10'),
    'coaxiality': ('location', 'related', '◎', '14.11'),
    'symmetry': ('location', 'related', '⌯', '14.12'),
    'circular-runout': ('runout', 'related', '↗', '14.13'),
    'total-runout': ('runout', 'related', '⌰', '14.14'),
}
#: IS 8000-2:1992 clause 4: the maximum material principle applies to AXES or MEDIAN PLANES of features of size, so
#: only these characteristics may carry MMC / LMC (straightness meaning the straightness of an axis).
MATERIAL_MODIFIABLE = ('straightness', 'parallelism', 'perpendicularity', 'angularity', 'position', 'coaxiality',
                       'symmetry')


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
