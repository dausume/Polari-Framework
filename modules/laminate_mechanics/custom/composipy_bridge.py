"""
@module laminate_mechanics.custom.composipy_bridge

Rows -> composipy objects, and the read-only analyses over them (arc lmc). composipy (MIT) is the engine; the rows are
the reference objects. Nothing here writes a row.

  build_material(row)              LaminateOrthotropicMaterial / LaminateIsotropicMaterial -> composipy material
  build_property(manager, name)    LaminateProperty -> composipy.LaminateProperty (+ the material rows used)
  laminate_property                A, B, D, effective moduli, lamination parameters
  plate_buckling                   linear buckling load factors of a LaminatePlateStructure, converged in m, n
  strength_case                    mid-plane strains, ply stresses, maximum-stress margins of a LaminateStrengthCase

Honesty rules:
- composipy needs a number for every allowable; an allowable not held (0 on the row) is passed as 0 only so the
  object builds, and every margin that depends on it is reported unknown, never as composipy's -1.
- a buckling answer is reported with its shape-function counts and a convergence check at (m + 4, n + 4); a change
  of more than 1 % in the lowest factor is needs-check.
"""
import math

from polariNoCode.analysis_calls import read_only

from laminate_mechanics.objects.laminate._shared import ENGINE, ENGINE_VERSION, VERDICTS, loads

CONVERGENCE_TOL = 0.01          # relative change of the lowest buckling factor between (m, n) and (m + 4, n + 4)


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _f(x, d=0.0):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return d
    return v if math.isfinite(v) else d


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager else []


def _find(manager, name, *classes):
    for c in classes:
        for r in _rows(manager, c):
            if _g(r, 'name') == name:
                return c, r
    return None, None


def _worst(vs):
    vs = list(vs)
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def engine_info():
    try:
        import composipy
        from composipy.version import __version__ as v
    except ImportError as e:
        return dict(available=False, engine=ENGINE, why='composipy is not installed (%s)' % e)
    return dict(available=True, engine=ENGINE, version=v, pinned=ENGINE_VERSION, module=composipy.__name__)


def build_material(cls, row):
    """composipy material from a material row; (object, {allowable: held?})."""
    import composipy as cp
    if cls == 'LaminateOrthotropicMaterial':
        held = {k: _f(_g(row, k)) > 0 for k in ('t1', 'c1', 't2', 'c2', 's')}
        obj = cp.OrthotropicMaterial(_f(_g(row, 'e1')), _f(_g(row, 'e2')), _f(_g(row, 'v12')), _f(_g(row, 'g12')),
                                     _f(_g(row, 'thickness')), t1=_f(_g(row, 't1')), c1=_f(_g(row, 'c1')),
                                     t2=_f(_g(row, 't2')), c2=_f(_g(row, 'c2')), s=_f(_g(row, 's')), name=_g(row, 'name'))
        return obj, held
    e, v = _f(_g(row, 'e')), _f(_g(row, 'v'))
    g = _f(_g(row, 'g')) or e / (2 * (1 + v))
    t, c, s = _f(_g(row, 't')), _f(_g(row, 'c')), _f(_g(row, 's'))
    held = dict(t1=t > 0, c1=c > 0, t2=t > 0, c2=c > 0, s=s > 0)
    return cp.IsotropicMaterial(e, v, g, _f(_g(row, 'thickness')), t=t, c=c, s=s, name=_g(row, 'name')), held


def _material_problems(cls, row):
    if cls == 'LaminateOrthotropicMaterial':
        need = ('e1', 'e2', 'g12', 'thickness')
        bad = [k for k in need if _f(_g(row, k)) <= 0]
        v = _f(_g(row, 'v12'), -1)
        if not 0 <= v < 1:
            bad.append('v12')
        return bad
    bad = [k for k in ('e', 'thickness') if _f(_g(row, k)) <= 0]
    if not 0 <= _f(_g(row, 'v'), -1) < 0.5:
        bad.append('v')
    return bad


def build_property(manager, name):
    """(composipy.LaminateProperty, info) or (None, {error})."""
    import composipy as cp
    _c, prop = _find(manager, name, 'LaminateProperty')
    if prop is None:
        return None, dict(error='no LaminateProperty %r' % name)
    stack = loads(_g(prop, 'stacking_json', '[]'), [])
    plies = loads(_g(prop, 'plies_json', '[]'), [])
    if not stack or len(stack) != len(plies):
        return None, dict(error='stacking_json and plies_json must be non-empty and the same length (%d vs %d)'
                          % (len(stack), len(plies)))
    objs, held, missing = [], [], []
    cache = {}
    for i, pname in enumerate(plies):
        if pname not in cache:
            cls, row = _find(manager, pname, 'LaminateOrthotropicMaterial', 'LaminateIsotropicMaterial')
            if row is None:
                missing.append('ply %d: no material row %r' % (i, pname))
                cache[pname] = None
                continue
            bad = _material_problems(cls, row)
            if bad:
                missing.append('ply %d: %s lacks %s' % (i, pname, ', '.join(bad)))
                cache[pname] = None
                continue
            cache[pname] = build_material(cls, row)
        if cache[pname] is not None:
            objs.append(cache[pname][0])
            held.append(cache[pname][1])
    if missing:
        return None, dict(error='incomplete laminate', missing=missing)
    return cp.LaminateProperty([float(a) for a in stack], objs), dict(stacking=stack, plies=plies, held=held,
                                                                      thickness=sum(o.thickness for o in objs))


