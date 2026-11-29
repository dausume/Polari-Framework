"""
@module mech.custom.gridfinity_layout

Gridfinity inside a shelf space (Dustin 2026-11-29: shelves are defined reusably "and within those shelves we would
likely embed gridfinity subdividers for the specific parts"). Two analyses, seeded in mech_gridfinity_seed; the parts
come from families/gridfinity (the cited table, the generated geometry, the closed-form volumes).

mech-gridfinity-layout  gridfinity_layout(manager, assembly='', space=0, mode='auto', floor_json='', capability='',
                                          material='pla', fit_clearance_mm=0, pad='fill', lip='yes',
                                          panel='', safety_factor=2.0, deflection_ratio=200)
  THE FLOOR. From an assembly's layout['interior'] (furniture_units.regenerate: the generated bodies; per shelf space
  for a shelf unit) or given directly (floor_json {size_mm: [X, Y], clear_height_mm, opening_height_mm (optional)}).
    mode 'well'   the baseplate sits IN the floor well (three-way cubby: 180 x 140 inside the rails): the floor is the
                  well's plan, the plate rests on the well bottom (the floor panel)
    mode 'flat'   the baseplate rests on the clear box floor (bracket cubby, shelf tiles). Where a floor well lies
                  under the clear box, a flat plate SPANS the well: it is reported unsupported over the well and the
                  floor check is not made (the load goes to the rails, not the panel)
    mode 'auto'   'well' when the interior has a floor well, else 'flat'
  CELLS n = floor((side - 2 x fit_clearance) / 42) per axis (fit_clearance_mm: an uncited EXTRA print allowance per side
  between the plate and the floor edges, 0 by default = no extra allowance beyond the standard's own clearance); the
  leftover m = side - 42 n; margins m / 2 each side; pad='fill' turns the leftover less the clearance into solid edge
  padding on the plate (each side (m - 2 c) / 2), pad='none' leaves it as margin.
  CLEARANCE (reported, nothing adjusted): bin to plate is the standard's own, families/gridfinity.builtin_clearance
  from the cited profiles: 0.25 per side at the plate top and the vertical walls (the 0.5 gap), 0 on both 45 deg faces
  (foot and socket chamfers coincide: the bin is located by them), 0.35 tapering to 0 at the bottom; foot 4.75 against
  a socket profile 4.65 + 0.35 = 5. fit_clearance_mm does not change the socket; it applies plate to floor only.
  HEIGHT UNITS, two checks, the smaller governs (both reported):
    seated   the bin on the plate: 7u + 4.65 (with lip; 7u + 0.25 without) above the plate support must stay under
             the clear box top (families/gridfinity: seated height, conservative by up to 0.25)
    entry    ASSUMPTION CHECKED: the bin is carried in level through the entry opening with its bottom at
             max(opening bottom, plate top), then lowered into the sockets: 7u + 4.4 (lip) <= opening top - that
             carry height. Loading tilted from the front is NOT checked (it may allow a taller bin; not claimed).
    With no opening (floor_json without opening_height_mm) only the seated check is made, named.
  PRINT. The whole plate (gen-gridfinity-baseplate) through mech-part-feasibility (by name) on `capability` in PLA;
  when it does not fit, the fewest tiles tx x ty (cut on cell lines, cells split as evenly as possible, the padding on
  the edge tiles, cut corners square) whose every distinct tile passes; each tile is a variant row. No capability ->
  the print check is a named gap.
  MASS. The plate's mass = sum of the tiles (closed-form volume x core density).

mech-gridfinity-fill  gridfinity_fill(manager, layout_json='' | the layout parameters above, parts_json,
                                      capability, profile='dustin', heights_json='', rate_g_per_h_json='')
  parts_json: [{name, l_mm, w_mm, h_mm, count, mass_g, upright_only?, bulk?, packing_fraction?}] - INPUTS (typical
  figures given by the caller, not catalogue facts). A bulk item (screws) is counted by pocket volume only with a
  stated packing_fraction (an UNCITED knob): count = floor(pocket volume x fraction / item box volume); without one
  it is skipped and named.
  BIN CHOICE per part kind from a small ordered set (STANDARD_FOOTPRINTS x the heights 3 / 6 / 9 / 12 u up to the
  layout's height units): items per bin = mech-stowage-count (by name) on the bin's pocket box (loaded from the top: no
  entry opening); the choice minimises the grid cells used (bins x cells), then the height, then the footprint order.
  SHARING: two kinds that each need a single bin share one bin with one divider (1 x 0 or 0 x 1) when some standard
  bin holds each kind's whole count in its own compartment and uses fewer cells than the two bins did (greedy, in
  input order). The shared bins are placed first.
  PACKING: then each kind in the caller's order, one bin at a time: among its candidate sizes the one with the fewest
  cells per item stored (cells / min(per bin, items left)), then the lower height, that still finds room is placed at
  the first free cell scanning rows from the front-left (each bin tried as given, then turned); what finds no room
  is reported with the count left. The caller's order is the priority. NOT OPTIMAL: the result is a feasible layout,
  not a maximum.
  MASS: parts placed + bins + baseplate, against the floor's allowable uniform load from mech-panel-load-check (by
  name; its gaps kept, creep included); a shelf space spread over several tiles shares the load by plan overlap and
  every tile is checked. Over the allowable -> verdict 'fail' with both numbers.
  COST / TIME: the plate tiles and bins are written as one MechAssembly ('gf-fill@<rev>', kind generic, no joints:
  the bins are seated by gravity in the sockets) and mech-bom-cost (by name) prices it: printed mass x the filament
  price, print hours by its rate lookup. Nothing of bom_cost is copied.
"""
import hashlib
import json
import math

