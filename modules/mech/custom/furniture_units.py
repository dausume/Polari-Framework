"""
@module mech.custom.furniture_units

pfp-2 (the cubby) and pfp-3 (the 600 x 300 x 800 shelf unit), EMBEDDED_PLAN_SET_REVIEW_R1 §4; PRINTED_FURNITURE_PROOF_PLAN
§2. Two generators of mech-parametric-assembly (parametric_assembly.GENERATORS 'cubby', 'shelf-unit'), built with the
ruled construction (Dustin 2026-11-28):
  * POSTS: four-slot lattice beams printed STANDING (their length along z on the machine);
  * RAILS: two-slot flat-printable beams `30-2-flat` (p30-s8-flat, 45 deg lip undersides, open slots on N and S,
    covered channels on E and W) printed LYING FLAT;
  * corners by the THREE-WAY CUBE (corner_cube_3way) or by BRACKETS (corner-bracket recipe), both kept;
  * long members spliced (custom/beam_splice) through mech-beam-split, splices out of the middle fifth.
The 30 mm system only (profile_mm 30): the 20 mm flat preset exists but its sloped nut is M3 and no 20 mm cubby is
needed by the proof; asked for, the generator refuses naming the knob.

WHAT THE ROWS SAY ABOUT THE RULED CONSTRUCTION (worked out from the feature rows, every joint written, the ones that
cannot be made written invalid with the reason):
  three-way cube   the cube's keys sit cyclically (+X key toward -Y, +Y toward -Z, +Z toward -X; corner_cube_3way
                   KEY_LAYOUT). Whichever proper rotation a corner uses, the key on the face that meets an x-rail
                   points along the assembly y axis, the y-rail's key along z, the post's key along x. So an x-rail
                   with its slots top and bottom (x_rail_slots='top-bottom', the ruling's words) meets its key with a
                   COVERED side face: the 2.5 mm key bears on the covered skin, the rail end cannot seat on the cube
                   face, and that end does not assemble (screw and key both invalid, named). The y-rails (slots top /
                   bottom) and the four-slot posts take their keys. The rail END TAP exists on the flat profile
                   (p30-s8-flat end_tap M8 in the 6.8 mm core bore, a `thread` feature at each end), so the cube screw
                   has a thread. SMALLEST HONEST CHANGE: turn the x-rails a quarter on their axis
                   (x_rail_slots='sides': open slots facing +-y). Every key then lands in a slot; the x-rails bend
                   about the other axis of the section (stiffer for 30-2-flat: covered channels top and bottom); their
                   top face is then covered (flat, a good bearing face) and their inner side slot faces the shelf.
                   A cube with a different key layout (both rail keys toward -Z) would keep the rails slots-up, but it
                   is a new design needing its own probe: named, not built.
  brackets         the bracket's rail leg needs a slot on the rail's horizontal face and its post leg a slot on the
                   post face: x and y rails with slots top and bottom give the first. The post leg's screws thread
                   into a T-nut in the post slot, and on the STANDARD printed slot (p30-s8) NO T-nut row fits
                   (frame_brackets.tnut_fit names why per catalogue row): every post-leg screw is invalid. SMALLEST
                   HONEST CHANGE: the posts in the same four-slot layout but with the flat-printable slot's sloped lips
                   (profile `30-4-sloped`, system p30-s8-flat, written by this generator: flat_slot.four_slot), still
                   printed STANDING (a standing prism has no overhang, so the side slots print), which takes the
                   tslot-nut-sloped recipe nut (M5). Brackets are placed UNDER each rail (rail leg on the rail's bottom
                   face, post leg down the post), so the rail tops stay clear for panels and tiles; the bottom ring is
                   therefore raised by foot_mm (>= the bracket leg) off the floor.
  panels           kept to what the rows can hold: (a) CAPTURED in slots (cube corners: the x-rails' inner side slots
                   hold the bottom and top panels, the posts' and y-rails' slots hold the side panels, the posts'
                   slots the back panel; edges with no slot bear on covered faces as stops), written as one 'fixed'
                   joint with no fastener per panel (a geometric capture, play = slot clearance, stated); a panel that
                   needs slots it does not find is written invalid; (b) SCREWED through drilled holes into T-nuts in a
                   slot (bracket corners: bottom panel on the x-rails' top slots, top panel likewise, side and back
                   panels on the posts' outer slots).

THE CUBBY (default 240 x 200 x 250 mm, P 30): chosen so that every part is ONE piece on a 250 x 220 x 270 mm machine
(Prusa CORE One, the machine of profile `dustin` now): posts 190 (cube) / 250 (bracket) <= 270 standing; rails 180
(x) and 140 (y) lying; panels <= 200 x 240 lying; 240 wide so the outer back panel (240 x 200) fits the 250 x 220 bed.
THE SHELF UNIT (default 600 x 300 x 800, 3 levels: bottom, middle, top; two bays about 340 mm clear): x-rails 540 mm
(the shelf beams), y-rails 240, posts 740 (cube: between the cubes) / 800 (bracket). The three-way cube cannot serve
a level in the MIDDLE of a post (it has three mating faces, no fourth for the post continuing up), so the middle
level uses brackets under its rails in both options, and so the shelf's posts are 30-4-sloped in both (a bracket's
post leg needs a T-nut in the post slot). Shelf surfaces are TILES resting on the level's beams (agg-2,
minimum honest version): the tiled area x in [P, W - P] x y in [0, D]; the fewest tiles that fit the bed of the
stated tile capability lying flat, seams on beams: every tile edge lands on a beam:
  x edges  on END JOISTS (four-slot, standing, x in [P, 2P] and [W - 2P, W - P], doubler-plated under the y-rails)
           and on SEAM JOISTS (four-slot, at each seam x), split by the mid rails;
  y edges  on the front and back x-rails, and on MID RAILS (30-2-flat, along x between the end joists) at each y seam.
  Tiles are screwed into the end joists' top slots (two screws per tile) and clamped at seams by a screw through the
  seam gap (gap = the M5 clearance 5.5 mm) with an ISO 7093 large washer bearing on both tile edges (two clamps per
  tile per seam). Joist ends: a joint plate under the bottom slots (drilled-plate, 2 + 2 screws) where the rail has a
  bottom slot, a horizontal corner bracket in the rail's inner side slot otherwise (the turned x-rails of the cube
  rings). Where two joists meet a mid rail from either side, mid_joist_plate='shared' (the default since 2026-11-29)
  joins both with ONE plate (36 x 106 x 6 at P 30: the rail's two screws once, two per joist); 'separate' gives each
  end its own 36 x 61 plate as before, and those two overlap by 16 mm under the rail (and put their rail screws in the
  same two places): every joist body is overlap-checked (check_joist_overlaps), so 'separate' writes them as named
  invalid joints (6 in the default unit). Long members are spliced through mech-beam-split (splice plate where the
  member's bottom face is slotted, core stud otherwise; posts: core stud), the placement rule applied and the parallel
  rails of a level staggered.

Every part comes from mech-part-from-source; rows through ParametricAssembly.write_rows; the assembly name is
'pa-<generator>@<12 hex>' of the parameters (changed parameters -> a new assembly; rows never edited).
"""
import json
from mech.custom.gdt_coverage import coverage_of as _coverage_of
from mech.custom import fastener_choice as _fc


def _screw_standard(manager, joint_kind):
    """the standard of the screw family a joint kind uses, for a message"""
    return (_fc.head_description(manager, _fc.screw_family(manager, joint_kind)[0]) or {}).get('standard', 'screw')
import math

from mech.custom.library_rows import _all, _g

VERSION = 'pfp-2-units-1'
PROV = 'pfp-2'
SLOPED_POST = '30-4-sloped'
FLAT_RAIL = '30-2-flat'
STD_POST = '30-4'
EPS = 1e-9

# beam rotations (row-major; columns = the beam's local X, Y, Z in assembly axes; local Z = the beam axis)
R_POST = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
R_X = {'top-bottom': [[0, 0, 1], [1, 0, 0], [0, 1, 0]],        # local Y (the N face) -> +z
       'sides': [[0, 0, 1], [0, 1, 0], [-1, 0, 0]]}            # local Y -> +y (furniture_frames BEAM_R['x'])
R_Y = {'top-bottom': [[1, 0, 0], [0, 0, 1], [0, -1, 0]],       # local Y -> -z (furniture_frames BEAM_R['y'])
       'sides': [[0, 1, 0], [0, 0, 1], [1, 0, 0]]}             # local Y -> +x


def _mv(R, v):
    return [sum(R[i][k] * v[k] for k in range(3)) for i in range(3)]


def _tv(R, v):
    return [sum(R[k][i] * v[k] for k in range(3)) for i in range(3)]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cols(c0, c1, c2):
    return [[c0[i], c1[i], c2[i]] for i in range(3)]


def _jl(row, key, default):
    try:
        return json.loads(_g(row, key) or '')
    except (TypeError, ValueError):
        return default


def _features(manager, variant):
    return [f for f in _all(manager, 'MechFeature') if _g(f, 'variant_ref') == variant]


def _variant(manager, name):
    return next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == name), None)


def ensure_sloped_post_profile(manager):
    """The four-slot profile on the flat-printable system (sloped lips on all four faces, printed standing): written
    once as a MechExtrusionProfile row (a new design; flat_slot.four_slot) and evaluated. -> name."""
    from mech import mech_extrusion_basis as xb
    from mech.custom import extrusion_rows as ops
    from mech.custom import flat_slot as fs
    from mech.custom.library_rows import _put
    row = next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == SLOPED_POST), None)
    if row is None:
        row = _put(manager, xb.MechExtrusionProfile, dict(
            name=SLOPED_POST, label='30x30, four sloped-lip slots (p30-s8-flat), printed standing (new design)',
            like='30-4', listed='yes', editable='no', spec_json=json.dumps(fs.four_slot('p30-s8-flat'), sort_keys=True)))
    if _g(row, 'status') != 'valid':
        ops._evaluate_row(manager, row)
    return SLOPED_POST


# ---- one member (a placed beam) ------------------------------------------------------------------------------

class Member:
    def __init__(self, occ, role, profile, length, start, R, variant, beam_row, level=None):
        self.occ, self.role, self.profile, self.length, self.start, self.R = occ, role, profile, length, start, R
        self.variant, self.beam_row, self.level = variant, beam_row, level
        self.axis = [R[i][2] for i in range(3)]
        self.feats = []

    def along(self, point):
        return _dot([point[i] - self.start[i] for i in range(3)], self.axis)

    def slot(self, out_dir, point):
        """The slot feature on the face with assembly outward normal out_dir that covers point, or None."""
        local = [round(v) for v in _tv(self.R, out_dir)]
        z = self.along(point)
        for f in self.feats:
            if _g(f, 'kind') != 'slot':
                continue
            o, ext = _jl(f, 'origin_json', [0, 0, 0]), float(_g(f, 'extent_mm') or 0)
            if [round(v) for v in _jl(f, 'dims_json', {}).get('outward', [])][:2] == local[:2] \
                    and o[2] - 1e-6 <= z <= o[2] + ext + 1e-6:
                return f
        return None

    def tap(self, where):
        z = 0.0 if where == 'start' else self.length
        return next((f for f in self.feats if _g(f, 'kind') == 'thread'
                     and abs(_jl(f, 'origin_json', [0, 0, -1])[2] - z) < 1e-6), None)

    def face_kind(self, out_dir):
        """'slot' | 'covered' (the profile side kind of that face, from the variant's profile spec)."""
        local = [round(v) for v in _tv(self.R, out_dir)]
        return 'slot' if any([round(v) for v in _jl(f, 'dims_json', {}).get('outward', [])][:2] == local[:2]
                             for f in self.feats if _g(f, 'kind') == 'slot') else 'covered'


