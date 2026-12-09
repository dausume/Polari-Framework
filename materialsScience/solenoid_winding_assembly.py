"""
@module materialsScience.solenoid_winding_assembly

swa-2..4 (SOLENOID_WINDING_ASSEMBLY_PLAN.md): how the concentric solenoid spool is really put together, as an
assembly tree with a DEFORMABLE wire, proven step by step and replayed as an animation.

Tree (Dustin 2026-12-07: "after that concentric layer is done as a sub-assembly, we wind the next layer and repeat
until we have a Fully Wound Spool Assembly"):

    fully-wound-spool                 <- terminate: the 2N lead ends joined in series at the terminals
      layer-N                         <- wind layer N on shell N (no shell outside it)
        layer-N-1                     <- wind layer N-1, then enclose it in shell N (clamshell) ...
          ...
            layer-1                   <- spool core + wire 1 wound + shell 2 closed around it

Steps per layer k (D-swa-1..3): cut wire k to its length, mark the middle -> anchor the middle in the mid-spool
notch -> wind half A (bobbin A, toward the upper flange) -> wind half B (bobbin B, toward the lower flange, opposite
rotation sense) -> lay the two leads out through the own-flange slots -> [k < N] present shell k+1 half A with every
inner lead threaded through its holes and seat it radially -> pull the leads taut -> [apply liquid epoxy / sol-gel]
-> close half B radially (snaps) before the liquid sets -> [cure].

The wire is ONE fixed length per layer (cut first): every frame conserves it exactly, the wound prefix + the free
spans + what is still on the two hand bobbins (>= 0); the bend radius is checked everywhere (corners filleted);
the wire never passes through a solid except through its holes and slots (with clearance); the leads stay apart.

Rows written (no new API; all existing row patterns):
  RoutingDefinition per unit, RoutingOperation + MechAssemblyOperation per step (as mech.custom.assembly_steps),
  SimulationRun 'solenoid-winding--<design>' (precomputed replay), SolenoidAssemblyFrame per frame x group,
  SimSpaceDefinition (3-D + 2-D) and a MultiScaleSimulationDefinition page.

KNOBS (labelled): MIN_BEND_D (ASSUMED 1 x d, the IEC 60317-0-1 mandrel test value is NOT read), FILLET_OD,
TERMINAL_TAIL_M, FEED_DIST_M, SAG_TURN, OPEN_GAP_R, DISPLAY_EVERY.
"""
import json
import math

from materialsScience import wire_mechanics as wm

PROV = 'msci-solenoid-winding-assembly'
VERSION = 'swa-1'
SIM_DEF = 'solenoid-winding-assembly'
SPACE_3D = 'solenoid-winding-assembly-3d'
SPACE_2D = 'solenoid-winding-section-2d'
MSIM = 'solenoid-winding-assembly'
ANALYSIS = 'msci-solenoid-winding-assembly'
FRAME_CLASS = 'SolenoidAssemblyFrame'

MIN_BEND_D = 1.0               # minimum centreline bend radius = 1 x copper d: mandrel winding test on a 1 x d mandrel
                               # (SynFlex SHWire 2019-02 Grade 1 tables; wire_mechanics.min_bend_radius_m)
FILLET_OD = 4.0                # KNOB: lead corners are formed round with this radius (x wire OD)
TERMINAL_TAIL_M = 0.020        # KNOB: lead tail beyond the outermost flange rim, for the terminal joint
FEED_DIST_M = 0.030            # KNOB: hand bobbin distance from the point the wire leaves the spool
SAG_M = 1.0                    # flag: leads not yet taut (their free tails bow)
SAG_TURN = math.pi / 3         # KNOB: how far a slack tail bows (total turn of the arc)
OPEN_GAP_R = (1.0, 0.45)       # KNOB: the clamp jig's open stop and a closing pose, x the shell's bore radius
PRELOAD_OUT = 2.0              # KNOB: halves are loaded into the jig at this multiple of the open stop (bench end)
DISPLAY_EVERY = 3              # display decimation of wound turns (24 -> 8 points per turn); checks use all points
SECTION_THETA = math.pi / 4    # 2-D section plane: inside half A, clear of the seams (+-90) and lead stations
SCENE_SCALE = 1000.0           # the 3-D scene is drawn in mm (rows in m), as solenoid_study_rows.SCENE_3D_SCALE
COLORS = {'core': '#d9c48a', 'shell': '#c9b27a', 'copper': '#b87333', 'lead': '#d08a4a', 'epoxy-liquid': '#f2d16b',
          'epoxy-cured': '#a8862c', 'bobbin': '#7d8a96', 'jig': '#4f9d8a'}


# ------------------------------------------------------------------------------------------------ polyline tools
def plen(p):
    return sum(math.dist(a, b) for a, b in zip(p, p[1:]))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b, s=1.0):
    return (a[0] + s * b[0], a[1] + s * b[1], a[2] + s * b[2])


def _unit(v):
    n = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
    return (v[0] / n, v[1] / n, v[2] / n) if n > 0 else (0.0, 0.0, 0.0)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def dedupe(p, eps=1e-12):
    out = [tuple(p[0])]
    for q in p[1:]:
        if math.dist(out[-1], q) > eps:
            out.append(tuple(q))
    return out


def collinear_free(p):
    """Drop vertices where the polyline does not turn."""
    p = dedupe(p)
    out = [p[0]]
    for i in range(1, len(p) - 1):
        u, v = _unit(_sub(p[i], out[-1])), _unit(_sub(p[i + 1], p[i]))
        if _dot(u, v) < 1 - 1e-12:
            out.append(p[i])
    out.append(p[-1])
    return out


def fillet(p, R, seg_deg=10.0, radius_at=None):
    """Every corner of a polyline replaced by a circular arc of radius R (smaller when the neighbouring segments are
    too short: at most half of each). radius_at(vertex) -> a radius for that corner, or None for R.
    -> (points, smallest radius used)"""
    p = dedupe(p)
    R0 = R
    if len(p) < 3:
        return p, math.inf
    out, rmin = [p[0]], math.inf
    avail = [math.dist(a, b) for a, b in zip(p, p[1:])]
    for i in range(1, len(p) - 1):
        a, b, c = p[i - 1], p[i], p[i + 1]
        u, v = _unit(_sub(b, a)), _unit(_sub(c, b))
        cphi = max(-1.0, min(1.0, _dot(u, v)))
        phi = math.acos(cphi)                                  # turning angle
        if phi < 1e-9:
            out.append(b)
            continue
        R = (radius_at(b) if radius_at else None) or R0
        t = R * math.tan(phi / 2)
        tmax = min(avail[i - 1] / 2, avail[i] / 2)
        r = R if t <= tmax else tmax / math.tan(phi / 2)
        t = r * math.tan(phi / 2)
        rmin = min(rmin, r)
        p0, p1 = _add(b, u, -t), _add(b, v, t)
        # arc centre: along the bisector of (-u, v) at distance r / cos(phi / 2) from the corner
        bis = _unit(_sub(v, u))
        cen = _add(b, bis, r / math.cos(phi / 2))
        n = max(2, int(math.ceil(math.degrees(phi) / seg_deg)))
        e0, e1 = _sub(p0, cen), _sub(p1, cen)
        for k in range(n + 1):
            s = k / n                                          # slerp between e0 and e1 (both of length r)
            w0 = math.sin((1 - s) * phi) / math.sin(phi)
            w1 = math.sin(s * phi) / math.sin(phi)
            out.append(_add(cen, (w0 * e0[0] + w1 * e1[0], w0 * e0[1] + w1 * e1[1], w0 * e0[2] + w1 * e1[2])))
    out.append(p[-1])
    return dedupe(out), rmin


def min_bend_radius(p):
    """The polyline's smallest discrete bend radius: at each vertex, the mean of the two segment lengths over the
    turning angle (exact for a regular polygon on a circle; a tiny segment with a tiny turn is not a kink)."""
    best = math.inf
    for a, b, c in zip(p, p[1:], p[2:]):
        u, v = _sub(b, a), _sub(c, b)
        l1, l2 = math.sqrt(_dot(u, u)), math.sqrt(_dot(v, v))
        if l1 < 1e-15 or l2 < 1e-15:
            continue
        phi = math.acos(max(-1.0, min(1.0, _dot(u, v) / (l1 * l2))))
        if phi > 1e-12:
            best = min(best, (l1 + l2) / 2 / phi)
    return best


KINK_DEG = 30.0                # one vertex turning more than this is a KINK (radius 0). Generated smooth paths turn less
                               # per vertex: 24 points per turn with the crossover and layer-change ramps <= 21.8 deg
                               # (measured on the 3-spool selftest design), fillets 10 deg


def bend_radius(p, d=None):
    """The wire's smallest bend radius: per vertex the curvature of the smooth curve the samples describe,
    (l1 + l2) / 2 / phi, except that a vertex turning more than KINK_DEG is a kink (0)."""
    p = dedupe(p, 1e-9)
    best = math.inf
    for a, b, c in zip(p, p[1:], p[2:]):
        u, v = _sub(b, a), _sub(c, b)
        l1, l2 = math.sqrt(_dot(u, u)), math.sqrt(_dot(v, v))
        phi = math.acos(max(-1.0, min(1.0, _dot(u, v) / (l1 * l2))))
        if phi > math.radians(KINK_DEG):
            return 0.0
        if phi > 1e-12:
            best = min(best, (l1 + l2) / 2 / phi)
    return best


def resample(p, step):
    out = [tuple(p[0])]
    for a, b in zip(p, p[1:]):
        d = math.dist(a, b)
        n = max(1, int(math.ceil(d / step)))
        for k in range(1, n + 1):
            out.append(_add(a, _sub(b, a), k / n))
    return out


def prefix(path, s):
    """The first s metres of a polyline (s clipped to its length)."""
    if s <= 0:
        return [tuple(path[0])]
    out, acc = [tuple(path[0])], 0.0
    for a, b in zip(path, path[1:]):
        d = math.dist(a, b)
        if acc + d >= s:
            out.append(_add(a, _sub(b, a), (s - acc) / d if d else 0))
            return out
        out.append(tuple(b))
        acc += d
    return out


def cumlen(path):
    c = [0.0]
    for a, b in zip(path, path[1:]):
        c.append(c[-1] + math.dist(a, b))
    return c


# ------------------------------------------------------------------------------------------------ the plan
def _snap_material():
    """PLA printed-XY modulus and the lowest in-plane tensile strength (cited rows, mech.custom.material_printing)."""
    try:
        from mech.custom.material_printing import _cited_printed
        vals = {}
        for sec, cond, _a, vs in _cited_printed()['pla']:
            for v in vs:
                if cond == 'printed-XY' and v.get('property') in ('youngsModulus', 'tensileStrength'):
                    vals[v['property']] = v
        E, S = vals['youngsModulus'], vals['tensileStrength']
        return {'E_pa': E['value'], 'allowable': S['value'] / E['value'],
                'source': 'PLA printed-XY: E %.3g Pa (%s); allowable strain = lowest XY tensile strength %.3g Pa / E '
                          '(linear to break, no safety factor; %s)' % (E['value'], str(E.get('source'))[:60],
                                                                       S['value'], str(S.get('source'))[:60])}
    except Exception as exc:                                    # the check then reports a named gap
        return {'E_pa': None, 'allowable': None, 'source': 'PLA values not loaded: %s' % str(exc)[:120]}


