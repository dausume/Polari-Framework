"""
@module ornament.custom.motifs

Ornaments from circles, polygons, spirals and waves. Each motif draws itself for a panel w x h mm at a repeat of `cell` mm:

    motif(w, h, cell, **more) -> Drawing: lines [(points [n, 2], closed)], areas [points], drawn on [0, w] x [0, h]

`lines` are given their width when the panel is made; `cover` areas hide what was drawn before them (woven bands). The drawings are our
own; the row of an OrnamentPattern says which old work or natural fact each follows.
"""
import math

import numpy as np

TAU = 2.0 * math.pi


class Drawing:
    def __init__(self):
        self.items = []                                                  # in order: ('line', pts, closed, k) | ('area', pts) | ('cover', pts, k)

    def line(self, pts, closed=False, k=1.0):
        self.items.append(('line', np.asarray(pts, float), closed, k))

    def area(self, pts):
        self.items.append(('area', np.asarray(pts, float)))

    def cover(self, pts, k):
        """rub out a band k line widths wide along pts"""
        self.items.append(('cover', np.asarray(pts, float), k))


def arc(cx, cy, r, a0=0.0, a1=TAU, n=None):
    n = n or max(6, int(abs(a1 - a0) / TAU * 64))
    a = np.linspace(a0, a1, n + 1)
    return np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])


def ngon(cx, cy, r, n, turn=0.0):
    a = turn + np.arange(n) * TAU / n
    return np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])


def _grid(w, h, cx, cy):
    for j in range(-1, int(h / cy) + 2):
        for i in range(-1, int(w / cx) + 2):
            yield i, j


def _fit(length, cell):
    """whole repeats over a length: (count, their true size)"""
    n = max(1, int(round(length / cell)))
    return n, length / n


# ---- bands ----------------------------------------------------------------------------------------------------------
def meander(w, h, cell, rows=1):
    """the running key: one line that winds in and out again without a break"""
    D = Drawing()
    n, c = _fit(w, cell)
    unit = np.array([(0, 0), (0, 4), (4, 4), (4, 1), (2, 1), (2, 2), (3, 2), (3, 3), (1, 3), (1, 0), (5, 0)], float) / 5.0
    for y0 in _band_rows(h, c, rows):
        pts = np.vstack([unit * [c, c] + [i * c, y0 + 0.1 * c] for i in range(n)])
        D.line(pts)
        D.line([(0, y0 - 0.1 * c), (w, y0 - 0.1 * c)])
        D.line([(0, y0 + 1.1 * c), (w, y0 + 1.1 * c)])
    return D


def _band_rows(h, c, rows):
    rows = int(rows) or max(1, int(h / (1.6 * c)))
    return [h * (r + 0.5) / rows - 0.5 * c for r in range(rows)]


def running_scroll(w, h, cell, rows=1, turns=1.6):
    """waves curling over, each spiral running on into the next"""
    D = Drawing()
    n, c = _fit(w, cell)
    for y0 in _band_rows(h, c, rows):
        ym = y0 + 0.5 * c
        for i in range(n):
            a = np.linspace(0, 1, 70)
            r = 0.36 * c * (1 - 0.86 * a)
            t = math.pi + a * TAU * turns * -1
            sp = np.column_stack([i * c + 0.55 * c + r * np.cos(t), ym + r * np.sin(t)])
            lead = np.column_stack([np.linspace(i * c, sp[0, 0], 14), ym - 0.36 * c + (sp[0, 1] - ym + 0.36 * c) * np.linspace(0, 1, 14) ** 2])
            D.line(np.vstack([lead, sp]))
        D.line([(0, ym - 0.38 * c), (w, ym - 0.38 * c)])
    return D


