"""
@module mech.custom.fab_constraints

Design a part for the TOOLS that shall be able to make it (Dustin 2026-12-30: "define part-generation-constraints based on
designating tools we want to use to generate it and what the tools define as their own contraints", "multiple fab processes
for a single part but should ensure all are rough equivalents").

  common(manager, capabilities, material, margins)   the limits a part must keep so that EVERY tool named can make it, read
                                                     from the tools' own ManufacturingLimit rows; no machine is known here
  fits(limits, size_mm)                              does a part of this size, lying as given, fit them all?
  equivalent(ways, tolerances)                       are several ways of making ONE part rough equivalents, and what may the
                                                     design count on: the worst of them

A tool that does not state a limit another tool states is a GAP, named; nothing is assumed for it. An envelope no tool
states is no envelope: fits() then says None, not True. Pure but for reading rows; nothing has a default.
"""
import math

from mech.custom.capability_coverage import limit_view, uncited_reasons
from mech.custom.library_rows import _all, _g

BUILD = ('build_x', 'build_y', 'build_z')
#: which way a limit binds: 'least' = the part must stay at or below the smallest, 'most' = at or above the largest
BINDS = {'max_piece_length': 'least', 'overhang_angle': 'least', 'max_overhang': 'least', 'max_bridge': 'least', 'max_temp_C': 'least',
         'nozzle_diameter': 'most', 'min_wall': 'most', 'min_hole': 'most', 'min_feature': 'most', 'hole_diameter_tol': 'most',
         'position_tol': 'most', 'linear_tol': 'most'}


def common(manager, capabilities, material, margins):
    """capabilities: names of ManufacturingCapability rows. material: core material name. margins: {capability: dict(x, y, z)} mm
    kept free of each envelope in all (both sides together), stated for each tool (0 is a statement).
    -> dict(room_mm (x, y, z) or None, limits {key: dict(value, unit, from)}, gaps [words], uncited [words], unread [keys whose
    direction is not known here])"""
    names = list(capabilities)
    if not names or len(set(names)) != len(names):
        raise ValueError('common: name one or more different tools')
    have = {_g(r, 'name') for r in _all(manager, 'ManufacturingCapability')}
    unknown = [n for n in names if n not in have]
    if unknown:
        raise ValueError('common: no ManufacturingCapability row %s' % ', '.join(unknown))
    for n in names:
        m = margins.get(n)
        if not isinstance(m, dict) or set(m) != {'x', 'y', 'z'} or not all(isinstance(v, (int, float)) and math.isfinite(v) and v >= 0 for v in m.values()):
            raise ValueError("common: state the margins x, y and z (mm, 0 or more) for '%s'" % n)
    lims = {n: [] for n in names}
    for r in _all(manager, 'ManufacturingLimit'):
        if _g(r, 'capability_ref') in lims:
            lims[_g(r, 'capability_ref')].append(limit_view(r))
    gaps, uncited, unread, used, boxes = [], [], set(), {}, []
    for n in names:
        mats = [str(l['value'] or l['material_scope']) for l in lims[n] if l['key'] == 'material' and l['group'] == 'material']
        if not mats:
            gaps.append('%s states no material it can work' % n)
        elif material not in mats:
            gaps.append('%s does not state %s among its materials (%s)' % (n, material, ', '.join(sorted(mats))))
        # one figure a key: the row scoped to this material before the general one; a row scoped to another condition is not used
        best = {}
        for l in lims[n]:
            if l['group'] == 'material' or l['material_scope'] not in ('', material):
                continue
            if l['condition_scope'] or l['kind'] != 'value':
                unread.add('%s of %s' % (l['key'], n))
                continue
            if l['key'] not in best or l['material_scope'] == material:
                best[l['key']] = l
        for k, l in best.items():
            if l['value'] is None:
                continue
            if k in BUILD or k in BINDS:
                used.setdefault(k, {})[n] = l
                why = uncited_reasons(l)
                if why:
                    uncited.append('%s of %s: %s' % (k, n, ', '.join(why)))
            else:
                unread.add('%s of %s' % (k, n))
    for k, by in sorted(used.items()):
        for n in names:
            if n not in by:
                gaps.append('%s does not state %s' % (n, k))
        if len({l['unit'] for l in by.values()}) > 1:
            raise ValueError('common: %s is stated in different units (%s)' % (k, ', '.join(sorted({l['unit'] for l in by.values()}))))
    for n in names:
        if all(n in used.get(k, {}) for k in BUILD):
            x, y, z = (used[k][n]['value'] - margins[n][k[-1]] for k in BUILD)
            boxes.append((max(x, y), min(x, y), z))                 # a part may turn a quarter on any bed
        else:
            gaps.append('%s has no whole envelope' % n)
    room = tuple(min(b[i] for b in boxes) for i in range(3)) if len(boxes) == len(names) else None
    if room is not None and min(room) <= 0:
        raise ValueError('common: the margins leave no room (%s)' % (room,))
    limits = {}
    for k, by in used.items():
        if k in BINDS:
            n = (min if BINDS[k] == 'least' else max)(by, key=lambda q: by[q]['value'])
            limits[k] = dict(value=by[n]['value'], unit=by[n]['unit'], binds=BINDS[k])
            limits[k]['from'] = n
    return dict(tools=names, material=material, room_mm=room, limits=limits, gaps=sorted(set(gaps)), uncited=uncited, unread=sorted(unread))


