"""
@module mech.custom.part_feasibility

dma-5 (DATA_MODEL_ALIGNMENT_PLAN §1a "can our tools make this, in how many pieces", EMBEDDED_PLAN_SET_REVIEW_R1 §4,
R-7, R-17): feasibility v1. For one MechPartVariant, one capability (or the forming step of a route) and one material,
answer whether the capability can make the part, reading ManufacturingLimit rows ONLY (no machine knowledge here):

  envelope    the part's bounding box (width x height x length from dims_json, or dims_json.bbox_mm) against the
              capability's dimension limits build_x / build_y / build_z: each of the three axes vertical, the footprint
              axis-aligned both ways, and lying flat at an angle across the bed (the diagonal fit below). The
              orientation that fits is reported; a length-horizontal one is preferred (printed-XY along the length).
  material    the material is named by one of the capability's `material:material` limit rows (text_value, or
              material_scope when the text is empty): one row per material (R-7).
  min wall    for the lattice beam family (tslot-extrusion-beam) the thinnest printed wall is known: the smallest of
              the system's wall, tie and slot lip (extrusion_lattice.SYSTEMS). It must be at least
              wall_nozzle_multiple x scale:nozzle_diameter (default 2, the plan's "wall 0.6 mm < 2 x nozzle 0.4 mm"),
              and at least scale:min_wall when the capability states one. Other families: `not-evaluated`, naming
              the dimension that is missing.
  pieces      when the part does not fit and the capability states dimension:max_piece_length, the piece count is
              ceil(length / max_piece_length) and the pieces are equal (length / count each); each piece is checked
              against the envelope again. Splitting itself (joints, splices) is agg-0, not here.

Grading uses the coverage words (materialsScience.material_coverage / capability_coverage): `valid` every limit used
is cited; `provisional` some used limit is uncited (listed by key); `invalid` a limit a check needs has no row (a
named gap; the verdict is then `undetermined`, never a pass). With NO ManufacturingCapability rows loaded the analysis
refuses naming the knob (R-17: mech seeds no machines).

THE DIAGONAL FIT (exact, width included). A part lying flat has a footprint rectangle L x w (L >= w) on a bed X x Y.
Turned by an angle t (0 <= t <= 90 deg) from the bed X axis it occupies the axis-aligned box
    Bx(t) = L cos t + w sin t,   By(t) = L sin t + w cos t,
and it fits iff some t gives Bx(t) <= X and By(t) <= Y. Not "L <= sqrt(X^2 + Y^2)": that ignores w.
With R = sqrt(L^2 + w^2) and p = atan(w / L):  Bx = R cos(t - p),  By = R sin(t + p).
When L > X (it does not fit along X), Bx <= X needs t >= t1 = p + acos(X / R); By rises with t while t + p <= 90 deg,
so the tilted placement fits iff  t1 + p <= 90 deg  and  R sin(2p + acos(X / R)) <= Y  (then every t in
[t1, t2], t2 = asin(Y / R) - p, fits; the midpoint is reported). For a square bed X = Y = S this is exactly
    L + w <= S sqrt(2)
(both sides of the box equal (L + w) / sqrt(2) at t = 45 deg, the minimax angle). The longest part of width w that
fits a square bed's diagonal is S sqrt(2) - w; on a non-square bed it is found by bisection on the exact test.
Hand check, 350 x 350 bed: S sqrt 2 = 494.975 mm. A 480 x 30 beam: 480 + 30 = 510 > 494.975, does NOT fit
((480 + 30) / sqrt 2 = 360.62 mm > 350 at 45 deg). A 460 x 30 beam: 490 <= 494.975, fits at 45 deg
((460 + 30) / sqrt 2 = 346.48 mm <= 350).

PRINT ORIENTATION (the print-orientation slice, EMBEDDED_PLAN_SET_REVIEW_R1 §8 "print-orientation conflict"). The
envelope alone says where a part FITS; for a family with a print rule set it does not say where the part can be
PRINTED. Families with a rule set (PRINT_RULE_FAMILIES): the lattice beam (tslot-extrusion-beam) ->
mech-lattice-print-rules (lattice_print_rules), run on every profile the beam is made of (the variant's source_ref
`MechExtrusionBeam:<name>` -> its beam_json segments' profile_ref). Each candidate orientation is judged for envelope
AND print rules:
  standing    z-up, the beam's length vertical: one piece fits iff L <= build_z (and the section fits the bed);
              the maximum piece is build_z. The section is a prism along the length, so no surface faces down and
              nothing bridges: overhang and bridge pass for ANY limit and need no limit row (lattice_print_rules,
              derived). Bending stress along the length crosses the layers: printed-Z (the weak condition).
  lying-S / lying-N   y-up, lying on the section's S / N face; lying-E / lying-W   x-up, on the E / W face. The
              footprint is axis-aligned or on the bed diagonal (the diagonal fit above: a turn about the vertical
              axis does not change what faces down, so the print rules are the same); the maximum piece is the
              largest of build_x / build_y / the diagonal reach that the section allows. Stress along the length
              runs along the roads: printed-XY.
Per orientation the answer reports fits (whole part), print rules pass / fail / not-evaluated with the failing
feature named (lattice_print_rules.name_region), the material condition along the length in words
(part_route.printed_condition) and the maximum piece length in that orientation. The CHOSEN orientation is the best
that passes both: one that fits whole first (printed-XY preferred among those, stronger in bending), else the
largest maximum piece (fewest pieces), then printed-XY. With a stated dimension:max_piece_length the piece count
uses min(stated, the chosen orientation's maximum). No orientation passes and one is not evaluated (a missing
overhang / bridge / nozzle limit, an unresolved profile) -> verdict `undetermined`, the gap named, never a pass.
Orientations not evaluated while another passes are listed (not_evaluated, warnings), not silently dropped.
Families with no rule set (panels, brackets, cubes): today's envelope behaviour, `print rules: not-evaluated (no
rule set for this family)`. orientation_mode='envelope-only' runs the dma-5 v1 behaviour (envelope only) for every
family, labelled as such in the result (`mode`); the default 'combined' is the honest one.

AnalysisCall entry point (seeded in mech_route_seed as `mech-part-feasibility`):
  part_feasibility(manager, variant, material, capability='', route='', wall_nozzle_multiple=2.0,
                   orientation_mode='combined')
Reads manager.objectTables only; writes nothing.
"""
import difflib
import json
import math

