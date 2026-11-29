"""Configurable T-slot extrusion profiles as an N x M lattice of cells (Polari's own grammar).

A profile is built from one SYSTEM (a series: pitch, slot interface, wall and tie thickness, core and bore) and a
grid of cells. Every element of the grid is configured on its own, and each choice is a row the user picks:

  cell support     (inside one cell: what ties the core to the walls)
      x-ties       diagonal ties from the core to the four corners (the common open-profile layout)
      plus-webs    orthogonal webs from the core to the four faces
      solid        no pockets
      open         no material: the cell is a void (L / U shapes, or a hollow centre such as 120x120)
  side             (an exposed face of an occupied cell: outer faces and faces around an open cell)
      t-slot       open T-slot (opening, lip, undercut with 45 degree floor flanks)
      v-slot       as t-slot, with 45 degree lead-in on the opening
      covered-slot smooth outside, slot channel kept inside (a closed side that stays light)
      smooth       solid wall
  boundary         (between two occupied neighbours: the cross direction between their cores)
      wall         a wall of thickness t_w on the boundary; each cell keeps its own pockets
      hollow       no wall: the two facing pockets join into one cavity between the cores (needs x-ties both sides)
      solid        the boundary region is filled

Requirements are checked before any geometry is built (`check`), so a refused configuration says which element
breaks which rule.

FLAT-PRINTABLE SLOT (Dustin 2026-11-28: "you can extend the profile rules to allow flat printable slots if they are
feasible in the real world"; evidence: suite AI-Notes/evaluations/FLAT_PRINTABLE_SLOT_EVALUATION.md; helpers and the
matching T-nut: mech.custom.flat_slot). Optional system value slot_lip_underside_deg (deg from the face plane): absent
or 0 = the flat lip underside n = lip, exactly as before (no system before 2026-11-28 holds the key, so their trees,
identities, areas and drawings are byte-identical); > 0 adds one sloped plane per side to the undercut,
n >= lip + (|s| - w/2) tan(theta), so the cavity is the hexagon between those and the 45 deg floor flanks
(undercut_shape: widest 2 (w/2 + (d - lip)/(1 + tan theta)), 10 mm on p20-s6 and 15 on p30-s8 at 45 deg, instead
of the cited 12 / 16.5). Lying flat at a 45 deg limit: a top-face slot's lips become self-supporting roofs, a bed-face
slot is the floor bridge of width w as before, but a side-face slot's upper lip still starts in mid-air (an island,
at any angle: see flat_slot). Seeded: systems p20-s6-flat, p30-s8-flat and presets 20x20-2-flat, 30-2-flat (open
slots on N and S only), new designs.

Geometry is ONE tree of 2D primitives (half-planes, boxes, circles, CSG) prismatically extruded along +z. The same
tree is emitted as MathShapeDefinition rows (cm, like every family), plus Matrix equation rows when asked, and is
evaluated in numpy for section properties: area, centroid, second moments and mass per metre. Nothing is copied from
a vendor drawing beyond the slot interface values that each system row cites.
"""
import copy
import hashlib
import json
import math

import numpy as np

VERSION = 'extrusion-lattice-2'
FAMILY = 'tslot-extrusion-lattice'
R2 = math.sqrt(2.0)
SIDES = ('N', 'E', 'S', 'W')
OUT = {'N': (0, 1), 'E': (1, 0), 'S': (0, -1), 'W': (-1, 0)}
OPPOSITE = {'N': 'S', 'S': 'N', 'E': 'W', 'W': 'E'}

# ---------------------------------------------------------------------------------------------------------------
# Systems. Slot interface values cite EXTRUSION_FASTENER_TABLES.md (S-codes); the rest of each section (walls, ties,
# core) is Polari's own design and is marked so. 'assumed' marks values no source gave.
SYSTEMS = {
    'p20-s6': dict(label='20 mm pitch, slot 6', pitch_mm=20.0, slot_opening_mm=6.0, slot_lip_mm=2.0, slot_depth_mm=6.0,
                   slot_undercut_mm=12.0, bore_mm=4.2, end_tap='M5', wall_mm=1.5, tie_mm=1.5, core_radius_mm=3.6,
                   corner_radius_mm=1.0, source='slot: Misumi 5 series (S4); bore/tap: Misumi HFS5 (S4, S5); rest: Polari design'),
    'p30-s6': dict(label='30 mm pitch, slot 6', pitch_mm=30.0, slot_opening_mm=6.0, slot_lip_mm=2.0, slot_depth_mm=6.0,
                   slot_undercut_mm=12.0, bore_mm=6.8, end_tap='M8', wall_mm=2.0, tie_mm=2.0, core_radius_mm=5.0,
                   corner_radius_mm=1.5, source='slot: Misumi slot-6 data (S4), assumed equal for item Profile 6; '
                                                'bore/tap assumed (M8 at 30 pitch, S2, S5); rest: Polari design'),
    'p30-s8': dict(label='30 mm pitch, slot 8', pitch_mm=30.0, slot_opening_mm=8.0, slot_lip_mm=2.0, slot_depth_mm=9.0,
                   slot_undercut_mm=16.5, bore_mm=6.8, end_tap='M8', wall_mm=2.0, tie_mm=2.0, core_radius_mm=5.0,
                   corner_radius_mm=1.5, source='slot: Misumi 6 series (S3), Rexroth 30x30 (S2); tap M8 (S2, S5); rest: Polari design'),
    'p40-s8': dict(label='40 mm pitch, slot 8', pitch_mm=40.0, slot_opening_mm=8.0, slot_lip_mm=4.5, slot_depth_mm=12.25,
                   slot_undercut_mm=16.5, bore_mm=6.8, end_tap='M8', wall_mm=2.5, tie_mm=2.5, core_radius_mm=6.0,
                   corner_radius_mm=2.0, source='slot opening/lip/depth and core: item Profile 8 (S11, S12); undercut '
                                                'assumed 16.5 (not in S11); rest: Polari design'),
    'p40-s10': dict(label='40 mm pitch, slot 10', pitch_mm=40.0, slot_opening_mm=10.0, slot_lip_mm=5.5, slot_depth_mm=12.5,
                    slot_undercut_mm=20.0, bore_mm=10.2, end_tap='M12', wall_mm=2.5, tie_mm=2.5, core_radius_mm=7.5,
                    corner_radius_mm=2.0, source='slot: Misumi 8 series (S1), Rexroth 40x40 (S8); tap M12 (S5, S8); rest: Polari design'),
    'p45-s10': dict(label='45 mm pitch, slot 10', pitch_mm=45.0, slot_opening_mm=10.0, slot_lip_mm=5.5, slot_depth_mm=12.5,
                    slot_undercut_mm=20.0, bore_mm=10.2, end_tap='M12', wall_mm=2.5, tie_mm=2.5, core_radius_mm=7.5,
                    corner_radius_mm=2.0, source='slot: Misumi HFS8-4545 (S1), Rexroth 45x45 (S9); tap M12; rest: Polari design'),
    'p50-s10': dict(label='50 mm pitch, slot 10', pitch_mm=50.0, slot_opening_mm=10.0, slot_lip_mm=5.5, slot_depth_mm=12.5,
                    slot_undercut_mm=20.0, bore_mm=10.2, end_tap='M12', wall_mm=3.0, tie_mm=3.0, core_radius_mm=8.0,
                    corner_radius_mm=2.0, source='slot: Misumi HFS8-5050 (S1), Rexroth 50x50 (S8); tap M12; rest: Polari design'),
    # flat-printable slot (Dustin 2026-11-28, FLAT-PRINTABLE SLOT below): NEW designs, appended; nothing above changes.
    # Every value as p20-s6 / p30-s8 except the 45 deg lip underside (Polari design, not a source claim).
    'p20-s6-flat': dict(label='20 mm pitch, slot 6, flat-printable (45 deg lip underside; new design)', pitch_mm=20.0,
                        slot_opening_mm=6.0, slot_lip_mm=2.0, slot_depth_mm=6.0, slot_undercut_mm=12.0, bore_mm=4.2,
                        end_tap='M5', wall_mm=1.5, tie_mm=1.5, core_radius_mm=3.6, corner_radius_mm=1.0,
                        source='as p20-s6 (slot: Misumi 5 series (S4); bore/tap: Misumi HFS5 (S4, S5)); 45 deg lip '
                               'underside: Polari design 2026-11-28, new design (the cited undercut 12 is not reached: '
                               'widest point 10); rest: Polari design', slot_lip_underside_deg=45.0),
    'p30-s8-flat': dict(label='30 mm pitch, slot 8, flat-printable (45 deg lip underside; new design)', pitch_mm=30.0,
                        slot_opening_mm=8.0, slot_lip_mm=2.0, slot_depth_mm=9.0, slot_undercut_mm=16.5, bore_mm=6.8,
                        end_tap='M8', wall_mm=2.0, tie_mm=2.0, core_radius_mm=5.0, corner_radius_mm=1.5,
                        source='as p30-s8 (slot: Misumi 6 series (S3), Rexroth 30x30 (S2); tap M8 (S2, S5)); 45 deg '
                               'lip underside: Polari design 2026-11-28, new design (the cited undercut 16.5 is not '
                               'reached: widest point 15); rest: Polari design', slot_lip_underside_deg=45.0),
}