def step_fret(w, h, cell, rows=1):
    """a stair that ends in a square hook, each with its twin turned half round"""
    D = Drawing()
    n, c = _fit(w, cell)
    u = c / 8.0
    stair = [(0, 0), (4, 0), (4, 1), (3, 1), (3, 2), (2, 2), (2, 3), (1, 3), (1, 4), (0, 4)]
    hook = [(4.0, 0.5), (7.4, 0.5), (7.4, 3.6), (4.8, 3.6), (4.8, 2.0), (6.2, 2.0)]
    for y0 in _band_rows(h, c * 0.75, rows):
        yb = y0 + 0.0
        for i in range(n):
            D.area([(i * c + x * u, yb + y * u * 1.0) for x, y in stair])
            D.line([(i * c + x * u, yb + y * u) for x, y in hook])
        D.line([(0, yb - 0.6 * u), (w, yb - 0.6 * u)])
        D.line([(0, yb + 5.0 * u), (w, yb + 5.0 * u)])
    return D


def lotus_band(w, h, cell, rows=1):
    """open flowers and closed buds in turn, their stems joined by arcs"""
    D = Drawing()
    n, c = _fit(w, cell)
    for y0 in _band_rows(h, c, rows):
        for i in range(n):
            x, y = (i + 0.5) * c, y0 + 0.28 * c
            for a, r in ((0, 0.62), (0.42, 0.56), (-0.42, 0.56), (0.86, 0.44), (-0.86, 0.44)):
                D.line(_leaf(x, y, math.pi / 2 - a, r * c, 0.085 * c), True)
            xb = i * c
            D.line(_leaf(xb, y, math.pi / 2, 0.42 * c, 0.09 * c), True)
            for k in (0, 1):
                D.line(arc(xb + (0.25 + 0.5 * k) * c, y, 0.25 * c, math.pi, TAU))
        D.line(_leaf(w, y, math.pi / 2, 0.42 * c, 0.09 * c), True)
        D.line([(0, y - 0.32 * c), (w, y - 0.32 * c)])
        D.line([(0, y + 0.70 * c), (w, y + 0.70 * c)])
    return D


def _leaf(x, y, a, long, wide, n=18):
    t = np.linspace(0, 1, n)
    s = wide * np.sin(math.pi * t ** 0.8)
    top = np.column_stack([t * long, s])
    p = np.vstack([top, top[::-1][1:-1] * [1, -1]])
    c, q = math.cos(a), math.sin(a)
    return p @ np.array([[c, q], [-q, c]]) + [x, y]


def vine(w, h, cell, rows=1):
    """a long wave with leaves and tendrils on either side"""
    D = Drawing()
    n, c = _fit(w, cell)
    for y0 in _band_rows(h, c, rows):
        ym = y0 + 0.5 * c
        x = np.linspace(0, w, n * 40 + 1)
        D.line(np.column_stack([x, ym + 0.22 * c * np.sin(TAU * x / c)]), k=1.3)
        for i in range(2 * n):
            s = 1 if i % 2 == 0 else -1
            xs = (i + 0.5) * c / 2
            ys = ym + 0.22 * c * s
            for a, r in ((0.35, 0.40), (1.15, 0.30)):
                D.area(_leaf(xs - 0.05 * c, ys, s * -a if s < 0 else a, r * c * 0.9, 0.075 * c))
            t = np.linspace(0, 1, 40)
            r = 0.17 * c * (1 - 0.85 * t)
            a = -s * math.pi / 2 + s * TAU * 1.25 * t
            D.line(np.column_stack([xs + 0.02 * c + r * np.cos(a), ys - s * 0.32 * c + r * np.sin(a) * 1.0]), k=0.8)
    return D