from polariNoCode.analysis_calls import call_analysis

from mech.custom.families import gridfinity as gf

#: the standard bin footprints tried, in order (our small set, not a Gridfinity rule)
STANDARD_FOOTPRINTS = ((1, 1), (2, 1), (1, 2), (2, 2), (3, 1), (1, 3), (3, 2), (2, 3), (3, 3), (4, 2), (2, 4), (4, 4))
#: the standard heights tried (u), capped at the layout's height units
STANDARD_HEIGHTS = (3, 6, 9, 12)


def _jl(text, default):
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text) if text not in (None, '') else default
    except (TypeError, ValueError):
        return default


def _yes(x):
    return str(x).strip().lower() in ('yes', 'true', '1', 'y')


def _f(x, nd=4):
    return None if x is None else round(float(x), nd)


def _call(manager, name, **params):
    return call_analysis(manager, name, params)


# ---- the floor -------------------------------------------------------------------------------------------------------

def _floor_from_interior(it, mode):
    """-> (floor dict, gaps) from one space of layout['interior'] (module doc: THE FLOOR)."""
    gaps = []
    cb, op, well = it.get('clear_box'), it.get('opening'), it.get('floor_well')
    if cb is None:
        return None, ['no clear box in the interior']
    P = gf.v('pitch_mm')
    if well and min(well['size'][0], well['size'][1]) < P:
        # narrower than one cell (e.g. the 1 mm seam between shelf tiles): not a place for a plate; a flat plate
        # bridges it
        gaps.append('the floor well %g x %g x %g under the clear box is narrower than one %g mm cell (a seam / gap): '
                    'not used as a well; a flat plate bridges it' % (well['size'][0], well['size'][1],
                                                                     well['size'][2], P))
        well = None
    if mode == 'auto':
        mode = 'well' if well else 'flat'
    top = cb['hi'][2]
    opening = None
    if op:
        opening = dict(width_mm=op['width_mm'], height_mm=op['height_mm'], z_mm=list(op['z_mm']))
    if mode == 'well':
        if not well:
            return None, ['mode well: this interior has no floor well (use mode flat)']
        inside = all(well['lo'][a] >= cb['lo'][a] - 1e-6 and well['hi'][a] <= cb['hi'][a] + 1e-6 for a in (0, 1))
        if not inside:
            gaps.append('the well plan is not inside the clear box plan: bins rising out of the well are limited '
                        'to the well plan (taken)')
        fl = dict(mode='well', size_mm=[well['size'][0], well['size'][1]], support_z_mm=well['lo'][2],
                  lo_mm=[well['lo'][0], well['lo'][1]], top_z_mm=top, opening=opening, supported=True,
                  support_words='the plate rests on the well bottom (%s)' % ', '.join(well['bounded_by']['-z']),
                  well_depth_mm=well['size'][2], bounded_by=well['bounded_by'])
    else:
        fl = dict(mode='flat', size_mm=[cb['size'][0], cb['size'][1]], support_z_mm=cb['lo'][2],
                  lo_mm=[cb['lo'][0], cb['lo'][1]], top_z_mm=top, opening=opening, supported=True,
                  support_words='the plate rests on the clear box floor (%s)' % ', '.join(cb['bounded_by']['-z']),
                  bounded_by=cb['bounded_by'])
        if well:
            fl['supported'] = False
            fl['support_words'] = ('the plate spans the %g x %g floor well under the clear box: held only where it '
                                   'crosses %s, unsupported over the well (not recommended; the floor check is not '
                                   'made: the load goes to the rails)' % (well['size'][0], well['size'][1],
                                                                          ', '.join(cb['bounded_by']['-z'])))
            gaps.append(fl['support_words'])
    return fl, gaps


def resolve_floor(manager, assembly='', space=0, mode='auto', floor_json=''):
    """-> (floor, gaps, regenerated result or None) or (None, error, None)."""
    mode = str(mode or 'auto').strip()
    if mode not in ('auto', 'well', 'flat'):
        return None, "mode must be 'auto', 'well' or 'flat'", None
    if assembly:
        from mech.custom.furniture_units import regenerate
        res = regenerate(manager, assembly)
        if not res.get('ok'):
            return None, res.get('error'), None
        it = res['layout'].get('interior') or {}
        if 'spaces' in it:
            sp = [s for s in it['spaces'] if int(s.get('space', -1)) == int(space)]
            if not sp:
                return None, 'no shelf space %s (held: %s)' % (space, [s.get('space') for s in it['spaces']]), None
            it = sp[0]
        fl, gaps = _floor_from_interior(it, mode)
        if fl is None:
            return None, '; '.join(gaps), None
        fl.update(source='layout.interior of %s%s (searched among the generated bodies)' % (
            assembly, '' if 'spaces' not in (res['layout'].get('interior') or {}) else ', space %s' % space),
            assembly=assembly, space=int(space), kind=res.get('generator') or '')
        return fl, gaps, res
    fj = _jl(floor_json, None)
    if not isinstance(fj, dict) or 'size_mm' not in fj or 'clear_height_mm' not in fj:
        return None, 'give an assembly or floor_json {size_mm: [X, Y], clear_height_mm, opening_height_mm}', None
    X, Y = (float(x) for x in fj['size_mm'][:2])
    Z = float(fj['clear_height_mm'])
    oh = fj.get('opening_height_mm')
    fl = dict(mode='given', size_mm=[X, Y], support_z_mm=0.0, lo_mm=[0.0, 0.0], top_z_mm=Z,
              opening=None if oh is None else dict(width_mm=X, height_mm=float(oh), z_mm=[0.0, float(oh)]),
              supported=True, support_words='given floor', source='floor_json (given)', assembly='', space=0)
    gaps = [] if oh is not None else ['no entry opening given: only the seated height is checked']
    gaps.append('no assembly: the floor load is not checked')
    return fl, gaps, None


