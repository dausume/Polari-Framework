"""
@module mech.custom.beam_splice

agg-1 (EMBEDDED_PLAN_SET_REVIEW_R1 §4, PART_AGGREGATION_PLAN §2 "Beams (end-to-end splices)"): the two beam splices
as parametric parts with stated geometry, and their joint models, so a spliced beam's stiffness and strength come
from the joint and not from the stand-in knob (beam_strategy_study: k = E I / 30 mm, kept and labelled).

UNITS: N, mm, MPa, N mm. A beam's section is taken with one face UP (the face whose outward normal is +y in bending;
'N' = the profile tree's N face, 'E' = its E face: the beam turned a quarter on its axis); y from the bottom fibre.
Sagging moment is positive: the bottom face is in tension, the top face in compression. Every material value is read
from the core (beam_strategy_study.read_material, with its basis); a missing one is named and its check is
`not-evaluated`. Geometry choices are KNOBS (SPLICE_KNOBS), each stated with why.

THE CORE STUD ("two-way screw", Dustin 2026-11-28). A short length of threaded rod (DIN 976-1 kind, drawn as a round
rod of the NOMINAL diameter, so its mass is an over-estimate) screwed half into the tapped core bore at the end of
each piece, so the two butted pieces are pulled together.
  Size     the profile system's end tap (MechExtrusionSystem.end_tap: M8 in the 6.8 mm core bore of every 30 mm
           system, M5 in the 4.2 mm bore of the 20 mm ones). The beam strategy study's tension ROD (S3) passes THROUGH
           the bore with clearance, so there M6 is the largest that fits 6.8 mm; a stud screwed INTO the tapped bore
           is the bore's own thread size.
  Length   2 L_e, L_e = stud_engagement_per_d x d (knob 1.5: printed threads need more engagement than steel; no
           pull-out data is held), rounded up to a whole mm.
  BENDING  The stud sits on the bore centre, which for a one-cell section is the centroid, i.e. ON THE NEUTRAL AXIS.
           As part of the section it adds only its own E_s pi d^4 / 64 (and only where it is: the 2 L_e it spans),
           so it does NOT make the beam stiffer. What it does: it holds the butt joint closed. Under a sagging moment
           the joint opens at the bottom and the two pieces bear on each other at the top edge (the compression
           contact); the stud, z = y_top - y_stud below that edge, is then the tension tie of a couple:
               T = M / z                              stud tension (no preload; a preload only delays opening)
               k_ax = E_s A_s / L_e                    the stud stretched between the centres of its two engaged
                                                       thread lengths (L_e / 2 + L_e / 2)
               k_theta = k_ax z^2                      the joint's rotational stiffness (rotation about the contact)
           A_s = ISO 898-1 tensile stress area (fastening.tensile_stress_area). This k_theta is an UPPER BOUND: the
           printed thread's own axial compliance (shear of the plastic flanks) and the crushing of the contact edge
           are in series with it and no value for either is held (both named). With a preload P_0 the joint stays
           closed (as stiff as the beam) until M = P_0 I / (A c_b) (the post-tensioning law); no tightening tool or
           thread friction for a printed thread is stated, so P_0 = 0 here.
  ALIGNMENT and SHEAR: the stud is a dowel across the joint (shear capacity shear_to_proof x S_p x A_s, knob 0.6).
  Strength checks: stud tension T / A_s against the class proof stress (fastener_classes); thread pull-out in the
           printed bore (fastening.thread_strip_area x the printed shear strength: not held -> not-evaluated); the
           compression contact (no contact-zone model: not-evaluated); stud shear.

THE SPLICE PLATE. A plate (printed lying flat, or a bought metal strip) on a SLOTTED face across the joint, held each
side by n screws into T-nuts in that face's slot (the slot runs along the beam, so the nuts slide in from the piece
ends before the pieces are joined). On a flat-printable (sloped-lip) slot the nut is the recipe tslot-nut-sloped
(custom/flat_slot, with its captive ISO 4035 steel nut); on the standard printed slot NO T-nut row fits (frame_brackets
tnut_fit names why for each catalogue row), so a plate cannot be fastened there and the splice is REFUSED with that
reason (a different slot, a new nut design or a core stud would be needed).
  Geometry width b = P - 2 x corner radius (the flat of the face, as the corner bracket); thickness t (knob); holes
           ISO 273 medium clearance on the slot centreline; first screw e1 from the joint (knob, keeps each nut off the
           butt), pitch s between screws (knob, >= the nut length), end distance e2 (knob); length
           L_p = 2 (e1 + (n - 1) s + e2).
  plate_faces = 'tension' (default): one plate on the tension (bottom) face; the compression side bears by end
           contact at the top edge. The moment is a couple of the plate force and the contact force:
               d = depth + t / 2                        plate centroid to the compression contact face
               F = M / d                                plate force
           plate_faces = 'both': plates on the bottom and the top face, the butt ends NOT counted in bearing:
               d = depth + t                            plate centroid to plate centroid
               F = M / d                                force in each plate (tension bottom, compression top)
           Screw shear per fastener (one side of the joint): V_s = F / n (the group shares the plate force equally:
           assumed, as for a short group of equal screws).
  Stiffness: the plate path is the plate's own stretch between the two screw-group centroids plus the slip of the
           two screw groups in series:
               L_c = 2 (e1 + (n - 1) s / 2)             screw-group centroid to screw-group centroid
               1 / k_ax = L_c / (E_p A_p) + 2 / (n K)   A_p = b t (gross), K = slip modulus per screw (N/mm)
               k_theta = k_ax d^2   ('tension')         k_theta = k_ax d^2 / 2   ('both': each plate moves theta d / 2)
           NO SLIP MODULUS IS HELD for a screw + T-nut in printed plastic (nor for a metal strip on a print), so the
           slip term is a named gap: without a stated K the result is the NO-SLIP UPPER BOUND (plate stretch only),
           graded provisional at best, and the "with slip" value is not-evaluated. A friction grip (preload x mu >=
           V_s) would justify no slip, but neither a tightening tool nor a plate-on-print friction row is stated.
  Strength checks: plate tension F / ((b - d_hole) t) against the plate material (printed-XY tensile strength, or a
           metal's yield); screw shear V_s against shear_to_proof x S_p x A_s (the screw's class: ISO 7380-1 has no
           class list in fastener_classes, so a stated screw_class knob is needed, else not-evaluated); bearing of the
           screw on the printed slot lips and the plate hole (no bearing strength held), and the nut shoulders on the
           lips (printed shear strength not held): not-evaluated.

INFINITELY STIFF SPLICE. k_theta = inf adds M m / k = 0 in the unit-load sum, so the spliced beam returns the
monolithic beam exactly (beam_mechanics.deflection). A k_theta of 0 (a pinned joint) in a simply supported span is a
mechanism (refused, never a number).

PLACEMENT RULE (the default whenever a splice kind is given; ruling 2026-11-28: "splices kept out of the middle fifth
of a span"):
  1. no splice strictly inside the middle fifth of the span, (0.4 L, 0.6 L) (its edges are allowed: the moment there
     is 96 % of the largest under a uniform load, 80 % under a central load). A splice placed there is REFUSED unless
     an explicit override reason is given, and the override is recorded on the result (and on the splice interface).
  2. stagger between parallel members that carry one load together (the rails of one shelf level under one set of
     tiles; a beam and its strongback): each later member keeps its splices at least stagger_mm (knob 60 mm, one
     fastener spacing of the strongback study) from the splices of the member before it, as forbidden zones for
     beam_split.split_positions. When no placement satisfies the stagger, the stagger is dropped for that member and
     the result says so (the middle-fifth rule is never dropped silently).

FEM COMPARISON. materialsScience.engines.fem_engine.solve_elasticity_2d meshes ONE RECTANGLE (optionally with one
circular hole) of ONE material. A plated butt splice needs a cut through the beam depth (the butt), a second body (the
plate) below it, and a connection between them only at the screw positions: a non-rectangular, multi-body domain. It
cannot be expressed, so no FEM comparison of a plated splice is run (fem_comparison() says so, live, with what the
engine would need). The monolithic case (k = inf) is the existing mech-beam-fem-cross-check.

AnalysisCall entry point (seeded in mech_splice_seed as `mech-beam-splice`):
  splice_check(manager, kind, profile, material, condition, span_mm, load_kg | load_n, load_kind='udl',
               joints_json='[]', up_face='N', knobs_json='{}', allow_middle_fifth='')
"""
from mech.custom import fastener_choice as _fc
import collections
import json
import math