class Builder:
    """Shared frame / panel / fastener placement for both generators."""

    def __init__(self, manager, pa, P, beam_material, notes):
        from mech.custom.parametric_assembly import ParametricAssembly  # noqa: F401
        self.m, self.pa, self.P, self.beam_material, self.notes = manager, pa, P, beam_material, notes
        self.members, self.invalid, self.nuts, self.counts = {}, [], {}, {}
        self.parts_made = {}
        self.clamps = {}
        self.floor_info = None
        self.bodies = []        # cost/stowage: every body's world box (body_box), for layout['interior']

    # -- parts
    def beam(self, profile, length):
        from mech.custom.furniture_frames import _beam_row
        from mech.custom.part_source import part_from_source
        bname, err = _beam_row(self.m, profile, length, self.beam_material)
        if err:
            raise ValueError(err)
        out = part_from_source(self.m, source='MechExtrusionBeam:' + bname)
        if not out.get('ok'):
            raise ValueError('beam %s: %s' % (bname, out.get('error')))
        return out['variant'], bname

    def recipe(self, source, recipe, material):
        from mech.custom.part_source import part_from_source
        key = (source, json.dumps(recipe, sort_keys=True), material)
        if key not in self.parts_made:
            out = part_from_source(self.m, source=source, recipe=json.dumps(recipe), material=material)
            if not out.get('ok'):
                raise ValueError('%s: %s' % (source, out.get('error')))
            self.parts_made[key] = out['variant']
        return self.parts_made[key]

    def add_member(self, occ, role, profile, length, start, R, level=None):
        v, bname = self.beam(profile, length)
        mb = Member(occ, role, profile, length, list(start), R, v, bname, level)
        mb.feats = _features(self.m, v)
        self.members[occ] = mb
        self.pa.part(occ, '', {}, '', placement=tuple(start), existing=v, rotation=R)
        prow = next((r for r in _all(self.m, 'MechExtrusionProfile') if _g(r, 'name') == profile), None)
        pw = float(_g(prow, 'width_mm') or self.P) if prow is not None else self.P
        ph = float(_g(prow, 'height_mm') or self.P) if prow is not None else self.P
        self.bodies.append(body_box(occ, role, start, R, [-pw / 2, -ph / 2, 0.0], [pw / 2, ph / 2, length],
                                    'beam %s %g x %g, %g long' % (profile, pw, ph, length)))
        self.counts[role] = self.counts.get(role, 0) + 1
        return mb

    def system_of(self, mb):
        from mech.custom.frame_brackets import system_row
        series = _jl(_variant(self.m, mb.variant), 'axis_values_json', {}).get('series', '')
        return system_row(self.m, series)

    def nut(self, mb):
        """(fit, problems) of the T-nut for this member's slot system (cached per system)."""
        from mech.custom.beam_splice import nut_for_face
        sysd = self.system_of(mb)
        key = sysd['name'] if sysd else '?'
        if key not in self.nuts:
            fit, probs, _s = nut_for_face(self.m, key)
            self.nuts[key] = (fit, probs, sysd)
        return self.nuts[key]

    def screw_for(self, fit, sysd, through_mm):
        """The screw of the preferred family (MechFastenerPreference, joint kind 'unit-joint') whose tip lands in the
        nut: L in [through + nut depth, through + slot depth]."""
        from mech.custom import fastener_choice as fc
        fam = fc.screw_family(self.m, 'unit-joint')[0]
        head = fc.head_dims(self.m, fam, fit['thread']) if fam else None
        lo = through_mm + fit.get('screw_min_depth_mm', sysd['slot_lip_mm'] + fit['body_mm'][1])
        hi = through_mm + sysd['slot_depth_mm']
        L = next((x for x in (head or {}).get('lengths', []) if lo - 1e-9 <= x <= hi + 1e-9), None)
        return fc.variant_name(self.m, fam, fit['thread'], L) if L is not None else None, (lo, hi)

    def fasten_into_slot(self, jname, body_occ, body_feat, mb, out_dir, point, through_mm, axis_into, washer=None,
                         extra_bodies=()):
        """One screw + T-nut (+ captive steel nut, + washer) position into the slot of member mb on its face out_dir
        at point. Writes the joint (body <-> member) and, for clamps, a second joint per extra body sharing the screw.
        Invalid (named) when the face has no slot there or no T-nut fits."""
        slot = mb.slot(out_dir, point)
        fit, probs, sysd = self.nut(mb)
        why = ''
        if slot is None:
            why = 'no slot on the %s face of %s at %.1f mm (that face is %s)' % (
                _face_name(out_dir), mb.occ, mb.along(point), mb.face_kind(out_dir))
        elif fit is None:
            why = 'no T-nut fits the %s slot of %s: %s' % (sysd['name'] if sysd else '?', mb.occ, '; '.join(probs)[:400])
        screw = None
        if not why:
            screw, rng = self.screw_for(fit, sysd, through_mm + (washer[1] if washer else 0.0))
            if screw is None:
                why = 'no %s %s length in [%g, %g]' % (_screw_standard(self.m, 'unit-joint'), fit['thread'], rng[0], rng[1])
        bodies = [(body_occ, body_feat)] + list(extra_bodies)
        if why:
            for i, (b, bf) in enumerate(bodies):
                self.pa.fasten(jname + ('' if i == 0 else '-%d' % i), 'fixed', b, bf, mb.occ,
                               _g(slot, 'name') if slot else '', origin=point, valid=False, invalid_reason=why)
                self.invalid.append(dict(joint=jname + ('' if i == 0 else '-%d' % i), body=b, member=mb.occ, why=why))
            return False
        z = [-v for v in axis_into]
        x = [1, 0, 0] if abs(z[0]) < 0.9 else [0, 1, 0]
        rot = _cols(x, _cross(z, x), z)
        tag = jname.replace('/', '-')
        occs = []
        socc = 'screw-' + tag
        self.pa.part(socc, '', {}, '', placement=tuple(point), existing=screw, rotation=rot, role='fastener')
        occs.append(socc)
        nocc = 'tnut-' + tag
        self.pa.part(nocc, '', {}, '', placement=tuple(point), existing=fit['variant'], rotation=rot, role='fastener')
        occs.append(nocc)
        if fit['variant'].startswith('gen-tslot-nut-sloped'):
            cocc = 'nut-' + tag
            self.pa.part(cocc, '', {}, '', placement=tuple(point), existing=_fc.sized_variant(self.m, 'nut', 'unit-joint', fit['thread']), rotation=rot,
                         role='fastener')
            occs.append(cocc)
        if washer:
            wocc = 'washer-' + tag
            self.pa.part(wocc, '', {}, '', placement=tuple(point), existing=washer[0], rotation=rot, role='fastener')
            occs.append(wocc)
        for i, (b, bf) in enumerate(bodies):
            self.pa.fasten(jname + ('' if i == 0 else '-%d' % i), 'fixed', b, bf, mb.occ, _g(slot, 'name'),
                           fasteners=tuple(occs), origin=point,
                           notes='%s into %s in the %s slot of %s' % (screw, fit['variant'], _face_name(out_dir), mb.occ))
        self.counts['screw-positions'] = self.counts.get('screw-positions', 0) + 1
        return True

    # -- bracket (corner-bracket recipe)
    def bracket_recipe(self, material):
        from mech.custom import frame_brackets as fb
        from mech.custom.beam_splice import nut_for_face
        fit, probs, sysd = nut_for_face(self.m, 'p30-s8-flat')
        head = fb.screw_head(self.m, fit['thread'] if fit else 'M5', joint_kind='bracket-to-slot')
        rec, derivation = fb.design(self.P, sysd, head, 0.0)
        v = self.recipe('parametric:corner-bracket', rec, material)
        return v, rec['parameters'], derivation

    def bracket(self, occ, C, legA, legB, memA, memB, bvar, bp):
        """A corner bracket with leg A on member A (along legA) and leg B on member B (along legB)."""
        R = _cols(_cross(legB, legA), legB, legA)
        self.pa.part(occ, '', {}, '', placement=tuple(C), existing=bvar, rotation=R)
        self.counts['brackets'] = self.counts.get('brackets', 0) + 1
        # the bracket is an L of two plates (parametric_parts corner-bracket: leg A on Y 0..t over Z 0..leg_a, leg B on
        # Z 0..t over Y 0..leg_b, tabs behind the mount faces): one box per leg, not the L's bounding box (the inside
        # of the L is empty: an item may pass there)
        w2, td, tk = bp['width_mm'] / 2, bp['tab_depth_mm'], bp['thickness_mm']
        for leg, lo, hi in (('a', [-w2, -td, -td], [w2, tk, bp['leg_a_mm']]),
                            ('b', [-w2, -td, -td], [w2, bp['leg_b_mm'], tk])):
            self.bodies.append(body_box(occ, 'bracket', C, R, lo, hi, 'corner bracket %g wide, leg %s (legs %g / %g, '
                                        '%g thick)' % (bp['width_mm'], leg, bp['leg_a_mm'], bp['leg_b_mm'], tk)))
        t = bp['thickness_mm']
        for leg, mb, ldir, odir in (('a', memA, legA, legB), ('b', memB, legB, legA)):
            for i, f in enumerate((bp['hole_first_mm'], bp['hole_first_mm'] + bp['hole_pitch_mm']), 1):
                pt = [C[k] + f * ldir[k] for k in range(3)]
                self.fasten_into_slot('%s-%s%d' % (occ, leg, i), occ, '%s:hole-%s%d' % (bvar, leg, i), mb, odir, pt,
                                      t, [-v for v in odir])


def _face_name(d):
    i = next(k for k in range(3) if abs(d[k]) > 0.5)
    return ('+' if d[i] > 0 else '-') + 'xyz'[i]


def _num(v, name, positive=True):
    x = float(v)
    if positive and not x > 0:
        raise ValueError('%s must be positive' % name)
    return x


# ---- three-way cube corners ---------------------------------------------------------------------------------------

def cube_corner(b, c, ends, cube_v, screw_v, cocc, mirror_v=None):
    """One three-way cube at corner centre c; ends = [(member, 'start'|'end', direction from the cube to the beam)].
    The proper rotation that seats and fastens the most ends; a key that meets a covered face makes that end
    unseatable (both its joints invalid, named)."""
    from mech.custom.furniture_frames import _candidates, _face_fastening, _key_side, _label
    ex, ey, ez = (ends[0][2], ends[1][2], ends[2][2])
    h = b.P / 2.0

    def plan(R, cube_f):
        out = []
        for mb, where, wd in ends:
            d = [round(v) for v in _tv(R, wd)]
            s, k = _face_fastening(cube_f, d)
            at = [c[i] + h * wd[i] for i in range(3)]
            keys = []
            for key in k:
                side = [round(v) for v in _mv(R, _key_side(key, d))]
                keys.append((key, side, mb.slot(side, [at[i] + 0.5 * mb.axis[i] * (1 if where == 'start' else -1)
                                                       for i in range(3)])))
            out.append(dict(mb=mb, where=where, wd=wd, d=d, screw=s, keys=keys, at=at, tap=mb.tap(where)))
        return out
    best, score = None, None
    for cv in [cube_v] + ([mirror_v] if mirror_v else []):
        cube_f = _features(b.m, cv)
        for R in _candidates(ex, ey, ez):
            p = plan(R, cube_f)
            sc = (sum(1 for e in p if e['screw'] and e['keys'] and all(x[2] is not None for x in e['keys'])),
                  sum(1 for e in p if e['screw']))
            if score is None or sc > score:
                best, score = (R, p, cv), sc
    R, p, cv = best
    b.pa.part(cocc, '', {}, '', placement=tuple(c), existing=cv, rotation=R)
    b.counts['cubes'] = b.counts.get('cubes', 0) + 1
    b.bodies.append(body_box(cocc, 'cube', c, R_POST, [-b.P / 2] * 3, [b.P / 2] * 3,
                             'corner cube: its body taken as the P-cube at the corner (keys enter the rail slots)'))
    if cv != cube_v:
        b.counts['cubes-mirrored'] = b.counts.get('cubes-mirrored', 0) + 1
    for e in p:
        mb, lab = e['mb'], _label(e['d'])
        blocked = [x for x in e['keys'] if x[2] is None]
        if not e['screw']:
            why = 'the cube has no screw on its %s face' % lab
        elif e['tap'] is None:
            why = '%s has no end tap at its %s end' % (mb.occ, e['where'])
        elif blocked:
            why = ('the cube key %s faces %s, where %s has a COVERED face (no slot): the %g mm key bears on the '
                   'covered skin, so the %s end cannot seat on the cube face and does not assemble' % (
                       _g(blocked[0][0], 'name').rsplit(':', 1)[-1], _face_name(blocked[0][1]), mb.occ,
                       float(_jl(blocked[0][0], 'dims_json', {}).get('depth', 2.5)), e['where']))
        else:
            why = ''
        seat = _jl(e['screw'][0], 'origin_json', [0, 0, 0]) if e['screw'] else [0, 0, 0]
        if why:
            b.pa.fasten('%s-%s-screw' % (cocc, lab), 'fixed', mb.occ, _g(e['tap'], 'name') if e['tap'] else '', cocc,
                        _g(e['screw'][0], 'name') if e['screw'] else '', origin=e['at'], valid=False, invalid_reason=why)
            b.invalid.append(dict(joint='%s-%s-screw' % (cocc, lab), body=cocc, member=mb.occ, why=why))
            for key, side, slot in e['keys']:
                b.pa.fasten('%s-%s-key' % (cocc, lab), 'slider', cocc, _g(key, 'name'), mb.occ,
                            _g(slot, 'name') if slot else '', valid=False, invalid_reason=why)
                b.invalid.append(dict(joint='%s-%s-key' % (cocc, lab), body=cocc, member=mb.occ, why=why))
            continue
        socc = 'screw-%s-%s' % (cocc, lab[1:].lower())
        b.pa.part(socc, '', {}, '', placement=tuple(c[i] + _mv(R, seat)[i] for i in range(3)), existing=screw_v,
                  rotation=R, role='fastener')
        b.pa.fasten('%s-%s-screw' % (cocc, lab), 'fixed', mb.occ, _g(e['tap'], 'name'), cocc, _g(e['screw'][0], 'name'),
                    fasteners=(socc,), origin=e['at'],
                    notes='%s %s end into the cube %s face: screw into its end tap' % (mb.occ, e['where'], lab))
        for key, side, slot in e['keys']:
            b.pa.fasten('%s-%s-key' % (cocc, lab), 'slider', cocc, _g(key, 'name'), mb.occ, _g(slot, 'name'),
                        notes='cube key in the %s slot of %s' % (_face_name(side), mb.occ))


MIRROR = [[0, 1, 0], [1, 0, 0], [0, 0, 1]]          # the reflection x <-> y


def _swap_xy_text(t):
    return t.translate(str.maketrans({'x': 'y', 'y': 'x', 'X': 'Y', 'Y': 'X'}))


def mirror_cube_variant(manager, cube_v):
    """The MIRROR IMAGE of a three-way cube variant (reflection x <-> y): its keys sit anti-cyclically (+X key toward
    -Z, +Y toward -X, +Z toward -Y). Written as its own MechPartVariant + MechFeature rows (`<cube>~mirror-xy`,
    source_ref mirror:<cube>), never as a family configuration. Every distance and clearance the FreeCAD probe
    measured on the original (screw-screw, screw-cube, hex key and insertion sweeps) is preserved by a reflection, so
    they hold for the mirror; its own probe is NOT run (named). Printed as the slicer's mirror of the same model."""
    from mech import mech_catalog_basis as catalog
    from mech.custom.library_rows import _persist, _put
    name = cube_v + '~mirror-xy'
    if _variant(manager, name) is not None:
        return name
    src = _variant(manager, cube_v)
    fields = {k: _g(src, k) for k in ('family_ref', 'size_key', 'designation', 'axis_values_json', 'dims_json',
                                      'length_mm', 'mass_g', 'mass_g_basis', 'is_prior')}
    feats = []
    for f in _features(manager, cube_v):
        tag = _g(f, 'name').rsplit(':', 1)[-1]
        if tag.startswith('face:') or tag in ('screw-x', 'screw-y', 'key-x', 'key-y'):
            tag = _swap_xy_text(tag)
        dims = _jl(f, 'dims_json', {})
        for k in ('face', 'side', 'access_from'):
            if isinstance(dims.get(k), str):
                dims[k] = _swap_xy_text(dims[k])
        if isinstance(dims.get('normal'), list):
            dims['normal'] = _mv(MIRROR, dims['normal'])
        feats.append(dict(
            name='%s:%s' % (name, tag), variant_ref=name, kind=_g(f, 'kind'), key=_g(f, 'key'), role=_g(f, 'role'),
            origin_json=json.dumps(_mv(MIRROR, _jl(f, 'origin_json', [0, 0, 0]))),
            axis_json=json.dumps([float(v) for v in _mv(MIRROR, _jl(f, 'axis_json', [0, 0, 1]))]),
            extent_mm=_g(f, 'extent_mm'), dims_json=json.dumps(dims, sort_keys=True), dof_free_json=_g(f, 'dof_free_json'),
            load_rating_json=_g(f, 'load_rating_json'), basis=_g(f, 'basis'), is_prior=True, provenance_id=PROV,
            notes='mirror image (x <-> y) of %s' % _g(f, 'name')))
    _put(manager, catalog.MechPartVariant, dict(
        fields, name=name, source_kind='generated', source_ref='mirror:' + cube_v, item_ref='', provenance_id=PROV,
        interfaces_json=json.dumps([x['name'] for x in feats]),
        notes='MIRROR IMAGE (reflection x <-> y) of %s: keys anti-cyclic (+X toward -Z, +Y toward -X, +Z toward -Y). '
              'The probe of the original holds by symmetry (a reflection keeps every distance); its own FreeCAD probe '
              'is not run. Print the mirrored model.' % cube_v))
    for x in feats:
        _put(manager, catalog.MechFeature, x)
    _persist(manager, 'mech-parametric-assembly')
    return name


def _cube_parts(b):
    from mech.custom.part_source import part_from_source
    out = part_from_source(b.m, source='tslot-corner-cube-3way:3030')
    if not out.get('ok'):
        raise ValueError('three-way cube: %s' % out.get('error'))
    cdims = _jl(_variant(b.m, out['variant']), 'dims_json', {})
    screw_v = _fc.variant_name(b.m, _fc.screw_family(b.m, 'corner-cube')[0], cdims.get('screw', '?'),
                               float(cdims.get('screw_length_mm', -1)))
    if _variant(b.m, screw_v) is None:
        raise ValueError('the cube names screw %s, which is not a catalogue MechPartVariant' % screw_v)
    return out['variant'], screw_v


# ---- panels ---------------------------------------------------------------------------------------------------

def panel_recipe(w, h, t, holes=(), ribs=None, notch_mm=0.0):
    extra = dict(corner_notch_mm=float(notch_mm)) if notch_mm else {}
    return dict(schema='polari.compact-part.v1', family='panel', units='mm',
                parameters=dict(dict(width_mm=float(w), height_mm=float(h), thickness_mm=float(t)), **(ribs or {}),
                                **extra),
                features=[dict(id=hid, kind='through-hole', x_mm=round(x, 6), y_mm=round(y, 6), diameter_mm=d)
                          for hid, x, y, d in holes])


#: panel orientation -> rotation (columns: panel local X, Y, Z = its normal) for the four placements used
PANEL_R = {'horizontal': _cols([1, 0, 0], [0, 1, 0], [0, 0, 1]),
           'xz': _cols([1, 0, 0], [0, 0, 1], [0, -1, 0]),          # back panels: normal -y
           'yz': _cols([0, 1, 0], [0, 0, 1], [1, 0, 0])}           # side panels: normal +x


