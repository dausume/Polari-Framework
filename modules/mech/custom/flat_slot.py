"""
@module mech.custom.flat_slot

Flat-printable slot (Dustin, 2026-11-28: "you can extend the profile rules to allow flat printable slots if they are
feasible in the real world"). Pure helpers, no rows written; the grammar change itself is in
families/extrusion_lattice (system value `slot_lip_underside_deg`, FLAT-PRINTABLE SLOT in _slot_parts /
undercut_shape). Evidence and what stays unproven: suite AI-Notes/evaluations/FLAT_PRINTABLE_SLOT_EVALUATION.md.

WHAT THE SLOPE DOES, by where the slot faces when the beam lies on a face (45 deg overhang limit):
  top face     the lip undersides become 45 deg roofs from the opening down to the widest point: self-supporting.
  bed face     the cavity ceiling is the slot floor, a bridge of the opening width w between the 45 deg floor flanks
               (6 mm on p20-s6, 8 mm on p30-s8); the sloped lips face up. Unchanged by the slope.
  side face    the UPPER LIP ALWAYS STARTS IN MID-AIR, whatever its angle. Its lowest point is bounded by air outside
               the face and by the passage from the opening up into the undercut inside, so the first layer of the lip
               has nothing under it and nothing beside it in that layer (an island). The slope only shrinks it: with
               the straight t-slot opening the lip's flat 2 mm bottom remains; with the v-slot lead-in it becomes a
               90 deg downward wedge whose tip the layer scan sees as a 0.2 mm island. No geometry of a hooked lip on
               a vertical face avoids this; support, a sacrificial skin or a print test would be needed.
  So a profile is printable lying flat only if its OPEN slots are on the bed face and the top face: the two
  opposite-slot layout below (covered channels on the other two faces keep the section light and give the pockets
  the same walls as a slotted side).

PROFILES. Fixture specs here; the two that pass are seeded as presets (extrusion_lattice.presets, new designs):
  two_slot(system)    t-slots on N and S, covered-slot on E and W   (seeded: 20x20-2-flat, 30-2-flat)
  four_slot(system)   t-slots on every face                        (fixture only: fails lying flat, side islands)

THE MATCHING T-NUT (nut_design; recipe family tslot-nut-sloped in parametric_parts, a NEW design): a printed body
whose shoulders are the slot cavity offset inward by a clearance c (45 deg, bearing on the sloped lip undersides),
with a stem in the opening, a screw clearance hole, and a hexagonal pocket for a captive ISO 4035 thin nut
(catalogue row) open at the body's bottom face. Why a captive steel nut: the screw then threads into steel, and the
printed body only carries the nut's bearing load to the lips in compression and shear; a printed or heat-set thread
would need strength data the core does not hold (PLA has no compressive strength value in the core either: the
fastening analysis reports that gap). The hexagon must keep wall_mm (2 x 0.4 mm nozzle) of printed wall on each side
over its whole height, which is what limits the thread: M5 thin in the 30 mm slot, M3 thin in the 20 mm slot (M4
thin in 20 and M6 thin in 30 do not fit; arithmetic in nut_design). The body is wider than the opening in every
direction, so the nut SLIDES IN FROM A BEAM END (no drop-in).
"""
import math

#: the lip-underside angle of the flat-printable systems (deg from the face plane; 45 = the overhang limit)
FLAT_SLOT_ANGLE_DEG = 45.0
#: base system -> flat-printable system name (seeded in extrusion_lattice.SYSTEMS)
FLAT_SYSTEMS = {'p20-s6': 'p20-s6-flat', 'p30-s8': 'p30-s8-flat'}
#: flat-printable system -> the two-slot preset seeded on it
FLAT_PRESETS = {'p20-s6-flat': '20x20-2-flat', 'p30-s8-flat': '30-2-flat'}
#: nut design knobs (basis knob; every one is a stated choice, none cited)
NUT_CLEARANCE_MM = 0.2          # normal gap between nut and slot on every face
POCKET_CLEARANCE_MM = 0.1       # captive-nut pocket: across flats + 2 x 0.1, height + 0.1
STEM_BELOW_FACE_MM = 0.5        # the stem top stays this far under the beam face (the bracket seats on the face)
NUT_WALL_MM = 0.8               # printed wall around the pocket = 2 x 0.4 mm nozzle (lattice_print_rules convention)
NUT_FAMILY = 'tslot-nut-sloped'