def cells_and_margins(size, clearance=0.0, pad='fill'):
    P = gf.v('pitch_mm')
    out = []
    for side in size:
        n = int(math.floor((side - 2 * clearance) / P + 1e-9))
        left = side - P * n
        padding = max(0.0, (left - 2 * clearance) / 2.0) if pad == 'fill' else 0.0
        out.append(dict(side_mm=side, cells=n, leftover_mm=round(left, 6), margin_each_side_mm=round(left / 2.0, 6),
                        padding_each_side_mm=round(padding, 6),
                        gap_each_side_mm=round(left / 2.0 - padding, 6)))
    return out


def height_units(floor, lip=True):
    """(u_max, detail) by the seated and the entry checks (module doc)."""
    H = gf.v('height_unit_mm')
    lip_h = gf.v('lip_height_mm') if lip else 0.0
    plate_h = gf.v('plate_height_mm')
    foot = gf.v('foot_height_mm')
    support = floor['support_z_mm']
    room = floor['top_z_mm'] - support
    # seated: plate_h + (7u - foot) + lip <= room
    u_seated = int(math.floor((room - plate_h + foot - lip_h) / H + 1e-9))
    det = dict(seated=dict(u=u_seated, room_mm=_f(room), rule='%g + (7u - %g) + %g <= %g' % (plate_h, foot, lip_h,
                                                                                             room)))
    u = u_seated
    op = floor.get('opening')
    if op:
        carry = max(op['z_mm'][0], support + plate_h)
        avail = op['z_mm'][1] - carry
        u_entry = int(math.floor((avail - lip_h) / H + 1e-9))
        det['entry'] = dict(u=u_entry, carry_z_mm=_f(carry), opening_top_z_mm=_f(op['z_mm'][1]), room_mm=_f(avail),
                            rule='7u + %g <= opening top %g - carry height %g (the bin carried level over the plate, '
                                 'then lowered); tilted loading not checked' % (lip_h, op['z_mm'][1], carry))
        u = min(u, u_entry)
        det['governs'] = 'entry' if u_entry < u_seated else ('seated' if u_seated < u_entry else 'both')
    else:
        det['entry'] = None
        det['governs'] = 'seated (no opening given)'
    return max(u, 0), det


def _split(n, k):
    base, extra = divmod(n, k)
    return [base + 1] * extra + [base] * (k - extra)


def tile_plan(nx, ny, pad, tx, ty):
    """tiles [{i, j, nx, ny, pad (x-, x+, y-, y+), rounded_corners, x0_cell, y0_cell}] for a tx x ty split."""
    xs, ys = _split(nx, tx), _split(ny, ty)
    tiles = []
    y0 = 0
    for j, cy in enumerate(ys):
        x0 = 0
        for i, cx in enumerate(xs):
            p = (pad[0] if i == 0 else 0.0, pad[1] if i == tx - 1 else 0.0,
                 pad[2] if j == 0 else 0.0, pad[3] if j == ty - 1 else 0.0)
            rc = sum(1 for a, b in ((i == 0, j == 0), (i == tx - 1, j == 0), (i == 0, j == ty - 1),
                                    (i == tx - 1, j == ty - 1)) if a and b)
            tiles.append(dict(i=i, j=j, nx=cx, ny=cy, pad=p, rounded_corners=rc, x0_cell=x0, y0_cell=y0))
            x0 += cx
        y0 += cy
    return tiles


def _feasible(manager, variant, material, capability):
    f = _call(manager, 'mech-part-feasibility', variant=variant, material=material, capability=capability)
    ok = bool(f.get('ok')) and f.get('verdict') == 'feasible'
    return ok, f


def plan_print(manager, nx, ny, pad, capability, material, max_tiles=64):
    """The fewest tiles that each print in one piece (module doc: PRINT)."""
    gaps = []
    if not capability:
        whole = gf.plate_geometry(nx, ny, pad, 4)
        return dict(capability='', verdict='not-evaluated', tiles=None, whole_bbox_mm=whole['bbox_mm'],
                    gaps=['no capability given: the print check is not made (knob: capability)']), whole
    cache = {}
    tried = []
    combos = sorted(((tx, ty) for tx in range(1, nx + 1) for ty in range(1, ny + 1) if tx * ty <= max_tiles),
                    key=lambda c: (c[0] * c[1], abs(c[0] - c[1]), c))
    for tx, ty in combos:
        tiles = tile_plan(nx, ny, pad, tx, ty)
        all_ok, verdicts = True, []
        for t in tiles:
            key = (t['nx'], t['ny'], t['pad'], t['rounded_corners'])
            if key not in cache:
                geo = gf.plate_geometry(t['nx'], t['ny'], t['pad'], t['rounded_corners'])
                fields, _created = gf.write_variant(manager, geo, material)
                ok, f = _feasible(manager, fields['name'], material, capability)
                cache[key] = (ok, f, fields, geo)
            ok, f, fields, geo = cache[key]
            verdicts.append(dict(tile='%d,%d' % (t['i'], t['j']), variant=fields['name'], ok=ok,
                                 verdict=f.get('verdict'), grade=f.get('grade'), bbox_mm=geo['bbox_mm']))
            all_ok = all_ok and ok
            if not ok and f.get('verdict') == 'undetermined':
                gaps.append('tile %s on %s: undetermined (%s)' % (fields['name'], capability,
                                                                  '; '.join(map(str, f.get('gaps') or []))[:300]))
        tried.append(dict(split=[tx, ty], ok=all_ok))
        if all_ok:
            out = []
            for t, vd in zip(tiles, verdicts):
                ok, f, fields, geo = cache[(t['nx'], t['ny'], t['pad'], t['rounded_corners'])]
                out.append(dict(t, variant=fields['name'], bbox_mm=geo['bbox_mm'], mass_g=fields['mass_g'],
                                volume_mm3=geo['volume_mm3'], verdict=vd['verdict'], grade=vd['grade'],
                                how=(f.get('checks') or {}).get('envelope', {}).get('fits')))
            return dict(capability=capability, verdict='one piece' if tx * ty == 1 else 'split',
                        split=[tx, ty], tiles=out, tried=tried[-5:], gaps=gaps), None
    return dict(capability=capability, verdict='not printable in up to %d tiles' % max_tiles, tiles=None,
                tried=tried[-5:], gaps=gaps + ['no tile split up to %d tiles passes on %s' % (max_tiles, capability)]), \
        None


