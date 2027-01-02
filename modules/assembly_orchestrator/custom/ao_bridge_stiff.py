"""
@module assembly_orchestrator.custom.ao_bridge_stiff

HOW FAR DOES A BRIDGE OVER THE BENCH GIVE WHEN A TILTED SCREWDRIVER PUSHES AND TWISTS ON IT? (robot_mounts open_driver_tilt: level there are no posts that take the torque; it goes up the tool's post into the gantry.)

  section(a, wall, material)   a square tube: area, bending, twist, kg a metre
  solve(nodes, bars, held, loads)   a frame in space: straight bars stiff at their joints (Euler beams, 6 movements a node); -> movements of each node
  bridge(size, sections, at, post_mm, front_mm)   four legs, a ring on top, a beam across it, a post down from the beam, the bit front_mm before the post: nodes, bars, held feet
  gives(size, sections, post_mm, front_mm, press_n, torque_nm)   the worst over places of beam and carriage and the four sides the tool may look: how far the bit moves sideways and along, how far it leans
  size_for(...)   the lightest of a row of tubes that stays within a limit
Small movements, linear. NOT here: play and give of carriages, rails and feet, bolted corners (they often give as much again: keep a factor), swinging, buckling, the moving weight's own sag (the same each time at a place, so it can be taught). mm, N, N m, kg, MPa; numpy.
"""
import math

import numpy as np

#: E, G, density kg/mm3: plain structural steel, aluminium; handbook values
MATERIALS = {'steel': (210000.0, 81000.0, 7.85e-6), 'aluminium': (70000.0, 26000.0, 2.7e-6)}


def section(a_mm, wall_mm, material):
    e, g, rho = MATERIALS[material]
    i = a_mm - 2.0 * wall_mm
    if i <= 0:
        raise ValueError('ao_bridge_stiff: no tube of %g with a wall of %g' % (a_mm, wall_mm))
    area, m = a_mm ** 2 - i ** 2, a_mm - wall_mm
    return dict(a=a_mm, wall=wall_mm, material=material, e=e, g=g, area=area, i=(a_mm ** 4 - i ** 4) / 12.0, j=m ** 3 * wall_mm, kg_m=area * rho * 1000.0)


#: what joins carriage and bit: far stiffer than any tube, not counted as weight
RIGID = dict(a=0.0, wall=0.0, material='rigid', e=210000.0, g=81000.0, area=1e5, i=1e9, j=1e9, kg_m=0.0)


def _bar(p, q, s):
    d = q - p
    L = float(np.linalg.norm(d))
    x = d / L
    ref = np.array((0.0, 0.0, 1.0)) if abs(x[2]) < 0.9 else np.array((1.0, 0.0, 0.0))
    y = np.cross(ref, x)
    y /= np.linalg.norm(y)
    R = np.array((x, y, np.cross(x, y)))
    k = np.zeros((12, 12))
    ea, gj, ei = s['e'] * s['area'] / L, s['g'] * s['j'] / L, s['e'] * s['i']
    for a, v in ((0, ea), (3, gj)):
        k[a, a] = k[a + 6, a + 6] = v
        k[a, a + 6] = k[a + 6, a] = -v
    for w, t, sg in ((1, 5, 1.0), (2, 4, -1.0)):
        f, m, n, h = 12 * ei / L ** 3, 6 * ei / L ** 2 * sg, 4 * ei / L, 2 * ei / L
        ix = [w, t, w + 6, t + 6]
        k[np.ix_(ix, ix)] += np.array(((f, m, -f, m), (m, n, -m, h), (-f, -m, f, -m), (m, h, -m, n)))
    T = np.kron(np.eye(4), R)
    return T.T @ k @ T


def solve(nodes, bars, held, loads):
    """nodes: {name: (x, y, z)}; bars: [(a, b, section)]; held: names fixed in all six; loads: {name: (fx, fy, fz, mx, my, mz)} N, N mm -> {name: six movements, mm and rad}"""
    names = list(nodes)
    at = {n: 6 * i for i, n in enumerate(names)}
    K, f = np.zeros((6 * len(names),) * 2), np.zeros(6 * len(names))
    for a, b, s in bars:
        ix = list(range(at[a], at[a] + 6)) + list(range(at[b], at[b] + 6))
        K[np.ix_(ix, ix)] += _bar(np.asarray(nodes[a], float), np.asarray(nodes[b], float), s)
    for n, v in loads.items():
        f[at[n]:at[n] + 6] += v
    free = [6 * i + j for i, n in enumerate(names) if n not in held for j in range(6)]
    u = np.zeros(len(f))
    u[free] = np.linalg.solve(K[np.ix_(free, free)], f[free])
    return {n: u[at[n]:at[n] + 6] for n in names}