def effective(A, B, D, h):
    """effective laminate moduli from the full ABD inverse (MPa)."""
    import numpy as np
    inv = np.linalg.inv(np.block([[np.array(A), np.array(B)], [np.array(B), np.array(D)]]))
    a, d = inv[:3, :3], inv[3:, 3:]
    return dict(Ex=1.0 / (h * a[0, 0]), Ey=1.0 / (h * a[1, 1]), Gxy=1.0 / (h * a[2, 2]), nu_xy=-a[0, 1] / a[0, 0],
                Ef_x=12.0 / (h ** 3 * d[0, 0]), Ef_y=12.0 / (h ** 3 * d[1, 1]))


def _m(X, nd=4):
    return [[round(float(x), nd) for x in r] for r in X]


@read_only
def laminate_property(manager=None, laminate=''):
    eng = engine_info()
    if not eng['available']:
        return dict(ok=False, error=eng['why'], verdict='unknown')
    lp, info = build_property(manager, laminate)
    if lp is None:
        return dict(ok=False, laminate=laminate, verdict='unknown', **info)
    h = info['thickness']
    bmax, amax = float(abs(lp.B).max()), float(abs(lp.A).max())
    eff = effective(lp.A, lp.B, lp.D, h)
    return dict(ok=True, laminate=laminate, engine=eng, thickness_mm=round(h, 6), A_N_per_mm=_m(lp.A), B_N=_m(lp.B),
                D_N_mm=_m(lp.D), symmetric=bmax <= 1e-9 * amax * h,
                lamination_parameters=dict(xiA=[round(float(x), 6) for x in lp.xiA],
                                           xiD=[round(float(x), 6) for x in lp.xiD]),
                effective_MPa={k: round(float(v), 4) for k, v in eff.items()}, verdict='unknown',
                note='properties only: a verdict needs a load case (strength_case) or a plate (plate_buckling)')


def _constraints(text):
    c = loads(text, text)
    if isinstance(c, str):
        c = c.strip().strip('"').upper() or 'PINNED'
    return c


def _lowest(manager, prop, plate, m, n):
    import composipy as cp
    ps = cp.PlateStructure(prop, _f(_g(plate, 'a')), _f(_g(plate, 'b')), constraints=_constraints(_g(plate, 'constraints_json')),
                           Nxx=_f(_g(plate, 'Nxx')), Nyy=_f(_g(plate, 'Nyy')), Nxy=_f(_g(plate, 'Nxy')), m=m, n=n)
    ev, _vec = ps.buckling_analysis(num_eigvalues=3)
    return sorted(float(x) for x in ev if float(x) > 0)


@read_only
def plate_buckling(manager=None, plate=''):
    eng = engine_info()
    if not eng['available']:
        return dict(ok=False, error=eng['why'], verdict='unknown')
    _c, pl = _find(manager, plate, 'LaminatePlateStructure')
    if pl is None:
        return dict(ok=False, plate=plate, error='no LaminatePlateStructure %r' % plate, verdict='unknown')
    if _f(_g(pl, 'a')) <= 0 or _f(_g(pl, 'b')) <= 0:
        return dict(ok=False, plate=plate, error='a and b must be positive (mm)', verdict='unknown')
    N = dict(Nxx=_f(_g(pl, 'Nxx')), Nyy=_f(_g(pl, 'Nyy')), Nxy=_f(_g(pl, 'Nxy')))
    if not any(N.values()):
        return dict(ok=False, plate=plate, error='no in-plane load: give Nxx, Nyy or Nxy (N/mm)', verdict='unknown')
    prop, info = build_property(manager, _g(pl, 'property_ref'))
    if prop is None:
        return dict(ok=False, plate=plate, verdict='unknown', **info)
    m, n = int(_f(_g(pl, 'm'), 10)) or 10, int(_f(_g(pl, 'n'), 10)) or 10
    f1 = _lowest(manager, prop, pl, m, n)
    f2 = _lowest(manager, prop, pl, m + 4, n + 4)
    if not f1 or not f2:
        return dict(ok=True, plate=plate, verdict='unknown', reason='no positive buckling factor found under this load',
                    factors=f1)
    change = abs(f2[0] - f1[0]) / f2[0]
    lam = f2[0]
    checks = dict(convergence=dict(verdict='passes' if change <= CONVERGENCE_TOL else 'needs-check',
                                   change=round(change, 6), at=[m, n], refined=[m + 4, n + 4], tol=CONVERGENCE_TOL),
                  buckling=dict(verdict='passes' if lam > 1 else 'fails', lowest_factor=round(lam, 6),
                                critical_loads_N_per_mm={k: round(v * lam, 4) for k, v in N.items() if v},
                                meaning='the applied loads times the factor buckle the plate; > 1 holds the applied '
                                        'loads (no knock-down or safety factor applied)'))
    return dict(ok=True, plate=plate, engine=eng, a_mm=_f(_g(pl, 'a')), b_mm=_f(_g(pl, 'b')),
                constraints=_constraints(_g(pl, 'constraints_json')), loads_N_per_mm=N, factors=[round(x, 6) for x in f2],
                checks=checks, verdict=_worst(c['verdict'] for c in checks.values()),
                not_covered=['imperfection knock-down', 'post-buckling', 'transverse shear (thin-plate theory)'])