from mech.custom.capability_coverage import _match, limit_view, parse_request, uncited_reasons
from mech.custom.library_rows import _all, _g

CAP, LIM = 'ManufacturingCapability', 'ManufacturingLimit'
BEAM_FAMILY = 'tslot-extrusion-beam'
_EPS = 1e-9
#: families with a print rule set -> the analysis that holds it
PRINT_RULE_FAMILIES = {BEAM_FAMILY: 'mech-lattice-print-rules'}
MODES = ('combined', 'envelope-only')
MODE_LABELS = {
    'combined': 'combined: each orientation is judged for envelope AND print rules (the default)',
    'envelope-only': 'ENVELOPE ONLY (the dma-5 v1 behaviour): print rules are NOT applied, so the orientation and '
                     'piece count reported may not be printable; for comparison only'}
#: the orientations a lattice beam is judged in: (name, build orientation, face on the bed)
BEAM_ORIENTATIONS = (('standing', 'z-up', ''), ('lying-S', 'y-up', 'S'), ('lying-N', 'y-up', 'N'),
                     ('lying-E', 'x-up', 'E'), ('lying-W', 'x-up', 'W'))


# ---- geometry (pure) -------------------------------------------------------------------------------------------

def tilted_fit(L, w, X, Y):
    """Exact test for a rectangle L x w turned flat on an X x Y bed (see the module doc). Returns
    dict(fits, angle_deg, angle_range_deg, box_mm) for the tilted placement only (axis-aligned is tested apart)."""
    L, w = max(L, w), min(L, w)
    R, p = math.hypot(L, w), math.atan2(w, L)
    if L <= X + _EPS:                      # fits along X already: the axis-aligned test covers it
        return dict(fits=False, angle_deg=None, angle_range_deg=None, box_mm=None)
    t1 = p + math.acos(X / R)
    if t1 + p > math.pi / 2 + _EPS:
        return dict(fits=False, angle_deg=None, angle_range_deg=None, box_mm=None)
    by1 = R * math.sin(t1 + p)
    if by1 > Y + _EPS:
        return dict(fits=False, angle_deg=None, angle_range_deg=None, box_mm=[round(X, 3), round(by1, 3)])
    t2 = (math.asin(min(1.0, Y / R)) - p) if R > Y else math.pi / 2
    t = (t1 + t2) / 2
    box = [L * math.cos(t) + w * math.sin(t), L * math.sin(t) + w * math.cos(t)]
    return dict(fits=True, angle_deg=round(math.degrees(t), 3),
                angle_range_deg=[round(math.degrees(t1), 3), round(math.degrees(t2), 3)],
                box_mm=[round(b, 3) for b in box])


def longest_on_diagonal(w, X, Y):
    """Longest L of a w-wide rectangle that fits the X x Y bed turned flat (S sqrt 2 - w on a square bed)."""
    if abs(X - Y) < _EPS:
        return X * math.sqrt(2) - w
    lo, hi = max(X, Y), math.hypot(X, Y)
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tilted_fit(mid, w, X, Y)['fits'] else (lo, mid)
    return lo