def plait(w, h, cell, rows=1, strands=3):
    """bands woven over and under"""
    D = Drawing()
    n, c = _fit(w, cell)
    strands = int(strands)
    for y0 in _band_rows(h, c, rows):
        ym, amp = y0 + 0.5 * c, 0.38 * c
        f = lambda x, k: ym + amp * np.sin(TAU * x / c + TAU * k / strands)  # noqa: E731
        x = np.linspace(-0.02 * w, 1.02 * w, n * 48 + 1)
        for k in range(strands):
            D.line(np.column_stack([x, f(x, k)]), k=2.2)
        # crossings of every two strands, in order along the band: over and under change each time
        for a in range(strands):
            for b in range(a + 1, strands):
                base = (0.25 - (a + b) / (2.0 * strands)) * c
                for m in range(-2, 2 * n + 3):
                    xc = base + m * c / 2.0
                    if -c < xc < w + c:
                        o = a if (m + a + b) % 2 == 0 else b
                        s = np.linspace(xc - 0.085 * c, xc + 0.085 * c, 9)
                        p = np.column_stack([s, f(s, o)])
                        D.cover(p, 3.9)
                        D.line(np.column_stack([np.linspace(xc - 0.12 * c, xc + 0.12 * c, 9), f(np.linspace(xc - 0.12 * c, xc + 0.12 * c, 9), o)]), k=2.2)
    return D


def guilloche(w, h, cell, rows=1):
    """two waves crossing, with an eye in every loop"""
    D = plait(w, h, cell, rows, 2)
    n, c = _fit(w, cell)
    for y0 in _band_rows(h, c, rows):
        for m in range(2 * n + 1):
            D.area(arc((m + 0.5) * c / 2.0, y0 + 0.5 * c, 0.09 * c, n=20))
    return D


# ---- all-over --------------------------------------------------------------------------------------------------------
def waves_of_arcs(w, h, cell, rings=3):
    """rows of fans, each row half a step on and laid over the last"""
    D = Drawing()
    n, c = _fit(w, cell)
    R = c / 2.0
    row = R / 2.0
    for j in range(int(h / row) + 2, -2, -1):
        for i in range(-1, n + 1):
            x, y = (i + 0.5 + 0.5 * (j % 2)) * c, (j - 1) * row
            D.items.append(('blank', arc(x, y, R, n=40)))
            for q in range(int(rings)):
                D.line(arc(x, y, R * (1 - q / float(rings)), 0, TAU, 40), True)
    return D


def scales(w, h, cell):
    """overlapping pointed scales with a rib"""
    D = Drawing()
    n, c = _fit(w, cell)
    row = 0.55 * c
    for j in range(-2, int(h / row) + 3):
        for i in range(-1, n + 1):
            x, y = (i + 0.5 + 0.5 * (j % 2)) * c, j * row
            t = np.linspace(-1, 1, 25)
            p = np.column_stack([x + 0.5 * c * t, y + 0.85 * c * (np.abs(t) ** 1.8)])
            D.items.append(('blank', np.vstack([p, [(x + 0.5 * c, y + 1.5 * c), (x - 0.5 * c, y + 1.5 * c)]])))
            D.line(p)
            D.line([(x, y + 0.12 * c), (x, y + 0.5 * c)], k=0.7)
    return D


def hemp_leaf(w, h, cell):
    """six-pointed stars of long rhombs, on a net of triangles"""
    D = Drawing()
    n, c = _fit(w, cell)
    H = c * math.sqrt(3) / 2.0
    seen = set()

    def seg(p, q):
        k = tuple(sorted(((round(p[0], 2), round(p[1], 2)), (round(q[0], 2), round(q[1], 2)))))
        if k not in seen:
            seen.add(k)
            D.line([p, q])
    for j in range(-1, int(h / H) + 2):
        for i in range(-1, n + 2):
            ox = i * c + (0.5 * c if j % 2 else 0.0)
            A, B, C_, E = (ox, j * H), (ox + c, j * H), (ox + 0.5 * c, (j + 1) * H), (ox + 1.5 * c, (j + 1) * H)
            for T in ((A, B, C_), (B, E, C_)):
                g = (sum(p[0] for p in T) / 3.0, sum(p[1] for p in T) / 3.0)
                for a in range(3):
                    seg(T[a], T[(a + 1) % 3])
                    seg(T[a], g)
    return D


