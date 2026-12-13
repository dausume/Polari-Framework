"""
@module mech_axis_specs.objects.axis._shared

Vocabulary of mech_axis_specs (arc mas; suite AI-Notes/plans/MECH_AXIS_SPECS_PLAN.md).
"""
import json
import re

PROV = 'mas-1'
#: the one-week continuous bar (long-term limits are hard): no spec may ask for less
WEEK_H = 168.0
#: candidate status, worst first; a match takes the worst of its parts
STATUSES = ('fails', 'unknown', 'derived-ok', 'proven')
ROLES = ('belt', 'drive-pulley', 'idler', 'guide')
GUIDE_KINDS = ('mech-guide:profile-rail', 'mech-guide:round-rod-bushing')
DRIVE_KINDS = ('mech-drive:belt-linear',)
BELT_LAYOUTS = ('open-ends-clamped',)


def loads(text, default=None):
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def slug(s):
    return re.sub(r'[^a-z0-9.]+', '-', str(s).lower()).strip('-')


def worst(statuses):
    s = [x for x in statuses if x in STATUSES]
    return min(s, key=STATUSES.index) if s else 'unknown'