def bridge(size, s, at, post_mm, front_mm, look, braced=False):
    """size: (along the rails, across, high) between the tubes' middles. s: dict(frame, beam, post) sections. at: (beam along, carriage across) as shares 0 to 1. look: level direction of the bit. braced: diagonals in the two long and the two short sides"""
    X, Y, Z = size
    bx, cy = X * at[0], Y * at[1]
    n, bars = {}, []
    for i, x in enumerate((0.0, X)):
        for j, y in enumerate((0.0, Y)):
            n['f%d%d' % (i, j)], n['t%d%d' % (i, j)] = (x, y, 0.0), (x, y, Z)
            bars.append(('f%d%d' % (i, j), 't%d%d' % (i, j), s['frame']))
    for j, y in enumerate((0.0, Y)):
        n['b%d' % j] = (bx, y, Z)
        bars += [('t0%d' % j, 'b%d' % j, s['frame']), ('b%d' % j, 't1%d' % j, s['frame'])]
    bars += [('t00', 't01', s['frame']), ('t10', 't11', s['frame'])]
    if braced:
        bars += [('f00', 't10', s['frame']), ('f01', 't11', s['frame']), ('f00', 't01', s['frame'])]
    n['c'], n['p'] = (bx, cy, Z), (bx, cy, Z - post_mm)
    n['bit'] = (bx + front_mm * look[0], cy + front_mm * look[1], Z - post_mm)
    bars += [('b0', 'c', s['beam']), ('c', 'b1', s['beam']), ('c', 'p', s['post']), ('p', 'bit', RIGID)]
    return n, bars, ('f00', 'f01', 'f10', 'f11')


def weight(size, s, post_mm, braced=False):
    X, Y, Z = size
    frame = 4 * Z + 2 * X + 2 * Y + (2 * math.hypot(X, Z) + math.hypot(Y, Z) if braced else 0.0)
    return dict(frame_kg=frame * s['frame']['kg_m'] / 1000.0, moving_kg=Y * s['beam']['kg_m'] / 1000.0 + post_mm * s['post']['kg_m'] / 1000.0)


def gives(size, s, post_mm, front_mm, press_n, torque_nm, braced=False, places=((0.1, 0.1), (0.1, 0.5), (0.5, 0.1), (0.5, 0.5))):
    """press pushes the tool back, the screw's torque turns it about its own axis. side_mm: across the screw's axis; lean_deg: of the axis itself, turn_deg: about it"""
    worst = dict(side_mm=0.0, along_mm=0.0, lean_deg=0.0, turn_deg=0.0)
    for at in places:
        for look in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
            n, bars, held = bridge(size, s, at, post_mm, front_mm, look, braced)
            d = np.array((look[0], look[1], 0.0))
            for sign in (1.0, -1.0):
                u = solve(n, bars, held, {'bit': np.concatenate((-press_n * d, sign * torque_nm * 1000.0 * d))})['bit']
                along = float(u[:3] @ d)
                turn = float(u[3:] @ d)
                got = dict(side_mm=float(np.linalg.norm(u[:3] - along * d)), along_mm=abs(along), lean_deg=math.degrees(float(np.linalg.norm(u[3:] - turn * d))), turn_deg=math.degrees(abs(turn)))
                worst = {k: max(worst[k], got[k]) for k in worst}
    return worst


def size_for(size, tubes, post_mm, front_mm, press_n, torque_nm, side_mm, lean_deg, spare=2.0, braced=False):
    """tubes: [(a, wall, material)], one for frame, beam and post alike; spare: for what is not reckoned (joints, carriages). -> the lightest that stays within the limits, or None"""
    best = None
    for t in tubes:
        s = dict.fromkeys(('frame', 'beam', 'post'), section(*t))
        g, w = gives(size, s, post_mm, front_mm, press_n, torque_nm, braced), weight(size, s, post_mm, braced)
        kg = w['frame_kg'] + w['moving_kg']
        if g['side_mm'] * spare <= side_mm and g['lean_deg'] * spare <= lean_deg and (best is None or kg < best['kg']):
            best = dict(tube=t, kg=kg, moving_kg=w['moving_kg'], **g)
    return best
