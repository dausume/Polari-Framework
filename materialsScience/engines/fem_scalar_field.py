"""
@module materialsScience.engines.fem_scalar_field

mpe-3 (MULTIPHYSICS_ENGINE_PLAN.md §2.3, §2.4): steady scalar diffusion on a rectangular section, axisymmetric or
planar, with scikit-fem P2 (tier T1). Two physics share it because they are the same equation:

    heat conduction    -div(k grad T) = q            flux  q'' = -k grad T          (W/m2)
    electric current   -div(sigma grad V) = 0        J     = -sigma grad V          (A/m2), Joule heat sigma |grad V|^2

Weak form, with the geometry weight w (axisymmetric: w = r, totals x 2 pi, because dV = 2 pi r dr dz and
dS = 2 pi r ds; planar: w = 1, totals x depth):
    integral c grad u . grad v w  +  integral_(convective edges) h u v w ds
        = integral s v w  +  integral_(flux edges) g v w ds  +  integral_(convective edges) h u_inf v w ds.
Fixed-value edges (temperature / potential) are Dirichlet.

Flow through a fixed-value edge. Integrating by parts, (K u - f)_i = integral_boundary c (du/dn) phi_i w ds, and the
basis functions sum to one, so summing the residual over an edge's degrees of freedom gives integral c du/dn over that
edge. What LEAVES the body is -c du/dn, so  out(edge) = -sum_edge (K u - f) x (2 pi | depth). This is the consistent
flow (it balances the sources exactly), not a post-processed gradient.

Section. [x0, x1] x [0, y1] in metres: axisymmetric x = r (x0 = 0 is a solid body on the axis, which is then a
symmetry line, no condition needed), y = z; planar x, y. Edges: 'inner' (x = x0), 'outer' (x = x1), 'bottom' (y = 0),
'top' (y = y1); planar callers may say 'left' / 'right'. An edge condition may cover part of its edge with
`span: [from, to]` (along the edge); mesh lines are placed at every span end and region edge, so no element
straddles a boundary or a material change. Anything not given is insulated.
"""
import math

EDGES = ('inner', 'outer', 'bottom', 'top')
ALIASES = {'left': 'inner', 'right': 'outer'}
GEOMETRIES = ('axisymmetric', 'planar')


def _axis(lo, hi, cuts, n):
    import numpy as np
    pts = sorted({round(float(c), 12) for c in cuts if lo - 1e-15 <= c <= hi + 1e-15} | {float(lo), float(hi)})
    target = (hi - lo) / max(2, n)
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        if b - a <= 0:
            continue
        k = max(1, int(np.ceil((b - a) / target - 1e-9)))
        out.extend(np.linspace(a, b, k + 1)[:-1])
    out.append(pts[-1])
    return np.asarray(out)


def _edge_test(edge, span, x0, x1, y1):
    import numpy as np
    lo, hi = (span or (-math.inf, math.inf))
    tol = 1e-12 * max(1.0, x1, y1)
    if edge in ('inner', 'outer'):
        xv = x0 if edge == 'inner' else x1
        return lambda x: np.isclose(x[0], xv, atol=tol) & (x[1] >= lo - tol) & (x[1] <= hi + tol)
    yv = 0.0 if edge == 'bottom' else y1
    return lambda x: np.isclose(x[1], yv, atol=tol) & (x[0] >= lo - tol) & (x[0] <= hi + tol)


