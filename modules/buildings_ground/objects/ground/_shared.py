"""@module buildings_ground.objects.ground._shared - the words the ground rows share (arc bld, slice bld-7).

Units of the served analysis: kPa, m, kN/m3, kN, degrees. A proof row keeps the units its source prints.
"""
import json

PROV = 'bld-7'
#: verdicts, worst first (as the other making-mechanics modules). 'computed' is not a pass: an ultimate bearing
#: capacity is a number about the soil, not a judgement of a foundation.
VERDICTS = ('refused', 'unknown', 'computed')
#: the unit systems a proof's inputs may be printed in
UNIT_SYSTEMS = ('ksf-ft-kip', 'kPa-m-kN')


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