def honeycomb(w, h, cell):
    """six-sided cells"""
    D = Drawing()
    n, c = _fit(w, cell)
    R = c / math.sqrt(3)
    for j in range(-1, int(h / (1.5 * R)) + 2):
        for i in range(-1, n + 2):
            D.line(ngon((i + (0.5 if j % 2 else 0.0)) * c, j * 1.5 * R, R, 6, math.pi / 6), True)
    return D


def cells(w, h, cell, seed=7, even=2):
    """the cells nearest to scattered points, evened out: giraffe hide, dragonfly wing, dried mud"""
    from scipy.spatial import Voronoi
    D = Drawing()
    rng = np.random.default_rng(int(seed))
    m = cell * 2
    N = max(12, int((w + 2 * m) * (h + 2 * m) / cell ** 2))
    P = np.column_stack([rng.uniform(-m, w + m, N), rng.uniform(-m, h + m, N)])
    for step in range(int(even) + 1):
        far = 50 * (w + h)
        V = Voronoi(np.vstack([P, [(-far, -far), (far, -far), (-far, far), (far, far)]]))
        polys = [V.vertices[V.regions[V.point_region[i]]] if -1 not in V.regions[V.point_region[i]] else None for i in range(N)]
        if step < int(even):
            P = np.array([np.clip(q.mean(0), [-m, -m], [w + m, h + m]) if q is not None else p for q, p in zip(polys, P)])
    for q in polys:
        if q is not None and (q.min(0) < [w, h]).all() and (q.max(0) > 0).all():
            D.line(q, True)
    return D


def eight_star(w, h, cell):
    """eight-pointed stars and the crosses between them, each star two squares turned half a right angle"""
    D = Drawing()
    n, c = _fit(w, cell)
    m, d = _fit(h, c)
    for j in range(m):
        for i in range(n):
            x, y = (i + 0.5) * c, (j + 0.5) * d
            r = 0.5 * c
            k = r * math.cos(math.pi / 4) / math.cos(math.pi / 8)
            p = np.empty((16, 2))
            p[0::2], p[1::2] = ngon(x, y, r, 8), ngon(x, y, k, 8, math.pi / 8)
            D.line(p, True)
            D.line(p * 0.62 + np.array([x, y]) * 0.38, True, k=0.7)
    return D


def ogee(w, h, cell):
    """a net of pointed ovals with a leaf in each"""
    D = Drawing()
    n, c = _fit(w, cell)
    H = 1.7 * c
    y = np.linspace(0, h, 200)
    for i in range(-1, 2 * n + 2):
        s = 1 if i % 2 else -1
        D.line(np.column_stack([i * c / 2.0 + s * 0.24 * c * np.sin(TAU * y / H), y]))
    for j in range(-1, int(h / (H / 2)) + 2):
        for i in range(-1, n + 2):
            x0, y0 = (i + (0.5 if j % 2 else 0.0)) * c, (j + 0.5) * H / 2.0
            for a, r in ((0, 0.42), (0.75, 0.27), (-0.75, 0.27)):
                D.area(_leaf(x0, y0 - 0.22 * c, math.pi / 2 + a, r * c, 0.06 * c))
    return D


def four_leaf(w, h, cell):
    """quatrefoils in a square net"""
    D = Drawing()
    n, c = _fit(w, cell)
    m, d = _fit(h, c)
    for j in range(m):
        for i in range(n):
            x, y = (i + 0.5) * c, (j + 0.5) * d
            r = 0.2 * c
            q = np.vstack([arc(x + r * math.cos(a), y + r * math.sin(a), r, a - math.pi / 2, a + math.pi / 2, 16) for a in (0, math.pi / 2, math.pi, 1.5 * math.pi)])
            D.line(q, True)
            D.line(ngon(x, y, 0.66 * c, 4, math.pi / 4), True)
            D.area(arc(x, y, 0.06 * c, n=16))
    return D