def envelope_orientations(box, X, Y, Z, length_axis='z'):
    """Every orientation tried for a part box {x, y, z} (mm) in an X x Y x Z envelope, length-horizontal first.
    Each: vertical axis, vertical extent, footprint, how it fits (axis / diagonal) or the excesses."""
    order = [a for a in ('y', 'x', 'z') if a != length_axis] + [length_axis] if length_axis in box else ['y', 'x', 'z']
    tried = []
    for up in order:
        rest = [a for a in ('x', 'y', 'z') if a != up]
        p, q = sorted((box[rest[0]], box[rest[1]]), reverse=True)
        vert = box[up]
        item = dict(orientation='%s-up' % up, vertical_mm=vert, footprint_mm=[p, q], fits=False, how='')
        excess = {}
        if vert > Z + _EPS:
            excess['build_z'] = round(vert - Z, 3)
        axis = (p <= X + _EPS and q <= Y + _EPS) or (p <= Y + _EPS and q <= X + _EPS)
        if axis:
            item['how'] = 'axis-aligned'
        else:
            excess['footprint_axis_aligned'] = round(min(max(p - X, q - Y, 0), max(p - Y, q - X, 0)), 3)
            tf = tilted_fit(p, q, X, Y)
            if tf['fits'] and q <= min(X, Y) + _EPS:
                item.update(how='diagonal', angle_deg=tf['angle_deg'], angle_range_deg=tf['angle_range_deg'],
                            box_mm=tf['box_mm'])
            else:
                reach = longest_on_diagonal(q, X, Y) if q <= min(X, Y) + _EPS else 0.0
                item['diagonal_reach_mm'] = round(reach, 3)
                excess['footprint_diagonal'] = round(p - reach, 3)
        item['fits'] = bool(item['how']) and 'build_z' not in excess
        if not item['fits']:
            item['excess_mm'] = excess
        tried.append(item)
    return tried


def orientation_max_piece(box, length_key, X, Y, Z, up):
    """(length, how) of the longest piece of this part's cross-section that passes the envelope test in ONE build
    orientation `up` (x-up | y-up | z-up), or (None, why). Pure.
      the length axis vertical (standing)   build_z, when the cross-section fits the bed
      lying (another axis vertical)         the largest of build_x (other side <= build_y), build_y (other side
                                            <= build_x) and the diagonal reach longest_on_diagonal(side, X, Y),
                                            when the vertical side <= build_z"""
    vert = up[0]
    if vert == length_key:
        cands = [(Z, 'standing: build_z %g mm' % Z)]
    else:
        side = next(box[k] for k in ('x', 'y', 'z') if k not in (vert, length_key))
        cands = []
        if side <= Y + _EPS:
            cands.append((X, 'lying along X: build_x %g mm (cross-section %g across, %g up)' % (X, side, box[vert])))
        if side <= X + _EPS:
            cands.append((Y, 'lying along Y: build_y %g mm (cross-section %g across, %g up)' % (Y, side, box[vert])))
        if side <= min(X, Y) + _EPS:
            d = longest_on_diagonal(side, X, Y)
            how = ('%g sqrt 2 - %g = %.3f mm' % (X, side, d)) if abs(X - Y) < _EPS else \
                'longest %g-wide piece on the %g x %g bed turned flat = %.3f mm' % (side, X, Y, d)
            cands.append((d, 'lying on the diagonal: ' + how))

    def fits(L):
        t = next(t for t in envelope_orientations(dict(box, **{length_key: L}), X, Y, Z, length_key)
                 if t['orientation'] == up)
        return t['fits']
    ok = [c for c in cands if fits(c[0] - 1e-6)]
    if not ok:
        return None, 'the %g x %g cross-section does not fit %s' % (
            *(box[k] for k in ('x', 'y', 'z') if k != length_key), up)
    return max(ok, key=lambda c: c[0])


# ---- rows ------------------------------------------------------------------------------------------------------

def _loads(text, default):
    try:
        return json.loads(text or '') if isinstance(text, str) else (text or default)
    except ValueError:
        return default


def part_box(variant):
    """(box {x, y, z} mm, length_axis, missing[]) from a variant's dims_json."""
    dims = _loads(_g(variant, 'dims_json'), {})
    if isinstance(dims.get('bbox_mm'), list) and len(dims['bbox_mm']) == 3:
        x, y, z = (float(v) for v in dims['bbox_mm'])
        return dict(x=x, y=y, z=z), 'z', []
    L = float(dims.get('L', _g(variant, 'length_mm') or -1) or -1)
    w, h = float(dims.get('width', -1) or -1), float(dims.get('height', -1) or -1)
    missing = [k for k, v in (('L', L), ('width', w), ('height', h)) if v <= 0]
    if missing:
        return None, '', ['dims_json.%s' % k for k in missing] + ['(or dims_json.bbox_mm)']
    return dict(x=w, y=h, z=L), 'z', []


def known_wall(variant):
    """(thinnest printed wall mm, which, '') for the lattice beam family, else (None, '', what is missing)."""
    if _g(variant, 'family_ref') != BEAM_FAMILY:
        return None, '', ('family %s has no known wall: no wall dimension in its rows (needs a profile section: '
                          'dims_json.min_wall_mm)' % _g(variant, 'family_ref'))
    from mech.custom.families.extrusion_lattice import SYSTEMS
    series = _loads(_g(variant, 'axis_values_json'), {}).get('series', '')
    sysd = SYSTEMS.get(series)
    if sysd is None:
        return None, '', 'lattice system %r not in extrusion_lattice.SYSTEMS (axis_values_json.series)' % series
    parts = dict(wall=sysd['wall_mm'], tie=sysd['tie_mm'], slot_lip=sysd['slot_lip_mm'])
    which = min(parts, key=parts.get)
    return parts[which], '%s (%s: wall %g, tie %g, slot lip %g mm)' % (which, series, parts['wall'], parts['tie'],
                                                                        parts['slot_lip']), ''


