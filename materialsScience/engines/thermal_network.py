"""
@cross-cutting
@module materialsScience.engines.thermal_network

arc tsc (AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md): a GENERAL LUMPED THERMAL NETWORK - the circuit equivalent for heat.
Node temperatures are the unknowns (deg C); links carry heat between two nodes; sources put heat in; heaters put heat in
under a thermostat. The caller (thermal_schematics.custom.thermal_solve) turns rows into these plain inputs; this file
holds only the mathematics.

    nodes    [{'key', 'C' J/K (0 = no capacity: an algebraic node), 'fixed' deg C or None}]
    links    [{'key', 'a', 'b', 'g': callable(Ta, Tb) -> W/K  (>= 0), 'directed': bool}]
               undirected: heat a -> b = g (Ta - Tb), into a and out of b alike (conduction, contact, convection,
                           radiation with g = eps sigma A (Ta^2 + Tb^2)(Ta + Tb) in kelvin - exact, not linearised)
               directed:   a fluid stream from a (upstream) into b, g = rho c_p Vdot: node b receives g (Ta - Tb);
                           node a is not debited (what leaves a is what its own inflow brought in) - the well-mixed
                           chain model of an air or coolant stream
    sources  [{'node', 'P' W}]
    heaters  [{'key', 'node' (where the heat goes), 'sense' (the thermostat's node), 'P_max' W, 'set' deg C,
               'band' K (hysteresis, transient only)}]

steady(nodes, links, sources, heaters)
    Picard iteration: the conductances are evaluated at the last temperatures and the linear balance solved, until the
    temperatures move less than tol. A heater holds its sense node at the set point when the power that takes lies
    within [0, P_max] (its duty = P / P_max); otherwise it is clamped (full on: the set point is not reached; off: the
    node is warmer than the set point without it). Capacities play no part.

transient(nodes, links, sources, heaters, t_end, dt, T0)
    Implicit (backward) Euler - unconditionally stable for the stiff networks a thin contact layer makes - with the same
    Picard loop inside each step. A heater switches on below set - band/2 and off above set + band/2 (state kept
    between steps). Records every node's trajectory, its minimum and maximum, and when each heater's sense node first
    reached its set point.

Said, never hidden: lumped nodes are isothermal (a Biot number above ~0.1 inside a node means the node should be split);
the stream model is well-mixed; the thermostat is ideal on/off at step resolution.
"""
import math

import numpy as np

#: Stefan-Boltzmann constant, W m^-2 K^-4 (CODATA 2018, NIST; exact in the 2019 SI from h, c, k)
SIGMA = 5.670374419e-8
#: 0 deg C in kelvin
T0_K = 273.15
#: 1 BTU (IT) per hour in watts (NIST SP 811, 2008, Appendix B.8: 1 Btu_IT/h = 0.2930711 W)
W_PER_BTU_H = 0.2930711


def radiation_g(eps_area):
    """g(Ta, Tb) for grey-body exchange eps * A * F (m2) between two surfaces: eps sigma A (Ta^2 + Tb^2)(Ta + Tb)."""
    def g(ta, tb):
        a, b = ta + T0_K, tb + T0_K
        return eps_area * SIGMA * (a * a + b * b) * (a + b)
    return g


def constant_g(value):
    v = float(value)
    return lambda ta, tb: v


def _index(nodes):
    idx = {}
    for i, n in enumerate(nodes):
        if n['key'] in idx:
            raise ValueError('node %r twice' % n['key'])
        idx[n['key']] = i
    return idx


def check(nodes, links, sources=(), heaters=()):
    """'' when the network is well formed, else the reason in words."""
    try:
        idx = _index(nodes)
    except ValueError as e:
        return str(e)
    if not nodes:
        return 'no nodes'
    for l in links:
        for end in ('a', 'b'):
            if l.get(end) not in idx:
                return 'link %s: node %r not in the network' % (l.get('key'), l.get(end))
    for s in sources:
        if s.get('node') not in idx:
            return 'source on unknown node %r' % s.get('node')
    for h in heaters:
        for end in ('node', 'sense'):
            if h.get(end) not in idx:
                return 'heater %s: node %r not in the network' % (h.get('key'), h.get(end))
        if idx.get(h['sense']) is not None and nodes[idx[h['sense']]].get('fixed') is not None:
            return 'heater %s senses a fixed node' % h.get('key')
    if all(n.get('fixed') is not None for n in nodes):
        return 'every node is fixed: nothing to solve'
    # every free node must reach a fixed node through undirected links (else the steady balance is singular)
    adj = {k: set() for k in idx}
    for l in links:
        if not l.get('directed'):
            adj[l['a']].add(l['b'])
            adj[l['b']].add(l['a'])
        else:
            adj[l['b']].add(l['a'])   # b's balance includes g (Ta - Tb): b is tied to a
    for n in nodes:
        if n.get('fixed') is not None:
            continue
        seen, stack = {n['key']}, [n['key']]
        while stack:
            for m in adj[stack.pop()]:
                if m not in seen:
                    seen.add(m)
                    stack.append(m)
        if not any(nodes[idx[m]].get('fixed') is not None for m in seen):
            return 'node %r has no heat path to a fixed (ambient) node' % n['key']
    return ''


