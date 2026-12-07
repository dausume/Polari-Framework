"""
@module mech.custom.lattice_print_rules

pfp-1 (PRINTED_FURNITURE_PROOF_PLAN §3.2-3.3, EMBEDDED_PLAN_SET_REVIEW_R1 §4): printed-lattice process rules. For one
lattice profile (MechExtrusionProfile + its MechExtrusionSystem row) and one ManufacturingCapability, check the
profile's printable detail against the capability's ManufacturingLimit rows only (no machine knowledge here):

THICKNESS (every orientation). The thin features a lattice section holds, each from the system row:
  wall              wall_mm             outer wall and cell walls around every pocket and slot channel
                                        (the pocket keeps wall_mm from the face; the slot cavity grown by wall_mm
                                        is kept out of the pockets: extrusion_lattice.profile_tree)
  tie               tie_mm              diagonal ties / orthogonal webs (cells with x-ties or plus-webs)
  slot lip          slot_lip_mm         the lip over a t-slot / v-slot undercut; the skin over a covered slot
  slot floor web    pitch/2 - slot_depth - r_in      slot floor to the core cavity (cells with a channel side and a
                                        core that has a cavity: tapped-bore r_in = bore/2, screw-port
                                        r_in = end-tap d/2 + 0.25, hollow-tube r_in = core_radius - 1.2)
  core tube wall    r_core - r_in       the core tube where a pocket surrounds it (x-ties / plus-webs cells);
                                        r_core = extrusion_lattice.core_radius (a screw port grows it)
  Each must be >= wall_nozzle_multiple x scale:nozzle_diameter (the part_feasibility convention: default 2, the
  plan's "0.6 mm < 2 x 0.4 mm"; the multiple is a parameter with a basis, default 'knob') and >= scale:min_wall when
  the capability states one. A feature whose system value is missing (<= 0) is `not-evaluated`, naming it.

OVERHANG AND BRIDGE (per print orientation). Limit rows: scale:max_overhang_deg (degrees from vertical: 0 = a wall,
90 = a flat ceiling) and dimension:max_bridge_length (mm).
  standing (length vertical, printed-Z)   The beam is a prism along its axis: every layer is the same section, so no
        surface faces down except the first layer on the bed. Overhang 0 deg, no bridge, for ANY section; both
        checks pass for any limit and need no limit row (derived, exact).
  flat (lying on face N / E / S / W, printed-XY)   The section stands in the build plane, so its cavities are
        printed bottom-up. Every straight edge of the lattice grammar is a half-plane with normal (+-1, 0),
        (0, +-1) or (+-1, +-1)/sqrt 2, so lying on a face each straight surface is vertical (0 deg), at exactly
        45 deg (ties, slot flanks, V lead-ins) or horizontal (90 deg); curves are the bores, core tubes, screw-port
        lobes and the outer corner radii. What the slot does depends on where it faces:
          slot on the bed face      undercut ceiling = the slot floor, a flat span of the opening width w between
                                    the two 45 deg flanks -> a bridge of w (6 mm for p20-s6); flanks 45 deg
          slot on the top face      the underside of each lip is a flat ceiling (90 deg) held only at the undercut
                                    wall -> a cantilever of (undercut - opening) / 2 (3 mm for p20-s6)
          slot on a vertical face   the upper lip hangs from the wall above with air on both sides: its underside
                                    is an unsupported island; the undercut ceiling (undercut/2 .. depth + w/2 -
                                    undercut/2) is a short bridge; the upper flank faces down at 45 deg
          covered slot on top       the skin's underside spans the whole undercut -> a bridge of the undercut width
          a circular cavity d       the arc steeper than the limit theta spans d cos(theta) at its top and is held
                                    by the arc on both sides -> a bridge of d cos(theta) (2.97 mm for a 4.2 mm bore
                                    at 45 deg)
          pockets                   their 45 deg ties are at the limit; a horizontal pocket edge is a bridge
          outer corner radius r     on the bed edge the arc is steeper than theta for r (1 - sin theta) above the
                                    bed; this is the first-layer zone and is listed under bed_edge, not failed
        The same rules are applied to whatever the section holds by a layer scan of the actual geometry tree
        (extrusion_lattice.profile_tree built from the rows' values, sampled on a step_mm grid): a material cell is
        supported when the row below holds material within step x tan(theta) beside it; unsupported cells are
        grouped into connected regions; a region held by supported material at both lateral ends is a BRIDGE (its
        span = its lateral extent), at one end a CANTILEVER (an overhang steeper than theta), at neither an ISLAND.
        Spans carry the grid error (+- 2 x step_mm). theta >= 90 deg admits cantilevers (islands still fail).
  A missing limit row is a named gap (grade invalid, verdict undetermined, never a pass); an uncited one makes the
  answer provisional (coverage words, capability_coverage). Profile rows that do not hold a dimension the geometry
  needs -> `not-evaluated`, naming it.

PER-ORIENTATION SUMMARY (print-orientation slice). `orientations` holds, for standing and lying on each face,
overhang / bridge / thickness status, the result, and `failing`: each failing feature named (name_region: which
slot, where it faces on the bed, or a pocket ceiling) with its span, plus `not_evaluated` (the missing limit or
value). mech-part-feasibility reads it to choose a print orientation.

A SLOT THAT PRINTS LYING FLAT WITHIN 45 DEG: NOT EXPRESSIBLE BY THE GRAMMAR'S PARAMETERS (finding, no grammar change).
extrusion_lattice._slot_parts builds the undercut from fixed half-planes: depth lip..d, |s| <= W/2 and the 45 deg
floor flanks n + |s| <= d + w/2. The lip underside is always the flat plane n = lip, so lying flat the top slot's
lips are flat cantilevers of (W - w)/2 and each side slot's upper lip starts as an island. No value of the system row
slopes it: W = w (undercut = opening) removes the T-nut undercut and still leaves the side-slot channel ceiling as a
cantilever of the slot depth (6 mm on p20-s6, mech_lattice_rules_selftest). What would have to be added:
  1. a lip-underside half-plane at 45 deg, n - |s| >= lip - w/2 (a system value, e.g. slot_lip_underside_deg,
     0 = flat as today, 45 = sloped), so the undercut is the hexagon between it and the floor flanks;
  2. the same with the v-slot opening (its 45 deg lead-in, existing), so a side-facing upper lip is a 90 deg
     downward wedge rather than a flat island (its tip is a point start; the scan counts it below grid resolution,
     so a print test must confirm it);
  3. consequences to state on the row: the undercut is no longer W; its widest point is d + w - lip (10 mm on p20-s6
     instead of 12) at depth (d + lip) / 2, and a flat-shouldered T-nut would bear only on the lip edge, so the nut
     needs 45 deg shoulders and a width <= that widest point (no nut drawing in the tables: no source yet).
UPDATE 2026-11-28 (Dustin: "extend the profile rules to allow flat printable slots if they are feasible in the real
world"): item 1 is now the system value slot_lip_underside_deg (extrusion_lattice FLAT-PRINTABLE SLOT; system_values
carries it only when > 0). Result: top-face lips pass at 45 deg; side-face upper lips stay islands at ANY angle (the
lip's lowest point has air outside and the opening-to-undercut passage inside), so a profile prints lying flat only
with open slots on the bed and top faces: seeded presets 20x20-2-flat, 30-2-flat (custom/flat_slot,
mech_flat_slot_selftest, AI-Notes/evaluations/FLAT_PRINTABLE_SLOT_EVALUATION.md).
Also found: with smooth sides instead of slots, the x-tie pockets meet the wall in flat ceilings (14.9 mm on 2020,
23 mm on 3030 lying on S), so a flat-printable section needs its pockets checked too.

AnalysisCall entry point (seeded in mech_lattice_rules_seed as `mech-lattice-print-rules`):
  lattice_print_rules(manager, profile, capability, orientation='flat', down_face='S', material='',
                      wall_nozzle_multiple=2.0, wall_nozzle_multiple_basis='knob', step_mm=0.05)
Reads manager.objectTables only; writes nothing.
"""
import difflib
import json
import math