def flat_system(sysd, theta=FLAT_SLOT_ANGLE_DEG):
    """A system dict with the lip underside sloped (all other values unchanged)."""
    return dict(sysd, slot_lip_underside_deg=float(theta))


def _spec(system, kinds):
    from mech.custom.families import extrusion_lattice as el
    spec = el.default_spec(system)
    for k in spec['sides']:
        spec['sides'][k] = kinds.get(k[-1], 't-slot')
    return el.complete(spec)


def two_slot(system):
    """Open t-slots on N and S (the bed and top faces when the beam lies on S or N), covered channels on E and W."""
    return _spec(system, {'E': 'covered-slot', 'W': 'covered-slot'})


def four_slot(system):
    """A t-slot on every face (the 20x20-4 / 30-4 layout)."""
    return _spec(system, {})


# ---- closed-form polygon properties (the hand check of the grid integration) ---------------------------------------

def polygon_moments(pts):
    """Area, centroid and second moments about the centroid of a simple polygon [(x, y)] (shoelace sums):
    A = 1/2 sum c_i, Ix0 = 1/12 sum c_i (y_i^2 + y_i y_j + y_j^2), Iy0 = 1/12 sum c_i (x_i^2 + x_i x_j + x_j^2),
    c_i = x_i y_j - x_j y_i; then the parallel-axis shift to the centroid."""
    A = Sx = Sy = Ixx = Iyy = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        A += c / 2
        Sx += (x0 + x1) * c / 6
        Sy += (y0 + y1) * c / 6
        Ixx += (y0 * y0 + y0 * y1 + y1 * y1) * c / 12
        Iyy += (x0 * x0 + x0 * x1 + x1 * x1) * c / 12
    if A < 0:
        A, Sx, Sy, Ixx, Iyy = -A, -Sx, -Sy, -Ixx, -Iyy
    cx, cy = Sx / A, Sy / A
    return dict(area=A, centroid=(cx, cy), ixx=Ixx - A * cy * cy, iyy=Iyy - A * cx * cx, ixx0=Ixx, iyy0=Iyy)


def slot_cavity_polygon(sysd, pitch):
    """The cavity of ONE slot on the N face of a P x P square, as a polygon in section coordinates (y up): the opening
    (face to lip, w wide) plus the undercut (extrusion_lattice.undercut_shape), for the hand check."""
    from mech.custom.families import extrusion_lattice as el
    sh = el.undercut_shape(sysd)
    w, lip = sysd['slot_opening_mm'], sysd['slot_lip_mm']
    top = pitch / 2
    half = [(w / 2, 0.0), (w / 2, lip)] + [tuple(p) for p in sh['half_polygon'] if p[0] > 0][1:] + [(0.0, sh['half_polygon'][-1][1])]
    right = [(x, top - n) for x, n in half]
    left = [(-x, y) for x, y in reversed(right) if x > 0]
    return [(0.0, top)] + right + left


# ---- the T-nut (recipe parameters, derivation, fit) -----------------------------------------------------------------