from mech.custom import beam_mechanics as bm

PROV = 'agg-1'
SPLICE_KINDS = ('core-stud', 'splice-plate')
OPPOSITE = {'N': 'S', 'S': 'N', 'E': 'W', 'W': 'E'}

#: (default, unit, why). Every one is reported as a knob on the result that uses it.
SPLICE_KNOBS = collections.OrderedDict([
    ('stud_engagement_per_d', (1.5, '-', 'core stud: thread engagement per side = 1.5 d into the printed tapped bore '
                                         '(the corner cubes use 1.0 d into a beam end tap; a printed thread is weaker '
                                         'than steel; no pull-out value is held)')),
    ('stud_class', ('8.8', '', 'core stud property class (ISO 898-1 via fastener_classes): DIN 976-1 threaded rod is '
                               'sold as 4.8 or 8.8; state what is bought')),
    ('stud_material', ('carbon-steel', '', 'core stud material in the core model (modulus, density)')),
    ('plate_material', ('pla', '', 'splice plate material: pla printed lying flat (printed-XY along the plate), or a '
                                   'bought strip (aluminium-6063 / carbon-steel)')),
    ('plate_condition', ('printed-XY', '', 'splice plate material condition (printed-XY: printed flat, stress along '
                                           'the roads; T6 for 6063; empty for steel)')),
    ('plate_t_mm', (6.0, 'mm', 'splice plate thickness (printed: 6 mm; a bought strip would be 3 mm)')),
    ('plate_faces', ('tension', '', "'tension' (one plate on the tension face, compression by end contact) or 'both'")),
    ('screws_per_side', (2, '', 'screws on each side of the joint (two: the group then also resists turning)')),
    ('screw_pitch_mm', (20.0, 'mm', 'pitch between screws of one side (>= the sloped nut length 11.5 mm + 8.5 mm)')),
    ('first_screw_mm', (10.0, 'mm', 'joint to the first screw (nut half-length 5.75 mm + 4.25 mm: the nut stays in '
                                    'its own piece)')),
    ('plate_end_mm', (8.0, 'mm', 'last screw to the plate end (about 1.5 x the 5.5 mm hole)')),
    ('screw_class', ('', '', "the plate screws' property class ('' = not stated: ISO 7380-1 has no class list in "
                             "fastener_classes, so screw shear is not-evaluated)")),
    ('slip_modulus_n_per_mm', (None, 'N/mm', 'slip modulus K per screw (screw + T-nut in a printed slot): NOT HELD; '
                                             'None = only the no-slip upper bound is evaluated')),
    ('shear_to_proof', (0.6, '-', 'shear capacity of a steel screw or stud = 0.6 x S_p x A_s (the EN 1993-1-8 Table '
                                  '3.4 factor for class 8.8 applied to the proof stress instead of f_ub: lower)')),
    ('stagger_mm', (60.0, 'mm', 'placement rule 2: splices of parallel members at least this far apart (one '
                                'fastener spacing)')),
])


