"""
@module mech.custom.stowage

mech-stowage-count (Dustin 2026-11-29: "give examples of what kind of parts and how many would be placable in
particular cubby's"): how many copies of one item box fit in a generated assembly's interior.

INTERIOR: the assembly's layout.interior (furniture_units: searched among the generated bodies), read by
regenerating the assembly from its stored parameters (furniture_units.regenerate: same name, nothing written), or a
box given directly (interior_json = {"size_mm": [X, Y, Z], "opening_mm": [w, h]}). The packing uses the CLEAR BOX
(the largest empty box open to the front); a floor well or ceiling recess is reported but not packed.

PACKING: axis-aligned grid packing in ONE orientation: n = floor(X / a) floor(Y / b) floor(Z / c) for each allowed
orientation (all 6 permutations of l, w, h; upright_only keeps h vertical: 2), the best kept. Mixed orientations
(filling the left-over strips with turned items) are NOT attempted, so the count is a LOWER BOUND. An item passes the
entry when, in some allowed orientation, its width fits the opening width and its height the opening height (it
then slides in along the depth).

FLOOR LOAD (cubby / shelf-unit with a bottom panel): mech-panel-load-check (custom/panel_load) on the floor panel:
  the counted mass as a uniform load (items in a full layer spread their weight roughly evenly: an approximation,
  stated) -> pass / fail; one item as a central point load -> pass / fail; the allowable uniform load caps the SAFE
  COUNT = min(geometric count, floor(allowable / item mass)), 0 when one item at the centre already fails. The panel
  check's gaps (creep: no long-term rating) are carried. With a box given directly there is no floor: named.

AnalysisCall entry point (seeded in mech_cost_stowage_seed as `mech-stowage-count`):
  stowage_count(manager, assembly='', item_json='', interior_json='', panel='bottom', safety_factor=2.0,
                deflection_ratio=200)
  item_json: {"name", "l_mm", "w_mm", "h_mm", "mass_g" (optional), "upright_only" (optional, h stays vertical)}
"""
import itertools
import json
import math


def _jl(text, default):
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def orientations(l, w, h, upright_only=False):
    """[(a along x, b along y (depth), c along z)] distinct allowed orientations."""
    if upright_only:
        perms = [(l, w, h), (w, l, h)]
    else:
        perms = list(itertools.permutations((l, w, h)))
    out = []
    for p in perms:
        if p not in out:
            out.append(p)
    return out


def grid_count(box, dims):
    X, Y, Z = box
    a, b, c = dims
    nx, ny, nz = int(math.floor(X / a + 1e-9)), int(math.floor(Y / b + 1e-9)), int(math.floor(Z / c + 1e-9))
    return dict(dims=list(dims), nx=nx, ny=ny, nz=nz, count=nx * ny * nz, layers=nz, per_layer=nx * ny)


def pack(box, opening, item):
    l, w, h = float(item['l_mm']), float(item['w_mm']), float(item['h_mm'])
    up = bool(item.get('upright_only'))
    rows = [grid_count(box, o) for o in orientations(l, w, h, up)]
    best = max(rows, key=lambda r: (r['count'], -r['nz']))
    passes = [o for o in orientations(l, w, h, up) if opening is None
              or (o[0] <= opening[0] + 1e-9 and o[2] <= opening[1] + 1e-9)]
    return dict(best=best, all=rows, passes_entry=bool(passes), entry_orientations=[list(o) for o in passes])