def _solve(geometry, x0, x1, y1, coeff, regions, sources, edges, refine, depth, kinds):
    """The shared core. coeff: background c; regions [{x0,y0,x1,y1, c}] (last wins); sources [{x0,y0,x1,y1, s}];
    edges {edge: [cond, ...]} with cond {'value'} | {'flux'} | {'h', 'inf'} and optional 'span'.
    -> dict with mesh, solution, cell flux, edge flows, or {'ok': False, 'error'}."""
    import numpy as np
    from skfem import Basis, BilinearForm, ElementTriP0, ElementTriP2, FacetBasis, LinearForm, MeshTri, asm, \
        condense, solve
    from skfem.helpers import dot, grad
    cuts_x, cuts_y = [], []
    for r in list(regions) + list(sources):
        cuts_x += [r['x0'], r['x1']]
        cuts_y += [r['y0'], r['y1']]
    for edge, conds in edges.items():
        for c in conds:
            if c.get('span'):
                (cuts_y if edge in ('inner', 'outer') else cuts_x).extend(c['span'])
    n = max(2, 4 * int(refine))
    ny = max(2, int(math.ceil(n * y1 / (x1 - x0))))
    ny = min(ny, 30 * int(refine))
    mesh = MeshTri.init_tensor(_axis(x0, x1, cuts_x, n), _axis(0.0, y1, cuts_y, ny))
    basis = Basis(mesh, ElementTriP2())
    p0 = basis.with_element(ElementTriP0())          # same quadrature as the P2 basis
    centres = mesh.p[:, mesh.t].mean(axis=1)

    def inside(r):
        return (centres[0] >= r['x0']) & (centres[0] <= r['x1']) & (centres[1] >= r['y0']) & (centres[1] <= r['y1'])
    c_vec = np.full(mesh.t.shape[1], float(coeff))
    for r in regions:
        c_vec[inside(r)] = float(r['c'])
    s_vec = np.zeros(mesh.t.shape[1])
    for r in sources:
        if not inside(r).any():
            return {'ok': False, 'error': 'a source rectangle holds no element centre: raise refine'}
        s_vec[inside(r)] += float(r['s'])
    axi = geometry == 'axisymmetric'
    factor = 2 * math.pi if axi else float(depth)

    def wt(w):
        return w.x[0] if axi else 1.0

    @BilinearForm
    def stiff(u, v, w):
        return w['c'] * dot(grad(u), grad(v)) * wt(w)

    @LinearForm
    def src(v, w):
        return w['s'] * v * wt(w)

    K = asm(stiff, basis, c=p0.interpolate(c_vec))
    f = asm(src, basis, s=p0.interpolate(s_vec))
    fixed, fixed_val, fixed_edge = [], [], []
    conv_edges = []
    for edge, conds in edges.items():
        for cond in conds:
            test = _edge_test(edge, cond.get('span'), x0, x1, y1)
            facets = mesh.facets_satisfying(test)
            if len(facets) == 0:
                return {'ok': False, 'error': 'edge %s%s has no mesh facets' % (
                    edge, ' span %s' % cond['span'] if cond.get('span') else '')}
            if 'value' in cond:
                dofs = basis.get_dofs(facets).all()
                fixed.append(dofs)
                fixed_val.append(np.full(len(dofs), float(cond['value'])))
                fixed_edge.append((edge, cond, dofs))
                continue
            fb = FacetBasis(mesh, ElementTriP2(), facets=facets)
            if 'h' in cond:
                h, inf = float(cond['h']), float(cond['inf'])

                @BilinearForm
                def film(u, v, w):
                    return h * u * v * wt(w)

                @LinearForm
                def film_rhs(v, w):
                    return h * inf * v * wt(w)
                K = K + asm(film, fb)
                f = f + asm(film_rhs, fb)
                conv_edges.append((edge, cond, fb, h, inf))
            elif 'flux' in cond:
                g = float(cond['flux'])

                @LinearForm
                def flux_rhs(v, w):
                    return g * v * wt(w)
                f = f + asm(flux_rhs, fb)
    if not fixed and not conv_edges:
        return {'ok': False, 'error': 'nothing fixes the level: give at least one %s or %s edge'
                                      % (kinds['value'], kinds.get('h', kinds['value']))}
    x = np.zeros(basis.N)
    if fixed:
        all_fixed = np.concatenate(fixed)
        vals = np.concatenate(fixed_val)
        # a dof on two fixed edges with different values (a corner between two electrodes) is ill-posed
        order = {}
        for d, v in zip(all_fixed, vals):
            if d in order and abs(order[d] - v) > 1e-12 * max(1.0, abs(v)):
                return {'ok': False, 'error': 'two fixed edges with different %s meet at a node: leave a gap between '
                                              'them (use span)' % kinds['value']}
            order[d] = v
        D = np.array(sorted(order))
        x[D] = [order[d] for d in D]
        u = solve(*condense(K, f, x=x, D=D))
    else:
        u = solve(K, f)
    resid = K @ u - f
    seen = set()
    flows = []
    for edge, cond, dofs in fixed_edge:
        own = [d for d in dofs if d not in seen]
        seen.update(own)
        flows.append({'edge': edge, 'span': cond.get('span'), 'value': float(cond['value']),
                      'out': -float(resid[own].sum()) * factor})
    conv = []
    for edge, cond, fb, h, inf in conv_edges:
        @LinearForm
        def loss(v, w):
            return h * (w['u'] - inf) * v * wt(w)
        lost = float(asm(loss, fb, u=fb.interpolate(u)).sum()) * factor
        conv.append({'edge': edge, 'span': cond.get('span'), 'out': lost})

    @LinearForm
    def src_total(v, w):
        return w['s'] * v * wt(w)
    source_total = float(asm(src_total, basis, s=p0.interpolate(s_vec)).sum()) * factor
    # cell flux = -c grad u, mean over each cell's quadrature points
    ui = basis.interpolate(u)
    wq = basis.dx
    gx = (ui.grad[0] * wq).sum(axis=1) / wq.sum(axis=1)
    gy = (ui.grad[1] * wq).sum(axis=1) / wq.sum(axis=1)
    flux = np.stack([-c_vec * gx, -c_vec * gy], axis=1)
    dissipation = float(u @ (asm(stiff, basis, c=p0.interpolate(c_vec)) @ u)) * factor   # integral c |grad u|^2 dV

    @LinearForm
    def moment(v, w):
        return w['u'] * v * wt(w)

    @LinearForm
    def volume(v, w):
        return v * wt(w)
    u_mean = float(asm(moment, basis, u=ui).sum()) / float(asm(volume, basis).sum())   # volume-weighted mean
    return {'ok': True, 'mesh': mesh, 'u': u, 'u_vertex': u[basis.nodal_dofs[0]], 'flux_cell': flux,
            'c_cell': c_vec, 'flows': flows, 'convection': conv, 'source_total': source_total,
            'dissipation': dissipation, 'u_mean': u_mean, 'dofs': int(basis.N), 'factor': factor}