def body_polygon(p):
    """Half section of the nut body (x >= 0) in (x, n) with n = depth below the beam face, from the recipe parameters
    (module doc): stem top, stem side, the sloped shoulder (the lip underside offset by c), the floor flank offset by c,
    the body bottom (= the captive nut's bottom). Returns the vertices and the named points."""
    w, lip, d, W = p['slot_opening_mm'], p['slot_lip_mm'], p['slot_depth_mm'], p['slot_undercut_mm']
    th, c = p['shoulder_deg'], p['clearance_mm']
    t = math.tan(math.radians(th))
    co = math.cos(math.radians(th))
    n_top = lip - p['stem_height_mm']
    n_bot = p['nut_top_mm'] + p['nut_height_mm']
    xs = w / 2 - c                                         # stem side
    ys = lip + (xs - w / 2) * t + c / co                   # shoulder plane at the stem side
    # shoulder  n = lip + (x - w/2) t + c / cos th ; flank  n = d + w/2 - x - c sqrt2   -> meet at x_b
    xb = (d + w / 2 - c * math.sqrt(2) - lip + w / 2 * t - c / co) / (1 + t)
    nb = d + w / 2 - xb - c * math.sqrt(2)
    xb = min(xb, W / 2 - c)
    pts = [(0.0, n_top), (xs, n_top), (xs, ys)]
    if nb >= n_bot:                                        # body bottom above the widest point: no flank
        xe = w / 2 + (n_bot - lip - c / co) / t
        pts += [(min(xe, W / 2 - c), n_bot)]
        flank = False
    else:
        xf = d + w / 2 - c * math.sqrt(2) - n_bot
        pts += [(xb, nb), (xf, n_bot)]
        flank = True
    pts += [(0.0, n_bot)]
    return dict(half=pts, stem_side=xs, shoulder_start=ys, shoulder_end=(xb, nb), bottom=n_bot, top=n_top,
                flank=flank)


def half_width(p, n):
    """Half-width of the nut body at depth n (the minimum of the shoulder and flank lines, or the stem)."""
    w, lip, d = p['slot_opening_mm'], p['slot_lip_mm'], p['slot_depth_mm']
    th, c = p['shoulder_deg'], p['clearance_mm']
    t, co = math.tan(math.radians(th)), math.cos(math.radians(th))
    rise = w / 2 + (n - lip - c / co) / t
    fall = d + w / 2 - c * math.sqrt(2) - n
    return max(w / 2 - c, min(rise, fall, p['slot_undercut_mm'] / 2 - c))


def section_area(p):
    """Closed form: full body section = 2 x the shoelace area of body_polygon's half."""
    pts = body_polygon(p)['half']
    a = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        a += x0 * y1 - x1 * y0
    return abs(a)                                          # 2 x (1/2 |sum|)


def nut_volume(p):
    """Closed form (mm3): L x A_section - pi/4 dh^2 x (nut_top - stem top) - (sqrt3 / 2) s^2 x m.
    The clearance hole runs from the stem top down to the pocket; the hexagonal pocket (across flats s, height m)
    runs from nut_top down to the open bottom face."""
    stem_top = p['slot_lip_mm'] - p['stem_height_mm']
    return (p['length_mm'] * section_area(p) - math.pi / 4 * p['hole_diameter_mm'] ** 2 * (p['nut_top_mm'] - stem_top)
            - math.sqrt(3) / 2 * p['nut_af_mm'] ** 2 * p['nut_height_mm'])


def bearing_area(p):
    """Contact area when the screw pulls the nut against the lips (closed form): each shoulder face lies parallel to
    its lip underside; they overlap from the lip edge x = w/2 to the shoulder end x_b, a slope length
    (x_b - w/2) / cos th, on both sides, over the nut length:  A = 2 L (x_b - w/2) / cos th."""
    xb = body_polygon(p)['shoulder_end'][0]
    return 2 * p['length_mm'] * (xb - p['slot_opening_mm'] / 2) / math.cos(math.radians(p['shoulder_deg']))


