"""
@module mech.custom.families.gridfinity

Gridfinity bins and baseplates as GENERATED, PRINTED mech parts (Dustin 2026-11-29: shelves are defined reusably "and
within those shelves we would likely embed gridfinity subdividers for the specific parts"). Nothing here is a downloaded
model: the geometry is generated from the cited dimensions below, and every volume is a closed form of that generated
geometry (hand-checkable; the selftest mech.mech_gridfinity_selftest repeats the arithmetic by hand).

CITED DIMENSIONS (GF, each with its source keys; the sources are the DimensionSource rows, fetched 2026-11-29). Only
sources under an open-source licence that permits commercial use are used (Dustin 2026-11-29: "do not pull any designs
[and] make designs from scratch, do not use any NC licensed work"; "we only want licenses that allow commercial use and
are open source"). Non-commercial, no-derivatives or unlicensed material is never a source. Only dimensions are taken
as data; no design file is copied. Each source row records the licence and its obligations (attribution; copyleft
where it applies). The sources used:
  S2   kennetek/gridfinity-rebuilt-openscad at commit 910e22d, src/core/standard.scad: held verbatim in
       custom/upstream/gridfinity-rebuilt-910e22d (sha256 re-checked equal on 2026-11-29). DimensionSource
       gridfinity-rebuilt:standard.scad.
  S2B  the same repository and commit, src/core/gridfinity-baseplate.scad: read 2026-11-29, NOT stored (sha256 only).
  Licence of both: the repository's LICENSE at 910e22d, fetched 2026-11-29: "MIT License / Copyright (c) 2023 Kenneth
  Hodson" (sha256 799eab97..., equal to the copy held beside standard.scad).
  Obligations: attribution (keep the copyright and permission notice); permissive, no copyleft.
  Each GF entry names the file and constant it was read from. A value no acceptable source states is not held: it is a
  named gap (SPEC_GAPS), e.g. the magnet's own diameter (S2 gives only the hole, 6.5, and the magnet height, 2).
  Not a source (information only; LGPL-2.1, copyleft, its LICENSE fetched 2026-11-29 at the recorded commit): the FreeCAD
  Gridfinity workbench whose generated solids are recorded in custom/reference/gridfinity-gui. Its properties differ
  from S2 in places (StackingLipTopChamfer 1.5 + TopLedge 0.4 where S2 gives a 1.9 chamfer; MagnetHoleDiameter 6.2
  where S2 gives 6.5; WallThickness 1.0 where S2 gives 0.95); S2 is followed.

GENERATED GEOMETRY (our design from GF; z = 0 at the bottom of the feet, the 45 deg chamfers taken exactly, the
corners as exact offset arcs: an outline at inset s from a rounded rectangle Lx x Ly, radius r is the rounded
rectangle (Lx - 2s) x (Ly - 2s), radius r - s, area (Lx - 2s)(Ly - 2s) - (4 - pi)(r - s)^2, perimeter
2(Lx + Ly) - 8r + 2 pi (r - s); a profile swept round that outline has volume = profile area x the perimeter at the
profile's centroid inset (Pappus), exact for offset arcs):

  BIN nx x ny cells, u height units, wall t, dividers dx (walls across x) and dy (across y), lip yes / no
    outer        Lx = 42 nx - 0.5, Ly = 42 ny - 0.5, corner radius 3.75 (S2 BASE_TOP_DIMENSIONS 41.5, BASE_TOP_RADIUS)
    feet         one per cell: outline 41.5 sq. r 3.75 at insets 2.95 (z 0) -> 2.15 (z 0.8, 45 deg) -> 2.15 (z 2.6)
                 -> 0 (z 4.75, 45 deg) (S2 BASE_PROFILE 0.8 / 1.8 / 2.15; radii 3.75 -> 1.6 -> 0.8 as offsets)
    bridge       z 4.75 .. 7 solid over the whole outline (the floor of the pockets is at 1 u = 7 mm: S2 BASE_HEIGHT, where its bin infill starts)
    walls        z 7 .. 7u, a uniform shell of thickness t (inner corner radius 3.75 - t; t = 0.95 gives 2.8, S2's
                 r_f2); no other internal fillet is modelled
    lip          above z = 7u: the S2 STACKING_LIP_LINE 0.7 / 1.8 / 1.9 (45 deg, vertical, 45 deg), 2.6 deep x 4.4 high
                 from the outer face, area 6.8 mm2; its support under the tip (S2 STACKING_LIP_SUPPORT_HEIGHT 1.2 below the tip, then 45 deg
                 out to the outer face) where it lies inside the wall: area 1.2 a + a^2 / 2 with a = 2.6 - t
    dividers     thickness 1.2 (S2 d_div), z 7 .. 7u, wall to wall; the compartments are equal
                 divisions of the clear opening (below); a divider's two ends overlap the lip support (1.2 x support
                 area each, subtracted)
    magnet holes optional: 4 per cell, 6.5 dia (S2 MAGNET_HOLE_RADIUS) x 2.4 deep (S2 MAGNET_HOLE_DEPTH), subtracted
  BASEPLATE nx x ny cells, edge padding px0 / px1 / py0 / py1 mm, height 5 (S2B BASEPLATE_HEIGHT)
    outline      (42 nx + px0 + px1) x (42 ny + py0 + py1), outer corners radius 4 (S2B BASEPLATE_OUTER_DIAMETER 8); a corner made by a
                 tile cut is square (rounded_corners counts the rounded ones)
    sockets      per cell an open (through) cut whose outline is the 42 sq. r 4 cell at insets 2.85 (z 0 .. 0.35, the
                 clearance) -> 2.15 (z 1.05, 45 deg) -> 2.15 (z 2.85) -> 0 (z 5, 45 deg) (S2B _BASEPLATE_PROFILE 0.7 / 1.8 /
                 2.15 = 4.65 + 0.35 clearance = 5); an open frame, as S2B's baseplate cutter (through to z 0)

THE POCKET (what an item box must fit, per compartment): the clear opening is the outline at inset c (c = 2.6 at the
lip tip with a lip, the inner wall face t without), radius rho = 3.75 - c. With d dividers along an axis the
compartment width is (L - 2c - 1.2 d) / (d + 1); a box in a compartment at a rounded corner must keep its corner on the
arc, inset delta = rho (1 - 1/sqrt 2) on that side: so the pocket box subtracts 2 delta (no divider) or delta (one
rounded side; conservative by delta for the middle compartments). Pocket height: with a lip, 7u - 7.35 (a stacked
bin's foot reaches 0.35 below the lip base: foot 4.75 seated in a 4.4 lip, the chamfers coincide); without, 7u - 7.

SEATED HEIGHT: a bin on a baseplate is taken with its z = 4.75 plane at the plate top (5), conservative by up to
5 - 4.75 = 0.25 (the plate height less the foot height): the stack is 5 + (7u - 4.75) + 4.4 (lip) = 7u + 4.65 above the plate's support.

MASS: volume x the core density of the material (extrusion_rows.material_check, as part_source does for recipes);
PLA by default. Solid: an upper bound on a real print (shells + infill), the bom_cost caveat.

AnalysisCall entry point (seeded in mech_gridfinity_seed as `mech-gridfinity-part`):
  gridfinity_part(manager, kind='bin'|'baseplate', nx=1, ny=1, u=3, wall_mm=0.95, dividers_x=0, dividers_y=0,
                  lip='yes', magnets='no', pad_json='[0,0,0,0]', rounded_corners=4, material='pla')
  -> one MechPartVariant (source_kind 'generated', source_ref 'gridfinity:<kind>', family gridfinity-<kind>-gen,
     dims_json with bbox_mm, volume, pockets) and its mass; '<name>' = 'gen-gridfinity-<kind>@<rev12>~<material>'.
"""
import hashlib
import json
import math