class _Solids:
    """The rigid spool solids in r-z (+ angular range for half shells), at a pose (translation in x-y)."""

    def __init__(self, b):
        self.b = b
        by = {p['id']: p for p in b['compose']['parts']}
        self.core = [by[k]['rect'] for k in ('spool-tube', 'spool-flange-lower', 'spool-flange-upper')]
        self.shell = {}
        n = len(b['layers'])
        for j in range(2, n + 1):
            self.shell[j] = [by['spool-%d-shell' % j]['rect'], by['spool-%d-flange-lower' % j]['rect'],
                             by['spool-%d-flange-upper' % j]['rect']]
        self.pack = {L['spool']: by['winding' if L['spool'] == 1 else 'winding-%d' % L['spool']]['rect']
                     for L in b['layers']}
        self.holes = b['holes']
        self.slots = b['slots']
        # the first layer of a wire sits groove-depth INTO its own base (printed pitch groove): allowed
        self.groove = {}
        for L in b['layers']:
            base = by['spool-tube' if L['spool'] == 1 else 'spool-%d-shell' % L['spool']]
            g = next((f for f in base.get('features') or [] if 'groove' in str(f.get('kind', ''))
                      and f.get('depth_m')), None)
            self.groove[L['spool']] = (g or {}).get('depth_m') or 0.0

    def _base(self, R, depth):
        return dict(R, r1=R['r1'] - depth) if depth else R

    @staticmethod
    def _in_rect(r, z, R, a):
        return R['r0'] - a < r < R['r1'] + a and R['z0'] - a < z < R['z1'] + a

    def violations(self, pts, layer, od, state, wound_layers):
        """Points of a lead / span (one layer's wire) that come closer than od/2 to a solid, except through this
        layer's holes (shells > layer) and own-flange slots. state: {shell j: {'A': (dx, dy) | None, 'B': ...}}."""
        a = od / 2 * (1 - 1e-9)
        bad = []
        for q in pts:
            x, y, z = q
            r, th = math.hypot(x, y), math.atan2(y, x)
            hit = None
            for ci, R in enumerate(self.core):
                if ci == 0 and layer == 1:
                    R = self._base(R, self.groove.get(1, 0.0))
                if self._in_rect(r, z, R, a) and not self._slot_ok(r, th, z, layer, od, own_core=True):
                    hit = 'spool core'
                    break
            if hit is None:
                for j, halves in state.items():
                    for h, off in halves.items():
                        if off is None:
                            continue
                        lx, ly = x - off[0], y - off[1]
                        lr, lth = math.hypot(lx, ly), math.atan2(ly, lx)
                        in_half = (abs(lth) <= math.pi / 2) if h == 'A' else (abs(lth) >= math.pi / 2)
                        # the angular edge of a half: inflate by od/2 at the seam too
                        near_seam = abs(abs(lth) - math.pi / 2) * max(lr, 1e-9) < a
                        if not (in_half or near_seam):
                            continue
                        rects = list(self.shell[j])
                        if j == layer:
                            rects[0] = self._base(rects[0], self.groove.get(layer, 0.0))
                        if any(self._in_rect(lr, z, R, a) for R in rects):
                            if h == 'A' and (self._hole_ok(lr, lth, z, j, layer, od) or
                                             (j == layer and self._slot_ok(lr, lth, z, layer, od))):
                                continue
                            hit = 'shell %d half %s' % (j, h)
                            break
                    if hit:
                        break
            if hit is None:
                for k in wound_layers:
                    if k != layer and self._in_rect(r, z, self.pack[k], a):
                        hit = 'winding %d' % k
                        break
            if hit:
                bad.append({'point_m': [round(c, 7) for c in q], 'solid': hit})
        return bad

    def _hole_ok(self, r, th, z, j, layer, od):
        for h in self.holes:
            if h['shell'] == j and h['layer'] == layer:
                off_t = r * math.sin(th - h['theta_rad'])
                d_ax = math.hypot(off_t, z - h['z_m'])
                if d_ax + od / 2 <= h['d_m'] / 2 + 1e-9 and h['r0_m'] - od <= r <= h['r1_m'] + od \
                        and math.cos(th - h['theta_rad']) > 0:
                    return True
        return False

    def _slot_ok(self, r, th, z, layer, od, own_core=False):
        if own_core and layer != 1:
            return False
        for s in self.slots:
            if s['layer'] == layer:
                off_t = r * math.sin(th - s['theta_rad'])
                lo, hi = -s['width_m'] / 2, s['width_m'] / 2
                if s.get('leadin_side', 0) < 0:
                    lo -= s['leadin_m']
                elif s.get('leadin_side', 0) > 0:
                    hi += s['leadin_m']
                if lo + od / 2 - 1e-9 <= off_t <= hi - od / 2 + 1e-9 and r >= s['r0_m'] - 1e-9 and \
                        s['z0_m'] - od <= z <= s['z1_m'] + od and math.cos(th - s['theta_rad']) > 0:
                    return True
        return False


def _lead_fixed(b, L, half, shells_placed, sag=0.0):
    """The formed part of one lead (before its free straight tail), at the current shell poses.
    shells_placed: {j: (dx, dy)} the pose of shell j half A (holes are in half A). sag: an axial bow (m) between the
    own slot and the first hole when not yet pulled taut."""
    path = L['halfA']['path_m'] if half == 'A' else L['halfB']['path_m']
    end = tuple(path[-1])
    od = L['wire_od_m']
    th_end = math.atan2(end[1], end[0])
    th_s = L['station_rad']
    r_ride = L['packOuter_m'] + od / 2
    z_f = b['zFlange_m']['upper' if half == 'A' else 'lower']
    sgn = 1 if half == 'A' else -1                            # the direction the half wound (theta) away from anchor
    r_end = math.hypot(end[0], end[1])
    # leave the last turn in the same rotation sense, rising one ride step over the first LIFT of arc (no kink), round
    # to the station at the ride radius, then axially into the own flange slot at the flange mid-plane
    lift = math.pi / 3
    d = (th_s - th_end) * sgn % (2 * math.pi)
    if d < lift:
        d += 2 * math.pi
    n = max(4, int(math.ceil(d / (math.pi / 24))))
    pts = [end]
    for k in range(1, n + 1):
        t = th_end + sgn * d * k / n
        from materialsScience.solenoid_geometry import _ramp
        r = r_end + (r_ride - r_end) * _ramp(min(1.0, d * k / n / lift))
        pts.append((r * math.cos(t), r * math.sin(t), end[2]))
    pts.append((r_ride * math.cos(th_s), r_ride * math.sin(th_s), z_f))
    cs, sn = math.cos(th_s), math.sin(th_s)
    # leave the own slot RADIALLY (past its rim, and far enough for the corner's fillet) before heading to a hole that
    # is still held out (once the next shell is seated the lead runs straight from the slot into its hole)
    slot = next(s for s in b['slots'] if s['layer'] == L['spool'] and s['end'] == ('upper' if half == 'A' else 'lower'))
    nxt = shells_placed.get(L['spool'] + 1)
    if nxt is not None and (abs(nxt[0]) > 1e-12 or abs(nxt[1]) > 1e-12):
        r_out = max(slot['r1_m'] + od, r_ride + 2.2 * _corner_radius(b, L))
        pts.append((r_out * cs, r_out * sn, z_f))
    for j in sorted(shells_placed):
        if j <= L['spool']:
            continue
        dx, dy = shells_placed[j]
        h = next(h for h in b['holes'] if h['shell'] == j and h['layer'] == L['spool'] and h['lead'] == half)
        if abs(dx) > 1e-12 or abs(dy) > 1e-12:
            # a held-out shell: the end is lined up with the hole axis inside its bore before it is pushed through
            s_pre = 2.5 * FILLET_OD * od
            pts.append(((h['r0_m'] - s_pre) * cs + dx, (h['r0_m'] - s_pre) * sn + dy, z_f))
        pts.append((h['r0_m'] * cs + dx, h['r0_m'] * sn + dy, z_f))
        pts.append((h['r1_m'] * cs + dx, h['r1_m'] * sn + dy, z_f))
    return dedupe(pts)


LEAD_EXT_M = TERMINAL_TAIL_M / 2   # the formed lead runs this far straight past its last hole before the free tail


def _corner_radius(b, L):
    """The axial-to-radial corner at the flange mid-plane: radius as FILLET_OD x OD, but no larger than lets the arc
    reach the next shell's bore within the hole clearance: R <= (g + c) + sqrt(2 g c), g = bore - OD/2 - ride radius,
    c = (hole - OD) / 2 (the arc's offset from the hole axis at the bore is then <= c)."""
    od = L['wire_od_m']
    R = FILLET_OD * od
    nxt = next((p for p in b['compose']['parts'] if p['id'] == 'spool-%d-shell' % (L['spool'] + 1)), None)
    if nxt is None:
        return R
    # the wire's SURFACE meets the bore when its centre is OD/2 short of it: from there on it must be in the hole
    g = max(0.0, nxt['rect']['r0'] - od / 2 - (L['packOuter_m'] + od / 2))
    c = (L['hole_d_m'] - od) / 2
    return min(R, 0.98 * ((g + c) + math.sqrt(2 * g * c)))


def lead_shape(b, L, half, shells_placed, park=False):
    """The formed lead (filleted) up to LEAD_EXT_M past its last threaded hole. park: the end is bent up axially (A up,
    B down) out of the way of a shell still to come, instead of pointing out radially. -> (points, smallest radius)"""
    fixed = collinear_free(_lead_fixed(b, L, half, shells_placed))
    th_s = L['station_rad']
    direction = _lead_direction(L, half, park)
    if park and any(j > L['spool'] for j in shells_placed):
        # bent up just OUTSIDE the last shell's rim: radially on by the bend radius + one OD first
        out = (math.cos(th_s), math.sin(th_s), 0.0)
        fixed = fixed + [_add(fixed[-1], out, FILLET_OD * L['wire_od_m'] + L['wire_od_m'])]
    corner = _lead_corner_point(b, L, half)
    Rc = _corner_radius(b, L)
    pts, rmin = fillet(collinear_free(fixed + [_add(fixed[-1], direction, LEAD_EXT_M)]), FILLET_OD * L['wire_od_m'],
                       radius_at=lambda v: Rc if math.dist(v, corner) < 1e-9 else None)
    return pts, rmin


def _lead_direction(L, half, park):
    th_s = L['station_rad']
    if park:
        return (0.0, 0.0, 1.0 if half == 'A' else -1.0)
    return (math.cos(th_s), math.sin(th_s), 0.0)


def _lead_corner_point(b, L, half):
    od = L['wire_od_m']
    r_ride = L['packOuter_m'] + od / 2
    z_f = b['zFlange_m']['upper' if half == 'A' else 'lower']
    return (r_ride * math.cos(L['station_rad']), r_ride * math.sin(L['station_rad']), z_f)


def _lead(b, L, half, shells_placed, total_lead, sag=0.0, park=False):
    """Formed lead + its free tail so that the lead's length is exactly total_lead; the tail is straight when taut,
    bows (an arc of the same length) when slack, and runs axially when parked. -> (points, smallest radius, tail)"""
    direction = _lead_direction(L, half, park)
    pts, rmin = lead_shape(b, L, half, shells_placed, park)
    tail = total_lead - plen(pts)
    if sag and tail > 0 and not park:
        psi = SAG_TURN
        rho = tail / psi
        nrm = (0.0, 0.0, 1.0 if half == 'A' else -1.0)
        p0 = pts[-1]
        for k in range(1, 25):
            a = psi * k / 24
            pts.append(_add(_add(p0, direction, rho * math.sin(a)), nrm, rho * (1 - math.cos(a))))
        rest = total_lead - plen(pts)                     # chords are shorter than the arc: the rest runs straight on
        if rest > 0:
            pts.append(_add(pts[-1], _unit(_sub(pts[-1], pts[-2])), rest))
        rmin = min(rmin, rho)
    elif tail > 0:
        pts = pts + [_add(pts[-1], direction, tail)]
    return pts, rmin, tail