def _rect(item, name, x0, x1, y1, key):
    try:
        r = {k: float(item[k]) for k in ('x0', 'y0', 'x1', 'y1')}
        r[key] = float(item[key])
    except (KeyError, TypeError, ValueError):
        raise ValueError('%s needs x0, y0, x1, y1 (m) and %s' % (name, key))
    if not (r['x1'] > r['x0'] and r['y1'] > r['y0']):
        raise ValueError('%s must have x0 < x1 and y0 < y1' % name)
    if r['x0'] < x0 - 1e-12 or r['x1'] > x1 + 1e-12 or r['y0'] < -1e-12 or r['y1'] > y1 + 1e-12:
        raise ValueError('%s must lie inside the section' % name)
    return r


def _common(geometry, x0, x1, y1, depth, edges, conv):
    if geometry not in GEOMETRIES:
        raise ValueError('geometry must be axisymmetric or planar')
    x0, x1, y1 = float(x0), float(x1), float(y1)
    if not (0 <= x0 < x1 and y1 > 0) if geometry == 'axisymmetric' else not (x0 < x1 and y1 > 0):
        raise ValueError('need x0 < x1 (x0 >= 0 for an axisymmetric section) and y1 > 0 (m)')
    if geometry == 'planar' and not (depth and float(depth) > 0):
        raise ValueError('a planar section needs depth > 0 (m), the out-of-plane length')
    out = {}
    for edge, conds in (edges or {}).items():
        edge = ALIASES.get(edge, edge)
        if edge not in EDGES:
            raise ValueError('edge %r is not one of %s' % (edge, ', '.join(EDGES + tuple(ALIASES))))
        if geometry == 'axisymmetric' and edge == 'inner' and x0 == 0:
            raise ValueError('the inner edge of a solid axisymmetric section is the axis: it takes no condition')
        conds = conds if isinstance(conds, list) else [conds]
        out[edge] = [conv(dict(c)) for c in conds]
    return x0, x1, y1, out