PROV = 'gridfinity'
VERSION = 'gridfinity-gen-1'
FETCHED = '2026-11-29'
K = 4.0 - math.pi                     # the area a rounded corner removes from a square corner, per r^2 (four corners)

S2 = 'gridfinity-rebuilt:standard.scad'           # existing DimensionSource row (mech_catalog_seed), re-checked
S2B = 'gridfinity-rebuilt:gridfinity-baseplate.scad'
MIT_LICENSE_SHA256 = '799eab97e99096cf4b731f3f7679c5f95e2fc085bd95d7b8b8949c2d40da5080'

#: the cited table: key -> (value, [source keys], words). Only these numbers are Gridfinity facts in this module; every
#: one is read from a commercial-use open-source licensed source (here: MIT; file and constant named).
GF = {
    'pitch_mm': (42.0, [S2], 'grid pitch: standard.scad GRID_DIMENSIONS_MM = [42, 42]'),
    'height_unit_mm': (7.0, [S2], 'height unit: standard.scad BASE_HEIGHT = 7 (bins are height_u x 7)'),
    'bin_cell_mm': (41.5, [S2], 'bin outer per cell: standard.scad BASE_TOP_DIMENSIONS = [41.5, 41.5]'),
    'bin_gap_mm': (0.5, [S2], 'gap between bins: standard.scad BASE_GAP_MM = GRID_DIMENSIONS_MM - BASE_TOP_DIMENSIONS'),
    'bin_corner_r_mm': (3.75, [S2], 'bin outer corner: standard.scad BASE_TOP_RADIUS = 7.5 / 2'),
    'foot_profile_mm': ([0.8, 1.8, 2.15], [S2], 'foot, bottom up: 45 deg 0.8, vertical 1.8, 45 deg 2.15 (standard.scad '
                                                'BASE_PROFILE)'),
    'foot_height_mm': (4.75, [S2], 'foot height: standard.scad BASE_PROFILE_HEIGHT = BASE_PROFILE[3].y'),
    'foot_bottom_mm': (35.6, [S2], 'foot bottom face: standard.scad base_bottom_dimensions() = 41.5 - 2 x 2.95'),
    'foot_radii_mm': ([3.75, 1.6, 0.8], [S2], 'foot corner radii top / step / bottom: standard.scad BASE_TOP_RADIUS '
                                              '3.75, BASE_BOTTOM_RADIUS = 3.75 - 2.95 = 0.8; the step radius 0.8 + 0.8 '
                                              '= 1.6 follows from the profile swept at that radius'),
    'lip_profile_mm': ([0.7, 1.8, 1.9], [S2], 'stacking lip, tip up: 45 deg 0.7, vertical 1.8, 45 deg 1.9 (standard.scad '
                                              'STACKING_LIP_LINE)'),
    'lip_height_mm': (4.4, [S2], 'stacking lip height: standard.scad STACKING_LIP_HEIGHT = STACKING_LIP_LINE[3].y'),
    'lip_support_mm': (1.2, [S2], 'standard.scad STACKING_LIP_SUPPORT_HEIGHT = 1.2'),
    'plate_cell_mm': (42.0, [S2B], 'baseplate cell: gridfinity-baseplate.scad BASEPLATE_DIMENSIONS = [42, 42]'),
    'plate_corner_r_mm': (4.0, [S2B], 'baseplate outer corner: gridfinity-baseplate.scad BASEPLATE_OUTER_DIAMETER = 8'),
    'plate_profile_mm': ([0.7, 1.8, 2.15], [S2B], 'baseplate socket, bottom up: 45 deg 0.7, vertical 1.8, 45 deg 2.15 '
                                                  '(gridfinity-baseplate.scad _BASEPLATE_PROFILE)'),
    'plate_height_mm': (5.0, [S2B], 'baseplate height: gridfinity-baseplate.scad BASEPLATE_HEIGHT = 5 ("Minimum height '
                                    'of a baseplate": the 4.65 profile + clearance)'),
    'magnet_height_mm': (2.0, [S2], 'magnet height: standard.scad MAGNET_HEIGHT = 2'),
    'magnet_hole_d_mm': (6.5, [S2], 'magnet hole: standard.scad MAGNET_HOLE_RADIUS = 6.5 / 2'),
    'screw_hole_d_mm': (3.0, [S2], 'screw hole: standard.scad SCREW_HOLE_RADIUS = 3 / 2'),
    'hole_from_cell_edge_mm': (8.0, [S2], 'hole centre from the cell edge: standard.scad d_hole_from_side = 8 '
                                          '(HOLE_DISTANCE_FROM_BOTTOM_EDGE = 4.8 from the foot bottom edge)'),
    'magnet_hole_depth_mm': (2.4, [S2], 'standard.scad MAGNET_HOLE_DEPTH = MAGNET_HEIGHT 2 + 2 x LAYER_HEIGHT 0.2'),
    'wall_mm': (0.95, [S2], 'standard.scad d_wall = 0.95 ("minimum wall thickness"); a parameter here, this is its '
                            'default'),
    'divider_mm': (1.2, [S2], 'standard.scad d_div = 1.2 ("width of divider between compartments")'),
}