import numpy as np

from mech.custom.capability_coverage import _match, limit_view, parse_request, uncited_reasons
from mech.custom.library_rows import _all, _g

CAP, LIM = 'ManufacturingCapability', 'ManufacturingLimit'
PROFILE, SYSTEM = 'MechExtrusionProfile', 'MechExtrusionSystem'
FACES = ('N', 'E', 'S', 'W')
ORIENTATIONS = ('standing', 'flat')
#: scan rows are this many columns high, so the 45 deg limit is exactly ROW_COLUMNS columns per row
ROW_COLUMNS = 4
#: the system values the section geometry needs (all > 0 except the corner radius, which may be 0)
GEOMETRY_KEYS = ('pitch_mm', 'slot_opening_mm', 'slot_lip_mm', 'slot_depth_mm', 'slot_undercut_mm', 'bore_mm',
                 'wall_mm', 'tie_mm', 'core_radius_mm')
_EPS = 1e-9


def _loads(text, default):
    try:
        return json.loads(text or '') if isinstance(text, str) else (text or default)
    except ValueError:
        return default


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def system_values(row):
    """The SYSTEMS-shaped dict of a MechExtrusionSystem row, and the geometry keys it lacks (<= 0 or absent)."""
    from mech.custom.families.extrusion_lattice import SYSTEMS
    keys = list(next(iter(SYSTEMS.values())).keys())
    sysd = {k: _g(row, k) for k in keys}
    missing = [k for k in GEOMETRY_KEYS if not (_num(sysd.get(k)) or 0) > 0]
    if (_num(sysd.get('corner_radius_mm')) or 0) < 0 or sysd.get('corner_radius_mm') is None:
        missing.append('corner_radius_mm')
    if not str(sysd.get('end_tap') or '').startswith('M'):
        missing.append('end_tap')
    for k in GEOMETRY_KEYS + ('corner_radius_mm',):
        if _num(sysd.get(k)) is not None:
            sysd[k] = float(sysd[k])
    # flat-printable slot (extrusion_lattice FLAT-PRINTABLE SLOT): carried only when the row slopes its lips, so a
    # flat-lip row gives exactly the dict it gave before
    theta = _num(_g(row, 'slot_lip_underside_deg'))
    if theta is not None and theta > 0:
        sysd['slot_lip_underside_deg'] = theta
    return sysd, missing