def _floor_panels(res, floor, plate_rect):
    """[(panel occurrence, share 0..1)] under the plate: 'bottom' for a cubby, the tiles of the level for a shelf."""
    sups = (res.get('layout') or {}).get('panel_supports') or {}
    if res.get('generator') == 'cubby' or 'bottom' in sups:
        return [('bottom', 1.0)] if 'bottom' in sups else []
    li = floor.get('space', 0)
    (x0, y0), (x1, y1) = plate_rect
    out = []
    for occ, s in sorted(sups.items()):
        if not occ.startswith('tile-%d-' % li):
            continue
        ox = max(0.0, min(x1, s['hi'][0]) - max(x0, s['lo'][0]))
        oy = max(0.0, min(y1, s['hi'][1]) - max(y0, s['lo'][1]))
        if ox * oy > 0:
            out.append((occ, ox * oy))
    tot = sum(a for _o, a in out)
    # the plate bridges the seams between tiles: the load is shared by the tile area under it (normalised)
    return [(o, a / tot) for o, a in out] if tot > 0 else []


def gridfinity_layout(manager, assembly='', space=0, mode='auto', floor_json='', capability='', material='pla',
                      fit_clearance_mm=0.0, pad='fill', lip='yes', **_):
    """mech-gridfinity-layout (module doc)."""
    fl, gaps, res = resolve_floor(manager, str(assembly or '').strip(), space, mode, floor_json)
    if fl is None:
        return dict(ok=False, status=400, knob='assembly / floor_json / mode / space', error=gaps)
    try:
        clr = float(fit_clearance_mm or 0.0)
    except (TypeError, ValueError):
        return dict(ok=False, status=400, knob='fit_clearance_mm', error='not a number')
    pad = str(pad or 'fill').strip()
    if pad not in ('fill', 'none'):
        return dict(ok=False, status=400, knob='pad', error="pad must be 'fill' or 'none'")
    lip_b = _yes(lip)
    cx, cy = cells_and_margins(fl['size_mm'], clr, pad)
    nx, ny = cx['cells'], cy['cells']
    knobs = []
    clearance = gf.builtin_clearance(clr)
    if clr:
        knobs.append('fit_clearance_mm = %g (uncited extra print allowance per side, plate to floor edges; the bins '
                     'keep the standard\'s own clearance in the sockets)' % clr)
    else:
        gaps.append('fit_clearance_mm = 0: no extra allowance beyond the standard\'s own clearance. The bins have the '
                    'standard\'s clearance in their sockets (0.25 per side at the walls, 0 on the 45 deg faces: '
                    'see clearance); the padded plate itself meets the floor edges with no allowance (a print may '
                    'need one: knob fit_clearance_mm)')
    if nx < 1 or ny < 1:
        return dict(ok=True, floor=fl, cells=[nx, ny], x=cx, y=cy, fits=False, height_units=0, lip=lip_b,
                    baseplate=None, print=None, knobs=knobs, gaps=gaps + [
                        'the floor %g x %g holds no 42 mm cell' % tuple(fl['size_mm'])], words='no Gridfinity cell fits')
    padv = (cx['padding_each_side_mm'], cx['padding_each_side_mm'], cy['padding_each_side_mm'],
            cy['padding_each_side_mm'])
    u_max, hdet = height_units(fl, lip_b)
    whole = gf.plate_geometry(nx, ny, padv, 4)
    pr, _ = plan_print(manager, nx, ny, padv, str(capability or '').strip(), material)
    gaps.extend(pr.get('gaps') or [])
    if pr.get('tiles'):
        plate_mass = round(sum(t['mass_g'] for t in pr['tiles']), 3)
        mass_basis = 'sum of the %d tile variants (closed-form volume x core density)' % len(pr['tiles'])
    else:
        f, _c = gf.write_variant(manager, whole, material)
        plate_mass = f['mass_g']
        mass_basis = 'the whole plate variant %s (closed-form volume x core density)' % f['name']
    x0 = fl['lo_mm'][0] + cx['gap_each_side_mm']
    y0 = fl['lo_mm'][1] + cy['gap_each_side_mm']
    plate_rect = [[round(x0, 6), round(y0, 6)], [round(x0 + whole['outer_mm'][0], 6), round(y0 + whole['outer_mm'][1], 6)]]
    grid_origin = [round(x0 + padv[0], 6), round(y0 + padv[2], 6)]
    words = ('%s floor %g x %g (%s): %d x %d cells (%g x %g), leftover %g / %g mm (margins %g / %g each side, padding '
             '%g / %g); %d height units (%s); baseplate %g x %g x %g, %.1f g %s; print: %s' % (
                 fl['mode'], fl['size_mm'][0], fl['size_mm'][1], fl.get('source', ''), nx, ny, 42 * nx, 42 * ny,
                 cx['leftover_mm'], cy['leftover_mm'], cx['margin_each_side_mm'], cy['margin_each_side_mm'],
                 cx['padding_each_side_mm'], cy['padding_each_side_mm'], u_max, hdet['governs'],
                 whole['outer_mm'][0], whole['outer_mm'][1], whole['height_mm'], plate_mass, material,
                 pr['verdict'] + ('' if not pr.get('split') else ' %d x %d tiles' % tuple(pr['split']))))
    words += ('; clearance: bin to plate the standard\'s own, %g per side at the walls and 0 on the 45 deg faces; '
              'extra allowance fit_clearance_mm %s; plate to floor %g per side' % (
                  clearance['lateral_per_side_at_walls_mm'], 'none set' if not clr else '%g' % clr, clr))
    return dict(ok=True, floor=fl, x=cx, y=cy, cells=[nx, ny], height_units=u_max, height_detail=hdet,
                lip=lip_b, baseplate=dict(outer_mm=whole['outer_mm'], height_mm=whole['height_mm'], pad_mm=list(padv),
                                          volume_mm3=round(whole['volume_mm3'], 3), mass_g=plate_mass,
                                          mass_basis=mass_basis, material=material, plate_rect_mm=plate_rect,
                                          grid_origin_mm=grid_origin,
                                          clearance=dict(
                                              bin_to_plate_per_side_at_walls_mm=clearance['lateral_per_side_at_walls_mm'],
                                              bin_to_plate_on_chamfers_mm=clearance['lateral_per_side_on_chamfers_mm'],
                                              extra_fit_clearance_mm=clr, plate_to_floor_per_side_mm=clr,
                                              basis='the standard\'s own (families/gridfinity.builtin_clearance, cited '
                                                    'constants) + the extra allowance fit_clearance_mm')),
                print=pr, knobs=knobs, gaps=gaps, spec_gaps=gf.SPEC_GAPS, fits=u_max >= 2, clearance=clearance,
                parameters=dict(assembly=assembly, space=int(space), mode=mode, floor_json=floor_json,
                                capability=capability, material=material, fit_clearance_mm=clr, pad=pad,
                                lip='yes' if lip_b else 'no'),
                words=words)