def wood_grain(w, h, cell, seed=5, knots=2):
    """growth lines parting round knots"""
    D = Drawing()
    rng = np.random.default_rng(int(seed))
    K = [(rng.uniform(0.15, 0.85) * w, rng.uniform(0.25, 0.75) * h, rng.uniform(0.5, 1.0) * cell) for _ in range(int(knots))]
    x = np.linspace(0, w, 260)
    for y0 in np.arange(-0.5 * h, 1.5 * h, cell * 0.33):
        y = np.full_like(x, y0) + 0.18 * cell * np.sin(TAU * x / (0.9 * w) + y0 / cell)
        for kx, ky, r in K:
            off = y0 - ky                                                # one side for the whole line, or it would jump
            push = r * np.exp(-((x - kx) / (2.4 * r)) ** 2) * math.exp(-abs(off) / (3 * r))
            y = y + (push if off >= 0 else -push)
        D.line(np.column_stack([x, y]))
    for kx, ky, r in K:
        for q in (0.7, 0.35):
            D.line(arc(kx, ky, q * r) * [1, 1], True)
    return D


# ---- single ----------------------------------------------------------------------------------------------------------
def _middle(w, h):
    return w / 2.0, h / 2.0, 0.47 * min(w, h)


def rosette(w, h, cell, petals=16, rings=2):
    """petals round an eye within rings"""
    D = Drawing()
    x, y, R = _middle(w, h)
    petals = int(petals)
    for r in (1.0, 0.92):
        D.line(arc(x, y, R * r, n=120), True)
    for i in range(petals):
        D.line(_leaf(x + 0.2 * R * math.cos(i * TAU / petals), y + 0.2 * R * math.sin(i * TAU / petals), i * TAU / petals, 0.7 * R, 0.62 * R * math.pi / petals), True)
    D.area(arc(x, y, 0.13 * R, n=40))
    return D


def sunflower(w, h, cell, seeds=260):
    """seeds each turned on by the golden angle, farther out by the root of their number"""
    D = Drawing()
    x, y, R = _middle(w, h)
    g = math.pi * (3 - math.sqrt(5))
    N = int(seeds)
    for i in range(1, N + 1):
        r, a = R * 0.97 * math.sqrt(i / N), i * g
        q = 0.62 * R / math.sqrt(N) * (0.6 + 0.4 * i / N)
        D.area(_leaf(x + (r - q) * math.cos(a), y + (r - q) * math.sin(a), a, 2 * q, 0.62 * q, 9))
    return D


def snow_crystal(w, h, cell, branches=5):
    """six equal arms, each with side arms at sixty degrees"""
    D = Drawing()
    x, y, R = _middle(w, h)
    B = int(branches)
    for k in range(6):
        a = k * TAU / 6 + math.pi / 6
        u = np.array([math.cos(a), math.sin(a)])
        D.line([(x, y), (x + R * u[0], y + R * u[1])], k=1.5)
        for b in range(1, B + 1):
            t = 0.22 + 0.7 * b / (B + 1)
            L = 0.42 * (1 - t) + 0.05 + (0.08 if b % 2 else 0)
            for s in (1, -1):
                v = np.array([math.cos(a + s * math.pi / 3), math.sin(a + s * math.pi / 3)])
                p = np.array([x, y]) + R * t * u
                D.line([p, p + R * L * v])
    D.line(ngon(x, y, 0.17 * R, 6, math.pi / 6), True)
    D.line(ngon(x, y, 0.09 * R, 6, math.pi / 6), True)
    return D


def shell(w, h, cell, turns=3.0, ribs=34):
    """a spiral growing by the same share each turn, with growth ribs"""
    D = Drawing()
    x, y, R = _middle(w, h)
    turns = float(turns)
    g = math.log(3.0) / TAU                                             # three times as wide each turn, as in a nautilus
    top = TAU * turns
    f = lambda t: 1.05 * R * np.exp(g * (t - top))  # noqa: E731
    t = np.linspace(0, top, 300)
    ox, oy = x - 0.12 * R, y + 0.1 * R
    P = lambda t, r: np.column_stack([ox + r * np.cos(t), oy + r * np.sin(t)])  # noqa: E731
    D.line(P(t, f(t)), k=1.4)
    for a in np.linspace(TAU, top, int(ribs)):
        s = np.linspace(0, 1, 12)
        r0, r1 = f(a - TAU), f(a)
        D.line(P(a - 0.35 * np.sin(math.pi * s), r0 + (r1 - r0) * s), k=0.8)
    return D


