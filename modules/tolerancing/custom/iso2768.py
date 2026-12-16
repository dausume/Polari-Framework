"""
@module tolerancing.custom.iso2768

General tolerances by IS 2102-1 / -2 (= ISO 2768-1 / -2), metric. A designation such as 'm', 'mK' or 'mK-E'
(clause 6 of part 2) is parsed into the linear class (f m c v) and the geometrical class (H K L).

  parse(designation)                 -> (linear, geometric, envelope) or None
  linear(nominal_mm, cls)            +/- for a linear size (Table 1); below 0.5 mm the standard says to indicate it
  broken_edge(nominal_mm, cls)       +/- for an external radius / chamfer height (Table 2)
  angular(shorter_side_mm, cls)      +/- minutes of arc (Table 3)
  geometric(kind, length_mm, cls)    straightness / flatness / perpendicularity / symmetry / runout (part 2)
"""
import re

from tolerancing.custom import iso2768_data as T

_DES = re.compile(r'^(?:ISO\s*2768-?)?([fmcv])?([HKL])?(-E)?$')


def parse(designation):
    m = _DES.match(str(designation or '').strip())
    if not m or not (m.group(1) or m.group(2)):
        return None
    return m.group(1) or '', m.group(2) or '', bool(m.group(3))


def _pick(edges, values, x, first_from=None):
    for i, hi in enumerate(edges):
        if hi is None or x <= hi:
            if i == 0 and first_from is not None and x < first_from:
                return 'below'
            return values[i]
    return 'above'


def linear(nominal_mm, cls):
    if cls not in T.LINEAR:
        return dict(ok=False, verdict='refused', why='linear class must be f, m, c or v (got %r)' % cls)
    v = _pick(T.LINEAR_EDGES, T.LINEAR[cls], float(nominal_mm), first_from=0.5)
    if v == 'below':
        return dict(ok=False, verdict='refused', why='below 0.5 mm the deviation is indicated at the size (Table 1 note)')
    if v in ('above', None):
        return dict(ok=False, verdict='refused', why='no class %s value for %g mm (Table 1)' % (cls, nominal_mm))
    n = float(nominal_mm)
    return dict(ok=True, nominal_mm=n, plus_minus_mm=v, max_mm=round(n + v, 6), min_mm=round(n - v, 6),
                tolerance_class='ISO 2768-%s' % cls, basis=T.CITE_1, source=T.SOURCE_1)


def broken_edge(nominal_mm, cls):
    if cls not in T.BROKEN:
        return dict(ok=False, verdict='refused', why='linear class must be f, m, c or v')
    v = _pick(T.BROKEN_EDGES, T.BROKEN[cls], float(nominal_mm), first_from=0.5)
    if v == 'below':
        return dict(ok=False, verdict='refused', why='below 0.5 mm the deviation is indicated at the size (Table 2 note)')
    return dict(ok=True, nominal_mm=float(nominal_mm), plus_minus_mm=v, basis=T.CITE_1, source=T.SOURCE_1)


def angular(shorter_side_mm, cls):
    if cls not in T.ANGULAR_MIN:
        return dict(ok=False, verdict='refused', why='linear class must be f, m, c or v')
    v = _pick(T.ANGULAR_EDGES, T.ANGULAR_MIN[cls], float(shorter_side_mm))
    return dict(ok=True, plus_minus_arcmin=v, plus_minus_deg=round(v / 60.0, 6), basis=T.CITE_1, source=T.SOURCE_1)


_GEO = {'straightness': ('FLATNESS', 'FLAT_EDGES'), 'flatness': ('FLATNESS', 'FLAT_EDGES'),
        'perpendicularity': ('PERPENDICULARITY', 'REL_EDGES'), 'symmetry': ('SYMMETRY', 'REL_EDGES')}


def geometric(kind, length_mm, cls):
    if cls not in T.RUNOUT:
        return dict(ok=False, verdict='refused', why='geometrical class must be H, K or L (got %r)' % cls)
    if kind in ('runout', 'circular-runout'):
        return dict(ok=True, kind='runout', zone_mm=T.RUNOUT[cls], basis=T.CITE_2, source=T.SOURCE_2)
    if kind not in _GEO:
        return dict(ok=False, verdict='refused',
                    why='%r: part 2 gives straightness, flatness, perpendicularity, symmetry and runout; circularity '
                        'and parallelism follow the size tolerance (5.1.2, 5.2.2); cylindricity, coaxiality, '
                        'position, profile and angularity have no general tolerance' % kind)
    table, edges = _GEO[kind]
    v = _pick(getattr(T, edges), getattr(T, table)[cls], float(length_mm))
    if v == 'above':
        return dict(ok=False, verdict='refused', why='%g mm is beyond the last range of the table' % length_mm)
    return dict(ok=True, kind=kind, zone_mm=v, basis=T.CITE_2, source=T.SOURCE_2)