SIDE_KINDS = {
    't-slot': dict(label='Open T-slot', slotted=True, opening='straight', channel=True,
                   requires='System undercut plus two walls must fit in the pitch; the cell must be occupied.'),
    'v-slot': dict(label='Open V-slot', slotted=True, opening='v', channel=True,
                   requires='As t-slot, and the lip must be at least 1.5 mm to carry the 45 degree lead-in.'),
    'covered-slot': dict(label='Smooth skin over a channel', slotted=False, opening='none', channel=True,
                         requires='As t-slot (the channel is the same undercut); no opening, so no T-nut access.'),
    'smooth': dict(label='Smooth solid wall', slotted=False, opening='none', channel=False, requires='None.'),
}
CELL_SUPPORTS = {
    'x-ties': dict(label='Diagonal ties (X)', requires='None. Required on both sides of a hollow boundary.'),
    'plus-webs': dict(label='Orthogonal webs (+)', requires='Its boundaries must be wall or solid (webs cannot cross a hollow).'),
    'solid': dict(label='Solid cell', requires='Its boundaries must be wall or solid.'),
    'open': dict(label='Void cell', requires='The remaining cells must stay connected; at least one cell must be occupied.'),
}
BOUNDARY_KINDS = {
    'wall': dict(label='Wall between cores', requires='Both cells occupied.'),
    'hollow': dict(label='Joined cavity between cores', requires='Both cells occupied with x-ties.'),
    'solid': dict(label='Filled boundary', requires='Both cells occupied.'),
}

CORE_KINDS = {
    'tapped-bore': dict(label='Core tube, tap-drill bore', end_fastening='tapped thread',
                        requires='Core tube must leave at least 1 mm around the tap drill.'),
    'screw-port': dict(label='Core tube, lobed screw port', end_fastening='thread-forming screw',
                       requires='Lobed port (4 lobes) for a thread-forming screw of the system end-tap size; 1 mm wall to the tube.'),
    'hollow-tube': dict(label='Thin hollow tube', end_fastening='none',
                        requires='1.2 mm tube wall; its bore must be larger than the tap drill; no end fastening.'),
    'solid': dict(label='Solid core', end_fastening='drill and tap on site', requires='None.'),
    'none': dict(label='No core (ties cross in the middle)', end_fastening='none',
                 requires='Cell support must be x-ties or plus-webs (something must cross the middle) or solid.'),
}
JUNCTION_KINDS = {
    'open': dict(label='Open (cavities meet)', requires='None.'),
    'tube': dict(label='Junction tube with tap-drill bore',
                 requires='Must be tied in: an x-ties cell around it, or a wall/solid boundary meeting it.'),
    'solid-node': dict(label='Solid node', requires='As tube.'),
}
HOLLOW_WALL_MM = 1.2
MAX_CELLS = 8


def _screw_d(sysd):
    return float(sysd['end_tap'].lstrip('M'))


def lip_underside_deg(sysd):
    """The system's lip-underside angle from the face plane (FLAT-PRINTABLE SLOT): 0 = flat (every system before
    2026-11-28, which do not hold the key at all), > 0 = sloped. A missing, empty or non-numeric value is 0."""
    try:
        v = float((sysd or {}).get('slot_lip_underside_deg') or 0.0)
    except (TypeError, ValueError, AttributeError):
        return 0.0
    return v if math.isfinite(v) else 0.0