def _gear(x, y, r, teeth, turn=0.0):
    m = 2.0 * r / teeth
    p = []
    for i in range(teeth):
        a = turn + i * TAU / teeth
        q = TAU / teeth
        for da, rr in ((-0.30, r - 1.1 * m), (-0.17, r + 0.9 * m), (0.17, r + 0.9 * m), (0.30, r - 1.1 * m)):
            p.append((x + rr * math.cos(a + da * q), y + rr * math.sin(a + da * q)))
    return np.array(p)


def gear_train(w, h, cell, seed=3):
    """meshing spoked wheels, as in a clock"""
    D = Drawing()
    rng = np.random.default_rng(int(seed))
    m = cell / 9.0                                                      # module: pitch diameter = module x teeth
    W = [(0.32 * w, 0.42 * h, 30, 0.0)]
    for _try in range(4000):
        x0, y0, z0, t0 = W[rng.integers(len(W))]
        z = int(rng.choice([12, 16, 20, 24, 30, 36]))
        a = rng.uniform(0, TAU)
        d = m * (z + z0) / 2.0
        x, y, r = x0 + d * math.cos(a), y0 + d * math.sin(a), m * z / 2.0
        if x < -r * 0.4 or y < -r * 0.4 or x > w + r * 0.4 or y > h + r * 0.4:
            continue
        if any(math.hypot(x - q[0], y - q[1]) < m * (z + q[2]) / 2.0 + 2.4 * m for q in W if q[:2] != (x0, y0)):
            continue
        # a tooth of the new wheel stands in a gap of the old one on the line between them
        turn = a + math.pi + math.pi / z - (a - t0) * z0 / z * -1.0
        W.append((x, y, z, turn))
        if len(W) > 40:
            break
    for x, y, z, t in W:
        r = m * z / 2.0
        D.line(_gear(x, y, r, z, t), True)
        D.line(arc(x, y, 0.78 * r), True)
        D.line(arc(x, y, 0.2 * r), True)
        S = 4 if z < 20 else 5 if z < 30 else 6
        for i in range(S):
            a = t + i * TAU / S
            D.line([(x + 0.2 * r * math.cos(a), y + 0.2 * r * math.sin(a)), (x + 0.78 * r * math.cos(a), y + 0.78 * r * math.sin(a))])
        D.area(arc(x, y, 0.07 * r + 0.2, n=16))
    return D


def compass(w, h, cell, points=16):
    """a wind rose from an old chart"""
    D = Drawing()
    x, y, R = _middle(w, h)
    P = int(points)
    for r in (1.0, 0.93, 0.36):
        D.line(arc(x, y, r * R, n=120), True)
    for i in range(72):
        a = i * TAU / 72
        D.line([(x + 0.93 * R * math.cos(a), y + 0.93 * R * math.sin(a)), (x + R * math.cos(a), y + R * math.sin(a))], k=0.7)
    for i in sorted(range(P), key=lambda i: (i % 2 == 0) + (i % 4 == 0)):
        a = i * TAU / P + math.pi / 2
        L = R * (0.88 if i % 4 == 0 else 0.68 if i % 2 == 0 else 0.5)
        tip = (x + L * math.cos(a), y + L * math.sin(a))
        b = [(x + 0.17 * R * math.cos(a + s * TAU / P * 1.0), y + 0.17 * R * math.sin(a + s * TAU / P * 1.0)) for s in (1, -1)]
        D.items.append(('blank', np.array([(x, y), b[0], tip, b[1]])))
        D.line([(x, y), b[0], tip, b[1]], True)
        D.area([(x, y), b[0], tip])
    return D