def _records(df):
    return [{k: (round(float(v), 6) if isinstance(v, float) else (v if not hasattr(v, 'item') else v.item()))
             for k, v in r.items()} for r in df.to_dict('records')]


@read_only
def strength_case(manager=None, case=''):
    eng = engine_info()
    if not eng['available']:
        return dict(ok=False, error=eng['why'], verdict='unknown')
    import composipy as cp
    _c, cs = _find(manager, case, 'LaminateStrengthCase')
    if cs is None:
        return dict(ok=False, case=case, error='no LaminateStrengthCase %r' % case, verdict='unknown')
    prop, info = build_property(manager, _g(cs, 'property_ref'))
    if prop is None:
        return dict(ok=False, case=case, verdict='unknown', **info)
    loads_ = {k: _f(_g(cs, k)) for k in ('Nxx', 'Nyy', 'Nxy', 'Mxx', 'Myy', 'Mxy')}
    st = cp.LaminateStrength(prop, **loads_)
    stress = st.calculate_stress()
    margins = st.calculate_maxstressmargin()
    modes = ('t1', 'c1', 't2', 'c2', 's')
    rows, vs = [], []
    srec = stress.to_dict('records')
    smax = max([abs(float(x[k])) for x in srec for k in ('sigma1', 'sigma2', 'tau12')] + [0.0])
    floor = 1e-9 * smax                                     # below this a stress is round-off: the mode is unloaded
    comp = dict(t1='sigma1', c1='sigma1', t2='sigma2', c2='sigma2', s='tau12')
    # composipy 1.7.5's margin table rows follow the stress table's order, but its 'position' labels are swapped
    # (row 0 says 'top' where the value is the bottom of ply 1): z and position are taken from the stress table
    for i, r in enumerate(margins.to_dict('records')):
        sr = srec[i]
        ply = int(sr['ply'])
        held = info['held'][ply - 1]
        out = dict(ply=ply, z_mm=round(float(sr['z']), 6), position=sr['position'], angle=float(sr['angle']))
        for k in modes:
            v = float(r['margin_' + k])
            if not held[k]:
                out['margin_' + k] = None                   # allowable not held: unknown, never composipy's -1
                out.setdefault('unknown', []).append(k)
            elif not math.isfinite(v) or abs(float(sr[comp[k]])) <= floor:
                out['margin_' + k] = 'unloaded'
            else:
                out['margin_' + k] = round(v, 4)
                vs.append('passes' if v >= 0 else 'fails')
        rows.append(out)
    # a mode with an unknown allowable counts only where that mode is actually loaded
    loaded_unknown = sorted({k for i, r in enumerate(rows) for k in r.get('unknown', [])
                             if abs(float(srec[i][comp[k]])) > floor
                             and (k[0] != 't' or float(srec[i][comp[k]]) > 0) and (k[0] != 'c' or float(srec[i][comp[k]]) < 0)})
    unknown = sorted({k for r in rows for k in r.get('unknown', [])})
    verdict = 'fails' if 'fails' in vs else ('unknown' if loaded_unknown else ('passes' if vs else 'unknown'))
    return dict(ok=True, case=case, engine=eng, loads=loads_,
                midplane_strain=[round(float(x), 9) for x in st.epsilon0()], ply_stress=_records(stress),
                margins=rows, allowables_not_held=unknown, loaded_modes_without_allowable=loaded_unknown,
                verdict=verdict,
                criterion='maximum stress (composipy), margin = allowable / stress - 1, no safety factor applied',
                not_covered=['interlaminar / bond-line stresses', 'failure criteria other than maximum stress',
                             'fatigue and creep (long-term limits)'])