def knobs(given=None):
    given = dict(given or {})
    bad = sorted(set(given) - set(SPLICE_KNOBS))
    if bad:
        raise ValueError('unknown splice knobs %s (known: %s)' % (bad, ', '.join(SPLICE_KNOBS)))
    return {k: (given[k] if k in given else v[0]) for k, v in SPLICE_KNOBS.items()}


def _f(x, nd=6):
    if x is None:
        return None
    x = float(x)
    return None if (math.isinf(x) or math.isnan(x)) else round(x, nd)


# ---- pure joint models (every input an argument) -------------------------------------------------------------------

def core_stud_stiffness(E_s, A_s, L_e, z):
    """k_ax = E_s A_s / L_e (N/mm); k_theta = k_ax z^2 (N mm / rad): rotation about the compression contact edge."""
    k_ax = E_s * A_s / L_e
    return dict(k_ax=k_ax, k_theta=k_ax * z * z,
                formula='k_ax = E_s A_s / L_e = %g x %g / %g; k_theta = k_ax z^2, z = %g mm' % (E_s, A_s, L_e, z))


def plate_lever_arm(depth, t, faces):
    """d: plate centroid to the compression contact face ('tension') or to the other plate's centroid ('both')."""
    return depth + t / 2.0 if faces == 'tension' else depth + t


def plate_force(M, d):
    return M / d


def screw_shear(F, n):
    return F / float(n)


def plate_axial_stiffness(E_p, A_p, L_c, K=None, n=2):
    """1 / k = L_c / (E_p A_p) + 2 / (n K); K None -> the no-slip upper bound (plate stretch only), slip missing."""
    k_plate = E_p * A_p / L_c
    if K is None:
        return dict(k_ax=k_plate, k_plate=k_plate, k_slip=None, bound='no-slip upper bound (slip modulus not held)')
    k_slip = n * K / 2.0
    return dict(k_ax=1.0 / (1.0 / k_plate + 1.0 / k_slip), k_plate=k_plate, k_slip=k_slip, bound='with slip')


def plate_rotational_stiffness(k_ax, d, faces):
    return k_ax * d * d if faces == 'tension' else k_ax * d * d / 2.0


def spliced_deflection(L, load, EI, joints):
    """joints: [(x, k_theta)] (k_theta inf = rigid). -> beam_mechanics.deflection result."""
    springs = [(x, k) for x, k in joints if not (k is not None and math.isinf(k))]
    return bm.deflection(L, load, EI, springs=springs)


def middle_fifth_zone(L):
    return [0.4 * L, 0.6 * L]


def stagger_zones(neighbour_joints, stagger):
    return [[x - stagger, x + stagger] for x in neighbour_joints]


# ---- the section and the slots of one profile ------------------------------------------------------------------

_SEC = {}


def section(manager, profile, up='N', step=0.05):
    """(shape with y from the bottom fibre, info) for the beam bent with face `up` on top. None + why when the row
    cannot be evaluated. up 'N' / 'S': bending about the tree's x axis (I = ixx); 'E' / 'W': about its y axis
    (I = iyy). The existing integrator (extrusion_lattice.section_properties) at step / 2."""
    from mech.custom.families import extrusion_lattice as el
    from mech.custom.library_rows import _all, _g
    row = next((r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == profile), None)
    if row is None:
        return None, 'no MechExtrusionProfile named %r' % profile
    spec = json.loads(_g(row, 'spec_json') or '{}')
    key = json.dumps(dict(spec=spec, step=step), sort_keys=True)
    if key not in _SEC:
        try:
            spec_c = el.normalize(spec)
        except ValueError as e:
            return None, 'profile %s: %s' % (profile, e)
        srow = next((r for r in _all(manager, 'MechExtrusionSystem') if _g(r, 'name') == spec_c['system']), None)
        sysd = el.SYSTEMS.get(spec_c['system'], {})
        if srow is not None:
            from mech.custom.lattice_print_rules import system_values
            sysd = system_values(srow)[0]
        tree, _features, bounds = el.profile_tree(spec_c, system=sysd)
        s = el.section_properties(tree, bounds, step_mm=step / 2.0)
        _SEC[key] = (s, bounds, spec_c, sysd)
    s, bounds, spec_c, sysd = _SEC[key]
    if up in ('N', 'S'):
        I, yc, lo, hi, width = float(s['ixx_mm4']), float(s['centroid_mm'][1]), bounds[2], bounds[3], bounds[1] - bounds[0]
    else:
        I, yc, lo, hi, width = float(s['iyy_mm4']), float(s['centroid_mm'][0]), bounds[0], bounds[1], bounds[3] - bounds[2]
    shape = dict(label='profile %s, %s up' % (profile, up), A=float(s['area_mm2']), I=I, y_c=yc - lo, y_bot=0.0,
                 y_top=hi - lo, width=width, formula='extrusion_lattice.section_properties, step %g mm' % (step / 2.0))
    sides = spec_c.get('sides') or {}
    return shape, dict(profile=profile, system=spec_c['system'], sysd=sysd, sides=sides, up=up,
                       bottom=OPPOSITE[up], spec=spec_c,
                       slotted={f: any(str(kk).rsplit(',', 1)[-1] == f and 'slot' in str(v) and
                                        not str(v).startswith('covered') for kk, v in sides.items())
                                for f in ('N', 'E', 'S', 'W')})