def _vertex_field(sol):
    m = sol['mesh']
    return {'points': m.p.T.tolist(), 'triangles': m.t.T.tolist(), 'u_vertex': sol['u_vertex'].tolist(),
            'flux_cell': sol['flux_cell'].tolist()}


def solve_heat_conduction(geometry, x0, x1, y1, k, edges, regions=(), sources=(), depth=None, refine=4,
                          include_field=False):
    """Steady heat conduction. k (W/m K) background; regions [{x0,y0,x1,y1, k}]; sources [{x0,y0,x1,y1, q_W_m3}];
    edges {edge: {'temperature_K'} | {'h_W_m2K', 'T_inf_K'} | {'flux_W_m2'} (into the body), optional 'span'}.
    -> {'ok', 'TMaxK', 'TMinK', 'sourceW', 'edges': [{edge, span, kind, out_W}], 'balanceError', 'dofs', 'warnings',
        'method', 'validity', 'field'?} (out_W > 0 leaves the body)."""
    def conv(c):
        if 'temperature_K' in c:
            return {'value': float(c['temperature_K']), 'span': c.get('span')}
        if 'h_W_m2K' in c:
            if 'T_inf_K' not in c or float(c['h_W_m2K']) <= 0:
                raise ValueError('a convection edge needs h_W_m2K > 0 and T_inf_K')
            return {'h': float(c['h_W_m2K']), 'inf': float(c['T_inf_K']), 'span': c.get('span')}
        if 'flux_W_m2' in c:
            return {'flux': float(c['flux_W_m2']), 'span': c.get('span')}
        raise ValueError('an edge condition is temperature_K, h_W_m2K + T_inf_K, or flux_W_m2')
    try:
        x0, x1, y1, e = _common(geometry, x0, x1, y1, depth, edges, conv)
        if not float(k) > 0:
            raise ValueError('k must be > 0 (W/m K)')
        regs = [_rect(dict(r, c=r.get('k')), 'region', x0, x1, y1, 'c') for r in regions or ()]
        srcs = [_rect(dict(s, s=s.get('q_W_m3')), 'source', x0, x1, y1, 's') for s in sources or ()]
    except (TypeError, ValueError) as ex:
        return {'ok': False, 'error': str(ex)}
    try:
        import skfem  # noqa: F401
    except ImportError as ex:
        return {'ok': False, 'error': 'scikit-fem is not available (%s)' % ex}
    sol = _solve(geometry, x0, x1, y1, float(k), regs, srcs, e, refine, depth,
                 {'value': 'temperature', 'h': 'convection'})
    if not sol['ok']:
        return sol
    flows = [dict(edge=f['edge'], span=f['span'], kind='temperature', T_K=f['value'], out_W=f['out'])
             for f in sol['flows']]
    flows += [dict(edge=c['edge'], span=c['span'], kind='convection', out_W=c['out']) for c in sol['convection']]
    given = sum(float(c['flux']) for cs in e.values() for c in cs if 'flux' in c)
    flux_in = 0.0
    if given:
        flux_in = _flux_in(sol, e, x0, x1, y1, geometry)
    total_in = sol['source_total'] + flux_in
    total_out = sum(f['out_W'] for f in flows)
    balance = abs(total_out - total_in) / max(abs(total_in), 1e-300) if total_in else abs(total_out)
    out = {'ok': True, 'TMaxK': float(sol['u'].max()), 'TMinK': float(sol['u'].min()), 'TMeanK': sol['u_mean'],
           'sourceW': sol['source_total'],
           'fluxInW': flux_in, 'edges': flows, 'balanceError': balance, 'dofs': sol['dofs'],
           'elements': int(sol['mesh'].t.shape[1]), 'geometry': geometry, 'warnings': [],
           'method': 'scikit-fem P2, %s weak form; edge flows from the consistent residual' % geometry,
           'validity': 'steady, linear (k independent of T), %s section%s' % (
               geometry, '; a solid of revolution' if geometry == 'axisymmetric' else '; uniform through the depth')}
    if include_field:
        fld = _vertex_field(sol)
        out['field'] = {'points': fld['points'], 'triangles': fld['triangles'], 'T_K': fld['u_vertex'],
                        'q_W_m2_cell': fld['flux_cell']}
    return out


