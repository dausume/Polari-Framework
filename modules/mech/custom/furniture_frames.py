"""
@module mech.custom.furniture_frames

pfp-1b (EMBEDDED_PLAN_SET_REVIEW_R1 §4; PRINTED_FURNITURE_PROOF_PLAN §2): the first ParametricAssembly generator,
registered as 'open-frame' in parametric_assembly.GENERATORS and run by the analysis mech-parametric-assembly.

  open_frame(manager, width_mm, depth_mm, height_mm, profile_mm=30, kind='frame', beam_material='', cube_variant='',
             corner='two-way')

An open rectangular frame (the skeleton of the cubby): 12 lattice beams of one square profile, a corner cube in each
of the 8 corners, joined by the cube's own screws and keys. Outer dimensions W (x), D (y), H (z); profile size P.

  Beam lengths. A corner cube is a cube of side P centred P/2 in from each outer face, so its faces lie flush with
  the frame's outer faces and every beam runs between two cube faces:
      L_x = W - 2P      (4 beams along x: two in the bottom ring, two in the top ring)
      L_y = D - 2P      (4 beams along y: likewise)
      L_z = H - 2P      (4 posts along z, between a bottom and a top cube)

Every joint is DERIVED from the cube's MechFeature rows, never assumed: a beam end meeting a cube face gets a screw
joint (MechJoint kind 'fixed', one fastener instance, at the beam end) when the cube has a counterbored hole on that
face's axis, and a key joint (kind 'slider', cube key in the beam slot on the key's side) when the cube has a key on
that face. A beam end meeting a face with neither is written as a joint with valid=False and the reason, so
mech-assembly-dof lists it under invalid_joints and nothing pretends it is held. The cube orientation in each corner
is the proper rotation that fastens the most beam ends (screw + key first, then screw), ties going to the first
candidate: +X toward the x-beam, +Y toward the y-beam.

THE SEEDED CUBE (corner_cube.py, Malawey corner20 / corner30) is a TWO-WAY corner: counterbored holes on +X and +Y
only, one anti-rotation key on +X only, no feature at all on +-Z (dma-2 found the one-key half of this). In this frame
it therefore closes each horizontal ring (x-beam on +X with screw + key, y-beam on +Y with screw only) and the posts
land on a +-Z face it cannot fasten. corner_cube.py is NOT changed here; the result says what is missing.

corner='three-way' uses the separate three-way cube (corner_cube_3way.py, a new design: a counterbored screw and a
key on each of +X, +Y, +Z, each screw driven from the opposite back face). Each corner then turns its +X/+Y/+Z to
the three beams, every beam end is screw + key, and the frame is one rigid group. The cube is still a cube of side P
flush with the outer faces, so the beam lengths are the same formula. The default stays 'two-way', and 'corner' is
only added to the hashed parameters when it is not the default, so every earlier assembly name is unchanged.

profile='' (flat-printable slot, 2026-11-28; corner='bracket' only): another one-cell P x P lattice profile row by name
(e.g. a 45 deg lip-underside profile, custom/flat_slot), instead of the PROFILES preset; hashed only when given.

corner='bracket' (Dustin 2026-11-28: both corner options, "so we have two structural options") is the other layout:
posts full height, rails butting into the post faces, one L bracket per rail end with screws into T-nuts in the
slots. Its beam lengths, bracket choice, T-nut fit and joints are custom/frame_brackets.py (module doc there); the
bracket keys are hashed only when corner='bracket', so the two-way and three-way names do not change.

Parts come from mech-part-from-source (beams: MechExtrusionBeam rows named by profile, length and material and
never edited once made; cube: tslot-corner-cube:<configuration>); the screw is the catalogue ISO 7380-1 variant the
cube configuration names. Rows: ParametricAssembly.write_rows (manager=, schedule_persist). The assembly name is
'pa-open-frame@<12 hex of sha256 over the parameters>', so changed parameters give a new assembly and the old rows
stay untouched.
"""
import json
from mech.custom.gdt_coverage import coverage_of as _coverage_of

from mech.custom.library_rows import _all, _g, _put
from mech.custom.parametric_assembly import ParametricAssembly, revision

GENERATOR = 'open-frame'
VERSION = 'pfp-1b-open-frame-1'
PROV = 'pfp-1b'
#: profile size P (mm) -> (MechExtrusionProfile preset name, corner_cube configuration). Square, one tapped core.
PROFILES = {30: ('30-4', '3030'), 20: ('20x20-4', '2020')}
#: corner -> (part source family, profile size P -> its configuration). two-way configurations are PROFILES' own.
CORNERS = {'two-way': ('tslot-corner-cube', {P: c for P, (_p, c) in PROFILES.items()}),
           'three-way': ('tslot-corner-cube-3way', {30: '3030', 20: '2020'})}
