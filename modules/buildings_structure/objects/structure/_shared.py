"""@module buildings_structure.objects.structure._shared - the words the structure rows share (arc bld, slice bld-6).

Units of every structure row: N, mm, MPa (so a line load is N/mm, which is the same number as kN/m).
"""
import json

PROV = 'bld-6'
#: the engine (MIT, github.com/JWock82/Pynite). 2.0.2 is the newest release whose stated requirements fit the image's
#: numpy 2.1.3; from 2.1.0 on the package asks for numpy >= 2.4.0.
ENGINE = 'PyNiteFEA'
ENGINE_IMPORT = 'Pynite'
ENGINE_VERSION = '2.0.2'
#: verdicts, worst first (as the other making-mechanics modules)
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')
#: how the ends of a proof beam are held, left to right. 'pin' holds position, 'fixed' holds position and rotation,
#: 'free' holds nothing.
SUPPORTS = ('pin', 'fixed', 'free')
#: what a proof's expected value is a multiple of
FORMS = ('w*l', 'w*l^2', 'w*l^4/(E*I)')
QUANTITIES = ('reaction', 'moment', 'deflection')
#: where a member case's span comes from. A bought length is not a design span: it is only the longest the piece can be.
SPAN_BASES = ('bought-length-upper-bound', 'stated-in-design')
#: 'unit' = 1 N/mm, to show stiffness and stress per unit of load; no design load is claimed.
LOAD_BASES = ('unit', 'stated-in-design')
#: which way the cross-section is loaded: 'edge' bends about the strong axis (a joist), 'flat' about the weak one
ORIENTATIONS = ('edge', 'flat')


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
