"""@module laminate_mechanics.objects.laminate._shared - what the laminate rows share (arc lmc).

The rows mirror composipy's core objects (composipy 1.7.5, MIT, github.com/rafaelpsilva07/composipy): one treeObject
per library class, its fields the constructor arguments, so a laminate is a set of referenceable rows and the library
object is built from them on demand (custom/composipy_bridge.py). Units: MPa, mm, N/mm (line loads), N (moments per
width: N mm / mm).
"""
import json

ENGINE = 'composipy'
ENGINE_VERSION = '1.7.5'
PROV = 'lmc-1'
#: composipy's edge-constraint vocabulary for PlateStructure (translations / rotations held at an edge)
EDGE_DOFS = ('TX', 'TY', 'TZ', 'RX', 'RY', 'RZ')
EDGES = ('x0', 'xa', 'y0', 'yb')
#: verdicts, worst first (as the other making-mechanics modules)
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