# ---- the fill --------------------------------------------------------------------------------------------------------

def _pocket_count(manager, pocket, item, pf=None):
    """(count per pocket, how) - mech-stowage-count on the pocket box; bulk by volume with a packing fraction."""
    if item.get('bulk'):
        if pf is None:
            return 0, 'bulk item without packing_fraction: skipped'
        vi = float(item['l_mm']) * float(item['w_mm']) * float(item['h_mm'])
        n = int(math.floor(pocket[0] * pocket[1] * pocket[2] * pf / vi + 1e-9))
        return n, 'bulk: floor(pocket volume x %g / item box volume) (packing fraction an uncited knob)' % pf
    it = {k: item[k] for k in ('name', 'l_mm', 'w_mm', 'h_mm', 'upright_only') if k in item}
    r = _call(manager, 'mech-stowage-count', item_json=json.dumps(it), interior_json=json.dumps(
        dict(size_mm=[float(x) for x in pocket])))
    if not r.get('ok'):
        return 0, 'mech-stowage-count refused: %s' % r.get('error')
    return int(r['count']), 'mech-stowage-count: %s' % r.get('words', '')


def _bin(nx, ny, u, lip, dx=0, dy=0):
    return gf.bin_geometry(nx, ny, u, None, dx, dy, lip, False)


def choose_bin(manager, item, NX, NY, heights, lip, cache):
    """The standard bin for one kind (module doc: BIN CHOICE) or None with the reason."""
    pf = item.get('packing_fraction')
    best = None
    tried = 0
    cands = []
    for k, (fx, fy) in enumerate(STANDARD_FOOTPRINTS):
        if not ((fx <= NX and fy <= NY) or (fy <= NX and fx <= NY)):
            continue
        for u in heights:
            key = (item['name'], fx, fy, u, 0, 0)
            if key not in cache:
                geo = _bin(fx, fy, u, lip)
                cache[key] = (_pocket_count(manager, geo['pocket_mm'], item, pf), geo)
            (n, how), geo = cache[key]
            tried += 1
            if n < 1:
                continue
            bins = int(math.ceil(item['count'] / float(n)))
            score = (bins * fx * fy, u, k)
            cand = dict(score=score, nx=fx, ny=fy, u=u, per_bin=n, bins=bins, how=how, pocket_mm=geo['pocket_mm'],
                        dividers=[0, 0], kinds=[item['name']], order=k)
            cands.append(cand)
            if best is None or score < best['score']:
                best = cand
    return best, tried, cands