#: named gaps: values no MIT source we hold states, and what is not modelled
SPEC_GAPS = [
    'magnet diameter: no acceptable source fetched states the magnet itself (S2 gives the hole 6.5 and the height 2); not held',
    'pocket floor height: taken at 1 u = 7 mm (S2 BASE_HEIGHT, where its bin infill starts); not a separate constant',
    'internal fillets, label tabs, scoops, weighted / skeleton baseplates: not modelled',
    'print tolerance of a baseplate in a pocket: a knob (fit_clearance_mm, an EXTRA allowance per side between the '
    'plate and the floor edges, none by default); no source states one. The bin-to-plate clearance is the '
    'standard\'s own (builtin_clearance: 0.25 per side at the walls from the 0.5 gap, 0 on the 45 deg faces)',
]


def _inset_at(pts, z):
    """piecewise-linear inset at height z from [(z, inset)] (held constant past the ends)."""
    if z <= pts[0][0]:
        return pts[0][1]
    for (z0, i0), (z1, i1) in zip(pts, pts[1:]):
        if z0 <= z <= z1:
            return i0 if z1 == z0 else i0 + (i1 - i0) * (z - z0) / (z1 - z0)
    return pts[-1][1]


def builtin_clearance(extra_mm=0.0):
    """The clearance the standard itself builds in between a bin's foot and a baseplate socket, worked out from the
    two cited profiles (S2 BASE_PROFILE / BASE_TOP_DIMENSIONS, S2B _BASEPLATE_PROFILE / BASEPLATE_HEIGHT), with the
    bin's bottom on the plate's support (the open-frame socket goes through to z 0). Insets are measured inward from
    the 42 mm cell outline; the lateral gap per side at height z is foot inset - socket inset (>= 0: no overlap).
    extra_mm is fit_clearance_mm: an extra print allowance, applied by mech-gridfinity-layout between the plate and the
    floor edges only (it does not change the socket)."""
    P, cell = v('pitch_mm'), v('bin_cell_mm')
    fb, fv, ft = v('foot_profile_mm')
    sb, sv, st = v('plate_profile_mm')
    Hp, Hf = v('plate_height_mm'), v('foot_height_mm')
    off = (P - cell) / 2.0                                         # 0.25: half the 0.5 gap
    foot = [(0.0, off + fb + ft), (fb, off + ft), (fb + fv, off + ft), (fb + fv + ft, off), (Hp, off)]
    s_prof = sb + sv + st                                          # 4.65
    clr = Hp - s_prof                                              # 0.35
    sock = [(0.0, sb + st), (clr, sb + st), (clr + sb, st), (clr + sb + sv, st), (Hp, 0.0)]
    zs = sorted(set([round(z, 9) for z, _ in foot + sock]))
    prof = [dict(z_mm=round(z, 6), foot_inset_mm=round(_inset_at(foot, z), 6),
                 socket_inset_mm=round(_inset_at(sock, z), 6),
                 gap_mm=round(_inset_at(foot, z) - _inset_at(sock, z), 6)) for z in zs]
    gmin = min(p['gap_mm'] for p in prof)
    zero = []
    for a, b in zip(prof, prof[1:]):
        if abs(a['gap_mm']) < 1e-9 and abs(b['gap_mm']) < 1e-9:
            zero.append([a['z_mm'], b['z_mm']])
    wall = [p['gap_mm'] for p in prof if clr + sb - 1e-9 <= p['z_mm'] <= fb + fv + 1e-9]   # z 1.05 .. 2.6
    extra = float(extra_mm or 0.0)
    words = ('built-in bin-to-plate clearance (the standard\'s own, from the cited profiles): lateral %g per side at '
             'the plate top and along the vertical walls (z %g..%g: (%g - %g) / 2, standard.scad GRID_DIMENSIONS_MM - '
             'BASE_TOP_DIMENSIONS); 0 on both 45 deg faces (z %s: the foot chamfers 0.8 / 2.15 and the socket '
             'chamfers 0.7 / 2.15 lie on the same planes, so the bin is located by them and an oversize foot rides '
             'up rather than jams); %g per side at the very bottom tapering to 0 at z %g; vertically the foot is %g '
             'high (standard.scad BASE_PROFILE_HEIGHT) against a socket profile of %g + %g + %g = %g plus %g '
             'clearance = %g (gridfinity-baseplate.scad _BASEPLATE_PROFILE, BASEPLATE_HEIGHT), so with the bin '
             'bottom on the support the foot top is %g below the plate top. Extra allowance fit_clearance_mm: %s '
             '(plate to floor edges only).' % (
                 off, clr + sb, fb + fv, P, cell, ', '.join('%g..%g' % tuple(z) for z in zero), prof[0]['gap_mm'],
                 clr, Hf, sb, sv, st, s_prof, clr, Hp, round(Hp - Hf, 6),
                 'none set (0)' if not extra else '%g per side' % extra))
    return dict(
        lateral_per_side_at_walls_mm=round(min(wall), 6), lateral_per_side_at_plate_top_mm=prof[-1]['gap_mm'],
        lateral_per_side_on_chamfers_mm=0.0 if zero else None, zero_gap_bands_z_mm=zero,
        lateral_per_side_at_bottom_mm=prof[0]['gap_mm'], min_gap_mm=gmin, profile=prof,
        foot_height_mm=Hf, socket_profile_height_mm=round(s_prof, 6), socket_bottom_clearance_mm=round(clr, 6),
        plate_height_mm=Hp, foot_top_below_plate_top_mm=round(Hp - Hf, 6),
        bin_to_bin_gap_mm=round(P - cell, 6),
        extra_fit_clearance_mm=extra, extra_applies_to='the baseplate against the floor edges (per side)',
        total_bin_to_plate_per_side_at_walls_mm=round(min(wall), 6),
        total_plate_to_floor_per_side_mm=extra,
        sources={'0.25 per side': 'standard.scad GRID_DIMENSIONS_MM 42, BASE_TOP_DIMENSIONS 41.5 (BASE_GAP_MM)',
                 'foot': 'standard.scad BASE_PROFILE 0.8 / 1.8 / 2.15 (BASE_PROFILE_HEIGHT 4.75)',
                 'socket': 'gridfinity-baseplate.scad _BASEPLATE_PROFILE 0.7 / 1.8 / 2.15, BASEPLATE_HEIGHT 5'},
        basis='derived from the cited constants (MIT, gridfinity-rebuilt-openscad 910e22d); nominal geometry, no '
              'print tolerance', words=words)