def stowage_count(manager, assembly='', item_json='', interior_json='', panel='bottom', safety_factor=2.0,
                  deflection_ratio=200.0, **_):
    """mech-stowage-count (module doc)."""
    item = _jl(item_json, None)
    if not isinstance(item, dict) or any(k not in item for k in ('l_mm', 'w_mm', 'h_mm')):
        return dict(ok=False, status=400, knob='item_json', error='item_json needs l_mm, w_mm, h_mm (mass_g, '
                                                                  'upright_only optional)')
    gaps = []
    interior = None
    if assembly:
        from mech.custom.furniture_units import regenerate
        res = regenerate(manager, assembly)
        if not res.get('ok'):
            return dict(ok=False, status=404, knob='assembly', error=res.get('error'))
        it = res['layout'].get('interior') or {}
        if 'spaces' in it:
            it = it['spaces'][0]
            gaps.append('shelf unit: the lowest shelf space is used (space 0)')
        cb, op = it.get('clear_box'), it.get('opening')
        if cb is None:
            return dict(ok=False, status=422, knob='assembly', error='no clear interior box found')
        interior = dict(size_mm=cb['size'], opening_mm=[op['width_mm'], op['height_mm']] if op else None,
                        source='layout.interior of %s (clear box open to the front)' % assembly,
                        bounded_by=cb['bounded_by'], volume_l=cb['volume_l'],
                        not_packed=dict(floor_well=(it.get('floor_well') or {}).get('size'),
                                        ceiling_recess=(it.get('ceiling_recess') or {}).get('size')))
    else:
        ij = _jl(interior_json, None)
        if not isinstance(ij, dict) or 'size_mm' not in ij:
            return dict(ok=False, status=400, knob='assembly / interior_json', error='give an assembly or '
                                                                                    'interior_json {size_mm, opening_mm}')
        interior = dict(size_mm=[float(x) for x in ij['size_mm']], opening_mm=ij.get('opening_mm'),
                        source='given interior box')
    pk = pack(interior['size_mm'], interior['opening_mm'], item)
    n = pk['best']['count'] if pk['passes_entry'] else 0
    if not pk['passes_entry']:
        gaps.append('the item does not pass the entry opening %s in any allowed orientation' % interior['opening_mm'])
    mass_g = item.get('mass_g')
    total_g = n * float(mass_g) if mass_g is not None else None
    floor = None
    safe = None
    if mass_g is None:
        gaps.append('item mass not given: total mass and the floor check not evaluated')
    elif not assembly:
        gaps.append('floor load not checked: no assembly (an interior box was given)')
    else:
        from mech.custom.panel_load import panel_load_check
        udl = panel_load_check(manager, assembly=assembly, panel=panel, load_kg=total_g / 1000.0,
                               safety_factor=safety_factor, deflection_ratio=deflection_ratio)
        one = panel_load_check(manager, assembly=assembly, panel=panel, point_kg=float(mass_g) / 1000.0,
                               safety_factor=safety_factor, deflection_ratio=deflection_ratio)
        if not udl.get('ok') or udl.get('status') != 'evaluated':
            gaps.append('floor load not checked: %s' % (udl.get('error') or udl.get('words')))
        else:
            allow = udl['allowable_udl_kg']
            cap = int(math.floor(allow * 1000.0 / float(mass_g) + 1e-9)) if (allow is not None and mass_g) else None
            safe = 0 if one.get('verdict') == 'fail' else (min(n, cap) if cap is not None else None)
            floor = dict(panel=panel, verdict_at_count=udl['verdict'], governing=udl['governing'],
                         allowable_udl_kg=allow, allowable_strength_kg=udl.get('allowable_strength_kg'),
                         sag_at_count_mm=udl['results']['delta'], total_sag_at_count_mm=udl['results']['total_sag_mm'],
                         one_item_at_centre=one.get('verdict'), one_item_sag_mm=(one.get('results') or {}).get('delta'),
                         grade=udl['grade'], words=udl['words'],
                         approximation='the counted items as a uniform load over the floor span; one item as a '
                                       'central point load')
            for gtxt in udl.get('always') or []:
                gaps.append('floor: ' + gtxt)
    best = pk['best']
    words = ('%s in %s: %d fit (%d x %d x %d, item %s along x / depth / height, %d layer(s))%s%s; mixed orientations '
             'not tried, so a lower bound' % (
                 item.get('name', 'item'), assembly or 'the given box', n, best['nx'], best['ny'], best['nz'],
                 ' x '.join('%g' % d for d in best['dims']), best['nz'],
                 '' if total_g is None else ', %.0f g' % total_g,
                 '' if floor is None else '; floor (%s): %s at that mass (governed by %s, allowable %.2f kg), safe '
                                          'count %s' % (panel, floor['verdict_at_count'], floor['governing'],
                                                        floor['allowable_udl_kg'], safe)))
    return dict(ok=True, assembly=assembly, item=item, interior=interior, count=n, packing=pk, layers=best['nz'],
                total_mass_g=total_g, floor=floor, safe_count=safe, lower_bound=True,
                method='axis-aligned grid packing, best single orientation; mixed orientations not attempted',
                gaps=gaps, words=words)