def share_pass(manager, chosen, items, NX, NY, heights, lip, cache):
    """Merge pairs of single-bin kinds into one bin with one divider when that uses fewer cells (module doc)."""
    merged = []
    single = [n for n in chosen if chosen[n] and chosen[n]['bins'] == 1]
    used = set()
    for a_i, a in enumerate(single):
        if a in used:
            continue
        for b in single[a_i + 1:]:
            if b in used:
                continue
            ia, ib = items[a], items[b]
            cells_now = chosen[a]['score'][0] + chosen[b]['score'][0]
            best = None
            for k, (fx, fy) in enumerate(STANDARD_FOOTPRINTS):
                if not ((fx <= NX and fy <= NY) or (fy <= NX and fx <= NY)) or fx * fy >= cells_now:
                    continue
                for u in heights:
                    for dx, dy in ((1, 0), (0, 1)):
                        try:
                            geo = _bin(fx, fy, u, lip, dx, dy)
                        except ValueError:
                            continue
                        ok = True
                        counts = []
                        for it in (ia, ib):
                            key = (it['name'], fx, fy, u, dx, dy)
                            if key not in cache:
                                cache[key] = (_pocket_count(manager, geo['pocket_mm'], it, it.get('packing_fraction')),
                                              geo)
                            n = cache[key][0][0]
                            counts.append(n)
                            ok = ok and n >= it['count']
                        if ok:
                            score = (fx * fy, u, k, dx)
                            if best is None or score < best['score']:
                                best = dict(score=score, nx=fx, ny=fy, u=u, dividers=[dx, dy], per_bin=counts,
                                            bins=1, pocket_mm=geo['pocket_mm'], kinds=[a, b],
                                            how='shared: one compartment per kind (mech-stowage-count per '
                                                'compartment)')
            if best is not None:
                merged.append(best)
                used.update((a, b))
                break
    return merged, used


class Grid:
    """The cell grid: first fit scanning rows from the front-left cell (y, then x), each bin as given then turned."""

    def __init__(self, NX, NY):
        self.NX, self.NY = NX, NY
        self.occ = [[False] * NX for _ in range(NY)]

    def free(self, x, y, w, d):
        return x + w <= self.NX and y + d <= self.NY and all(not self.occ[j][i] for j in range(y, y + d)
                                                             for i in range(x, x + w))

    def first_fit(self, nx, ny):
        for y in range(self.NY):
            for x in range(self.NX):
                for w, d, turned in ((nx, ny, False), (ny, nx, True)):
                    if self.free(x, y, w, d):
                        return x, y, w, d, turned
        return None

    def take(self, spot):
        x, y, w, d, _t = spot
        for j in range(y, y + d):
            for i in range(x, x + w):
                self.occ[j][i] = True

    def free_cells(self):
        return sum(1 for row in self.occ for c in row if not c)