def v(key):
    return GF[key][0]


def _j(x):
    return json.dumps(x, sort_keys=True)


# ---- closed forms ---------------------------------------------------------------------------------------------------

def rr_area(Lx, Ly, r, s=0.0, corners=4):
    """Area of the outline at inset s of a Lx x Ly rectangle with `corners` corners rounded at radius r."""
    return (Lx - 2 * s) * (Ly - 2 * s) - K * (r - s) ** 2 * corners / 4.0


def rr_perimeter(Lx, Ly, r, s=0.0):
    return 2 * (Lx + Ly) - 8 * r + 2 * math.pi * (r - s)


def _int_area(Lx, Ly, r, s0, s1):
    """integral of rr_area ds from s0 to s1 (quadratic in s: Simpson is exact). A 45 deg chamfer has dz = ds."""
    a, m, b = rr_area(Lx, Ly, r, s0), rr_area(Lx, Ly, r, (s0 + s1) / 2), rr_area(Lx, Ly, r, s1)
    return abs(s1 - s0) / 6.0 * (a + 4 * m + b)


def foot_volume():
    """One cell's foot (module doc): bottom chamfer 2.95 -> 2.15, vertical 1.8 at 2.15, top chamfer 2.15 -> 0."""
    c = v('bin_cell_mm')
    r = v('bin_corner_r_mm')
    b, vert, t = v('foot_profile_mm')
    return _int_area(c, c, r, t + b, t) + vert * rr_area(c, c, r, t) + _int_area(c, c, r, t, 0.0)