def fit(p, sysd):
    """The T-nut-fits-slot test for a sloped-shoulder nut (frame_brackets.tnut_fit calls it for this family):
    every vertex of the body section must lie inside the slot cavity with at least the clearance on every face, the
    shoulder angle must equal the slot's lip-underside angle (otherwise it bears on a line), the stem must fit the
    opening and stay under the face, and the pocket must keep wall_mm each side. -> (problems[], words{})."""
    from mech.custom.families import extrusion_lattice as el
    problems = []
    w, lip, d, W = (float(sysd[k]) for k in ('slot_opening_mm', 'slot_lip_mm', 'slot_depth_mm', 'slot_undercut_mm'))
    th_slot = el.lip_underside_deg(sysd)
    if abs(p['shoulder_deg'] - th_slot) > 0.5:
        problems.append('shoulders at %g deg but the slot lip underside is at %g deg: the nut would bear on a line, not '
                        'a face' % (p['shoulder_deg'], th_slot))
    for k, v in (('slot_opening_mm', w), ('slot_lip_mm', lip), ('slot_depth_mm', d)):
        if abs(p[k] - v) > 1e-9:
            problems.append('nut made for %s %g, the slot has %g' % (k, p[k], v))
    poly = body_polygon(p)
    t = math.tan(math.radians(th_slot)) if th_slot > 0 else 0.0
    co = math.cos(math.radians(th_slot)) if th_slot > 0 else 1.0
    gaps = []
    for x, n in poly['half']:
        if n < lip:                                        # in the opening
            gaps += [w / 2 - x, n]                         # side wall, and the face (n = 0) above the stem top
            continue
        if x > w / 2 + 1e-9:
            g_ceiling = ((n - lip) - (x - w / 2) * t) * co if th_slot > 0 else n - lip
            gaps.append(g_ceiling)
        gaps += [(d + w / 2 - x - n) / math.sqrt(2), d - n, W / 2 - x]
    worst = min(gaps)
    if worst < p['clearance_mm'] - 1e-6:
        problems.append('body comes within %.4f mm of the slot (clearance %g): it does not fit' % (worst, p['clearance_mm']))
    if p['stem_height_mm'] > lip + 1e-9:
        problems.append('stem %g mm stands proud of the %g mm lip' % (p['stem_height_mm'], lip))
    for n in (p['nut_top_mm'], p['nut_top_mm'] + p['nut_height_mm']):
        if half_width(p, n) - p['nut_af_mm'] / 2 < p['wall_mm'] - 1e-6:
            problems.append('pocket wall %.4f mm < %g at depth %g' % (half_width(p, n) - p['nut_af_mm'] / 2,
                                                                    p['wall_mm'], n))
    return problems, dict(min_clearance_mm=round(worst, 6), bearing_area_mm2=round(bearing_area(p), 4))


