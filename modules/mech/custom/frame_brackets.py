"""
@module mech.custom.frame_brackets

Bracket corner (EMBEDDED_PLAN_SET_REVIEW_R1 §8; ruling, Dustin 2026-11-28: "build both corner options, the three-way
cube and brackets, so we have two structural options"). The open-frame generator's corner='bracket' option; called by
furniture_frames.open_frame, never on its own.

THE CORNER LAYOUT. No cube fills the corner, so the beams meet each other:
  * the 4 posts run the FULL height, from the floor (z = 0) to the top (z = H);
  * the 8 rails (4 along x, 4 along y; a bottom ring and a top ring) run BETWEEN the posts and their ends butt flat
    against a post face. At each corner the x-rail lands on the post face that faces along x and the y-rail on the
    post face that faces along y, so the two rails never touch each other;
  * one L bracket per rail end (2 per corner, 16 in all) sits in the inside corner between the rail and the post,
    in the vertical plane of that rail: one leg flat on the rail's inner horizontal face (the top face of a bottom
    rail, the bottom face of a top rail), the other leg flat on the post face the rail butts into. Each leg is held
    by screws into T-nuts in the slot under it (screws_per_leg = 2: two screws in line along the slot).
  Beam lengths (outer dimensions W x D x H, profile P, every outer face flush):
      L_post = H              (4 posts)
      L_x    = W - 2P         (4 rails along x, between the post faces)
      L_y    = D - 2P         (4 rails along y)

WHICH BRACKET. The catalogue brackets (NopSCADlib bracket-corner-20/40, bracket-inner-20/40) are checked against the
profile from their rows (series, leg width, hole clearance per fit_checks.clearance_hole, the slot their nut or leg
must fit, holes per leg); the first that passes is used. None passes for the printed lattice today (catalogue_fit()
says why per variant), so the bracket is the parametric recipe 'corner-bracket' (parametric_parts; a NEW Polari
design, never a source claim), its numbers derived here from the system row and the catalogue screw:
      screw    the largest thread fit_checks.SLOT_THREADS lets the slot take (M6 for slot-B8/30, M5 for slot-B6/20),
               or the thread of the T-nut that fits
      t        = nominal screw diameter d (knob)
      width    = P - 2 x the system corner radius (the flat of the face)
      hole     = ISO 273 medium clearance (the size fit_checks.clearance_hole asks for)
      hole 1   = t + k + dk/2 + 0.5 (this head clears the OTHER leg's hole-1 head, which stands t + k off that leg's
               mount face, by 0.5 mm; the heads' closest rims are then sqrt 2 x 0.5 apart. The first rule,
               t + dk/2 + 0.5, cleared only the other leg's face and the FreeCAD probe found the two heads overlapping)
      pitch    = P                (hole 2 one profile size further along the slot)
      leg      = hole 1 + pitch + dk/2 + 1.0 (the head of hole 2 stays 1 mm inside the leg end)
      tab      = bracket_tab_mm (0 = none); width = slot opening - 0.4, as the corner cube key

WHAT THE SCREWS THREAD INTO. A T-nut in the slot. tnut_fit() checks each catalogue T-nut of that slot opening from its
row against the lattice slot (thread allowed by SLOT_THREADS; stem width <= opening; body width <= undercut; body
height <= depth - lip; stem height <= lip; and the body's bounding-box corner under the 45 degree undercut flanks of
extrusion_lattice._slot_parts, whose floor is as wide as the opening: lip + thickness + width/2 <= depth + opening/2,
since the rows record no chamfer or rounding of the body). When no T-nut fits, every bracket screw position is written
as an INVALID joint with the reason (no screw, no nut placed), exactly as the generator does for an unfastenable beam
end, and the result lists what is missing. For a sloped slot (system slot_lip_underside_deg > 0, flat-printable slot) a flat-shouldered catalogue nut is refused
(it would touch each lip on an edge), and a nut of the recipe family tslot-nut-sloped (custom/flat_slot, a new design
with a captive ISO 4035 nut) is checked by flat_slot.fit: body section inside the hexagonal cavity with its clearance,
45 deg shoulders = the lip angle, stem in the opening, pocket walls; the screw must then reach the captive nut's
bottom (screw_min_depth_mm). A sliding nut goes in from a beam end: the rail nuts must be in the rail
before the rail is fitted between two posts; the post nuts go in from the post's open bottom or top end.
"""
import json
from mech.custom.gdt_coverage import coverage_of as _coverage_of
import math

from mech.custom.library_rows import _all, _g

#: bumped when a bracket rule above changes (hashed into the assembly name, with corner='bracket').
BRACKET_RULE = 'bracket-corner-1'
FAMILY = 'corner-bracket'
FORMULA = ('L_post = height, L_x = width - 2P, L_y = depth - 2P (posts run full height; the rails butt into the post '
           'faces; one L bracket per rail end in the rail-post inside corner)')