def gridfinity_fill(manager, layout_json='', parts_json='', capability='', profile='dustin', heights_json='',
                    rate_g_per_h_json='', panel='', safety_factor=2.0, deflection_ratio=200.0, **lp):
    """mech-gridfinity-fill (module doc)."""
    lay = _jl(layout_json, None)
    if not isinstance(lay, dict) or 'cells' not in lay:
        lp = {k: v for k, v in lp.items() if k in ('assembly', 'space', 'mode', 'floor_json', 'material',
                                                   'fit_clearance_mm', 'pad', 'lip')}
        lay = gridfinity_layout(manager, capability=capability, **lp)
        if not lay.get('ok'):
            return lay
    parts = _jl(parts_json, None)
    if not isinstance(parts, list) or not parts:
        return dict(ok=False, status=400, knob='parts_json', error='parts_json: a list of {name, l_mm, w_mm, h_mm, '
                                                                   'count, mass_g}')
    NX, NY = lay['cells']
    if not lay.get('baseplate') or NX < 1 or NY < 1:
        return dict(ok=True, layout=lay, bins=[], did_not_fit=[dict(name=p.get('name'), count=p.get('count'),
                                                                    why='no Gridfinity cell fits this floor')
                                                               for p in parts], skipped=[], stored={},
                    mass=None, floor=None, cost=None, gaps=list(lay.get('gaps') or []), words='no Gridfinity cell fits')
    lip = bool(lay.get('lip', True))
    u_max = int(lay['height_units'])
    hs = _jl(heights_json, None) or [h for h in STANDARD_HEIGHTS if h <= u_max]
    if not hs and u_max >= 2:
        hs = [u_max]
    hs = sorted(int(h) for h in hs if 2 <= int(h) <= u_max)
    gaps, knobs = list(lay.get('gaps') or []), list(lay.get('knobs') or [])
    items, chosen, notfit, skipped = {}, {}, [], []
    cands_of = {}
    cache = {}
    for p in parts:
        if any(k not in p for k in ('name', 'l_mm', 'w_mm', 'h_mm', 'count')):
            return dict(ok=False, status=400, knob='parts_json', error='each part needs name, l_mm, w_mm, h_mm, count')
        it = dict(p, count=int(p['count']), input=True)
        items[it['name']] = it
        if it.get('bulk') and it.get('packing_fraction') is None:
            skipped.append(dict(name=it['name'], count=it['count'], why='bulk item: no packing_fraction given (an '
                                                                       'uncited knob), so not counted'))
            chosen[it['name']] = None
            continue
        if it.get('bulk'):
            knobs.append('%s: packing_fraction %g (uncited knob)' % (it['name'], float(it['packing_fraction'])))
        best, tried, cands_of[it['name']] = choose_bin(manager, it, NX, NY, hs, lip, cache) if hs else (None, 0, [])
        chosen[it['name']] = best
        if best is None:
            notfit.append(dict(name=it['name'], count=it['count'], box_mm=[it['l_mm'], it['w_mm'], it['h_mm']],
                               why='no standard bin up to %s within %d x %d cells and %s u holds one (%d sizes tried)'
                                   % (STANDARD_FOOTPRINTS[-1], NX, NY, max(hs) if hs else u_max, tried)))
    merged, used = share_pass(manager, chosen, items, NX, NY, hs, lip, cache)
    grid = Grid(NX, NY)
    placed, missed = [], []

    def put(spot, nx, ny, u, dividers, contents, how, pocket):
        grid.take(spot)
        x, y, w, d, turned = spot
        placed.append(dict(nx=nx, ny=ny, u=u, dividers=dividers, contents=contents, how=how, pocket_mm=pocket,
                           cell=[x, y], footprint_cells=[w, d], turned=turned))

    for c in merged:                                     # the shared bins first (each saves cells)
        spot = grid.first_fit(c['nx'], c['ny'])
        contents = [dict(kind=k, count=items[k]['count'], per_pocket=n, compartment=i)
                    for i, (k, n) in enumerate(zip(c['kinds'], c['per_bin']))]
        if spot is None:
            missed.append(dict(nx=c['nx'], ny=c['ny'], u=c['u'], contents=contents))
        else:
            put(spot, c['nx'], c['ny'], c['u'], c['dividers'], contents, c['how'], c['pocket_mm'])
    for name in items:                                   # then each kind in the caller's order
        if chosen.get(name) is None or name in used:
            continue
        left = items[name]['count']
        while left > 0:
            opts = sorted(cands_of[name], key=lambda c: (c['nx'] * c['ny'] / float(min(c['per_bin'], left)), c['u'],
                                                        c['order']))
            hit = None
            for c in opts:
                spot = grid.first_fit(c['nx'], c['ny'])
                if spot is not None:
                    hit = (c, spot)
                    break
            if hit is None:
                notfit.append(dict(name=name, count=left, box_mm=None,
                                   why='no free room for any bin that holds it (%d of %d cells free)' % (
                                       grid.free_cells(), NX * NY)))
                break
            c, spot = hit
            n = min(c['per_bin'], left)
            left -= n
            put(spot, c['nx'], c['ny'], c['u'], [0, 0], [dict(kind=name, count=n, per_pocket=c['per_bin'],
                                                              compartment=0)], c['how'], c['pocket_mm'])
    P = gf.v('pitch_mm')
    origin = lay['baseplate']['grid_origin_mm']
    variants = {}
    for b in placed:
        key = (b['nx'], b['ny'], b['u'], tuple(b['dividers']))
        if key not in variants:
            geo = _bin(b['nx'], b['ny'], b['u'], lip, *b['dividers'])
            variants[key] = gf.write_variant(manager, geo, lay['baseplate'].get('material') or 'pla')[0]
        f = variants[key]
        b['variant'] = f['name']
        b['bin_mass_g'] = f['mass_g']
        w, d = b['footprint_cells']
        b['position_mm'] = [round(origin[0] + P * b['cell'][0] + P * w / 2.0, 3),
                            round(origin[1] + P * b['cell'][1] + P * d / 2.0, 3)]
        b['parts_mass_g'] = round(sum(c['count'] * float(items[c['kind']].get('mass_g') or 0.0)
                                      for c in b['contents']), 3)
    for b in missed:
        for c in b['contents']:
            notfit.append(dict(name=c['kind'], count=c['count'], box_mm=None,
                               why='its shared bin %dx%dx%du found no room on the %d x %d grid' % (
                                   b['nx'], b['ny'], b['u'], NX, NY)))
    stored = {}
    for b in placed:
        for c in b['contents']:
            stored[c['kind']] = stored.get(c['kind'], 0) + c['count']
    no_mass = sorted(n for n in stored if items[n].get('mass_g') is None)
    if no_mass:
        gaps.append('part mass not given for %s: their mass is not in the total' % ', '.join(no_mass))
    parts_g = round(sum(b['parts_mass_g'] for b in placed), 3)
    bins_g = round(sum(b['bin_mass_g'] for b in placed), 3)
    plate_g = float(lay['baseplate']['mass_g'])
    total_g = round(parts_g + bins_g + plate_g, 3)
    floor = check_floor(manager, lay, total_g / 1000.0, panel, safety_factor, deflection_ratio)
    gaps.extend(floor.get('gaps') or [])
    cost = price(manager, lay, placed, capability, profile, rate_g_per_h_json)
    gaps.extend(cost.get('gaps') or [])
    summary = dict((n, dict(asked=items[n]['count'], stored=stored.get(n, 0))) for n in items)
    gaps = list(dict.fromkeys(gaps))
    words = ('%d bin(s) placed on %d x %d cells (%d not placed); stored %s; mass parts %.0f g + bins %.0f g + plate '
             '%.0f g = %.0f g; floor %s%s; printed %.0f g, cost %s, print %s; a feasible layout by row packing, '
             'not a maximum' % (
                 len(placed), NX, NY, len(missed), ', '.join('%s %d/%d' % (n, s['stored'], s['asked'])
                                                              for n, s in summary.items()),
                 parts_g, bins_g, plate_g, total_g, floor.get('verdict'),
                 '' if floor.get('allowable_kg') is None else ' (%.2f kg against an allowable %.2f kg)' % (
                     total_g / 1000.0, floor['allowable_kg']),
                 cost.get('printed_mass_g') or 0, cost.get('cost_words', 'not priced'), cost.get('hours_words', '-')))
    cl = (lay.get('baseplate') or {}).get('clearance')
    if cl:
        words += ('; bin-to-plate clearance the standard\'s own (%g per side at the walls, 0 on the 45 deg faces), extra '
                  'allowance %s' % (cl['bin_to_plate_per_side_at_walls_mm'], 'none set' if not cl[
                      'extra_fit_clearance_mm'] else '%g per side, plate to floor' % cl['extra_fit_clearance_mm']))
    return dict(ok=True, layout=dict((k, lay[k]) for k in ('floor', 'cells', 'height_units', 'baseplate', 'print',
                                                           'parameters', 'x', 'y') if k in lay),
                parts=[dict(items[n], input=True) for n in items], bins=placed, not_placed=missed,
                did_not_fit=notfit, skipped=skipped, stored=summary,
                mass=dict(parts_g=parts_g, bins_g=bins_g, baseplate_g=plate_g, total_g=total_g,
                          incomplete_for=no_mass),
                floor=floor, cost=cost, heights_tried=hs, footprints_tried=[list(x) for x in STANDARD_FOOTPRINTS],
                method='bin choice: fewest grid cells over a small ordered set of standard sizes; pairs of single-bin '
                       'kinds share a divided bin when that saves cells; row packing from the front-left cell: a '
                       'feasible layout, NOT an optimum', knobs=knobs, gaps=gaps, words=words)


