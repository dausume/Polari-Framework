"""
@module motors.custom.axial_flux

Arc axf (axf-2): the permanent-magnet, coreless, dual-rotor axial-flux motor (the Open Source Ecology v1909 family)
as a model that writes a motor card (MotorModelEntry, D-axf-2 / D-axf-6) drive sizing can read.

Topology 'axial-dual-rotor-coreless': two steel (or no) back-iron discs each carrying a ring of 2p disc magnets of
alternating polarity, facing each other N to S across an air gap; between them a stator of air-core coils in
printed plates. No stator iron, so no cogging and no iron loss in the stator.

The model (MODEL_REF):
- FIELD: each magnet is an ideal solenoid (surface current B_r / mu0) integrated as Gauss-Legendre current loops;
  the off-axis loop field uses complete elliptic integrals. Iron back discs are infinitely permeable planes,
  handled exactly by images: the magnet column repeats with period S = 2 h + G. Evaluated on the midplane in the
  rotor frame over one pole pair; every run cross-checks the engine on the axis of an isolated column against the
  closed-form row eq-axf-cylinder-axis-bz.
- LINKAGE: each coil's flux linkage vs rotor angle is the field integrated over the coil face, weighted by how many
  turns enclose each point (uniform winding between the inner and outer radius). Coils are signed and summed per
  phase; the fundamental gives psi_1 and the per-phase torque constant k = p psi_1.
- WINDING: turns from the window fill (or the stated wire length); resistance from copper at 20 C and hot;
  inductance by Wheeler's multilayer formula per coil, summed (no iron images, no mutual coupling).
- RATING: the current at which copper loss (all phases DC, the holding case) equals what the stated cooling area
  sheds at coefficient h with the winding at the body material's limit.
- CURVE: voltage-limited current vs speed (drive peak phase voltage, back-EMF, R, p w L), capped at the rated
  current; torque m k I / 2; copper-loss efficiency at each point.
- CHECKS: back-iron flux density (half a pole's flux each way through the disc section) against the steel's
  saturation; the axial pull between the rotors by Maxwell stress on the midplane.

Policy only lives here; the closed-form physics is in axf_equations (EquationDefinition rows).
"""
import json
import math

from motors.custom.axf_equations import eq

MU0 = 4e-7 * math.pi
MODEL_REF = 'axf-pm-coreless-v1'
TOPOLOGY = 'axial-dual-rotor-coreless'
VALIDITY = ('MODEL, NOT MEASURED. Magnets mu_r = 1 at the stated remanence (no temperature derating, no '
            'demagnetisation check); back iron infinitely permeable (flagged when the disc would saturate, in which '
            'case the field and torque are overestimated); flux linkage averaged over the coil thickness (3 '
            'Gauss-Legendre planes; stacked-plate coils centred in their half of the stator); '
            'inductance lumped (air core, no iron images, no mutual coupling); losses = copper only (no eddy loss in '
            'magnets, wire or back iron, no bearing or windage loss), so efficiency is an upper bound; cooling '
            'coefficient assumed; no dynamics beyond the steady torque-speed envelope.')
GAPS_ALWAYS = [
    'model, not measured: no torque, speed or efficiency test of this design exists (plan a dyno test before use '
    'in a load path)',
    'copper loss only: efficiency is an upper bound',
    'inductance lumped (Wheeler, air core, no iron images, no mutual coupling)',
    'cooling coefficient h is an assumption until a temperature-rise test exists',
]
K_IMAGES = 24         # image magnets each side (period S); truncation < 0.05 % for magnets up to ~2 S across
GL_NODES = 8          # Gauss-Legendre loops per magnet length
N_R, N_T = 40, 96     # midplane map, radial x one pole pair
N_RHO, N_PHI = 18, 36  # coil-face quadrature
N_ALPHA = 72          # rotor positions over one pole pair
AX_SLICES = 3         # Gauss-Legendre planes across the coil thickness (review item 7)


def _loads(text, default):
    try:
        v = json.loads(text) if isinstance(text, str) else text
        return default if v is None else v
    except (TypeError, ValueError):
        return default