# ---- thickness features (from the rows) -------------------------------------------------------------------------

def thin_features(spec, sysd):
    """[(feature, value_mm or None, formula, missing key or '')] for what this section holds."""
    from mech.custom.families import extrusion_lattice as el
    cells = spec.get('cells') or {}
    sides = spec.get('sides') or {}
    cores = spec.get('cores') or {}
    pocketed = [k for k, v in cells.items() if v in ('x-ties', 'plus-webs')]
    channel_sides = [k for k, v in sides.items() if el.SIDE_KINDS.get(v, {}).get('channel')]
    out = []

    def val(key):
        v = _num(sysd.get(key))
        return v if v is not None and v > 0 else None

    def add(feature, keys, fn, formula):
        miss = [k for k in keys if val(k) is None]
        if miss:
            out.append((feature, None, formula, ', '.join(miss)))
        else:
            out.append((feature, round(fn(), 4), formula, ''))
    if pocketed or channel_sides:
        add('wall', ('wall_mm',), lambda: val('wall_mm'), 'wall_mm')
    if pocketed:
        add('tie', ('tie_mm',), lambda: val('tie_mm'), 'tie_mm')
    if channel_sides:
        kinds = sorted({sides[k] for k in channel_sides})
        add('slot lip', ('slot_lip_mm',), lambda: val('slot_lip_mm'), 'slot_lip_mm (%s)' % ', '.join(kinds))
    end_d = None
    try:
        end_d = float(str(sysd.get('end_tap') or '').lstrip('M'))
    except ValueError:
        end_d = None

    def r_in(kind):
        if kind == 'tapped-bore':
            return ('bore_mm',), (lambda: val('bore_mm') / 2), 'bore_mm / 2'
        if kind == 'screw-port':
            return (), (lambda: 0.5 * end_d + 0.25), 'end_tap d / 2 + 0.25'
        if kind == 'hollow-tube':
            return ('core_radius_mm',), (lambda: val('core_radius_mm') - el.HOLLOW_WALL_MM), \
                'core_radius_mm - %g' % el.HOLLOW_WALL_MM
        return None
    seen = set()
    for key in sorted(cores):
        kind = cores[key]
        ri = r_in(kind)
        if ri is None or (kind == 'screw-port' and end_d is None):
            continue
        keys, rfn, rform = ri
        has_channel = any(s.rsplit(',', 1)[0] == key for s in channel_sides)
        if has_channel and ('web', kind) not in seen:
            seen.add(('web', kind))
            add('slot floor web (%s core)' % kind, ('pitch_mm', 'slot_depth_mm') + keys,
                lambda rfn=rfn: val('pitch_mm') / 2 - val('slot_depth_mm') - rfn(),
                'pitch_mm / 2 - slot_depth_mm - (%s)' % rform)
        if key in pocketed and ('tube', kind) not in seen:
            seen.add(('tube', kind))
            if kind == 'hollow-tube':
                add('core tube wall (hollow-tube)', ('core_radius_mm',), lambda: el.HOLLOW_WALL_MM,
                    'HOLLOW_WALL_MM (extrusion_lattice)')
            else:
                add('core tube wall (%s core)' % kind, ('core_radius_mm',) + keys,
                    lambda kind=kind, rfn=rfn: el.core_radius(sysd, kind) - rfn(),
                    'core radius - (%s)' % rform)
    return out


# ---- the layer scan (pure, from the geometry tree) --------------------------------------------------------------