def lip_polygon():
    """The lip line closed against the outer face, x from the tip outward, z from the lip base (S2 STACKING_LIP_LINE)."""
    a, vert, b = v('lip_profile_mm')
    X = a + b
    return [(0.0, 0.0), (a, a), (a, a + vert), (X, a + vert + b), (X, 0.0)]


def poly_area_centroid_x(pts):
    A = cx = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        cr = x0 * y1 - x1 * y0
        A += cr
        cx += (x0 + x1) * cr
    A /= 2.0
    return abs(A), cx / (6.0 * A)


def lip_section(t):
    """(lip area, its centroid inset from the outer face, support area inside the wall, its centroid inset)."""
    a, _vert, b = v('lip_profile_mm')
    X = a + b                                            # 2.6: the lip depth from the outer face
    A, xc = poly_area_centroid_x(lip_polygon())
    w = max(0.0, X - t)                                  # support width inside the wall
    sup_h = v('lip_support_mm')
    As = sup_h * w + w * w / 2.0                         # under the tip: 1.2 + x high, x = 0 .. w (45 deg)
    xs = ((sup_h * w * w / 2.0 + w ** 3 / 3.0) / As) if As > 0 else 0.0
    return A, X - xc, As, X - xs


def bin_geometry(nx=1, ny=1, u=3, wall_mm=None, dividers_x=0, dividers_y=0, lip=True, magnets=False):
    """The generated bin's volume (by part), bbox and pockets (module doc). Raises ValueError on an impossible bin."""
    P, H = v('pitch_mm'), v('height_unit_mm')
    t = float(v('wall_mm') if wall_mm in (None, '') else wall_mm)
    nx, ny, u, dx, dy = int(nx), int(ny), int(u), int(dividers_x), int(dividers_y)
    r = v('bin_corner_r_mm')
    dv = v('divider_mm')
    if nx < 1 or ny < 1 or u < 2:
        raise ValueError('a bin needs nx, ny >= 1 and u >= 2 (the floor is at 1 u)')
    if not 0.2 <= t < r:
        raise ValueError('wall_mm must be in [0.2, %g)' % r)
    if dx < 0 or dy < 0:
        raise ValueError('dividers must be >= 0')
    Lx, Ly = P * nx - v('bin_gap_mm'), P * ny - v('bin_gap_mm')
    h_wall = H * u - H
    parts = {}
    parts['feet'] = nx * ny * foot_volume()
    parts['bridge'] = rr_area(Lx, Ly, r) * (H - v('foot_height_mm'))
    a_in = rr_area(Lx, Ly, r, t)
    parts['walls'] = (rr_area(Lx, Ly, r) - a_in) * h_wall
    la, ls, sa, ss = lip_section(t)
    if lip:
        parts['lip'] = la * rr_perimeter(Lx, Ly, r, ls)
        parts['lip_support'] = sa * rr_perimeter(Lx, Ly, r, ss)
    c = (v('lip_profile_mm')[0] + v('lip_profile_mm')[2]) if lip else t
    rho = r - c
    delta = rho * (1 - 1 / math.sqrt(2))
    px_raw = (Lx - 2 * c - dv * dx) / (dx + 1)
    py_raw = (Ly - 2 * c - dv * dy) / (dy + 1)
    if min(px_raw, py_raw) < 5.0:
        raise ValueError('compartments narrower than 5 mm (%.2f x %.2f): fewer dividers' % (px_raw, py_raw))
    parts['dividers'] = dv * h_wall * (dx * (Ly - 2 * t) + dy * (Lx - 2 * t) - dx * dy * dv)
    if lip and (dx or dy):
        parts['dividers'] -= 2 * (dx + dy) * dv * sa       # each divider end inside the lip support (counted there)
    if magnets:
        parts['magnet_holes'] = -nx * ny * 4 * math.pi / 4 * v('magnet_hole_d_mm') ** 2 * v('magnet_hole_depth_mm')
    vol = sum(parts.values())
    zt = H * u + (v('lip_height_mm') if lip else 0.0)
    # with a lip a stacked foot reaches foot_height - lip_height = 0.35 below the lip base
    pocket = [px_raw - delta * (2 if dx == 0 else 1), py_raw - delta * (2 if dy == 0 else 1),
              H * u - H - ((v('foot_height_mm') - v('lip_height_mm')) if lip else 0.0)]
    return dict(kind='bin', nx=nx, ny=ny, u=u, wall_mm=t, dividers_x=dx, dividers_y=dy, lip=bool(lip),
                magnets=bool(magnets), outer_mm=[Lx, Ly], height_mm=zt, bbox_mm=[Lx, Ly, zt],
                volume_mm3=vol, volume_parts_mm3=parts,
                pocket_mm=[round(x, 6) for x in pocket], pockets=(dx + 1) * (dy + 1),
                pocket_basis=dict(clear_inset_mm=c, corner_radius_mm=rho, corner_delta_mm=delta,
                                  compartment_raw_mm=[px_raw, py_raw], floor_z_mm=H,
                                  height=('7u - 7 - 0.35 (a stacked bin\'s foot)' if lip else '7u - 7 (open top)')),
                seated_height_mm=v('plate_height_mm') + H * u - v('foot_height_mm') + (v('lip_height_mm') if lip else 0))