def undercut_shape(sysd):
    """The slot cavity's cross-section in the face frame (n = depth from the face, s = along the face), pure.
    Flat lips (theta 0): the undercut is W wide from n = lip down to where the 45 deg floor flanks n + |s| = d + w/2
    cut it. Sloped lips (theta > 0): the ceiling is n = lip + (|s| - w/2) tan theta, so the cavity is the hexagon
    between the two sloped ceilings and the two floor flanks, clipped at |s| <= W/2. Where a ceiling meets a flank,
    lip + (s - w/2) t = d + w/2 - s  ->  s* = w/2 + (d - lip) / (1 + t); the widest point is 2 min(s*, W/2).
    Returns the polygon (half, s >= 0, from the opening edge round to the floor centre) and the widest point."""
    w, lip, d, W = (float(sysd[k]) for k in ('slot_opening_mm', 'slot_lip_mm', 'slot_depth_mm', 'slot_undercut_mm'))
    theta = lip_underside_deg(sysd)
    t = math.tan(math.radians(theta))
    if theta <= 0:
        s_edge = W / 2
        n_edge = d + w / 2 - s_edge                     # where the flank meets the undercut side wall
        half = [(w / 2, lip), (W / 2, lip), (W / 2, max(lip, n_edge)), (w / 2, d), (0.0, d)]
        return dict(theta_deg=0.0, widest_mm=W, widest_depth_mm=[lip, max(lip, n_edge)], half_polygon=half,
                    area_mm2=None, words='flat lip underside at n = lip; undercut %g wide' % W)
    s_star = w / 2 + (d - lip) / (1 + t)
    if s_star <= W / 2:
        n_star = d + w / 2 - s_star
        half = [(w / 2, lip), (s_star, n_star), (w / 2, d), (0.0, d)]
        widest, at = 2 * s_star, [n_star, n_star]
    else:
        n1, n2 = lip + (W / 2 - w / 2) * t, d + w / 2 - W / 2
        half = [(w / 2, lip), (W / 2, n1), (W / 2, n2), (w / 2, d), (0.0, d)]
        widest, at = W, [n1, n2]
    pts = [(0.0, lip)] + half                           # closed half polygon from the opening centre line
    a = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        a += x0 * y1 - x1 * y0
    return dict(theta_deg=theta, widest_mm=round(widest, 6), widest_depth_mm=[round(v, 6) for v in at],
                half_polygon=[(round(x, 6), round(y, 6)) for x, y in half], area_mm2=round(abs(a), 6),
                words='lip underside sloped %g deg from the face: cavity widens from the %g mm opening at depth %g to '
                      '%.3f mm at depth %.3f, then narrows on the 45 deg floor flanks to %g at the floor (depth %g); '
                      'the cited undercut %g is %s' % (theta, w, lip, widest, at[0], w, d, W,
                                                     'not reached' if widest < W - 1e-9 else 'reached'))


def core_radius(sysd, kind):
    """Core tube outer radius: the system radius, grown for a screw port so the port keeps a 1 mm wall."""
    if kind == 'screw-port':
        return max(sysd['core_radius_mm'], 0.5 * _screw_d(sysd) + 0.25 + 1.0)
    return sysd['core_radius_mm']


