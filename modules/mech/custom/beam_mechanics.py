"""
@module mech.custom.beam_mechanics

mech-beam-strategy-study (EMBEDDED_PLAN_SET_REVIEW_R1 §8, Dustin 2026-11-28 "explore printing methods that can help
remedy the bending weakness"): the beam mechanics the study needs, as PURE functions (no rows, no manager, no
material values: every modulus and strength is an argument the caller read from the core with its basis).

UNITS: N, mm, MPa (= N/mm^2), N*mm. Coordinates: x along the span from the left support (0 .. L), y up. Sagging
moment is positive, so the top fibre is in compression. Stress sign: TENSION POSITIVE.

SECTIONS
  rect(b, h, y0)            a b x h rectangle with its bottom at y0: A = b h, I = b h^3 / 12, centroid y0 + h / 2
  combine(shapes)           one material, several rectangles or shapes: A = sum A_i, y_c = sum A_i y_i / A,
                            I = sum (I_i + A_i (y_i - y_c)^2)   (parallel-axis theorem)
  lattice / any 2-D tree    mech.custom.families.extrusion_lattice.section_properties (the EXISTING midpoint-grid
                            integrator with boundary pixel coverage; mech does not write a second one). Its
                            resolution error is reported by running it at two steps (section_with_error).
COMPOSITE (two or more materials), the transformed-section method:
  n_i = E_i / E_ref (E_ref = the first part's modulus); y_na = sum n_i A_i y_i / sum n_i A_i;
  I_tr = sum n_i (I_i + A_i (y_i - y_na)^2); EI = E_ref I_tr; stress in part i at height y:
  sigma = -n_i M (y - y_na) / I_tr. This is FULL COMPOSITE action (no slip at the interfaces): the upper bound.
NON-COMPOSITE (the parts bend independently about their own axes, same curvature): EI = sum E_i I_i, part i
  carries M_i = M E_i I_i / EI and sigma = -M_i (y - y_ci) / I_i: the lower bound for a connected pair.
SHEAR FLOW at an interface (full composite): q = V Q / I_tr, Q = the transformed first moment about the neutral
  axis of everything on one side of the interface (sum n_i A_i (y_i - y_na)).

SIMPLY SUPPORTED SPAN L
  uniform load w (N/mm):  M(x) = w x (L - x) / 2,  V(x) = w (L / 2 - x);  M_max = w L^2 / 8;
                          delta_mid = 5 w L^4 / (384 E I)
  central point load P:   M(x) = P x / 2 (x <= L / 2), V = +-P / 2;  M_max = P L / 4;  delta_mid = P L^3 / (48 E I)
DEFLECTION BY THE UNIT-LOAD METHOD (virtual work) with joints:
  delta_mid = integral_0^L M(x) m(x) / EI(x) dx + sum_k M(x_k) m(x_k) / k_k
  m(x) = the moment of a unit load at mid-span = x / 2 (x <= L / 2), (L - x) / 2 otherwise.
  EI(x) may change in zones (a joint zone in a composite: only the parts that continue across it act there); each
  spring k_k is a joint that adds rotation theta = M / k_k in series. Integration: composite Simpson on every
  interval between breakpoints (zone edges and L / 2), 64 sub-intervals each: exact for the cubic integrands of a
  constant-EI piece (M quadratic x m linear), so a beam whose joints are all rigid gives the closed form exactly.
  A simply supported beam with an interior HINGE (k = 0) is a mechanism: refused, never a number.
POST-TENSIONING (a tendon at eccentricity e below the neutral axis, preload P, compression positive in P):
  sigma_bottom = -P / A - P e c_b / I + M c_b / I;  sigma_top = -P / A + P e c_t / I - M c_t / I.
  The preload that holds the tension fibre at sigma_allow:  P = (M c_b / I - sigma_allow) / (1 / A + e c_b / I),
  which for a tendon on the centroid (e = 0) and sigma_allow = 0 is P = M c_b A / I.

@consumers mech.custom.beam_strategy_study, mech.mech_beam_strategy_selftest
"""
import math

_EPS = 1e-12


# ---- sections ----------------------------------------------------------------------------------------------------

