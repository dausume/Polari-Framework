"""
@module mech_belts.objects.belt._shared

Vocabulary of mech_belts (arc mbl-1; suite AI-Notes/plans/MECH_BELTS_RAILS_PLAN.md).
"""
import json
import re

PROV = 'mbl-1'
EVIDENCE = ('V', 'I', 'D', 'A')


def loads(text, default=None):
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def slug(s):
    return re.sub(r'[^a-z0-9.]+', '-', str(s).lower()).strip('-')