def _grid(tree, bounds, up, step, row_mm):
    """Mask of the section sampled with rows `row_mm` high along `up` (row 0 on the bed) and columns `step` wide
    along the lateral axis (cell centres)."""
    from mech.custom.families import extrusion_lattice as el
    ux, uy = up
    vx, vy = uy, -ux                                       # lateral axis: up turned -90 deg
    x0, x1, y0, y1 = bounds
    corners = [(x0, y0), (x0, y1), (x1, y0), (x1, y1)]
    ts = [x * ux + y * uy for x, y in corners]
    ss = [x * vx + y * vy for x, y in corners]
    t = np.arange(min(ts) + row_mm / 2, max(ts), row_mm)
    s = np.arange(min(ss) + step / 2, max(ss), step)
    S, T = np.meshgrid(s, t)
    X, Y = S * vx + T * ux, S * vy + T * uy
    return el.evaluate(tree, X, Y), s, t, (vx, vy)


def reach_cells(theta_deg, step, row_mm):
    """Lateral cells one row may extend past the row below at the overhang limit, and the angle that represents
    (atan(reach x step / row_mm), never above the limit: the scan is conservative)."""
    theta = min(float(theta_deg), 89.0)
    reach = int(math.floor(row_mm * math.tan(math.radians(theta)) / step + 1e-9))
    return reach, math.degrees(math.atan2(reach * step, row_mm))


def layer_scan(mask, step, row_mm, theta_deg, corner_radius_mm=0.0):
    """Unsupported regions of a section printed bottom-up (row 0 on the bed). See the module doc. Returns
    (regions, below_grid): regions no wider than 2 columns and one row high are grid noise at a surface that is
    close to the limit (the stated +- 2-column error), counted, not judged."""
    reach, _eff = reach_cells(theta_deg, step, row_mm)
    rows, cols = mask.shape
    below = mask[:-1].copy()
    dil = below.copy()
    for k in range(1, reach + 1):
        dil[:, k:] |= below[:, :-k]
        dil[:, :-k] |= below[:, k:]
    unsup = np.zeros_like(mask)
    unsup[1:] = mask[1:] & ~dil
    supported = mask & ~unsup
    # connected regions of unsupported cells: same row 1 cell apart, adjacent rows up to reach + 1 cells apart (a
    # surface steeper than the limit advances more than `reach` cells per row, so its cells touch only that way)
    label = -np.ones(mask.shape, dtype=int)
    regions = []
    for r0, c0 in np.argwhere(unsup):
        if label[r0, c0] >= 0:
            continue
        idx = len(regions)
        stack, cells = [(r0, c0)], []
        label[r0, c0] = idx
        while stack:
            r, c = stack.pop()
            cells.append((r, c))
            for dr in (-1, 0, 1):
                w = 1 if dr == 0 else reach + 1
                for dc in range(-w, w + 1):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < rows and 0 <= cc < cols and unsup[rr, cc] and label[rr, cc] < 0:
                        label[rr, cc] = idx
                        stack.append((rr, cc))
        regions.append(cells)
    out, noise = [], 0
    edge_rows = int(math.ceil(corner_radius_mm / row_mm)) + 1 if corner_radius_mm > 0 else 0
    edge_cols = int(math.ceil(corner_radius_mm / step)) + 1 if corner_radius_mm > 0 else 0
    occ_cols = np.where(mask.any(axis=0))[0]
    cmin_all, cmax_all = (int(occ_cols.min()), int(occ_cols.max())) if len(occ_cols) else (0, 0)
    for cells in regions:
        rs = [r for r, _ in cells]
        cs = [c for _, c in cells]
        cmin, cmax = min(cs), max(cs)
        if cmax - cmin + 1 <= 2 and max(rs) == min(rs):
            noise += 1
            continue
        left = any(c == cmin and c - 1 >= 0 and supported[r, c - 1] for r, c in cells)
        right = any(c == cmax and c + 1 < cols and supported[r, c + 1] for r, c in cells)
        kind = 'bridge' if left and right else 'cantilever' if left or right else 'island'
        # span between the supports: the unsupported cells plus the reach held by each supported end
        held = {'bridge': 2, 'cantilever': 1, 'island': 0}[kind] * reach
        item = dict(kind=kind, span_mm=round((cmax - cmin + 1 + held) * step, 3),
                    height_mm=round((max(rs) - min(rs) + 1) * row_mm, 3), row_range=[min(rs), max(rs)],
                    col_range=[cmin, cmax], cells=len(cells))
        # the outer corner radius on the bed edge: first-layer zone (module doc)
        if edge_rows and kind != 'bridge' and max(rs) <= edge_rows and \
                (cmin - cmin_all <= edge_cols or cmax_all - cmax <= edge_cols):
            item['kind'] = 'bed-edge'
        out.append(item)
    return out, noise