def section_axes(manager, profile, step=0.05):
    """cft-8b: the raw section of a profile in its tree axes (the beam's part frame x, y), for a 3-D member: A, ixx
    (about x), iyy (about y), ixy, centroid (x, y), bounds; the same integrator and cache as section(). None + why."""
    from mech.custom.library_rows import _all, _g
    shape, info = section(manager, profile, 'N', step)
    if shape is None:
        return None, info
    row = next(r for r in _all(manager, 'MechExtrusionProfile') if _g(r, 'name') == profile)
    s, bounds = _SEC[json.dumps(dict(spec=json.loads(_g(row, 'spec_json') or '{}'), step=step), sort_keys=True)][:2]
    return dict(A=float(s['area_mm2']), ixx=float(s['ixx_mm4']), iyy=float(s['iyy_mm4']), ixy=float(s['ixy_mm4']),
                centroid=[float(s['centroid_mm'][0]), float(s['centroid_mm'][1])], bounds=list(map(float, bounds)),
                polar=float(s['polar_mm4']), formula=shape['formula']), info


def _system_row(manager, name):
    from mech.custom.frame_brackets import system_row
    return system_row(manager, name)


def sloped_nut_variant(manager, sysd):
    """The tslot-nut-sloped recipe variant for a sloped-lip 30 mm system (the default recipe, M5), made through
    mech-part-from-source (pla); None for any other system (the 20 mm nut recipe is not chosen here)."""
    from mech.custom.parametric_parts import SCHEMA, SLOPED_NUT_DEFAULT, SLOPED_NUT_DIMS
    from mech.custom.part_source import part_from_source
    if not sysd or not float(sysd.get('slot_lip_underside_deg') or 0) > 0:
        return None
    p = dict(zip(SLOPED_NUT_DIMS, SLOPED_NUT_DEFAULT))
    if abs(p['slot_opening_mm'] - sysd['slot_opening_mm']) > 1e-9 or abs(p['slot_depth_mm'] - sysd['slot_depth_mm']) > 1e-9:
        return None
    rec = dict(schema=SCHEMA, family='tslot-nut-sloped', units='mm', parameters=p, features=[])
    out = part_from_source(manager, source='parametric:tslot-nut-sloped', recipe=json.dumps(rec), material='pla')
    return out.get('variant') if out.get('ok') else None


def nut_for_face(manager, system_name):
    """(fit dict or None, problems): the first T-nut that fits the system's slot (frame_brackets.tnut_fit), making
    the sloped recipe nut first when the slot is sloped."""
    from mech.custom import frame_brackets as fb
    sysd = _system_row(manager, system_name)
    if sysd is None:
        return None, ['no MechExtrusionSystem row %r' % system_name], None
    sloped_nut_variant(manager, sysd)
    cands = fb.tnut_candidates(manager, sysd)
    ok = [c for c in cands if c['ok']]
    if ok:
        return ok[0], [], sysd
    probs = ['%s: %s' % (c['variant'], '; '.join(c['problems'])) for c in cands] or \
        ['there is no T-nut row for a %g mm opening' % sysd['slot_opening_mm']]
    return None, probs, sysd


# ---- the splice definition --------------------------------------------------------------------------------------

def _thread(end_tap):
    """'M8' -> (d, coarse pitch) from fastening's ISO 261 table when present, else the ISO coarse pitch list here."""
    d = float(str(end_tap).lstrip('M').split()[0])
    coarse = {3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25, 10: 1.5, 12: 1.75}
    return d, coarse.get(int(d)) if d == int(d) else None