HEAD_GAP_MM = 0.5
END_MARGIN_MM = 1.0
TAB_CLEARANCE_MM = 0.4
CATALOGUE_BRACKET_FAMILIES = ('bracket-corner', 'bracket-inner')
TNUT_FAMILIES = ('tnut-sliding', 'tnut-hammer', 'tslot-nut-sloped')   # + the flat-printable slot's recipe nut (flat_slot)


def _jl(row, key, default):
    try:
        return json.loads(_g(row, key) or '')
    except (TypeError, ValueError):
        return default


def _variants(manager):
    return {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}


def _features(manager, variant):
    return [f for f in _all(manager, 'MechFeature') if _g(f, 'variant_ref') == variant]


def system_row(manager, name):
    """The MechExtrusionSystem row as a dict of its slot / pitch / corner fields."""
    row = next((r for r in _all(manager, 'MechExtrusionSystem') if _g(r, 'name') == name), None)
    if row is None:
        return None
    keys = ('name', 'pitch_mm', 'slot_opening_mm', 'slot_lip_mm', 'slot_depth_mm', 'slot_undercut_mm',
            'corner_radius_mm', 'end_tap')
    out = {k: (_g(row, k) if k in ('name', 'end_tap') else float(_g(row, k))) for k in keys}
    try:                                                 # flat-printable slot: only a row that slopes its lips
        theta = float(_g(row, 'slot_lip_underside_deg') or 0.0)
    except (TypeError, ValueError):
        theta = 0.0
    if theta > 0:
        out['slot_lip_underside_deg'] = theta
    return out


def slot_threads_key(sysd):
    """fit_checks.SLOT_THREADS key for a lattice slot (old 'slot-B<opening>/<series>' form, by the numbers)."""
    return 'slot-B%g/%g' % (sysd['slot_opening_mm'], sysd['pitch_mm'])


def _sloped_tnut_fit(nut, d, sysd):
    """tnut_fit for the flat-printable slot's recipe nut (family tslot-nut-sloped): the body section against the
    sloped cavity (flat_slot.fit), the thread against SLOT_THREADS; the screw must reach through the captive nut."""
    from mech.custom import flat_slot
    from mech.custom.fit_checks import SLOT_THREADS
    from mech.custom.parametric_parts import SLOPED_NUT_DIMS
    p = {k: float(d[k]) for k in SLOPED_NUT_DIMS}
    thread = 'M%g' % p['screw_d_mm']
    problems = []
    allowed = SLOT_THREADS.get(slot_threads_key(sysd))
    if allowed is None:
        problems.append('%s is not in fit_checks.SLOT_THREADS: the thread is unassessed' % slot_threads_key(sysd))
    elif thread not in allowed:
        problems.append('thread %s: the %s slot takes %s (fit_checks.SLOT_THREADS)' % (
            thread, slot_threads_key(sysd), ', '.join(allowed)))
    geo, words = flat_slot.fit(p, sysd)
    problems += geo
    bottom = p['nut_top_mm'] + p['nut_height_mm']
    lip = sysd['slot_lip_mm']
    return dict(variant=_g(nut, 'name'), thread=thread, ok=not problems, problems=problems,
                insertion='slide (from a beam end: the body is wider than the opening both ways)',
                stem_mm=p['stem_height_mm'], body_mm=[round(2 * flat_slot.body_polygon(p)['shoulder_end'][0], 6),
                                                     round(bottom - lip, 6)],
                flank_mm=dict(min_clearance=words['min_clearance_mm'], clearance=p['clearance_mm']),
                length_mm=p['length_mm'], thread_depth_mm=p['nut_height_mm'],
                screw_min_depth_mm=bottom, bearing_area_mm2=words['bearing_area_mm2'],
                shoulder_deg=p['shoulder_deg'], captive_nut_af_mm=p['nut_af_mm'])