def socket_volume(rounded=True):
    """One baseplate cell's through cut (module doc)."""
    c, r = v('plate_cell_mm'), v('plate_corner_r_mm')
    b, vert, t = v('plate_profile_mm')
    H = v('plate_height_mm')
    clear = H - (b + vert + t)
    s0 = b + t                                           # 2.85
    return clear * rr_area(c, c, r, s0) + _int_area(c, c, r, s0, t) + vert * rr_area(c, c, r, t) + \
        _int_area(c, c, r, t, 0.0)


def plate_geometry(nx=1, ny=1, pad=(0.0, 0.0, 0.0, 0.0), rounded_corners=4):
    """pad = (x-, x+, y-, y+) mm of solid edge padding. rounded_corners: how many outer corners are rounded (4 for a
    whole plate; a tile's cut corners are square)."""
    P, H = v('plate_cell_mm'), v('plate_height_mm')
    nx, ny = int(nx), int(ny)
    if nx < 1 or ny < 1:
        raise ValueError('a baseplate needs nx, ny >= 1')
    pad = [float(x) for x in pad]
    if any(x < 0 for x in pad):
        raise ValueError('padding must be >= 0')
    W, D = P * nx + pad[0] + pad[1], P * ny + pad[2] + pad[3]
    outline = rr_area(W, D, v('plate_corner_r_mm'), 0.0, int(rounded_corners))
    vol = outline * H - nx * ny * socket_volume()
    return dict(kind='baseplate', nx=nx, ny=ny, pad_mm=pad, rounded_corners=int(rounded_corners),
                outer_mm=[W, D], height_mm=H, bbox_mm=[W, D, H], volume_mm3=vol,
                volume_parts_mm3=dict(outline_prism=outline * H, sockets=-nx * ny * socket_volume()))