def rect(b, h, y0=0.0, label='rectangle'):
    """A b x h rectangle (mm) with its bottom at y0."""
    b, h, y0 = float(b), float(h), float(y0)
    return dict(label=label, A=b * h, I=b * h ** 3 / 12.0, y_c=y0 + h / 2.0, y_bot=y0, y_top=y0 + h, width=b,
                formula='A = b h = %g x %g; I = b h^3 / 12 = %g x %g^3 / 12' % (b, h, b, h))


def shifted(shape, dy, label=None):
    """The same shape moved up by dy."""
    out = dict(shape, y_c=shape['y_c'] + dy, y_bot=shape['y_bot'] + dy, y_top=shape['y_top'] + dy)
    if label:
        out['label'] = label
    return out


def combine(shapes, label='combined'):
    """One material, several shapes -> one shape (parallel-axis theorem)."""
    A = sum(s['A'] for s in shapes)
    y = sum(s['A'] * s['y_c'] for s in shapes) / A
    I = sum(s['I'] + s['A'] * (s['y_c'] - y) ** 2 for s in shapes)
    return dict(label=label, A=A, I=I, y_c=y, y_bot=min(s['y_bot'] for s in shapes),
                y_top=max(s['y_top'] for s in shapes), width=max(s.get('width', 0.0) for s in shapes),
                formula='parallel axis: A = sum A_i, y = sum A_i y_i / A, I = sum (I_i + A_i (y_i - y)^2)')


def angle_section(leg_h, leg_v, t, y_top=0.0, label='angle'):
    """An equal or unequal angle hung under a face at y_top: horizontal leg leg_h x t against the face, vertical leg
    t x (leg_v - t) below it (outside corner at the face)."""
    horiz = rect(leg_h, t, y_top - t, label='horizontal leg')
    vert = rect(t, leg_v - t, y_top - leg_v, label='vertical leg')
    out = combine([horiz, vert], label=label)
    out['formula'] = 'angle %g x %g x %g: horizontal leg %g x %g + vertical leg %g x %g, parallel axis' % (
        leg_h, leg_v, t, leg_h, t, t, leg_v - t)
    return out


def tree_section(tree, bounds, step_mm=None):
    """Area / centroid / I about the centroidal x-axis of a 2-D geometry tree (extrusion_lattice grammar), by the
    existing integrator. -> shape dict (y measured in the tree's own coordinates)."""
    from mech.custom.families.extrusion_lattice import section_properties
    s = section_properties(tree, bounds, step_mm=step_mm)
    return dict(label='tree section', A=float(s['area_mm2']), I=float(s['ixx_mm4']), y_c=float(s['centroid_mm'][1]),
                y_bot=float(bounds[2]), y_top=float(bounds[3]), width=float(bounds[1] - bounds[0]),
                step_mm=float(s['grid_step_mm']), iyy=float(s['iyy_mm4']),
                formula='extrusion_lattice.section_properties: midpoint grid, step %g mm, boundary pixel coverage '
                        'from the signed distance' % s['grid_step_mm'])


def section_with_error(tree, bounds, step_mm):
    """The section at step and at step / 2; the relative change of A and I is the stated resolution error."""
    a = tree_section(tree, bounds, step_mm)
    b = tree_section(tree, bounds, step_mm / 2.0)
    err = dict(step_mm=step_mm, half_step_mm=step_mm / 2.0,
               dA_rel=abs(a['A'] - b['A']) / b['A'], dI_rel=abs(a['I'] - b['I']) / b['I'],
               words='A %.2f vs %.2f mm^2, I %.0f vs %.0f mm^4 at %g / %g mm grid steps' % (
                   a['A'], b['A'], a['I'], b['I'], step_mm, step_mm / 2.0))
    return dict(b, resolution=err)


# ---- composite sections -------------------------------------------------------------------------------------------