def nut_design(sysd, nut_row_dims, screw_lengths, bracket_t_mm, thread, wall=NUT_WALL_MM):
    """Recipe parameters of the sloped T-nut for one flat-printable system, its captive nut (an ISO 4035 catalogue
    row's dims: s_nom, m), the catalogue ISO 7380-1 lengths of that thread and the bracket leg thickness t (the
    bracket rule: t = screw d). Rules (all knobs stated in the module constants):
      pocket   across flats s + 2 x 0.1, height m + 0.1
      walls    the pocket keeps `wall` each side over its height: half_width(n) >= s_p/2 + wall at both ends,
               which bounds the pocket to [n_lo, n_hi] (n_lo on the shoulder line, n_hi on the flank line)
      depth    the pocket bottom n_b = the deepest screw tip L - t (catalogue L) in [n_lo + m_p, min(n_hi, d - 0.5)],
               so the screw goes through the whole nut and stops at least 0.5 mm off the slot floor
      length   hexagon corner to corner 2 s_p / sqrt 3 + 2 x wall, rounded up to 0.5 mm
      stem     height lip - 0.5 (top 0.5 mm under the face); hole = ISO 273 medium clearance of the thread
    -> (parameters or None, derivation words)."""
    from mech.custom.families import extrusion_lattice as el
    from mech.custom.frame_brackets import _iso273_medium
    w, lip, d, W = (float(sysd[k]) for k in ('slot_opening_mm', 'slot_lip_mm', 'slot_depth_mm', 'slot_undercut_mm'))
    th = el.lip_underside_deg(sysd)
    s_p = round(float(nut_row_dims['s_nom']) + 2 * POCKET_CLEARANCE_MM, 6)     # rounded: one recipe identity
    m_p = round(float(nut_row_dims['m']) + POCKET_CLEARANCE_MM, 6)
    p = dict(slot_opening_mm=w, slot_lip_mm=lip, slot_depth_mm=d, slot_undercut_mm=W, shoulder_deg=th,
             clearance_mm=NUT_CLEARANCE_MM, stem_height_mm=lip - STEM_BELOW_FACE_MM, length_mm=0.0,
             screw_d_mm=float(nut_row_dims['d']), hole_diameter_mm=_iso273_medium(nut_row_dims['d']),
             nut_af_mm=s_p, nut_height_mm=m_p, nut_top_mm=0.0, wall_mm=wall)
    c, tt, co = NUT_CLEARANCE_MM, math.tan(math.radians(th)), math.cos(math.radians(th))
    need = s_p / 2 + wall
    n_lo = lip + c / co + (need - w / 2) * tt               # rise line: w/2 + (n - lip - c/cos)/t = need
    n_hi = d + w / 2 - c * math.sqrt(2) - need              # fall line
    tips = sorted({round(L - bracket_t_mm, 6) for L in screw_lengths})
    ok = [x for x in tips if n_lo + m_p - 1e-9 <= x <= min(n_hi, d - 0.5) + 1e-9]
    words = dict(pocket='s %g + 0.2 = %g, m %g + 0.1 = %g' % (nut_row_dims['s_nom'], s_p, nut_row_dims['m'], m_p),
                 walls='half-width >= %g / 2 + %g = %g -> n in [%.4f, %.4f] (%.4f mm >= m %g needed)' % (
                     s_p, wall, need, n_lo, n_hi, n_hi - n_lo, m_p),
                 tips='screw tips L - t = %s mm (t = %g); allowed [%.4f, %.4f]' % (
                     ', '.join('%g' % x for x in tips), bracket_t_mm, n_lo + m_p, min(n_hi, d - 0.5)))
    if not ok:
        words['refused'] = 'no %s thin nut position keeps the walls and lets a catalogue screw pass through it' % thread
        return None, words
    n_b = max(ok)
    p['nut_top_mm'] = round(n_b - m_p, 6)
    raw = 2 * s_p / math.sqrt(3) + 2 * wall
    p['length_mm'] = math.ceil(raw * 2 - 1e-9) / 2
    words.update(depth='pocket n %g .. %g (bottom = screw tip %g = L %g - t %g)' % (
        p['nut_top_mm'], n_b, n_b, n_b + bracket_t_mm, bracket_t_mm),
        length='2 x %g / sqrt 3 + 2 x %g = %.4f -> %g' % (s_p, wall, raw, p['length_mm']),
        stem='lip %g - %g = %g' % (lip, STEM_BELOW_FACE_MM, p['stem_height_mm']),
        hole='ISO 273 medium %s = %g' % (thread, p['hole_diameter_mm']),
        insertion='slide in from a beam end: the body (%.3f wide, %g long) is wider than the %g opening both ways' % (
            2 * body_polygon(p)['shoulder_end'][0], p['length_mm'], w),
        new_design=True, source='Polari design (flat-printable slot T-nut, 2026-11-28); not a source claim')
    return p, words


def nut_recipe(p):
    from mech.custom.parametric_parts import SCHEMA
    return dict(schema=SCHEMA, family=NUT_FAMILY, units='mm', parameters=dict(p), features=[])