def define(manager, led, kind, profile, material, condition, up='N', given=None):
    """The splice definition for one profile (geometry, parts per joint, k_theta, the material values with their
    basis in `led`, a beam_strategy_study.Ledger). -> dict(ok, ...) or dict(ok=False, refused, why)."""
    from mech.custom import fastening as fx
    from mech.custom.beam_strategy_study import read_material
    from mech.custom.fastener_classes import class_limit
    from mech.custom.frame_brackets import _iso273_medium, screw_head
    if kind not in SPLICE_KINDS:
        return dict(ok=False, refused=True, why='splice kind %r is not one of %s' % (kind, ', '.join(SPLICE_KINDS)))
    try:
        k = knobs(given)
    except ValueError as e:
        return dict(ok=False, refused=True, why=str(e))
    shape, info = section(manager, profile, up)
    if shape is None:
        return dict(ok=False, refused=True, why=info)
    sysd = _system_row(manager, info['system']) or info['sysd']
    depth = shape['y_top'] - shape['y_bot']
    base = dict(ok=True, kind=kind, profile=profile, system=info['system'], up=up, material=material,
                condition=condition, depth_mm=_f(depth, 4), section=dict(A=_f(shape['A'], 3), I=_f(shape['I'], 1),
                                                                          y_c=_f(shape['y_c'], 4)), knobs=k)
    if kind == 'core-stud':
        for kk in ('stud_engagement_per_d', 'stud_class', 'stud_material', 'shear_to_proof'):
            led.knob('splice.' + kk, k[kk], SPLICE_KNOBS[kk][1], SPLICE_KNOBS[kk][2])
        tap = sysd.get('end_tap') or ''
        cores = (info['spec'].get('cores') or {})
        if not tap or not any(v == 'tapped-bore' for v in cores.values()):
            return dict(base, ok=False, refused=True, why='profile %s has no tapped core bore (end_tap %r, cores %s): '
                                                          'a core stud has nothing to screw into' % (profile, tap, cores))
        d, pitch = _thread(tap)
        if pitch is None:
            return dict(base, ok=False, refused=True, why='no ISO coarse pitch held here for %s' % tap)
        A_s = fx.tensile_stress_area(d / 1e3, pitch / 1e3)['value'] * 1e6
        L_e = math.ceil(k['stud_engagement_per_d'] * d - 1e-9)
        E_s = read_material(manager, led, 'stud', k['stud_material'], 'youngsModulus')
        rho_s = read_material(manager, led, 'stud', k['stud_material'], 'density', required=False)
        lim = class_limit(k['stud_class'], d)
        Sp = (lim.get('limit_pa') / 1e6) if isinstance(lim, dict) and lim.get('limit_pa') else None
        if Sp is None:
            led.gap('stud proof stress (class %s, d %g)' % (k['stud_class'], d), 'fastener_classes holds no limit for '
                    'class %s' % k['stud_class'], required=False)
        y_stud = depth / 2.0                    # one-cell section: the bore is on the centreline (the centroid)
        z = shape['y_top'] - y_stud
        stf = core_stud_stiffness(E_s, A_s, L_e, z) if E_s else None
        I_stud = math.pi * d ** 4 / 64.0
        led.gap('printed thread axial stiffness (%s, %s)' % (material, condition or 'unconditioned'),
                'no value for the axial compliance of a steel stud in a printed tapped thread: k_theta is the '
                'steel-only UPPER bound', required=False)
        rec = dict(schema='polari.compact-part.v1', family='solid-round-rod', units='mm',
                   parameters=dict(diameter_mm=d, length_mm=2.0 * L_e), features=[])
        return dict(base, thread=tap, d_mm=d, pitch_mm=pitch, A_s_mm2=_f(A_s, 4), L_e_mm=L_e, stud_length_mm=2 * L_e,
                    z_mm=_f(z, 4), y_stud_mm=_f(y_stud, 4), E_s=E_s, rho_s=rho_s, S_p=Sp,
                    k_ax=_f(stf and stf['k_ax'], 3), k_theta=stf and stf['k_theta'], k_theta_bound='upper (steel stud '
                    'only; printed thread compliance and contact crushing not held)',
                    stud_EI_share=dict(EI_stud=_f(E_s * I_stud, 1) if E_s else None,
                                       words='the stud on the neutral axis adds only E_s pi d^4 / 64 = %.3g N mm^2 '
                                             'over its %g mm length: it does not stiffen the beam in bending' % (
                                                 (E_s or 0) * I_stud, 2 * L_e)),
                    parts=[dict(role='stud', count=1, source='parametric:solid-round-rod', recipe=rec,
                                material=k['stud_material'], label='%s threaded rod x %g mm (DIN 976-1 kind, class %s; '
                                'drawn as a %g mm round rod)' % (tap, 2 * L_e, k['stud_class'], d), bought=True)],
                    retention='fastener', formula=stf and stf['formula'],
                    explanation='core stud %s x %g mm screwed %g mm into each piece\'s tapped core bore; on the '
                                'neutral axis, so it adds no bending stiffness to the section; under sagging the '
                                'joint opens at the bottom and the stud (z = %.2f mm below the top contact edge) is '
                                'the tension tie: k_theta = E_s A_s z^2 / L_e (upper bound)' % (tap, 2 * L_e, L_e, z))
    # ---- splice plate
    for kk in ('plate_material', 'plate_condition', 'plate_t_mm', 'plate_faces', 'screws_per_side', 'screw_pitch_mm',
               'first_screw_mm', 'plate_end_mm', 'shear_to_proof'):
        led.knob('splice.' + kk, k[kk], SPLICE_KNOBS[kk][1], SPLICE_KNOBS[kk][2])
    faces = k['plate_faces']
    if faces not in ('tension', 'both'):
        return dict(base, ok=False, refused=True, why="plate_faces must be 'tension' or 'both'")
    need = [info['bottom']] + ([up] if faces == 'both' else [])
    unslotted = [f for f in need if not info['slotted'].get(f)]
    if unslotted:
        return dict(base, ok=False, refused=True, why='profile %s bent with %s up has no open slot on face(s) %s '
                    '(sides %s): a splice plate there has nothing to screw into' % (
                        profile, up, ', '.join(unslotted), info['sides']))
    nut, probs, sysd2 = nut_for_face(manager, info['system'])
    if nut is None:
        return dict(base, ok=False, refused=True, why='no T-nut fits the %s slot, so a plate cannot be fastened on '
                                                      '%s: %s' % (info['system'], profile, '; '.join(probs)),
                    nut_problems=probs)
    sysd = sysd2
    thread = nut['thread']
    head = screw_head(manager, thread, joint_kind='beam-splice')
    t, n, s, e1, e2 = (float(k['plate_t_mm']), int(k['screws_per_side']), float(k['screw_pitch_mm']),
                       float(k['first_screw_mm']), float(k['plate_end_mm']))
    if s + 1e-9 < nut['length_mm']:
        return dict(base, ok=False, refused=True, why='screw pitch %g < T-nut length %g: the nuts do not fit end to '
                                                      'end' % (s, nut['length_mm']))
    if e1 + 1e-9 < nut['length_mm'] / 2.0:
        return dict(base, ok=False, refused=True, why='first screw %g mm from the joint < half the nut length %g: the '
                                                      'nut would cross the butt' % (e1, nut['length_mm'] / 2.0))
    lo, hi = t + nut.get('screw_min_depth_mm', sysd['slot_lip_mm'] + nut['body_mm'][1]), t + sysd['slot_depth_mm']
    Ls = next((x for x in (head or {}).get('lengths', []) if lo - 1e-9 <= x <= hi + 1e-9), None)
    if head is None or Ls is None:
        return dict(base, ok=False, refused=True, why='no ' + (head or {}).get('standard', 'screw') + ' %s length in [t + nut depth, t + slot depth] = '
                                                      '[%g, %g]' % (thread, lo, hi))
    screw_v = '%s-%sx%g' % (head['family'], thread, Ls)
    d_hole = _iso273_medium(float(thread[1:]))
    b = float(sysd['pitch_mm']) - 2.0 * float(sysd['corner_radius_mm'])
    Lp = 2.0 * (e1 + (n - 1) * s + e2)
    Lc = 2.0 * (e1 + (n - 1) * s / 2.0)
    d = plate_lever_arm(depth, t, faces)
    mat, cond = k['plate_material'], k['plate_condition']
    metal = mat not in ('pla', 'petg', 'abs', 'asa')
    E_p = read_material(manager, led, 'plate', mat, 'youngsModulus', cond)
    rho_p = read_material(manager, led, 'plate', mat, 'density', cond, required=False)
    f_p = read_material(manager, led, 'plate', mat, 'yieldStrength' if metal else 'tensileStrength', cond)
    K = k['slip_modulus_n_per_mm']
    if K is None:
        led.gap('slip modulus K (screw + T-nut, %s plate on %s)' % (mat, material),
                'no slip modulus is held for a screw and T-nut in a printed slot: only the no-slip upper bound of '
                'k_theta is evaluated', required=False)
    else:
        led.knob('splice.slip_modulus_n_per_mm', float(K), 'N/mm', 'stated slip modulus per screw (uncited)')
    A_p = b * t
    ax = plate_axial_stiffness(E_p, A_p, Lc, None if K is None else float(K), n) if E_p else None
    k_theta = plate_rotational_stiffness(ax['k_ax'], d, faces) if ax else None
    holes = []
    for side in (-1, 1):
        for i in range(n):
            y = side * (e1 + i * s)
            holes.append(dict(id='h%s%d' % ('a' if side < 0 else 'b', i + 1), kind='through-hole', x_mm=0.0,
                              y_mm=round(y, 6), diameter_mm=d_hole))
    rec = dict(schema='polari.compact-part.v1', family='drilled-plate', units='mm',
               parameters=dict(width_mm=b, height_mm=Lp, thickness_mm=t), features=holes)
    plates = 1 if faces == 'tension' else 2
    sc = k['screw_class']
    lim = class_limit(sc, float(thread[1:])) if sc else None
    Sp = (lim.get('limit_pa') / 1e6) if isinstance(lim, dict) and lim.get('limit_pa') else None
    d_sc, p_sc = _thread(thread)
    A_s = fx.tensile_stress_area(d_sc / 1e3, p_sc / 1e3)['value'] * 1e6
    parts = [dict(role='plate', count=plates, source='parametric:drilled-plate', recipe=rec, material=mat,
                  label='splice plate %g x %g x %g mm, %d hole(s) %g mm (%s%s)' % (
                      b, Lp, t, 2 * n, d_hole, mat, ', bought strip' if metal else ', printed flat'), bought=metal),
             dict(role='screw', count=plates * 2 * n, variant=screw_v, label='%s button head screw' % screw_v,
                  bought=True),
             dict(role='tnut', count=plates * 2 * n, variant=nut['variant'], label='T-nut %s' % nut['variant'],
                  bought=False, material='pla')]
    if nut['variant'].startswith('gen-tslot-nut-sloped'):
        parts.append(dict(role='captive nut', count=plates * 2 * n, variant=_fc.sized_variant(manager, 'nut', 'beam-splice', thread),
                          label='ISO 4035 %s thin nut, captive in the printed T-nut' % thread, bought=True))
    return dict(base, faces=faces, plates=plates, thread=thread, screw=screw_v, screw_length_mm=Ls, nut=nut['variant'],
                hole_mm=d_hole, width_mm=b, length_mm=Lp, t_mm=t, n=n, pitch_s_mm=s, e1_mm=e1, e2_mm=e2,
                L_c_mm=Lc, d_mm=_f(d, 4), A_p_mm2=_f(A_p, 4), A_net_mm2=_f((b - d_hole) * t, 4), E_p=E_p, rho_p=rho_p,
                f_p=f_p, metal=metal, K=K, k_ax=_f(ax and ax['k_ax'], 3), k_plate=_f(ax and ax['k_plate'], 3),
                k_theta=k_theta, k_theta_bound=(ax or {}).get('bound', 'not evaluated (plate modulus missing)'),
                screw_S_p=Sp, screw_A_s_mm2=_f(A_s, 4), parts=parts, retention='fastener',
                formula='d = %s = %.3f; L_c = 2 (e1 + (n - 1) s / 2) = %g; 1/k_ax = L_c / (E_p b t)%s; k_theta = '
                        'k_ax d^2%s' % ('depth + t/2' if faces == 'tension' else 'depth + t', d, Lc,
                                        '' if K is None else ' + 2 / (n K)', '' if faces == 'tension' else ' / 2'),
                explanation='%d splice plate(s) %g x %g x %g mm on the %s face%s, %d %s screws per side into T-nuts '
                            '%s in the slot; the moment is the couple F d with d = %.2f mm' % (
                                plates, b, Lp, t, info['bottom'], ' and the %s face' % up if faces == 'both' else '',
                                n, screw_v, nut['variant'], d))