def rose_window(w, h, cell, petals=12):
    """a round window: lights with rounded heads round a middle, a ring of small rounds outside"""
    D = Drawing()
    x, y, R = _middle(w, h)
    P = int(petals)
    for r in (1.0, 0.25, 0.14):
        D.line(arc(x, y, r * R, n=100), True, k=1.3 if r == 1 else 1)
    q = 0.62 * math.sin(math.pi / P) * R / (1 + 0.0)
    for i in range(P):
        a = i * TAU / P
        u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        c = np.array([x, y])
        head = [c + 0.62 * R * u + 0.9 * q * (math.sin(t) * u + math.cos(t) * v) for t in np.linspace(0, math.pi, 17)]
        foot = 0.29 * R * math.sin(math.pi / P) * 0.8
        D.line([c + 0.29 * R * u + foot * v] + head + [c + 0.29 * R * u - foot * v], True)
        b = a + math.pi / P
        o = c + 0.845 * R * np.array([math.cos(b), math.sin(b)])
        rr = 0.115 * R * min(1.0, 12.0 / P)
        D.line(np.vstack([arc(o[0] + 0.5 * rr * math.cos(t + b), o[1] + 0.5 * rr * math.sin(t + b), 0.5 * rr, t + b - math.pi / 2, t + b + math.pi / 2, 8) for t in (0, TAU / 4, TAU / 2, 3 * TAU / 4)]), True)
    return D


def strapwork(w, h, cell):
    """flat bands bent into squares and rounds that pass over and under each other, a boss in each middle"""
    D = Drawing()
    n, c = _fit(w, cell)
    m, d = _fit(h, c)
    for j in range(m):
        for i in range(n):
            x, y = (i + 0.5) * c, (j + 0.5) * d
            ring = arc(x, y, 0.36 * c, n=72)
            sq = ngon(x, y, 0.5 * c, 4)
            D.line(sq, True, 2.0)
            D.line(ring, True, 2.0)
            # the ring crosses the square eight times: over and under in turn
            q = 0.5 * c / math.sqrt(2)                                  # the square's sides stand this far from the middle
            t = math.acos(min(1.0, q / (0.36 * c)))
            for k in range(4):
                for s, over in ((1, True), (-1, False)):
                    a = math.pi / 4 + k * math.pi / 2 + s * t
                    if over:
                        D.cover(arc(x, y, 0.36 * c, a - 0.2, a + 0.2, 8), 3.4)
                        D.line(arc(x, y, 0.36 * c, a - 0.27, a + 0.27, 10), k=2.0)
                    else:
                        o = np.array([x + 0.36 * c * math.cos(a), y + 0.36 * c * math.sin(a)])
                        u = np.array([-math.sin(math.pi / 4 + k * math.pi / 2), math.cos(math.pi / 4 + k * math.pi / 2)])
                        D.cover([o - 0.07 * c * u, o + 0.07 * c * u], 3.4)
                        D.line([o - 0.095 * c * u, o + 0.095 * c * u], k=2.0)
            for r in (0.15, 0.09):
                D.line(arc(x, y, r * c, n=32), True, 0.8)
            for k in range(4):
                a = k * math.pi / 2 + math.pi / 4
                D.area(_leaf(x + 0.17 * c * math.cos(a), y + 0.17 * c * math.sin(a), a, 0.12 * c, 0.035 * c))
    return D