def place_panel(b, occ, orient, origin, w, h, t, material, holes=(), ribs=None, notch_mm=0.0):
    v = b.recipe('parametric:panel', panel_recipe(w, h, t, holes, ribs, notch_mm), material)
    b.pa.part(occ, '', {}, '', placement=tuple(origin), existing=v, rotation=PANEL_R[orient])
    b.counts['panels'] = b.counts.get('panels', 0) + 1
    extra = dict(orient=orient, size=[w, h, t], material=material)
    if ribs:
        from mech.custom.parametric_parts import panel_rib_boxes
        extra['ribs'] = dict(count=int(ribs['rib_count']), width_mm=ribs['rib_width_mm'],
                             height_mm=ribs['rib_depth_mm'], length_mm=ribs['rib_length_mm'],
                             along='xy'[int(ribs['rib_along'])])
        for k, (lo, hi) in enumerate(panel_rib_boxes(dict(width_mm=w, height_mm=h, thickness_mm=t, **ribs))):
            b.bodies.append(body_box('%s:rib-%d' % (occ, k), 'rib', origin, PANEL_R[orient], lo, hi,
                                     'rib %d of %s (in its recipe)' % (k, occ), extra=dict(part_of=occ)))
    b.bodies.append(body_box(occ, 'panel', origin, PANEL_R[orient], [-w / 2, -h / 2, 0.0], [w / 2, h / 2, t],
                             'panel %g x %g x %g (%s)' % (w, h, t, orient), extra=extra))
    return v


def panel_point(orient, origin, x, y):
    R = PANEL_R[orient]
    return [origin[i] + R[i][0] * x + R[i][1] * y for i in range(3)]


def capture(b, occ, pv, edges, play_mm, stops):
    """A panel held by its edges in slots: edges = [(member, outward normal of the member face, point)], stops =
    [(member or None, words)]. Captured when two or more edges find a slot and every other in-plane direction is
    stopped; written as one 'fixed' joint without fasteners (a geometric capture) to the first slot member."""
    found = [(mb, d, pt, mb.slot(d, pt)) for mb, d, pt in edges]
    held = [x for x in found if x[3] is not None]
    missing = [x for x in found if x[3] is None]
    limits = dict(capture=[dict(member=mb.occ, face=_face_name(d), slot=_g(s, 'name') if s else '',
                                at_mm=round(mb.along(pt), 3)) for mb, d, pt, s in found],
                  stops=[w for _m, w in stops], play_mm=play_mm)
    if missing or len(held) < 2:
        why = 'panel %s is not held: its edge(s) %s meet a face with no slot (%s)' % (
            occ, ', '.join('%s %s' % (mb.occ, _face_name(d)) for mb, d, _p, _s in missing) or '-',
            ', '.join('%s is %s' % (mb.occ, mb.face_kind(d)) for mb, d, _p, _s in missing) or 'fewer than two slot edges')
        anchor = (missing or held)[0][0]
        b.pa.fasten('%s-capture' % occ, 'fixed', occ, '%s:bottom' % pv, anchor.occ, '', valid=False, invalid_reason=why)
        b.invalid.append(dict(joint='%s-capture' % occ, body=occ, member=anchor.occ, why=why))
        return False
    mb0 = held[0][0]
    # the side play a panel really has in each slot: (slot opening - panel thickness) / 2 from the rows (2026-11-29:
    # the note used to state play_mm for every panel, true only where the thickness is cut to the opening)
    t_p = float(_jl(_variant(b.m, pv), 'dims_json', {}).get('thickness_mm', 0) or 0)
    sides = sorted({round((float(_jl(s_, 'dims_json', {}).get('opening', 0) or 0) - t_p) / 2.0, 4)
                    for _m, _d, _p, s_ in held if s_ is not None and t_p})
    b.pa.joints.append(dict(name='%s-capture' % occ, kind='fixed', a=occ, fa='%s:bottom' % pv, b=mb0.occ,
                            fb=_g(held[0][3], 'name'), fasteners=[], origin=None, valid=True, invalid_reason='',
                            notes='captured: %d edge(s) in slots (%s), stopped by %s; side play in the slot %s mm '
                                  '(opening - panel thickness) / 2 (design play stated %g mm); a geometric capture '
                                  'with no fastener (it holds while the frame is closed)' % (
                                      len(held), ', '.join('%s %s' % (mb.occ, _face_name(d)) for mb, d, _p, _s in held),
                                      '; '.join(w for _m, w in stops) or 'its slots',
                                      ' / '.join('%g' % x for x in sides) or '?', play_mm),
                            capture=limits))
    return True


def _write(b, name, kind, ground, params, generator, note):
    """write_rows with the capture limits (dof_json '[]', limits_json capture) on capture joints."""
    import json as _json
    rows = b.pa.assembly_rows(name, kind=kind, ground=ground, parameters=params, generator=generator,
                              generator_version=VERSION, notes=note, provenance_id=PROV)
    caps = {j['name']: j for j in b.pa.joints if j.get('capture')}
    rests = {j['name']: j for j in b.pa.joints if j.get('rest')}
    for r in rows['MechJoint']:
        short = r['name'].rsplit('/joint/', 1)[-1]
        if short in caps:
            r['dof_json'] = '[]'
            r['limits_json'] = _json.dumps(caps[short]['capture'], sort_keys=True)
        if short in rests:
            r['limits_json'] = _json.dumps(dict(rests[short]['rest'], origin=rests[short]['origin']), sort_keys=True)
    from mech import mech_assembly_basis as basis
    from mech.custom.library_rows import _persist, _put
    if any(_g(r, 'name') == name for r in _all(b.m, 'MechAssembly')):
        return dict(created=False, rows=rows)
    for cls in ('MechAssembly', 'MechPartInstance', 'MechJoint'):
        for fields in rows[cls]:
            _put(b.m, getattr(basis, cls), fields)
    _persist(b.m, 'mech-parametric-assembly')
    return dict(created=True, rows=rows)


def _summary(b, name, written, params, generator, extra):
    rows = written['rows']
    variants = {_g(v, 'name'): v for v in _all(b.m, 'MechPartVariant')}
    mass, undetermined, count = 0.0, [], {}
    for i in rows['MechPartInstance']:
        mm = float(_g(variants[i['variant_ref']], 'mass_g') or -1)
        if mm >= 0:
            mass += mm
        else:
            undetermined.append(i['variant_ref'])
        count[i['variant_ref']] = count.get(i['variant_ref'], 0) + 1
    bodies = [i for i in rows['MechPartInstance'] if i['quantity_role'] == 'body']
    return dict(dict(ok=True, assembly=name, generator=generator, version=VERSION, parameters=params,
                     created=written['created'],
                     counts=dict(b.counts, instances=len(rows['MechPartInstance']), bodies=len(bodies),
                                 fasteners=len(rows['MechPartInstance']) - len(bodies), joints=len(rows['MechJoint']),
                                 invalid_joints=sum(1 for j in rows['MechJoint'] if not j['valid'])),
                     tolerance_coverage=_coverage_of(b.m, count),
                     instances_by_variant=count, mass_g=round(mass, 2),
                     mass_basis='sum of variant mass_g over instances; variants with undetermined mass excluded: %s' %
                                ', '.join(sorted(set(undetermined))),
                     mass_undetermined=sorted(set(undetermined)), invalid=b.invalid,
                     members={k: dict(role=v.role, profile=v.profile, length_mm=v.length, variant=v.variant,
                                      beam=v.beam_row, level=v.level) for k, v in b.members.items()},
                     ground=rows['MechAssembly'][0]['ground_instance'], notes=b.notes), **extra)


def _setup(manager, generator, params_in, defaults):
    from mech.custom.parametric_assembly import revision
    p = dict(defaults)
    p.update({k: v for k, v in params_in.items() if k in defaults and v not in (None, '')})
    unknown = sorted(k for k in params_in if k not in defaults and k not in ('generator', 'parameters_json'))
    if unknown:
        raise ValueError('unknown parameters %s (known: %s)' % (unknown, ', '.join(sorted(defaults))))
    if int(float(p['profile_mm'])) != 30:
        raise ValueError('profile_mm %r: only the 30 mm system is built (flat rail 30-2-flat, sloped nut M5); the 20 '
                         'mm flat preset exists but its M3 nut and a 20 mm unit are not needed by the proof' % p['profile_mm'])
    if p['corner'] not in ('three-way', 'bracket'):
        raise ValueError("corner must be 'three-way' or 'bracket'")
    if p['x_rail_slots'] in ('', 'auto'):
        p['x_rail_slots'] = 'sides' if p['corner'] == 'three-way' else 'top-bottom'
    if p['post_profile'] in ('', 'auto'):
        # brackets screw into the post slots, so a post carrying any bracket takes the sloped-lip four-slot profile;
        # a three-way cubby (cubes only) keeps the standard 30-4; the shelf's middle level is on brackets
        p['post_profile'] = STD_POST if (p['corner'] == 'three-way' and generator == 'cubby') else SLOPED_POST
    if p['x_rail_slots'] not in R_X:
        raise ValueError("x_rail_slots must be 'top-bottom' (the ruling's words) or 'sides' (turned a quarter)")
    if p['post_profile'] == SLOPED_POST:
        ensure_sloped_post_profile(manager)
    full = dict(p, generator=generator, generator_version=VERSION)
    for k, v in LEGACY_DEFAULTS.items():                 # parameters added later: left out of the hash at their default
        if k in full and _same(full[k], v):
            del full[k]
    return p, 'pa-%s@%s' % (generator, revision(full)[:12]), full