def transformed(parts):
    """Full composite. parts: [{name, E (MPa), shape}] -> {E_ref, n, y_na, I_tr, EI, A_tr}."""
    E_ref = float(parts[0]['E'])
    ns = [float(p['E']) / E_ref for p in parts]
    At = sum(n * p['shape']['A'] for n, p in zip(ns, parts))
    y = sum(n * p['shape']['A'] * p['shape']['y_c'] for n, p in zip(ns, parts)) / At
    I = sum(n * (p['shape']['I'] + p['shape']['A'] * (p['shape']['y_c'] - y) ** 2) for n, p in zip(ns, parts))
    return dict(model='full-composite', E_ref=E_ref, n=ns, y_na=y, I_tr=I, A_tr=At, EI=E_ref * I,
                formula='transformed section: n_i = E_i / E_ref, y_na = sum n A y / sum n A, '
                        'I_tr = sum n (I + A (y - y_na)^2), EI = E_ref I_tr')


def non_composite(parts):
    """The parts bend independently: EI = sum E_i I_i, M shared in proportion to E_i I_i."""
    EI = sum(float(p['E']) * p['shape']['I'] for p in parts)
    return dict(model='non-composite', EI=EI, share=[float(p['E']) * p['shape']['I'] / EI for p in parts],
                formula='EI = sum E_i I_i; M_i = M E_i I_i / EI')


def gamma_method(parts, gammas):
    """Partial composite action, EN 1995-1-1 Annex B ("mechanically jointed beams", the gamma method):
    y_na = sum g_i E_i A_i y_i / sum g_i E_i A_i;  EI_ef = sum (E_i I_i + g_i E_i A_i (y_i - y_na)^2),
    g = 1 for the reference part, 0 <= g <= 1 for a jointed part: g = 1 is full composite, g = 0 non-composite,
    so any partial case lies between the two bounds."""
    w = [g * float(p['E']) * p['shape']['A'] for g, p in zip(gammas, parts)]
    y = sum(wi * p['shape']['y_c'] for wi, p in zip(w, parts)) / sum(w)
    EI = sum(float(p['E']) * p['shape']['I'] + wi * (p['shape']['y_c'] - y) ** 2 for wi, p in zip(w, parts))
    return dict(model='gamma-method', EI=EI, y_na=y, gammas=list(gammas),
                formula='EN 1995-1-1 Annex B: EI_ef = sum (E I + g E A a^2), a about the g-weighted axis')


def gamma_from_slip(E, A, spacing, K, L):
    """g = 1 / (1 + pi^2 E A s / (K L^2)) (EN 1995-1-1 B.5) for the jointed part (E MPa, A mm^2, s mm, K N/mm)."""
    return 1.0 / (1.0 + math.pi ** 2 * E * A * spacing / (K * L ** 2))


def fibre_stresses(M, parts, model):
    """Peak tension (+) and compression (-) in each part under moment M (N mm) for one model (from transformed() or
    non_composite()). -> [{name, tension, compression, at_tension_y, at_compression_y}]"""
    out = []
    for i, p in enumerate(parts):
        s = p['shape']
        if model['model'] == 'full-composite':
            f = lambda y: -model['n'][i] * M * (y - model['y_na']) / model['I_tr']   # noqa: E731
        else:
            Mi = M * model['share'][i]
            f = lambda y, Mi=Mi, s=s: -Mi * (y - s['y_c']) / s['I']                  # noqa: E731
        lo, hi = f(s['y_bot']), f(s['y_top'])
        out.append(dict(name=p['name'], tension=max(lo, hi, 0.0), compression=min(lo, hi, 0.0),
                        bottom=lo, top=hi))
    return out


def shear_flow(V, parts_one_side, model):
    """q = V Q / I_tr (N/mm) at the interface that separates parts_one_side from the rest (full composite)."""
    Q = sum(model['n'][i] * p['shape']['A'] * (p['shape']['y_c'] - model['y_na']) for i, p in parts_one_side)
    return dict(q=abs(V * Q / model['I_tr']), Q=abs(Q), V=V, formula='q = V Q / I_tr, Q = sum n A (y - y_na)')


# ---- the span -----------------------------------------------------------------------------------------------------

def moment(L, load, x):
    """M(x) of a simply supported span. load = {kind: 'udl', w} (N/mm) or {kind: 'point-mid', P} (N)."""
    if load['kind'] == 'udl':
        return load['w'] * x * (L - x) / 2.0
    return load['P'] * (x if x <= L / 2.0 else L - x) / 2.0