def _chk(check, where, demand, capacity, missing='', formula='', units='MPa'):
    out = dict(check=check, where=where, units=units, formula=formula)
    if demand is None or capacity is None:
        out.update(status='not-evaluated', demand=_f(demand, 4), capacity=None, missing=missing or 'capacity')
    else:
        out.update(status='pass' if capacity >= demand else 'fail', demand=_f(demand, 4), capacity=_f(capacity, 4),
                   utilisation=_f(demand / capacity, 4) if capacity else None, missing='')
    return out


def joint_checks(defn, M, V, where, material='', condition=''):
    """The strength checks of one splice under sagging moment M (N mm) and shear V (N)."""
    out = []
    pc = '%s (%s)' % (material, condition or 'unconditioned')
    if defn['kind'] == 'core-stud':
        T = abs(M) / defn['z_mm']
        As = defn['A_s_mm2']
        out.append(dict(_chk('stud tension', where, T / As, defn['S_p'], missing='stud class proof stress',
                             formula='T = M / z = %.1f / %.3f = %.2f N; sigma = T / A_s' % (abs(M), defn['z_mm'], T)),
                        force_n=_f(T, 3)))
        out.append(_chk('stud thread pull-out in the printed bore', where, T, None,
                        missing='shearStrength of %s: thread strip force = shear strength x fastening.thread_strip_area '
                                '(%s, L_e %g mm)' % (pc, defn['thread'], defn['L_e_mm']), units='N'))
        out.append(_chk('compression contact at the top edge', where, T, None,
                        missing='a contact model: the width of the bearing zone at the top edge of the butt is not '
                                'modelled (a compressive strength of %s alone does not give the contact capacity)' % pc,
                        units='N'))
        cap = defn['shear_cap'] if 'shear_cap' in defn else (
            defn['knobs']['shear_to_proof'] * defn['S_p'] * As if defn['S_p'] else None)
        out.append(_chk('stud shear (dowel)', where, abs(V), cap, missing='stud class proof stress', units='N',
                        formula='V against %g x S_p x A_s' % defn['knobs']['shear_to_proof']))
        return out
    F = plate_force(abs(M), defn['d_mm'])
    Vs = screw_shear(F, defn['n'])
    out.append(dict(_chk('plate tension', where, F / defn['A_net_mm2'], defn['f_p'],
                         missing='%s %s strength' % (defn['knobs']['plate_material'],
                                                     'yield' if defn['metal'] else 'tensile'),
                         formula='F = M / d = %.1f / %.3f = %.3f N; sigma = F / ((b - d_h) t)' % (abs(M), defn['d_mm'], F)),
                    force_n=_f(F, 3)))
    cap = defn['knobs']['shear_to_proof'] * defn['screw_S_p'] * defn['screw_A_s_mm2'] if defn['screw_S_p'] else None
    out.append(dict(_chk('screw shear', where, Vs, cap, units='N',
                         missing="the plate screws' property class (ISO 7380-1 has no class list held; knob "
                                 "screw_class)", formula='V_s = F / n = %.3f / %d' % (F, defn['n'])),
                    per_screw_n=_f(Vs, 4)))
    out.append(_chk('screw bearing on the printed slot lips and plate hole', where, Vs, None, units='N',
                    missing='a bearing strength of %s under a screw shank (no bearing value is held; a '
                            'compressive strength is not a bearing strength)' % pc))
    out.append(_chk('T-nut shoulders on the slot lips (shear of the lips)', where, Vs, None, units='N',
                    missing='shearStrength of %s' % pc))
    out.append(_chk('no slip (friction grip: preload x mu >= V_s)', where, Vs, None, units='N',
                    missing='screw preload (no tightening tool stated) and a plate-on-%s friction row' % material))
    return out