def tnut_fit(nut, sysd):
    """-> {variant, thread, ok, problems, insertion, stem_mm, ...}: one T-nut row against one lattice slot."""
    from mech.custom.fit_checks import SLOT_THREADS
    d = _jl(nut, 'dims_json', {})
    if 'shoulder_deg' in d:                              # the flat-printable slot's recipe nut
        return _sloped_tnut_fit(nut, d, sysd)
    ax = _jl(nut, 'axis_values_json', {})
    w, lip, depth, under = (sysd['slot_opening_mm'], sysd['slot_lip_mm'], sysd['slot_depth_mm'],
                            sysd['slot_undercut_mm'])
    thread = 'M%g' % float(d.get('d', -1))
    body_w, body_h, height = float(d.get('width_bottom', -1)), float(d.get('thickness', -1)), float(d.get('height', -1))
    stem_w, stem_h = float(d.get('slot_w', -1)), round(height - body_h, 6)
    problems = []
    key = slot_threads_key(sysd)
    allowed = SLOT_THREADS.get(key)
    if allowed is None:
        problems.append('%s is not in fit_checks.SLOT_THREADS: the thread is unassessed' % key)
    elif thread not in allowed:
        problems.append('thread %s: a %g mm opening at %g mm pitch (%s) takes %s (fit_checks.SLOT_THREADS)' % (
            thread, w, sysd['pitch_mm'], key, ', '.join(allowed)))
    if stem_w > w:
        problems.append('stem %g mm wider than the %g mm opening' % (stem_w, w))
    if body_w > under:
        problems.append('body %g mm wider than the %g mm undercut' % (body_w, under))
    if body_h > depth - lip:
        problems.append('body %g mm taller than the %g mm under the lip (depth %g - lip %g)' % (
            body_h, depth - lip, depth, lip))
    if stem_h > lip:
        problems.append('stem %g mm stands proud of the %g mm lip (the bracket would not seat)' % (stem_h, lip))
    corner, limit = lip + body_h + body_w / 2, depth + w / 2
    if corner > limit + 1e-9:
        problems.append('body corner hits the 45 deg undercut flank: lip + thickness + width/2 = %g + %g + %g = %g > '
                        'depth + opening/2 = %g + %g = %g (the row records no chamfer or rounding, so its bounding box '
                        'is checked)' % (lip, body_h, body_w / 2, round(corner, 6), depth, w / 2, limit))
    theta = float(sysd.get('slot_lip_underside_deg') or 0.0)
    if theta > 0:                                        # a flat-shouldered catalogue nut in a sloped slot
        problems.append('the slot lip underside slopes %g deg: this flat-shouldered body would touch each lip only '
                        'along an edge (no bearing face); it needs %g deg shoulders (family tslot-nut-sloped)' % (
                            theta, theta))
    return dict(variant=_g(nut, 'name'), thread=thread, ok=not problems, problems=problems,
                insertion=ax.get('insertion', 'undetermined'), stem_mm=stem_h, body_mm=[body_w, body_h],
                flank_mm=dict(corner=round(corner, 6), limit=limit),
                length_mm=float(d.get('length', -1)), thread_depth_mm=height)


def tnut_candidates(manager, sysd):
    """Every catalogue T-nut row whose slot width is this slot's opening, checked (the fitting ones first, larger
    threads first)."""
    out = [tnut_fit(v, sysd) for v in _all(manager, 'MechPartVariant')
           if _g(v, 'family_ref') in TNUT_FAMILIES
           and abs(float(_jl(v, 'dims_json', {}).get('slot_w', _jl(v, 'dims_json', {}).get('slot_opening_mm', -1)))
                   - sysd['slot_opening_mm']) < 1e-9]
    return sorted(out, key=lambda c: (not c['ok'], -float(c['thread'][1:]), c['variant']))


def _iso273_medium(d):
    from mech.custom.fit_checks import ISO_273_CLEARANCE
    row = ISO_273_CLEARANCE.get(float(d))
    return row[1] if row else -1.0


def catalogue_fit(manager, P, sysd):
    """{variant: [problems]} for every catalogue bracket against profile P and its slot (an empty list = fits)."""
    from mech.custom.fit_checks import SLOT_THREADS
    out = {}
    allowed = SLOT_THREADS.get(slot_threads_key(sysd)) or ()
    w, lip, depth = sysd['slot_opening_mm'], sysd['slot_lip_mm'], sysd['slot_depth_mm']
    for v in sorted(_all(manager, 'MechPartVariant'), key=lambda r: _g(r, 'name')):
        fam = _g(v, 'family_ref')
        if fam not in CATALOGUE_BRACKET_FAMILIES:
            continue
        d = _jl(v, 'dims_json', {})
        bad = []
        if float(d.get('series', -1)) != P:
            bad.append('series %g, not the %d mm profile' % (float(d.get('series', -1)), P))
        thread = 'M%g' % float(d.get('screw_d', -1))
        if thread not in allowed:
            bad.append('its %s screw/nut is not one the %s slot takes (%s)' % (thread, slot_threads_key(sysd),
                                                                              ', '.join(allowed) or 'unassessed'))
        if fam == 'bracket-corner':
            if float(d.get('size_z', 1e9)) > P:
                bad.append('leg width %g mm overhangs the %d mm face' % (float(d['size_z']), P))
            need = _iso273_medium(d.get('screw_d', -1))
            if float(d.get('hole_d', -1)) < need:
                bad.append('hole %g mm is below the ISO 273 medium clearance %g mm for %s (fit_checks.clearance_hole)'
                           % (float(d.get('hole_d', -1)), need, thread))
            per_leg = int(d.get('hole_count', 0)) // 2
            if per_leg < 2:
                bad.append('%d screw per leg: one fastener is a pivot, rotation about it is friction-held '
                           '(dof_solver)' % per_leg)
        else:
            bad.append('fastening mode %s: its legs ride INSIDE the slot and grub screws push on the slot floor; '
                       'no clamp-on face' % d.get('fastening_mode', '?'))
            tw, th = float(d.get('tab_width', -1)), float(d.get('tab_height', -1))
            if lip + th + tw / 2 > depth + w / 2 + 1e-9:
                bad.append('leg section %g x %g hits the 45 deg undercut flank (%g + %g + %g = %g > %g)' % (
                    tw, th, lip, th, tw / 2, lip + th + tw / 2, depth + w / 2))
            prof = sorted({p for f in _features(manager, _g(v, 'name'))
                           for p in _jl(f, 'dims_json', {}).get('mate_axes', {}).get('source_profile', [])})
            if prof:
                bad.append('cited for source profile %s only (fit_checks.feature_axis_requirements); the lattice beam '
                           'is not that profile' % ', '.join(prof))
        out[_g(v, 'name')] = bad
    return out