def _num(v, default=None):
    try:
        if v is None or v == '':
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _named(manager, cls, name):
    for row in ((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values():
        if getattr(row, 'name', None) == name:
            return row
    return None


def _material_prop(manager, ref, prop):
    """a MagneticMaterialOption property value, (value, source text) or (None, why)"""
    opt = _named(manager, 'MagneticMaterialOption', ref)
    if opt is None:
        return None, 'no MagneticMaterialOption "%s"' % ref
    entry = _loads(getattr(opt, 'properties_json', ''), {}).get(prop)
    if not isinstance(entry, dict) or entry.get('value') is None:
        return None, '"%s" has no %s' % (ref, prop)
    return float(entry['value']), '%s.%s (%s)' % (ref, prop, entry.get('provenance') or entry.get('basis') or
                                                   'material row')


# ---------------------------------------------------------------- field engine

def _loops(g):
    """every current loop of every magnet (and image): arrays xc, yc, a, z, w with B_z = sum w G(a, rho, dz)"""
    import numpy as np
    nodes, wts = np.polynomial.legendre.leggauss(GL_NODES)
    nm, rp, R, h, Br = g['nm'], g['rp'], g['R'], g['h'], g['Br']
    if g['iron']:
        S = 2 * h + g['G']
        spans = [(k * S - h, k * S + h) for k in range(-K_IMAGES + 1, K_IMAGES + 1)]
    else:
        spans = [(0.0, h), (h + g['G'], 2 * h + g['G'])]
    zs, ws = [], []
    for lo, hi in spans:
        half = (hi - lo) / 2
        zs.extend(lo + half * (nodes + 1))
        ws.extend(half * wts)
    zs, ws = np.array(zs), np.array(ws)
    cols = g.get('columns')
    if cols is None:
        ang = 2 * math.pi * np.arange(nm) / nm
        cols = [(rp * math.cos(t), rp * math.sin(t), (-1) ** i) for i, t in enumerate(ang)]
    xc = np.repeat([c[0] for c in cols], len(zs))
    yc = np.repeat([c[1] for c in cols], len(zs))
    sg = np.repeat([c[2] for c in cols], len(zs))
    z = np.tile(zs, len(cols))
    w = np.tile(ws, len(cols)) * Br * sg / (2 * math.pi)
    return xc, yc, np.full_like(z, R), z, w


def _bz(px, py, pz, loops, chunk=256):
    """B_z at points (arrays) from the loops: field of a circular loop in complete elliptic integrals"""
    import numpy as np
    from scipy.special import ellipe, ellipk
    xc, yc, a, zl, w = loops
    out = np.empty(len(px))
    for s in range(0, len(px), chunk):
        X, Y, Z = px[s:s + chunk, None], py[s:s + chunk, None], pz[s:s + chunk, None]
        rho = np.hypot(X - xc, Y - yc)
        dz = Z - zl
        q = (a + rho) ** 2 + dz ** 2
        m = np.clip(4 * a * rho / q, 0.0, 1 - 1e-12)
        d2 = np.maximum((a - rho) ** 2 + dz ** 2, 1e-18)
        g_ = (ellipk(m) + (a * a - rho * rho - dz * dz) / d2 * ellipe(m)) / np.sqrt(q)
        out[s:s + chunk] = (g_ * w).sum(axis=1)
    return out


def _z_mid(g):
    return (2 * g['h'] + g['G']) / 2 if g['iron'] else g['h'] + g['G'] / 2


def field_crosscheck(manager, g):
    """engine vs the closed-form row on the axis of ONE isolated column (no neighbours), at the midplane"""
    one = dict(g, columns=[(0.0, 0.0, 1)])
    zm = _z_mid(g)
    import numpy as np
    engine = float(_bz(np.array([0.0]), np.array([0.0]), np.array([zm]), _loops(one))[0])
    if g['iron']:
        S = 2 * g['h'] + g['G']
        closed = sum(eq('eq-axf-cylinder-axis-bz', manager, B=g['Br'], R=g['R'], a=k * S - g['h'],
                        b=k * S + g['h'], z=zm) for k in range(-K_IMAGES + 1, K_IMAGES + 1))
    else:
        closed = (eq('eq-axf-cylinder-axis-bz', manager, B=g['Br'], R=g['R'], a=0.0, b=g['h'], z=zm) +
                  eq('eq-axf-cylinder-axis-bz', manager, B=g['Br'], R=g['R'], a=g['h'] + g['G'],
                     b=2 * g['h'] + g['G'], z=zm))
    return dict(engine_t=round(engine, 5), closed_form_t=round(closed, 5),
                rel_err=round(abs(engine - closed) / abs(closed), 6) if closed else None)


def _map(g, z):
    """B_z over r x theta (rotor frame, one pole pair) at height z; magnet 0 (north) at theta 0"""
    import numpy as np
    period = 2 * math.pi / g['p']
    r = np.linspace(max(1e-4, g['rp'] - 1.5 * 2 * g['R']), g['rp'] + 1.5 * 2 * g['R'], N_R)
    t = np.linspace(0.0, period, N_T, endpoint=False)
    RR, TT = np.meshgrid(r, t, indexing='ij')
    B = _bz((RR * np.cos(TT)).ravel(), (RR * np.sin(TT)).ravel(), np.full(RR.size, z), _loops(g)).reshape(RR.shape)
    return r, t, B, period


def _interp(r, t, B, period):
    import numpy as np
    from scipy.interpolate import RegularGridInterpolator
    t2 = np.append(t, period)
    B2 = np.concatenate([B, B[:, :1]], axis=1)
    f = RegularGridInterpolator((r, t2), B2, bounds_error=False, fill_value=0.0)

    def at(x, y):
        rr = np.hypot(x, y)
        tt = np.mod(np.arctan2(y, x), period)
        return f(np.stack([rr, tt], axis=-1))
    return at


def coil_linkage(g, field, rc, ri, ro):
    """per-turn-weighted flux through one coil centred at radius rc vs rotor angle alpha over one pole pair:
    returns (alpha array, linkage per turn (Wb) array). Multiply by turns."""
    import numpy as np
    drho = ro / N_RHO
    rho = (np.arange(N_RHO) + 0.5) * drho
    phi = (np.arange(N_PHI) + 0.5) * 2 * math.pi / N_PHI
    RH, PH = np.meshgrid(rho, phi, indexing='ij')
    frac = np.where(RH < ri, 1.0, (ro - RH) / (ro - ri)) if ro > ri else np.ones_like(RH)
    dA = RH * drho * (2 * math.pi / N_PHI)
    wt = (frac * dA).ravel()
    lx, ly = (RH * np.cos(PH)).ravel(), (RH * np.sin(PH)).ravel()
    alpha = np.arange(N_ALPHA) * (2 * math.pi / g['p']) / N_ALPHA
    out = np.empty(N_ALPHA)
    for i, al in enumerate(alpha):
        cx, cy = rc * math.cos(al), rc * math.sin(al)
        out[i] = float((field(cx + lx, cy + ly) * wt).sum())
    return alpha, out


def sliced_linkage(g, rc, ri, ro, zc_off, half):
    """per-turn linkage vs rotor angle averaged over the coil thickness: Gauss-Legendre planes at
    z_mid + zc_off + x half (review item 7). Returns (alpha, linkage, planes_mm_from_midplane)."""
    import numpy as np
    xs, ws = np.polynomial.legendre.leggauss(AX_SLICES)
    zm = _z_mid(g)
    lk, planes, alpha = 0.0, [], None
    for x_, w_ in zip(xs, ws):
        z = zm + zc_off + float(x_) * half
        rz, tz, Bz_, pz = _map(g, z)
        alpha, l1 = coil_linkage(g, _interp(rz, tz, Bz_, pz), rc, ri, ro)
        lk = lk + 0.5 * float(w_) * l1
        planes.append(round((z - zm) * 1e3, 3))
    return alpha, lk, planes


def _harmonics(y):
    import numpy as np
    c = np.fft.rfft(y) * 2 / len(y)
    return c


# ---------------------------------------------------------------- winding layout

STAR_OF_SLOTS = 'star of slots, three phases'
#: the star of slots' phase axes (electrical degrees): A+ at 0, B+ at 120, C+ at 240 - each coil is connected by its
#: side of its own phase's axis, so a phase whose first coil is a negative belt (C-) is not flipped 180 degrees
STAR_PHASE_AXIS_DEG = {'A': 0.0, 'B': 120.0, 'C': 240.0}


def coil_layout(params, p):
    """coils as (angle rad, phase letter) from params: coil_sets [{count, start_deg, pitch_deg?, phase}] or
    coils (count) assigned to three phases by the star of slots"""
    sets = params.get('coil_sets')
    coils = []
    if sets:
        for s in sets:
            n = int(s['count'])
            pitch = math.radians(float(s.get('pitch_deg', 360.0 / n)))
            for i in range(n):
                coils.append((math.radians(float(s.get('start_deg', 0.0))) + i * pitch, str(s['phase'])))
        return coils, 'stated coil sets'
    n = int(params.get('coils') or 0)
    # 60-degree phase belts, half-open [centre - 30, centre + 30): A+ C- B+ A- C+ B- centred on 0, 60 ... 300. A coil on
    # a belt edge (10 magnets / 12 coils puts half of them there) goes to the belt above it, never by round-half-even
    # (review 2026-12-15: 10/12, 8/9 and 20/12 were refused as unbalanced or 60 degrees apart)
    sector = {0: 'A', 1: 'C', 2: 'B', 3: 'A', 4: 'C', 5: 'B'}
    for i in range(n):
        ang = 2 * math.pi * i / n
        e = math.degrees(p * ang) % 360.0
        coils.append((ang, sector[int(math.floor(round((e + 30.0) % 360.0, 9) / 60.0)) % 6]))
    return coils, STAR_OF_SLOTS


def phase_sums(coils, p, axis_deg=None):
    """per phase: signed phasor sum (each coil connected so it adds), count, winding factor, misplaced coils. The
    sign reference is the phase's axis from `axis_deg` (electrical degrees, the star of slots), else its first coil
    (stated coil sets)"""
    out = {}
    for ph in sorted({c[1] for c in coils}):
        mine = [a for a, c in coils if c == ph]
        ref_e = math.radians(axis_deg[ph]) if axis_deg and ph in axis_deg else p * mine[0]
        tot = complex(0, 0)
        bad = 0
        for a in mine:
            c = math.cos(p * a - ref_e)
            bad += abs(c) < 0.5
            tot += (1 if c >= 0 else -1) * complex(math.cos(p * a), math.sin(p * a))
        out[ph] = dict(count=len(mine), phasor=tot, winding_factor=round(abs(tot) / len(mine), 4), misplaced=bad)
    return out


# ---------------------------------------------------------------- the card

def _ring_mass(od, idm, t, rho, n=1):
    return n * math.pi / 4 * (od ** 2 - idm ** 2) * t * rho


def pm_card(manager, design_name, bus_v=None, h_w_m2k=None, fem=False, bh='frohlich-iron', mu_ri=1000.0):
    """compute the motor card of one 'axial-dual-rotor-coreless' MotorDesignDefinition; returns a dict (refusal
    has 'error')"""
    import numpy as np
    d = _named(manager, 'MotorDesignDefinition', design_name)
    if d is None:
        return dict(error='no MotorDesignDefinition named "%s"' % design_name)
    if getattr(d, 'topology', '') != TOPOLOGY:
        return dict(error='"%s" is a %s design; this model is for %s' % (design_name, d.topology, TOPOLOGY))
    P = _loads(getattr(d, 'params_json', ''), {})
    D = _loads(getattr(d, 'drive_json', ''), {})
    gaps, basis = list(GAPS_ALWAYS), {}
    mm = 1e-3
    try:
        nm = int(P['magnets_per_rotor'])
        R = float(P['magnet_d_mm']) * mm / 2
        h = float(P['magnet_h_mm']) * mm
        rp = float(P['magnet_pitch_radius_mm']) * mm
        gap = float(P['gap_mm']) * mm
        st = float(P['stator_axial_mm']) * mm
        ro = float(P['coil_od_mm']) * mm / 2
        ri = float(P.get('coil_id_mm', 0.0)) * mm / 2
        ca = float(P['coil_axial_mm']) * mm
    except (KeyError, TypeError, ValueError) as exc:
        return dict(error='design params incomplete: %s' % exc)
    if nm < 2 or nm % 2:
        return dict(error='magnets_per_rotor must be even and >= 2 (alternating poles), got %d' % nm)
    p = nm // 2
    Br = _num(P.get('magnet_br_t'))
    if Br is not None:
        basis['B_r'] = 'design param magnet_br_t: %s' % P.get('magnet_br_source', 'unstated source')
    else:
        Br, why = _material_prop(manager, P.get('magnet_material', ''), 'b_r_t')
        if Br is None:
            return dict(error='magnet remanence unknown: %s' % why)
        basis['B_r'] = why
    if P.get('magnet_grade'):
        gaps.append('magnet grade %s: the remanence used is %s T (%s); a lower grade gives proportionally less '
                    'torque' % (P['magnet_grade'], Br, basis['B_r']))
    tbi = float(P.get('back_iron_t_mm', 0.0) or 0.0) * mm
    iron = tbi > 0
    G = 2 * gap + st
    g = dict(nm=nm, p=p, R=R, h=h, rp=rp, G=G, Br=Br, iron=iron)
    rc = float(P.get('coil_pitch_radius_mm', P['magnet_pitch_radius_mm'])) * mm

    zc_off = st / 4 if P.get('coil_sets') else 0.0      # coil centre offset from the midplane (item 7)
    half = min(ca, st) / 2

    # field
    xc = field_crosscheck(manager, g)
    if xc['rel_err'] is None or xc['rel_err'] > 1e-3:
        return dict(error='field engine disagrees with the closed form on the axis (%s); not writing a card' % xc)
    r_, t_, Bmid, period = _map(g, _z_mid(g))
    dA = (r_[1] - r_[0]) * (period / N_T) * r_[:, None]
    checks = dict(field_crosscheck=xc)
    sat_scale = 1.0
    bound = 'ideal iron' if iron else 'no iron'
    if iron:
        wbi = float(P.get('back_iron_width_mm', 2 * R / mm)) * mm
        bsat, why = _material_prop(manager, P.get('back_iron_material', ''), 'b_sat_t')
        if bsat is None:
            bsat, why = 2.0, 'assumed 2.0 T (%s)' % why
        flux_back = float((np.clip(_map(g, 1e-6)[2], 0, None) * dA).sum())
        bbi = eq('eq-axf-backiron-flux-density', manager, F=flux_back, t=tbi, w=wbi)
        treq = flux_back / (2 * wbi * 0.8 * bsat)
        st_ = 'saturates' if bbi > bsat else ('near saturation' if bbi > 0.8 * bsat else 'ok')
        checks['back_iron'] = dict(flux_per_pole_wb=flux_back, b_t=round(bbi, 3), b_sat_t=bsat, b_sat_basis=why,
                                   width_mm=round(wbi / mm, 2), t_mm=round(tbi / mm, 3),
                                   t_needed_mm_at_80pct_sat=round(treq / mm, 3), status=st_)
        if st_ != 'ok':
            gaps.append('back iron %s: %.2f T in a %.2f mm disc vs %.2f T; about %.2f mm keeps it below 80 %%' % (
                st_, bbi, tbi / mm, bsat, treq / mm))
        if st_ != 'ok' and fem:
            # axf-3 (D-axf-7 amended): keep the ideal-iron 3-D field, scale its linkage by the saturating 2-D ratio
            from motors.custom.axial_flux_fem import saturation_ratio
            fr, why = saturation_ratio(P, Br, bh=bh, mu_ri=mu_ri)
            if fr is None:
                gaps.append('2-D saturating FEM refused (%s): card stays on the bound below' % why)
            else:
                checks['fem2d'] = fr
                sat_scale = fr['ratio']
                bound = 'ideal iron x saturating 2-D FEM ratio %.3f (%s)' % (fr['ratio'], fr['curve'])
                gaps.append('saturation from a 2-D section at the pitch radius with the %s B-H curve%s: the '
                            'linkage is the ideal-iron value x %.3f (no-iron floor would be x %.3f)' % (
                                fr['curve'], ' (MODEL curve, initial mu_r %g assumed)' % mu_ri
                                if str(fr['curve']).startswith('frohlich') else '', fr['ratio'], fr['no_iron_ratio']))
                st_ = 'fem-corrected'
        if st_ == 'saturates':
            # the ideal-iron image model overstates a saturated disc: card on the no-iron LOWER bound, report both
            up = (sliced_linkage(g, rc, ri, ro, zc_off, half)[1] if half > 0 else
                  coil_linkage(g, _interp(r_, t_, Bmid, period), rc, ri, ro)[1])
            checks['upper_bound_ideal_iron'] = dict(linkage_fundamental_per_turn_wb=float(abs(_harmonics(up)[1])),
                                                    midplane_peak_t=round(float(Bmid.max()), 4),
                                                    rotor_pull_n=round(eq('eq-axf-maxwell-pull', manager, S=float(
                                                        (Bmid ** 2 * dA).sum()) * p, u=MU0), 2))
            g = dict(g, iron=False)
            r_, t_, Bmid, period = _map(g, _z_mid(g))
            dA = (r_[1] - r_[0]) * (period / N_T) * r_[:, None]
            bound = 'lower bound (no iron), because the back iron saturates'
            gaps.append('card values are the no-iron LOWER bound; the ideal-iron upper bound is in '
                        'checks.upper_bound_ideal_iron; the real motor lies between until measured or solved with '
                        'saturating iron (axf-3)')
    else:
        gaps.append('no back iron: the flux returns through air, which the model includes; rotor pull and '
                    'torque are both lower than with iron')
    field = _interp(r_, t_, Bmid, period)
    alpha, lk_mid = coil_linkage(g, field, rc, ri, ro)
    # review item 7 (PM slices): the coil spans an axial thickness and the field between N-S rotors is weakest at
    # the midplane, so the midplane linkage understates it. Average the linkage over the coil's own thickness with
    # Gauss-Legendre slices. 2-phase stacked-plate stators (coil_sets): each phase's coils sit centred in one half of
    # the stator (offset st / 4 from the midplane; B_z is symmetric about the midplane for facing N-S rotors);
    # otherwise one coil pack centred on the midplane.
    lk = lk_mid
    if half > 0:
        _a, lk, planes = sliced_linkage(g, rc, ri, ro, zc_off, half)
        c_mid = _harmonics(lk_mid)
        c_sl = _harmonics(lk)
        checks['axial_slices'] = dict(
            n=AX_SLICES, planes_mm_from_midplane=planes, coil_centre_offset_mm=round(zc_off / mm, 3),
            midplane_fundamental_per_turn_wb=float(abs(c_mid[1])), sliced_fundamental_per_turn_wb=float(abs(c_sl[1])),
            ratio=round(float(abs(c_sl[1]) / abs(c_mid[1])), 4) if abs(c_mid[1]) else None,
            basis='Gauss-Legendre over the coil thickness; 2-phase stacked plates: coil centred in its half of '
                  'the stator (layout assumption)')
    c = _harmonics(lk)
    F1 = float(abs(c[1])) * sat_scale
    harm = {('h%d' % k): round(float(abs(c[k]) / F1), 4) for k in (3, 5, 7) if k < len(c) and F1}

    # winding
    coils, how = coil_layout(P, p)
    if not coils:
        return dict(error='no coils: give coil_sets or coils')
    sums = phase_sums(coils, p, STAR_PHASE_AXIS_DEG if how == STAR_OF_SLOTS else None)
    m = len(sums)
    if m not in (2, 3):
        return dict(error='%d phases; this model drives 2 or 3' % m)
    counts = {s['count'] for s in sums.values()}
    if len(counts) != 1:
        return dict(error='unbalanced winding: coils per phase %s' % {k: v['count'] for k, v in sums.items()})
    if any(s['misplaced'] for s in sums.values()):
        gaps.append('some coils sit near 90 electrical degrees from their phase reference and add little')
    angs = sorted(math.degrees(math.atan2(s['phasor'].imag, s['phasor'].real)) % 360 for s in sums.values())
    seps = [round((b - a) % 360, 1) for a, b in zip(angs, angs[1:] + angs[:1])]
    want = 90.0 if m == 2 else 120.0
    sep_ok = all(abs(min(s, 360 - s) - want) < 5 or abs(s - (360 - want)) < 5 for s in seps)
    if not sep_ok:
        return dict(error='phases are not %g electrical degrees apart (%s); check coil_sets' % (want, seps))

    from motors.custom.motor_winding import ALPHA_CU, AWG_DIAMETER_MM, ENAMEL_BUILD_MM, RHO_CU_20C
    if P.get('wire_d_mm'):
        dw = float(P['wire_d_mm']) * mm
    elif P.get('wire_awg'):
        dw = AWG_DIAMETER_MM[int(P['wire_awg'])] * mm
    else:
        return dict(error='give wire_d_mm or wire_awg')
    Dw = dw + float(P.get('enamel_build_mm', ENAMEL_BUILD_MM)) * mm
    Acu = math.pi * dw * dw / 4
    window = max(ro - ri, 0.0) * ca
    mlt = math.pi * (ri + ro)
    if P.get('coil_turns'):
        N, nbasis = float(P['coil_turns']), 'design param coil_turns'
    elif P.get('coil_wire_m'):
        N, nbasis = math.floor(float(P['coil_wire_m']) / mlt), 'stated wire length per coil / mean turn length'
    else:
        f = float(P.get('fill', 0.5))
        N, nbasis = math.floor(eq('eq-axf-coil-turns', manager, f=f, W=window, D=Dw)), 'fill %g' % f
    fill = N * math.pi * Dw * Dw / 4 / window if window else float('inf')
    if fill > 1.0:
        return dict(error='%d turns of %.3f mm wire do not fit the %.2f mm^2 window (fill %.2f)' % (
            N, Dw / mm, window / mm / mm, fill))
    if fill > 0.6:
        gaps.append('fill %.2f is above comfortable hand winding (0.6)' % fill)
    nper = counts.pop()
    paths = int(P.get('parallel_paths', 1) or 1)
    t_amb = float(D.get('t_ambient_c', P.get('t_ambient_c', 25.0)))
    t_max = float(P.get('t_winding_max_c', 50.0))
    # a defaulted limit is said to be one (review 2026-12-15): it sets the allowed copper loss, so the rated current
    basis['t_winding_max'] = P.get('t_winding_max_basis') or (
        'design param' if 't_winding_max_c' in P else 'ASSUMED 50 C (no t_winding_max_c stated; a judged default)')
    if 't_winding_max_c' not in P:
        gaps.append('winding temperature limit not stated: the rated current rests on an assumed 50 C')
    s_cu = 1.0 / RHO_CU_20C
    Rc20 = eq('eq-axf-wire-resistance', manager, a=ALPHA_CU, T=20.0, L=N * mlt, s=s_cu, A=Acu)
    Rch = eq('eq-axf-wire-resistance', manager, a=ALPHA_CU, T=t_max, L=N * mlt, s=s_cu, A=Acu)
    R20, Rhot = Rc20 * nper / paths ** 2, Rch * nper / paths ** 2
    Lc = eq('eq-axf-wheeler-multilayer', manager, N=N, r=(ri + ro) / 2, l=ca, c=max(ro - ri, 1e-6))
    Lph = Lc * nper / paths ** 2
    psi1 = F1 * N * max(abs(s['phasor']) for s in sums.values()) / paths
    k = eq('eq-axf-phase-torque-constant', manager, p=p, q=psi1)

    # rating
    hc = _num(h_w_m2k, None) or float(P.get('h_w_m2k', 10.0))
    rs = float(P.get('stator_d_mm', 2 * (rc + ro) / mm + 10)) * mm / 2
    area = _num(P.get('cooling_area_m2')) or (2 * math.pi * rs * rs + 2 * math.pi * rs * st)
    basis['cooling'] = 'h %g W/m2K (%s) over %.4f m2 (%s)' % (
        hc, P.get('h_basis', 'assumed natural convection'), area,
        'design param' if P.get('cooling_area_m2') else 'stator disc faces + rim')
    Pallow = eq('eq-axf-convective-heat', manager, h=hc, A=area, T=t_max - t_amb)
    thermal = None
    if P.get('thermal_path'):
        # arc mrg (mrg-3t, D-mrg-16): conduction network to a finned rim ring + fan replaces the lumped surface
        from motors.custom import axf_thermal as TH
        dims = dict(rc=rc, ro=ro, ri=ri, ca=ca, st=st, rs=rs, gap=gap, n_coils=len(coils))
        phi = N * Acu / window
        try:
            Pallow, net = TH.pm_allowed_loss(dims, P, P['thermal_path'], t_max - t_amb, phi)
            p_off, net_off = TH.pm_allowed_loss(dims, P, P['thermal_path'], t_max - t_amb, phi, fan=False)
        except TH.Unknown as exc:
            return dict(error='thermal path unknown: %s' % exc)
        thermal = dict(network=net, lumped_allowed_loss_w=round(eq('eq-axf-convective-heat', manager, h=hc, A=area,
                                                                       T=t_max - t_amb), 3),
                       fan_failed_allowed_loss_w=round(p_off, 3),
                       fan_failed_current_a=round(eq('eq-axf-loss-limited-current', manager, P=p_off, m=m, R=Rhot), 4),
                       fan_failed=net_off, sources=TH.sources(P['thermal_path']),
                       guard='fan is a wear part: a winding temperature sensor must cut the current to the '
                             'fan-failed rating (D-mrg-16)')
        basis['cooling'] = 'thermal network (mrg-3t): %s' % net['h_basis']
    Irated = eq('eq-axf-loss-limited-current', manager, P=Pallow, m=m, R=Rhot)
    if thermal:
        checks['thermal'] = thermal
    if m == 2:
        Thold = eq('eq-axf-holding-torque-2ph', manager, k=k, I=Irated)
        hold_cond = 'both phases at rated DC current'
    else:
        Thold = eq('eq-axf-running-torque', manager, m=m, k=k, I=Irated)
        hold_cond = 'three phases, sinusoidal current of peak = rated current, aligned'
        gaps.append('three-phase card in the two-phase stepper convention: drive sizing recovers k as T / (sqrt 2 I) '
                    '= 1.06 k (6 % high) for the shorted-winding limiter')

    # curve
    bus = _num(bus_v, None) or float(D.get('bus_v', 24.0))
    if _num(bus_v, None) is None and 'bus_v' not in D:
        gaps.append('bus voltage not stated: an assumed 24 V sets the voltage-limited current')
    vph = bus if m == 2 else bus / math.sqrt(3)
    w0 = eq('eq-axf-no-load-speed', manager, V=vph, k=k)
    pts = []
    for i in range(16):
        w = w0 * i / 15
        if i == 15:
            I = 0.0
        else:
            I = min(Irated, eq('eq-axf-voltage-limited-current', manager, E=k * w, R=Rhot, X=p * w * Lph, V=vph))
        T = eq('eq-axf-running-torque', manager, m=m, k=k, I=max(I, 0.0))
        pc = m * I * I * Rhot / 2
        eff = (T * w) / (T * w + pc) if T * w > 0 else 0.0
        pts.append(dict(speed_rps=round(w / (2 * math.pi), 4), torque_nm=round(T, 6), current_a=round(I, 4),
                        out_w=round(T * w, 3), efficiency=round(eff, 4)))
    best = max(pts, key=lambda q: q['efficiency'])

    # checks
    flux_pole = float((np.clip(Bmid, 0, None) * dA).sum())
    s_b2 = float((Bmid ** 2 * dA).sum()) * p
    pull = eq('eq-axf-maxwell-pull', manager, S=s_b2, u=MU0)
    checks.update(field_basis=bound, midplane_peak_t=round(float(Bmid.max()), 4),
                  gap_1d_limit_t=round(eq('eq-axf-gap-flux-density-1d', manager, B=Br, h=h, G=G), 4)
                  if iron else None,
                  flux_per_pole_mid_wb=flux_pole, rotor_pull_n=round(pull, 2),
                  linkage_harmonics=harm, fill=round(fill, 3),
                  distribution_factors={k_: v['winding_factor'] for k_, v in sums.items()},
                  phase_separation_deg=seps)

    # mass and inertia
    rho_mag = _material_prop(manager, P.get('magnet_material', ''), 'density_kg_m3')[0] or 7500.0
    rho_body = float(P.get('body_density_kg_m3', 1240.0))
    m_mag = rho_mag * math.pi * R * R * h
    rotors = int(P.get('magnet_rotors', 2))
    rdisc = float(P.get('rotor_disc_d_mm', 2 * (rp + R) / mm + 6)) * mm / 2
    m_bi = math.pi * rdisc ** 2 * tbi * 7850.0 if iron else 0.0
    tplate = float(P.get('rotor_plate_t_mm', h / mm)) * mm
    m_plate = max(math.pi * rdisc ** 2 * tplate - nm * math.pi * R * R * h, 0.0) * rho_body
    m_cu = len(coils) * N * mlt * Acu * 8960.0
    m_stator = max(math.pi * rs * rs * st - len(coils) * math.pi * ro * ro * ca, 0.0) * rho_body
    m_case = sum(_ring_mass(float(q['od_mm']) * mm, float(q.get('id_mm', 0)) * mm, float(q['t_mm']) * mm,
                            float(q.get('density_kg_m3', rho_body)), int(q.get('count', 1)))
                 for q in P.get('casing_parts', []))
    mass = rotors * (nm * m_mag + m_bi + m_plate) + m_cu + m_stator + m_case
    J = rotors * (eq('eq-axf-point-inertia', manager, n=nm, M=m_mag, r=rp) +
                  eq('eq-axf-disc-inertia', manager, M=m_bi + m_plate, R=rdisc))
    gaps.append('mass excludes shaft, bearings, fasteners and leads')
    body_len = (rotors * (tbi + tplate) + G + float(P.get('casing_axial_mm', 0.0)) * mm) / mm
    step = eq('eq-axf-step-angle', manager, m=m, p=p)
    out = dict(design=design_name, model_ref=MODEL_REF, validity=VALIDITY, phases=m, pole_pairs=p,
               coils=len(coils), coils_per_phase=nper, coil_layout=how, turns_per_coil=int(N), turns_basis=nbasis,
               wire_d_mm=round(dw / mm, 4), wire_per_coil_m=round(N * mlt, 3),
               coil_resistance_ohm_20c=round(Rc20, 4), phase_resistance_ohm_20c=round(R20, 4),
               phase_resistance_ohm_hot=round(Rhot, 4), phase_inductance_mh=round(Lph * 1000, 4),
               psi1_wb=round(psi1, 6), torque_constant_nm_a=round(k, 5), rated_current_a=round(Irated, 4),
               allowed_copper_loss_w=round(Pallow, 3), holding_torque_nm=round(Thold, 5), holding_condition=hold_cond,
               bus_v=bus, peak_phase_v=round(vph, 3), t_winding_max_c=t_max, t_ambient_c=t_amb, no_load_rps=round(w0 / (2 * math.pi), 3),
               step_angle_deg=round(step, 4), detent_torque_nm=0.0, rotor_inertia_g_cm2=round(J * 1e7, 3),
               mass_kg=round(mass, 4), body_length_mm=round(body_len, 2), outer_diameter_mm=round(2 * max(rs, rdisc)
                                                                                                 / mm, 1),
               curve=pts, best_efficiency=best, checks=checks, basis=basis, gaps=gaps)
    return out


def write_model_entry(manager, card, label=''):
    from motors.objects.motor_card.MotorModelEntry import MotorModelEntry
    name = 'axf-model-' + card['design'].replace('axf-', '', 1)
    vals = dict(display_name=label or ('%s (model, not measured)' % card['design']), design_ref=card['design'],
                topology=TOPOLOGY, motor_kind='axial-flux-pm', status=card.get('status', 'model-not-measured'),
                model_ref=card['model_ref'], body_length_mm=card['body_length_mm'],
                outer_diameter_mm=card['outer_diameter_mm'], step_angle_deg=card['step_angle_deg'],
                phases=card['phases'], connection='%d coils in series per phase' % card['coils_per_phase'],
                rated_current_a=card['rated_current_a'], phase_resistance_ohm=card['phase_resistance_ohm_20c'],
                phase_inductance_mh=card['phase_inductance_mh'], holding_torque_nm=card['holding_torque_nm'],
                holding_condition=card['holding_condition'], detent_torque_nm=0.0,
                torque_constant_nm_a=card['torque_constant_nm_a'], rotor_inertia_g_cm2=card['rotor_inertia_g_cm2'],
                mass_kg=card['mass_kg'], rated_voltage_v=card['bus_v'],
                max_temp_rise_c=-1.0, ambient_range_c='',
                torque_speed_json=json.dumps([{'speed_rps': q['speed_rps'], 'torque_nm': q['torque_nm']}
                                              for q in card['curve']]),
                torque_speed_conditions='bus %g V, %s drive, rated current, winding hot' % (
                    card['bus_v'], '2-phase bipolar' if card['phases'] == 2 else '3-phase sinusoidal'),
                curve_current_a=card['rated_current_a'], validity=card['validity'],
                checks_json=json.dumps(card['checks'], default=float), basis_json=json.dumps(card['basis']),
                gaps_json=json.dumps(card['gaps']), is_prior=False, provenance_id='axf-2',
                notes=('measured comparison: %s' % json.dumps(card['measured'])) if card.get('measured') else
                'computed by motors-axf-pm-card; plan and enter tests with motors-axf-test-plan (axf_tests.py)')
    table = manager.objectTables.get('MotorModelEntry', {})
    row = next((r for r in table.values() if getattr(r, 'name', '') == name), None)
    if row is None:
        MotorModelEntry(name=name, manager=manager, **vals)
        return name, 'created'
    for k_, v in vals.items():
        setattr(row, k_, v)
    return name, 'updated'


def _yes(v, default=True):
    return default if v in (None, '') else str(v).lower() in ('yes', 'true', '1')


def axf_pm_card(manager, design='', bus_v='', h_w_m2k='', fem='', bh='', mu_ri='', write='yes', **_):
    """analysis motors-axf-pm-card: one design's model card (and its MotorModelEntry row). fem (default yes) runs
    the saturating 2-D correction when the back iron is near or past saturation."""
    card = pm_card(manager, design or 'axf-v1909-n50-2ph', bus_v=bus_v or None, h_w_m2k=h_w_m2k or None,
                   fem=_yes(fem), bh=bh or 'frohlich-iron', mu_ri=_num(mu_ri, 1000.0))
    if 'error' in card:
        return card
    from motors.custom.axf_tests import compare_measured
    card['status'], card['measured'] = compare_measured(manager, card)
    if card['status'] != 'model-not-measured':
        card['gaps'][0] = 'compared with measured runs: %s (see measured)' % card['status']
    if str(write or 'yes').lower() in ('yes', 'true', '1'):
        card['row'], card['row_action'] = write_model_entry(manager, card)
    return card


def axf_pm_cards(manager, write='yes', fem='', **_):
    """analysis motors-axf-pm-cards: every coreless axial-flux design"""
    names = sorted(getattr(r, 'name', '') for r in (manager.objectTables.get('MotorDesignDefinition') or {}).values()
                   if getattr(r, 'topology', '') == TOPOLOGY)
    out, refused = [], []
    for n in names:
        c = axf_pm_card(manager, design=n, write=write, fem=fem)
        if 'error' in c:
            refused.append(dict(design=n, why=c['error']))
        else:
            out.append({k_: c[k_] for k_ in ('design', 'phases', 'pole_pairs', 'holding_torque_nm', 'rated_current_a',
                                             'torque_constant_nm_a', 'no_load_rps', 'mass_kg', 'best_efficiency',
                                             'gaps') if k_ in c} | {'row': c.get('row')})
    return dict(cards=out, refused=refused, validity=VALIDITY)