class _Limits:
    """The limits of one capability, with the used / missing bookkeeping for grading."""

    def __init__(self, manager, capability, material):
        self.cap, self.material = capability, material
        self.rows = [limit_view(r) for r in _all(manager, LIM) if _g(r, 'capability_ref') == capability]
        self.used, self.missing = [], []

    def get(self, request, need=True):
        req = parse_request(request, self.material)
        hit = _match(self.rows, req)
        if hit is None or hit['value'] is None:
            if need:
                self.missing.append(dict(limit=request, message='%s holds no %s limit%s' % (
                    self.cap, request, '' if hit is None else ' value (basis undetermined)')))
            return None
        self.used.append(hit)
        return hit

    def materials(self):
        out = []
        for l in self.rows:
            if l['group'] == 'material' and l['key'] == 'material':
                out.append((l['value'] or l['material_scope'], l))
        return out


def beam_profiles(manager, variant):
    """([MechExtrusionProfile names], '') a lattice beam variant is made of, from its source beam's segments, or
    ([], the gap in words)."""
    src = str(_g(variant, 'source_ref') or '')
    cls, _sep, ref = src.partition(':')
    if cls != 'MechExtrusionBeam' or not ref:
        return [], ('variant %s names no source beam (source_ref %r, expected MechExtrusionBeam:<name>), so the '
                    'profile its print rules need is unknown' % (_g(variant, 'name'), src))
    row = next((r for r in _all(manager, 'MechExtrusionBeam') if _g(r, 'name') == ref), None)
    if row is None:
        return [], 'source beam %s of variant %s is not loaded (MechExtrusionBeam)' % (ref, _g(variant, 'name'))
    segs = _loads(_g(row, 'beam_json'), {}).get('segments') or []
    names = []
    for seg in segs:
        if 'machined' in seg:
            continue
        pr = seg.get('profile_ref', '')
        if pr and pr not in names:
            names.append(pr)
    if not names:
        return [], 'source beam %s holds no profile segment (beam_json.segments[].profile_ref)' % ref
    return names, ''


def print_rules_by_orientation(manager, variant, capability, material, wall_nozzle_multiple):
    """Per orientation key ('standing', 'flat-S' ...) the print-rule result over every profile of the part:
    dict(applies, rule_set, profiles, per={key: dict(status, failing[], not_evaluated[])}, gap, runs).
    A family with no rule set -> applies False."""
    fam = _g(variant, 'family_ref') or ''
    if fam not in PRINT_RULE_FAMILIES:
        return dict(applies=False, rule_set='', reason='no rule set for this family: %s' % fam)
    keys = ['standing'] + ['flat-' + f for f in 'NESW']
    profiles, gap = beam_profiles(manager, variant)
    if gap:
        return dict(applies=True, rule_set=PRINT_RULE_FAMILIES[fam], profiles=[], gap=gap, runs={},
                    per={k: dict(status='not-evaluated', failing=[], not_evaluated=[gap]) for k in keys})
    from mech.custom.lattice_print_rules import lattice_print_rules
    runs, per = {}, {k: dict(status='pass', failing=[], not_evaluated=[]) for k in keys}
    for prof in profiles:
        r = lattice_print_rules(manager, profile=prof, capability=capability, orientation='standing',
                                material=material, wall_nozzle_multiple=wall_nozzle_multiple)
        runs[prof] = r
        for k in keys:
            e = per[k]
            if not r.get('ok'):
                e['not_evaluated'].append('profile %s: %s' % (prof, r.get('error', 'refused')))
                continue
            o = r['orientations'][k]
            e['failing'] += [dict(f, profile=prof) for f in o.get('failing') or []]
            if o['result'] == 'fail' and not o.get('failing'):
                e['failing'].append(dict(check='print rules', profile=prof, feature='', words='; '.join(o['refusals'])
                                         or 'refused'))
            if o['result'] == 'not-evaluated':
                e['not_evaluated'] += ['profile %s: %s' % (prof, x) for x in o.get('not_evaluated') or
                                       ['not evaluated']]
    for e in per.values():
        e['status'] = 'fail' if e['failing'] else 'not-evaluated' if e['not_evaluated'] else 'pass'
    return dict(applies=True, rule_set=PRINT_RULE_FAMILIES[fam], profiles=profiles, gap='', runs=runs, per=per)


def _forming_step(manager, route):
    """The route's forming operation (first shape / procure step naming a resolved capability) and the rest."""
    from mech.custom.part_route import resolve_route
    res = resolve_route(manager, route)
    gaps = [dict(operation=o['operation'], status=o['status'], message=o['message']) for o in res['operations']
            if o['status'] in ('unresolved', 'unstated')]
    forming = next((o for o in res['operations'] if o['kind'] in ('shape', 'procure') and o['status'] == 'resolved'),
                   None)
    ext = None
    if forming:
        ext = next((r for r in _all(manager, 'MechAssemblyOperation')
                    if _g(r, 'routing_operation_ref') == forming['operation']), None)
    others = [o['operation'] for o in res['operations'] if forming is None or o['operation'] != forming['operation']]
    return res, forming, (_g(ext, 'build_orientation') or '') if ext else '', gaps, others