def check_floor(manager, lay, total_kg, panel='', safety_factor=2.0, deflection_ratio=200.0):
    """The total against the floor's allowable uniform load (mech-panel-load-check by name)."""
    fl = lay['floor']
    if not fl.get('assembly'):
        return dict(verdict='not checked', allowable_kg=None, gaps=['floor load not checked: no assembly'])
    if not fl.get('supported', True):
        return dict(verdict='not checked', allowable_kg=None, gaps=['floor load not checked: %s' % fl['support_words']])
    from mech.custom.furniture_units import regenerate
    res = regenerate(manager, fl['assembly'])
    shares = [(panel, 1.0)] if panel else _floor_panels(res, fl, lay['baseplate']['plate_rect_mm'])
    if not shares:
        return dict(verdict='not checked', allowable_kg=None, gaps=['no floor panel found under the plate'])
    rows, gaps, verdict = [], [], 'pass'
    for occ, share in shares:
        r = _call(manager, 'mech-panel-load-check', assembly=fl['assembly'], panel=occ, load_kg=total_kg * share,
                  safety_factor=safety_factor, deflection_ratio=deflection_ratio)
        if not r.get('ok') or r.get('status') != 'evaluated':
            verdict = 'not checked'
            gaps.append('floor %s not checked: %s' % (occ, r.get('error') or r.get('words')))
            continue
        rows.append(dict(panel=occ, share=round(share, 6), load_kg=round(total_kg * share, 6),
                         allowable_kg=r['allowable_udl_kg'], governing=r['governing'], verdict=r['verdict'],
                         sag_mm=r['results']['delta'], grade=r['grade'], words=r['words']))
        for gtxt in r.get('always') or []:
            g_ = 'floor: ' + gtxt
            if g_ not in gaps:
                gaps.append(g_)
        if r['verdict'] != 'pass' and verdict == 'pass':
            verdict = 'fail'
    if not rows:
        return dict(verdict=verdict, allowable_kg=None, panels=[], gaps=gaps)
    # the allowable for the whole load: the smallest allowable / share over the panels
    allow = min(x['allowable_kg'] / x['share'] for x in rows if x['share'] > 0)
    return dict(verdict=verdict, load_kg=round(total_kg, 6), allowable_kg=round(allow, 4), panels=rows,
                method='the total as a uniform load on the floor panel%s (mech-panel-load-check)' % (
                    '' if len(rows) == 1 else 's, shared by the tile area under the baseplate (the plate bridges the seams)'), gaps=gaps)


def price(manager, lay, placed, capability, profile, rate_json=''):
    """Write the Gridfinity set as one MechAssembly and price it with mech-bom-cost (by name)."""
    from mech.custom.parametric_assembly import ParametricAssembly
    tiles = (lay.get('print') or {}).get('tiles')
    if not tiles:
        return dict(ok=False, gaps=['cost and print time not evaluated: the baseplate has no printable tile plan '
                                    '(capability missing or no split prints)'])
    parts = [('plate-%d-%d' % (t['i'], t['j']), t['variant']) for t in tiles] + \
            [('bin-%02d' % k, b['variant']) for k, b in enumerate(placed)]
    rev = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:12]
    name = 'gf-fill@%s' % rev
    pa = ParametricAssembly(name, 'Gridfinity set: %d plate tile(s) + %d bin(s)' % (len(tiles), len(placed)))
    for occ, var in parts:
        pa.part(occ, '', {}, '', placement=(0, 0, 0), existing=var)
    pa.write_rows(manager, name, kind='generic', ground=parts[0][0], parameters=dict(parts=parts),
                  generator='gridfinity-fill', generator_version=gf.VERSION,
                  notes='the Gridfinity parts of one fill (mech-gridfinity-fill); bins seated by gravity, no joints',
                  provenance_id=gf.PROV)
    b = _call(manager, 'mech-bom-cost', assembly=name, profile=profile, capability=capability,
              rate_g_per_h_json=rate_json)
    if not b.get('ok'):
        return dict(ok=False, assembly=name, gaps=['mech-bom-cost refused: %s' % b.get('error')])
    cw = '; '.join('%s %.2f as consumed' % (c, t['materials_cost']) for c, t in sorted(b['totals'].items())) or \
        'not priced'
    pt = b.get('print_time') or {}
    hw = ('%.2f h (%s)' % (pt['total_h'], 'default rate' if pt.get('default_rate_lines') else pt.get('grade'))
          if pt.get('total_h') is not None else 'not estimated')
    return dict(ok=True, assembly=name, printed_mass_g=b.get('printed_mass_g'), totals=b['totals'],
                grade=b['grade'], unpriced=b['unpriced'], print_time=pt, citations=b.get('citations'),
                cost_words=cw, hours_words=hw, words=b['words'],
                gaps=['cost: ' + x for x in (b.get('gaps') or [])])