#: screw families whose head seats flat on the bracket, so the same plain clearance hole serves each: the default
#: button head, the socket cap screw and the hexagon head screw. A countersunk head needs a countersunk hole and is
#: not one of them. family -> (standard, the dims keys of head diameter / head height / drive size)
DEFAULT_SCREW_FAMILY = 'iso7380-1'
FLAT_SEAT_SCREWS = {
    'iso7380-1': ('ISO 7380-1', 'dk', 'k', 's_mean'),
    'iso4762': ('ISO 4762', 'dk_max', 'k', 's_mean'),
    'iso4017': ('ISO 4017', None, 'k', 's'),      # head envelope = the hexagon across corners, 2 s / sqrt(3)
}


def screw_head(manager, size, family=DEFAULT_SCREW_FAMILY):
    """Head dims of one thread size of a flat-seat screw family from the catalogue rows (all lengths share them) +
    its lengths. dk is the head's envelope diameter: for a hexagon head the diameter across corners."""
    if family not in FLAT_SEAT_SCREWS:
        return None
    std, k_dk, k_k, k_s = FLAT_SEAT_SCREWS[family]
    rows = [v for v in _all(manager, 'MechPartVariant') if _g(v, 'family_ref') == family
            and _g(v, 'name').startswith('%s-%sx' % (family, size))]
    if not rows:
        return None
    d = _jl(rows[0], 'dims_json', {})
    dk = float(d[k_dk]) if k_dk else round(2.0 * float(d[k_s]) / math.sqrt(3.0), 6)
    return dict(size=size, d=float(d['d']), dk=dk, k=float(d[k_k]), s=float(d[k_s]), family=family, standard=std,
                lengths=sorted(float(_jl(r, 'dims_json', {})['L']) for r in rows))


def design(P, sysd, head, tab_mm=0.0):
    """The corner-bracket recipe for profile P, its slot system and the screw head (module doc rules); pure."""
    from mech.custom.parametric_parts import SCHEMA
    t = head['d']
    first = t + head['k'] + head['dk'] / 2 + HEAD_GAP_MM
    pitch = float(P)
    leg = first + pitch + head['dk'] / 2 + END_MARGIN_MM
    width = P - 2 * sysd['corner_radius_mm']
    hole = _iso273_medium(head['d'])
    tab_w = sysd['slot_opening_mm'] - TAB_CLEARANCE_MM if tab_mm > 0 else 0.0
    p = dict(width_mm=width, leg_a_mm=leg, leg_b_mm=leg, thickness_mm=t, hole_diameter_mm=hole, hole_first_mm=first,
             hole_pitch_mm=pitch, tab_width_mm=tab_w, tab_depth_mm=float(tab_mm))
    derivation = dict(
        thickness_mm='= screw d %g (knob)' % t,
        width_mm='= P - 2 x corner radius = %d - 2 x %g = %g' % (P, sysd['corner_radius_mm'], width),
        hole_diameter_mm='= ISO 273 medium for %s = %g' % (head['size'], hole),
        hole_first_mm='= t + k + dk/2 + %g = %g + %g + %g + %g = %g' % (HEAD_GAP_MM, t, head['k'], head['dk'] / 2,
                                                                       HEAD_GAP_MM, first),
        hole_pitch_mm='= P = %g' % pitch,
        leg_mm='= hole 1 + pitch + dk/2 + %g = %g + %g + %g + %g = %g' % (END_MARGIN_MM, first, pitch, head['dk'] / 2,
                                                                       END_MARGIN_MM, leg),
        tab='none' if not tab_mm else 'width = opening - %g = %g, depth %g' % (TAB_CLEARANCE_MM, tab_w, tab_mm),
        new_design=True, source='Polari design (bracket corner, 2026-11-28); not a source claim')
    return dict(schema=SCHEMA, family=FAMILY, units='mm', parameters=p, features=[]), derivation


# ---- the frame ----------------------------------------------------------------------------------------------------

def _rot_cols(c0, c1, c2):
    """Row-major rotation matrix whose columns are c0, c1, c2."""
    return [[c0[i], c1[i], c2[i]] for i in range(3)]


def _matmul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _transpose(A):
    return [[A[j][i] for j in range(3)] for i in range(3)]