def _flux_in(sol, e, x0, x1, y1, geometry):
    from skfem import ElementTriP2, FacetBasis, LinearForm, asm
    total = 0.0
    for edge, conds in e.items():
        for c in conds:
            if 'flux' not in c:
                continue
            fb = FacetBasis(sol['mesh'], ElementTriP2(), facets=sol['mesh'].facets_satisfying(
                _edge_test(edge, c.get('span'), x0, x1, y1)))
            g = c['flux']

            @LinearForm
            def area(v, w):
                return g * v * (w.x[0] if geometry == 'axisymmetric' else 1.0)
            total += float(asm(area, fb).sum()) * sol['factor']
    return total


def solve_electric_current(geometry, x0, x1, y1, sigma, edges, regions=(), depth=None, refine=4,
                           include_field=False):
    """Steady (DC) current. sigma (S/m) background; regions [{x0,y0,x1,y1, sigma}]; edges {edge: {'potential_V'} |
    {'current_density_A_m2'} (into the body), optional 'span'}.
    -> {'ok', 'electrodes': [{edge, span, V, out_A}], 'resistanceOhm' (two fixed potentials), 'jouleW', 'dofs',
        'warnings', 'method', 'validity', 'field'?: {..., 'V', 'J_A_m2_cell', 'joule_W_m3_cell'}}."""
    def conv(c):
        if 'potential_V' in c:
            return {'value': float(c['potential_V']), 'span': c.get('span')}
        if 'current_density_A_m2' in c:
            return {'flux': float(c['current_density_A_m2']), 'span': c.get('span')}
        raise ValueError('an edge condition is potential_V or current_density_A_m2')
    try:
        x0, x1, y1, e = _common(geometry, x0, x1, y1, depth, edges, conv)
        if not float(sigma) > 0:
            raise ValueError('sigma must be > 0 (S/m)')
        regs = [_rect(dict(r, c=r.get('sigma')), 'region', x0, x1, y1, 'c') for r in regions or ()]
    except (TypeError, ValueError) as ex:
        return {'ok': False, 'error': str(ex)}
    if not any('value' in c for cs in e.values() for c in cs):
        return {'ok': False, 'error': 'give at least one potential_V edge: a potential has no level otherwise'}
    try:
        import skfem  # noqa: F401
    except ImportError as ex:
        return {'ok': False, 'error': 'scikit-fem is not available (%s)' % ex}
    sol = _solve(geometry, x0, x1, y1, float(sigma), regs, [], e, refine, depth, {'value': 'potential'})
    if not sol['ok']:
        return sol
    electrodes = [dict(edge=f['edge'], span=f['span'], V=f['value'], out_A=f['out']) for f in sol['flows']]
    out = {'ok': True, 'electrodes': electrodes, 'jouleW': sol['dissipation'], 'VMeanV': sol['u_mean'],
           'dofs': sol['dofs'],
           'elements': int(sol['mesh'].t.shape[1]), 'geometry': geometry, 'warnings': [],
           'method': 'scikit-fem P2, %s weak form; electrode currents from the consistent residual, Joule power '
                     'integral sigma |grad V|^2' % geometry,
           'validity': 'DC, linear (sigma independent of T and J), %s section' % geometry}
    vs = sorted({el['V'] for el in electrodes})
    if len(vs) == 2 and not any('flux' in c for cs in e.values() for c in cs):
        hi = sum(el['out_A'] for el in electrodes if el['V'] == vs[1])
        out['resistanceOhm'] = (vs[1] - vs[0]) / -hi if hi else None
        out['currentA'] = -hi
    if include_field:
        fld = _vertex_field(sol)
        j = sol['flux_cell']
        out['field'] = {'points': fld['points'], 'triangles': fld['triangles'], 'V': fld['u_vertex'],
                        'J_A_m2_cell': j.tolist(),
                        'joule_W_m3_cell': ((j[:, 0] ** 2 + j[:, 1] ** 2) / sol['c_cell']).tolist()}
    return out


# ---- the four cells' registry signatures (one geometry each, so the study never names it)