def _assemble(nodes, idx, links, T, sources, heat_in, cap_dt=None, T_prev=None):
    """Linear system A x = rhs over all nodes for given conductances at temperatures T. Fixed nodes are rows x = fixed.
    cap_dt: C/dt per node for an implicit Euler step (None = steady)."""
    n = len(nodes)
    A = np.zeros((n, n))
    rhs = np.zeros(n)
    for l in links:
        i, j = idx[l['a']], idx[l['b']]
        g = float(l['g'](T[i], T[j]))
        if not math.isfinite(g) or g < 0:
            raise ValueError('link %s: conductance %r' % (l.get('key'), g))
        if l.get('directed'):
            A[j, j] += g
            A[j, i] -= g
        else:
            A[i, i] += g
            A[i, j] -= g
            A[j, j] += g
            A[j, i] -= g
    for s in sources:
        rhs[idx[s['node']]] += float(s['P'])
    for k, p in heat_in.items():
        rhs[idx[k]] += p
    if cap_dt is not None:
        for i in range(n):
            A[i, i] += cap_dt[i]
            rhs[i] += cap_dt[i] * T_prev[i]
    for i, nd in enumerate(nodes):
        if nd.get('fixed') is not None:
            A[i, :] = 0.0
            A[i, i] = 1.0
            rhs[i] = float(nd['fixed'])
    return A, rhs


def _flows(nodes, idx, links, T):
    out = []
    for l in links:
        i, j = idx[l['a']], idx[l['b']]
        g = float(l['g'](T[i], T[j]))
        q = float(g * (T[i] - T[j]))
        out.append({'key': l.get('key', ''), 'a': l['a'], 'b': l['b'], 'g_W_K': g, 'Q_W': q,
                    'Q_BTU_h': q / W_PER_BTU_H, 'directed': bool(l.get('directed'))})
    return out


def _solve_with_heaters(nodes, idx, links, sources, heaters, T, cap_dt=None, T_prev=None, modes=None):
    """One linear solve for conductances at T. modes[h] in ('hold', 'full', 'off'): hold = unknown power with the
    sense node at the set point. Returns (T_new, powers)."""
    n = len(nodes)
    holds = [h for h in heaters if modes[h['key']] == 'hold']
    heat_in = {}
    for h in heaters:
        if modes[h['key']] == 'full':
            heat_in[h['node']] = heat_in.get(h['node'], 0.0) + float(h['P_max'])
    A, rhs = _assemble(nodes, idx, links, T, sources, heat_in, cap_dt, T_prev)
    m = len(holds)
    if m:
        big = np.zeros((n + m, n + m))
        big[:n, :n] = A
        r = np.zeros(n + m)
        r[:n] = rhs
        for k, h in enumerate(holds):
            ni = idx[h['node']]
            if nodes[ni].get('fixed') is None:
                big[ni, n + k] = -1.0         # A T - P = rhs  ->  P enters node ni
            big[n + k, idx[h['sense']]] = 1.0
            r[n + k] = float(h['set'])
        x = np.linalg.solve(big, r)
        T_new, P = x[:n], x[n:]
    else:
        T_new, P = np.linalg.solve(A, rhs), np.zeros(0)
    powers = {}
    for h in heaters:
        powers[h['key']] = float(h['P_max']) if modes[h['key']] == 'full' else 0.0
    for k, h in enumerate(holds):
        powers[h['key']] = float(P[k])
    return T_new, powers


def _picard(nodes, idx, links, sources, heaters, T, modes, cap_dt=None, T_prev=None, tol=1e-6, max_iter=200):
    for it in range(1, max_iter + 1):
        T_new, powers = _solve_with_heaters(nodes, idx, links, sources, heaters, T, cap_dt, T_prev, modes)
        step = float(np.max(np.abs(T_new - T))) if len(T) else 0.0
        # under-relaxation keeps strongly nonlinear links (radiation at high temperature) from oscillating
        T = T + 0.7 * (T_new - T) if step > 50 else T_new
        if step < tol:
            return T, powers, it, True
    return T, powers, max_iter, False