def fits(limits, size_mm):
    """size_mm (x, y, z) as the part lies. -> True | False | None (an envelope is not stated)"""
    if limits['room_mm'] is None:
        return None
    bx, by, bz = limits['room_mm']
    x, y, z = size_mm
    return z <= bz + 1e-9 and max(x, y) <= bx + 1e-9 and min(x, y) <= by + 1e-9


def equivalent(ways, tolerances):
    """ways: {way of making it: {property: figure or None (not known)}}. tolerances: {property: dict(ratio, worse)}: the largest
    allowed ratio between the best and the worst way (1.2 = within a fifth), and which end is the worse one ('low', as for strength,
    or 'high', as for a tolerance or a mass). Every property a design counts on belongs here.
    -> dict(verdict 'equivalent' | 'not equivalent' | 'not known', design_for {property: the worst figure, None = not known},
    apart [words], missing [words])"""
    if len(ways) < 2 or not tolerances:
        raise ValueError('equivalent: two or more ways, and the properties to compare them by')
    for p, t in tolerances.items():
        if set(t) != {'ratio', 'worse'} or t['worse'] not in ('low', 'high') or not t['ratio'] >= 1:
            raise ValueError("equivalent: '%s' needs a ratio of 1 or more and which end is worse, 'low' or 'high'" % p)
    extra = sorted({p for w in ways.values() for p in w} - set(tolerances))
    if extra:
        raise ValueError('equivalent: no tolerance is stated for %s' % ', '.join(extra))
    apart, missing, design = [], [], {}
    for p, t in tolerances.items():
        got = {w: f.get(p) for w, f in ways.items()}
        none = [w for w, v in got.items() if v is None]
        missing += ["%s of '%s'" % (p, w) for w in none]
        known = {w: v for w, v in got.items() if v is not None}
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in known.values()):
            raise ValueError("equivalent: '%s' must be above 0 (%s)" % (p, known))
        design[p] = None if none else (min if t['worse'] == 'low' else max)(known.values())
        if len(known) > 1:
            lo, hi = min(known, key=known.get), max(known, key=known.get)
            if known[hi] / known[lo] > t['ratio'] * (1 + 1e-12):
                apart.append("%s: %g by '%s', %g by '%s' (x %.2f, allowed x %g)" % (p, known[lo], lo, known[hi], hi, known[hi] / known[lo], t['ratio']))
    return dict(verdict='not equivalent' if apart else 'not known' if missing else 'equivalent', design_for=design, apart=apart, missing=missing)