def solve_axisym_heat(r_in, r_out, length, k, edges, regions=(), sources=(), refine=4, include_field=False):
    return solve_heat_conduction('axisymmetric', r_in, r_out, length, k, edges, regions=_rz(regions),
                                 sources=_rz(sources), refine=refine, include_field=include_field)


def solve_axisym_current(r_in, r_out, length, sigma, edges, regions=(), refine=4, include_field=False):
    return solve_electric_current('axisymmetric', r_in, r_out, length, sigma, edges, regions=_rz(regions),
                                  refine=refine, include_field=include_field)


def solve_planar_current(width, height, depth, sigma, edges, regions=(), refine=4, include_field=False):
    return solve_electric_current('planar', 0.0, width, height, sigma, edges, regions=regions, depth=depth,
                                  refine=refine, include_field=include_field)


def _rz(items):
    """Accept {r0, z0, r1, z1} rectangles for the axisymmetric wrappers (x = r, y = z)."""
    out = []
    for it in items or ():
        it = dict(it)
        for a, b in (('r0', 'x0'), ('r1', 'x1'), ('z0', 'y0'), ('z1', 'y1')):
            if a in it:
                it[b] = it.pop(a)
        out.append(it)
    return out


# ---- 1-D layered conduction (the (heat-conduction, 1d) cell)

SHAPES_1D = {'slab': 0, 'cylinder': 1, 'sphere': 2}