def _same(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return str(a).strip() == str(b).strip()


# ---- floor / shelf supports shared by both generators (Dustin 2026-11-29: "we want generalizable solutions for these
# supports so we can re-usably define shelves for different scenarios") ----------------------------------------------
#
# One set of parameters, implemented once (support_spec, rib_params, place_joists) and used by both generators for the
# panel that carries the load: the cubby's bottom panel, the shelf unit's tiles (every level).
#   support_material   '' = panel_material (printed); a held sheet material (aluminium-6061-t6, steel-s235, ...)
#                      makes the panel line route procure (manufacturing_report: not a printed polymer)
#   rib_count, rib_width_mm, rib_depth_mm   ribs under the panel, generated IN the panel recipe (parametric_parts
#                      panel rib_* parameters: mass, volume, cost and the print box include them), running along the
#                      span between the supports (rib length = the clear span, so the edges stay plain to enter a slot /
#                      rest on a rail), equally spaced across the panel; depth at most the room under the panel
#   support_joists, support_joist_profile   real joist members under the panel at equal spacing across the span,
#                      their ends joined to the side rails as the shelf unit joins its joists (_joist_join: a joint
#                      plate under both bottoms where the rail's bottom face is slotted, else a horizontal bracket in
#                      its inner side slot); refused, named, when the profile does not fit the room under the panel
#   four_edge          'yes': the panel captured on all four edges (needs slots on the side rails' inner faces at the
#                      panel level: generated where the rail orientation allows it, else the joints come out invalid,
#                      named); the shelf tiles already rest on four beams
# Every default reproduces the assemblies made before these parameters existed (left out of the hash at the default).
SUPPORT_DEFAULTS = dict(support_material='', rib_count=0, rib_width_mm=4.0, rib_depth_mm=0.0, support_joists=0,
                        support_joist_profile='auto', four_edge='no')
LEGACY_DEFAULTS = dict(SUPPORT_DEFAULTS, top_brackets='below', mid_joist_plate='separate',
                       side_panel_notch='no', corner_feet='no')
#: stated clearance (knob) added to the panel insert for the side-panel corner notch
SIDE_NOTCH_CLEARANCE_MM = 0.5


def support_spec(p):
    """The parsed support options (module comment above); raises ValueError naming the bad one."""
    n = int(float(p.get('rib_count') or 0))
    rw, rd = float(p.get('rib_width_mm') or 0), float(p.get('rib_depth_mm') or 0)
    if n < 0 or (n and (rw <= 0 or rd <= 0)):
        raise ValueError('ribs: rib_count %s needs a positive rib_width_mm and rib_depth_mm (got %g x %g)' % (n, rw, rd))
    nj = int(float(p.get('support_joists') or 0))
    if nj < 0:
        raise ValueError('support_joists must be 0 or more')
    fe = str(p.get('four_edge') or 'no').strip()
    if fe not in ('no', 'yes'):
        raise ValueError("four_edge must be 'no' or 'yes'")
    jp = str(p.get('support_joist_profile') or 'auto').strip()
    return dict(material=str(p.get('support_material') or '').strip() or p['panel_material'], ribs=n, rib_width_mm=rw,
                rib_depth_mm=rd, joists=nj, joist_profile=SLOPED_POST if jp in ('', 'auto') else jp, four_edge=fe)


def rib_params(sp, along, length_mm, room_mm, what, offset_mm=0.0):
    """The panel-recipe rib parameters (along: 0 = the panel's local X, 1 = local Y), or {} without ribs; refused,
    named, when the ribs are deeper than the room under the panel."""
    if not sp['ribs']:
        return {}
    if sp['rib_depth_mm'] > room_mm + 1e-9:
        raise ValueError('ribs %g mm deep do not fit the %g mm room under %s' % (sp['rib_depth_mm'], room_mm, what))
    return dict(rib_count=float(sp['ribs']), rib_width_mm=sp['rib_width_mm'], rib_depth_mm=sp['rib_depth_mm'],
                rib_length_mm=float(length_mm), rib_along=float(along), rib_offset_mm=round(float(offset_mm), 6))


def room_under(b, lo, hi, z_bottom):
    """The clear height under a panel region (x, y in [lo, hi]) down to the highest body there, or to z = 0."""
    below = [o['hi'][2] for o in b.bodies if o['hi'][2] <= z_bottom + 1e-4 and o['kind'] != 'rib'
             and all(o['lo'][a] < hi[a] - _EPS and o['hi'][a] > lo[a] + _EPS for a in (0, 1))]
    return round(z_bottom - (max(below) if below else 0.0), 6)


def collisions(b, box, skip=()):
    """Bodies whose box overlaps `box` (a body_box) by more than contact."""
    return [o['occ'] for o in b.bodies if o['occ'] not in skip and o['occ'] != box['occ']
            and all(o['lo'][a] < box['hi'][a] - 1e-3 and o['hi'][a] > box['lo'][a] + 1e-3 for a in range(3))]


# ---- the cubby --------------------------------------------------------------------------------------------------

CUBBY_DEFAULTS = dict(width_mm=240.0, depth_mm=200.0, height_mm=250.0, profile_mm=30, corner='three-way',
                      post_profile='auto', rail_profile=FLAT_RAIL, x_rail_slots='auto', beam_material='pla',
                      panel_material='pla', bracket_material='pla', panel_thickness_mm=4.0, panel_insert_mm=5.0,
                      foot_mm=0.0, panels='bottom,top,back,sides', cube_mirror='yes', kind='cubby',
                      floor_thickness_mm=7.6, top_brackets='below', side_panel_notch='no', **SUPPORT_DEFAULTS)
#: floor_thickness_mm (Dustin 2026-11-29: "yes do the 7.6mm panel"): the BOTTOM panel's thickness only (top, back
#: and sides keep panel_thickness_mm). 7.6 = the p30-s8-flat slot opening 8 - 2 x the capture play 0.2: the thickest
#: panel the three-way slot takes (a thicker request is cut to it there and named in layout['floor']). When it equals
#: panel_thickness_mm the key is left out of the hashed parameters, so floor_thickness_mm=4 gives back the assembly
#: (name, parts, positions) the generator made before the parameter existed; regenerate() reads an assembly stored
#: without the key as floor = panel_thickness_mm.
CAPTURE_PLAY_MM = 0.2


def cubby(manager, **params):
    """mech-parametric-assembly generator 'cubby' (module doc)."""
    from mech.custom.parametric_assembly import ParametricAssembly
    try:
        p, name, full = _setup(manager, 'cubby', params, CUBBY_DEFAULTS)
        W, D, H = (_num(p[k], k) for k in ('width_mm', 'depth_mm', 'height_mm'))
        _num(p['floor_thickness_mm'], 'floor_thickness_mm')
    except (ValueError, TypeError) as e:
        return dict(ok=False, error=str(e), suggestion=dict(knob='parameters'))
    if abs(float(p['floor_thickness_mm']) - float(p['panel_thickness_mm'])) < 1e-9:
        from mech.custom.parametric_assembly import revision
        full = {k: v for k, v in full.items() if k != 'floor_thickness_mm'}
        name = 'pa-%s@%s' % ('cubby', revision(full)[:12])
    P = 30.0
    pa = ParametricAssembly(name, 'Cubby %g x %g x %g (%s corners)' % (W, D, H, p['corner']))
    b = Builder(manager, pa, P, p['beam_material'], [])
    t, e = float(p['panel_thickness_mm']), float(p['panel_insert_mm'])
    panels = {x.strip() for x in str(p['panels']).split(',') if x.strip()}
    try:
        if p['corner'] == 'three-way':
            out = _cubby_cube(b, p, W, D, H, P, t, e, panels)
        else:
            out = _cubby_bracket(b, p, W, D, H, P, t, panels)
        out['floor'] = b.floor_info
    except ValueError as exc:
        return dict(ok=False, error=str(exc), suggestion=dict(knob='parameters'))
    note = ('cubby %g x %g x %g, %s corners, posts %s (standing), rails %s (lying; x-rails slots %s). %s' % (
        W, D, H, p['corner'], p['post_profile'], p['rail_profile'], p['x_rail_slots'], ' '.join(b.notes))).strip()
    if b.invalid:
        note += ' %d joint(s) cannot be made (see invalid).' % len(b.invalid)
    out['interior'] = cubby_interior(b, W, D, H)
    out['panel_supports'] = {k: panel_supports(b, 'panel-%s' % k) for k in ('bottom', 'top') if k in out['panels']}
    written = _write(b, name, p['kind'], out['ground'], full, 'cubby', note)
    return _summary(b, name, written, full, 'cubby', dict(layout=out))


def _frame_cube(b, p, W, D, H, P, levels, rail_slots, y_slots=None):
    """Posts between bottom and top cubes; rails at each z in `levels` (rail bottom z). Cube rings at z = 0 and
    z = H - P; any other level gets brackets under its rails. y_slots {level index: 'sides'} turns that level's
    y-rails a quarter (four_edge). Returns the members by key."""
    h = P / 2
    posts = {}
    for ix, x in ((0, h), (1, W - h)):
        for iy, y in ((0, h), (1, D - h)):
            posts[(ix, iy)] = b.add_member('post-%d%d' % (ix, iy), 'post', p['post_profile'], H - 2 * P, (x, y, P),
                                           R_POST)
    rails = {}
    for li, z in enumerate(levels):
        ring = z in (0.0, H - P)
        xs = rail_slots if ring else 'top-bottom'
        for iy, y in ((0, h), (1, D - h)):
            rails[('x', li, iy)] = b.add_member('rail-x-%d%d' % (li, iy), 'rail-x', p['rail_profile'], W - 2 * P,
                                                (P, y, z + h), R_X[xs], level=li)
        for ix, x in ((0, h), (1, W - h)):
            rails[('y', li, ix)] = b.add_member('rail-y-%d%d' % (li, ix), 'rail-y', p['rail_profile'], D - 2 * P,
                                                (x, P, z + h), R_Y[(y_slots or {}).get(li, 'top-bottom')], level=li)
    cube_v, screw_v = _cube_parts(b)
    mirror_v = mirror_cube_variant(b.m, cube_v) if p.get('cube_mirror', 'yes') == 'yes' else None
    for li, z in enumerate(levels):
        if z not in (0.0, H - P):
            continue
        top = z > 0
        for ix, cx in ((0, h), (1, W - h)):
            for iy, cy in ((0, h), (1, D - h)):
                c = [cx, cy, z + h]
                ex, ey, ez = [1 if ix == 0 else -1, 0, 0], [0, 1 if iy == 0 else -1, 0], [0, 0, -1 if top else 1]
                ends = [(rails[('x', li, iy)], 'start' if ix == 0 else 'end', ex),
                        (rails[('y', li, ix)], 'start' if iy == 0 else 'end', ey),
                        (posts[(ix, iy)], 'end' if top else 'start', ez)]
                cube_corner(b, c, ends, cube_v, screw_v, 'cube-%d-%d%d' % (li, ix, iy), mirror_v)
    return posts, rails


def _frame_bracket(b, p, W, D, H, P, levels, rail_slots, z0=0.0, up_levels=()):
    """Posts full height from z0; rails at each level with a bracket under each rail end (ABOVE it, its post leg up
    the post, for the level indices in up_levels: top_brackets='above')."""
    h = P / 2
    posts = {}
    for ix, x in ((0, h), (1, W - h)):
        for iy, y in ((0, h), (1, D - h)):
            posts[(ix, iy)] = b.add_member('post-%d%d' % (ix, iy), 'post', p['post_profile'], H - z0, (x, y, z0), R_POST)
    rails = {}
    for li, z in enumerate(levels):
        for iy, y in ((0, h), (1, D - h)):
            rails[('x', li, iy)] = b.add_member('rail-x-%d%d' % (li, iy), 'rail-x', p['rail_profile'], W - 2 * P,
                                                (P, y, z + h), R_X[rail_slots], level=li)
        for ix, x in ((0, h), (1, W - h)):
            rails[('y', li, ix)] = b.add_member('rail-y-%d%d' % (li, ix), 'rail-y', p['rail_profile'], D - 2 * P,
                                                (x, P, z + h), R_Y['top-bottom'], level=li)
    bvar, bp, _der = b.bracket_recipe(p['bracket_material'])
    for li, z in enumerate(levels):
        _level_brackets(b, posts, rails, li, z, W, D, P, bvar, bp, up=li in up_levels)
    return posts, rails, bvar, bp


def _level_brackets(b, posts, rails, li, z, W, D, P, bvar, bp, up=False):
    """A bracket at each rail end of level li: under the rail (rail leg on its bottom face, post leg down the post), or
    with up=True above it (rail leg on its top face, post leg up the post)."""
    h = P / 2
    for ix in (0, 1):
        for iy in (0, 1):
            post = posts[(ix, iy)]
            for axis in ('x', 'y'):
                if axis == 'x':
                    rail, rd = rails[('x', li, iy)], [1 if ix == 0 else -1, 0, 0]
                    C = [P if ix == 0 else W - P, h if iy == 0 else D - h, z]
                else:
                    rail, rd = rails[('y', li, ix)], [0, 1 if iy == 0 else -1, 0]
                    C = [h if ix == 0 else W - h, P if iy == 0 else D - P, z]
                if up:
                    C[2] = z + P
                b.bracket('bracket-%d-%d%d-%s' % (li, ix, iy, axis), C, [0, 0, 1 if up else -1], rd, post, rail, bvar,
                          bp)


def _floor_t(b, p, t, slot_member=None):
    """The bottom panel's thickness: floor_thickness_mm, cut to the slot (opening - 2 x play) when captured."""
    req = float(p.get('floor_thickness_mm', t))
    info = dict(requested_mm=req, used_mm=req, panel_thickness_mm=t)
    if slot_member is not None:
        sysd = b.system_of(slot_member)
        tmax = sysd['slot_opening_mm'] - 2 * CAPTURE_PLAY_MM
        info.update(slot=sysd['name'], slot_opening_mm=sysd['slot_opening_mm'], play_mm=CAPTURE_PLAY_MM,
                    max_mm=round(tmax, 6), fits=req <= tmax + 1e-9,
                    rule='slot opening %g - 2 x play %g = %g' % (sysd['slot_opening_mm'], CAPTURE_PLAY_MM, tmax))
        if req > tmax + 1e-9:
            info['used_mm'] = round(tmax, 6)
            info['why'] = ('%g mm does not enter the %g mm %s slot opening with %g mm play each side: the largest '
                           'that fits, %g mm, is used' % (req, sysd['slot_opening_mm'], sysd['name'], CAPTURE_PLAY_MM,
                                                          tmax))
            b.notes.append(info['why'])
    b.floor_info = info
    return info['used_mm']


def _cubby_cube(b, p, W, D, H, P, t, e, panels):
    h = P / 2
    sp = support_spec(p)
    four = sp['four_edge'] == 'yes'
    posts, rails = _frame_cube(b, p, W, D, H, P, [0.0, H - P], p['x_rail_slots'], y_slots={0: 'sides'} if four else None)
    mat = p['panel_material']
    lay = dict(ground='cube-0-00', panels={})
    tf = _floor_t(b, p, t, rails[('x', 0, 0)])
    t_top = t
    if 'bottom' in panels or 'top' in panels:
        for key, li in (('bottom', 0), ('top', 1)):
            if key not in panels:
                continue
            t = tf if key == 'bottom' else t_top
            zc = (h if li == 0 else H - h) - t / 2
            w, d = W - 2 * P + (2 * e if four and key == 'bottom' else 0.0), D - 2 * P + 2 * e
            ribs = None
            if key == 'bottom':
                room = room_under(b, [P, P], [W - P, D - P], zc)
                if sp['joists']:
                    place_joists(b, sp, 'joist-floor', 'x', [P + (D - 2 * P) * (k + 1) / (sp['joists'] + 1)
                                                            for k in range(sp['joists'])], P, W - P,
                                 rails[('y', 0, 0)], rails[('y', 0, 1)], zc, room, mat, None, None, level=0)
                ribs = rib_params(sp, 1, D - 2 * P, room, 'the floor (down to the floor plane)')
            pv = place_panel(b, 'panel-%s' % key, 'horizontal', (W / 2, D / 2, zc), w, d, t,
                             sp['material'] if key == 'bottom' else mat, ribs=ribs)
            fr, bk = rails[('x', li, 0)], rails[('x', li, 1)]
            edges = [(fr, [0, 1, 0], [W / 2, P, zc + t / 2]), (bk, [0, -1, 0], [W / 2, D - P, zc + t / 2])]
            stops = [(rails[('y', li, 0)], 'its x ends bear on the y-rails\' inner faces (rail-y-%d0 / %d1)' % (li, li))]
            if four and key == 'bottom':
                edges += [(rails[('y', 0, 0)], [1, 0, 0], [P, D / 2, zc + t / 2]),
                          (rails[('y', 0, 1)], [-1, 0, 0], [W - P, D / 2, zc + t / 2])]
                stops = []
            capture(b, 'panel-%s' % key, pv, edges, 0.2, stops)
            lay['panels'][key] = dict(size_mm=[w, d, t], held='in the inner side slots of the %s' % (
                'x-rails and y-rails (four edges)' if four and key == 'bottom' else 'two x-rails'))
            if key == 'bottom':
                lay['panels'][key]['material'] = sp['material']
        t = t_top
    if 'back' in panels:
        w, hh = W - 2 * P + 2 * e, H - 2 * P
        org = (W / 2, D - h + t / 2, P + hh / 2)
        pv = place_panel(b, 'panel-back', 'xz', org, w, hh, t, mat)
        capture(b, 'panel-back', pv, [(posts[(0, 1)], [1, 0, 0], [P, D - h, H / 2]),
                                      (posts[(1, 1)], [-1, 0, 0], [W - P, D - h, H / 2])], 0.2,
                [(rails[('x', 0, 1)], 'its bottom edge rests on the back bottom x-rail, its top edge under the top one')])
        lay['panels']['back'] = dict(size_mm=[w, hh, t], held='in the facing slots of the two back posts', origin=org)
    if 'sides' in panels:
        for ix, x in ((0, h), (1, W - h)):
            w, hh = D - 2 * P + 2 * e, H - 2 * P + 2 * e
            occ = 'panel-side-%d' % ix
            # side_panel_notch (asi-2 finding, 2026-11-29): a side panel let e into the slots on all four edges has
            # its e x e corner squares inside the corner cubes (99.5 mm3 B-rep overlap each); 'yes' notches each
            # corner e + SIDE_NOTCH_CLEARANCE_MM square
            notch = (e + SIDE_NOTCH_CLEARANCE_MM) if str(p.get('side_panel_notch', 'no')) == 'yes' else 0.0
            pv = place_panel(b, occ, 'yz', (x - t / 2, D / 2, H / 2), w, hh, t, mat, notch_mm=notch)
            sedges = [(posts[(ix, 0)], [0, 1, 0], [x, P, H / 2]), (posts[(ix, 1)], [0, -1, 0], [x, D - P, H / 2]),
                      (rails[('y', 0, ix)], [0, 0, 1], [x, D / 2, P]),
                      (rails[('y', 1, ix)], [0, 0, -1], [x, D / 2, H - P])]
            sstops = []
            if four:            # the bottom y-rails are turned (their slots face +-x): the side panel stands on them
                sedges = sedges[:2] + sedges[3:]
                sstops = [(rails[('y', 0, ix)], 'its bottom edge stands on the turned y-rail rail-y-0%d (covered top)'
                           % ix)]
            capture(b, occ, pv, sedges, 0.2, sstops)
            lay['panels']['side-%d' % ix] = dict(size_mm=[w, hh, t], held='in the posts\' and y-rails\' slots')
    return lay


#: stated knob: the clearance the feet keep under the lowest part that hangs below the cubes' bottom faces
FOOT_MARGIN_MM = 2.0


def corner_feet(b, p, W, D, P):
    """corner_feet='yes' (asi-2 finding, 2026-11-29: the three-way shelf's bottom joist plates hang 6 mm under the
    corner cubes and their M5 heads a further k, so the unit stands on screw heads): one printed foot under each
    bottom corner cube, a drilled-plate recipe P x P x H with a through hole that keeps the cube's bottom screw access
    open (the cube's counterbore diameter + 2 x 0.2). H = the deepest part under the cubes' bottom plane (the plate
    bottoms from the bodies, plus the head height k of the plate screws from the catalogue) + FOOT_MARGIN_MM, rounded
    up to 0.5 mm. Each foot RESTS under its cube (a 'slider' joint, free to separate along z: held by weight; its
    sideways hold is friction, a named gap), written with limits {rest: true}. The existing parts do not move: the
    floor becomes z = -H."""
    from mech.custom.frame_brackets import screw_head
    lowest = min([o['lo'][2] for o in b.bodies] + [0.0])
    head = screw_head(b.m, 'M5', joint_kind='foot')
    k = head['k'] if (head and lowest < 0) else 0.0
    H = math.ceil((-lowest + k + FOOT_MARGIN_MM) * 2 - 1e-9) / 2
    cube_v = next((pp['part'] for pp in b.pa.design['parts'] if pp['id'] == 'cube-0-00'), None)
    cb = 15.0
    if cube_v:
        f = next((x for x in _features(b.m, cube_v) if _g(x, 'kind') == 'counterbore'), None)
        cb = float(_jl(f, 'dims_json', {}).get('counterbore', cb)) if f is not None else cb
    hole = round(cb + 0.4, 6)
    rec = dict(schema='polari.compact-part.v1', family='drilled-plate', units='mm',
               parameters=dict(width_mm=float(P), height_mm=float(P), thickness_mm=float(H)),
               features=[dict(id='access', kind='through-hole', x_mm=0.0, y_mm=0.0, diameter_mm=hole)])
    v = b.recipe('parametric:drilled-plate', rec, p['panel_material'])
    h = P / 2
    out = dict(height_mm=H, basis='deepest part %g mm below the cube bottoms + screw head k %g + margin %g (knob) -> '
                                  'rounded up to 0.5' % (-lowest, k, FOOT_MARGIN_MM), variant=v, hole_mm=hole, feet=[])
    for ix, cx in ((0, h), (1, W - h)):
        for iy, cy in ((0, h), (1, D - h)):
            occ = 'foot-%d%d' % (ix, iy)
            cube = 'cube-0-%d%d' % (ix, iy)
            b.pa.part(occ, '', {}, '', placement=(cx, cy, -H), existing=v, rotation=R_POST)
            b.bodies.append(body_box(occ, 'foot', (cx, cy, -H), R_POST, [-h, -h, 0.0], [h, h, H],
                                     'foot %g x %g x %g under %s' % (P, P, H, cube)))
            b.pa.joints.append(dict(name='%s-rest' % occ, kind='slider', a=cube, fa='', b=occ, fb='%s:top' % v,
                                    fasteners=[], origin=[cx, cy, 0.0], valid=True, invalid_reason='',
                                    notes='%s rests on %s under gravity (free to lift off along z; sideways held by '
                                          'friction only)' % (cube, occ),
                                    rest=dict(rest=True, support=occ, supported=cube, up=[0, 0, 1])))
            out['feet'].append(occ)
            b.counts['feet'] = b.counts.get('feet', 0) + 1
    return out


def _hole(x, y, d=5.5, hid='h'):
    return (hid, x, y, d)


def _top_on_post_taps(b, posts, W, D, H, P, t, mat):
    """top_brackets='above': the top panel (W x D x t at z = H) rests on the four post tops and is held by one ISO
    7380-1 screw per post through a drilled hole into the post's end tap (the `thread` feature at its top end). Screw
    length L in [t + engagement, t + tap depth], engagement = ceil(1.5 d) (beam_splice's stud_engagement_per_d knob,
    printed threads); no held length = the joint written invalid with the range."""
    import math as _m
    from mech.custom.beam_splice import SPLICE_KNOBS as _SPLICE_KNOBS
    from mech.custom.frame_brackets import _iso273_medium, screw_head
    h = P / 2
    holes, fix = [], []
    for ix in (0, 1):
        for iy in (0, 1):
            mb = posts[(ix, iy)]
            tap = mb.tap('end')
            size = str(_jl(tap, 'dims_json', {}).get('end_tap') or '') if tap is not None else ''
            try:
                d = float(size.lstrip('M'))
            except ValueError:
                d = -1.0
            x, y = (h if ix == 0 else W - h), (h if iy == 0 else D - h)
            hid = 'p%d%d' % (ix, iy)
            holes.append(_hole(x - W / 2, y - D / 2, d=_iso273_medium(d), hid=hid))
            fix.append((hid, mb, tap, d, size, [x, y, H]))
    occ = 'panel-top'
    pv = place_panel(b, occ, 'horizontal', (W / 2, D / 2, H), W, D, t, mat, holes)
    per_d = float(_SPLICE_KNOBS.get('stud_engagement_per_d', (1.5,))[0])
    for hid, mb, tap, d, size, pt in fix:
        jn = '%s-%s' % (occ, hid)
        why, screw = '', None
        if tap is None or d <= 0:
            why = '%s has no end tap (with a thread size) at its top end' % mb.occ
        else:
            # the tap depth is not modelled on the beam rows (-1, as for the corner cubes' screws into the same taps):
            # the shortest held length giving the engagement is used and the depth is named in the joint notes
            eng = _m.ceil(per_d * d - 1e-9)
            lo = t + eng
            L = next((x for x in (screw_head(b.m, size, joint_kind='unit-joint') or {}).get('lengths', [])
                      if x >= lo - 1e-9), None)
            if L is None:
                why = 'no %s %s length >= t %g + engagement %g = %g' % (
                    _screw_standard(b.m, 'unit-joint'), size, t, eng, lo)
            else:
                screw = _fc.variant_name(b.m, _fc.screw_family(b.m, 'unit-joint')[0], size, L)
        if why:
            b.pa.fasten(jn, 'fixed', occ, '%s:%s' % (pv, hid), mb.occ, _g(tap, 'name') if tap is not None else '',
                        origin=pt, valid=False, invalid_reason=why)
            b.invalid.append(dict(joint=jn, body=occ, member=mb.occ, why=why))
            continue
        socc = 'screw-' + jn
        b.pa.part(socc, '', {}, '', placement=tuple(pt), existing=screw, rotation=R_POST, role='fastener')
        b.pa.fasten(jn, 'fixed', occ, '%s:%s' % (pv, hid), mb.occ, _g(tap, 'name'), fasteners=(socc,), origin=pt,
                    notes='%s through the top panel into the end tap of %s (engagement >= %g = ceil(%g d), the '
                          'core-stud knob; the tap depth is not modelled on the beam rows)' % (
                        screw, mb.occ, _m.ceil(per_d * d - 1e-9), per_d))
        b.counts['screw-positions'] = b.counts.get('screw-positions', 0) + 1
    return dict(size_mm=[W, D, t], held='resting on the four post tops, screwed into their end taps (4 screws)')


def _cubby_bracket(b, p, W, D, H, P, t, panels):
    h = P / 2
    bvar0, bp0, _d = b.bracket_recipe(p['bracket_material'])
    leg = max(bp0['leg_a_mm'], bp0['leg_b_mm'])
    foot = float(p['foot_mm'] or 0) or math.ceil(leg + 1.0)
    if foot + 1e-9 < leg:
        raise ValueError('foot_mm %g is shorter than the bracket leg %g under the bottom rail' % (foot, leg))
    tb = str(p.get('top_brackets') or 'below')
    if tb not in ('below', 'above'):
        raise ValueError("top_brackets must be 'below' (under the top rails, as before) or 'above'")
    # 'above': the top ring's brackets sit on the rails' top faces with their post leg UP the post. The posts end at
    # H (the outer height), so the post leg needs leg_a of post above the rail top: the top rails drop by leg_a and
    # the top panel rests on the post tops (screwed into their end taps), leg_a above the rails.
    z_top = H - P - (bp0['leg_a_mm'] if tb == 'above' else 0.0)
    posts, rails, bvar, bp = _frame_bracket(b, p, W, D, H, P, [foot, z_top], p['x_rail_slots'],
                                            up_levels=(1,) if tb == 'above' else ())
    b.notes.append('bottom ring raised %g mm (the bracket leg %g + 1, rounded up) so its brackets sit under it' % (
        foot, leg))
    if tb == 'above':
        b.notes.append('top_brackets above: the top rails dropped by the bracket post leg %g mm (rail top at %g) so '
                       'the leg ends at the post top %g; the top panel rests on the post tops, screwed into their '
                       'end taps' % (bp0['leg_a_mm'], z_top + P, H))
    mat = p['panel_material']
    lay = dict(ground='post-00', foot_mm=foot, panels={}, bracket=bvar, bracket_leg_mm=leg)
    q = (W - 2 * P) / 4.0
    tf, t_top = _floor_t(b, p, t), t
    sp = support_spec(p)
    if sp['four_edge'] == 'yes':
        raise ValueError('four_edge on the bracket cubby: the floor rests on the x-rail tops; a fourth and third edge '
                         'on the y-rails needs the panel widened over them, through the corner posts, and the panel '
                         'recipe holds no corner-notch feature (named; not generated)')
    floor_ribs = None
    if 'bottom' in panels:
        zf = foot + P
        room = room_under(b, [P, P], [W - P, D - P], zf)
        if sp['joists'] and sp['ribs']:
            raise ValueError('ribs and support_joists together: the ribs run along the span and would cross the '
                             'joists (not generated)')
        if sp['joists']:
            place_joists(b, sp, 'joist-floor', 'x', [P + (D - 2 * P) * (k + 1) / (sp['joists'] + 1)
                                                    for k in range(sp['joists'])], P, W - P,
                         rails[('y', 0, 0)], rails[('y', 0, 1)], zf, room, mat, bvar, bp, level=0)
        floor_ribs = rib_params(sp, 1, D - 2 * P, room, 'the floor (down to the floor plane)')
    # bottom: resting on the bottom x-rails' top faces, 2 screws into each x-rail top slot
    for key, zb, wp, dp, cx in (('bottom', foot + P, W - 2 * P, D, W / 2), ('top', H, W, D, W / 2)):
        if key not in panels:
            continue
        t = tf if key == 'bottom' else t_top
        if key == 'top' and tb == 'above':
            lay['panels'][key] = _top_on_post_taps(b, posts, W, D, H, P, t, mat)
            continue
        holes = []
        for j, (yr, iy) in enumerate(((h, 0), (D - h, 1))):
            for k, xr in enumerate((W / 2 - q, W / 2 + q)):
                holes.append(_hole(xr - cx, yr - D / 2, hid='s%d%d' % (j, k)))
        occ = 'panel-%s' % key
        pv = place_panel(b, occ, 'horizontal', (cx, D / 2, zb), wp, dp, t, sp['material'] if key == 'bottom' else mat,
                         holes, ribs=floor_ribs if key == 'bottom' else None)
        li = 0 if key == 'bottom' else 1
        for j, (yr, iy) in enumerate(((h, 0), (D - h, 1))):
            for k, xr in enumerate((W / 2 - q, W / 2 + q)):
                b.fasten_into_slot('%s-s%d%d' % (occ, j, k), occ, '%s:s%d%d' % (pv, j, k), rails[('x', li, iy)],
                                   [0, 0, 1], [xr, yr, zb], t, [0, 0, -1])
        lay['panels'][key] = dict(size_mm=[wp, dp, t], held='screwed into the x-rails\' top slots (4 screws)')
        if key == 'bottom':
            lay['panels'][key]['material'] = sp['material']
    t = t_top
    # sides and back: outside the frame, screwed into the posts' outer slots
    zlo, zhi = foot, H
    zq = [zlo + (zhi - zlo) / 4.0, zlo + 3 * (zhi - zlo) / 4.0]
    if 'sides' in panels:
        for ix, xo, out in ((0, 0.0, [-1, 0, 0]), (1, W, [1, 0, 0])):
            holes = [_hole(yy - D / 2, zz - (zlo + zhi) / 2, hid='s%d%d' % (j, k))
                     for j, yy in enumerate((h, D - h)) for k, zz in enumerate(zq)]
            occ = 'panel-side-%d' % ix
            origin = (xo - t if ix == 0 else xo, D / 2, (zlo + zhi) / 2)
            pv = place_panel(b, occ, 'yz', origin, D, zhi - zlo, t, mat, holes)
            for j, (yy, iy) in enumerate(((h, 0), (D - h, 1))):
                for k, zz in enumerate(zq):
                    b.fasten_into_slot('%s-s%d%d' % (occ, j, k), occ, '%s:s%d%d' % (pv, j, k), posts[(ix, iy)], out,
                                       [xo, yy, zz], t, [-v for v in out])
            lay['panels']['side-%d' % ix] = dict(size_mm=[D, zhi - zlo, t], held='screwed into the posts\' outer slots')
    if 'back' in panels:
        holes = [_hole(xx - W / 2, zz - (zlo + zhi) / 2, hid='s%d%d' % (j, k))
                 for j, xx in enumerate((h, W - h)) for k, zz in enumerate(zq)]
        occ = 'panel-back'
        pv = place_panel(b, occ, 'xz', (W / 2, D + t, (zlo + zhi) / 2), W, zhi - zlo, t, mat, holes)
        for j, (xx, ix) in enumerate(((h, 0), (W - h, 1))):
            for k, zz in enumerate(zq):
                b.fasten_into_slot('%s-s%d%d' % (occ, j, k), occ, '%s:s%d%d' % (pv, j, k), posts[(ix, 1)], [0, 1, 0],
                                   [xx, D, zz], t, [0, -1, 0])
        lay['panels']['back'] = dict(size_mm=[W, zhi - zlo, t], held='screwed into the back posts\' outer slots')
    return lay


# ---- the shelf unit -----------------------------------------------------------------------------------------------

SHELF_DEFAULTS = dict(width_mm=600.0, depth_mm=300.0, height_mm=800.0, profile_mm=30, corner='three-way', levels=3,
                      post_profile='auto', rail_profile=FLAT_RAIL, x_rail_slots='auto', beam_material='pla',
                      panel_material='pla', bracket_material='pla', tile_thickness_mm=4.0, foot_mm=0.0,
                      tile_capability='', split_capability='', joist_profile='auto', cube_mirror='yes',
                      kind='shelf_unit', mid_joist_plate='shared', corner_feet='no', **SUPPORT_DEFAULTS)
#: mid_joist_plate (Dustin 2026-11-29: "yes" to one shared plate across the mid rail): where two joists (seam joists, and
#: support joists) meet a mid rail from either side, 'shared' joins both with ONE drilled plate under the rail and both
#: joists (rail screws once, two screws per joist; _shared_mid_plate), 'separate' gives each joist end its own plate as
#: before (the two plates then overlap under the rail and put their rail screws in the same two places: every joist
#: body is now overlap-checked, so those overlaps come out as named invalid joints). 'separate' is left out of the
#: hashed parameters, so it gives back the assembly name made before the parameter existed.


def tile_plan(W, D, P, X, Y, gap_seam=5.5, gap_mid=1.0):
    """The fewest tiles of the area x in [P, W - P] x y in [0, D] that fit an X x Y bed lying flat (axis-aligned,
    either way round), seams at equal spacing: n_x columns (x seams on joists), n_y rows (y seams on mid rails).
    -> dict(n_x, n_y, x_seams, y_seams, tiles=[{i, j, x0, x1, y0, y1, w, d}], rule)."""
    span_x, best = W - 2 * P, None
    for n_y in range(1, 20):
        for n_x in range(1, 40):
            wx, dy = span_x / n_x, D / n_y
            if (wx <= X + EPS and dy <= Y + EPS) or (wx <= Y + EPS and dy <= X + EPS):
                if best is None or n_x * n_y < best[0] * best[1] or (n_x * n_y == best[0] * best[1] and n_y < best[1]):
                    best = (n_x, n_y)
                break
    if best is None:
        return dict(ok=False, error='no tile grid fits a %g x %g bed' % (X, Y))
    n_x, n_y = best
    xs = [P + k * span_x / n_x for k in range(1, n_x)]
    ys = [j * D / n_y for j in range(1, n_y)]
    xb = [P] + xs + [W - P]
    yb = [0.0] + ys + [D]
    tiles = []
    for i in range(n_x):
        x0 = xb[i] + (gap_seam / 2 if i > 0 else 0.0)
        x1 = xb[i + 1] - (gap_seam / 2 if i < n_x - 1 else 0.0)
        for j in range(n_y):
            y0 = yb[j] + (gap_mid / 2 if j > 0 else 0.0)
            y1 = yb[j + 1] - (gap_mid / 2 if j < n_y - 1 else 0.0)
            tiles.append(dict(i=i, j=j, x0=round(x0, 6), x1=round(x1, 6), y0=round(y0, 6), y1=round(y1, 6),
                              w=round(x1 - x0, 6), d=round(y1 - y0, 6)))
    return dict(ok=True, n_x=n_x, n_y=n_y, x_seams=xs, y_seams=ys, tiles=tiles, count=len(tiles),
                rule='fewest n_x x n_y with (W - 2P) / n_x and D / n_y fitting %g x %g lying flat: %d x %d = %d tiles' % (
                    X, Y, n_x, n_y, n_x * n_y))


def _bed(manager, capability):
    from mech.custom.part_feasibility import _Limits
    lim = _Limits(manager, capability, '')
    env = [lim.get('dimension:build_%s' % a, need=False) for a in 'xyz']
    if None in env:
        return None
    return tuple(float(e['value']) for e in env)


def shelf_unit(manager, **params):
    """mech-parametric-assembly generator 'shelf-unit' (module doc)."""
    from mech.custom.parametric_assembly import ParametricAssembly
    try:
        p, name, full = _setup(manager, 'shelf-unit', params, SHELF_DEFAULTS)
        W, D, H = (_num(p[k], k) for k in ('width_mm', 'depth_mm', 'height_mm'))
        nlev = int(p['levels'])
        if nlev < 2:
            raise ValueError('levels must be >= 2 (bottom and top)')
        if str(p['mid_joist_plate']).strip() not in ('shared', 'separate'):
            raise ValueError("mid_joist_plate must be 'shared' or 'separate'")
    except (ValueError, TypeError) as e:
        return dict(ok=False, error=str(e), suggestion=dict(knob='parameters'))
    if not p['tile_capability'] or not p['split_capability']:
        return dict(ok=False, error='state tile_capability (the machine whose bed sizes the shelf tiles) and '
                                    'split_capability (the machine the long members are split for); no default '
                                    'machine (mech seeds none)', suggestion=dict(knob='tile_capability / split_capability'))
    bed = _bed(manager, p['tile_capability'])
    if bed is None:
        return dict(ok=False, error='capability %r states no build_x / build_y / build_z' % p['tile_capability'],
                    suggestion=dict(knob='tile_capability'))
    P = 30.0
    joist_profile = p['joist_profile'] if p['joist_profile'] not in ('', 'auto') else SLOPED_POST
    if joist_profile == SLOPED_POST:
        ensure_sloped_post_profile(manager)
    full['joist_profile'] = joist_profile
    pa = ParametricAssembly(name, 'Shelf unit %g x %g x %g, %d levels (%s corners)' % (W, D, H, nlev, p['corner']))
    b = Builder(manager, pa, P, p['beam_material'], [])
    try:
        out = _shelf(b, p, W, D, H, P, nlev, bed, joist_profile)
    except ValueError as exc:
        return dict(ok=False, error=str(exc), suggestion=dict(knob='parameters'))
    note = ('shelf unit %g x %g x %g, %d levels, %s corners, posts %s, rails %s, joists %s; tiles for %s (%g x %g). %s'
            % (W, D, H, nlev, p['corner'], p['post_profile'], p['rail_profile'], joist_profile, p['tile_capability'],
               bed[0], bed[1], ' '.join(b.notes))).strip()
    if b.invalid:
        note += ' %d joint(s) cannot be made (see invalid).' % len(b.invalid)
    out['interior'] = shelf_interior(b, W, D, H, out)
    out['panel_supports'] = {t_['occ']: panel_supports(b, t_['occ']) for lv in out['levels'] for t_ in lv['tiles']}
    written = _write(b, name, p['kind'], out['ground'], full, 'shelf-unit', note)
    res = _summary(b, name, written, full, 'shelf-unit', dict(layout=out))
    if not written['created']:
        res['splits'] = out.get('splits_planned')
        return res
    res['splits'] = _split_members(manager, b, name, p, out, W, D, H, P)
    return res


def _levels(H, P, nlev, foot, cube):
    """Rail-bottom z of each level: bottom (0 with cubes, else foot), top H - P, the others equally between."""
    z0 = 0.0 if cube else foot
    zt = H - P
    return [z0 + k * (zt - z0) / (nlev - 1) for k in range(nlev)]


def _shelf(b, p, W, D, H, P, nlev, bed, joist_profile):
    h = P / 2
    cube = p['corner'] == 'three-way'
    bvar, bp, _der = b.bracket_recipe(p['bracket_material'])
    leg = max(bp['leg_a_mm'], bp['leg_b_mm'])
    foot = float(p['foot_mm'] or 0) or math.ceil(leg + 1.0)
    levels = _levels(H, P, nlev, foot, cube)
    if cube:
        posts, rails = _frame_cube(b, p, W, D, H, P, levels, p['x_rail_slots'])
        for li, z in enumerate(levels):
            if z not in (0.0, H - P):
                _level_brackets(b, posts, rails, li, z, W, D, P, bvar, bp)
        ground = 'cube-0-00'
    else:
        posts, rails, bvar, bp = _frame_bracket(b, p, W, D, H, P, levels, p['x_rail_slots'])
        ground = 'post-00'
        b.notes.append('bottom level raised %g mm so its brackets sit under it' % foot)
    plan = tile_plan(W, D, P, bed[0], bed[1])
    if not plan['ok']:
        raise ValueError(plan['error'])
    t = float(p['tile_thickness_mm'])
    washer_v = _fc.sized_variant(b.m, 'washer', 'unit-joint', 'M5')
    washer = next((v for v in _all(b.m, 'MechPartVariant') if _g(v, 'name') == washer_v), None)
    wh = float(_jl(washer, 'dims_json', {}).get('h', 1.0)) if washer is not None else 1.0
    lay = dict(ground=ground, levels_z=levels, foot_mm=None if cube else foot, tile_plan=plan, levels=[],
               bracket=bvar, bracket_leg_mm=leg)
    for li, z in enumerate(levels):
        lay['levels'].append(_shelf_level(b, p, rails, li, z, W, D, H, P, plan, t, joist_profile,
                                          (washer_v, wh), bvar, bp, leg, cube and z in (0.0, H - P)))
    lay['splits_planned'] = dict(posts=len(posts), rails=sum(1 for k in rails if k[0] == 'x'))
    lay['joist_overlaps'] = check_joist_overlaps(b)
    if cube and str(p.get('corner_feet', 'no')) == 'yes':
        lay['feet'] = corner_feet(b, p, W, D, P)
    return lay


JOIST_BODY_PREFIXES = ('joist-', 'plate-join-', 'bracket-join-', 'plate-end-', 'plate-mid-', 'plate-seam-')


def check_joist_overlaps(b):
    """Every joist and its joint hardware (end / mid / join plates and brackets, shared seam plates) checked for overlap
    with any other body, as place_joists does for the support joists (whose own bodies it already checked; skipped
    here). Each overlapping pair is written once, as an invalid joint on the later-placed body naming the other.
    -> [{body, hits}]."""
    done = getattr(b, 'overlap_checked', set())       # the support joists' bodies: place_joists checked them against
    order = {o['occ']: i for i, o in enumerate(b.bodies)}   # every body placed before them (and later bodies sit apart)
    mine = lambda occ: occ.startswith(JOIST_BODY_PREFIXES)
    out = []
    for i, o in enumerate(b.bodies):
        if not mine(o['occ']) or o['occ'] in done:
            continue
        hit = [h for h in collisions(b, o) if h not in done and not (mine(h) and order.get(h, -1) > i)]
        if not hit:
            continue
        why = '%s overlaps %s (joist hardware in the same place)' % (o['occ'], ', '.join(sorted(set(hit))))
        b.pa.fasten('%s-collision' % o['occ'], 'fixed', o['occ'], '', hit[0], '', valid=False, invalid_reason=why)
        b.invalid.append(dict(joint='%s-collision' % o['occ'], body=o['occ'], member=hit[0], why=why))
        out.append(dict(body=o['occ'], hits=sorted(set(hit))))
    return out


def _plate(b, occ, centre, holes_xy, material, t=6.0):
    """A drilled joint plate (printed flat) under bottom faces: holes_xy are absolute (x, y); returns its variant."""
    xs = [x for x, _y in holes_xy]
    ys = [y for _x, y in holes_xy]
    e2 = 8.0
    w, d = max(xs) - min(xs) + 2 * e2, max(ys) - min(ys) + 2 * e2
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    rec = dict(schema='polari.compact-part.v1', family='drilled-plate', units='mm',
               parameters=dict(width_mm=w, height_mm=d, thickness_mm=t),
               features=[dict(id='h%d' % i, kind='through-hole', x_mm=round(x - cx, 6), y_mm=round(y - cy, 6),
                              diameter_mm=5.5) for i, (x, y) in enumerate(holes_xy)])
    v = b.recipe('parametric:drilled-plate', rec, material)
    b.pa.part(occ, '', {}, '', placement=(cx, cy, centre[2] - t), existing=v, rotation=R_POST)
    b.bodies.append(body_box(occ, 'plate', (cx, cy, centre[2] - t), R_POST, [-w / 2, -d / 2, 0.0], [w / 2, d / 2, t],
                             'joint plate %g x %g x %g' % (w, d, t)))
    b.counts['joint-plates'] = b.counts.get('joint-plates', 0) + 1
    return v, (cx, cy, w, d)


def _plate_join(b, occ, mA, holesA, mB, holesB, zb, material, t=6.0):
    return _plate_join_n(b, occ, ((mA, holesA), (mB, holesB)), zb, material, t)


def _plate_join_n(b, occ, member_holes, zb, material, t=6.0):
    """One drilled plate under the bottoms of several members: [(member, holes)], the holes in that order (so two
    members give exactly what _plate_join gave)."""
    pv, box = _plate(b, occ, (0, 0, zb), [xy for _m, hs in member_holes for xy in hs], material, t)
    i = 0
    for mb, hs in member_holes:
        for (x, y) in hs:
            b.fasten_into_slot('%s-h%d' % (occ, i), occ, '%s:h%d' % (pv, i), mb, [0, 0, -1], [x, y, zb], t, [0, 0, 1])
            i += 1
    return box


def _shelf_level(b, p, rails, li, z, W, D, H, P, plan, t, joist_profile, washer, bvar, bp, leg, cube_ring):
    h = P / 2
    zb, zt, zc = z, z + P, z + h
    mat = p['panel_material']
    out = dict(level=li, z_bottom=z, joists=[], mid_rails=[], tiles=[], plates=[])
    # end joists (alongside the y-rails, inside)
    ends = {}
    for ix, x in ((0, P + h), (1, W - P - h)):
        mb = b.add_member('joist-end-%d-%d' % (li, ix), 'joist', joist_profile, D - 2 * P, (x, P, zc),
                          R_Y['top-bottom'], level=li)
        ends[ix] = mb
        out['joists'].append(mb.occ)
        yr = rails[('y', li, ix)]
        clear = (leg + 2.0) if not cube_ring else 2.0
        for side, yc in (('f', P + clear + 18.0), ('b', D - P - clear - 18.0)):
            holes_r = [(h if ix == 0 else W - h, yc - 10), (h if ix == 0 else W - h, yc + 10)]
            holes_j = [(x, yc - 10), (x, yc + 10)]
            out['plates'].append(_plate_join(b, 'plate-end-%d-%d%s' % (li, ix, side), yr, holes_r, mb, holes_j, zb, mat))
    # mid rails (between the end joists)
    mids = []
    for j, ys in enumerate(plan['y_seams']):
        mb = b.add_member('rail-mid-%d-%d' % (li, j), 'rail-mid', p['rail_profile'], W - 4 * P, (2 * P, ys, zc),
                          R_X['top-bottom'], level=li)
        mids.append(mb)
        out['mid_rails'].append(mb.occ)
        for ix, xj, sgn in ((0, P + h, 1), (1, W - P - h, -1)):
            holes_j = [(xj, ys - 10), (xj, ys + 10)]
            x_face = 2 * P if ix == 0 else W - 2 * P
            holes_m = [(x_face + sgn * 10, ys), (x_face + sgn * 30, ys)]
            out['plates'].append(_plate_join(b, 'plate-mid-%d-%d%d' % (li, j, ix), ends[ix], holes_j, mb, holes_m, zb,
                                             mat))
    # seam joists (split by the mid rails)
    xr_front, xr_back = rails[('x', li, 0)], rails[('x', li, 1)]
    supports_y = [(xr_front, P, 'front')] + [(m, None, 'mid') for m in mids] + [(xr_back, D - P, 'back')]
    ylines = [P] + [ys for ys in plan['y_seams']] + [D - P]
    seams = {}
    # mid_joist_plate 'shared': at a mid rail with a slotted bottom, the joist ends on either side share one plate
    shared = {j for j in range(1, len(ylines) - 1)
              if p.get('mid_joist_plate', 'separate') == 'shared' and mids[j - 1].face_kind([0, 0, -1]) == 'slot'}
    out['shared_mid_plates'] = []
    for k, xs in enumerate(plan['x_seams']):
        for j in range(len(ylines) - 1):
            y0 = ylines[j] + (h if j > 0 else 0.0)
            y1 = ylines[j + 1] - (h if j + 1 < len(ylines) - 1 else 0.0)
            mb = b.add_member('joist-%d-%d%d' % (li, k, j), 'joist', joist_profile, y1 - y0, (xs, y0, zc),
                              R_Y['top-bottom'], level=li)
            seams[(k, j)] = mb
            out['joists'].append(mb.occ)
            if j in shared:
                out['shared_mid_plates'].append(_shared_mid_plate(
                    b, 'plate-seam-%d-%d%d' % (li, k, j - 1), mids[j - 1], xs, seams[(k, j - 1)], mb, zb, mat))
            for end, yface, sup, dirn in (('s', y0, supports_y[j][0], 1), ('e', y1, supports_y[j + 1][0], -1)):
                if (end == 's' and j in shared) or (end == 'e' and j + 1 in shared):
                    continue
                _joist_join(b, 'join-%d-%d%d%s' % (li, k, j, end), mb, sup, xs, yface, dirn, zb, zc, mat, bvar, bp)
    # support options (shared with the cubby): extra joists under each tile column, ribs in the tile recipe
    sp = support_spec(p)
    xfaces = [P + P] + [v for xs in plan['x_seams'] for v in (xs - h, xs + h)] + [W - 2 * P]
    if sp['joists'] and sp['ribs']:
        raise ValueError('ribs and support_joists together: the ribs run along the span and would cross the joists '
                         '(not generated)')
    if sp['joists']:
        sj_h = _profile_hw(b, sp['joist_profile'])[1]
        sj_shared = shared if abs(zt - sj_h - zb) < 1e-6 else set()   # the joist bottoms level with the mid rail's
        if shared and not sj_shared:
            b.notes.append('support joists %s (%g tall): their bottoms are not level with the mid rail bottom, so they '
                           'keep separate plates at the mid rail' % (sp['joist_profile'], sj_h))
        for i in range(plan['n_x']):
            xa, xb_ = xfaces[2 * i], xfaces[2 * i + 1]
            pos = [xa + (xb_ - xa) * (k + 1) / (sp['joists'] + 1) for k in range(sp['joists'])]
            col = {}
            for j in range(len(ylines) - 1):
                y0 = ylines[j] + (h if j > 0 else 0.0)
                y1 = ylines[j + 1] - (h if j + 1 < len(ylines) - 1 else 0.0)
                col[j] = place_joists(
                    b, sp, 'joist-%d-c%d-%d' % (li, i, j), 'y', pos, y0, y1, supports_y[j][0], supports_y[j + 1][0],
                    zt, None, mat, bvar, bp, level=li, skip_lo=j in sj_shared, skip_hi=j + 1 in sj_shared)
                out['joists'] += [m_.occ for m_ in col[j]]
                if j in sj_shared:
                    for q, (m_lo, m_hi) in enumerate(zip(col[j - 1], col[j])):
                        out['shared_mid_plates'].append(_shared_mid_plate(
                            b, 'plate-seam-%d-c%d-%d-%d' % (li, i, j - 1, q), mids[j - 1], pos[q], m_lo, m_hi, zb, mat))
    if sp['four_edge'] == 'yes':
        b.notes.append('four_edge: the shelf tiles already rest on four beams (rails and joists); nothing added')
    # tiles
    for tl in plan['tiles']:
        i, j = tl['i'], tl['j']
        occ = 'tile-%d-%d%d' % (li, i, j)
        cx, cy = (tl['x0'] + tl['x1']) / 2, (tl['y0'] + tl['y1']) / 2
        holes, fixes = [], []
        jseg = j                                         # joist segment under this tile row
        yj0 = ylines[jseg] + (h if jseg > 0 else 0.0)
        yj1 = ylines[jseg + 1] - (h if jseg + 1 < len(ylines) - 1 else 0.0)
        yq = [yj0 + (yj1 - yj0) / 4.0, yj0 + 3 * (yj1 - yj0) / 4.0]
        if i == 0:
            fixes.append(('end', ends[0], P + h))
        if i == plan['n_x'] - 1:
            fixes.append(('end', ends[1], W - P - h))
        for nk, side in ((i - 1, 'lo'), (i, 'hi')):
            if 0 <= nk < len(plan['x_seams']) and not (side == 'lo' and i == 0) and not (side == 'hi' and i == plan['n_x'] - 1):
                fixes.append(('seam', seams[(nk, jseg)], plan['x_seams'][nk]))
        for kind, mb, xx in fixes:
            if kind == 'end':
                for q, yy in enumerate(yq):
                    holes.append(_hole(xx - cx, yy - cy, hid='e%d%d' % (0 if xx < W / 2 else 1, q)))
        ribs = None
        if sp['ribs']:
            from mech.custom.parametric_parts import panel_rib_boxes
            ribs = rib_params(sp, 1, yj1 - yj0, 1e9, occ, offset_mm=(yj0 + yj1) / 2 - cy)
            room = min(room_under(b, [cx + lo[0], cy + lo[1]], [cx + hi[0], cy + hi[1]], zt) for lo, hi in
                       panel_rib_boxes(dict(width_mm=tl['w'], height_mm=tl['d'], thickness_mm=t, **ribs)))
            ribs = rib_params(sp, 1, yj1 - yj0, room, '%s (under its ribs\' footprints)' % occ,
                              offset_mm=(yj0 + yj1) / 2 - cy)
        pv = place_panel(b, occ, 'horizontal', (cx, cy, zt), tl['w'], tl['d'], t, sp['material'], holes, ribs=ribs)
        if ribs:
            hit = sorted({h_ for o in b.bodies if o.get('part_of') == occ for h_ in collisions(b, o, skip={occ})
                          if not h_.startswith(occ + ':')})
            if hit:
                raise ValueError('ribs of %s overlap %s (the joists under the tile): not generated' % (occ,
                                                                                                      ', '.join(hit)))
        b.counts['tiles'] = b.counts.get('tiles', 0) + 1
        for kind, mb, xx in fixes:
            for q, yy in enumerate(yq):
                if kind == 'end':
                    hid = 'e%d%d' % (0 if xx < W / 2 else 1, q)
                    b.fasten_into_slot('%s-%s' % (occ, hid), occ, '%s:%s' % (pv, hid), mb, [0, 0, 1], [xx, yy, zt], t,
                                       [0, 0, -1])
                else:
                    cname = 'clamp-%d-%s-%d' % (li, mb.occ.split('-', 1)[1], q)
                    if cname in b.clamps:
                        b.pa.fasten('%s-%s' % (occ, cname), 'fixed', occ, '%s:bottom' % pv, mb.occ,
                                    b.clamps[cname][1], fasteners=b.clamps[cname][0],
                                    origin=[xx, yy, zt], notes='seam clamp (shared screw and washer)')
                        continue
                    ok = b.fasten_into_slot(cname, occ, '%s:bottom' % pv, mb, [0, 0, 1], [xx, yy, zt], t, [0, 0, -1],
                                            washer=washer)
                    if ok:
                        j_ = b.pa.joints[-1]
                        b.clamps[cname] = (tuple(j_['fasteners']), j_['fb'])
                        b.counts['seam-clamps'] = b.counts.get('seam-clamps', 0) + 1
        out['tiles'].append(dict(occ=occ, size_mm=[tl['w'], tl['d'], t], fixed_to=[mb.occ for _k, mb, _x in fixes]))
    return out


def _shared_mid_plate(b, occ, rail, pos, joist_lo, joist_hi, zb, mat):
    """mid_joist_plate 'shared': ONE drilled plate (printed flat, 6 mm, _plate) under a mid rail (along x, centre line
    y = yr, bottom face slotted) and the two joists (along y, at x = pos) that end on its faces y = yr -+ P/2 from
    either side. Holes: the rail's two (pos -+ 10, yr), exactly where each separate plate put them, then each joist's
    two at 10 and 30 mm from the rail face, exactly where each separate plate put them; each hole a screw + T-nut into
    the member's bottom slot (Builder.fasten_into_slot: the screw length chosen from the catalogue for the 6 mm plate).
    The plate is 36 x (2 x (P/2 + 30) + 16) = 36 x 106 for P 30, against two 36 x 61 plates that overlapped by 16 under
    the rail. -> dict(occ, rail, joists, box=(cx, cy, w, d))."""
    h = b.P / 2
    yr = rail.start[1]
    holes_r = [(pos - 10, yr), (pos + 10, yr)]
    holes_lo = [(pos, yr - h - 10), (pos, yr - h - 30)]
    holes_hi = [(pos, yr + h + 10), (pos, yr + h + 30)]
    box = _plate_join_n(b, occ, ((rail, holes_r), (joist_lo, holes_lo), (joist_hi, holes_hi)), zb, mat)
    b.counts['shared-mid-plates'] = b.counts.get('shared-mid-plates', 0) + 1
    return dict(occ=occ, rail=rail.occ, joists=[joist_lo.occ, joist_hi.occ], box=box)


def _joist_join(b, occ, joist, sup, xs, yface, dirn, zb, zc, mat, bvar, bp):
    """A seam-joist end against a rail's inner face at y = yface: a joint plate under both bottoms when the rail has a
    bottom slot, else a horizontal corner bracket in the rail's inner side slot (joist side slot + rail side slot)."""
    return _joist_join_axis(b, occ, joist, sup, 'y', xs, yface, dirn, zb, zc, mat, bvar, bp)


def _joist_join_axis(b, occ, joist, sup, along, pos, face, dirn, zb, zc, mat, bvar, bp):
    """_joist_join for a joist running along `along` ('y': at x = pos, its end at y = face; 'x': at y = pos, its end at
    x = face), dirn the direction from the rail face into the joist. The 'y' case is the shelf unit's seam joist
    (same holes, same order)."""
    h = b.P / 2
    if sup.face_kind([0, 0, -1]) == 'slot':
        if along == 'y':
            yr = sup.start[1]
            holes_r = [(pos - 10, yr), (pos + 10, yr)]
            holes_j = [(pos, face + dirn * 10), (pos, face + dirn * 30)]
        else:
            xr = sup.start[0]
            holes_r = [(xr, pos - 10), (xr, pos + 10)]
            holes_j = [(face + dirn * 10, pos), (face + dirn * 30, pos)]
        _plate_join(b, 'plate-' + occ, sup, holes_r, joist, holes_j, zb, mat)
        return 'plate'
    if along == 'y':
        C, legA, legB = [pos + h, face, zc], [1, 0, 0], [0, dirn, 0]
    else:
        C, legA, legB = [face, pos + h, zc], [0, 1, 0], [dirn, 0, 0]
    b.bracket('bracket-' + occ, C, legA, legB, sup, joist, bvar, bp)
    return 'bracket'


def _profile_hw(b, profile):
    prow = next((r for r in _all(b.m, 'MechExtrusionProfile') if _g(r, 'name') == profile), None)
    if prow is None:
        raise ValueError('support_joist_profile %r: no MechExtrusionProfile row' % profile)
    return float(_g(prow, 'width_mm') or b.P), float(_g(prow, 'height_mm') or b.P)


def place_joists(b, sp, tag, along, positions, face_lo, face_hi, sup_lo, sup_hi, z_top, room, mat, bvar, bp,
                 level=None, skip_lo=False, skip_hi=False):
    """support_joists: one joist member per position (at x = pos when along 'y', y = pos when along 'x'), running from
    the inner face face_lo of rail sup_lo to face_hi of sup_hi, its top at z_top (the panel's underside), each end
    joined by _joist_join_axis; refused when the profile is taller than the room under the panel. A joist or plate
    that overlaps a body already placed is written as an invalid joint naming the body. -> [members]."""
    if sp['joist_profile'] == SLOPED_POST:
        ensure_sloped_post_profile(b.m)
    pw, ph = _profile_hw(b, sp['joist_profile'])
    if room is None:            # the room under each joist's own footprint
        room = min(room_under(b, [pos - pw / 2, face_lo] if along == 'y' else [face_lo, pos - pw / 2],
                              [pos + pw / 2, face_hi] if along == 'y' else [face_hi, pos + pw / 2], z_top)
                   for pos in positions)
    if ph > room + 1e-9:
        raise ValueError('support_joists: the %s joist is %g mm tall and the room under the panel is %g mm' % (
            sp['joist_profile'], ph, room))
    zc, zb = z_top - ph / 2, z_top - ph
    out = []
    for k, pos in enumerate(positions):
        before = len(b.bodies)
        occ = '%s-%d' % (tag, k)
        if along == 'y':
            mb = b.add_member(occ, 'joist', sp['joist_profile'], face_hi - face_lo, (pos, face_lo, zc), R_Y['top-bottom'],
                              level=level)
        else:
            mb = b.add_member(occ, 'joist', sp['joist_profile'], face_hi - face_lo, (face_lo, pos, zc),
                              R_X['top-bottom'], level=level)
        # skip_lo / skip_hi: that end is joined by the caller (the shelf unit's shared mid-rail plate)
        if not skip_lo:
            _joist_join_axis(b, 'join-%s-s' % occ, mb, sup_lo, along, pos, face_lo, 1, zb, zc, mat, bvar, bp)
        if not skip_hi:
            _joist_join_axis(b, 'join-%s-e' % occ, mb, sup_hi, along, pos, face_hi, -1, zb, zc, mat, bvar, bp)
        new = b.bodies[before:]
        mine = {o['occ'] for o in new}
        if not hasattr(b, 'overlap_checked'):
            b.overlap_checked = set()
        b.overlap_checked |= mine
        for o in new:
            hit = collisions(b, o, skip=mine)
            if hit:
                why = '%s overlaps %s (the support joist does not fit there)' % (o['occ'], ', '.join(sorted(set(hit))))
                b.pa.fasten('%s-collision' % o['occ'], 'fixed', o['occ'], '', hit[0], '', valid=False,
                            invalid_reason=why)
                b.invalid.append(dict(joint='%s-collision' % o['occ'], body=o['occ'], member=hit[0], why=why))
        b.counts['support-joists'] = b.counts.get('support-joists', 0) + 1
        out.append(mb)
    return out


def _split_members(manager, b, name, p, out, W, D, H, P):
    """Splice the long members through mech-beam-split (instance re-pointed at the aggregate node). Posts: core stud,
    the middle fifth of their length and their bracket / rail zones forbidden. Rails: a splice plate when the member's
    bottom face is slotted, else a core stud; parallel members of one level staggered."""
    from mech.custom.beam_split import beam_split
    cap = p['split_capability']
    res = dict(capability=cap, members={})
    leg = out.get('bracket_leg_mm') or 0.0
    done_x, one_piece = {}, {}
    for occ, mb in sorted(b.members.items()):
        inst = '%s/part/%s' % (name, occ)
        forb, kind, up, stagger = [], 'core-stud', 'N', []
        if mb.role == 'post':
            for z in out['levels_z']:
                lo, hi = z - leg - 5.0 - mb.start[2], z + P + 5.0 - mb.start[2]
                if hi > 0 and lo < mb.length:
                    forb.append([max(0.0, lo), min(mb.length, hi)])
        elif mb.role in ('rail-x', 'rail-mid', 'rail-y', 'joist'):
            bottom = mb.face_kind([0, 0, -1])
            if mb.role in ('rail-x', 'rail-mid') and bottom == 'slot':
                kind = 'splice-plate'
            if mb.role in ('rail-x', 'rail-mid') and bottom != 'slot':
                up = 'W' if mb.R == R_X['sides'] else 'N'
            if mb.role in ('rail-x', 'rail-mid'):
                stagger = [s0 + x - mb.start[0] for s0, js in done_x.get(mb.level, []) for x in js]
        stg = [x for x in stagger if 0 < x < mb.length]
        ck = (mb.beam_row, kind, up, json.dumps(forb), json.dumps(stg))
        if ck in one_piece:                      # the same beam row already fits whole: no node, no call
            r = one_piece[ck]
        else:
            r = beam_split(manager, beam=mb.beam_row, capability=cap, material=p['beam_material'],
                           forbidden_json=json.dumps(forb), instance=inst, assembly=name, splice=kind, up_face=up,
                           stagger_json=json.dumps(stg), print_limits='knob')
            if r.get('verdict') == 'one-piece':
                one_piece[ck] = r
        entry = dict(role=mb.role, length_mm=mb.length, splice=kind, verdict=r.get('verdict'), ok=r.get('ok'),
                     pieces=r.get('n', 1 if r.get('verdict') == 'one-piece' else None), lengths_mm=r.get('lengths_mm'),
                     joints_mm=r.get('joints_mm', []), node=r.get('node', ''), error=r.get('error', ''),
                     forbidden=forb, up_face=up, rule=(r.get('splice') or {}).get('rule'))
        res['members'][occ] = entry
        if mb.role in ('rail-x', 'rail-mid') and r.get('ok'):
            done_x.setdefault(mb.level, []).append((mb.start[0], r.get('joints_mm') or []))
    return res


# ---- the generated geometry as boxes: interior, entry opening, panel supports (cost/stowage, Dustin 2026-11-29) ----
#
# Every body the generators place (beams, panels, brackets, cubes, joint plates) is recorded as its world axis-aligned
# box (body_box: the part's local box through its placement and rotation; every rotation used here is a signed
# permutation, so the box is exact for beams, panels and plates, and the bracket's L is taken as its bounding box).
# The interior is then SEARCHED among those boxes, never written as a constant:
#   best_box     the largest empty axis-aligned box that contains a seed point, each face either the face of a body or
#                the outer envelope; candidates are the body faces on each side of the seed (exhaustive over them)
#   opening      the clear rectangle (x by z) through the depth of the front frame (y 0 .. the front members' depth)
#   clear_box    the largest empty box OPEN TO THE FRONT (its y_lo is the front plane): what an item can be slid
#                straight into; packing uses this box
#   enclosed_box the largest empty box anywhere around the centre (may sit behind a narrower opening: information)
#   floor_well   the empty box under the clear box (seeded just below its floor), ceiling_recess the one above it
# Each face names the bodies that bound it ('envelope' = the outer bound / the open front).

_EPS = 1e-6


def body_box(occ, kind, origin, R, lo, hi, what, extra=None):
    corners = [[(lo, hi)[i >> k & 1][k] for k in range(3)] for i in range(8)]
    pts = [[origin[r] + sum(R[r][k] * c[k] for k in range(3)) for r in range(3)] for c in corners]
    out = dict(occ=occ, kind=kind, lo=[round(min(p[r] for p in pts), 6) for r in range(3)],
               hi=[round(max(p[r] for p in pts), 6) for r in range(3)], what=what)
    if extra:
        out.update(extra)
    return out


def _overlap(o, lo, hi, axes=(0, 1, 2)):
    return all(o['lo'][a] < hi[a] - _EPS and o['hi'][a] > lo[a] + _EPS for a in axes)


def best_box(obs, env_lo, env_hi, seed, fix=None, score_axes=(0, 1, 2)):
    """The largest empty box containing `seed` (score = product of the extents on score_axes). fix: {axis: (lo, hi)}
    with either bound None to leave it free. -> dict(lo, hi, size) or None when the seed is inside a body."""
    fix = fix or {}
    if any(all(o['lo'][a] < seed[a] < o['hi'][a] for a in range(3)) for o in obs):
        return None
    cands = []
    for a in range(3):
        flo, fhi = fix.get(a, (None, None))
        los = [flo] if flo is not None else sorted({env_lo[a]} | {o['hi'][a] for o in obs
                                                                  if env_lo[a] <= o['hi'][a] <= seed[a]})
        his = [fhi] if fhi is not None else sorted({env_hi[a]} | {o['lo'][a] for o in obs
                                                                  if seed[a] <= o['lo'][a] <= env_hi[a]})
        cands.append([(l, h) for l in los for h in his if h > l + _EPS])
    best = None
    for zl, zh in cands[2]:
        oz = [o for o in obs if o['lo'][2] < zh - _EPS and o['hi'][2] > zl + _EPS]
        for yl, yh in cands[1]:
            oy = [o for o in oz if o['lo'][1] < yh - _EPS and o['hi'][1] > yl + _EPS]
            for xl, xh in cands[0]:
                if any(o['lo'][0] < xh - _EPS and o['hi'][0] > xl + _EPS for o in oy):
                    continue
                size = [xh - xl, yh - yl, zh - zl]
                sc = 1.0
                for a in score_axes:
                    sc *= size[a]
                if best is None or sc > best[0] + 1e-9:
                    best = (sc, [xl, yl, zl], [xh, yh, zh])
    if best is None:
        return None
    lo, hi = best[1], best[2]
    return dict(lo=[round(v, 6) for v in lo], hi=[round(v, 6) for v in hi],
                size=[round(hi[a] - lo[a], 6) for a in range(3)])


def bounded_by(obs, box):
    """{'-x': [occ...], '+x': ..., '-y', '+y', '-z', '+z'}: the bodies whose face is that face of the box and that
    overlap it across the face; 'envelope' when none."""
    out = {}
    for a, ax in enumerate('xyz'):
        others = [k for k in range(3) if k != a]
        for side, face, other in (('-', box['lo'][a], 'hi'), ('+', box['hi'][a], 'lo')):
            hit = sorted(o['occ'] for o in obs if abs(o[other][a] - face) < 1e-4 and _overlap(o, box['lo'], box['hi'],
                                                                                              others))
            out[side + ax] = hit or ['envelope']
    return out


def _litres(size):
    return round(size[0] * size[1] * size[2] / 1e6, 4)


def _described(obs, box, words):
    if box is None:
        return None
    return dict(box, volume_l=_litres(box['size']), bounded_by=bounded_by(obs, box), note=words)


def _space(obs, env_lo, env_hi, seed, z_range, front_depth):
    """opening / clear box / enclosed box / floor well / ceiling recess of one space (module comment above)."""
    W = env_hi[0]
    zl, zh = z_range
    sub = [o for o in obs if o['lo'][2] < zh + _EPS and o['hi'][2] > zl - _EPS]
    lo_e, hi_e = [env_lo[0], env_lo[1], zl], [env_hi[0], env_hi[1], zh]
    op = best_box(sub, lo_e, hi_e, [seed[0], front_depth / 2.0, seed[2]], fix={1: (env_lo[1], front_depth)},
                  score_axes=(0, 2))
    clear = best_box(sub, lo_e, hi_e, seed, fix={1: (env_lo[1], None)})
    encl = best_box(sub, lo_e, hi_e, seed)
    out = dict(
        opening=None if op is None else dict(width_mm=op['size'][0], height_mm=op['size'][2], x_mm=[op['lo'][0],
                                             op['hi'][0]], z_mm=[op['lo'][2], op['hi'][2]],
                                             depth_mm=front_depth, bounded_by=bounded_by(sub, op),
                                             note='the clear rectangle through the front frame depth (y 0 .. %g)'
                                                  % front_depth),
        clear_box=_described(sub, clear, 'largest empty box open to the front (an item slides straight in); '
                                         'packing uses this box'),
        enclosed_box=_described(sub, encl, 'largest empty box around the centre, open to the front or not '
                                           '(information: it may sit behind a narrower opening)'))
    if clear is not None:
        well = best_box(sub, lo_e, hi_e, [seed[0], seed[1], clear['lo'][2] - 0.5], fix={2: (None, clear['lo'][2])})
        rec = best_box(sub, lo_e, hi_e, [seed[0], seed[1], clear['hi'][2] + 0.5], fix={2: (clear['hi'][2], None)})
        out['floor_well'] = _described(sub, well, 'the empty box below the clear box floor (a well inside a lip); not '
                                                  'used by packing') if well else None
        out['ceiling_recess'] = _described(sub, rec, 'the empty box above the clear box; not used by packing') \
            if rec else None
        out['volume_l'] = dict(clear_box=_litres(clear['size']),
                               floor_well=_litres(well['size']) if well else 0.0,
                               ceiling_recess=_litres(rec['size']) if rec else 0.0)
        out['volume_l']['total'] = round(sum(out['volume_l'].values()), 4)
    _ = W
    return out


def _front_depth(b):
    return max([o['hi'][1] for o in b.bodies if o['kind'] in ('post', 'rail-x') and o['lo'][1] <= _EPS] or [b.P])


def cubby_interior(b, W, D, H):
    out = _space(b.bodies, [0.0, 0.0, 0.0], [W, D, H], [W / 2.0, D / 2.0, H / 2.0], (0.0, H), _front_depth(b))
    out['method'] = ('searched among the boxes of every generated body (beams, panels, brackets, cubes): '
                     'furniture_units.best_box; the front (y = 0) is open')
    return out


def shelf_interior(b, W, D, H, lay):
    """One space per pair of consecutive levels: from the lower level's tile tops to the upper level's rail
    bottoms (the bodies in between bound it)."""
    P = b.P
    zs = lay['levels_z']
    spaces = []
    fd = _front_depth(b)
    for li in range(len(zs) - 1):
        tops = [o['hi'][2] for o in b.bodies if o['kind'] == 'panel' and o['occ'].startswith('tile-%d-' % li)]
        z0 = max(tops) if tops else zs[li] + P
        z1 = zs[li + 1]
        sp = _space(b.bodies, [0.0, 0.0, 0.0], [W, D, H], [W / 2.0, D / 2.0, (z0 + z1) / 2.0], (zs[li], z1 + P), fd)
        sp.update(space=li, between_levels=[li, li + 1])
        spaces.append(sp)
    return dict(spaces=spaces, method='per shelf space, searched among the generated bodies as for the cubby; '
                                      'the front and sides are open (the envelope bounds them)')


def panel_supports(b, occ):
    """How a panel is held, read from the generated geometry and its joints: the bodies it bears on (touching from
    below) or is captured by (its edge inside the member's box: a slot capture), per panel edge, the clear span
    between opposite supports, the bearing / engagement length, and the panel's joints."""
    p = next((o for o in b.bodies if o['occ'] == occ), None)
    if p is None:
        return dict(ok=False, error='no body %s' % occ)
    sups = []
    for o in b.bodies:
        if o is p or o['kind'] in ('panel', 'rib'):
            continue
        plan = _overlap(o, p['lo'], p['hi'], (0, 1))
        if not plan:
            continue
        inside = o['lo'][2] < p['lo'][2] + _EPS and o['hi'][2] > p['hi'][2] - _EPS
        below = abs(o['hi'][2] - p['lo'][2]) < 1e-4
        if not (inside or below):
            continue
        olo = [max(o['lo'][a], p['lo'][a]) for a in range(2)]
        ohi = [min(o['hi'][a], p['hi'][a]) for a in range(2)]
        edges = []
        # a support holds the edges ACROSS its long direction only: a member running along x under the panel holds
        # a -y / +y edge, never an x edge (a rail perpendicular to the edge that merely runs out past the panel's +x
        # side is not an x-edge support: that misreading gave the shelf tiles a 0 mm x span, fixed 2026-11-29)
        ext = [ohi[0] - olo[0], ohi[1] - olo[1]]
        long_ax = 0 if ext[0] > ext[1] + 1e-6 else (1 if ext[1] > ext[0] + 1e-6 else None)
        for a, ax in ((0, 'x'), (1, 'y')):
            if long_ax == a:
                continue
            if olo[a] <= p['lo'][a] + 1e-4 and ohi[a] < p['hi'][a] - 1e-4:
                edges.append('-' + ax)
            if ohi[a] >= p['hi'][a] - 1e-4 and olo[a] > p['lo'][a] + 1e-4:
                edges.append('+' + ax)
        mb = b.members.get(o['occ'])
        ent = dict(body=o['occ'], kind='slot-capture' if inside else 'resting', edges=edges,
                   overlap_mm=dict(x=[round(olo[0], 6), round(ohi[0], 6)], y=[round(olo[1], 6), round(ohi[1], 6)]))
        if inside and mb is not None:
            sysd = b.system_of(mb)
            if sysd:
                ent['slot'] = dict((k, sysd[k]) for k in ('name', 'slot_opening_mm', 'slot_lip_mm', 'slot_depth_mm',
                                                          'slot_undercut_mm'))
        if mb is not None:
            ent['member'] = dict(profile=mb.profile, length_mm=mb.length, role=mb.role, material=b.beam_material)
        sups.append(ent)
    by_edge = {e: [s for s in sups if e in s['edges']] for e in ('-x', '+x', '-y', '+y')}
    sides = [e for e, v in by_edge.items() if v]
    out = dict(ok=True, panel=occ, size_mm=p.get('size'), material=p.get('material'), lo=p['lo'], hi=p['hi'],
               supports=sups, supported_edges=sorted(sides))
    if p.get('ribs'):
        out['ribs'] = dict(p['ribs'])
    spans = {}
    for a, ax in ((0, 'x'), (1, 'y')):
        lo_s, hi_s = by_edge['-' + ax], by_edge['+' + ax]
        if lo_s and hi_s:
            inner_lo = max(s['overlap_mm'][ax][1] for s in lo_s)
            inner_hi = min(s['overlap_mm'][ax][0] for s in hi_s)
            bear = min([s['overlap_mm'][ax][1] - s['overlap_mm'][ax][0] for s in lo_s + hi_s])
            spans[ax] = dict(clear_span_mm=round(inner_hi - inner_lo, 6), bearing_mm=round(bear, 6),
                             strip_width_mm=round(p['hi'][1 - a] - p['lo'][1 - a], 6),
                             support_faces_mm=[round(inner_lo, 6), round(inner_hi, 6)])
    for a, ax in ((0, 'x'), (1, 'y')):
        if ax in spans:
            inner_lo, inner_hi = spans[ax]['support_faces_mm']
            # interior line supports (a support joist): resting, touching no edge, across the whole clear width
            # of the other direction (or the whole panel when that direction has no supports)
            o_ax = 'yx'[a]
            need = (spans[o_ax]['support_faces_mm'][1] - spans[o_ax]['support_faces_mm'][0]) if o_ax in spans \
                else (p['hi'][1 - a] - p['lo'][1 - a])
            inner = sorted((s for s in sups if not s['edges'] and s['kind'] == 'resting'
                            and inner_lo - 1e-6 <= s['overlap_mm'][ax][0] and s['overlap_mm'][ax][1] <= inner_hi + 1e-6
                            and s['overlap_mm'][o_ax][1] - s['overlap_mm'][o_ax][0] >= 0.999 * need),
                           key=lambda s: s['overlap_mm'][ax][0])
            if inner:
                cuts = [inner_lo] + [v for s in inner for v in s['overlap_mm'][ax]] + [inner_hi]
                subs = [round(cuts[2 * i + 1] - cuts[2 * i], 6) for i in range(len(inner) + 1)]
                spans[ax].update(full_clear_span_mm=spans[ax]['clear_span_mm'], clear_span_mm=max(subs),
                                 sub_spans_mm=subs,
                                 interior_supports=[dict(body=s['body'], at_mm=s['overlap_mm'][ax],
                                                         member=s.get('member')) for s in inner],
                                 rule='continuous over %d interior support(s): the governing clear span is the '
                                      'largest of %s' % (len(inner), subs))
    out['spans'] = spans
    if set(spans) == {'x', 'y'}:
        out['mode'] = 'four-edge'
    elif spans:
        ax = next(iter(spans))
        out['mode'] = 'one-way along %s' % ax
    else:
        out['mode'] = 'unsupported'
    # the room under the panel between its supports (for ribs or an added joist): the highest body below it there
    if spans:
        ax = 'y' if 'y' in spans else 'x'
        a = 0 if ax == 'x' else 1
        reg_lo, reg_hi = list(p['lo']), list(p['hi'])
        for ax_, a_ in (('x', 0), ('y', 1)):           # between the supports on each supported direction
            if ax_ in spans:
                reg_lo[a_], reg_hi[a_] = spans[ax_]['support_faces_mm']
        below = [o['hi'][2] for o in b.bodies if o is not p and o['hi'][2] <= p['lo'][2] + 1e-4
                 and o.get('part_of') != occ and _overlap(o, reg_lo, reg_hi, (0, 1))]
        out['room_below_mm'] = round(p['lo'][2] - (max(below) if below else 0.0), 6)
        out['room_below_basis'] = ('down to the highest body under the clear span' if below else
                                   'down to the floor plane z = 0 (no body under the clear span)')
    out['joints'] = [dict(joint=j['name'], kind=j['kind'], member=j['b'], valid=j['valid'],
                          fasteners=len(j.get('fasteners') or ()), capture='capture' in j)
                     for j in b.pa.joints if j['a'] == occ]
    return out


def regenerate(manager, assembly):
    """The generator result (with its layout) of an existing generated assembly, from its stored parameters: the
    name is a hash of the parameters, so the same name comes back and nothing is written (write_rows leaves an
    existing assembly exactly as it is). -> result dict, or dict(ok=False, error)."""
    import importlib
    from mech.custom.parametric_assembly import GENERATORS
    row = next((a for a in _all(manager, 'MechAssembly') if _g(a, 'name') == assembly), None)
    if row is None:
        return dict(ok=False, error='no MechAssembly named %r' % assembly)
    gen = _g(row, 'generator', '') or ''
    if gen not in ('cubby', 'shelf-unit'):
        return dict(ok=False, error='assembly %s was not made by the cubby or shelf-unit generator (generator %r): '
                                    'no generated geometry to read' % (assembly, gen))
    params = _jl(row, 'parameters_json', {})
    params = {k: v for k, v in params.items() if k not in ('generator', 'generator_version')}
    if gen == 'cubby' and 'floor_thickness_mm' not in params:     # stored before the parameter: floor = panel
        params['floor_thickness_mm'] = params.get('panel_thickness_mm', 4.0)
    if gen == 'shelf-unit' and 'mid_joist_plate' not in params:   # stored without the key: 'separate' (legacy)
        params['mid_joist_plate'] = 'separate'
    mod, fn = GENERATORS[gen].split(':')
    res = getattr(importlib.import_module(mod), fn)(manager, **params)
    if res.get('ok') and res.get('assembly') != assembly and gen == 'shelf-unit' and 'joist_profile' in params:
        # shelf_unit hashes its name before it resolves joist_profile 'auto' (and stores the resolved value): retry
        # with 'auto', which resolves to the same profile
        res = getattr(importlib.import_module(mod), fn)(manager, **dict(params, joist_profile='auto'))
    if not res.get('ok') or res.get('assembly') != assembly:
        return dict(ok=False, error='regenerating %s from its stored parameters gave %s (%s)' % (
            assembly, res.get('assembly'), res.get('error', 'a different parameter hash')))
    return res