def _j(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


# ---------------------------------------------------------------------------------------------------------------
# Specification

def default_spec(system='p30-s8', nx=1, ny=1, length_mm=1000.0, side='t-slot', support='x-ties', boundary=None):
    spec = dict(units='mm', system=system, nx=int(nx), ny=int(ny), length_mm=float(length_mm), cells={}, sides={},
                boundaries={})
    for i in range(spec['nx']):
        for j in range(spec['ny']):
            spec['cells']['%d,%d' % (i, j)] = support
    return complete(spec, side=side, boundary=boundary)


def cell_keys(spec):
    return ['%d,%d' % (i, j) for j in range(spec['ny']) for i in range(spec['nx'])]


def occupied(spec, i, j):
    return 0 <= i < spec['nx'] and 0 <= j < spec['ny'] and spec['cells'].get('%d,%d' % (i, j)) not in (None, 'open')


def exposed_faces(spec):
    """Faces of occupied cells whose neighbour is outside the grid or open: 'i,j,S' keys."""
    out = []
    for key in cell_keys(spec):
        i, j = map(int, key.split(','))
        if not occupied(spec, i, j):
            continue
        for s in SIDES:
            di, dj = OUT[s]
            if not occupied(spec, i + di, j + dj):
                out.append('%d,%d,%s' % (i, j, s))
    return out


def internal_boundaries(spec):
    """Boundaries between two occupied neighbours: 'i,j,E' (to i+1) and 'i,j,N' (to j+1)."""
    out = []
    for key in cell_keys(spec):
        i, j = map(int, key.split(','))
        if not occupied(spec, i, j):
            continue
        for s in ('E', 'N'):
            di, dj = OUT[s]
            if occupied(spec, i + di, j + dj):
                out.append('%d,%d,%s' % (i, j, s))
    return out


def complete(spec, side='t-slot', boundary=None):
    """Fill every exposed face and internal boundary that has no kind yet; drop entries that no longer exist."""
    spec = copy.deepcopy(spec)
    for key in cell_keys(spec):
        spec['cells'].setdefault(key, 'x-ties')
    spec['cells'] = {k: v for k, v in spec['cells'].items() if k in cell_keys(spec)}
    faces = exposed_faces(spec)
    spec['sides'] = {k: spec['sides'].get(k, side) for k in faces}
    bounds = internal_boundaries(spec)
    chosen = {}
    for k in bounds:
        if k in spec['boundaries']:
            chosen[k] = spec['boundaries'][k]
            continue
        i, j, s = k.split(',')
        i, j = int(i), int(j)
        di, dj = OUT[s]
        both_x = spec['cells']['%d,%d' % (i, j)] == 'x-ties' and spec['cells']['%d,%d' % (i + di, j + dj)] == 'x-ties'
        chosen[k] = boundary or ('hollow' if both_x else 'wall')
    spec['boundaries'] = chosen
    cores = spec.get('cores') or {}
    spec['cores'] = {k: cores.get(k, 'tapped-bore') for k in cell_keys(spec) if spec['cells'][k] != 'open'}
    junctions = spec.get('junctions') or {}
    spec['junctions'] = {k: junctions.get(k, 'open') for k in junction_keys(spec)}
    return spec


def junction_keys(spec):
    """Interior grid vertices 'a,b' with all four surrounding cells occupied."""
    return ['%d,%d' % (a, b) for b in range(1, spec['ny']) for a in range(1, spec['nx'])
            if all(occupied(spec, a + da, b + db) for da in (-1, 0) for db in (-1, 0))]


def junction_boundaries(a, b):
    return ['%d,%d,E' % (a - 1, b - 1), '%d,%d,E' % (a - 1, b), '%d,%d,N' % (a - 1, b - 1), '%d,%d,N' % (a, b - 1)]


def check(spec):
    """Every requirement, with the element it concerns. Empty list = buildable."""
    problems = []

    def bad(rule, element, message):
        problems.append(dict(rule=rule, element=element, message=message))
    if spec.get('units') != 'mm':
        bad('units', '', 'Explicit mm units required.')
    if spec.get('system') not in SYSTEMS:
        bad('system', '', 'Unknown system %r.' % spec.get('system'))
        return problems
    sysd = SYSTEMS[spec['system']]
    for k in ('nx', 'ny'):
        if not isinstance(spec.get(k), int) or not 1 <= spec[k] <= MAX_CELLS:
            bad('grid', k, 'Grid size must be a whole number 1..%d.' % MAX_CELLS)
    if problems:
        return problems
    L = spec.get('length_mm')
    if isinstance(L, bool) or not isinstance(L, (int, float)) or not math.isfinite(L) or not 1 <= L <= 12000:
        bad('length', 'length_mm', 'Length must be 1..12000 mm.')
    for k, v in spec['cells'].items():
        if v not in CELL_SUPPORTS:
            bad('cell-kind', 'cell ' + k, 'Unknown cell support %r.' % v)
    for k, v in spec['sides'].items():
        if v not in SIDE_KINDS:
            bad('side-kind', 'side ' + k, 'Unknown side %r.' % v)
    for k, v in spec['boundaries'].items():
        if v not in BOUNDARY_KINDS:
            bad('boundary-kind', 'boundary ' + k, 'Unknown boundary %r.' % v)
    for k, v in (spec.get('cores') or {}).items():
        if v not in CORE_KINDS:
            bad('core-kind', 'core ' + k, 'Unknown core %r.' % v)
    for k, v in (spec.get('junctions') or {}).items():
        if v not in JUNCTION_KINDS:
            bad('junction-kind', 'junction ' + k, 'Unknown junction %r.' % v)
    if problems:
        return problems
    occ = [k for k in cell_keys(spec) if spec['cells'][k] != 'open']
    if not occ:
        bad('connected', '', 'At least one cell must be occupied.')
        return problems
    seen, todo = set(), [occ[0]]                      # 4-connectivity of occupied cells
    while todo:
        k = todo.pop()
        if k in seen:
            continue
        seen.add(k)
        i, j = map(int, k.split(','))
        for di, dj in OUT.values():
            if occupied(spec, i + di, j + dj):
                todo.append('%d,%d' % (i + di, j + dj))
    for k in occ:
        if k not in seen:
            bad('connected', 'cell ' + k, 'Cell is not connected to the rest of the profile by a shared face.')
    if set(spec['sides']) != set(exposed_faces(spec)):
        bad('sides', '', 'Side kinds must cover exactly the exposed faces (run complete()).')
    if set(spec['boundaries']) != set(internal_boundaries(spec)):
        bad('boundaries', '', 'Boundary kinds must cover exactly the internal boundaries (run complete()).')
    p, tw = sysd['pitch_mm'], sysd['wall_mm']
    # the channel plus a wall each side fits the pitch, and at least 1.5 mm stays between the slot floor and the bore
    channel_fits = (sysd['slot_undercut_mm'] + 2 * tw <= p
                    and sysd['slot_depth_mm'] + 1.5 <= p / 2 - sysd['bore_mm'] / 2)
    for k, v in spec['sides'].items():
        if SIDE_KINDS[v]['channel'] and not channel_fits:
            bad('slot-fits', 'side ' + k, 'The %s channel plus walls does not fit this system\'s pitch.' % v)
        if v == 'v-slot' and sysd['slot_lip_mm'] < 1.5:
            bad('v-lip', 'side ' + k, 'V-slot lead-in needs a lip of at least 1.5 mm.')
    if 'slot_lip_underside_deg' in sysd:                 # flat-printable slot: only systems that hold the key
        th = sysd['slot_lip_underside_deg']
        if isinstance(th, bool) or not isinstance(th, (int, float)) or not math.isfinite(th) or not 0 <= th <= 80:
            bad('lip-underside', 'system ' + spec['system'], 'slot_lip_underside_deg must be 0..80 deg (0 = flat).')
    for k, v in spec['boundaries'].items():
        i, j, s = k.split(',')
        di, dj = OUT[s]
        a, b = spec['cells']['%s,%s' % (i, j)], spec['cells']['%d,%d' % (int(i) + di, int(j) + dj)]
        if v == 'hollow' and not (a == 'x-ties' and b == 'x-ties'):
            bad('hollow-needs-x-ties', 'boundary ' + k, 'A hollow boundary needs x-ties in both cells (found %s / %s).' % (a, b))
    if set(spec.get('cores') or {}) != {k for k in cell_keys(spec) if spec['cells'][k] != 'open'}:
        bad('cores', '', 'Core kinds must cover exactly the occupied cells (run complete()).')
    if set(spec.get('junctions') or {}) != set(junction_keys(spec)):
        bad('junctions', '', 'Junction kinds must cover exactly the interior vertices with four occupied cells (run complete()).')
    rc, bore, d = sysd['core_radius_mm'], sysd['bore_mm'], _screw_d(sysd)
    for k, v in (spec.get('cores') or {}).items():
        if v == 'tapped-bore' and rc < bore / 2 + 1.0:
            bad('core-wall', 'core ' + k, 'Core tube leaves less than 1 mm around the tap drill.')
        if v == 'screw-port' and core_radius(sysd, v) > p / 2 - sysd['slot_depth_mm'] - 0.75:
            bad('core-wall', 'core ' + k, 'Screw-port tube comes within 0.75 mm of the slot floor.')
        if v == 'hollow-tube' and rc - HOLLOW_WALL_MM <= bore / 2:
            bad('core-wall', 'core ' + k, 'A hollow tube with a %.1f mm wall would not be larger than the tap drill.' % HOLLOW_WALL_MM)
        if v == 'none' and spec['cells'].get(k) not in ('x-ties', 'plus-webs', 'solid'):
            bad('core-none-needs-crossing', 'core ' + k, 'With no core, the cell needs x-ties, plus-webs or solid.')
    for k, v in (spec.get('junctions') or {}).items():
        if v == 'open':
            continue
        a, b = map(int, k.split(','))
        around = [spec['cells']['%d,%d' % (a + da, b + db)] for da in (-1, 0) for db in (-1, 0)]
        tied = 'x-ties' in around or any(spec['boundaries'].get(x) in ('wall', 'solid') for x in junction_boundaries(a, b))
        if not tied:
            bad('junction-tied', 'junction ' + k, 'A junction %s needs an x-ties cell around it or a wall/solid boundary meeting it.' % v)
    return problems


def normalize(parameters):
    """parameters = {units, system, nx, ny, length_mm, cells, sides, boundaries}; incomplete maps are completed."""
    if not isinstance(parameters, dict):
        raise ValueError('Profile specification object required')
    extra = set(parameters) - {'units', 'system', 'nx', 'ny', 'length_mm', 'cells', 'sides', 'boundaries', 'cores', 'junctions'}
    if extra:
        raise ValueError('Unknown parameters: ' + ', '.join(sorted(extra)))
    spec = dict(units=parameters.get('units'), system=parameters.get('system'), nx=parameters.get('nx'),
                ny=parameters.get('ny'), length_mm=parameters.get('length_mm', 1000.0),
                cells=dict(parameters.get('cells') or {}), sides=dict(parameters.get('sides') or {}),
                boundaries=dict(parameters.get('boundaries') or {}), cores=dict(parameters.get('cores') or {}),
                junctions=dict(parameters.get('junctions') or {}))
    for k in ('nx', 'ny'):
        if isinstance(spec[k], float) and spec[k].is_integer():
            spec[k] = int(spec[k])
    if isinstance(spec['length_mm'], int) and not isinstance(spec['length_mm'], bool):
        spec['length_mm'] = float(spec['length_mm'])
    for k in ('nx', 'ny'):
        v = spec[k]
        if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_CELLS:
            raise ValueError('Profile refused: %s must be a whole number 1..%d' % (k, MAX_CELLS))
    if spec['system'] not in SYSTEMS:
        raise ValueError('Profile refused: unknown system %r' % spec['system'])
    spec = complete(spec)
    problems = check(spec)
    if problems:
        raise ValueError('Profile refused: ' + '; '.join('%s: %s' % (x['element'] or x['rule'], x['message']) for x in problems))
    return spec


# ---------------------------------------------------------------------------------------------------------------
# Geometry tree (2D, mm). Nodes: ('hp', nx, ny, d)  material where nx*x + ny*y + d <= 0 (unit normal)
#                                ('box', x0, x1, y0, y1)   ('circle', cx, cy, r)
#                                ('and'|'or'|'not-in', [children])   'not-in' = first minus the rest

def _hp(nx, ny, d):
    n = math.hypot(nx, ny)
    return ('hp', nx / n, ny / n, d / n)


def _and(*c):
    return ('and', list(c))


def _or(*c):
    return ('or', list(c))


def _minus(a, *rest):
    return ('not-in', [a] + list(rest))


class _Frame:
    """Local face frame of a cell: n = depth inward from the face, s = along the face."""

    def __init__(self, cx, cy, side, p):
        self.o = OUT[side]
        self.t = (-self.o[1], self.o[0])
        self.c = (cx, cy)
        self.h = p / 2

    def hp(self, a, b, e):
        """a*n + b*s + e <= 0 as a global half-plane."""
        ox, oy = self.o
        tx, ty = self.t
        nx, ny = -a * ox + b * tx, -a * oy + b * ty
        co, ct = self.c[0] * ox + self.c[1] * oy, self.c[0] * tx + self.c[1] * ty
        return _hp(nx, ny, a * (self.h + co) - b * ct + e)


def _slot_parts(fr, sysd, kind, grow=0.0):
    """Slot cavity as convex pieces in the face frame, grown by `grow` (each half-plane pushed out)."""
    w, lip, d, W = sysd['slot_opening_mm'], sysd['slot_lip_mm'], sysd['slot_depth_mm'], sysd['slot_undercut_mm']
    wf = w                                                      # floor width of the 45 degree undercut flanks
    g = grow
    under = _and(fr.hp(1, 0, -(d + g)), fr.hp(-1, 0, lip - 0.01 - g), fr.hp(0, 1, -(W / 2 + g)), fr.hp(0, -1, -(W / 2 + g)),
                 fr.hp(1 / R2, 1 / R2, -(d + wf / 2) / R2 - g), fr.hp(1 / R2, -1 / R2, -(d + wf / 2) / R2 - g))
    theta = lip_underside_deg(sysd)
    if theta > 0:                                               # flat-printable slot (module doc FLAT-PRINTABLE SLOT)
        c, sn = math.cos(math.radians(theta)), math.sin(math.radians(theta))
        # lip underside n >= lip + (|s| - w/2) tan(theta), one sloped plane per side, unit normal (-cos, +-sin)
        under = _and(*under[1], fr.hp(-c, sn, c * (lip - 0.01) - sn * w / 2 - g),
                     fr.hp(-c, -sn, c * (lip - 0.01) - sn * w / 2 - g))
    parts = [under]
    style = SIDE_KINDS[kind]['opening']
    if style == 'straight':
        parts.append(_and(fr.hp(1, 0, -(lip + g)), fr.hp(-1, 0, -1.0 - g), fr.hp(0, 1, -(w / 2 + g)), fr.hp(0, -1, -(w / 2 + g))))
    elif style == 'v':
        parts.append(_and(fr.hp(1, 0, -(lip + g)), fr.hp(-1, 0, -1.0 - g),
                          fr.hp(1 / R2, 1 / R2, -(w / 2 + lip) / R2 - g), fr.hp(1 / R2, -1 / R2, -(w / 2 + lip) / R2 - g)))
    return parts


def profile_tree(spec, system=None):
    """The whole profile as one 2D tree, plus its interface features. `system` (optional, pfp-1): the system values
    as a dict with the SYSTEMS keys, e.g. read from a MechExtrusionSystem row; default SYSTEMS[spec['system']]."""
    sysd = system if system is not None else SYSTEMS[spec['system']]
    p, tw, tt, rc = sysd['pitch_mm'], sysd['wall_mm'], sysd['tie_mm'], sysd['core_radius_mm']
    nx, ny = spec['nx'], spec['ny']
    x0, y0 = -nx * p / 2, -ny * p / 2

    def centre(i, j):
        return x0 + (i + 0.5) * p, y0 + (j + 0.5) * p
    occ = [(i, j) for j in range(ny) for i in range(nx) if occupied(spec, i, j)]
    body = _or(*[('box', centre(i, j)[0] - p / 2, centre(i, j)[0] + p / 2, centre(i, j)[1] - p / 2, centre(i, j)[1] + p / 2)
                 for i, j in occ])
    cuts, slots_grown, features = [], [], dict(slots=[], bores=[], channels=[])
    for key, kind in sorted(spec['sides'].items()):
        i, j, s = key.split(',')
        i, j = int(i), int(j)
        cx, cy = centre(i, j)
        fr = _Frame(cx, cy, s, p)
        if SIDE_KINDS[kind]['channel']:
            parts = _slot_parts(fr, sysd, kind)
            cuts.extend(parts)
            slots_grown.extend(_slot_parts(fr, sysd, kind, grow=tw))
            face = [cx + OUT[s][0] * p / 2, cy + OUT[s][1] * p / 2]
            entry = dict(id='slot-' + key.replace(',', '-'), cell=[i, j], side=s, kind=kind, face_centre_mm=face,
                         outward=list(OUT[s]), opening_mm=sysd['slot_opening_mm'] if SIDE_KINDS[kind]['slotted'] else 0.0,
                         depth_mm=sysd['slot_depth_mm'], undercut_mm=sysd['slot_undercut_mm'])
            if lip_underside_deg(sysd) > 0:              # only on sloped systems, so flat profiles are unchanged
                shape = undercut_shape(sysd)
                entry.update(lip_underside_deg=shape['theta_deg'], undercut_widest_mm=shape['widest_mm'],
                             undercut_widest_depth_mm=shape['widest_depth_mm'])
            (features['slots'] if SIDE_KINDS[kind]['slotted'] else features['channels']).append(entry)
    # pockets
    pockets = []

    def far_limit(i, j, s):
        """Half-plane that keeps a pocket of cell (i,j) inside its side s, or None if that side is hollow."""
        cx, cy = centre(i, j)
        fr = _Frame(cx, cy, s, p)
        key = '%d,%d,%s' % (i, j, s)
        if key in spec['sides']:
            return fr.hp(-1, 0, tw)                             # n >= t_w
        di, dj = OUT[s]
        bkey = '%d,%d,%s' % (i, j, s) if s in ('E', 'N') else '%d,%d,%s' % (i + di, j + dj, OPPOSITE[s])
        kind = spec['boundaries'].get(bkey)
        if kind == 'hollow':
            return None
        if kind == 'solid':
            return fr.hp(-1, 0, p / 2)                          # nothing past the core line toward that side
        return fr.hp(-1, 0, tw / 2)

    def core_out(i, j):
        cx, cy = centre(i, j)
        kind = spec['cores'].get('%d,%d' % (i, j))
        if kind == 'none':
            return None
        return ('not-circle', cx, cy, core_radius(sysd, kind))

    done = set()
    for i, j in occ:
        support = spec['cells']['%d,%d' % (i, j)]
        cx, cy = centre(i, j)
        if support == 'solid':
            continue
        for s in SIDES:
            fr = _Frame(cx, cy, s, p)
            if support == 'x-ties':
                sector = [fr.hp(1, 1, tt / R2 - p / 2), fr.hp(1, -1, tt / R2 - p / 2)]   # between the diagonals, ties t_t
                # in face frame the core is at n = p/2: (p/2 - n) - |s| >= tt/sqrt2
                lim = far_limit(i, j, s)
                if lim is None:
                    di, dj = OUT[s]
                    ni, nj = i + di, j + dj
                    pair = tuple(sorted([(i, j, s), (ni, nj, OPPOSITE[s])]))
                    if pair in done:
                        continue
                    done.add(pair)
                    nfr = _Frame(*centre(ni, nj), OPPOSITE[s], p)
                    other = [nfr.hp(1, 1, tt / R2 - p / 2), nfr.hp(1, -1, tt / R2 - p / 2)]
                    lateral = []
                    for (ci, cj, cs) in ((i, j, s), (ni, nj, OPPOSITE[s])):
                        for ls in SIDES:
                            if ls in (cs, OPPOSITE[cs]):
                                continue
                            lim2 = far_limit(ci, cj, ls)
                            if lim2 is not None:
                                lateral.append(lim2)
                    pockets.append(_and(*[x for x in sector + other + lateral + [core_out(i, j), core_out(ni, nj)] if x is not None]))
                else:
                    pockets.append(_and(*[x for x in sector + [lim, core_out(i, j)] if x is not None]))
            elif support == 'plus-webs':
                sx, sy = OUT[s]                                  # quadrant between this side and the next one
                nxt = SIDES[(SIDES.index(s) + 1) % 4]
                q = [lim for lim in (far_limit(i, j, s), far_limit(i, j, nxt)) if lim is not None]
                ux, uy = OUT[s][0] + OUT[nxt][0], OUT[s][1] + OUT[nxt][1]
                web = [_hp(-ux, 0, ux * cx + tt / 2) if ux else None, _hp(0, -uy, uy * cy + tt / 2) if uy else None]
                pockets.append(_and(*[w for w in web + q + [core_out(i, j)] if w is not None]))
    if pockets:
        cuts.append(_minus(_or(*pockets), *slots_grown) if slots_grown else _or(*pockets))
    features['cores'] = []
    d = _screw_d(sysd)
    for i, j in occ:
        cx, cy = centre(i, j)
        core = spec['cores'].get('%d,%d' % (i, j), 'tapped-bore')
        if core == 'tapped-bore':
            cuts.append(('circle', cx, cy, sysd['bore_mm'] / 2))
            features['bores'].append(dict(id='bore-%d-%d' % (i, j), cell=[i, j], centre_mm=[cx, cy], diameter_mm=sysd['bore_mm'],
                                          end_tap=sysd['end_tap'], kind=core))
        elif core == 'screw-port':
            r_in, r_out, arm = 0.42 * d, 0.5 * d + 0.25, 0.18 * d          # Polari design: 4-lobe thread-forming port
            lobes = _and(_or(('box', cx - arm, cx + arm, cy - r_out, cy + r_out), ('box', cx - r_out, cx + r_out, cy - arm, cy + arm)),
                         ('circle', cx, cy, r_out))
            cuts.append(_or(('circle', cx, cy, r_in), lobes))
            features['bores'].append(dict(id='bore-%d-%d' % (i, j), cell=[i, j], centre_mm=[cx, cy], diameter_mm=round(2 * r_in, 3),
                                          end_tap=sysd['end_tap'] + ' thread-forming', kind=core))
        elif core == 'hollow-tube':
            cuts.append(('circle', cx, cy, rc - HOLLOW_WALL_MM))
        features['cores'].append(dict(cell=[i, j], kind=core))
    # round the convex outer corners
    ro = sysd['corner_radius_mm']
    for i, j in occ:
        cx, cy = centre(i, j)
        for (a, b) in (('E', 'N'), ('N', 'W'), ('W', 'S'), ('S', 'E')):
            if '%d,%d,%s' % (i, j, a) in spec['sides'] and '%d,%d,%s' % (i, j, b) in spec['sides']:
                sx, sy = OUT[a][0] + OUT[b][0], OUT[a][1] + OUT[b][1]
                kx, ky = cx + sx * p / 2, cy + sy * p / 2
                corner = ('box', min(kx, kx - sx * ro), max(kx, kx - sx * ro), min(ky, ky - sy * ro), max(ky, ky - sy * ro))
                cuts.append(_minus(corner, ('circle', kx - sx * ro, ky - sy * ro, ro)))
    tree = _minus(body, *cuts)
    nodes, node_bores = [], []
    features['junctions'] = []
    for k, kind in sorted((spec.get('junctions') or {}).items()):
        if kind == 'open':
            continue
        a, b = map(int, k.split(','))
        jx, jy = x0 + a * p, y0 + b * p
        nodes.append(('circle', jx, jy, rc))
        if kind == 'tube':
            node_bores.append(('circle', jx, jy, sysd['bore_mm'] / 2))
            features['bores'].append(dict(id='junction-bore-%d-%d' % (a, b), junction=[a, b], centre_mm=[jx, jy],
                                          diameter_mm=sysd['bore_mm'], end_tap=sysd['end_tap'], kind='junction-tube'))
        features['junctions'].append(dict(vertex=[a, b], kind=kind, centre_mm=[jx, jy]))
    if nodes:
        tree = _or(tree, *nodes)
        if node_bores:
            tree = _minus(tree, *node_bores)
    bounds = [x0, -x0, y0, -y0]
    return tree, features, bounds


# ---------------------------------------------------------------------------------------------------------------
# numpy evaluation and section properties

def evaluate(tree, X, Y):
    k = tree[0]
    if k == 'hp':
        return tree[1] * X + tree[2] * Y + tree[3] <= 0
    if k == 'box':
        return (X >= tree[1]) & (X <= tree[2]) & (Y >= tree[3]) & (Y <= tree[4])
    if k == 'circle':
        return (X - tree[1]) ** 2 + (Y - tree[2]) ** 2 <= tree[3] ** 2
    if k == 'not-circle':
        return (X - tree[1]) ** 2 + (Y - tree[2]) ** 2 > tree[3] ** 2
    kids = tree[1]
    if k == 'and':
        out = evaluate(kids[0], X, Y)
        for c in kids[1:]:
            out &= evaluate(c, X, Y)
        return out
    if k == 'or':
        out = evaluate(kids[0], X, Y)
        for c in kids[1:]:
            out |= evaluate(c, X, Y)
        return out
    if k == 'not-in':
        out = evaluate(kids[0], X, Y)
        for c in kids[1:]:
            out &= ~evaluate(c, X, Y)
        return out
    raise ValueError('Unknown node ' + k)


def distance(tree, X, Y):
    """Signed distance bound (negative inside) of the same tree: exact for each primitive, min/max for CSG."""
    k = tree[0]
    if k == 'hp':
        return tree[1] * X + tree[2] * Y + tree[3]
    if k == 'box':
        return np.maximum(np.maximum(tree[1] - X, X - tree[2]), np.maximum(tree[3] - Y, Y - tree[4]))
    if k == 'circle':
        return np.hypot(X - tree[1], Y - tree[2]) - tree[3]
    if k == 'not-circle':
        return tree[3] - np.hypot(X - tree[1], Y - tree[2])
    kids = tree[1]
    out = distance(kids[0], X, Y)
    for c in kids[1:]:
        if k == 'and':
            out = np.maximum(out, distance(c, X, Y))
        elif k == 'or':
            out = np.minimum(out, distance(c, X, Y))
        else:
            out = np.maximum(out, -distance(c, X, Y))
    return out


def section_properties(tree, bounds, *, step_mm=None, density_g_cm3=2.70):
    """Area, centroid, second moments about the centroid, extreme fibres, mass per metre (midpoint-grid integration)."""
    x0, x1, y0, y1 = bounds
    span = max(x1 - x0, y1 - y0)
    h = step_mm or min(0.1, max(0.03, span / 1000))
    xs = np.arange(x0 + h / 2, x1, h)
    ys = np.arange(y0 + h / 2, y1, h)
    A = Sx = Sy = Ixx = Iyy = Ixy = 0.0
    xmin, xmax, ymin, ymax = math.inf, -math.inf, math.inf, -math.inf
    for k in range(0, len(ys), 400):                                  # strips keep memory bounded
        X, Y = np.meshgrid(xs, ys[k:k + 400])
        # fractional pixel coverage from the signed distance: exact for a straight edge crossing the pixel centre line
        w = np.clip(0.5 - distance(tree, X, Y) / h, 0.0, 1.0)
        if not w.any():
            continue
        on = w > 0
        xm, ym, wm = X[on], Y[on], w[on]
        A += wm.sum()
        Sx += (wm * xm).sum()
        Sy += (wm * ym).sum()
        Ixx += (wm * ym ** 2).sum()
        Iyy += (wm * xm ** 2).sum()
        Ixy += (wm * xm * ym).sum()
        xmin, xmax, ymin, ymax = min(xmin, xm.min()), max(xmax, xm.max()), min(ymin, ym.min()), max(ymax, ym.max())
    da = h * h
    area = A * da
    cx, cy = Sx / A, Sy / A
    ixx = (Ixx / A - cy ** 2) * area + area * h * h / 12      # second moment about the centroid x-axis (bending about x)
    iyy = (Iyy / A - cx ** 2) * area + area * h * h / 12
    ixy = (Ixy / A - cx * cy) * area
    cmax_y = max(ymax - cy, cy - ymin) + h / 2
    cmax_x = max(xmax - cx, cx - xmin) + h / 2
    return dict(area_mm2=round(area, 2), centroid_mm=[round(cx, 4), round(cy, 4)], ixx_mm4=round(ixx, 0), iyy_mm4=round(iyy, 0),
                ixy_mm4=round(ixy, 0), polar_mm4=round(ixx + iyy, 0), wx_mm3=round(ixx / cmax_y, 1), wy_mm3=round(iyy / cmax_x, 1),
                mass_kg_per_m=round(area * density_g_cm3 / 1000, 4), density_g_cm3=density_g_cm3, grid_step_mm=h,
                note='Grid integration with boundary pixel coverage from the signed distance; polar is Ixx + Iyy, not the torsion constant.')


# ---------------------------------------------------------------------------------------------------------------
# MathShape rows (prism along z from 0 to L)

def _emit(tree, L, prefix, bounds_cm, z0=0.0):
    zc = (z0 + L / 2) / 10                                   # prism from z0 to z0 + L, centre in cm
    rows = []
    counter = [0]

    def name(tag):
        counter[0] += 1
        return '%s-%s-%04d' % (prefix, tag, counter[0])

    def plane_row(nx, ny, d):
        m = [0.0] * 16
        m[3] = m[12] = nx / 2
        m[7] = m[13] = ny / 2
        m[15] = d / 10
        n = name('hp')
        rows.append(dict(name=n, family='quadric', quadric_matrix_json=_j(m), parameters_json='{}', bounds_json=_j(bounds_cm),
                         provenance_id=VERSION))
        return n

    def prim(kind, params):
        n = name(kind)
        rows.append(dict(name=n, family='primitive', primitive_kind=kind, parameters_json=_j(params), provenance_id=VERSION))
        return n

    def csg(op, kids):
        n = name(op)
        rows.append(dict(name=n, family='csg', csg_json=_j(dict(op=op, shapes=kids)), parameters_json='{}',
                         bounds_json=_j(bounds_cm), provenance_id=VERSION))
        return n

    def walk(t):
        k = t[0]
        if k == 'hp':
            return plane_row(t[1], t[2], t[3])
        if k == 'box':
            return prim('box', dict(size=[(t[2] - t[1]) / 10, (t[4] - t[3]) / 10, L / 10],
                                    center=[(t[1] + t[2]) / 20, (t[3] + t[4]) / 20, zc]))
        if k == 'circle':
            return prim('cylinder', dict(radius=t[3] / 10, height=L / 10 + 0.2, axis='z', center=[t[1] / 10, t[2] / 10, zc]))
        if k == 'not-circle':
            slab = prim('box', dict(size=[(bounds_cm[0][1] - bounds_cm[0][0]) + 1, (bounds_cm[1][1] - bounds_cm[1][0]) + 1, L / 10 + 0.4],
                                    center=[sum(bounds_cm[0]) / 2, sum(bounds_cm[1]) / 2, zc]))
            return csg('difference', [slab, walk(('circle',) + t[1:])])
        kids = [walk(c) for c in t[1]]
        if len(kids) == 1:
            return kids[0]
        return csg({'and': 'intersection', 'or': 'union', 'not-in': 'difference'}[k], kids)
    top = walk(tree)
    # clip to the prism length (planes are infinite in z)
    zslab = prim('box', dict(size=[(bounds_cm[0][1] - bounds_cm[0][0]) + 1, (bounds_cm[1][1] - bounds_cm[1][0]) + 1, L / 10],
                             center=[sum(bounds_cm[0]) / 2, sum(bounds_cm[1]) / 2, zc]))
    return rows, csg('intersection', [top, zslab])


def build(family_id, parameters, *, emit_equations=True, step_mm=None):
    if family_id != FAMILY:
        raise ValueError('Unknown family ' + str(family_id))
    spec = normalize(parameters)
    sysd = SYSTEMS[spec['system']]
    tree, features, bounds = profile_tree(spec)
    identity = hashlib.sha256(_j(dict(spec=spec, system=sysd, version=VERSION)).encode()).hexdigest()
    L = spec['length_mm']
    bounds_cm = [[bounds[0] / 10 - 0.1, bounds[1] / 10 + 0.1], [bounds[2] / 10 - 0.1, bounds[3] / 10 + 0.1], [-0.1, L / 10 + 0.1]]
    rows, ref = _emit(tree, L, 'extrusion-' + identity[:20], bounds_cm)
    props = section_properties(tree, bounds, step_mm=step_mm)
    bundle = dict(rows=dict(MathShapeDefinition=rows), shape_ref=ref, shape_units='cm', mm_per_shape_unit=10)
    if emit_equations:
        from ..threads.metric_basic import manager_from_rows
        from mathshapes.custom.shape_equations import shape_equation_rows
        emitted = shape_equation_rows(manager_from_rows({'MathShapeDefinition': rows}), ref)
        if not emitted.get('ok'):
            raise ValueError('Existing equation emitter refused: ' + str(emitted)[:400])
        bundle['rows'].update(MatrixDefinition=emitted['matrixRows'], MatrixEquationDefinition=emitted['equationRows'])
        bundle['field_ref'] = emitted['equationRefs']['field']
    return dict(schema='polari.family-math-definition.v1', family_id=FAMILY, category_id='extrusions',
                generator=dict(entrypoint=__name__ + '.build', version=VERSION), parameters=copy.deepcopy(spec),
                system=dict(sysd, key=spec['system']), units='mm', identity=identity, features=features,
                section=props, outline_mm=dict(width=bounds[1] - bounds[0], height=bounds[3] - bounds[2], length=L),
                math_bundle=bundle,
                coverage=dict(kind='polari-designed-profile', source_equivalence=False,
                              qualification='Slot interface values cite their system source; the section is Polari\'s '
                                            'own lattice design, not any vendor\'s profile.'),
                qualification=dict(native_geometry_equivalence=False, physical_qualification=False, fit_certified=False,
                                   not_a_signed_distance_field=True))


def svg(spec, *, size_px=360, step_mm=None):
    """A drawing of the section (cells, slots, pockets, bores) from the same tree, as an SVG document."""
    spec = normalize(spec)
    tree, features, b = profile_tree(spec)
    w, h = b[1] - b[0], b[3] - b[2]
    s = min(size_px / w, size_px / h)
    step = step_mm or max(w, h) / 500
    xs = np.arange(b[0] + step / 2, b[1], step)
    ys = np.arange(b[2] + step / 2, b[3], step)
    X, Y = np.meshgrid(xs, ys)
    m = evaluate(tree, X, Y)
    rects = []
    for r in range(m.shape[0]):                                       # run-length rows -> rectangles
        row = m[r]
        c = 0
        while c < len(row):
            if row[c]:
                c0 = c
                while c < len(row) and row[c]:
                    c += 1
                rects.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f"/>' % (
                    (xs[c0] - step / 2 - b[0]) * s, (b[3] - ys[r] - step / 2) * s, (c - c0) * step * s, step * s + 0.05))
            else:
                c += 1
    marks = ''.join('<circle cx="%.1f" cy="%.1f" r="2" fill="#d33"/>' % ((f['face_centre_mm'][0] - b[0]) * s, (b[3] - f['face_centre_mm'][1]) * s)
                    for f in features['slots'])
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %.1f %.1f">'
            '<g fill="#8a94a6" stroke="none">%s</g>%s</svg>' % (w * s, h * s, w * s, h * s, ''.join(rects), marks))