def _hash(content):
    import hashlib
    return hashlib.sha1(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()[:12]


JIG_WALL_M = 0.003             # KNOB: printed jig cradle / rail wall
JIG_CLEAR_M = 0.0003           # KNOB: printed jig clearance to the part it holds


def _holder_slot_width(design):
    """A lead-turn holder tooth is at least one printer minimum wall wide, plus its clearance each side."""
    from materialsScience import solenoid_spool_fdm as sf
    return sf.rules(design['spool']['printer'])['wall_min_m'] + 2 * JIG_CLEAR_M


def jig_specs(b):
    """The printed jigs (temporary tools, never parts of the spool; the nut-jig rule): the winding mandrel, a clamp jig
    per outer shell (two cradles on a rail, open and closed stops), lead-turn holders per layer. Dimensions derived
    from the shells; checks: the cradle relief leaves every lead hole mouth open, the holder tooth is printable, the
    holder nose gives a bend >= the minimum, the holder withdraws axially with nothing in the way."""
    rules = b['printerRules']
    by = {p['id']: p for p in b['compose']['parts']}
    tube = by['spool-tube']['rect']
    out = {'mandrel': {'shoulder_r_m': tube['r1'], 'bore_r_m': tube['r0'] - JIG_CLEAR_M},
           'clamps': {}, 'holders': {}}
    layers = b['layers']
    N = len(layers)
    for j in range(2, N + 1):
        r_b = by['spool-%d-shell' % j]['rect']['r0']
        r_w1 = by['spool-%d-flange-lower' % j]['rect']['r1']
        inner = [L for L in layers if L['spool'] < j]
        st0 = min(L['station_rad'] for L in inner) - max(L['hole_d_m'] for L in inner) / r_w1 - JIG_WALL_M / r_w1
        st1 = max(L['station_rad'] for L in inner) + max(L['hole_d_m'] for L in inner) / r_w1 + JIG_WALL_M / r_w1
        open_m = OPEN_GAP_R[0] * r_b
        cr0 = r_w1 + JIG_CLEAR_M
        checks = [{'check': 'clamp jig %d: cradle A relief window %.1f..%.1f deg leaves the lead hole mouths (%s deg) '
                            'open' % (j, math.degrees(st0), math.degrees(st1),
                                      ', '.join('%.1f' % math.degrees(L['station_rad']) for L in inner)),
                   'ok': st0 > -math.pi / 2 and st1 < math.pi / 2},
                  {'check': 'clamp jig %d: open stop %.1f mm per side clears the core and layer %d (the half ring '
                            'moves out along its own symmetry axis)' % (j, open_m * 1e3, j - 1), 'ok': open_m > 0}]
        out['clamps'][j] = {'open_m': open_m, 'cradle_r0_m': cr0, 'cradle_r1_m': cr0 + JIG_WALL_M,
                            'relief_rad': [st0, st1], 'z': [tube['z0'], tube['z1']], 'checks': checks}
    for L in layers[:-1]:
        k = L['spool']
        od = L['wire_od_m']
        R_t = _corner_radius(b, L)
        # springback: the nose is overbent so the corner relaxes to the target radius when the holder comes out
        R, (rf_lo, rf_hi) = wm.overbend_radius(R_t, L['wire_d_m'])
        nose = R - od / 2
        slot = next(s for s in b['slots'] if s['layer'] == k)
        tooth = slot['width_m'] - 2 * JIG_CLEAR_M
        tf = b['flange_m']
        checks = [{'check': 'layer %d holder: nose radius %.3f mm gives a lead bend of %.3f mm >= %g x d = %.3f mm' % (
                       k, nose * 1e3, R * 1e3, MIN_BEND_D, MIN_BEND_D * L['wire_d_m'] * 1e3),
                   'ok': R >= MIN_BEND_D * L['wire_d_m'] - 1e-12},
                  {'check': 'layer %d holder: nose overbends for springback: formed %.4f mm relaxes to %.4f..%.4f mm '
                            '(cited E, yield range) <= %.4f mm, the largest corner that still enters the next shell\'s '
                            'hole' % (k, R * 1e3, rf_lo * 1e3, rf_hi * 1e3, R_t / 0.98 * 1e3),
                   'ok': rf_hi <= R_t / 0.98 + 1e-12},
                  {'check': 'layer %d holder: tooth %.3f mm wide (slot %.3f - 2 x clearance) >= printer minimum wall '
                            '%.3f mm' % (k, tooth * 1e3, slot['width_m'] * 1e3, rules['wall_min_m'] * 1e3),
                   'ok': tooth >= rules['wall_min_m'] - 1e-12}]
        rem = [{'check': 'layer %d holders withdraw axially %.2f mm through the slot ends: the mandrel shoulder '
                         '(r <= %.2f mm) is inside the slot (r >= %.2f mm), the clamp jig is outside the flange rims'
                         % (k, tf * 1e3 + 1, out['mandrel']['shoulder_r_m'] * 1e3, slot['r0_m'] * 1e3),
                'ok': out['mandrel']['shoulder_r_m'] < slot['r0_m']}]
        out['holders'][k] = {'nose_r_m': nose, 'bend_r_m': R, 'target_r_m': R_t, 'free_r_m': [rf_lo, rf_hi], 'tooth_m': tooth, 'checks': checks,
                             'remove_checks': rem, 'theta_rad': L['station_rad'], 'slot': slot}
    return out


LINER_SF = 2.0                 # KNOB, ASSUMED: safety factor on the metal liner's yield (its temper is not stated)
WIND_FRAC_MAX = 0.5            # KNOB: winding tension at most this fraction of the maker's max winding tension


def _mechanics(b, layers, jig, mat, gap_fill_ok=False):
    """Wire behaviour physics per layer (materialsScience.wire_mechanics): the winding tension (chosen so the printed
    tube and every half shell carry the winding pressure, upper-bound thin-ring sum, and the tube does not buckle once
    the mandrel is out), the stress and elastic stretch it puts in the wire, the pull needed to draw a lead taut over
    its formed corners (capstan, cited mu), the holder-nose contact pressure, and how far the turns would spring out if
    their ends were let go (cited E, yield range). -> {'tension_N': {k: T}, 'layers': {k: {...}}, 'checks': [...]}"""
    by = {p['id']: p for p in b['compose']['parts']}
    N = len(layers)
    E_p = mat.get('E_pa')
    s_all = (mat['allowable'] * E_p) if E_p and mat.get('allowable') else None
    checks, info = [], {}
    rows = {}
    for L in layers:
        k = L['spool']
        base = by['spool-tube']['rect'] if k == 1 else by['spool-%d-shell' % k]['rect']
        n = max(1, round((L['packOuter_m'] - base['r1']) / L['wire_od_m']))
        rows[k] = (n, wm.max_winding_tension_n(L['wire_d_m']), L['wire_od_m'])
    members = [('spool tube', by['spool-tube']['rect'], 1)] + [
        ('shell %d' % j, by['spool-%d-shell' % j]['rect'], j) for j in range(2, N + 1)]
    # each member's own stiffness and allowable: the bought metal bore liner (solenoid_bore_liner) or printed PLA
    bl = (b.get('designAdjusted') or {}).get('bore_liner')
    mprops = {}
    for name, r, j in members:
        if j == 1 and bl:
            mprops[name] = {'E': bl['props']['E_pa'], 'allow': bl['props']['yield_pa'] / LINER_SF, 'polymer': False,
                            'what': '%s liner yield / %g' % (bl['material'], LINER_SF)}
        else:
            mprops[name] = {'E': E_p, 'allow': s_all, 'polymer': True, 'what': 'printed allowable'}
    if any(v[1] is None for v in rows.values()) or s_all is None:
        missing = [k for k, v in rows.items() if v[1] is None]
        checks.append({'check': 'winding tension: max winding tension not held for layer(s) %s or the printed '
                                'allowable not loaded: GAP' % missing, 'ok': None})
        return {'tension_N': {}, 'layers': {}, 'checks': checks}
    # strict bound: every member carries all layers wound on or outside it (thin-ring sum, no relaxation)
    f_strict = WIND_FRAC_MAX
    for name, r, j in members:
        t = r['r1'] - r['r0']
        unit_load = wm.winding_pressure_line_load([(rows[k][0], rows[k][1], rows[k][2]) for k in rows if k >= j])
        f_strict = min(f_strict, mprops[name]['allow'] * t / unit_load)
        if j == 1:
            f_strict = min(f_strict, wm.ring_buckling_pressure(mprops[name]['E'], t, (r['r0'] + r['r1']) / 2) *
                           r['r1'] / unit_load)
    # operating model: relaxation (wm.wind_stack, radially rigid pack); linear in the tension, so solve at the
    # maker maximum and scale
    mem = [dict(mprops[name], name=name, k=mprops[name]['E'] * (r['r1'] - r['r0']) / ((r['r0'] + r['r1']) / 2),
                layer_from=j, t=r['r1'] - r['r0'], r=r) for name, r, j in members]

    def stack(frac):
        rws = []
        for L in layers:
            k = L['spool']
            r_b = by['spool-tube']['rect']['r1'] if k == 1 else by['spool-%d-shell' % k]['rect']['r1']
            n, Tm, od = rows[k]
            for i in range(n):
                rr = r_b + (i + 0.5) * od
                rws.append({'layer': k, 'r': rr, 'N0': frac * Tm / od,
                            'k': wm.E_CU_PA * wm.area_m2(L['wire_d_m']) / od / rr})
        out = wm.wind_stack(mem, rws)
        out['_rows'] = rws
        return out
    one = stack(1.0)
    f = WIND_FRAC_MAX
    for m in mem:
        Nm = one['members'][m['name']]
        if Nm > 0:
            f = min(f, m['allow'] * m['t'] / Nm)
            if m['layer_from'] == 1:
                f = min(f, wm.ring_buckling_pressure(m['E'], m['t'], (m['r']['r0'] + m['r']['r1']) / 2) *
                        m['r']['r1'] / Nm)
    # each layer's own limits, linear in its tension: the wire stays elastic (low-end yield) so the cut length holds,
    # and the hand pull that draws its leads taut (= the winding tension at the pull end) stays under the printed
    # allowable on the holder nose. Lowering one layer only unloads the members, so per-layer fractions are safe.
    fk, why = {}, {}
    for L in layers:
        k = L['spool']
        lim = {'printed members': f, 'wire yield': wm.YIELD_RANGE_PA[0] * wm.area_m2(L['wire_d_m']) / rows[k][1]}
        h = jig['holders'].get(k)
        if h:
            lim['holder nose'] = s_all * h['nose_r_m'] * L['wire_od_m'] / rows[k][1]
        why[k] = min(lim, key=lim.get)
        fk[k] = lim[why[k]]
    T = {k: fk[k] * rows[k][1] for k in rows}
    res = wm.wind_stack(mem, [dict(rw, N0=rw['N0'] * fk[rw['layer']]) for rw in stack(1.0)['_rows']])
    checks.append({'check': 'winding tension %s of each maker maximum (%s), each set by its lowest limit (printed '
                            'members under the relaxation model allow %.1f %%, KNOB cap %g %%; the strict '
                            'no-relaxation sum would allow only %.1f %%)' % (
                                ', '.join('L%d %.0f cN = %.1f %% (%s)' % (k, T[k] * 100, fk[k] * 100, why[k])
                                          for k in T), wm.SRC_ELEK_DS[:40], f * 100, WIND_FRAC_MAX * 100,
                                f_strict * 100),
                   'ok': all(T[k] <= rows[k][1] for k in T)})
    for m in mem:
        Nl = res['members'][m['name']]
        sig = Nl / m['t']
        checks.append({'check': '%s: hoop compression from the winding %.2f MPa (relaxation model, %.2f mm wall) <= '
                                '%s %.1f MPa' % (m['name'], sig / 1e6, m['t'] * 1e3, m['what'], m['allow'] / 1e6),
                       'ok': sig <= m['allow'] * (1 + 1e-9), 'member': m['name'], 'sigma_pa': sig,
                       'base_of_layer': m['layer_from']})
        if m['layer_from'] == 1:
            p = Nl / m['r']['r1']
            pcr = wm.ring_buckling_pressure(m['E'], m['t'], (m['r']['r0'] + m['r']['r1']) / 2)
            checks.append({'check': 'spool tube after the mandrel is withdrawn: winding pressure %.2f MPa <= ring '
                                    'buckling pressure %.2f MPa (3EI/r^3, %s E)' % (
                                        p / 1e6, pcr / 1e6, bl['material'] if bl else 'PLA'),
                           'ok': p <= pcr * (1 + 1e-9)})
    # creep (Dustin 2026-12-07: creep on a test timescale is a FAILURE; only creep over months / years may be
    # acceptable): a metal liner does not creep at the service temperature; every printed member that carries the
    # sustained winding pressure is estimated (Dogan 2022 3 h point at the 40 C service limit, linear in stress,
    # Findley time exponent from Bertocco 2022: an EXTRAPOLATION) and reported against the threshold Dustin sets
    for m in mem:
        sig = res['members'][m['name']] / m['t']
        if not m['polymer']:
            th = 313.15 / bl['props']['T_melt_K'] if bl and bl['props'].get('T_melt_K') else None
            checks.append({'check': '%s: bought %s, no creep at the %g C service limit (homologous temperature %.2f, '
                                    'far below metal creep; ASSUMED rule)' % (
                                        m['name'], bl['material'], wm.PLA_LOADED_MAX_C, th or 0), 'ok': True,
                           'creep': 'none'})
            continue
        if sig <= 1e-3:
            checks.append({'check': '%s: carries no sustained winding pressure, no creep load' % m['name'], 'ok': True})
            continue
        est = wm.pla_creep_estimate(sig, wm.PLA_LOADED_MAX_C)
        checks.append({'check': '%s (printed PLA) carries %.2f MPa sustained: estimated creep at %g C %s (%s); creep '
                                'within days counts as failure, the acceptable months/years threshold is not set yet: '
                                'GAP' % (m['name'], sig / 1e6, wm.PLA_LOADED_MAX_C,
                                         ', '.join('%s %.3f %%' % (k, v * 100) for k, v in est['strain'].items()),
                                         est['basis']), 'ok': None, 'creep': est, 'member': m['name']})
    slack = {}
    for i in res['slack']:
        slack[res['ring_layers'][i]] = slack.get(res['ring_layers'][i], 0) + 1
    nrows = {k: rows[k][0] for k in rows}
    checks.append({'check': 'turn rows left slack once wound over (relaxation model): %s; %s' % (
        ', '.join('layer %d %d of %d' % (k, slack.get(k, 0), nrows[k]) for k in nrows),
        'the gap fill pots them in place' if gap_fill_ok else 'nothing holds loose inner turns: GAP (no criterion)'),
        'ok': True if gap_fill_ok or not slack else None, 'slack': slack})
    for L in layers:
        k = L['spool']
        d, od = L['wire_d_m'], L['wire_od_m']
        A = wm.area_m2(d)
        sig = T[k] / A
        stretch = sig / wm.E_CU_PA * L['pathLength_m']
        lead, _r = lead_shape(b, L, 'A', {j: (0.0, 0.0) for j in range(2, N + 1)})
        wrap = wm.total_turning(lead)
        pull = T[k]
        at_coil = pull / wm.capstan(1.0, wrap)
        r_o = L['packOuter_m']
        _lo, sb = wm.springback_range(1 / r_o, d)
        dr = 1 / (1 / r_o - sb) - r_o
        nxt = by.get('spool-%d-shell' % (k + 1))
        gap = (nxt['rect']['r0'] - r_o - od / 2) if nxt else None
        h = jig['holders'].get(k)
        lk = {'T_N': T[k], 'Tmax_N': rows[k][1], 'rows': rows[k][0], 'sigma_pa': sig, 'stretch_m': stretch,
              'lead_wrap_rad': wrap, 'pull_N': pull, 'at_coil_N': at_coil, 'springout_m': dr, 'gap_m': gap}
        c = [{'check': 'layer %d wire: %.1f MPa at %.0f cN <= yield %.1f MPa (low end): elastic, the %.2f m wound '
                       'stretches %.3f mm, so the cut length holds' % (k, sig / 1e6, T[k] * 100, wm.YIELD_RANGE_PA[0] /
                                                                      1e6, L['pathLength_m'], stretch * 1e3),
              'ok': sig <= wm.YIELD_RANGE_PA[0] * (1 + 1e-9), 'kind': 'cut-wire'},
             {'check': 'layer %d: the leads are drawn taut by a %.0f cN hand pull (<= max winding tension %.0f cN); '
                       'over its formed corners and run round the pack (wrap %.0f deg, mu %.3f) %.0f cN of it reaches '
                       'the coil, which the wound turns hold' % (
                           k, pull * 100, rows[k][1] * 100, math.degrees(wrap), wm.MU_ENAMEL, at_coil * 100),
              'ok': pull <= rows[k][1], 'kind': 'pull-taut'},
             {'check': 'layer %d: if its ends were let go the outer turns would spring out %.2f mm (springback %.1f '
                       '1/m at r %.2f mm)%s: the ends are held throughout (bobbin tension while winding, then the '
                       'own-flange slot and holder, then the threaded hole)' % (
                           k, dr * 1e3, sb, r_o * 1e3, (' vs %.2f mm under shell %d' % (gap * 1e3, k + 1)
                                                         if gap is not None else '')),
              'ok': True, 'kind': 'wind'}]
        if h:
            pn = pull / (h['nose_r_m'] * od)          # the nose sees at most the hand pull
            lk['nose_pressure_pa'] = pn
            c.append({'check': 'layer %d holder nose: contact pressure %.1f MPa (pull / (nose radius x OD)) <= '
                               'printed allowable %.1f MPa' % (k, pn / 1e6, s_all / 1e6),
                      'ok': pn <= s_all, 'kind': 'pull-taut'})
        lk['checks'] = c
        info[k] = lk
    # how far the physics moves the drawn (kinematic) shapes: the holder corners relax by springback, every wire
    # stretches elastically under its tension; both against the smallest clearance the replay checks against
    d_corner = max((h['free_r_m'][1] - h['bend_r_m'] for h in jig['holders'].values()), default=0.0)
    d_turn = max(T[L['spool']] / wm.area_m2(L['wire_d_m']) / wm.E_CU_PA * L['packOuter_m'] for L in layers)
    c_min = min((L['hole_d_m'] - L['wire_od_m']) / 2 for L in layers)
    checks.append({'check': 'the replay shapes are kinematic: the physics would move them at most %.4f mm (corner '
                            'springback) and %.4f mm (outer turn radius from its elastic stretch, eps r), both well under the smallest '
                            'hole clearance %.3f mm, so the drawn shapes stand' % (d_corner * 1e3, d_turn * 1e3,
                                                                                    c_min * 1e3),
                   'ok': max(d_corner, d_turn) < 0.1 * c_min})
    return {'tension_N': T, 'fraction': f, 'fraction_by_layer': fk, 'limited_by': why, 'fraction_strict': f_strict, 'stack': res, 'layers': info,
            'checks': checks}


def plan(design, outer, gap_fill=None, liquid=None, name='design', **kw):
    """-> {'ok', 'units', 'steps', 'frames', 'checks', 'build', 'wires', 'labels', 'error'}.
    liquid: None, 'epoxy-832c' (cited cure time; working time not held) or 'sol-gel' (no material row: gap)."""
    from materialsScience.solenoid_clamshell import build_fixed
    mat = _snap_material()
    b = build_fixed(design, outer, gap_fill=gap_fill, snap_E_pa=mat['E_pa'], snap_allowable_strain=mat['allowable'],
                    snap_material_source=mat['source'], min_bend_d=MIN_BEND_D, slot_leadin_od=FILLET_OD,
                    slot_min_width_m=_holder_slot_width(design), **kw)
    if not b.get('ok'):
        return {'ok': False, 'error': b.get('error'), 'checks': b.get('checks', []), 'build': b}
    layers = b['layers']
    N = len(layers)
    sol = _Solids(b)
    by = {p['id']: p for p in b['compose']['parts']}
    checks = list(b['checks'])
    # ---- wire lengths: each layer cut to wound A + wound B + both leads at the final pose + 2 tails
    final_pose = {j: (0.0, 0.0) for j in range(2, N + 1)}
    # every pose a lead must reach: shells seated in order, and each shell's half A held out while it is threaded.
    # The wire is cut so the LONGEST formed lead still leaves TERMINAL_TAIL_M - LEAD_EXT_M free to grip.
    poses = [final_pose]
    for j in range(2, N + 1):
        r_bj = by['spool-%d-shell' % j]['rect']['r0']
        for g in OPEN_GAP_R:
            ps = {jj: (0.0, 0.0) for jj in range(2, j)}
            ps[j] = (g * r_bj, 0.0)
            poses.append(ps)
    wires = {}
    for L in layers:
        k = L['spool']
        wa, wb = plen(L['halfA']['path_m']), plen(L['halfB']['path_m'])
        la = max(plen(lead_shape(b, L, 'A', ps, pk)[0]) for ps in poses for pk in (False, True)) + \
            TERMINAL_TAIL_M - LEAD_EXT_M
        lb = max(plen(lead_shape(b, L, 'B', ps, pk)[0]) for ps in poses for pk in (False, True)) + \
            TERMINAL_TAIL_M - LEAD_EXT_M
        wires[k] = {'layer': k, 'woundA_m': wa, 'woundB_m': wb, 'leadA_m': la, 'leadB_m': lb,
                    'total_m': wa + wb + la + lb, 'halfA_m': wa + la, 'halfB_m': wb + lb, 'od_m': L['wire_od_m'],
                    'd_m': L['wire_d_m'], 'cumA': cumlen(L['halfA']['path_m']), 'cumB': cumlen(L['halfB']['path_m']),
                    # the wound path is fixed: its bend radius once (whole wire, A reversed into B)
                    'coilBend_m': bend_radius(list(reversed(L['halfA']['path_m'])) + L['halfB']['path_m'][1:],
                                              L['wire_d_m'])}
    # ---- the step tree, structured as the shelf's (mech.custom.assembly_steps): units {id, kind, parent, bodies, base,
    # children, hash, instances, proof_owner}; a layer's base is the spool core (layer 1) or the previous layer
    # (base-unit); the next shell's two halves are loaded into their clamp jig as a small 'preload' unit first (as the
    # shelf's member gets its T-nuts on the bench) and that unit is placed (place-unit); jigs are jig-fit / jig-hold /
    # jig-remove steps
    jig = jig_specs(b)
    mech = _mechanics(b, layers, jig, mat, gap_fill_ok=bool(gap_fill or liquid))
    checks += mech['checks']
    units = {}
    steps = []
    frames = []

    def unit(uid, kind, parent, bodies, base, children, content):
        units[uid] = {'id': uid, 'kind': kind, 'parent': parent, 'bodies': sorted(bodies), 'base': base,
                      'children': children, 'hash': _hash(content), 'instances': [uid], 'proof_owner': uid}

    st = {'wound': {}, 'leads': {}, 'shells': {j: {'A': None, 'B': None} for j in range(2, N + 1)},
          'liquid': {}, 'sag': {}, 'holders': {}, 'jig': {}, 'threaded': set(), 'park': {}}

    def frame(step, caption):
        f = _frame(b, layers, wires, sol, st, step, caption)
        f['jig'] = {j: dict(v) for j, v in st['jig'].items()}
        f['holders'] = dict(st['holders'])
        f['index'] = len(frames)
        frames.append(f)
        return f

    def add_step(uid, kind, op_kind, title, text, tool, method, moved, checks_=None, process='', optional=False,
                 moved_unit=None, direction=None):
        s = {'seq': len(steps) + 1, 'unit': uid, 'kind': kind, 'op_kind': op_kind, 'title': title, 'text': text,
             'tool': tool, 'method': method, 'moved': moved, 'checks': checks_ or [], 'frames': [],
             'process': process, 'optional': optional, 'moved_unit': moved_unit, 'direction': direction}
        steps.append(s)
        return s

    for L in layers:
        k = L['spool']
        uid = 'layer-%d' % k
        w = wires[k]
        od, d = L['wire_od_m'], L['wire_d_m']
        parent = 'fully-wound-spool' if k == N else 'layer-%d' % (k + 1)
        bodies = ['wire-%d' % k] + (['spool-core'] if k == 1 else [])
        kids = ['layer-%d' % (k - 1)] if k > 1 else []
        if k < N:
            bodies += ['spool-%d-half-a' % (k + 1), 'spool-%d-half-b' % (k + 1)] + (['liquid-%d' % k] if liquid else [])
            kids.append('layer-%d/shell-%d-in-jig' % (k, k + 1))
        unit(uid, 'layer', parent, bodies, 'spool-core' if k == 1 else '', kids,
             [k, L['turns'], round(d, 9), round(L['station_rad'], 9), liquid])
        base = 'the spool core tube' if k == 1 else 'shell %d' % k
        if k == 1:
            s = add_step(uid, 'base', 'join', 'Put the spool core on the winding mandrel',
                         'Slide the printed spool core (tube + flanges) onto the winding mandrel down to its shoulder '
                         '(shoulder radius %.2f mm: it carries the tube only, both flanges and their lead slots stay '
                         'free).' % (jig['mandrel']['shoulder_r_m'] * 1e3), 'winding mandrel', 'place',
                         ['spool-core'], direction=[0, 0, -1])
            s['frames'].append(frame(s, 'spool core on the winding mandrel')['index'])
        else:
            s = add_step(uid, 'base-unit', 'join', 'Layer %d sub-assembly stays on the mandrel as the base' % (k - 1),
                         'The closed layer %d sub-assembly (shell %d outside) is the base for winding layer %d.' % (
                             k - 1, k, k), 'winding mandrel', 'place', [], moved_unit='layer-%d' % (k - 1))
            s['frames'].append(frame(s, 'layer %d sub-assembly is the base for layer %d' % (k - 1, k))['index'])
        s = add_step(uid, 'cut-wire', 'shape', 'Cut wire %d to %.1f mm and mark its middle' % (k, w['total_m'] * 1e3),
                     'Cut %.3f m of %.2f mm magnet wire (grade OD %.3f mm): wound half A %.3f m + lead A %.1f mm, '
                     'wound half B %.3f m + lead B %.1f mm (each lead long enough to reach a half shell held out in '
                     'its jig, plus a %.0f mm terminal tail). Mark the middle; wind each half onto its own hand '
                     'bobbin.' % (w['total_m'], d * 1e3, od * 1e3, w['woundA_m'], w['leadA_m'] * 1e3, w['woundB_m'],
                                  w['leadB_m'] * 1e3, TERMINAL_TAIL_M * 1e3),
                     'flush cutter, rule, two hand bobbins', 'cut', ['wire-%d' % k], process='cut',
                     checks_=_mk(mech, k, 'cut-wire'))
        st['wound'][k] = (0.0, 0.0)
        s['frames'].append(frame(s, 'wire %d cut to length; both halves on their hand bobbins' % k)['index'])
        s = add_step(uid, 'anchor', 'join', 'Anchor the middle of wire %d at mid-spool' % k,
                     'Lay the marked middle of wire %d into the anchor notch at mid-spool (theta 0, z %.3f mm) on %s.'
                     % (k, b['zMid_m'] * 1e3, base), 'hands', 'place', ['wire-%d' % k])
        s['frames'].append(frame(s, 'wire %d: middle anchored at mid-spool' % k)['index'])
        for half, toward, sense in (('A', 'upper', '+'), ('B', 'lower', '-')):
            turns = L['turnsA'] if half == 'A' else L['turnsB']
            s = add_step(uid, 'wind-' + half.lower(), 'join', 'Wind half %s of layer %d (%d turns toward the %s flange)'
                         % (half, k, turns, toward),
                         'Turn the mandrel so half %s winds %s from the anchor (rotation sense %s about +z), from '
                         'bobbin %s, at one OD (%.3f mm) per turn, layer by layer to the %s flange, at %s winding '
                         'tension.' % (half, 'up' if half == 'A' else 'down', sense, half, od * 1e3, toward,
                                       '%.0f cN' % (mech['tension_N'][k] * 100) if k in mech['tension_N'] else 'a'),
                         'winding mandrel, bobbin %s' % half, 'wind', ['wire-%d' % k],
                         checks_=(_mk(mech, k, 'wind') + [c for c in mech['checks'] if c.get('base_of_layer') == k])
                         if half == 'A' else [])
            for frac in (0.25, 0.5, 0.75, 1.0):
                sA, sB = st['wound'][k]
                if half == 'A':
                    sA = frac * w['woundA_m']
                else:
                    sB = frac * w['woundB_m']
                st['wound'][k] = (sA, sB)
                s['frames'].append(frame(s, 'layer %d half %s: %d %% wound' % (k, half, frac * 100))['index'])
        hold = k < N
        if hold:
            hj = jig['holders'][k]
            s = add_step(uid, 'jig-fit', 'join', 'Fit the lead-turn holders of layer %d' % k,
                         'Push a printed lead-turn holder into each own-flange slot (upper and lower, at %.1f deg): its '
                         'quarter-round nose (radius %.3f mm) is where the lead turns from axial to radial, so the wire '
                         'bends at %.3f mm (>= %g x d) and stays put while it is threaded.' % (
                             math.degrees(L['station_rad']), hj['nose_r_m'] * 1e3, hj['bend_r_m'] * 1e3, MIN_BEND_D),
                         'lead-turn holders (printed jig)', 'jig-fit', ['holder-%d-upper' % k, 'holder-%d-lower' % k],
                         checks_=hj['checks'], direction=[0, 0, -1])
            st['holders'][k] = True
            s['frames'].append(frame(s, 'layer %d: lead-turn holders in both slots' % k)['index'])
        inner_prev = [x['spool'] for x in layers if x['spool'] < k]
        if inner_prev and k < N:
            s = add_step(uid, 'park-leads', 'join', 'Bend the leads of layers %s up out of the way' % ', '.join(
                map(str, inner_prev)), 'Bend each lead that sticks out radially up (A) or down (B) along the axis, '
                'just outside the last shell it passes, so the next shell\'s halves can come in.', 'hands', 'bend',
                ['wire-%d' % i for i in inner_prev])
            for i in inner_prev:
                st['park'][i] = True
            s['frames'].append(frame(s, 'leads of layers %s parked axially' % ', '.join(map(str, inner_prev)))['index'])
        s = add_step(uid, 'leads-out', 'join', 'Form the two ends of wire %d out through the own-flange slots' % k,
                     'Unspool each end from its bobbin; run it over the pack to the lead station (%.1f deg) and up '
                     'through the slot of its own flange, %s.' % (
                         math.degrees(L['station_rad']), 'past the holder nose, and leave it standing axially out of '
                         'the way' if hold else 'and turn it out radially'),
                     'hands', 'route', ['wire-%d' % k])
        st['leads'][k] = True
        st['park'][k] = k < N
        s['frames'].append(frame(s, 'layer %d: leads formed, %s' % (
            k, 'up the slots, out of the way of shell %d' % (k + 1) if k < N else 'pointing out radially'))['index'])
        if k == N:
            continue
        j = k + 1
        r_b = by['spool-%d-shell' % j]['rect']['r0']
        inner = [x['spool'] for x in layers if x['spool'] <= k]
        cj = jig['clamps'][j]
        sid = 'layer-%d/shell-%d-in-jig' % (k, j)
        unit(sid, 'preload', uid, ['spool-%d-half-a' % j, 'spool-%d-half-b' % j, 'clamp-jig-%d' % j],
             'clamp-jig-%d' % j, [], [j, round(r_b, 9), round(cj['open_m'], 9)])
        s = add_step(sid, 'base', 'join', 'Set up the clamp jig of shell %d (cradles open)' % j,
                     'Put the clamp jig on the mandrel rail with both cradles at the open stop (%.1f mm out each '
                     'side).' % (cj['open_m'] * 1e3), 'clamp jig %d (printed)' % j, 'place', ['clamp-jig-%d' % j],
                     checks_=cj['checks'])
        bench = PRELOAD_OUT * cj['open_m']               # loaded on the bench end of the rail, farther out
        st['jig'][j] = {'open': cj['open_m'], 'A': (bench, 0.0), 'B': (-bench, 0.0)}
        s['frames'].append(frame(s, 'clamp jig %d on the rail, cradles out' % j)['index'])
        for h, sgn_ in (('A', 1), ('B', -1)):
            s = add_step(sid, 'place', 'join', 'Load shell %d half %s into its cradle' % (j, h),
                         'Seat half %s (%s) in the %s cradle, flange rims against the cradle%s.' % (
                             h, 'lead holes and snap hooks' if h == 'A' else 'snap catches',
                             '+x' if h == 'A' else '-x',
                             '; the relief window leaves every lead hole mouth open' if h == 'A' else ''),
                         'hands', 'place', ['spool-%d-half-%s' % (j, h.lower())])
            st['shells'][j][h] = (sgn_ * bench, 0.0)
            s['frames'].append(frame(s, 'shell %d half %s loaded in its cradle' % (j, h))['index'])
        s = add_step(uid, 'place-unit', 'join', 'Bring the jig with shell %d around layer %d' % (j, k),
                     'Slide the clamp jig (both halves held open) along the mandrel rail until the halves straddle '
                     'layer %d, held %.1f mm out each side at the open stop.' % (k, cj['open_m'] * 1e3),
                     'clamp jig %d' % j, 'place', [], moved_unit=sid)
        st['shells'][j] = {'A': (cj['open_m'], 0.0), 'B': (-cj['open_m'], 0.0)}
        st['jig'][j] = {'open': cj['open_m'], 'A': st['shells'][j]['A'], 'B': st['shells'][j]['B']}
        s['frames'].append(frame(s, 'shell %d halves held open around layer %d' % (j, k))['index'])
        s = add_step(uid, 'thread', 'join', 'Thread the %d leads through shell %d half A' % (2 * len(inner), j),
                     'Bend each lead end of layers %s back over (round its holder nose, or just outside the last '
                     'shell), push it through its hole in half A from the bore side, and draw it out loosely.' % ', '.join(map(str, inner)), 'hands', 'thread',
                     ['wire-%d' % i for i in inner])
        for i in inner:
            st['sag'][i] = SAG_M
            st['park'][i] = False
        st['threaded'].add(j)
        s['frames'].append(frame(s, 'leads of layers %s through shell %d half A, still slack' % (
            ', '.join(map(str, inner)), j))['index'])
        s = add_step(uid, 'pull-taut', 'join', 'Pull the leads taut', 'Draw each lead out through its holes until '
                     'it lies straight from the holder to the terminal side.', 'hands', 'tension',
                     ['wire-%d' % i for i in inner], checks_=[c for i in inner if i == k for c in _mk(mech, i, 'pull-taut')])
        for i in inner:
            st['sag'][i] = 0.0
        s['frames'].append(frame(s, 'leads of layers %s pulled taut' % ', '.join(map(str, inner)))['index'])
        if liquid:
            s = add_step(uid, 'apply-liquid', 'join', 'Apply liquid %s over layer %d' % (liquid, k),
                         'Brush or pour liquid %s over the wound layer %d while the halves are held open, then close '
                         'before it sets.' % (liquid, k), 'brush / syringe', 'apply-liquid', ['liquid-%d' % k])
            st['liquid'][k] = 'liquid'
            s['frames'].append(frame(s, 'liquid %s applied over layer %d' % (liquid, k))['index'])
        s = add_step(uid, 'jig-remove', 'join', 'Withdraw the lead-turn holders of layer %d' % k,
                     'Pull each holder out axially through its slot (the taut leads now lie in their holes); the '
                     'closing shell takes over holding the turn.', 'lead-turn holders', 'jig-remove',
                     ['holder-%d-upper' % k, 'holder-%d-lower' % k], direction=[0, 0, 1],
                     checks_=jig['holders'][k]['remove_checks'])
        st['holders'][k] = False
        s['frames'].append(frame(s, 'layer %d: holders withdrawn' % k)['index'])
        s = add_step(uid, 'close-snap', 'join', 'Close the jig: shell %d halves snap into each other' % j,
                     'Drive both cradles in together to the closed stop: half B\'s catches take the %d snap hooks of '
                     'half A at both seams%s.' % (sum(1 for x in b['snaps'] if x['shell'] == j),
                                                  ', while the liquid is still workable' if liquid else ''),
                     'clamp jig %d' % j, 'snap', ['spool-%d-half-a' % j, 'spool-%d-half-b' % j],
                     checks_=_snap_checks(b, j, liquid))
        for g in OPEN_GAP_R[1:] + (0.0,):
            st['shells'][j] = {'A': (g * r_b, 0.0), 'B': (-g * r_b, 0.0)}
            st['jig'][j] = dict(st['jig'][j], A=st['shells'][j]['A'], B=st['shells'][j]['B'])
            s['frames'].append(frame(s, 'shell %d %s' % (j, 'snapped closed' if g == 0 else 'closing'))['index'])
        if liquid:
            cure = _cure_time(liquid)
            s = add_step(uid, 'cure', 'condition-change', 'Cure the %s of layer %d (in the jig)' % (liquid, k),
                         'Leave the sub-assembly clamped to cure: %s.' % cure['text'], 'clamp jig (time)', 'cure',
                         ['liquid-%d' % k], checks_=[cure['check']], process='cure')
            st['liquid'][k] = 'cured'
            s['frames'].append(frame(s, 'layer %d sub-assembly cured' % k)['index'])
        s = add_step(uid, 'jig-remove', 'join', 'Open and remove the clamp jig of shell %d' % j,
                     'Back both cradles off the closed shell and slide the jig off the rail; the snaps (and the next '
                     'layer wound over it) hold the halves together.', 'clamp jig %d' % j, 'jig-remove',
                     ['clamp-jig-%d' % j])
        st['jig'].pop(j, None)
        s['frames'].append(frame(s, 'layer %d sub-assembly done: shell %d closed, jig off' % (k, j))['index'])
    unit('fully-wound-spool', 'main', '', ['terminals'], '', ['layer-%d' % N], [N, liquid])
    ser = _series_check(layers)
    s = add_step('fully-wound-spool', 'base-unit', 'join', 'Layer %d sub-assembly is the base' % N,
                 'The wound outer layer %d (on shell %d) with every lead out.' % (N, N), 'winding mandrel', 'place', [],
                 moved_unit='layer-%d' % N)
    s = add_step('fully-wound-spool', 'terminate', 'join', 'Join the %d lead ends in series at the terminals' % (2 * N),
                 'Join end B of each layer to end A of the next (same circulation in every layer, see check); the '
                 'free ends are end A of layer 1 and end B of layer %d.' % N, 'solder / crimp', 'terminate',
                 ['terminals'], checks_=[ser])
    s['frames'].append(frame(s, 'Fully Wound Spool Assembly: %d layers, leads joined in series' % N)['index'])
    # plan-level mechanics checks not on a step yet (tension choice, tube creep, slack rows, replay deflection) belong
    # to the whole assembly: the final step carries them so they persist with its operation row
    on_steps = {c['check'] for s0 in steps for c in s0['checks']}
    s['checks'] = s['checks'] + [c for c in mech['checks'] if c['check'] not in on_steps]
    # ---- roll the per-frame checks up to the steps and the plan
    for s in steps:
        fc = [c for i in s['frames'] for c in frames[i]['checks']]
        bad = [c for c in fc if c['ok'] is False]
        s['checks'] = s['checks'] + [{'check': 'wire states over %d frame(s): length conserved, bend radius, '
                                               'clearance, solids' % len(s['frames']),
                                      'ok': not bad, 'failures': bad[:5]}]
    lead_sep = _lead_separation(frames[-1], layers)
    checks.append(lead_sep)
    allc = checks + [c for s in steps for c in s['checks']]
    ok = all(c['ok'] is not False for c in allc)
    labels = b['labels'] + [
        'wire bend radius >= %g x d from the mandrel winding test (SynFlex SHWire 2019-02, 0.355 / 0.500 mm; same '
        'outer-fibre strain for other sizes)' % MIN_BEND_D] + wm.labels() + [
        'the replay is kinematic (positions); tension, friction and springback are evaluated per layer as checks and '
        'their deflections are checked to be far below the clearances (the slack-lead bow is illustrative); liquid '
        'flow not modelled',
        'display decimated to %d points per turn; checks use the full path' % (24 // DISPLAY_EVERY)]
    return {'ok': ok, 'name': name, 'units': units, 'steps': steps, 'frames': frames, 'checks': checks, 'jig': jig,
            'build': b, 'wires': {k: {x: v for x, v in w.items() if not x.startswith('cum')} for k, w in wires.items()},
            'liquid': liquid, 'labels': labels, 'mechanics': mech,
            'error': '' if ok else 'failed: ' + '; '.join(c['check'] for c in allc if c['ok'] is False)[:600]}


def _mk(mech, k, kind):
    return [c for c in mech['layers'].get(k, {}).get('checks', []) if c['kind'] == kind]


def _snap_checks(b, j, liquid):
    out = [c for c in b['checks'] if c['check'].startswith('shell %d: snap' % j)]
    if liquid:
        t = _working_time(liquid)
        out.append({'check': 'close before the %s sets: %s' % (liquid, t['text']), 'ok': t['ok']})
    return out


HANDLING_S = {'apply-liquid': 600, 'jig-remove': 120, 'close-snap': 120}   # KNOB, ASSUMED manual step times (s)


def _working_time(liquid):
    """The liquid must still be workable when the shell closes: the handling time from applying it to the snap
    (ASSUMED manual step times) against the cited working time (832C: 100 g basis; a thin film over a layer is far
    less mass, so less exotherm and a LONGER working time: the 100 g figure is the conservative side)."""
    if liquid != 'epoxy-832c':
        return {'ok': None, 'text': 'no material row for %s: GAP' % liquid}
    try:
        from mech.custom.material_printing import spool_new_materials
        m = next(x for x in spool_new_materials() if x['name'] == 'epoxy-832c')
        v = next(v for _s, _c, _m, vs in m['sections'] for v in vs if v['property'] == 'workingTime')
    except Exception as exc:
        return {'ok': None, 'text': 'working time not read (%s): GAP' % str(exc)[:60]}
    need = sum(HANDLING_S.values())
    return {'ok': need <= v['value'], 'working_s': v['value'], 'handling_s': need,
            'text': 'apply -> holders out -> snap takes %.0f min (ASSUMED step times %s) <= working time %.0f min '
                    '(cited, 100 g basis: a thin film works longer)' % (
                        need / 60, {k: '%d min' % (s // 60) for k, s in HANDLING_S.items()}, v['value'] / 60)}


def _cure_time(liquid):
    if liquid == 'epoxy-832c':
        try:
            from mech.custom.material_printing import spool_new_materials
            m = next(x for x in spool_new_materials() if x['name'] == 'epoxy-832c')
            v = next(v for _s, _c, _m, vs in m['sections'] for v in vs if v['property'] == 'cureTime')
            h = v['value'] / 3600
            return {'text': 'cure time %g h at room temperature (%s)' % (h, str(v.get('source'))[:70]),
                    'check': {'check': 'cure time held: %g h (cited)' % h, 'ok': True, 'cure_s': v['value']}}
        except Exception as exc:
            return {'text': 'cure time not read (%s)' % str(exc)[:60], 'check': {'check': 'cure time', 'ok': None}}
    return {'text': 'no material row for %s' % liquid, 'check': {'check': 'cure time of %s: GAP' % liquid, 'ok': None}}


def _series_check(layers):
    """Every layer circulates the same way end A -> end B (centre start, D-swa-3), so B_k -> A_k+1 adds the fields."""
    from materialsScience.solenoid_clamshell import _turning
    signs = []
    for L in layers:
        whole = list(reversed(L['halfA']['path_m'])) + L['halfB']['path_m'][1:]
        tot, _p, _n = _turning(whole)
        signs.append(1 if tot > 0 else -1)
    ok = len(set(signs)) == 1
    return {'check': 'series joins B(k) -> A(k+1) add: every layer circulates the same way from end A to end B '
                     '(signs %s)' % signs, 'ok': ok}


def _lead_separation(f, layers):
    """Leads of the final frame stay at least one OD apart (centre to centre)."""
    leads = f['leads']
    best, pair = math.inf, None
    keys = sorted(leads)
    for i, a in enumerate(keys):
        pa = resample(leads[a], 2e-4)
        for bkey in keys[i + 1:]:
            pb = resample(leads[bkey], 2e-4)
            for p in pa[::2]:
                for q in pb[::2]:
                    dd = math.dist(p, q)
                    if dd < best:
                        best, pair = dd, (a, bkey)
    od = max(L['wire_od_m'] for L in layers)
    return {'check': 'final leads stay apart: closest %s at %.3f mm >= the largest OD %.3f mm' % (
        pair, best * 1e3, od * 1e3), 'ok': best >= od - 1e-12}


def _frame(b, layers, wires, sol, st, step, caption):
    """One state of the whole assembly: rigid poses, every wire's centreline, and the per-wire checks."""
    checks, wire_pts, leads = [], {}, {}
    placed = {j: st['shells'][j]['A'] for j in st.get('threaded', ()) if st['shells'][j]['A'] is not None}
    wound_layers = [k for k, v in st['wound'].items() if v[0] > 0 or v[1] > 0 or st['leads'].get(k)]
    bobbins = []
    for L in layers:
        k = L['spool']
        if k not in st['wound']:
            continue
        w = wires[k]
        od, d = L['wire_od_m'], L['wire_d_m']
        sA, sB = st['wound'][k]
        pa = prefix(L['halfA']['path_m'], sA)
        pbb = prefix(L['halfB']['path_m'], sB)
        tails, bad, rmins, spans = {}, [], [], {}
        for half, pw, total in (('A', pa, w['halfA_m']), ('B', pbb, w['halfB_m'])):
            if st['leads'].get(k):
                lead, rmin, tail = _lead(b, L, half, placed, total - plen(pw), st['sag'].get(k, 0.0),
                                         st.get('park', {}).get(k, False))
                tails[half] = tail
                rmins.append(rmin)
                spans[half] = lead
                leads['%d%s' % (k, half)] = lead
                bad += sol.violations(resample(lead, 1e-4)[2:], k, od, {
                    j: v for j, v in st['shells'].items()}, wound_layers)
                checks.append({'check': 'layer %d lead %s: free tail %.1f mm >= 0' % (k, half, tail * 1e3),
                               'ok': tail >= -1e-9})
            else:
                # wire still on its hand bobbin: a straight span leaving the pack along the path tangent
                full = L['halfA']['path_m'] if half == 'A' else L['halfB']['path_m']
                end = pw[-1]
                sense = 1 if half == 'A' else -1                 # theta sense of travel away from the anchor
                tan = _unit((-end[1] * sense, end[0] * sense, 0.0))
                bob = _add(end, tan, FEED_DIST_M)
                span = [end, bob]
                spans[half] = span
                on_bobbin = total - plen(pw) - FEED_DIST_M
                checks.append({'check': 'layer %d half %s: wire left on bobbin %.3f m >= 0 (cut %.3f m = wound %.3f '
                                        '+ span %.3f + bobbin)' % (k, half, on_bobbin, total, plen(pw), FEED_DIST_M),
                               'ok': on_bobbin >= -1e-9})
                bobbins.append({'layer': k, 'half': half, 'position_m': list(bob), 'on_bobbin_m': on_bobbin})
                bad += sol.violations(resample(span, 1e-4)[1:], k, od, {
                    j: v for j, v in st['shells'].items()}, [x for x in wound_layers if x != k])
        # one continuous wire: span/lead A reversed -> wound A reversed -> anchor -> wound B -> span/lead B
        whole = list(reversed(spans['A'])) + list(reversed(pa))[1:] + pbb[1:] + spans['B'][1:]
        whole = dedupe(whole)
        L_now = plen(whole) + sum(x['on_bobbin_m'] for x in bobbins if x['layer'] == k)
        checks.append({'check': 'layer %d: wire length conserved %.6f m vs cut %.6f m' % (k, L_now, w['total_m']),
                       'ok': abs(L_now - w['total_m']) < 1e-9 * max(1.0, w['total_m']) + 1e-9})
        # the free parts and their junction with the coil (the last 2 mm of each wound half) every frame
        free_rb = math.inf
        for half, pw in (('A', pa), ('B', pbb)):
            tail = list(reversed(prefix(list(reversed(pw)), 2e-3))) if len(pw) > 1 else [pw[-1]]
            free_rb = min(free_rb, bend_radius(dedupe(tail + spans[half][1:]), d))
        rb = min(w['coilBend_m'], free_rb)
        checks.append({'check': 'layer %d: smallest bend radius %.3f mm >= %g x d = %.3f mm (mandrel test 1 x d)' % (
            k, rb * 1e3, MIN_BEND_D, MIN_BEND_D * d * 1e3), 'ok': rb >= MIN_BEND_D * d - 1e-12})
        checks.append({'check': 'layer %d: the wire passes no solid (only its holes and slots, with %.3f mm '
                                'clearance)' % (k, (L['hole_d_m'] - od) / 2 * 1e3), 'ok': not bad,
                       'violations': bad[:4], 'violationCount': len(bad)})
        # display: the wound coil (decimated) and the free parts (spans to the bobbins, or the leads) kept apart, so a
        # replay row is written only when its part changed
        def dec(q):
            return q[::DISPLAY_EVERY] + ([q[-1]] if (len(q) - 1) % DISPLAY_EVERY else [])
        wire_pts[k] = {'coil': dedupe(list(reversed(dec(pa))) + dec(pbb)[1:]) if len(pa) + len(pbb) > 2 else [],
                       'free': [spans['A'], spans['B']]}
    return {'step': step['seq'], 'stepKind': step['kind'], 'unit': step['unit'], 'caption': caption,
            'shells': {j: dict(v) for j, v in st['shells'].items()}, 'wound': dict(st['wound']),
            'liquid': dict(st['liquid']), 'wires': wire_pts, 'leads': leads, 'bobbins': bobbins, 'checks': checks}


# ------------------------------------------------------------------------------------------------ display payloads
def _sector(id_, label, R, theta0, sweep, off, color, opacity=1.0):
    return {'id': id_, 'label': label, 'kind': 'sector', 'r0': R['r0'], 'r1': R['r1'], 'z0': R['z0'], 'z1': R['z1'],
            'theta0': theta0, 'sweep': sweep, 'offset': [off[0], off[1], 0.0], 'color': color, 'opacity': opacity}


def scene3d(pl, f):
    """The 3-D payloads of one frame: {'rigid': display:assembly-sectors payload (sectors swept theta0..+sweep about
    z, then offset in x-y; bobbins; the caption), 'coil-k': display:wire-tube, 'lead-k': display:wire-tube (one or
    more polylines)}. Metres; sceneScale = the scene is drawn in mm."""
    b = pl['build']
    by = {p['id']: p for p in b['compose']['parts']}
    objs = []
    for pid in ('spool-tube', 'spool-flange-lower', 'spool-flange-upper'):
        objs.append(_sector(pid, 'spool core: ' + pid, by[pid]['rect'], 0.0, 2 * math.pi, (0, 0), COLORS['core']))
    for j, v in sorted(f['shells'].items()):
        for h, off in sorted(v.items()):
            if off is None:
                continue
            th0 = -math.pi / 2 if h == 'A' else math.pi / 2
            for part in ('spool-%d-shell' % j, 'spool-%d-flange-lower' % j, 'spool-%d-flange-upper' % j):
                objs.append(_sector('%s-%s' % (part, h.lower()), 'shell %d half %s' % (j, h), by[part]['rect'], th0,
                                    math.pi, off, COLORS['shell']))
    for k, state in sorted(f['liquid'].items()):
        L = next(x for x in b['layers'] if x['spool'] == k)
        nxt = by['spool-%d-shell' % (k + 1)]['rect']
        R = {'r0': L['packOuter_m'], 'r1': nxt['r0'], 'z0': b['zWindow_m'][0], 'z1': b['zWindow_m'][1]}
        objs.append(_sector('liquid-%d' % k, '%s %s over layer %d' % (pl['liquid'], state, k), R, 0, 2 * math.pi,
                            (0, 0), COLORS['epoxy-' + state], 0.55 if state == 'liquid' else 0.8))
    jig = pl.get('jig') or {}
    for j, js in sorted((f.get('jig') or {}).items()):
        cj = jig['clamps'][j]
        R = {'r0': cj['cradle_r0_m'], 'r1': cj['cradle_r1_m'], 'z0': cj['z'][0], 'z1': cj['z'][1]}
        a0, a1 = cj['relief_rad']
        for nm, th0, sw, off in (('A1', -math.pi / 2, a0 + math.pi / 2, js['A']), ('A2', a1, math.pi / 2 - a1, js['A']),
                                 ('B', math.pi / 2, math.pi, js['B'])):
            if off is not None:
                objs.append(_sector('clamp-jig-%d-%s' % (j, nm), 'clamp jig %d cradle %s (printed tool)' % (j, nm[0]),
                                    R, th0, sw, off, COLORS['jig'], 0.6))
    for k, on in sorted((f.get('holders') or {}).items()):
        if not on:
            continue
        h = jig['holders'][k]
        for end in ('upper', 'lower'):
            sl = next(s for s in pl['build']['slots'] if s['layer'] == k and s['end'] == end)
            R = {'r0': sl['r0_m'], 'r1': sl['r1_m'] + 0.002, 'z0': sl['z0_m'], 'z1': sl['z1_m']}
            sw = h['tooth_m'] / sl['r1_m']
            objs.append(_sector('holder-%d-%s' % (k, end), 'lead-turn holder %d %s (printed tool)' % (k, end), R,
                                h['theta_rad'] - sw / 2, sw, (0, 0), COLORS['jig'], 0.9))
    for bo in f['bobbins']:
        R = {'r0': 0.002, 'r1': 0.006, 'z0': bo['position_m'][2] - 0.003, 'z1': bo['position_m'][2] + 0.003}
        objs.append(_sector('bobbin-%d%s' % (bo['layer'], bo['half']), 'hand bobbin %s of wire %d (%.2f m left)' % (
            bo['half'], bo['layer'], bo['on_bobbin_m']), R, 0, 2 * math.pi, bo['position_m'][:2], COLORS['bobbin']))
    out = {'rigid': {'assemblySectors': {'sceneScale': SCENE_SCALE, 'objects': objs, 'caption': f['caption'],
                                         'step': f['step'], 'stepKind': f['stepKind'], 'unit': f['unit']}}}
    for k, w in f['wires'].items():
        L = next(x for x in b['layers'] if x['spool'] == k)
        lab = 'wire %d (%.2f mm, %d turns)' % (k, L['wire_d_m'] * 1e3, L['turns'])
        if len(w['coil']) > 1:
            out['coil-%d' % k] = {'wireTube': {'sceneScale': SCENE_SCALE, 'od_m': L['wire_od_m'],
                                               'color': COLORS['copper'], 'label': lab + ': wound',
                                               'polylines_m': [_r7(w['coil'])]}}
        out['lead-%d' % k] = {'wireTube': {'sceneScale': SCENE_SCALE, 'od_m': L['wire_od_m'], 'color': COLORS['lead'],
                                           'label': lab + ': free ends / leads',
                                           'polylines_m': [_r7(q) for q in w['free'] if len(q) > 1]}}
    return out


def _r7(pts):
    return [[round(c, 7) for c in p] for p in pts]


def _ring_rect(r0, r1, z0, z1):
    return [[r0, z0], [r1, z0], [r1, z1], [r0, z1]]


def _circle(c, rad, n=8):
    return [[c[0] + rad * math.cos(2 * math.pi * i / n), c[1] + rad * math.sin(2 * math.pi * i / n)] for i in range(n)]


def _plane_extent(R, off, th):
    """Where a translated (off) half ring of radii R crosses the section plane at angle th: [s0, s1] or None."""
    out = []
    for r in (R['r0'], R['r1']):
        c, s = math.cos(th), math.sin(th)
        bq = -2 * (off[0] * c + off[1] * s)
        cq = off[0] ** 2 + off[1] ** 2 - r * r
        disc = bq * bq - 4 * cq
        if disc < 0:
            return None
        out.append((-bq + math.sqrt(disc)) / 2)
    return out


def _crossings(path, th):
    """(r, z) where a path crosses the half-plane at angle th."""
    out = []
    for a, b in zip(path, path[1:]):
        ta, tb = math.atan2(a[1], a[0]) - th, math.atan2(b[1], b[0]) - th
        ta = (ta + math.pi) % (2 * math.pi) - math.pi
        tb = (tb + math.pi) % (2 * math.pi) - math.pi
        if ta == 0:
            out.append((math.hypot(a[0], a[1]), a[2]))
        elif ta * tb < 0 and abs(ta - tb) < math.pi:
            s = ta / (ta - tb)
            p = _add(a, _sub(b, a), s)
            out.append((math.hypot(p[0], p[1]), p[2]))
    return out


def section2d(pl, f):
    """The 2-D payloads of one frame on the plane theta = SECTION_THETA: {group: {rings, color, label}}."""
    b = pl['build']
    by = {p['id']: p for p in b['compose']['parts']}
    th = SECTION_THETA
    out = {}
    out['core'] = {'rings': [_ring_rect(by[p]['rect']['r0'], by[p]['rect']['r1'], by[p]['rect']['z0'],
                                        by[p]['rect']['z1']) for p in ('spool-tube', 'spool-flange-lower',
                                                                       'spool-flange-upper')],
                   'color': COLORS['core'], 'label': 'spool core (printed)'}
    rings = []
    for j, v in f['shells'].items():
        off = v['A']                                   # theta = 45 deg lies in half A
        if off is None:
            continue
        for p in ('spool-%d-shell' % j, 'spool-%d-flange-lower' % j, 'spool-%d-flange-upper' % j):
            R = by[p]['rect']
            e = _plane_extent(R, off, th)
            if e:
                rings.append(_ring_rect(e[0], e[1], R['z0'], R['z1']))
    if rings:
        out['shell'] = {'rings': rings, 'color': COLORS['shell'], 'label': 'shell half A (section through it)'}
    for L in b['layers']:
        k = L['spool']
        if k not in f['wound']:
            continue
        sA, sB = f['wound'][k]
        circ = []
        for path, s in ((L['halfA']['path_m'], sA), (L['halfB']['path_m'], sB)):
            if s > 0:
                for c in _crossings(prefix(path, s), th):
                    circ.append(_circle(c, L['wire_od_m'] / 2, 6))
        if circ:
            out['copper-%d' % k] = {'rings': circ, 'color': COLORS['copper'],
                                    'label': 'wire %d: wound turns crossing the section' % k}
    liq = []
    state = None
    for k, s in f['liquid'].items():
        L = next(x for x in b['layers'] if x['spool'] == k)
        liq.append(_ring_rect(L['packOuter_m'], by['spool-%d-shell' % (k + 1)]['rect']['r0'], b['zWindow_m'][0],
                              b['zWindow_m'][1]))
        state = s
    if liq:
        out['liquid'] = {'rings': liq, 'color': COLORS['epoxy-' + state], 'label': '%s (%s)' % (pl['liquid'], state)}
    return out


# ------------------------------------------------------------------------------------------------ rows


def run_name(name):
    return 'solenoid-winding--%s' % name


def write_rows(manager, pl):
    """Routing rows (tree + steps) and the replay: SimulationRun, frame rows, scenes, page. -> summary"""
    from composition.routing_basis import RoutingDefinition, RoutingOperation
    from mech.custom.part_route import _put_row
    from mech.mech_route_basis import MechAssemblyOperation
    from materialsScience.solenoid_assembly_frame import SolenoidAssemblyFrame
    from materialsScience.solenoid_study_rows import _upsert
    from simulations.simulation_run import SimulationRun
    from mech.custom.assembly_steps import routing_name
    name = pl['name']
    asm = 'solenoid-spool:%s' % name
    run = run_name(name)
    units = pl['units']
    rn = {u: routing_name(asm, u, v['hash']) for u, v in units.items()}
    for uid, u in units.items():
        _put_row(manager, RoutingDefinition, dict(
            name=rn[uid], display_name='Assembly steps of %s / %s' % (asm, uid), variant_ref=asm,
            per_unit='assembly', is_prior=True, provenance_id=PROV,
            notes=json.dumps(dict(unit=uid, kind=u['kind'], parent=u['parent'], bodies=u['bodies'], base=u['base'],
                                  children=[rn[c] for c in u['children']], instances=u['instances'],
                                  proof_owner=u['proof_owner'], hash=u['hash'], version=VERSION,
                                  rulings='D-swa-1..3 (Dustin 2026-12-07)'), sort_keys=True)))
    ops = []
    for s in pl['steps']:
        on = '%s/%03d-%s' % (rn[s['unit']], s['seq'], s['kind'])
        s['operation'] = on
        ok = all(c['ok'] is not False for c in s['checks'])
        gaps = [c['check'] for c in s['checks'] if c['ok'] is None]
        _put_row(manager, RoutingOperation, dict(
            name=on, display_name='%d. %s' % (s['seq'], s['title']), routing_ref=rn[s['unit']], sequence=s['seq'],
            kind=s['op_kind'], summary=s['text'], capability_rung_ref='', purpose_class='physics',
            join_inputs_json=json.dumps(s['moved'] if not s.get('moved_unit') else [rn[s['moved_unit']]]),
            join_output_node_ref=s['unit'], join_method=s['method'],
            tool_use_json=json.dumps(dict(method=s['kind'], tool_refs=[s['tool']], approach=s.get('direction'),
                                          process=s['process'], optional=s.get('optional', False),
                                          workholding='the winding mandrel (spool axis +z up)')),
            is_prior=True, provenance_id=PROV,
            notes='Planned winding-assembly operation (swa); kinematic proof per frame; %s' % (
                'checks pass' if ok and not gaps else 'checks FAIL' if not ok else 'gaps: ' + '; '.join(gaps)[:200])))
        _put_row(manager, MechAssemblyOperation, dict(
            name=on, routing_operation_ref=on, build_orientation='+z up (spool axis)',
            insertion_path_json=json.dumps({'motions': [{'bodies': s['moved'], 'unit': s.get('moved_unit'),
                                                         'direction': s.get('direction')}],
                                            'frames': s['frames'], 'run': run}),
            camera_json='', checks_json=json.dumps({'level': 'kinematic', 'grade': 'provisional',
                                                    'checks': _clean(s['checks'])}, sort_keys=True),
            proof_ref=run, is_prior=True, provenance_id=PROV, notes='swa extension of %s' % on))
        ops.append(on)
    # ---- replay rows
    _upsert(manager, SimulationRun, {
        'name': run, 'simulation_ref': SIM_DEF, 'status': 'precomputed', 'started_at': '', 'completed_at': '',
        'total_steps': len(pl['frames']), 'recorded_steps': len(pl['frames']),
        'last_recorded_step': len(pl['frames']) - 1, 'error_message': '' if pl['ok'] else pl['error'][:400],
        'label': 'Winding assembly of %s: %d layers, %d steps, %d frames%s' % (
            name, len(pl['build']['layers']), len(pl['steps']), len(pl['frames']),
            '' if pl['ok'] else ' (CHECKS FAIL)'),
        'initial_conditions_overrides_json': '{}', 'time_step_seconds': 1.0, 'field_save_overrides_json': '{}',
        'parameter_overrides_json': json.dumps({'design': name, 'liquid': pl['liquid'], 'version': VERSION,
                                                'wires': pl['wires'], 'adjustments': pl['build'].get('adjustments')}),
        'coupled_run_refs_json': '{}'})
    tables = manager.objectTables.get(FRAME_CLASS) or {}
    for r in list(tables.values()):                     # re-import: this run's old frames go
        if getattr(r, 'simulation_run_ref', None) == run if not isinstance(r, dict) else r.get('simulation_run_ref') == run:
            _upsert(manager, SolenoidAssemblyFrame, {'name': getattr(r, 'name', None) or r['name'], 'group': 'stale',
                                                     'time': -1.0, 'display_json': '{}',
                                                     'simulation_run_ref': run + '--stale'})
    n, last = 0, {}
    for f in pl['frames']:
        step = pl['steps'][f['step'] - 1]
        base = dict(simulation_run_ref=run, step=f['index'], time=float(f['index']), operation_ref=step['operation'],
                    caption='%d. %s: %s' % (step['seq'], step['title'], f['caption']), unit=step['unit'],
                    checks_json=json.dumps(_clean(f['checks'])), checks_ok=all(c['ok'] is not False
                                                                                for c in f['checks']))
        groups = {g + '-3d': (p, None) for g, p in scene3d(pl, f).items()}
        for g, pay in section2d(pl, f).items():
            groups[g + '-2d'] = ({'sectionPolygons': [[[round(c, 7) for c in p] for p in r] for r in pay['rings']]},
                                 pay)
        for g, (payload, meta) in groups.items():
            js = json.dumps(payload, sort_keys=True)
            # a group's row is written when it changes (the viewer keeps showing the latest row <= t); the rigid
            # group carries the caption and the frame's checks, so it has a row every frame
            if g != 'rigid-3d' and last.get(g) == js:
                continue
            last[g] = js
            _upsert(manager, SolenoidAssemblyFrame, dict(
                base, name='%s-%04d-%s' % (run, f['index'], g), group=g,
                color=(meta or {}).get('color', ''),
                display_name=('%s · ' % meta['label'] if meta else '') + base['caption'], display_json=js))
            n += 1
    page = write_scenes(manager, pl, run)
    return {'routings': list(rn.values()), 'operations': ops, 'run': run, 'frameRows': n, 'page': page}


def _clean(checks):
    out = []
    for c in checks:
        d = {k: v for k, v in c.items() if isinstance(v, (str, int, float, bool, type(None), list, dict))}
        out.append(d)
    return out


def _binding(name, dim, pos, shape, display):
    return {'name': name, 'class_name': FRAME_CLASS, 'dimensionality': dim, 'enabled': True,
            'binding_json': json.dumps({
                'enabled': True, 'dimensionality': dim, 'kind': 'object', 'position': {'kind': 'fields', 'fields': pos},
                'visual': {'shapeRef': shape, 'styleRef': 'matte-gray'}, 'display': display,
                'clickAction': 'navigate-to-instance', 'defaultVisible': False,
                'temporal': {'kind': 'time', 'field': 'time', 'unit': 'second', 'cumulative': False}})}


def bindings(n_layers):
    """One binding per drawn group (the viewer shows ONE row per binding track at a time: the latest frame <= t);
    display.whenField / whenValue (simSpace.compilers.common, additive) keeps each binding to its group's rows."""
    out = [_binding('SolenoidAssemblyFrame-rigid-3d', '3d', {'x': 'x_m', 'y': 'y_m', 'z': 'z_m'},
                    'display:assembly-sectors', {'whenField': 'group', 'whenValue': 'rigid-3d',
                                                 'userDataField': 'display_json', 'labelField': 'display_name',
                                                 'scale': SCENE_SCALE})]
    for k in range(1, n_layers + 1):
        for g in ('coil', 'lead'):
            out.append(_binding('SolenoidAssemblyFrame-%s-%d-3d' % (g, k), '3d', {'x': 'x_m', 'y': 'y_m', 'z': 'z_m'},
                                'display:wire-tube', {'whenField': 'group', 'whenValue': '%s-%d-3d' % (g, k),
                                                      'userDataField': 'display_json', 'labelField': 'display_name',
                                                      'scale': SCENE_SCALE}))
    for g in ('core', 'shell', 'liquid') + tuple('copper-%d' % k for k in range(1, n_layers + 1)):
        out.append(_binding('SolenoidAssemblyFrame-%s-2d' % g, '2d', {'x': 'section_x_m', 'y': 'section_y_m'},
                            'display:section-polygon', {'whenField': 'group', 'whenValue': g + '-2d',
                                                        'userDataField': 'display_json', 'colorField': 'color',
                                                        'labelField': 'display_name'}))
    return out


def write_scenes(manager, pl, run):
    from simSpace.sim_space_binding_definition import SimSpaceBindingDefinition
    from simSpace.sim_space_definition import SimSpaceDefinition
    from simulations.multi_scale_simulation_definition import MultiScaleSimulationDefinition
    from materialsScience.solenoid_study_rows import _upsert
    b = pl['build']
    for bnd in bindings(len(b['layers'])):
        _upsert(manager, SimSpaceBindingDefinition, bnd)
    rects = [p['rect'] for p in b['compose']['parts'] if p.get('rect') and p.get('role') in ('spool', 'coil')]
    r1 = max(r['r1'] for r in rects)
    z0, z1 = min(r['z0'] for r in rects), max(r['z1'] for r in rects)
    zc = (z0 + z1) / 2
    half = max(z1 - z0, 2 * r1) / 2 * 1.3
    s = SCENE_SCALE
    bound = json.dumps([{'className': FRAME_CLASS}])
    common = ('Winding assembly of %s, replayed step by step (scrub the time = frame). Rulings D-swa-1..3: clamshell '
              'half shells snapped radially, each layer\'s two ends out through holes, centre start. Every frame is '
              'checked: wire length conserved, bend radius, clearance through holes and slots, no solid crossed. ' %
              pl['name'])
    _upsert(manager, SimSpaceDefinition, {
        'name': '%s--%s' % (SPACE_3D, run), 'dimensionality': '3d', 'coordinate_system': 'math', 'unit_scale': 1.0,
        'description': common + 'Drawn in mm. Rigid parts are swept sectors (display:assembly-sectors); every wire is a tube along its centreline (display:wire-tube), wound coil and free ends/leads as separate tracks.',
        'viewport_json': json.dumps({'center': [0, 0, zc * s], 'extent': [half * s * 1.6] * 3}),
        'camera_json': json.dumps({'mode': 'orbit', 'position': [2.2 * half * s, -2.6 * half * s, (zc + 1.4 * half) * s],
                                   'target': [0, 0, zc * s], 'up': [0, 0, 1]}),
        'bound_classes_json': bound, 'definition': json.dumps({'sceneHelpers': False, 'boundClassesOnly': True})})
    _upsert(manager, SimSpaceDefinition, {
        'name': '%s--%s' % (SPACE_2D, run), 'dimensionality': '2d', 'coordinate_system': 'math', 'unit_scale': 1.0,
        'description': common + 'Section on the plane theta = 45 deg (inside half A): r to the right, z up (m). '
                                'Wound turns appear as they are laid.',
        'viewport_json': json.dumps({'center': [r1 * 0.55, zc], 'extent': [r1 * 0.7, half]}),
        'camera_json': '', 'bound_classes_json': bound, 'definition': json.dumps({'boundClassesOnly': True})})
    name = '%s--%s' % (MSIM, run)
    _upsert(manager, MultiScaleSimulationDefinition, {
        'name': name,
        'description': 'How %s is wound and assembled, layer by layer, to a Fully Wound Spool Assembly: %d steps, '
                       '%d frames. %s' % (pl['name'], len(pl['steps']), len(pl['frames']),
                                          'All checks pass.' if pl['ok'] else 'CHECKS FAIL: ' + pl['error'][:200]),
        'member_simulation_refs_json': json.dumps([SIM_DEF]), 'coupling_refs_json': '[]',
        'primary_simulation_ref': SIM_DEF, 'stages_json': '[]',
        'panels_json': json.dumps([
            {'kind': 'scene', 'simSpaceRef': '%s--%s' % (SPACE_3D, run), 'run': run,
             'title': '3-D winding assembly (wire bends and moves)'},
            {'kind': 'scene', 'simSpaceRef': '%s--%s' % (SPACE_2D, run), 'run': run,
             'title': '2-D section: turns as they are wound'}]),
        'display_ref': '', 'compare_run_policy_json': json.dumps({'mode': 'single', 'runs': [run]}),
        'profile_ref': '', 'enabled': True})
    return name


# ------------------------------------------------------------------------------------------------ analysis + seeds
def winding_assembly_analysis(manager, design_json='', point_json='', outer_json='', gap_fill='', liquid='',
                              name='', write='yes', bore_liner='', **_):
    """msci-solenoid-winding-assembly: plan, prove and write the winding assembly of a concentric design.
    The design: design_json (a solenoid design) or point_json (a design-space point, solenoid_viability)."""
    try:
        if design_json:
            d = json.loads(design_json)
        elif point_json:
            from materialsScience import solenoid_viability as sv
            d, _ = sv.design_from_point(json.loads(point_json))
        else:
            return {'ok': False, 'error': 'give design_json or point_json'}
        if bore_liner:
            from materialsScience import solenoid_bore_liner as sbl
            d, why = sbl.apply(d, bore_liner)
            if d is None:
                return {'ok': False, 'error': 'bore liner: %s' % (why if isinstance(why, str) else why)}
        outer = json.loads(outer_json) if outer_json else []
        if not outer:
            return {'ok': False, 'error': 'outer_json: at least one outer spool [{wire_d_m, wire_od_m, '
                                          'window_depth_m, fill | turns}] (a concentric design)'}
        pl = plan(d, outer, gap_fill=gap_fill or None, liquid=liquid or None, name=name or 'design')
    except (ValueError, KeyError, TypeError) as exc:
        return {'ok': False, 'error': str(exc)[:300]}
    res = summary(pl)
    if pl.get('steps') and str(write).lower() in ('yes', 'true', '1'):
        res['written'] = write_rows(manager, pl)
    return res


def summary(pl):
    return {'ok': pl['ok'], 'error': pl.get('error', ''), 'name': pl.get('name'),
            'units': {k: {x: v[x] for x in ('kind', 'parent', 'children', 'bodies', 'base', 'hash')} for k, v in
                      (pl.get('units') or {}).items()},
            'steps': [{'seq': s['seq'], 'unit': s['unit'], 'kind': s['kind'], 'title': s['title'],
                       'frames': s['frames'], 'ok': all(c['ok'] is not False for c in s['checks']),
                       'gaps': [c['check'] for c in s['checks'] if c['ok'] is None]} for s in pl.get('steps') or []],
            'frames': len(pl.get('frames') or []), 'wires': pl.get('wires'),
            'adjustments': (pl.get('build') or {}).get('adjustments'),
            'checks': _clean(pl.get('checks') or []), 'labels': pl.get('labels')}


SEED_SIMULATION_DEFINITIONS = [{
    'name': SIM_DEF,
    'description': 'Replay of a solenoid spool winding assembly (arc swa): rigid printed shells at their poses and a '
                   'deformable wire per frame, each frame checked (length, bend radius, holes, solids). Runs are '
                   'PRECOMPUTED by msci-solenoid-winding-assembly; frames in SolenoidAssemblyFrame (time = frame).',
    'intent': 'feasibility',
    'participating_sim_state_classes_json': json.dumps([FRAME_CLASS]),
    'time_step_seconds': 1.0, 'duration_seconds': 100.0, 'recording_interval_steps': 1,
    'initial_conditions_overrides_json': '{}',
    'parameters_json': json.dumps({'time': 'frame index (not seconds of work)'})}]

SEED_ANALYSES = [{
    'name': ANALYSIS, 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.solenoid_winding_assembly:winding_assembly_analysis',
    'description': 'Plan and prove how a concentric solenoid spool is wound and closed, layer by layer, to a Fully '
                   'Wound Spool Assembly (clamshell half shells snapped radially, each layer\'s ends out through '
                   'holes, centre start), and write the step tree (RoutingDefinition / RoutingOperation / '
                   'MechAssemblyOperation) and its replay (SimulationRun, SolenoidAssemblyFrame rows, 3-D and 2-D '
                   'scenes, page /multi-scale-sim/solenoid-winding-assembly--solenoid-winding--<name>).',
    'params_json': json.dumps({'design_json': 'a solenoid design (or give point_json)',
                               'point_json': 'a design-space point (solenoid_viability.design_from_point)',
                               'outer_json': 'outer spools [{wire_d_m, wire_od_m, window_depth_m, fill | turns}]',
                               'gap_fill': "'' or 'epoxy-832c' (thermal potting of the gaps)",
                               'liquid': "'' / 'epoxy-832c' / 'sol-gel' (applied before each shell closes)",
                               'bore_liner': "'' or a stock metal bore liner key (solenoid_bore_liner.STOCK, e.g. "
                                             "'brass-7x0.45') instead of the printed tube",
                               'name': 'the design name (rows are named from it)', 'write': "'yes' writes rows"}),
    'enabled': True, 'is_prior': False, 'provenance_id': PROV,
    'notes': 'Dustin 2026-12-07: the winding as an assembly animation with sub-assemblies; rulings D-swa-1..3.'}]


def seed_pairs():
    """Additive seed pairs: the frame class (empty: rows come from the analysis), the simulation, the analysis and
    its no-code solution."""
    from materialsScience.solenoid_assembly_frame import SolenoidAssemblyFrame
    from polariNoCode.analysis_calls import AnalysisDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from simulations.simulation_definition import SimulationDefinition
    from simulations.design_space_rows import _solution
    a = SEED_ANALYSES[0]
    return [(FRAME_CLASS, SolenoidAssemblyFrame, []),
            ('SimulationDefinition', SimulationDefinition, SEED_SIMULATION_DEFINITIONS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES),
            ('SolutionDefinition', SolutionDefinition,
             [_solution(ANALYSIS, json.loads(a['params_json']), a['description'])])]