def make_parts(manager, defn):
    """Create the splice's generated parts (stud rod / plate / sloped nut) through mech-part-from-source and return
    [{role, variant, count, label, bought, mass_g}] per joint. Catalogue parts are looked up by name."""
    from mech.custom.library_rows import _all, _g
    from mech.custom.part_source import part_from_source
    out = []
    for p in defn['parts']:
        if p.get('variant'):
            v = p['variant']
            row = next((r for r in _all(manager, 'MechPartVariant') if _g(r, 'name') == v), None)
            m = float(_g(row, 'mass_g', -1) or -1) if row is not None else -1
            out.append(dict(p, variant=v, mass_g=m if m >= 0 else None, exists=row is not None))
            continue
        made = part_from_source(manager, source=p['source'], recipe=json.dumps(p['recipe']), material=p['material'])
        if not made.get('ok'):
            out.append(dict(p, variant='', error=made.get('error'), mass_g=None, exists=False))
            continue
        out.append(dict({k: v for k, v in p.items() if k != 'recipe'}, variant=made['variant'],
                        mass_g=made['mass_g'] if made['mass_g'] >= 0 else None, exists=True))
    return out


def fem_comparison():
    """Can fem_engine express a plated splice? Checked live against the engine's signature and capability."""
    import inspect
    try:
        from materialsScience.engines import fem_engine as fe
    except ImportError as e:
        return dict(run=False, why='materialsScience.engines.fem_engine is not importable: %s' % e)
    cap = fe.elastic_capability()
    params = list(inspect.signature(fe.solve_elasticity_2d).parameters)
    return dict(run=False, engine='materialsScience.engines.fem_engine.solve_elasticity_2d', available=cap.get('available'),
                parameters=params, why=(
                    'solve_elasticity_2d meshes ONE rectangle (width x height, optionally ONE circular hole: parameters '
                    '%s) of ONE material. A plated butt splice needs a cut through the beam depth (the butt), a '
                    'second body (the plate) under it, and a connection between them only at the screw positions: a '
                    'non-rectangular, multi-body domain with ties or contact. It cannot be expressed, so no FEM run '
                    'of a plated splice is made. What the engine would need: a polygon (or union-of-rectangles) '
                    'domain and either point ties or a contact condition. The monolithic case (an infinitely stiff '
                    'splice) is the existing mech-beam-fem-cross-check.' % ', '.join(params)))