# ---------------------------------------------------------------------------------------------------------------
# Presets: the configurations in vendor catalogues, expressed in this grammar (Polari sections, not vendor copies)

def _sides(spec, kinds):
    spec = complete(spec)
    for k in list(spec['sides']):
        i, j, s = k.split(',')
        spec['sides'][k] = kinds(int(i), int(j), s)
    return spec


def presets():
    out = {}
    one = lambda sides: _sides(default_spec('p30-s8'), lambda i, j, s: 't-slot' if s in sides else 'covered-slot')
    out['30-1-slot'] = dict(label='30x30, one open slot', spec=one('N'), like='8020 30-3001 layout')
    out['30-2-adjacent'] = dict(label='30x30, two adjacent open slots', spec=one('NE'), like='8020 30-3002 layout')
    out['30-2-opposite'] = dict(label='30x30, two opposite open slots', spec=one('NS'), like='8020 30-3004 layout')
    out['30-3-adjacent'] = dict(label='30x30, three open slots', spec=one('NEW'), like='8020 30-3003 layout')
    out['30-4'] = dict(label='30x30, four open slots', spec=default_spec('p30-s8'), like='8020 30-3030 / Misumi HFS6-3030 layout')
    out['30x60-6'] = dict(label='30x60, six open slots', spec=default_spec('p30-s8', 1, 2), like='8020 30-3060 layout')
    out['60x60-8'] = dict(label='60x60, eight open slots', spec=default_spec('p30-s8', 2, 2), like='8020 30-6060 layout')
    out['20x20-4'] = dict(label='20x20, four open slots', spec=default_spec('p20-s6'), like='2020 layout')
    out['20x40-6'] = dict(label='20x40, six open slots', spec=default_spec('p20-s6', 1, 2), like='2040 layout')
    out['120x30-s6'] = dict(label='120x30, slot 6', spec=default_spec('p30-s6', 4, 1), like='item Profile 6 120x30 layout')
    light = default_spec('p30-s6', 3, 2)
    out['90x60-s6-light'] = dict(label='90x60 light, slot 6', spec=light, like='item Profile 6 90x60 light layout')
    out['120x80-s8'] = dict(label='120x80, slot 8', spec=default_spec('p40-s8', 3, 2), like='item Profile 8 120x80 layout')
    hollow = default_spec('p40-s8', 3, 3)
    hollow['cells']['1,1'] = 'open'
    hollow = complete(hollow, side='t-slot')
    for k in hollow['sides']:
        i, j, s = k.split(',')
        nb = (int(i) + OUT[s][0], int(j) + OUT[s][1])
        if nb == (1, 1):
            hollow['sides'][k] = 'smooth'
    out['120x120-s8-hollow'] = dict(label='120x120 with hollow centre, slot 8', spec=hollow, like='item Profile 8 120x120 layout')
    out['45x45-4'] = dict(label='45x45, four open slots (slot 10)', spec=default_spec('p45-s10'), like='45 series layout')
    out['50x50-4'] = dict(label='50x50, four open slots (slot 10)', spec=default_spec('p50-s10'), like='50 series layout')
    out['40x40-4-s10'] = dict(label='40x40, four open slots (slot 10)', spec=default_spec('p40-s10'), like='Misumi HFS8-4040 layout')
    # flat-printable slot (FLAT-PRINTABLE SLOT): NEW designs, appended. Open sloped t-slots on N and S only (the bed and
    # top faces when the beam lies on S or N), covered channels on E and W: the layout that prints lying flat.
    for key, system, label in (('20x20-2-flat', 'p20-s6-flat', '20x20, two opposite flat-printable slots (new design)'),
                               ('30-2-flat', 'p30-s8-flat', '30x30, two opposite flat-printable slots (new design)')):
        out[key] = dict(label=label, spec=_sides(default_spec(system), lambda i, j, s: 't-slot' if s in 'NS' else
                                                 'covered-slot'),
                        like='two opposite open slots (as 30-2-opposite), 45 deg lip undersides: a Polari design')
    for v in out.values():
        v['spec'] = normalize(v['spec'])
    return out