FORMULA = ('L_x = width - 2P, L_y = depth - 2P, L_z = height - 2P (a corner cube of side P in each corner, flush '
           'with the outer faces; every beam runs between two cube faces)')
AXES = 'XYZ'
#: every corner option ('bracket' is custom/frame_brackets.py, not a cube family)
CORNER_OPTIONS = sorted(list(CORNERS) + ['bracket'])

# fixed beam orientations (rows of a row-major rotation matrix; columns are the beam's local X, Y, Z in assembly
# axes; local Z is the beam axis, the start face at local z = 0)
BEAM_R = {'x': [[0, 0, 1], [0, 1, 0], [-1, 0, 0]],
          'y': [[1, 0, 0], [0, 0, 1], [0, -1, 0]],
          'z': [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}


def _mv(R, v):
    return [sum(R[i][k] * v[k] for k in range(3)) for i in range(3)]


def _tv(R, v):                                     # R^T v
    return [sum(R[k][i] * v[k] for k in range(3)) for i in range(3)]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _label(d):
    i = next(k for k in range(3) if d[k])
    return ('+' if d[i] > 0 else '-') + AXES[i]


def _rows_for(manager, variant):
    return [f for f in _all(manager, 'MechFeature') if _g(f, 'variant_ref') == variant]


def _jl(row, key, default):
    try:
        return json.loads(_g(row, key) or '')
    except (TypeError, ValueError):
        return default


def _face_fastening(features, d):
    """(screw features, key features) of a cube on its local face d (a unit axis vector)."""
    lab = _label(d)
    screws = [f for f in features if _g(f, 'kind') == 'counterbore'
              and [round(v) for v in _jl(f, 'axis_json', [])] == list(d)]
    keys = [f for f in features if _g(f, 'kind') == 'key' and _jl(f, 'dims_json', {}).get('face') == lab]
    return screws, keys


def _key_side(key, d):
    """The local direction the key sits toward, off the face axis d (the largest off-axis origin component)."""
    o = _jl(key, 'origin_json', [0, 0, 0])
    i = max((k for k in range(3) if not d[k]), key=lambda k: abs(o[k]))
    side = [0, 0, 0]
    side[i] = 1 if o[i] > 0 else -1
    return side


def _beam_row(manager, profile, length, material):
    """The MechExtrusionBeam row for one length (one segment of `profile`, as beam_new makes it). Named by its
    content and never edited after it is made; an existing row whose length differs is refused, not changed."""
    from mech import mech_extrusion_basis as xb
    from mech.custom import extrusion_rows as er
    name = 'pa-beam-%s-L%g' % (profile, length) + ('~' + material if material else '')
    row = er._beam(manager, name)
    if row is None:
        bj = dict(units='mm', process='printed', segments=[dict(length_mm=float(length), profile_ref=profile)])
        fields = dict(name=name, label='Frame beam %s L%g' % (profile, length), listed='no',
                      beam_json=json.dumps(bj, sort_keys=True))
        if material:
            fields['material_ref'] = material
        row = _put(manager, xb.MechExtrusionBeam, fields)
        er._beam_evaluate_row(manager, row)
    if abs(float(_g(row, 'length_mm') or 0) - length) > 1e-9:
        return None, 'beam row %s has length %s, not %g (edited after it was made)' % (name, _g(row, 'length_mm'), length)
    return name, ''


def _candidates(ex, ey, ez):
    """Proper rotations (rows) whose local +X, +Y go to two of +-ex, +-ey, +-ez; the preferred one first."""
    dirs = [ex, ey, ez, [-v for v in ex], [-v for v in ey], [-v for v in ez]]
    out = []
    for X in dirs:
        for Y in dirs:
            if sum(a * b for a, b in zip(X, Y)) != 0:
                continue
            Z = _cross(X, Y)
            out.append([[X[i], Y[i], Z[i]] for i in range(3)])
    return out


def _num(v, name):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError('%s must be a number (got %r)' % (name, v))
    if not x > 0:
        raise ValueError('%s must be positive' % name)
    return x


def open_frame(manager, width_mm=400, depth_mm=300, height_mm=350, profile_mm=30, kind='frame', beam_material='',
               cube_variant='', corner='two-way', bracket_variant='', tnut_variant='', screws_per_leg=2,
               bracket_tab_mm=0, bracket_material='pla', profile='', screw_family='', **_):
    from mech.custom.part_source import part_from_source
    from mech.objects.assembly._shared import ASSEMBLY_KINDS
    try:
        W, D, H = _num(width_mm, 'width_mm'), _num(depth_mm, 'depth_mm'), _num(height_mm, 'height_mm')
        P = int(_num(profile_mm, 'profile_mm'))
    except ValueError as exc:
        return dict(ok=False, error=str(exc), suggestion=dict(knob='width_mm / depth_mm / height_mm / profile_mm'))
    if P not in PROFILES:
        return dict(ok=False, error='no square profile + corner cube pair for profile_mm %r' % profile_mm,
                    suggestion=dict(knob='profile_mm', evidence=sorted(PROFILES)))
    corner = corner or 'two-way'
    if corner not in CORNER_OPTIONS:
        return dict(ok=False, error='unknown corner %r' % corner, suggestion=dict(knob='corner', evidence=CORNER_OPTIONS))
    if corner == 'bracket':
        from mech.custom import frame_brackets
        from mech.objects.assembly._shared import ASSEMBLY_KINDS as _AK
        if cube_variant:
            return dict(ok=False, error="cube_variant has no meaning for corner='bracket'",
                        suggestion=dict(knob='bracket_variant'))
        kind_used = kind if kind in _AK else 'generic'
        base = dict(generator=GENERATOR, generator_version=VERSION, width_mm=W, depth_mm=D, height_mm=H, profile_mm=P,
                    kind=kind_used, beam_material=beam_material or '', cube_variant='')
        notes = [] if kind_used == kind else ['kind %r is not an assembly kind; it became generic' % kind]
        use = PROFILES[P][0]
        if profile:                 # flat-printable slot: another square P profile (hashed only when given)
            prow = next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == profile), None)
            sysrow = prow is not None and next((r for r in _all(manager, 'MechExtrusionSystem')
                                                if _g(r, 'name') == _g(prow, 'system_ref')), None)
            spec = json.loads(_g(prow, 'spec_json') or '{}') if prow is not None else {}
            if prow is None or not sysrow or float(_g(sysrow, 'pitch_mm') or 0) != P or \
                    (spec.get('nx'), spec.get('ny')) != (1, 1):
                return dict(ok=False, error='profile %r is not a loaded one-cell %d mm lattice profile' % (profile, P),
                            suggestion=dict(knob='profile'))
            use, base['profile'] = profile, profile
        return frame_brackets.bracket_frame(
            manager, W, D, H, P, use, kind_used, kind, beam_material, base, _beam_row, part_from_source,
            bracket_variant=bracket_variant, tnut_variant=tnut_variant, screws_per_leg=screws_per_leg,
            bracket_tab_mm=bracket_tab_mm, bracket_material=bracket_material, generator=GENERATOR, version=VERSION,
            prov=PROV, beam_r=BEAM_R, notes=notes, screw_family=screw_family)
    cube_family, cube_configs = CORNERS[corner]
    if P not in cube_configs:
        return dict(ok=False, error='no %s corner cube for profile_mm %r' % (corner, profile_mm),
                    suggestion=dict(knob='profile_mm', evidence=sorted(cube_configs)))
    profile, config = PROFILES[P][0], cube_configs[P]
    lengths = {'x': W - 2 * P, 'y': D - 2 * P, 'z': H - 2 * P}
    short = [a for a, L in lengths.items() if L <= 0]
    if short:
        return dict(ok=False, error='outer dimension too small for two %d mm cubes along %s (%s)' % (
            P, ', '.join(short), FORMULA), suggestion=dict(knob='width_mm / depth_mm / height_mm', evidence=lengths))
    kind_used = kind if kind in ASSEMBLY_KINDS else 'generic'
    params = dict(generator=GENERATOR, generator_version=VERSION, width_mm=W, depth_mm=D, height_mm=H, profile_mm=P,
                  kind=kind_used, beam_material=beam_material or '', cube_variant=cube_variant or '')
    if corner != 'two-way':                 # only when not the default, so earlier assembly names do not change
        params['corner'] = corner
    rev = revision(params)
    name = 'pa-%s@%s' % (GENERATOR, rev[:12])
    notes = []
    if kind_used != kind:
        notes.append('kind %r is not an assembly kind; it became generic (ASSEMBLY_KINDS: %s)' % (
            kind, ', '.join(ASSEMBLY_KINDS)))

    # ---- parts, through mech-part-from-source -------------------------------------------------------------------
    beam_v = {}
    for axis, L in lengths.items():
        bname, err = _beam_row(manager, profile, L, beam_material)
        if err:
            return dict(ok=False, error=err, suggestion=dict(knob='beam_material'))
        out = part_from_source(manager, source='MechExtrusionBeam:' + bname)
        if not out.get('ok'):
            return dict(ok=False, error='beam %s: %s' % (bname, out.get('error')), detail=out)
        beam_v[axis] = out['variant']
    if cube_variant:
        cube = next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == cube_variant), None)
        if cube is None:
            return dict(ok=False, error='no MechPartVariant named %r' % cube_variant, suggestion=dict(knob='cube_variant'))
        cube_v = cube_variant
    else:
        out = part_from_source(manager, source='%s:%s' % (cube_family, config))
        if not out.get('ok'):
            return dict(ok=False, error='corner cube %s: %s' % (config, out.get('error')), detail=out)
        cube_v = out['variant']
        cube = next(v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == cube_v)
    cdims = _jl(cube, 'dims_json', {})
    from mech.custom import fastener_choice as fc
    screw_v = fc.variant_name(manager, fc.screw_family(manager, 'corner-cube')[0], cdims.get('screw', '?'),
                              float(cdims.get('screw_length_mm', -1)))
    if not any(_g(v, 'name') == screw_v for v in _all(manager, 'MechPartVariant')):
        return dict(ok=False, error='the cube names screw %s, which is not a catalogue MechPartVariant' % screw_v,
                    suggestion=dict(knob='cube_variant'))
    cube_f = _rows_for(manager, cube_v)
    beam_f = {a: _rows_for(manager, v) for a, v in beam_v.items()}

    # ---- the frame ----------------------------------------------------------------------------------------------
    title = 'Open frame %g x %g x %g (profile %d)' % (W, D, H, P)
    pa = ParametricAssembly(name, title)
    h = P / 2.0
    for r, z in (('b', h), ('t', H - h)):
        for iy, y in ((0, h), (1, D - h)):
            pa.part('beam-x-%s%d' % (r, iy), '', {}, '', placement=(P, y, z), existing=beam_v['x'], rotation=BEAM_R['x'])
        for ix, x in ((0, h), (1, W - h)):
            pa.part('beam-y-%s%d' % (r, ix), '', {}, '', placement=(x, P, z), existing=beam_v['y'], rotation=BEAM_R['y'])
    for ix, x in ((0, h), (1, W - h)):
        for iy, y in ((0, h), (1, D - h)):
            pa.part('post-%d%d' % (ix, iy), '', {}, '', placement=(x, y, P), existing=beam_v['z'], rotation=BEAM_R['z'])

    def tap(axis, where):
        L = lengths[axis]
        z = 0.0 if where == 'start' else L
        return next((_g(f, 'name') for f in beam_f[axis] if _g(f, 'kind') == 'thread'
                     and all(abs(a - b) < 1e-6 for a, b in zip(_jl(f, 'origin_json', []), (0, 0, z)))), '')

    def slot(axis, where, key, side_beam_local):
        L = lengths[axis]
        z = 0.0 if where == 'start' else L
        for f in beam_f[axis]:
            if _g(f, 'kind') != 'slot' or _g(f, 'key') != _g(key, 'key'):
                continue
            o, ext = _jl(f, 'origin_json', [0, 0, 0]), float(_g(f, 'extent_mm') or 0)
            if [round(v) for v in _jl(f, 'dims_json', {}).get('outward', [])][:2] == side_beam_local[:2] \
                    and o[2] - 1e-6 <= z <= o[2] + ext + 1e-6:
                return _g(f, 'name')
        return ''

    unfastened, screws = [], 0
    for r, cz in (('b', h), ('t', H - h)):
        for ix, cx in ((0, h), (1, W - h)):
            for iy, cy in ((0, h), (1, D - h)):
                c = [cx, cy, cz]
                ex, ey, ez = [1 if ix == 0 else -1, 0, 0], [0, 1 if iy == 0 else -1, 0], [0, 0, 1 if r == 'b' else -1]
                ends = [('beam-x-%s%d' % (r, iy), 'x', 'start' if ix == 0 else 'end', ex),
                        ('beam-y-%s%d' % (r, ix), 'y', 'start' if iy == 0 else 'end', ey),
                        ('post-%d%d' % (ix, iy), 'z', 'start' if r == 'b' else 'end', ez)]
                best, best_score = None, None
                for R in _candidates(ex, ey, ez):
                    full = screw_n = 0
                    for _occ, _ax, _w, wd in ends:
                        s, k = _face_fastening(cube_f, [round(v) for v in _tv(R, wd)])
                        screw_n += bool(s)
                        full += bool(s and k)
                    if best_score is None or (full, screw_n) > best_score:
                        best, best_score = R, (full, screw_n)
                cocc = 'cube-%s%d%d' % (r, ix, iy)
                pa.part(cocc, '', {}, '', placement=tuple(c), existing=cube_v, rotation=best)
                for occ, axis, where, wd in ends:
                    d = [round(v) for v in _tv(best, wd)]
                    lab = _label(d)
                    s, k = _face_fastening(cube_f, d)
                    at = [c[i] + h * wd[i] for i in range(3)]
                    btap = tap(axis, where)
                    if s:
                        socc = 'screw-%s%d%d-%s' % (r, ix, iy, lab[1].lower())
                        seat = _jl(s[0], 'origin_json', [0, 0, 0])
                        pa.part(socc, '', {}, '', placement=tuple(c[i] + _mv(best, seat)[i] for i in range(3)),
                                existing=screw_v, rotation=best, role='fastener')
                        screws += 1
                        pa.fasten('%s-%s-screw' % (cocc, lab), 'fixed', occ, btap, cocc, _g(s[0], 'name'),
                                  fasteners=(socc,), origin=at,
                                  notes='%s %s end into the cube %s face: one screw, one position' % (occ, where, lab))
                    for key in k:
                        side_local = _key_side(key, d)
                        side_beam = [round(v) for v in _tv(BEAM_R[axis], _mv(best, side_local))]
                        bslot = slot(axis, where, key, side_beam)
                        pa.fasten('%s-%s-key' % (cocc, lab), 'slider', cocc, _g(key, 'name'), occ, bslot,
                                  valid=bool(bslot), invalid_reason='' if bslot else
                                  'no %s slot on the beam side the key faces' % _g(key, 'key'),
                                  notes='cube key %s in the %s slot' % (_g(key, 'name'), occ))
                    if not s and not k:
                        have = sorted('%s %s' % (_g(f, 'name').split(':')[-1],
                                                 _jl(f, 'dims_json', {}).get('face') or _label(
                                                     [round(v) for v in _jl(f, 'axis_json', [1, 0, 0])]))
                                      for f in cube_f if _g(f, 'kind') in ('counterbore', 'key'))
                        why = ('corner cube %s has no counterbored screw hole and no key on its %s face (it has: %s); '
                               'the %s end of %s cannot be fastened' % (cube_v, lab, ', '.join(have), where, occ))
                        pa.fasten('%s-%s' % (cocc, lab), 'fixed', occ, btap, cocc, '', origin=at, valid=False,
                                  invalid_reason=why)
                        unfastened.append(dict(joint='%s/joint/%s-%s' % (name, cocc, lab), beam=occ, end=where,
                                               cube=cocc, face=lab, why=why))
    note = ('%s. Cube orientation per corner: the proper rotation fastening the most beam ends. %s' % (
        FORMULA, ' '.join(notes))).strip()
    if unfastened:
        note += (' %d beam end(s) meet a cube face with no screw hole and no key (see unfastened).' % len(unfastened))
    written = pa.write_rows(manager, name, kind=kind_used, ground='cube-b00', parameters=params, generator=GENERATOR,
                            generator_version=VERSION, notes=note, provenance_id=PROV)
    rows = written['rows']

    # ---- totals from the rows ------------------------------------------------------------------------------------
    variants = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}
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
    return dict(ok=True, assembly=name, created=written['created'], generator=GENERATOR, version=VERSION,
                revision=rev, kind=kind_used, kind_requested=kind, parameters=params, formula=FORMULA, corner=corner,
                beam_lengths_mm=lengths, beams=dict(beam_v), cube=cube_v, screw=screw_v,
                counts=dict(beams=12, cubes=8, screws=screws, instances=len(rows['MechPartInstance']),
                            joints=len(rows['MechJoint']),
                            invalid_joints=sum(1 for j in rows['MechJoint'] if not j['valid'])),
                tolerance_coverage=_coverage_of(manager, count),
                instances_by_variant=count, mass_g=round(mass, 2),
                mass_basis='sum of variant mass_g over instances; %d instance(s) with undetermined mass excluded'
                           % len(undetermined), mass_undetermined=undetermined, unfastened=unfastened,
                ground=rows['MechAssembly'][0]['ground_instance'], notes=note)