def shear(L, load, x):
    if load['kind'] == 'udl':
        return load['w'] * (L / 2.0 - x)
    return load['P'] / 2.0 if x < L / 2.0 else -load['P'] / 2.0


def m_max(L, load):
    return load['w'] * L ** 2 / 8.0 if load['kind'] == 'udl' else load['P'] * L / 4.0


def v_max(L, load):
    return load['w'] * L / 2.0 if load['kind'] == 'udl' else load['P'] / 2.0


def closed_form_deflection(L, load, EI):
    if load['kind'] == 'udl':
        return 5.0 * load['w'] * L ** 4 / (384.0 * EI)
    return load['P'] * L ** 3 / (48.0 * EI)


def unit_moment(L, x):
    return x / 2.0 if x <= L / 2.0 else (L - x) / 2.0


def deflection(L, load, EI, zones=(), springs=(), sub=64):
    """delta_mid by the unit-load method. EI: the default (N mm^2); zones: [(a, b, EI_zone)] (EI_zone 0 = nothing
    continues there: a mechanism); springs: [(x, k)] rotational springs (N mm / rad; 0 = a hinge)."""
    for a, b, ei in zones:
        if ei <= 0:
            return dict(ok=False, mechanism=True, why='nothing continues across %g..%g mm: a hinge in a simply '
                                                      'supported span is a mechanism' % (a, b))
    for x, k in springs:
        if k <= 0:
            return dict(ok=False, mechanism=True, why='a pinned joint at %g mm in a simply supported span is a '
                                                      'mechanism: the joint must carry moment' % x)
    cuts = sorted({0.0, L, L / 2.0} | {min(max(v, 0.0), L) for a, b, _e in zones for v in (a, b)})

    def ei_at(x):
        for a, b, ei in zones:
            if a < x < b:
                return ei
        return EI
    total = 0.0
    for a, b in zip(cuts, cuts[1:]):
        if b - a < _EPS:
            continue
        h = (b - a) / sub
        xs = [a + i * h for i in range(sub + 1)]
        mid = (a + b) / 2.0
        e = ei_at(mid)
        vals = [moment(L, load, x) * unit_moment(L, x) / e for x in xs]
        total += h / 3.0 * (vals[0] + vals[-1] + 4 * sum(vals[1:-1:2]) + 2 * sum(vals[2:-1:2]))
    spring_part = sum(moment(L, load, x) * unit_moment(L, x) / k for x, k in springs)
    return dict(ok=True, delta=total + spring_part, bending_part=total, joint_part=spring_part,
                formula='delta_mid = int M m / EI dx + sum M(x_k) m(x_k) / k_k (unit load at mid-span)')


def middle_flag(L, x, fraction=0.2):
    """A joint strictly inside the middle `fraction` of the span (default the middle fifth, |x - L/2| < L/10; its
    edges are allowed, as beam_split's open forbidden zones allow them): where the
    moment is largest (>= 80 % of M_max under a central load, >= 96 % under a uniform load)."""
    return abs(x - L / 2.0) < fraction * L / 2.0 - 1e-9


# ---- post-tensioning ----------------------------------------------------------------------------------------------

def post_tension(M, A, I, c_bottom, c_top, e=0.0, sigma_allow=0.0):
    """Preload P (N, compression) that holds the bottom (tension) fibre at sigma_allow under sagging M, and the
    fibre stresses it leaves. e = tendon distance below the neutral axis."""
    P = (M * c_bottom / I - sigma_allow) / (1.0 / A + e * c_bottom / I)
    P = max(P, 0.0)
    sb = -P / A - P * e * c_bottom / I + M * c_bottom / I
    st = -P / A + P * e * c_top / I - M * c_top / I
    return dict(P=P, sigma_bottom=sb, sigma_top=st, sigma_uniform=-P / A,
                formula='P = (M c_b / I - sigma_allow) / (1 / A + e c_b / I); e = %g, sigma_allow = %g' % (
                    e, sigma_allow))


def margin(demand, capacity):
    """capacity / demand - 1 (>= 0 passes); infinite when the demand is 0."""
    return (capacity / demand - 1.0) if demand > _EPS else math.inf