def solve_1d_heat(layers, left, right, shape='slab', r_start=0.0, area_m2=1.0, length_m=1.0, elements_per_layer=8):
    """Steady conduction through layers in series along one coordinate x, scikit-fem P2 on a line mesh.

    shape     slab (x straight, cross-section area_m2), cylinder (x = r, axial length length_m), sphere (x = r)
    layers    [{thickness_m, k_W_mK, q_W_m3?}] in order from x = r_start (slab: from 0)
    left, right  {temperature_K} | {h_W_m2K, T_inf_K} | {flux_W_m2} (into the body) | {} insulated
    Weak form with weight x^n (n = 0 slab, 1 cylinder, 2 sphere), totals x area (slab) / 2 pi L (cylinder) / 4 pi
    (sphere). Layer interfaces are mesh nodes, so k jumps exactly there.
    -> {'ok', 'interfaceT_K': [T at each layer boundary], 'leftOutW', 'rightOutW', 'sourceW', 'balanceError',
        'resistanceK_W' (two fixed temperatures, no source), 'x', 'T_K', ...}"""
    import numpy as np
    try:
        from skfem import Basis, BilinearForm, ElementLineP2, ElementLineP0, FacetBasis, LinearForm, MeshLine, \
            asm, condense, solve
        from skfem.helpers import dot, grad
    except ImportError as ex:
        return {'ok': False, 'error': 'scikit-fem is not available (%s)' % ex}
    if shape not in SHAPES_1D:
        return {'ok': False, 'error': 'shape must be slab, cylinder or sphere'}
    try:
        lay = [{'t': float(l['thickness_m']), 'k': float(l['k_W_mK']), 'q': float(l.get('q_W_m3') or 0.0)}
               for l in layers]
    except (KeyError, TypeError, ValueError):
        return {'ok': False, 'error': 'each layer needs thickness_m and k_W_mK (and optionally q_W_m3)'}
    if not lay or any(l['t'] <= 0 or l['k'] <= 0 for l in lay):
        return {'ok': False, 'error': 'need at least one layer, each with thickness_m > 0 and k_W_mK > 0'}
    x0 = float(r_start) if shape != 'slab' else 0.0
    if shape != 'slab' and x0 < 0:
        return {'ok': False, 'error': 'r_start must be >= 0'}
    n = SHAPES_1D[shape]
    factor = {0: float(area_m2), 1: 2 * math.pi * float(length_m), 2: 4 * math.pi}[n]
    bounds = np.concatenate([[x0], x0 + np.cumsum([l['t'] for l in lay])])
    xs = np.unique(np.concatenate([np.linspace(a, b, int(elements_per_layer) + 1)
                                   for a, b in zip(bounds[:-1], bounds[1:])]))
    mesh = MeshLine(xs)
    basis = Basis(mesh, ElementLineP2())
    p0 = basis.with_element(ElementLineP0())
    mid = mesh.p[0, mesh.t].mean(axis=0)
    idx = np.clip(np.searchsorted(bounds, mid) - 1, 0, len(lay) - 1)
    k_vec, q_vec = np.array([lay[i]['k'] for i in idx]), np.array([lay[i]['q'] for i in idx])

    def wt(x):
        return x ** n if n else 1.0

    @BilinearForm
    def stiff(u, v, w):
        return w['k'] * dot(grad(u), grad(v)) * wt(w.x[0])

    @LinearForm
    def src(v, w):
        return w['q'] * v * wt(w.x[0])
    K = asm(stiff, basis, k=p0.interpolate(k_vec))
    f = asm(src, basis, q=p0.interpolate(q_vec))
    ends = {'left': (0, float(bounds[0])), 'right': (len(xs) - 1, float(bounds[-1]))}
    fixed = {}
    film = {}
    flux_in = 0.0
    for side, cond in (('left', left or {}), ('right', right or {})):
        node, xv = ends[side]
        dof = basis.nodal_dofs[0][node]
        w_end = xv ** n if n else 1.0
        if n and xv == 0 and cond:
            return {'ok': False, 'error': 'the %s end is the centre (r = 0): it takes no condition' % side}
        if 'temperature_K' in cond:
            fixed[dof] = float(cond['temperature_K'])
        elif 'h_W_m2K' in cond:
            h, tinf = float(cond['h_W_m2K']), float(cond['T_inf_K'])
            K = K.tolil()
            K[dof, dof] += h * w_end
            K = K.tocsr()
            f[dof] += h * tinf * w_end
            film[side] = (dof, h, tinf, w_end)
        elif 'flux_W_m2' in cond:
            f[dof] += float(cond['flux_W_m2']) * w_end
            flux_in += float(cond['flux_W_m2']) * w_end * factor
        elif cond:
            return {'ok': False, 'error': 'an end is temperature_K, h_W_m2K + T_inf_K, flux_W_m2, or {} (insulated)'}
    if not fixed and not film:
        return {'ok': False, 'error': 'nothing fixes the level: give a temperature or convection end'}
    if fixed:
        D = np.array(sorted(fixed))
        x = np.zeros(basis.N)
        x[D] = [fixed[d] for d in D]
        T = solve(*condense(K, f, x=x, D=D))
    else:
        T = solve(K, f)
    resid = K @ T - f
    out_w = {}
    for side in ('left', 'right'):
        node, _xv = ends[side]
        dof = basis.nodal_dofs[0][node]
        if dof in fixed:
            out_w[side] = -float(resid[dof]) * factor
        elif side in film:
            _d, h, tinf, w_end = film[side]
            out_w[side] = h * (T[dof] - tinf) * w_end * factor
        else:
            out_w[side] = 0.0
    source = float(asm(src, basis, q=p0.interpolate(q_vec)).sum()) * factor
    total_in = source + flux_in
    total_out = out_w['left'] + out_w['right']
    nodes_T = T[basis.nodal_dofs[0]]
    iface = [float(nodes_T[np.argmin(np.abs(xs - b))]) for b in bounds]
    out = {'ok': True, 'shape': shape, 'x': xs.tolist(), 'T_K': nodes_T.tolist(), 'interfaceT_K': iface,
           'leftOutW': out_w['left'], 'rightOutW': out_w['right'], 'sourceW': source, 'fluxInW': flux_in,
           'balanceError': abs(total_out - total_in) / max(abs(total_in), 1e-300) if total_in else abs(total_out),
           'dofs': int(basis.N), 'warnings': [],
           'method': 'scikit-fem P2 on a line, weight x^%d; end flows from the consistent residual' % n,
           'validity': 'steady, 1-D (%s), layers in perfect contact (no contact resistance), k independent of T'
                       % shape}
    if len(fixed) == 2 and not any(l['q'] for l in lay) and not flux_in:
        dt = abs(fixed[basis.nodal_dofs[0][0]] - fixed[basis.nodal_dofs[0][-1]])
        out['resistanceK_W'] = dt / abs(out_w['right']) if out_w['right'] else None
    return out