def _mv(R, v):
    return [sum(R[i][k] * v[k] for k in range(3)) for i in range(3)]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _legs(manager, variant):
    """[(face feature, [hole features], thickness)] per leg, sorted by face name: a leg is a mount face (kind 'face',
    normal n) and the bores whose axis is n. The first leg goes on the post, the second on the rail."""
    feats = _features(manager, variant)
    vdims = _jl(next(v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == variant), 'dims_json', {})
    t = float(vdims.get('thickness_mm', vdims.get('base_thickness', -1)))
    legs = []
    for f in sorted((f for f in feats if _g(f, 'kind') == 'face'), key=lambda f: _g(f, 'name')):
        n = [round(v) for v in _jl(f, 'axis_json', [])]
        holes = sorted((h for h in feats if _g(h, 'kind') == 'bore' and [round(v) for v in _jl(h, 'axis_json', [])] == n),
                       key=lambda h: math.sqrt(sum(v * v for v in _jl(h, 'origin_json', [0, 0, 0]))))
        tabs = [k for k in feats if _g(k, 'kind') == 'key' and [round(v) for v in _jl(k, 'axis_json', [])] == n]
        legs.append(dict(face=f, n=n, holes=holes, tabs=tabs, t=t))
    return legs


def bracket_frame(manager, W, D, H, P, profile, kind_used, kind, beam_material, base_params, beam_row, part_from_source,
                  bracket_variant='', tnut_variant='', screws_per_leg=2, bracket_tab_mm=0.0,
                  bracket_material='pla', generator='open-frame', version='', prov='pfp-1b', beam_r=None, notes=(),
                  screw_family=''):
    from mech.custom.parametric_assembly import ParametricAssembly, revision
    bracket_material = bracket_material or 'pla'          # None / '' from a no-code form = the default
    screw_family = screw_family or DEFAULT_SCREW_FAMILY   # likewise; hashed into the name only when not the default
    if screw_family not in FLAT_SEAT_SCREWS:
        return dict(ok=False, error='screw_family %r is not a flat-seat screw family this bracket takes' % screw_family,
                    suggestion=dict(knob='screw_family', evidence=sorted(FLAT_SEAT_SCREWS)))
    try:
        spl = 2 if screws_per_leg in (None, '') else int(screws_per_leg)
        tab = float(bracket_tab_mm or 0)
    except (TypeError, ValueError):
        return dict(ok=False, error='screws_per_leg must be 1 or 2 and bracket_tab_mm a number',
                    suggestion=dict(knob='screws_per_leg / bracket_tab_mm'))
    if spl not in (1, 2):
        return dict(ok=False, error='screws_per_leg must be 1 or 2 (the bracket has two holes per leg)',
                    suggestion=dict(knob='screws_per_leg', evidence=[1, 2]))
    lengths = {'x': W - 2 * P, 'y': D - 2 * P, 'z': H}
    short = [a for a, L in lengths.items() if L <= 0]
    if short:
        return dict(ok=False, error='outer dimension too small for two %d mm posts along %s (%s)' % (
            P, ', '.join(short), FORMULA), suggestion=dict(knob='width_mm / depth_mm', evidence=lengths))

    # ---- beams first (their rows name the system) --------------------------------------------------------------
    beam_v = {}
    for axis, L in lengths.items():
        bname, err = beam_row(manager, profile, L, beam_material)
        if err:
            return dict(ok=False, error=err, suggestion=dict(knob='beam_material'))
        out = part_from_source(manager, source='MechExtrusionBeam:' + bname)
        if not out.get('ok'):
            return dict(ok=False, error='beam %s: %s' % (bname, out.get('error')), detail=out)
        beam_v[axis] = out['variant']
    variants = _variants(manager)
    series = _jl(variants[beam_v['z']], 'axis_values_json', {}).get('series', '')
    sysd = system_row(manager, series)
    if sysd is None:
        return dict(ok=False, error='no MechExtrusionSystem row %r for the beam' % series,
                    suggestion=dict(knob='profile_mm'))

    # ---- T-nut: the screws thread into it ----------------------------------------------------------------------
    cands = tnut_candidates(manager, sysd)
    if tnut_variant:
        nv = variants.get(tnut_variant)
        if nv is None:
            return dict(ok=False, error='no MechPartVariant named %r' % tnut_variant, suggestion=dict(knob='tnut_variant'))
        nut = tnut_fit(nv, sysd)
    else:
        nut = cands[0] if cands and cands[0]['ok'] else None
    from mech.custom.fit_checks import SLOT_THREADS
    allowed = SLOT_THREADS.get(slot_threads_key(sysd)) or ()
    size = nut['thread'] if nut else (max(allowed, key=lambda s: float(s[1:])) if allowed else '')
    head = screw_head(manager, size, screw_family) if size else None
    if head is None:
        return dict(ok=False, error='no ' + FLAT_SEAT_SCREWS[screw_family][0] + ' screw rows for %r (the slot %s takes %s)' % (
            size, slot_threads_key(sysd), ', '.join(allowed) or 'nothing assessed'), suggestion=dict(knob='tnut_variant'))
    lip, depth = sysd['slot_lip_mm'], sysd['slot_depth_mm']
    if tab:
        room = lip - (nut['stem_mm'] if nut and nut['ok'] else 0.0)
        if not 0 < tab <= room + 1e-9:
            return dict(ok=False, error='bracket_tab_mm %g does not fit: the tab sits in the slot opening above the '
                                        'T-nut stem, room = lip %g - stem %g = %g' % (
                                            tab, lip, nut['stem_mm'] if nut and nut['ok'] else 0.0, room),
                        suggestion=dict(knob='bracket_tab_mm', evidence=room))

    # ---- bracket ----------------------------------------------------------------------------------------------
    cat = catalogue_fit(manager, P, sysd)
    recipe, derivation = None, {}
    if bracket_variant:
        if bracket_variant not in variants:
            return dict(ok=False, error='no MechPartVariant named %r' % bracket_variant,
                        suggestion=dict(knob='bracket_variant'))
        if cat.get(bracket_variant):
            return dict(ok=False, error='bracket %s does not fit the %d mm lattice profile: %s' % (
                bracket_variant, P, '; '.join(cat[bracket_variant])), suggestion=dict(knob='bracket_variant',
                                                                                     evidence=cat))
        br_v, br_source = bracket_variant, 'given'
    else:
        fits = [v for v, bad in cat.items() if not bad]
        if fits:
            br_v, br_source = fits[0], 'catalogue'
        else:
            recipe, derivation = design(P, sysd, head, tab)
            out = part_from_source(manager, source='parametric:' + FAMILY, recipe=json.dumps(recipe),
                                   material=bracket_material or '')
            if not out.get('ok'):
                return dict(ok=False, error='corner bracket recipe: %s' % out.get('error'), detail=out)
            br_v, br_source = out['variant'], 'recipe corner-bracket (new design, not a source claim)'
    legs = _legs(manager, br_v)
    if len(legs) != 2 or any(len(lg['holes']) < spl for lg in legs):
        return dict(ok=False, error='bracket %s needs two mount faces with %d hole(s) each' % (br_v, spl),
                    suggestion=dict(knob='bracket_variant'))
    if tab and not all(lg['tabs'] for lg in legs):
        return dict(ok=False, error='bracket %s has no slot tab' % br_v, suggestion=dict(knob='bracket_tab_mm'))
    variants = _variants(manager)
    bp = _jl(variants[br_v], 'dims_json', {})
    leg_len = max(float(bp.get('leg_a_mm', bp.get('size_y', 0))), float(bp.get('leg_b_mm', bp.get('size_x', 0))))
    if 2 * (P + leg_len) > H or 2 * leg_len > min(lengths['x'], lengths['y']):
        return dict(ok=False, error='the brackets (leg %g mm) at the two ends of a post or rail would overlap: need '
                                    'height >= 2 x (P + leg) = %g and rails >= 2 x leg = %g' % (
                                        leg_len, 2 * (P + leg_len), 2 * leg_len),
                    suggestion=dict(knob='width_mm / depth_mm / height_mm'))

    # ---- screw length: through the whole nut, tip off the slot floor -------------------------------------------
    screw_v, fasten_problems = '', []
    t = legs[0]['t']
    if nut is None:
        fasten_problems.append('no catalogue T-nut fits the %s slot (opening %g, lip %g, depth %g, undercut %g): %s' % (
            series, sysd['slot_opening_mm'], lip, depth, sysd['slot_undercut_mm'],
            '; '.join('%s: %s' % (c['variant'], ', '.join(c['problems'])) for c in cands) or
            'there is no T-nut row for a %g mm opening' % sysd['slot_opening_mm']))
    elif not nut['ok']:
        fasten_problems.append('T-nut %s does not fit the %s slot: %s' % (nut['variant'], series,
                                                                          '; '.join(nut['problems'])))
    else:
        lo, hi = t + nut.get('screw_min_depth_mm', lip + nut['body_mm'][1]), t + depth
        L = next((x for x in head['lengths'] if lo - 1e-9 <= x <= hi + 1e-9), None)
        if L is None:
            fasten_problems.append('no %s %s length in [t + lip + nut thickness, t + depth] = [%g, %g] '
                                   '(catalogue: %s)' % (head['standard'], size, lo, hi, ', '.join('%g' % x for x in head['lengths'])))
        else:
            screw_v = '%s-%sx%g' % (screw_family, size, L)
        if spl == 2 and nut['length_mm'] > float(bp.get('hole_pitch_mm', 1e9)) + 1e-9:
            fasten_problems.append('two T-nuts %g mm long do not fit end to end at the %g mm hole pitch' % (
                nut['length_mm'], float(bp['hole_pitch_mm'])))
    fastenable = not fasten_problems

    # ---- the assembly name --------------------------------------------------------------------------------------
    params = dict(base_params, corner='bracket', bracket_rule=BRACKET_RULE, bracket_variant=bracket_variant or '',
                  tnut_variant=tnut_variant or '', screws_per_leg=spl, bracket_tab_mm=tab,
                  bracket_material=bracket_material or '')
    if screw_family != DEFAULT_SCREW_FAMILY:
        params['screw_family'] = screw_family
    nut_v = nut['variant'] if nut and fastenable else ''
    # the parts actually chosen from the rows are hashed too: a new catalogue row (a T-nut that fits) gives a NEW
    # assembly name, and the rows written under the old name keep their meaning
    params['resolved'] = dict(bracket=br_v, tnut=nut_v, screw=screw_v)
    rev = revision(params)
    name = 'pa-%s@%s' % (generator, rev[:12])
    pa = ParametricAssembly(name, 'Open frame %g x %g x %g (profile %d, bracket corners)' % (W, D, H, P))
    h = P / 2.0
    for r, z in (('b', h), ('t', H - h)):
        for iy, y in ((0, h), (1, D - h)):
            pa.part('beam-x-%s%d' % (r, iy), '', {}, '', placement=(P, y, z), existing=beam_v['x'], rotation=beam_r['x'])
        for ix, x in ((0, h), (1, W - h)):
            pa.part('beam-y-%s%d' % (r, ix), '', {}, '', placement=(x, P, z), existing=beam_v['y'], rotation=beam_r['y'])
    for ix, x in ((0, h), (1, W - h)):
        for iy, y in ((0, h), (1, D - h)):
            pa.part('post-%d%d' % (ix, iy), '', {}, '', placement=(x, y, 0.0), existing=beam_v['z'], rotation=beam_r['z'])
    beam_f = {a: _features(manager, v) for a, v in beam_v.items()}

    def slot_on(axis, out_dir, along):
        """The beam slot feature on the face whose assembly outward normal is out_dir, covering `along` (mm)."""
        local = [round(v) for v in _mv(_transpose(beam_r[axis]), out_dir)]
        for f in beam_f[axis]:
            if _g(f, 'kind') != 'slot':
                continue
            o, ext = _jl(f, 'origin_json', [0, 0, 0]), float(_g(f, 'extent_mm') or 0)
            if [round(v) for v in _jl(f, 'dims_json', {}).get('outward', [])][:2] == local[:2] \
                    and o[2] - 1e-6 <= along <= o[2] + ext + 1e-6:
                return f
        return None

    def beam_along(axis, origin, point):
        """Distance of an assembly point along a beam from its start face."""
        ax = [beam_r[axis][i][2] for i in range(3)]
        return _dot([point[i] - origin[i] for i in range(3)], ax)

    origins = {}
    for p_ in pa.design['parts']:
        o = p_['placement']['origin']
        origins[p_['id']] = [float(v) for v in o]
    n_r, n_p = legs[1]['n'], legs[0]['n']            # local mount normals: rail leg, post leg
    M_loc = _rot_cols(n_r, n_p, _cross(n_r, n_p))
    unfastened, screws, nuts, brackets = [], 0, 0, 0
    for r in ('b', 't'):
        s = 1 if r == 'b' else -1
        zc = h if r == 'b' else H - h
        post_dir = [0, 0, s]
        for ix in (0, 1):
            for iy in (0, 1):
                post = 'post-%d%d' % (ix, iy)
                for raxis in ('x', 'y'):
                    if raxis == 'x':
                        rail, rail_dir = 'beam-x-%s%d' % (r, iy), [1 if ix == 0 else -1, 0, 0]
                        corner = [P if ix == 0 else W - P, h if iy == 0 else D - h, zc + s * h]
                    else:
                        rail, rail_dir = 'beam-y-%s%d' % (r, ix), [0, 1 if iy == 0 else -1, 0]
                        corner = [h if ix == 0 else W - h, P if iy == 0 else D - P, zc + s * h]
                    M_asm = _rot_cols([-v for v in post_dir], [-v for v in rail_dir], _cross(post_dir, rail_dir))
                    R = _matmul(M_asm, _transpose(M_loc))
                    bocc = 'bracket-%s%d%d-%s' % (r, ix, iy, raxis)
                    pa.part(bocc, '', {}, '', placement=tuple(corner), existing=br_v, rotation=R)
                    brackets += 1
                    for leg, beam, baxis in ((legs[0], post, 'z'), (legs[1], rail, raxis)):
                        n_asm = [round(v) for v in _mv(R, leg['n'])]           # into the beam
                        face_o = _jl(leg['face'], 'origin_json', [0, 0, 0])
                        lname = 'post' if beam == post else 'rail'
                        for hole in leg['holes'][:spl]:
                            ho = _jl(hole, 'origin_json', [0, 0, 0])
                            off = _dot([ho[i] - face_o[i] for i in range(3)], leg['n'])
                            mount_local = [ho[i] - off * leg['n'][i] for i in range(3)]
                            at = [corner[i] + _mv(R, mount_local)[i] for i in range(3)]
                            slot = slot_on(baxis, [-v for v in n_asm], beam_along(baxis, origins[beam], at))
                            tag = _g(hole, 'name').rsplit(':', 1)[-1]
                            jname = '%s-%s-%s' % (bocc, lname, tag)
                            if slot is None:
                                why = 'no slot on the %s face of %s under %s' % (lname, beam, tag)
                            elif not fastenable:
                                why = '; '.join(fasten_problems)
                            else:
                                why = ''
                            if why:
                                pa.fasten(jname, 'fixed', bocc, _g(hole, 'name'), beam, _g(slot, 'name') if slot else '',
                                          origin=at, valid=False, invalid_reason=why)
                                unfastened.append(dict(joint='%s/joint/%s' % (name, jname), bracket=bocc, beam=beam,
                                                       hole=tag, why=why))
                                continue
                            x_l = list(post_dir) if beam == post else list(rail_dir)   # across the screw axis
                            z_l = [-v for v in n_asm]
                            rot = _rot_cols(x_l, _cross(z_l, x_l), z_l)
                            socc, nocc = 'screw-%s' % jname[len('bracket-'):], 'tnut-%s' % jname[len('bracket-'):]
                            seat = [at[i] - t * n_asm[i] for i in range(3)]
                            under = [at[i] + lip * n_asm[i] for i in range(3)]
                            pa.part(socc, '', {}, '', placement=tuple(seat), existing=screw_v, rotation=rot,
                                    role='fastener')
                            pa.part(nocc, '', {}, '', placement=tuple(under), existing=nut_v, rotation=rot,
                                    role='fastener')
                            screws += 1
                            nuts += 1
                            pa.fasten(jname, 'fixed', bocc, _g(hole, 'name'), beam, _g(slot, 'name'),
                                      fasteners=(socc, nocc), origin=at,
                                      notes='%s through bracket %s %s into T-nut %s in the %s slot of %s' % (
                                          screw_v, bocc, tag, nut_v, lname, beam))
                        for key in (leg['tabs'] if tab else []):
                            mid = _jl(key, 'origin_json', [0, 0, 0])
                            at = [corner[i] + _mv(R, mid)[i] for i in range(3)]
                            slot = slot_on(baxis, [-v for v in n_asm], beam_along(baxis, origins[beam], at))
                            pa.fasten('%s-%s-tab' % (bocc, lname), 'slider', bocc, _g(key, 'name'), beam,
                                      _g(slot, 'name') if slot else '', valid=slot is not None,
                                      invalid_reason='' if slot else 'no slot under the %s tab' % lname,
                                      notes='bracket tab in the %s slot of %s' % (lname, beam))
    per = 2 * spl                                    # screw positions per bracket
    required = dict(screws=brackets * per, tnuts=brackets * per)
    order = ['slide %s %d T-nut(s) into each rail slot that carries a bracket leg BEFORE the rail goes between two '
             'posts (both rail ends butt a post face and close the slot ends); %d per rail end' % (
                 nut['insertion'] if nut else 'the', 2 * spl, spl),
             'post T-nuts go in from the open bottom or top end of the post (the rail end covers only the slot '
             'opening, the channel runs under it)',
             'stand the four posts, fit the bottom rails with their brackets, then the top rails']
    note = ('%s. %d brackets (%s), %d screw position(s) each. %s' % (FORMULA, brackets, br_source, per,
                                                                    ' '.join(notes))).strip()
    if unfastened:
        note += ' %d bracket screw position(s) cannot be fastened (see unfastened).' % len(unfastened)
    written = pa.write_rows(manager, name, kind=kind_used, ground='post-00', parameters=params, generator=generator,
                            generator_version=version, notes=note, provenance_id=prov)
    rows = written['rows']
    variants = _variants(manager)
    mass, undetermined = 0.0, []
    for i in rows['MechPartInstance']:
        m = float(_g(variants[i['variant_ref']], 'mass_g') or -1)
        if m >= 0:
            mass += m * i['quantity']
        else:
            undetermined.append(i['name'])
    count = {}
    for i in rows['MechPartInstance']:
        count[i['variant_ref']] = count.get(i['variant_ref'], 0) + 1
    return dict(ok=True, assembly=name, created=written['created'], generator=generator, version=version,
                revision=rev, kind=kind_used, kind_requested=kind, parameters=params, formula=FORMULA, corner='bracket',
                beam_lengths_mm=lengths, beams=dict(beam_v), bracket=br_v, bracket_source=br_source,
                bracket_recipe=recipe, bracket_derivation=derivation, catalogue_brackets=cat,
                system=sysd, tnut=nut_v, tnut_candidates=cands, screw=screw_v, screws_per_leg=spl, bracket_tab_mm=tab,
                fastening=dict(threads_into='T-nut in the beam slot (catalogue row %s)' % nut_v if nut_v else
                               'nothing: no T-nut row fits the slot', problems=fasten_problems,
                               required=required),
                assembly_order=order,
                counts=dict(beams=12, brackets=brackets, screws=screws, tnuts=nuts,
                            instances=len(rows['MechPartInstance']), joints=len(rows['MechJoint']),
                            invalid_joints=sum(1 for j in rows['MechJoint'] if not j['valid'])),
                tolerance_coverage=_coverage_of(manager, count),
                instances_by_variant=count, mass_g=round(mass, 2),
                mass_basis='sum of variant mass_g over instances; %d instance(s) with undetermined mass excluded'
                           % len(undetermined), mass_undetermined=undetermined, unfastened=unfastened,
                ground=rows['MechAssembly'][0]['ground_instance'], notes=note)