# ---- the analysis ----------------------------------------------------------------------------------------------

def splice_check(manager, kind='', profile='', material='', condition='', span_mm=0.0, load_kg=0.0, load_n=0.0,
                 load_kind='udl', joints_json='[]', up_face='N', knobs_json='{}', allow_middle_fifth='', **_):
    """mech-beam-splice: one splice definition on a simply supported beam of one profile: the joint's k_theta and
    checks at each stated joint position, the spliced deflection (with the splice, rigid, and the study's knob for
    comparison), the placement rule, and why no FEM comparison of a plated splice is run."""
    from mech.custom.beam_strategy_study import G0, Ledger, read_material
    kind, profile, material, condition = (str(x or '').strip() for x in (kind, profile, material, condition))
    up_face = str(up_face or 'N').strip() or 'N'
    try:
        given = json.loads(knobs_json) if isinstance(knobs_json, str) and knobs_json.strip() else dict(knobs_json or {})
        joints = json.loads(joints_json) if isinstance(joints_json, str) and joints_json.strip() else list(joints_json or [])
        joints = [float(x) for x in joints]
    except (ValueError, TypeError):
        return dict(ok=False, status='refused', knob='knobs_json / joints_json', error='JSON object / list expected')
    L = float(span_mm or 0)
    W = float(load_n or 0) or float(load_kg or 0) * G0
    if L <= 0 or W <= 0 or not material or not profile:
        return dict(ok=False, status='refused', knob='span_mm / load / material / profile',
                    error='state the span, the load, the material and the profile (no defaults)')
    if any(not (0 < x < L) for x in joints):
        return dict(ok=False, status='refused', knob='joints_json', error='every joint must lie inside (0, %g)' % L)
    load = dict(kind='udl', w=W / L) if load_kind == 'udl' else dict(kind='point-mid', P=W)
    led = Ledger()
    defn = define(manager, led, kind, profile, material, condition, up_face, given)
    zone = middle_fifth_zone(L)
    placement = [dict(at_mm=x, middle_fifth=bm.middle_flag(L, x), moment_fraction=_f(bm.moment(L, load, x) /
                                                                                     bm.m_max(L, load), 4))
                 for x in joints]
    inside = [p['at_mm'] for p in placement if p['middle_fifth']]
    override = str(allow_middle_fifth or '').strip()
    if inside and not override:
        return dict(ok=False, status='refused', knob='joints_json / allow_middle_fifth', placement=placement,
                    zone_mm=zone, error='splice(s) at %s mm lie inside the middle fifth of the %g mm span (%g..%g mm, '
                                        'the placement rule): refused; move them, or state allow_middle_fifth=<reason> '
                                        'to override (the override is recorded)' % (
                                            ', '.join('%g' % x for x in inside), L, zone[0], zone[1]))
    if not defn.get('ok'):
        return dict(ok=False, status='refused', knob='kind / profile', error=defn.get('why'), definition=defn)
    E = read_material(manager, led, 'beam', material, 'youngsModulus', condition)
    if E is None:
        return dict(ok=False, status='refused', knob='material', error='; '.join(led.gaps()['missing']))
    shape = section(manager, profile, up_face)[0]
    EI = E * shape['I']
    kt = defn['k_theta']
    rigid = bm.deflection(L, load, EI)
    knob = bm.deflection(L, load, EI, springs=[(x, EI / 30.0) for x in joints])
    spl = spliced_deflection(L, load, EI, [(x, kt) for x in joints]) if kt is not None else None
    checks = []
    for x in joints:
        checks += joint_checks(defn, bm.moment(L, load, x), bm.shear(L, load, x), 'splice at %g mm' % x, material,
                               condition)
    gaps = led.gaps()
    grade = 'invalid' if any(c['status'] == 'fail' for c in checks) else led.grade()
    if grade == 'valid' and (kt is None or 'upper' in defn['k_theta_bound'] or 'no-slip' in defn['k_theta_bound']):
        grade = 'provisional'
    clean = {k: v for k, v in defn.items() if k not in ('E_s', 'rho_s', 'E_p', 'rho_p', 'f_p')}
    return dict(ok=True, kind=kind, profile=profile, material=material, condition=condition, span_mm=L,
                load=dict(load, total_n=_f(W, 4)), EI=_f(EI, 1), definition=clean,
                k_theta=_f(kt, 1), k_theta_bound=defn['k_theta_bound'], k_theta_knob=_f(EI / 30.0, 1),
                deflection=dict(rigid_mm=_f(rigid['delta'], 6), knob_mm=_f(knob.get('delta'), 6),
                                splice_mm=_f(spl['delta'], 6) if spl and spl.get('ok') else None,
                                closed_form_mm=_f(bm.closed_form_deflection(L, load, EI), 6),
                                splice_joint_part_mm=_f(spl['joint_part'], 6) if spl and spl.get('ok') else None,
                                words='rigid (upper bound) / the splice model (%s) / the study knob E I / 30 mm '
                                      '(labelled stand-in)' % defn['k_theta_bound']),
                placement=placement, zone_mm=zone, middle_fifth_override=override or None,
                checks=checks, grade=grade, gaps=gaps, parts_per_joint=defn['parts'],
                fem=fem_comparison(), explanation=defn.get('explanation', ''))