# ---- rows -------------------------------------------------------------------------------------------------------------

def _rev(geo):
    keep = {k: geo[k] for k in ('kind', 'nx', 'ny', 'u', 'wall_mm', 'dividers_x', 'dividers_y', 'lip', 'magnets',
                                'pad_mm', 'rounded_corners') if k in geo}
    return hashlib.sha256(_j(dict(keep, version=VERSION)).encode()).hexdigest()[:12]


def _density(manager, material):
    from mech.custom.extrusion_rows import material_check
    mc = material_check(manager, material, ['fdm-print'], condition='')
    return mc['density'], mc['material'], mc['status']


def variant_fields(manager, geo, material='pla'):
    """The MechPartVariant fields of one generated bin / plate (written by gridfinity_part)."""
    rev = _rev(geo)
    name = 'gen-gridfinity-%s@%s~%s' % (geo['kind'], rev, material)
    mass, basis, why = -1.0, 'undetermined', 'no material named'
    if material:
        rho, mname, status = _density(manager, material)
        if rho:
            mass, basis = round(geo['volume_mm3'] * rho / 1e6, 3), 'derived'
            why = 'closed-form volume %.3f mm3 (families/gridfinity) x %s density %g kg/m3' % (geo['volume_mm3'],
                                                                                              mname, rho)
        else:
            why = '%s: %s' % (mname, status)
    code = '%dx%d' % (geo['nx'], geo['ny']) + ('x%d' % geo['u'] if geo['kind'] == 'bin' else '')
    dims = dict(bbox_mm=[round(x, 6) for x in geo['bbox_mm']], volume_mm3=round(geo['volume_mm3'], 3),
                grid_x=geo['nx'], grid_y=geo['ny'], generator=VERSION)
    for k in ('u', 'wall_mm', 'dividers_x', 'dividers_y', 'lip', 'magnets', 'pocket_mm', 'pockets', 'pad_mm',
              'rounded_corners', 'seated_height_mm'):
        if k in geo:
            dims[k] = geo[k]
    desig = 'Gridfinity %s %s (generated%s)' % (geo['kind'], code, '' if geo['kind'] != 'bin' else
                                                ', %s, wall %g, dividers %dx%d' % (
                                                    'lip' if geo['lip'] else 'no lip', geo['wall_mm'],
                                                    geo['dividers_x'], geo['dividers_y']))
    return dict(name=name, family_ref='gridfinity-%s-gen' % geo['kind'], size_key=code, designation=desig,
                axis_values_json=_j(dict(grid_x=geo['nx'], grid_y=geo['ny'], **({'height_u': geo['u']}
                                                                               if 'u' in geo else {}))),
                dims_json=_j(dims), length_mm=-1.0, mass_g=mass, mass_g_basis=basis, source_kind='generated',
                source_ref='gridfinity:%s' % geo['kind'], interfaces_json='[]', item_ref='', is_prior=True,
                provenance_id=PROV, notes=why + '; geometry generated from the cited table (families/gridfinity GF)')


def write_variant(manager, geo, material='pla'):
    from mech import mech_catalog_basis as catalog
    from mech.custom.library_rows import _all, _g, _persist, _put
    f = variant_fields(manager, geo, material)
    before = next((r for r in _all(manager, 'MechPartVariant') if _g(r, 'name') == f['name']), None)
    _put(manager, catalog.MechPartVariant, f)
    _persist(manager, 'mech-gridfinity-part')
    return f, before is None