def scan_orientation(tree, bounds, face, step, row_mm, theta_deg, corner_radius_mm):
    """(regions, grid-noise count) for the section lying on `face` (that face on the bed), each region with its
    centre in section coordinates."""
    from mech.custom.families.extrusion_lattice import OUT
    up = (-OUT[face][0], -OUT[face][1])
    mask, s, t, v = _grid(tree, bounds, up, step, row_mm)
    regions, noise = layer_scan(mask, step, row_mm, theta_deg, corner_radius_mm)
    for g in regions:
        sc = (s[g['col_range'][0]] + s[g['col_range'][1]]) / 2
        tc = (t[g['row_range'][0]] + t[g['row_range'][1]]) / 2
        g['centre_mm'] = [round(float(sc * v[0] + tc * up[0]), 2), round(float(sc * v[1] + tc * up[1]), 2)]
        g['height_above_bed_mm'] = round(float(t[g['row_range'][0]] - t[0] + row_mm / 2), 3)
        g['span_mm'], g['height_mm'] = float(g['span_mm']), float(g['height_mm'])
    return regions, noise


# ---- limits ------------------------------------------------------------------------------------------------------

class _Limits:
    def __init__(self, manager, capability, material):
        self.cap, self.material = capability, material
        self.rows = [limit_view(r) for r in _all(manager, LIM) if _g(r, 'capability_ref') == capability]
        self.used, self.missing = [], []

    def get(self, request, need=True):
        hit = _match(self.rows, parse_request(request, self.material))
        if hit is None or hit['value'] is None:
            if need:
                self.missing.append(dict(limit=request, message='%s holds no %s limit%s' % (
                    self.cap, request, '' if hit is None else ' value (basis undetermined)')))
            return None
        if hit not in self.used:
            self.used.append(hit)
        return hit


def _describe(g):
    return '%s %.2f mm wide, %.2f mm high at (%g, %g) mm' % (g['kind'], g['span_mm'], g['height_mm'],
                                                           g['centre_mm'][0], g['centre_mm'][1])


def _orientation_checks(lim, regions_by_face, orientation, face, need):
    """Overhang and bridge checks for one orientation. `need` False = do not book gaps (summary orientations)."""
    if orientation == 'standing':
        why = ('standing: the beam is a prism along its axis, every layer is the same section, so no surface faces '
               'down (overhang 0 deg) and nothing bridges; holds for any limit')
        return dict(overhang=dict(status='pass', max_overhang_deg=0.0, reason=why, needs_limit=False),
                    bridge=dict(status='pass', longest_bridge_mm=0.0, reason=why, needs_limit=False)), []
    regions = regions_by_face.get(face)
    ov = lim.get('scale:max_overhang_deg', need=need)
    br = lim.get('dimension:max_bridge_length', need=need)
    out, refusals = {}, []
    if ov is None:
        out['overhang'] = dict(status='not-evaluated', reason='%s states no scale:max_overhang_deg' % lim.cap)
        out['bridge'] = dict(status='not-evaluated', reason='the bridge regions depend on the overhang limit '
                                                            '(scale:max_overhang_deg missing)')
        return out, refusals
    if regions is None:
        return dict(overhang=dict(status='not-evaluated', reason='section geometry not evaluated'),
                    bridge=dict(status='not-evaluated', reason='section geometry not evaluated')), []
    theta = float(ov['value'])
    regs, noise = regions
    step = regions_by_face.get('_step', 0.05)
    reach, eff = reach_cells(theta, step, ROW_COLUMNS * step)
    grid = dict(column_mm=step, row_mm=ROW_COLUMNS * step, effective_limit_deg=round(eff, 3),
                span_error_mm='+- %g (row x tan(limit) + 2 columns)' % round(ROW_COLUMNS * step * math.tan(
                    math.radians(min(theta, 89.0))) + 2 * step, 3),
                below_grid_resolution=noise)
    bad = [g for g in regs if g['kind'] in ('cantilever', 'island') and not (g['kind'] == 'cantilever' and theta >= 90)]
    bed = [g for g in regs if g['kind'] == 'bed-edge']
    bridges = sorted((g for g in regs if g['kind'] == 'bridge'), key=lambda g: -g['span_mm'])
    out['overhang'] = dict(status='fail' if bad else 'pass', limit_deg=theta, violations=[_describe(g) for g in bad],
                           violation_regions=bad, bed_edge=[_describe(g) for g in bed],
                           reason=('%d region(s) steeper than %g deg with no support at one or both ends' % (len(bad), theta))
                           if bad else 'every downward surface is at most %g deg or is a bridge' % theta,
                           regions=[dict(kind=g['kind'], span_mm=g['span_mm'], height_mm=g['height_mm'],
                                         centre_mm=g['centre_mm'], height_above_bed_mm=g['height_above_bed_mm'])
                                    for g in regs], grid=grid)
    if bad:
        refusals.append('lying on %s: overhang steeper than %g deg on %s: %s' % (
            face, theta, lim.cap, '; '.join(_describe(g) for g in bad[:6]) + (' ...' if len(bad) > 6 else '')))
    longest = bridges[0]['span_mm'] if bridges else 0.0
    if br is None:
        out['bridge'] = dict(status='not-evaluated', longest_bridge_mm=longest, bridges=[_describe(g) for g in bridges],
                             reason='%s states no dimension:max_bridge_length' % lim.cap)
    else:
        limit = float(br['value'])
        over = [g for g in bridges if g['span_mm'] > limit + _EPS]
        out['bridge'] = dict(status='fail' if over else 'pass', limit_mm=limit, longest_bridge_mm=longest,
                             bridges=[_describe(g) for g in bridges], over=[_describe(g) for g in over],
                             over_regions=over)
        if over:
            refusals.append('lying on %s: bridge %.2f mm > dimension:max_bridge_length %g mm on %s' % (
                face, over[0]['span_mm'], limit, lim.cap))
    return out, refusals