# ---- the analysis ----------------------------------------------------------------------------------------------

def part_feasibility(manager, variant='', material='', capability='', route='', wall_nozzle_multiple=2.0,
                     orientation_mode='combined', **_):
    """mech-part-feasibility: can this capability make this part in this material, and in how many pieces."""
    variant, material, capability, route = (str(x or '').strip() for x in (variant, material, capability, route))
    mode = str(orientation_mode or 'combined').strip() or 'combined'
    if mode not in MODES:
        return dict(ok=False, status=400, knob='orientation_mode',
                    error='orientation_mode must be one of %s' % ' | '.join(MODES))
    caps = {_g(c, 'name'): c for c in _all(manager, CAP)}
    if not caps:
        return dict(ok=False, status='refused', knob='ManufacturingCapability rows',
                    error='No ManufacturingCapability rows are loaded, so no tool can be judged. mech seeds none: '
                          'load a module that seeds capabilities (e.g. voron, shopprofiles) or add rows.')
    v = next((r for r in _all(manager, 'MechPartVariant') if _g(r, 'name') == variant), None)
    if v is None:
        names = [_g(r, 'name') for r in _all(manager, 'MechPartVariant')]
        return dict(ok=False, status=404, error='no MechPartVariant named %r' % variant,
                    suggestion=dict(knob='variant', evidence=difflib.get_close_matches(variant, names, n=5, cutoff=0.3)))
    route_info, route_orientation, route_gaps, not_checked = None, '', [], []
    if route:
        if not any(_g(r, 'name') == route for r in _all(manager, 'RoutingDefinition')):
            return dict(ok=False, status=404, error='no RoutingDefinition named %r' % route, suggestion=dict(knob='route'))
        res, forming, route_orientation, route_gaps, not_checked = _forming_step(manager, route)
        route_info = dict(route=route, counts=res['counts'], gaps=route_gaps)
        if forming is None:
            return dict(ok=True, variant=variant, material=material, route=route_info, verdict='undetermined',
                        grade='invalid', capability='',
                        gaps=[g['message'] for g in route_gaps] or ['route %s has no shape / procure step naming a '
                                                                    'ManufacturingCapability row' % route],
                        refusals=[], checks={}, not_evaluated=['every check: no forming capability resolved'],
                        mode=dict(value=mode, label=MODE_LABELS[mode]))
        capability = forming['ref']
    if not capability:
        return dict(ok=False, status='refused', knob='capability',
                    error='name a capability (ManufacturingCapability) or a route whose step names one',
                    suggestion=dict(knob='capability', evidence=sorted(caps)[:20]))
    if capability not in caps:
        return dict(ok=False, status=404, error='Unknown ManufacturingCapability %r.' % capability,
                    suggestion=dict(knob='capability',
                                    evidence=difflib.get_close_matches(capability, list(caps), n=3, cutoff=0.4)))
    lim = _Limits(manager, capability, material)
    checks, refusals, not_evaluated, warnings = {}, [], [], []
    words = []

    # -- material
    mats = lim.materials()
    if not material:
        checks['material'] = dict(status='not-evaluated', reason='no material named (knob: material)')
        lim.missing.append(dict(limit='material', message='no material named (knob: material)'))
    elif not mats:
        checks['material'] = dict(status='not-evaluated', reason='%s states no material:material limit rows' % capability)
        lim.missing.append(dict(limit='material:material', message='%s holds no material:material limit' % capability))
    else:
        hit = next((l for m, l in mats if m == material), None)
        if hit is None:
            msg = '%s is not in the materials of %s (%s)' % (material, capability, ', '.join(sorted(m for m, _ in mats)))
            checks['material'] = dict(status='fail', reason=msg)
            refusals.append(msg)
        else:
            lim.used.append(hit)
            checks['material'] = dict(status='pass', reason='%s is a material of %s' % (material, capability))

    # -- envelope
    box, length_axis, box_missing = part_box(v)
    env = [lim.get('dimension:build_%s' % a) for a in 'xyz']
    pieces = None
    tried, fit, XYZ = None, None, None
    if box is None:
        checks['envelope'] = dict(status='not-evaluated', reason='part size unknown: %s' % ', '.join(box_missing))
        not_evaluated.append('envelope: part size unknown (%s)' % ', '.join(box_missing))
    elif None in env:
        checks['envelope'] = dict(status='not-evaluated', reason='envelope limits missing: %s' % ', '.join(
            'dimension:build_%s' % a for a, e in zip('xyz', env) if e is None))
    else:
        X, Y, Z = XYZ = tuple(float(e['value']) for e in env)
        tried = envelope_orientations(box, X, Y, Z, length_axis)
        fit = next((t for t in tried if t['fits']), None)
        checks['envelope'] = dict(status='pass' if fit else 'fail', envelope_mm=[X, Y, Z], part_mm=box,
                                  orientations=tried, fits=fit)
        if not fit:
            best = min(((k, e, t['orientation']) for t in tried for k, e in t['excess_mm'].items()), key=lambda x: x[1])
            parts = []
            for t in tried:
                parts.append('%s: %s' % (t['orientation'], ', '.join('%s over by %g mm' % (k, e) for k, e in t['excess_mm'].items())))
            refusals.append('%g x %g x %g mm part does not fit the %g x %g x %g mm envelope of %s; smallest excess '
                            '%g mm (%s, %s) [%s]' % (box['x'], box['y'], box['z'], X, Y, Z, capability, best[1], best[2],
                                                     best[0], '; '.join(parts)))

    # -- print orientation: envelope AND print rules per orientation (module doc, PRINT ORIENTATION)
    from mech.custom.part_route import printed_condition
    rules = print_rules_by_orientation(manager, v, capability, material, wall_nozzle_multiple) \
        if mode == 'combined' else dict(applies=False, rule_set='', reason='envelope-only mode: print rules not applied')
    combined = mode == 'combined' and rules['applies']
    orientations, chosen = [], None
    if box is not None:
        specs = BEAM_ORIENTATIONS if combined else tuple((t, t, '') for t in
                                                          ([x['orientation'] for x in tried] if tried else
                                                           ['%s-up' % a for a in 'yxz']))
        for name, up, face in specs:
            t = next((x for x in tried if x['orientation'] == up), None) if tried else None
            cond = printed_condition(up, length_axis or 'z')
            row = dict(orientation=name, build_orientation=up, down_face=face,
                       fits=bool(t and t['fits']), how=(t or {}).get('how', '') if t and t['fits'] else '',
                       material_condition=cond.get('condition', ''), material_condition_words=cond.get('reason', ''))
            if t and t['fits'] and t.get('angle_deg') is not None:
                row['angle_deg'] = t['angle_deg']
            if t is None:
                row['envelope'] = 'not-evaluated (%s)' % checks['envelope'].get('reason', '')
            if XYZ:
                mp_, how_ = orientation_max_piece(box, length_axis, *XYZ, up)
                row.update(max_piece_length_mm=round(mp_, 3) if mp_ is not None else None, max_piece_how=how_)
            else:
                row.update(max_piece_length_mm=None, max_piece_how='envelope limits missing')
            if combined:
                pr = rules['per']['standing' if up == 'z-up' else 'flat-' + face]
                row.update(print_rules=pr['status'], print_rules_failing=[f['words'] for f in pr['failing']],
                           print_rules_not_evaluated=pr['not_evaluated'])
            else:
                row.update(print_rules='not-evaluated', print_rules_failing=[],
                           print_rules_not_evaluated=[rules['reason']])
            row['words'] = '%s (%s%s): %s; print rules %s%s; %s along the length; max piece %s' % (
                name, up, ', %s face on the bed' % face if face else '',
                'fits in one piece (%s)' % row['how'] if row['fits'] else 'does not fit in one piece',
                row['print_rules'], (' (' + '; '.join(row['print_rules_failing'][:3]) + ')') if row['print_rules_failing']
                else (' (' + '; '.join(row['print_rules_not_evaluated'][:2]) + ')') if row['print_rules'] == 'not-evaluated'
                else '', row['material_condition'] or 'condition not derived',
                ('%g mm' % row['max_piece_length_mm']) if row['max_piece_length_mm'] is not None else 'none')
            orientations.append(row)
    if combined:
        passing = [o for o in orientations if o['print_rules'] == 'pass']
        whole = [o for o in passing if o['fits']]
        if whole:
            chosen = min(whole, key=lambda o: (o['material_condition'] != 'printed-XY', orientations.index(o)))
        elif passing and any(o['max_piece_length_mm'] for o in passing):
            chosen = min((o for o in passing if o['max_piece_length_mm']),
                         key=lambda o: (-o['max_piece_length_mm'], o['material_condition'] != 'printed-XY',
                                        orientations.index(o)))
        statuses = {o['print_rules'] for o in orientations}
        if not orientations:
            pstatus = 'not-evaluated'
        elif chosen is not None:
            pstatus = 'pass' if chosen['fits'] else 'split'
        elif passing:
            pstatus = 'fail'            # rule-passing orientations exist, but the section fits none of them
        elif statuses == {'fail'}:
            pstatus = 'fail'
        else:
            pstatus = 'not-evaluated'
        un = [o for o in orientations if o['print_rules'] == 'not-evaluated']
        reason = {'pass': 'the whole part fits %s and its print rules pass' % (chosen or {}).get('orientation'),
                  'split': 'no rule-passing orientation holds the whole part; pieces are counted for %s'
                           % (chosen or {}).get('orientation'),
                  'fail': 'no orientation passes the print rules (%s)' % '; '.join(
                      '%s: %s' % (o['orientation'], '; '.join(o['print_rules_failing'][:2])) for o in orientations
                      if o['print_rules'] == 'fail') if not passing else
                          'the print rules pass only in orientations the cross-section does not fit',
                  'not-evaluated': 'no orientation passes the print rules and %s cannot be judged: %s' % (
                      ', '.join(o['orientation'] for o in un), '; '.join(sorted({x for o in un for x in
                                                                                 o['print_rules_not_evaluated']})))}[pstatus]
        checks['print_rules'] = dict(status=pstatus, applies=True, rule_set=rules['rule_set'],
                                     profiles=rules.get('profiles', []), chosen=chosen and chosen['orientation'],
                                     reason=reason)
        if pstatus == 'not-evaluated':
            for x in sorted({x for o in un for x in o['print_rules_not_evaluated']}):
                lim.missing.append(dict(limit='print rules', message='print rules (%s): %s' % (rules['rule_set'], x)))
        elif pstatus == 'fail':
            refusals.append('print rules (%s) on %s: %s' % (rules['rule_set'], capability, reason))
        elif un:
            for o in un:
                not_evaluated.append('print rules %s: %s' % (o['orientation'], '; '.join(o['print_rules_not_evaluated'])))
            better = [o for o in un if o['fits'] and not chosen['fits'] or
                      (o['max_piece_length_mm'] or 0) > (chosen['max_piece_length_mm'] or 0) + _EPS]
            if better:
                warnings.append('%s %s; chosen %s instead, which passes. Stating the missing limits could allow it' % (
                    ', '.join(o['orientation'] for o in better),
                    'would fit in one piece or give longer pieces but its print rules are not evaluated (%s)' % '; '.join(
                        sorted({x for o in better for x in o['print_rules_not_evaluated']})), chosen['orientation']))
        refused_fit = [o for o in orientations if o['fits'] and o['print_rules'] == 'fail']
        if refused_fit and (chosen is None or not chosen['fits']):
            refusals.append('%s fits %s in one piece but the print rules refuse it: %s' % (
                ', '.join(o['orientation'] for o in refused_fit), capability,
                '; '.join(sorted({w for o in refused_fit for w in o['print_rules_failing']}))[:600]))
    else:
        if fit is not None:
            chosen = next((o for o in orientations if o['build_orientation'] == fit['orientation']), None)
        checks['print_rules'] = dict(status='not-evaluated', applies=False, rule_set='', chosen=None,
                                     reason=rules['reason'])
        not_evaluated.append('print rules: not-evaluated (%s)' % rules['reason'])

    # -- route orientation
    preferred = route_orientation and tried and next((t for t in tried if t['orientation'] == route_orientation), None)
    if preferred:
        checks['envelope']['route_orientation'] = dict(orientation=route_orientation, fits=preferred['fits'])
        if combined:
            ro = [o for o in orientations if o['build_orientation'] == route_orientation]
            checks['envelope']['route_orientation_rules'] = dict(
                orientation=route_orientation, print_rules=sorted({o['print_rules'] for o in ro}),
                chosen=chosen and chosen['orientation'])
            if chosen is not None and route_orientation != chosen['build_orientation']:
                warnings.append('the route prints %s; the chosen orientation is %s (%s): change the route' % (
                    route_orientation, chosen['orientation'], chosen['build_orientation']))
            elif chosen is not None and not preferred['fits']:
                alt = [o for o in orientations if o['fits'] and o['print_rules'] != 'pass']
                warnings.append('the route prints %s, which does not fit %s in one piece, so it is split%s' % (
                    route_orientation, capability, '; %s fits in one piece but its print rules %s' % (
                        ', '.join('%s (%s)' % (o['orientation'], o['build_orientation']) for o in alt),
                        ' / '.join(sorted({'refuse it' if o['print_rules'] == 'fail' else 'are not evaluated'
                                           for o in alt}))) if alt else ''))
        elif not preferred['fits'] and fit:
            warnings.append('the route prints %s, which does not fit %s; %s fits: change the route' % (
                route_orientation, capability, fit['orientation'] + (' on the diagonal' if fit['how'] == 'diagonal' else '')))

    # -- pieces
    one_piece = chosen is not None and chosen['fits'] if combined else fit is not None
    if one_piece:
        words.append('fits %s %s%s' % (chosen['orientation'], chosen['how'], ' at %g deg' % chosen['angle_deg']
                                       if chosen.get('angle_deg') is not None else '') if combined else
                     'fits %s %s%s' % (fit['orientation'], fit['how'],
                                       ' at %g deg' % fit['angle_deg'] if fit.get('angle_deg') is not None else ''))
    elif tried is not None and (not combined or chosen is not None):
        longest = max(box.values())
        key = length_axis if box[length_axis] == longest else max(box, key=box.get)
        mp = lim.get('dimension:max_piece_length', need=False)
        if mp is None:
            pieces = dict(status='not-evaluated', reason='%s states no dimension:max_piece_length' % capability)
            if combined:
                pieces['orientation_max_piece_length_mm'] = chosen['max_piece_length_mm']
                pieces['orientation'] = chosen['orientation']
        else:
            maxp, basis = float(mp['value']), 'stated'
            if combined and chosen['max_piece_length_mm'] is not None and chosen['max_piece_length_mm'] < maxp - _EPS:
                maxp, basis = chosen['max_piece_length_mm'], 'orientation'
            n = int(math.ceil(longest / maxp - 1e-12))
            each = longest / n
            pbox = dict(box)
            pbox[key] = each
            ptried = envelope_orientations(pbox, X, Y, Z, length_axis)
            if combined:
                pfit = next((t for t in ptried if t['fits'] and t['orientation'] == chosen['build_orientation']), None)
            else:
                pfit = next((t for t in ptried if t['fits']), None)
            pieces = dict(status='pass' if pfit else 'fail', count=n, max_piece_length_mm=maxp,
                          lengths_mm=[round(each, 3)] * n, sum_mm=round(each * n, 6),
                          rule='ceil(%g / %g) = %d equal pieces of %g mm' % (longest, maxp, n, round(each, 3)),
                          piece_fits=pfit)
            if combined:
                pieces.update(orientation=chosen['orientation'], basis=basis, stated_mm=float(mp['value']),
                              material_condition=chosen['material_condition'],
                              basis_words=('the stated dimension:max_piece_length %g mm' % float(mp['value']))
                              if basis == 'stated' else ('%s: %s (shorter than the stated %g mm)' % (
                                  chosen['orientation'], chosen['max_piece_how'], float(mp['value']))))
    if pieces is not None:
        checks['pieces'] = pieces

    # -- minimum wall
    wall, which, why = known_wall(v)
    if wall is None:
        checks['min_wall'] = dict(status='not-evaluated', reason=why)
        not_evaluated.append('min_wall: ' + why)
    else:
        nz = lim.get('scale:nozzle_diameter')
        mw = lim.get('scale:min_wall', need=False)
        if nz is None:
            checks['min_wall'] = dict(status='not-evaluated', wall_mm=wall,
                                      reason='%s states no scale:nozzle_diameter' % capability)
        else:
            k = float(wall_nozzle_multiple or 2.0)          # unset in a solution graph -> the stated default
            need = k * float(nz['value'])
            rule = '%g x nozzle %g mm = %g mm' % (k, float(nz['value']), need)
            if mw is not None and float(mw['value']) > need:
                need, rule = float(mw['value']), 'scale:min_wall %g mm' % float(mw['value'])
            ok = wall + _EPS >= need
            checks['min_wall'] = dict(status='pass' if ok else 'fail', wall_mm=wall, thinnest=which, required_mm=need,
                                      rule=rule)
            if not ok:
                refusals.append('wall %g mm < %s on %s (thinnest: %s)' % (wall, rule, capability, which))

    # -- verdict and grade
    uncited = [dict(limit='%s:%s' % (l['group'], l['key']) + ('@' + l['material_scope'] if l['material_scope'] else ''),
                    name=l['name'], why='; '.join(uncited_reasons(l))) for l in lim.used if uncited_reasons(l)]
    if combined and chosen is not None:
        # the limits the chosen orientation's print rules read (standing: nozzle only; lying: + overhang / bridge)
        from mech.custom.lattice_print_rules import lattice_print_rules
        for prof in rules.get('profiles', []):
            r = rules['runs'].get(prof) or {}
            if chosen['down_face'] and r.get('ok'):
                r = lattice_print_rules(manager, profile=prof, capability=capability, orientation='flat',
                                        down_face=chosen['down_face'], material=material,
                                        wall_nozzle_multiple=wall_nozzle_multiple)
            for u in r.get('uncited') or []:
                if u['limit'] not in [x['limit'] for x in uncited]:
                    uncited.append(u)
    gaps = [m['message'] for m in lim.missing] + [g['message'] for g in route_gaps]
    grade = 'invalid' if lim.missing else 'provisional' if uncited else 'valid'
    failed = [k for k, c in checks.items() if c.get('status') == 'fail' and k not in ('pieces', 'print_rules')]
    if lim.missing:
        verdict = 'undetermined'
    elif combined:
        hard = [k for k in failed if k != 'envelope']
        if hard or checks['print_rules']['status'] == 'fail':
            verdict = 'infeasible'
        elif one_piece:
            verdict = 'feasible'
        elif pieces and pieces.get('status') == 'pass':
            verdict = 'feasible-in-%d-pieces' % pieces['count']
        else:
            verdict = 'infeasible'
    elif not failed:
        verdict = 'feasible'
    elif failed == ['envelope'] and pieces and pieces.get('status') == 'pass':
        verdict = 'feasible-in-%d-pieces' % pieces['count']
    else:
        verdict = 'infeasible'
    out = dict(ok=True, variant=variant, material=material, capability=capability, verdict=verdict, grade=grade,
               checks=checks, refusals=refusals, gaps=gaps, uncited=uncited, not_evaluated=not_evaluated,
               warnings=warnings,
               summary='; '.join(words + refusals) or verdict)
    out['mode'] = dict(value=mode, label=MODE_LABELS[mode])
    out['orientations'] = orientations
    out['chosen_orientation'] = chosen
    out['max_piece_length_mm'] = chosen['max_piece_length_mm'] if chosen else None
    out['print_rules'] = ('%s (%s)' % (checks['print_rules']['status'], checks['print_rules']['reason'])) \
        if combined else 'not-evaluated (%s)' % rules['reason']
    if combined and chosen is not None:
        out['material_condition'] = printed_condition(chosen['build_orientation'], length_axis or 'z')
    elif not combined and checks.get('envelope', {}).get('fits'):
        out['material_condition'] = printed_condition(checks['envelope']['fits']['orientation'], length_axis or 'z')
    if route_info is not None:
        route_info['checked_operation'] = forming['operation']
        route_info['not_checked_v1'] = not_checked
        out['route'] = route_info
    return out