def steady(nodes, links, sources=(), heaters=(), T_guess=None, tol=1e-6, max_iter=200):
    why = check(nodes, links, sources, heaters)
    if why:
        return {'ok': False, 'error': why}
    idx = _index(nodes)
    fixed = [nd.get('fixed') for nd in nodes if nd.get('fixed') is not None]
    T = np.array([nd['fixed'] if nd.get('fixed') is not None else
                  (T_guess.get(nd['key']) if T_guess and nd['key'] in T_guess else (sum(fixed) / len(fixed)))
                  for nd in nodes], dtype=float)
    modes = {h['key']: 'hold' for h in heaters}
    # active-set loop on the heaters: a held power below 0 -> off, above P_max -> full; a clamped heater whose sense
    # node ends on the wrong side of its set point is released back to hold
    for _round in range(2 * len(heaters) + 2):
        T, powers, iters, conv = _picard(nodes, idx, links, sources, heaters, T, modes, tol=tol, max_iter=max_iter)
        changed = False
        for h in heaters:
            k, p, ts = h['key'], powers[h['key']], T[idx[h['sense']]]
            if modes[k] == 'hold' and p > float(h['P_max']) * (1 + 1e-9):
                modes[k], changed = 'full', True
            elif modes[k] == 'hold' and p < 0:
                modes[k], changed = 'off', True
            elif modes[k] == 'full' and ts > float(h['set']) + 1e-9:
                modes[k], changed = 'hold', True
            elif modes[k] == 'off' and ts < float(h['set']) - 1e-9:
                modes[k], changed = 'hold', True
        if not changed:
            break
    temps = {nd['key']: float(T[i]) for i, nd in enumerate(nodes)}
    heater_out = {h['key']: {'P_W': powers[h['key']], 'P_max_W': float(h['P_max']), 'mode': modes[h['key']],
                             'duty': (powers[h['key']] / float(h['P_max'])) if float(h['P_max']) > 0 else 0.0,
                             'sense_C': temps[h['sense']], 'set_C': float(h['set']),
                             'reaches_set': modes[h['key']] != 'full'}
                  for h in heaters}
    # energy balance: what goes in (sources, heaters into free nodes) = what the fixed nodes take through undirected
    # links + what the streams carry away (a stream chain starting at a fixed node removes - sum of its Q)
    flows = _flows(nodes, idx, links, T)
    free = lambda k: nodes[idx[k]].get('fixed') is None
    put_in = sum(float(s['P']) for s in sources if free(s['node'])) + \
        sum(heater_out[h['key']]['P_W'] for h in heaters if free(h['node']))
    taken = 0.0
    for f in flows:
        if f['directed']:
            taken -= f['Q_W'] if free(f['b']) else 0.0
        else:
            taken += (f['Q_W'] if not free(f['b']) else 0.0) - (f['Q_W'] if not free(f['a']) else 0.0)
    return {'ok': True, 'converged': conv, 'iterations': iters, 'temps_C': temps, 'flows': flows, 'heaters': heater_out,
            'put_in_W': put_in, 'taken_W': taken, 'balance_W': put_in - taken}


def transient(nodes, links, sources=(), heaters=(), t_end=3600.0, dt=1.0, T0=None, record_every=1, tol=1e-6):
    why = check(nodes, links, sources, heaters)
    if why:
        return {'ok': False, 'error': why}
    if not (t_end > 0 and dt > 0):
        return {'ok': False, 'error': 'need t_end > 0 and dt > 0'}
    idx = _index(nodes)
    T = np.array([nd['fixed'] if nd.get('fixed') is not None else float((T0 or {}).get(nd['key'], float('nan')))
                  for nd in nodes], dtype=float)
    if np.any(np.isnan(T)):
        miss = [nd['key'] for i, nd in enumerate(nodes) if math.isnan(T[i])]
        return {'ok': False, 'error': 'no starting temperature for %s' % ', '.join(miss)}
    cap_dt = np.array([float(nd.get('C') or 0.0) / dt for nd in nodes])
    on = {h['key']: T[idx[h['sense']]] < float(h['set']) for h in heaters}
    reached = {h['key']: (0.0 if T[idx[h['sense']]] >= float(h['set']) else None) for h in heaters}
    steps = int(math.ceil(t_end / dt - 1e-9))
    times, traj = [0.0], {nd['key']: [float(T[i])] for i, nd in enumerate(nodes)}
    energy = {h['key']: 0.0 for h in heaters}
    lo, hi = T.copy(), T.copy()
    conv_all = True
    for s in range(1, steps + 1):
        for h in heaters:
            ts, sp, band = T[idx[h['sense']]], float(h['set']), float(h.get('band') or 0.0)
            if ts < sp - band / 2:
                on[h['key']] = True
            elif ts > sp + band / 2:
                on[h['key']] = False
        modes = {h['key']: ('full' if on[h['key']] else 'off') for h in heaters}
        T_prev = T.copy()
        T, powers, _it, conv = _picard(nodes, idx, links, sources, heaters, T_prev.copy(), modes, cap_dt, T_prev,
                                       tol=tol)
        conv_all = conv_all and conv
        t = s * dt
        for h in heaters:
            energy[h['key']] += powers[h['key']] * dt
            if reached[h['key']] is None and T[idx[h['sense']]] >= float(h['set']):
                reached[h['key']] = t
        lo, hi = np.minimum(lo, T), np.maximum(hi, T)
        if s % max(1, int(record_every)) == 0 or s == steps:
            times.append(t)
            for i, nd in enumerate(nodes):
                traj[nd['key']].append(float(T[i]))
    return {'ok': True, 'converged': conv_all, 'times_s': times, 'temps_C': traj,
            'final_C': {nd['key']: float(T[i]) for i, nd in enumerate(nodes)},
            'min_C': {nd['key']: float(lo[i]) for i, nd in enumerate(nodes)},
            'max_C': {nd['key']: float(hi[i]) for i, nd in enumerate(nodes)},
            'heaters': {h['key']: {'reached_set_s': reached[h['key']], 'energy_J': energy[h['key']]} for h in heaters}}