def name_region(spec, sysd, g, down_face):
    """Which feature of the section an unsupported region belongs to, in words (pure; the print-orientation report).
    The region's centre is matched to the nearest exposed side that holds a slot channel (its face midpoint); it
    belongs to that slot when it lies inside the slot zone (depth from the face <= slot_depth + wall, offset along the
    face <= undercut / 2 + wall, + 0.5 mm grid allowance), and that side is named by where it faces when the section
    lies on `down_face`: the bed face, the top face or a side face. Otherwise it is a pocket / cavity of the cell it
    lies in. '' when nothing can be named."""
    from mech.custom.families import extrusion_lattice as el
    sides = (spec or {}).get('sides') or {}
    p = _num(sysd.get('pitch_mm')) or 0.0
    nx, ny = int((spec or {}).get('nx') or 1), int((spec or {}).get('ny') or 1)
    x0, y0 = -nx * p / 2, -ny * p / 2
    best = None
    for key, kind in sides.items():
        if not el.SIDE_KINDS.get(kind, {}).get('channel'):
            continue
        i, j, f = key.split(',')
        ox, oy = el.OUT[f]
        mx, my = x0 + (int(i) + 0.5) * p + ox * p / 2, y0 + (int(j) + 0.5) * p + oy * p / 2
        d = (mx - g['centre_mm'][0]) ** 2 + (my - g['centre_mm'][1]) ** 2
        if best is None or d < best[0]:
            best = (d, key, kind, f, mx, my)
    gx, gy = g['centre_mm']
    if best is not None:
        _d, key, kind, f, mx, my = best
        ox, oy = el.OUT[f]
        depth = -((gx - mx) * ox + (gy - my) * oy)
        offset = abs((gx - mx) * -oy + (gy - my) * ox)
        zone = ((_num(sysd.get('slot_depth_mm')) or 0) + (_num(sysd.get('wall_mm')) or 0) + 0.5,
                (_num(sysd.get('slot_undercut_mm')) or 0) / 2 + (_num(sysd.get('wall_mm')) or 0) + 0.5)
        if not (-0.5 <= depth <= zone[0] and offset <= zone[1]):
            best = None
    if best is None:
        if p <= 0:
            return ''
        i, j = int((gx - x0) // p), int((gy - y0) // p)
        return '%s ceiling of a pocket / cavity in cell %d,%d at (%g, %g) mm (lying on %s)' % (
            g['kind'], i, j, gx, gy, down_face)
    _d, key, kind, f, _mx, _my = best
    role = 'on the bed face' if f == down_face else 'on the top face' if f == el.OPPOSITE[down_face] else \
        'on a side face'
    part = {'bridge': 'undercut ceiling / skin bridge', 'cantilever': 'lip underside (flat ceiling held at one end)',
            'island': 'upper lip underside (unsupported island)'}.get(g['kind'], g['kind'])
    return '%s of the %s at side %s (%s, lying on %s)' % (part, kind, key, role, down_face)


# ---- the analysis ------------------------------------------------------------------------------------------------

def lattice_print_rules(manager, profile='', capability='', orientation='flat', down_face='S', material='',
                        wall_nozzle_multiple=2.0, wall_nozzle_multiple_basis='knob', step_mm=0.05, **_):
    """mech-lattice-print-rules: can this capability print this lattice profile's detail, in this orientation."""
    from mech.custom.families import extrusion_lattice as el
    profile, capability, material = (str(x or '').strip() for x in (profile, capability, material))
    orientation = str(orientation or 'flat').strip()
    down_face = (str(down_face or 'S').strip() or 'S').upper()
    caps = {_g(c, 'name'): c for c in _all(manager, CAP)}
    if not caps:
        return dict(ok=False, status='refused', knob='ManufacturingCapability rows',
                    error='No ManufacturingCapability rows are loaded, so no tool can be judged. mech seeds none: '
                          'load a module that seeds capabilities (e.g. voron, shopprofiles) or add rows.')
    if capability not in caps:
        return dict(ok=False, status=404, error='Unknown ManufacturingCapability %r.' % capability,
                    suggestion=dict(knob='capability',
                                    evidence=difflib.get_close_matches(capability, list(caps), n=3, cutoff=0.3)))
    prow = next((r for r in _all(manager, PROFILE) if _g(r, 'name') == profile), None)
    if prow is None:
        names = [_g(r, 'name') for r in _all(manager, PROFILE)]
        return dict(ok=False, status=404, error='no MechExtrusionProfile named %r' % profile,
                    suggestion=dict(knob='profile', evidence=difflib.get_close_matches(profile, names, n=5, cutoff=0.3)))
    if orientation not in ORIENTATIONS or down_face not in FACES:
        return dict(ok=False, status=400, error='orientation must be standing | flat and down_face N | E | S | W',
                    suggestion=dict(knob='orientation / down_face'))
    try:
        k = float(wall_nozzle_multiple) if wall_nozzle_multiple not in (None, '') else 2.0
    except (TypeError, ValueError):
        k = 2.0
    k_basis = str(wall_nozzle_multiple_basis or 'knob')
    step = float(step_mm or 0.05)

    lim = _Limits(manager, capability, material)
    checks, refusals, not_evaluated = {}, [], []
    spec = _loads(_g(prow, 'spec_json'), {})
    sys_name = _g(prow, 'system_ref') or spec.get('system', '')
    srow = next((r for r in _all(manager, SYSTEM) if _g(r, 'name') == sys_name), None)
    sysd, sys_missing = (system_values(srow) if srow is not None else ({}, ['MechExtrusionSystem row %r' % sys_name]))
    profile_ok = bool(spec.get('cells')) and _g(prow, 'status') != 'refused'
    if not profile_ok:
        not_evaluated.append('profile %s: %s' % (profile, 'status refused (%s)' % _g(prow, 'problems_json')
                                                 if _g(prow, 'status') == 'refused' else 'spec_json holds no cells'))

    # -- thickness
    nz = lim.get('scale:nozzle_diameter')
    mw = lim.get('scale:min_wall', need=False)
    feats = thin_features(el.complete(spec), sysd) if profile_ok and srow is not None else []
    if srow is None or not profile_ok:
        checks['thickness'] = dict(status='not-evaluated', reason='; '.join(not_evaluated + (
            ['missing: ' + ', '.join(sys_missing)] if srow is None else [])))
    elif nz is None:
        checks['thickness'] = dict(status='not-evaluated', reason='%s states no scale:nozzle_diameter' % capability,
                                   features=[dict(feature=f, value_mm=v, formula=fm) for f, v, fm, _m in feats])
    else:
        need = k * float(nz['value'])
        rule = '%g x nozzle %g mm = %g mm' % (k, float(nz['value']), need)
        if mw is not None and float(mw['value']) > need:
            need, rule = float(mw['value']), 'scale:min_wall %g mm' % float(mw['value'])
        rows_ = []
        for f, v, fm, miss in feats:
            if v is None:
                rows_.append(dict(feature=f, status='not-evaluated', formula=fm, missing=miss))
                not_evaluated.append('thickness %s: the system row %s holds no %s' % (f, sys_name, miss))
                continue
            ok = v + _EPS >= need
            rows_.append(dict(feature=f, value_mm=v, formula=fm, required_mm=round(need, 4), status='pass' if ok else 'fail'))
            if not ok:
                refusals.append('%s %g mm < %s on %s (profile %s, system %s)' % (f, v, rule, capability, profile, sys_name))
        st = 'fail' if any(r['status'] == 'fail' for r in rows_) else \
            'not-evaluated' if any(r['status'] == 'not-evaluated' for r in rows_) or not rows_ else 'pass'
        thinnest = min((r for r in rows_ if 'value_mm' in r), key=lambda r: r['value_mm'], default=None)
        checks['thickness'] = dict(status=st, required_mm=round(need, 4), rule=rule, features=rows_,
                                   thinnest=thinnest and '%s %g mm' % (thinnest['feature'], thinnest['value_mm']),
                                   multiple=dict(value=k, basis=k_basis))

    # -- overhang and bridge: scan every flat face once at the stated limit
    geom_missing = [m for m in sys_missing]
    regions_by_face = {}
    ov_row = lim.get('scale:max_overhang_deg', need=False)
    lim.used = [u for u in lim.used if not (u['group'] == 'scale' and u['key'] == 'max_overhang_deg')]
    if profile_ok and srow is not None and not geom_missing and ov_row is not None:
        tree, _features, bounds = el.profile_tree(el.complete(spec), system=sysd)
        span = max(bounds[1] - bounds[0], bounds[3] - bounds[2])
        step = max(step, span / 1200.0)                    # bounded grid on large sections (stated in the output)
        regions_by_face['_step'] = step
        for f in FACES:
            regions_by_face[f] = scan_orientation(tree, bounds, f, step, ROW_COLUMNS * step, float(ov_row['value']),
                                                  float(sysd.get('corner_radius_mm') or 0.0))
    elif geom_missing and profile_ok:
        not_evaluated.append('overhang / bridge: the system row lacks %s' % ', '.join(geom_missing))

    def face_checks(orient, face, need):
        if orient == 'flat' and (not profile_ok or srow is None or geom_missing):
            missing = ', '.join(geom_missing) or 'a valid profile'
            return dict(overhang=dict(status='not-evaluated', reason='section geometry needs %s' % missing),
                        bridge=dict(status='not-evaluated', reason='section geometry needs %s' % missing)), []
        return _orientation_checks(lim, regions_by_face, orient, face, need)

    stated, stated_refusals = face_checks(orientation, down_face, True)
    checks.update(stated)
    refusals += stated_refusals
    summary = {}
    booked = (list(lim.used), list(lim.missing))          # the summary of other orientations does not grade
    for orient, face in [('standing', '')] + [('flat', f) for f in FACES]:
        c, r = face_checks(orient, face or 'S', False)
        statuses = [c['overhang']['status'], c['bridge']['status'], checks['thickness']['status']]
        failing = [dict(check='thickness', feature=t_['feature'], value_mm=t_['value_mm'],
                        required_mm=t_['required_mm'], words='%s %g mm < %g mm' % (t_['feature'], t_['value_mm'],
                                                                                t_['required_mm']))
                   for t_ in checks['thickness'].get('features') or [] if t_.get('status') == 'fail']
        for chk, regs_ in (('overhang', c['overhang'].get('violation_regions') or []),
                           ('bridge', c['bridge'].get('over_regions') or [])):
            for g_ in regs_:
                feat = name_region(el.complete(spec), sysd, g_, face or 'S') if profile_ok else ''
                failing.append(dict(check=chk, kind=g_['kind'], span_mm=g_['span_mm'], centre_mm=g_['centre_mm'],
                                    feature=feat, words='%s %.2f mm: %s' % (g_['kind'], g_['span_mm'], feat or
                                                                         _describe(g_))))
        not_eval = ['%s: %s' % (k_, c[k_].get('reason', '')) for k_ in ('overhang', 'bridge')
                    if c[k_]['status'] == 'not-evaluated']
        if checks['thickness']['status'] == 'not-evaluated':
            not_eval.append('thickness: %s' % checks['thickness'].get('reason', 'a feature value is missing'))
        summary['standing' if orient == 'standing' else 'flat-' + face] = dict(
            overhang=c['overhang']['status'], bridge=c['bridge']['status'],
            result='fail' if 'fail' in statuses else 'pass' if all(s == 'pass' for s in statuses) else 'not-evaluated',
            refusals=r, thickness=checks['thickness']['status'], failing=failing, not_evaluated=not_eval)
    lim.used, lim.missing = booked
    passing = [k_ for k_, v in summary.items() if v['result'] == 'pass']

    uncited = [dict(limit='%s:%s' % (l['group'], l['key']) + ('@' + l['material_scope'] if l['material_scope'] else ''),
                    name=l['name'], why='; '.join(uncited_reasons(l))) for l in lim.used if uncited_reasons(l)]
    gaps = [m['message'] for m in lim.missing]
    grade = 'invalid' if lim.missing else 'provisional' if uncited else 'valid'
    statuses = [c.get('status') for c in checks.values()]
    if 'fail' in statuses:
        verdict = 'refused'
    elif lim.missing or 'not-evaluated' in statuses:
        verdict = 'undetermined'
    else:
        verdict = 'printable'
    where = 'standing' if orientation == 'standing' else 'lying on %s' % down_face
    return dict(ok=True, profile=profile, system=sys_name, capability=capability, material=material,
                orientation=orientation, down_face=down_face if orientation == 'flat' else '',
                material_condition='printed-Z' if orientation == 'standing' else 'printed-XY',
                verdict=verdict, grade=grade, checks=checks, refusals=refusals, gaps=gaps, uncited=uncited,
                not_evaluated=not_evaluated, orientations=summary, passing_orientations=passing,
                grid_step_mm=round(step, 4), multiple=dict(value=k, basis=k_basis),
                summary='%s %s: %s' % (profile, where, '; '.join(refusals) or verdict))