def knot_roundel(w, h, cell, lobes=8, skip=3):
    """one endless line looping round a middle, over and under itself: the knots of Leonardo's academy, much simplified"""
    D = Drawing()
    x, y, R = _middle(w, h)
    p, q = int(lobes), int(skip)
    if math.gcd(p, q) != 1:
        raise ValueError('lobes and skip must share no factor, or the line falls apart')
    f = lambda t: np.column_stack([x + R * (0.62 + 0.34 * np.cos(p * t / q)) * np.cos(t), y + R * (0.62 + 0.34 * np.cos(p * t / q)) * np.sin(t)])  # noqa: E731
    top = TAU * q
    T = np.linspace(0, top, 220 * q + 1)
    D.line(f(T), True, 2.0)
    # where the line meets itself: same angle, a whole number of turns on, same distance: cos(p t / q) = cos(p (t + 2 pi k) / q)
    hits = []
    for k in range(1, q):
        for g in range(2 * p * q + 2):
            t1 = (math.pi * g * q / p) - math.pi * k
            if 0 <= t1 < top - TAU * k + 1e-9:
                hits.append((t1, t1 + TAU * k))
    order = sorted([(t % top, i, e) for i, H in enumerate(hits) for e, t in enumerate(H)])
    upper = {}
    for turn, (_t, i, e) in enumerate(order):
        if turn % 2 == 0:
            upper.setdefault(i, e)
    for i, H in enumerate(hits):
        t = H[upper.get(i, 0)]
        sp = np.linalg.norm(np.diff(f(np.array([t - 0.01, t + 0.01])), axis=0)) / 0.02
        a = 0.075 * R / sp
        D.cover(f(np.linspace(t - a, t + a, 9)), 3.4)
        D.line(f(np.linspace(t - 1.35 * a, t + 1.35 * a, 11)), k=2.0)
    D.line(arc(x, y, 0.12 * R), True)
    D.area(arc(x, y, 0.05 * R, n=20))
    return D


def candelabra(w, h, cell, rows=1):
    """a tall stem of urns and leaves, the same left and right, as on Renaissance pilasters"""
    D = Drawing()
    n, c = _fit(h, cell * 1.5)
    m = max(1, int(round(w / (1.1 * cell))))
    for i in range(m):
        x = (i + 0.5) * w / m
        R = min(0.46 * w / m, 0.42 * cell)
        D.line([(x, 0), (x, h)], k=1.2)
        for j in range(n):
            y = j * c
            t = np.linspace(0, 1, 26)
            urn = R * (0.12 + 0.30 * np.sin(math.pi * t) ** 1.5 + 0.10 * t ** 6)
            side = np.column_stack([urn, y + (0.05 + 0.27 * t) * c])
            D.area(np.vstack([side * [1, 1] + [x, 0], (side * [-1, 1] + [x, 0])[::-1]]))
            for s in (1, -1):
                u = np.linspace(0, 1, 60)
                r = 0.42 * R * (1 - 0.86 * u)
                a = -math.pi / 2 + TAU * 1.3 * u
                D.line(np.column_stack([x + s * (0.50 * R + r * np.cos(a)), y + 0.56 * c + r * np.sin(a)]))
                D.line([(x, y + 0.38 * c), (x + s * 0.50 * R, y + 0.56 * c - 0.42 * R)])
                for b, L in ((0.55, 0.55), (1.05, 0.7)):
                    D.area(_leaf(x, y + 0.74 * c, math.pi / 2 - s * b, L * R, 0.09 * R))
            D.area(_leaf(x, y + 0.72 * c, math.pi / 2, 0.24 * c, 0.1 * R))
    return D


MOTIFS = {f.__name__.replace('_', '-'): f for f in (meander, running_scroll, step_fret, lotus_band, vine, plait, guilloche, waves_of_arcs, scales, hemp_leaf, honeycomb, cells,
                                                    eight_star, ogee, four_leaf, wood_grain, rosette, sunflower, snow_crystal, shell, gear_train, compass, rose_window, strapwork, knot_roundel, candelabra)}
SORTS = dict({n: 'band' for n in ('meander', 'running-scroll', 'step-fret', 'lotus-band', 'vine', 'plait', 'guilloche')},
             **{n: 'single' for n in ('rosette', 'sunflower', 'snow-crystal', 'shell', 'compass', 'rose-window', 'knot-roundel')})


def sort_of(motif):
    return SORTS.get(motif, 'all-over')