def _jl(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        return json.loads(text) if text not in (None, '') else default
    except (TypeError, ValueError):
        return default


def _yes(x):
    return str(x).strip().lower() in ('yes', 'true', '1', 'y')


def gridfinity_part(manager, kind='bin', nx=1, ny=1, u=3, wall_mm='', dividers_x=0, dividers_y=0, lip='yes',
                    magnets='no', pad_json='', rounded_corners=4, material='pla', **_):
    """mech-gridfinity-part (module doc)."""
    try:
        if kind == 'bin':
            geo = bin_geometry(nx, ny, u, wall_mm, dividers_x, dividers_y, _yes(lip), _yes(magnets))
        elif kind == 'baseplate':
            pad = _jl(pad_json, [0, 0, 0, 0])
            geo = plate_geometry(nx, ny, pad, rounded_corners)
        else:
            return dict(ok=False, status=400, knob='kind', error="kind must be 'bin' or 'baseplate'")
    except (ValueError, TypeError) as e:
        return dict(ok=False, status=400, knob='parameters', error=str(e))
    f, created = write_variant(manager, geo, material or '')
    cl = builtin_clearance(0.0)
    return dict(ok=True, variant=f['name'], created=created, kind=kind, geometry=geo, mass_g=f['mass_g'],
                mass_g_basis=f['mass_g_basis'], bbox_mm=geo['bbox_mm'], volume_mm3=geo['volume_mm3'],
                pocket_mm=geo.get('pocket_mm'), notes=f['notes'], spec_gaps=SPEC_GAPS, clearance=cl,
                words='%s; %s' % (f['designation'], cl['words']))


# ---- the source rows and families (seeded by mech_gridfinity_seed) ------------------------------------------------------

SOURCES = [
    dict(name=S2B, display_name='gridfinity-rebuilt-910e22d / src/core/gridfinity-baseplate.scad',
         url='https://github.com/kennetek/gridfinity-rebuilt-openscad/blob/910e22d8607fd7f5f51ad5e5cbc5287a76810bfd/'
             'src/core/gridfinity-baseplate.scad',
         commit='910e22d8607fd7f5f51ad5e5cbc5287a76810bfd', path='',
         sha256='88c6c00d9ce11c2035b614000877ff826940b65323a4cf46abdeba2eb831d9b4', bytes=-1, fetched=FETCHED,
         license_spdx='MIT', license_url='custom/upstream/gridfinity-rebuilt-910e22d/LICENSE',
         license_statement='LICENSE at commit 910e22d, fetched 2026-11-29: "MIT License  Copyright (c) 2023 Kenneth '
                           'Hodson" (sha256 799eab97e99096cf4b731f3f7679c5f95e2fc085bd95d7b8b8949c2d40da5080, equal to '
                           'the LICENSE held beside standard.scad)',
         verification_method='file', rows_imported=len([k for k, x in GF.items() if S2B in x[1]]),
         rows_rejected_json='[]', is_prior=True, provenance_id=PROV,
         notes='Licence obligations: attribution (keep the MIT copyright and permission notice); permissive, no '
               'copyleft. Constants read: BASEPLATE_DIMENSIONS, BASEPLATE_HEIGHT = 5, BASEPLATE_OUTER_DIAMETER = 8, '
               '_BASEPLATE_PROFILE (0.7 / 1.8 / 2.15) and the through cutter (_baseplate_cutter_polygon). Fetched to '
               'a scratch directory, not stored (sha256 only). standard.scad (DimensionSource '
               'gridfinity-rebuilt:standard.scad) was fetched again at the default branch on 2026-11-29: same commit '
               '910e22d, same sha256 6beb251d... as the held copy.'),
]


def family_rows():
    table = {k: dict(value=x[0], sources=x[1], words=x[2]) for k, x in GF.items()}
    common = dict(category='storage', archetype_ref='at-gridfinity-bin', standard='Gridfinity (gridfinity-rebuilt-openscad 910e22d, MIT)',
                  standard_url='https://github.com/kennetek/gridfinity-rebuilt-openscad', length_rule_json='{"kind": "none"}',
                  interfaces_json='[]', generator='mech.custom.families.gridfinity', generator_version=VERSION,
                  dimension_source_ref=S2, material_default_ids_json='["pla"]', material_alternative_ids_json='[]',
                  material_legacy_ids_json='[]', is_prior=True, provenance_id=PROV,
                  dimension_table_json=_j(table))
    return [
        dict(common, name='gridfinity-bin-gen', display_name='Gridfinity bin (generated, printed)',
             variant_axes_json='["grid_x", "grid_y", "height_u"]', size_key_rule='<grid_x>x<grid_y>x<height_u>',
             notes='Generated by families/gridfinity from the cited table (every key lists its sources); wall, '
                   'dividers, lip and magnet holes are parameters. Spec gaps: ' + '; '.join(SPEC_GAPS)),
        dict(common, name='gridfinity-baseplate-gen', display_name='Gridfinity baseplate (generated, printed)',
             variant_axes_json='["grid_x", "grid_y"]', size_key_rule='<grid_x>x<grid_y>',
             notes='Open-frame baseplate, height 5 (S2), optional solid edge padding to fill a non-multiple space; '
                   'tiles are cut on cell lines (square cut corners). The catalogue family gridfinity-baseplate '
                   '(mxc-1) holds a thickness of 4.75 (the foot height) for its thin plate: not this design.'),
    ]
