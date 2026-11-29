"""
@module mech.custom.fastening

cft-1 (CONTACT_AND_FASTENING_PLAN §2, levels F1-F3): the fastening
engine. PURE functions over numbers — no rows, no manager, no I/O.
cft-2 wraps them as the `mech-joint-fastening` analysis; nothing here
knows what a MechJoint is.

UNITS — SI throughout, in and out:
  length m, area m², force N, stress / pressure Pa, torque N·m,
  stiffness N/m, angle rad. (An M5 × 0.8 screw is d = 0.005,
  P = 0.0008.)

Every result is a dict that names its `inputs`, its `formula` and its
`basis` (where the formula comes from). The five joint checks return
`status` ∈ {'pass', 'fail', 'not-evaluated'} with `demand`, `capacity`
and `margin` = capacity / demand − 1 (≥ 0 passes). A check whose input
is missing is `not-evaluated` and lists the input by name in `missing`.

HONESTY — what this module does NOT do
- It holds NO material strengths, NO property-class tables, NO
  friction values and NO tightening-scatter defaults. Every one of
  those is an input the caller must supply with its basis (cft-2 reads
  them from rows). Nothing is filled in silently.
- Threads are ISO 68-1 basic profile (60°), metric. No tolerance
  classes: the basic profile slightly overstates the stripping area.
- F1 depends on friction more than on anything else; with prior μ the
  preload is known to roughly ±30 % (plan §6).
- `check_screw_tension` is axial tension only (no torsion, no bending).
  `check_screw_tension_tightening` (cft-2) adds the thread torsion of
  tightening by the von Mises combination of VDI 2230 R8; neither
  includes bending.
- Stiffness is linear elastic; embedding and creep (F4) are not here.

Formula sources (cited per function):
  [ISO 68-1]   ISO 68-1 basic profile: d₂ = d − 0.6495·P,
               d₃ = d − 1.2269·P.
  [ISO 898-1]  tensile stress area A_s = π/4·((d₂ + d₃)/2)²
               = π/4·(d − 0.9382·P)².
  [ISO 16047]  ISO 16047:2005 §3 / VDI 2230-1:2015 eq. R13 simplified
               torque–preload relation
               T = F·(P/(2π) + μ_th·d₂/(2·cos 30°) + μ_b·D_Km/2)
               ≈ F·(0.159·P + 0.577·μ_th·d₂ + μ_b·D_Km/2).
  [Shigley]    Budynas & Nisbett, Shigley's Mechanical Engineering
               Design, 10th ed., §8-4 (eq. 8-17 bolt stiffness),
               §8-5 (eq. 8-20 frustum member stiffness), §8-7 (eq.
               8-24 joint constant C = k_b/(k_b + k_m)).
  [MH]         Machinery's Handbook (31st ed.), "Strength of screw
               threads": internal-thread shear area
               A_n = π·n·L_e·d_min·[1/(2n) + 0.57735·(d_min − D₂,max)].
  [VDI 2230]   VDI 2230-1:2015: D_Km = (d_w + D_h)/2 (eq. R10 friction
               diameter), surface pressure p = F/A_p with
               A_p = π/4·(d_w² − D_h²) against the limiting surface
               pressure p_G (R7), tightening factor α_A = F_max/F_min
               (R1), slip F_min·μ·q_F ≥ F_Q (R9), opening F_min ≥
               (1 − Φ)·F_A (R8 simplified, concentric load at the
               head, load introduction factor n = 1).

@consumers mech.mech_fastening_selftest, cft-2 analysis mech-joint-fastening
"""
import math

ENGINE_VERSION = 'mech.fastening 1'

PI = math.pi
TAN30 = math.tan(math.radians(30.0))       # 0.57735
COS30 = math.cos(math.radians(30.0))       # 0.86603

#: the rounded coefficients of the ISO 16047 / VDI 2230 relation
K_PITCH = 0.159        # 1/(2π) = 0.159155 rounded to 3 figures
K_THREAD = 0.577       # 1/(2·cos 30°) = 0.577350 rounded to 3 figures

BASIS = {
    'iso68': 'ISO 68-1 basic metric profile (60°): d2 = d - 0.6495 P',
    'iso898': 'ISO 898-1 tensile stress area As = pi/4 (d - 0.9382 P)^2',
    'iso16047': ('ISO 16047:2005 / VDI 2230-1:2015 simplified torque-preload '
                 'relation T = F (0.159 P + 0.577 mu_th d2 + mu_b Dm/2); '
                 '0.159 = 1/(2 pi), 0.577 = 1/(2 cos 30 deg), lead-angle '
                 'coupling neglected'),
    'shigley_bolt': "Shigley's MED 10th ed. eq. 8-17: 1/kb = ld/(E Ad) + lt/(E At)",
    'shigley_frustum': ("Shigley's MED 10th ed. eq. 8-20 (pressure-cone frustum, "
                        'half-angle alpha, default 30 deg in Shigley)'),
    'shigley_C': "Shigley's MED 10th ed. eq. 8-24: C = kb/(kb + km)",
    'mh_strip': ("Machinery's Handbook 31st ed., Strength of screw threads: "
                 'internal-thread shear area An = pi n Le d [1/(2n) + 0.57735 (d - D2)]'),
    'vdi2230': 'VDI 2230-1:2015',
    'vdi2230_red': ('VDI 2230-1:2015 R8 assembly state: sigma_red = sqrt(sigma_M^2 + 3 (k_tau tau_M)^2), '
                    'tau_M = M_G/W_p, M_G = F (0.159 P + 0.577 mu_th d2) (thread part of R13), '
                    'W_p = pi d0^3/16 with d0 = stress diameter d - 0.9382 P'),
}


# ---------------------------------------------------------------------------
# helpers

def _missing(**named):
    """Names of the inputs that are None (in the order given)."""
    return [k for k, v in named.items() if v is None]


def _not_evaluated(check, missing, inputs, formula, basis, why=''):
    return {'check': check, 'status': 'not-evaluated', 'missing': list(missing),
            'why': why or ('missing input: ' + ', '.join(missing)),
            'demand': None, 'capacity': None, 'margin': None,
            'inputs': inputs, 'formula': formula, 'basis': basis,
            'engine_version': ENGINE_VERSION}


def _graded(check, demand, capacity, inputs, formula, basis, units, **extra):
    """pass when capacity ≥ demand. margin = capacity/demand − 1
    (infinite when demand is 0); margin_abs = capacity − demand."""
    margin = (capacity / demand - 1.0) if demand > 0 else math.inf
    out = {'check': check, 'status': 'pass' if capacity >= demand else 'fail',
           'missing': [], 'demand': demand, 'capacity': capacity,
           'margin': margin, 'margin_abs': capacity - demand, 'units': units,
           'inputs': inputs, 'formula': formula, 'basis': basis,
           'engine_version': ENGINE_VERSION}
    out.update(extra)
    return out


# ---------------------------------------------------------------------------
# F1 — thread geometry and torque ↔ preload

def pitch_diameter(d, pitch):
    """Basic pitch diameter of an ISO metric thread.

    d₂ = d − 0.6495·P   [ISO 68-1; 0.6495 = 3·√3/8]
    d (m) nominal major diameter, pitch (m) -> {'value': d₂ (m), ...}.
    """
    v = d - 0.6495 * pitch
    return {'value': v, 'units': 'm', 'inputs': {'d': d, 'pitch': pitch},
            'formula': 'd2 = d - 0.6495 P', 'basis': BASIS['iso68']}


def tensile_stress_area(d, pitch):
    """Tensile stress area of an ISO metric thread.

    A_s = π/4·(d − 0.9382·P)²   [ISO 898-1; the mean of d₂ and d₃]
    d (m), pitch (m) -> {'value': A_s (m²), ...}.
    M3 × 0.5 → 5.03 mm², M5 × 0.8 → 14.2 mm².
    """
    v = PI / 4.0 * (d - 0.9382 * pitch) ** 2
    return {'value': v, 'units': 'm^2', 'inputs': {'d': d, 'pitch': pitch},
            'formula': 'As = pi/4 (d - 0.9382 P)^2', 'basis': BASIS['iso898']}


def mean_bearing_diameter(head_bearing_diameter, hole_diameter):
    """Mean diameter of the head (or nut) bearing annulus — the friction
    radius arm of the head term.

    D_m = (d_w + D_h)/2   [VDI 2230-1 D_Km]
    d_w (m) outer diameter of the head's bearing face, D_h (m) the
    clearance-hole diameter (inner edge of the annulus) -> {'value': D_m (m)}.
    """
    v = (head_bearing_diameter + hole_diameter) / 2.0
    return {'value': v, 'units': 'm',
            'inputs': {'head_bearing_diameter': head_bearing_diameter,
                       'hole_diameter': hole_diameter},
            'formula': 'Dm = (dw + Dh)/2', 'basis': BASIS['vdi2230'] + ' D_Km'}


def _torque_coeffs(d, pitch, mu_thread, mu_head, d_m):
    d2 = pitch_diameter(d, pitch)['value']
    return d2, K_PITCH * pitch, K_THREAD * mu_thread * d2, mu_head * d_m / 2.0


def torque_from_preload(preload, d, pitch, mu_thread, mu_head, d_m):
    """Tightening torque that produces `preload`, split into where it goes.

    T = F·(0.159·P + 0.577·μ_th·d₂ + μ_head·D_m/2)   [ISO 16047 / VDI 2230]
      pitch term  F·0.159·P           — the work that stretches the joint
      thread term F·0.577·μ_th·d₂     — friction on the 60° flanks
      head term   F·μ_head·D_m/2      — friction under the head
    preload F (N), d, pitch, d_m (m), μ (–). D_m from
    `mean_bearing_diameter`. -> {'value': T (N·m), 'terms': {...} (N·m)}.
    """
    d2, kp, kt, kh = _torque_coeffs(d, pitch, mu_thread, mu_head, d_m)
    terms = {'pitch': preload * kp, 'thread_friction': preload * kt,
             'head_friction': preload * kh}
    total = terms['pitch'] + terms['thread_friction'] + terms['head_friction']
    return {'value': total, 'units': 'N*m', 'terms': terms,
            'shares': {k: (v / total if total else 0.0) for k, v in terms.items()},
            'd2': d2,
            'inputs': {'preload': preload, 'd': d, 'pitch': pitch,
                       'mu_thread': mu_thread, 'mu_head': mu_head, 'd_m': d_m},
            'formula': 'T = F (0.159 P + 0.577 mu_th d2 + mu_head Dm/2)',
            'basis': BASIS['iso16047']}


def preload_from_torque(torque, d, pitch, mu_thread, mu_head, d_m):
    """Preload produced by a tightening torque — the inverse of
    `torque_from_preload`.

    F = T / (0.159·P + 0.577·μ_th·d₂ + μ_head·D_m/2)   [ISO 16047 / VDI 2230]
    torque T (N·m), d, pitch, d_m (m), μ (–) -> {'value': F (N)}.
    """
    d2, kp, kt, kh = _torque_coeffs(d, pitch, mu_thread, mu_head, d_m)
    k = kp + kt + kh
    return {'value': torque / k, 'units': 'N', 'd2': d2,
            'lever_m': k, 'lever_terms': {'pitch': kp, 'thread_friction': kt,
                                          'head_friction': kh},
            'inputs': {'torque': torque, 'd': d, 'pitch': pitch,
                       'mu_thread': mu_thread, 'mu_head': mu_head, 'd_m': d_m},
            'formula': 'F = T / (0.159 P + 0.577 mu_th d2 + mu_head Dm/2)',
            'basis': BASIS['iso16047']}


def preload_range(preload_max, scatter_factor, scatter_basis):
    """Preload range from a tightening scatter factor.

    F_min = F_max / α_A   [VDI 2230-1 R1, α_A = F_max/F_min]
    preload_max (N), scatter_factor α_A (–, ≥ 1), scatter_basis — the
    citation or measurement behind α_A (a torque driver's stated
    accuracy, a hand-tightening allowance …). There is NO default α:
    None or an empty basis is refused by name.
    -> {'status': 'evaluated'|'not-evaluated', 'f_min', 'f_max' (N)}.
    """
    inputs = {'preload_max': preload_max, 'scatter_factor': scatter_factor,
              'scatter_basis': scatter_basis}
    miss = _missing(preload_max=preload_max, scatter_factor=scatter_factor,
                    scatter_basis=scatter_basis or None)
    out = {'inputs': inputs, 'formula': 'F_min = F_max / alpha',
           'basis': BASIS['vdi2230'] + ' R1 tightening factor', 'units': 'N'}
    if miss:
        return dict(out, status='not-evaluated', missing=miss, f_min=None,
                    f_max=preload_max, why='missing input: ' + ', '.join(miss))
    if scatter_factor < 1.0:
        return dict(out, status='not-evaluated', missing=[], f_min=None,
                    f_max=preload_max,
                    why=f'scatter factor {scatter_factor} < 1 is not a scatter')
    return dict(out, status='evaluated', missing=[], f_max=preload_max,
                f_min=preload_max / scatter_factor,
                scatter_basis=scatter_basis)


# ---------------------------------------------------------------------------
# F2 — stiffness

def screw_stiffness(e_modulus, d, pitch, shank_length, thread_length):
    """Axial stiffness of the screw between head and engaged thread.

    1/k_b = l_d/(E·A_d) + l_t/(E·A_t)   [Shigley eq. 8-17]
    A_d = π/4·d² the unthreaded shank, A_t = A_s the tensile stress area
    of the threaded length in the grip (`tensile_stress_area`).
    e_modulus E (Pa), d, pitch, shank_length l_d, thread_length l_t (m)
    — both lengths are the parts INSIDE the grip; either may be 0.
    -> {'value': k_b (N/m)}.
    """
    a_d = PI / 4.0 * d ** 2
    a_t = tensile_stress_area(d, pitch)['value']
    compliance = shank_length / (e_modulus * a_d) + thread_length / (e_modulus * a_t)
    return {'value': 1.0 / compliance, 'units': 'N/m', 'a_d': a_d, 'a_t': a_t,
            'inputs': {'e_modulus': e_modulus, 'd': d, 'pitch': pitch,
                       'shank_length': shank_length, 'thread_length': thread_length},
            'formula': '1/kb = ld/(E Ad) + lt/(E At), Ad = pi d^2/4, At = As',
            'basis': BASIS['shigley_bolt']}


def frustum_stiffness(e_modulus, thickness, small_diameter, d, half_angle_deg):
    """Stiffness of ONE pressure-cone frustum of a clamped member.

    k = π·E·d·tan α / ln[ (2t·tan α + D − d)(D + d) / ((2t·tan α + D + d)(D − d)) ]
                                                       [Shigley eq. 8-20]
    e_modulus E (Pa), thickness t (m), small_diameter D (m) the cone's
    diameter at its narrow face (the head bearing diameter at the
    head), d (m) the bolt diameter as Shigley uses it (the hole is
    taken as d), half_angle_deg α (deg; Shigley recommends 30°).
    -> {'value': k (N/m)}.
    """
    ta = math.tan(math.radians(half_angle_deg))
    num = (2 * thickness * ta + small_diameter - d) * (small_diameter + d)
    den = (2 * thickness * ta + small_diameter + d) * (small_diameter - d)
    k = PI * e_modulus * d * ta / math.log(num / den)
    return {'value': k, 'units': 'N/m',
            'inputs': {'e_modulus': e_modulus, 'thickness': thickness,
                       'small_diameter': small_diameter, 'd': d,
                       'half_angle_deg': half_angle_deg},
            'formula': 'k = pi E d tan(a) / ln[(2t tan a + D - d)(D + d) / '
                       '((2t tan a + D + d)(D - d))]',
            'basis': BASIS['shigley_frustum']}


def clamped_stiffness(layers, d, head_bearing_diameter, far_bearing_diameter=None,
                      half_angle_deg=30.0):
    """Clamped-part stiffness k_c by the pressure-cone (frustum) method.

    [Shigley §8-5, eq. 8-20 per frustum, frusta in series]
    Two cones, one from each bearing face, widen at α and meet at the
    grip mid-plane. Each layer is cut where it crosses a cone or the
    mid-plane; each piece is a frustum (`frustum_stiffness`) and all
    pieces add in series: 1/k_c = Σ 1/k_i.

    layers  [(thickness t (m), E (Pa)), …] from the head side down;
            grip l = Σ t.  For a screw into a TAPPED part, pass the
            tapped part's effective thickness as its layer (Shigley
            uses h + t₂/2 or h + d/2 for the grip — the caller's choice,
            stated on its result).
    d       bolt diameter (m), Shigley's d (hole taken as d).
    head_bearing_diameter  D at the head face (m); far_bearing_diameter
            D at the nut / washer face (m), = head if None.
    half_angle_deg  α in degrees (Shigley's 30°: an INPUT, the usual one).

    Assumptions (Shigley): linear elastic layers bonded at the faces,
    the cone carries all the clamp load, uniform pressure across each
    cone section, hole diameter ≈ d, the parts extend beyond the cone
    (no edge effect). -> {'value': k_c (N/m), 'pieces': [...]}.
    """
    grip = sum(t for t, _ in layers)
    half = grip / 2.0
    d_far = head_bearing_diameter if far_bearing_diameter is None else far_bearing_diameter
    ta = math.tan(math.radians(half_angle_deg))
    pieces, compliance, z = [], 0.0, 0.0
    for i, (t, e) in enumerate(layers):
        z0, z1 = z, z + t
        z = z1
        cuts = [(z0, min(z1, half), 'head')] if z0 < half else []
        if z1 > half:
            cuts.append((max(z0, half), z1, 'far'))
        for a, b, cone in cuts:
            if b - a <= 0:
                continue
            if cone == 'head':          # distance from the head face to the narrow end
                dist, base = a, head_bearing_diameter
            else:                       # cone from the far face, narrow end nearest it
                dist, base = grip - b, d_far
            small = base + 2 * dist * ta
            k = frustum_stiffness(e, b - a, small, d, half_angle_deg)['value']
            compliance += 1.0 / k
            pieces.append({'layer': i, 'cone': cone, 'from': a, 'to': b,
                           'thickness': b - a, 'small_diameter': small,
                           'e_modulus': e, 'k': k})
    return {'value': 1.0 / compliance, 'units': 'N/m', 'grip': grip,
            'pieces': pieces,
            'inputs': {'layers': [list(x) for x in layers], 'd': d,
                       'head_bearing_diameter': head_bearing_diameter,
                       'far_bearing_diameter': d_far,
                       'half_angle_deg': half_angle_deg},
            'formula': '1/kc = sum 1/k_i, k_i Shigley eq. 8-20 frustum',
            'basis': BASIS['shigley_frustum'],
            'assumptions': ['linear elastic', 'cone carries all clamp load',
                            'hole diameter taken as d',
                            'members extend beyond the cone']}


def load_factor(k_b, k_c):
    """Share of an external axial load taken by the screw.

    Φ = k_b/(k_b + k_c)   [Shigley eq. 8-24 joint constant C;
                          VDI 2230 Φ with load introduction at the heads]
    k_b, k_c (N/m) -> {'value': Φ (–)}.
    """
    return {'value': k_b / (k_b + k_c), 'units': '-',
            'inputs': {'k_b': k_b, 'k_c': k_c},
            'formula': 'Phi = kb/(kb + kc)', 'basis': BASIS['shigley_C']}


def series_stiffness(k_b, k_c):
    """Tightening stiffness seen by the turning screw: the screw stretches
    and the parts compress under the same force, so the springs are in series.

    k_s = k_b·k_c/(k_b + k_c)   (N/m in, N/m out)
    """
    return {'value': k_b * k_c / (k_b + k_c), 'units': 'N/m',
            'inputs': {'k_b': k_b, 'k_c': k_c},
            'formula': 'ks = kb kc/(kb + kc)',
            'basis': 'springs in series; ' + BASIS['shigley_C']}


# ---------------------------------------------------------------------------
# F2 — the five joint checks

def check_screw_tension(preload_max, stress_area, proof_stress, phi=None,
                        external_tension=None):
    """(1) Screw tension against proof stress.

    σ = (F_max + Φ·F_ext)/A_s ≤ S_p   [Shigley §8-9 proof strength;
                                       ISO 898-1 proof stress]
    preload_max F_max (N), stress_area A_s (m²), proof_stress S_p (Pa),
    phi Φ (–) and external_tension F_ext (N) optional together: without
    them the check is the as-tightened state. Axial tension only —
    torsion during tightening (VDI 2230 R8 von Mises) is NOT included,
    which is unconservative while the wrench is on.
    demand/capacity in Pa.
    """
    inputs = {'preload_max': preload_max, 'stress_area': stress_area,
              'proof_stress': proof_stress, 'phi': phi,
              'external_tension': external_tension}
    formula = 'sigma = (F_max + Phi F_ext)/As <= Sp'
    basis = "proof stress ISO 898-1 / ISO 3506-1 (input); Shigley's MED 10th ed. §8-9"
    miss = _missing(preload_max=preload_max, stress_area=stress_area,
                    proof_stress=proof_stress)
    if external_tension is not None and phi is None:
        miss.append('phi')
    if miss:
        return _not_evaluated('screw-tension', miss, inputs, formula, basis)
    added = phi * external_tension if external_tension is not None else 0.0
    sigma = (preload_max + added) / stress_area
    return _graded('screw-tension', sigma, proof_stress, inputs, formula, basis, 'Pa',
                   screw_force=preload_max + added, added_screw_load=added,
                   state='service' if external_tension is not None else 'as-tightened')


def check_screw_tension_tightening(preload_max, d, pitch, mu_thread, limit_stress,
                                   k_tau=1.0):
    """(1b) Screw tension WHILE TIGHTENING: axial stress plus the torsion
    the thread friction puts into the shank, combined by von Mises.

    σ_M  = F_max / A_s                       A_s = π/4·d₀², d₀ = d − 0.9382·P
    M_G  = F_max·(0.159·P + 0.577·μ_th·d₂)   the thread share of the
                                             ISO 16047 torque (no head term:
                                             head friction does not twist the shank)
    τ_M  = M_G / W_p,  W_p = π·d₀³/16
    σ_red = √(σ_M² + 3·(k_τ·τ_M)²) ≤ limit   [VDI 2230-1:2015 R8, assembly state]

    preload_max F_max (N), d, pitch (m), mu_thread μ_th (–), limit_stress
    (Pa) — the screw's limit, an INPUT (a property-class proof stress or
    R_p0.2; VDI itself uses ν·R_p0.2 with ν = 0.9, the caller states which),
    k_tau (–) the share of the torsion still in the shank: 1 while the
    wrench is on (VDI: 0.5 in service after relaxation — an input).
    σ_red is linear in F, so `preload_limit` = the F_max at which σ_red =
    limit, i.e. limit / (σ_red / F). demand/capacity in Pa.
    """
    inputs = {'preload_max': preload_max, 'd': d, 'pitch': pitch,
              'mu_thread': mu_thread, 'limit_stress': limit_stress, 'k_tau': k_tau}
    formula = ('sigma_red = sqrt((F/As)^2 + 3 (k_tau F (0.159 P + 0.577 mu_th d2) / '
               '(pi d0^3/16))^2) <= limit, d0 = d - 0.9382 P')
    basis = BASIS['vdi2230_red'] + '; limit = proof stress ISO 898-1 / ISO 3506-1 (input)'
    miss = _missing(preload_max=preload_max, d=d, pitch=pitch, mu_thread=mu_thread,
                    limit_stress=limit_stress, k_tau=k_tau)
    if miss:
        return _not_evaluated('screw-tension-tightening', miss, inputs, formula, basis)
    d0 = d - 0.9382 * pitch
    a_s = PI / 4.0 * d0 ** 2
    w_p = PI * d0 ** 3 / 16.0
    d2 = pitch_diameter(d, pitch)['value']
    lever = K_PITCH * pitch + K_THREAD * mu_thread * d2       # M_G / F (m)
    per_n = math.sqrt((1.0 / a_s) ** 2 + 3.0 * (k_tau * lever / w_p) ** 2)   # Pa per N
    sigma = preload_max / a_s
    tau = preload_max * lever / w_p
    red = preload_max * per_n
    return _graded('screw-tension-tightening', red, limit_stress, inputs, formula, basis, 'Pa',
                   sigma_axial=sigma, tau_torsion=tau, thread_torque=preload_max * lever,
                   stress_area=a_s, polar_modulus=w_p, stress_diameter=d0,
                   preload_limit=limit_stress / per_n, state='tightening')


def thread_strip_area(d, pitch, engaged_length):
    """Shear area of the INTERNAL (tapped) thread at the major diameter.

    A_n = π·n·L_e·d·[1/(2n) + 0.57735·(d − D₂)]   [Machinery's Handbook]
    with n = 1/P threads per metre and, on the basic profile, D₂ = d₂ =
    d − 0.6495·P, which reduces to A_n = 0.875·π·d·L_e
    (½ + 0.57735·0.6495 = 0.875). Basic dimensions: the tolerance-class
    form (d_min, D₂,max) gives a somewhat smaller area.
    d, pitch, engaged_length L_e (m) -> {'value': A_n (m²)}.
    """
    n = 1.0 / pitch
    d2 = pitch_diameter(d, pitch)['value']
    a = PI * n * engaged_length * d * (1.0 / (2 * n) + TAN30 * (d - d2))
    return {'value': a, 'units': 'm^2',
            'inputs': {'d': d, 'pitch': pitch, 'engaged_length': engaged_length},
            'formula': 'An = pi n Le d [1/(2n) + 0.57735 (d - D2)] (= 0.875 pi d Le basic)',
            'basis': BASIS['mh_strip']}


def check_thread_strip(screw_force, d, pitch, engaged_length, shear_strength):
    """(2) Stripping of the tapped (internal) thread.

    τ = F / A_n ≤ τ_u   with A_n from `thread_strip_area` [Machinery's Handbook]
    screw_force F (N) — the largest screw force (F_max, or F_max + Φ·F_ext);
    d, pitch, engaged_length (m); shear_strength τ_u (Pa) of the TAPPED
    material (an input — for printed plastic it is the printed condition's
    value, there is no default). demand/capacity in N (F against τ_u·A_n).
    """
    inputs = {'screw_force': screw_force, 'd': d, 'pitch': pitch,
              'engaged_length': engaged_length, 'shear_strength': shear_strength}
    formula = 'F <= tau_u An, An = pi n Le d [1/(2n) + 0.57735 (d - D2)]'
    basis = BASIS['mh_strip']
    miss = _missing(screw_force=screw_force, d=d, pitch=pitch,
                    engaged_length=engaged_length, shear_strength=shear_strength)
    if miss:
        return _not_evaluated('thread-strip', miss, inputs, formula, basis)
    a_n = thread_strip_area(d, pitch, engaged_length)['value']
    return _graded('thread-strip', screw_force, shear_strength * a_n, inputs, formula,
                   basis, 'N', shear_area=a_n, shear_stress=screw_force / a_n)


def check_head_bearing(screw_force, head_bearing_diameter, hole_diameter,
                       limit_pressure):
    """(3) Bearing (surface) pressure under the head.

    p = F / A_p,  A_p = π/4·(d_w² − D_h²)  ≤ p_G   [VDI 2230-1 R7]
    screw_force F (N), head_bearing_diameter d_w (m), hole_diameter D_h
    (m), limit_pressure p_G (Pa) — the clamped material's limiting
    surface / compressive pressure (an input). demand/capacity in Pa.
    """
    inputs = {'screw_force': screw_force, 'head_bearing_diameter': head_bearing_diameter,
              'hole_diameter': hole_diameter, 'limit_pressure': limit_pressure}
    formula = 'p = F / (pi/4 (dw^2 - Dh^2)) <= pG'
    basis = BASIS['vdi2230'] + ' R7 surface pressure'
    miss = _missing(screw_force=screw_force, head_bearing_diameter=head_bearing_diameter,
                    hole_diameter=hole_diameter, limit_pressure=limit_pressure)
    if miss:
        return _not_evaluated('head-bearing', miss, inputs, formula, basis)
    a_p = PI / 4.0 * (head_bearing_diameter ** 2 - hole_diameter ** 2)
    if a_p <= 0:
        return _not_evaluated('head-bearing', [], inputs, formula, basis,
                              why='head bearing diameter not larger than the hole')
    return _graded('head-bearing', screw_force / a_p, limit_pressure, inputs, formula,
                   basis, 'Pa', bearing_area=a_p)


def check_slip(preload_min, mu_interface, n_interfaces, shear_load):
    """(4) Slip of the clamped interfaces.

    μ·F_min·q ≥ F_Q   [VDI 2230-1 R9]
    preload_min F_min (N), mu_interface μ (–) of the faying surfaces (an
    input), n_interfaces q (count of slip planes), shear_load F_Q (N).
    demand/capacity in N.
    """
    inputs = {'preload_min': preload_min, 'mu_interface': mu_interface,
              'n_interfaces': n_interfaces, 'shear_load': shear_load}
    formula = 'mu F_min q >= F_Q'
    basis = BASIS['vdi2230'] + ' R9 slip'
    miss = _missing(preload_min=preload_min, mu_interface=mu_interface,
                    n_interfaces=n_interfaces, shear_load=shear_load)
    if miss:
        return _not_evaluated('slip', miss, inputs, formula, basis)
    return _graded('slip', shear_load, mu_interface * preload_min * n_interfaces,
                   inputs, formula, basis, 'N')


def check_separation(preload_min, phi, external_tension):
    """(5) Separation (opening) of the joint under an external tension.

    F_min ≥ (1 − Φ)·F_ext   — the clamp load lost by the parts;
    added screw load ΔF_s = Φ·F_ext   [Shigley eq. 8-24/8-25;
    VDI 2230 R8 with load introduction at the heads, n = 1]
    preload_min F_min (N), phi Φ (–), external_tension F_ext (N).
    demand/capacity in N; `residual_clamp` = F_min − (1 − Φ)·F_ext.
    """
    inputs = {'preload_min': preload_min, 'phi': phi,
              'external_tension': external_tension}
    formula = 'F_min >= (1 - Phi) F_ext; dF_screw = Phi F_ext'
    basis = BASIS['shigley_C'] + '; ' + BASIS['vdi2230'] + ' R8 (n = 1)'
    miss = _missing(preload_min=preload_min, phi=phi, external_tension=external_tension)
    if miss:
        return _not_evaluated('separation', miss, inputs, formula, basis)
    lost = (1.0 - phi) * external_tension
    return _graded('separation', lost, preload_min, inputs, formula, basis, 'N',
                   added_screw_load=phi * external_tension,
                   residual_clamp=preload_min - lost)


# ---------------------------------------------------------------------------
# F3 — the tightening run

def run_in_turns(engaged_length, pitch):
    """Turns to run a screw in before it seats: n = L_e / P.

    engaged_length L_e (m), pitch P (m) -> {'value': n (turns),
    'angle': 2π·n (rad)}.
    """
    n = engaged_length / pitch
    return {'value': n, 'units': 'turns', 'angle': 2 * PI * n,
            'inputs': {'engaged_length': engaged_length, 'pitch': pitch},
            'formula': 'n = Le / P', 'basis': 'one pitch of advance per turn'}


def tightening_run(d, pitch, mu_thread, mu_head, d_m, k_b, k_c, engaged_length,
                   snug_preload, target_preload=None, target_angle=None,
                   n_run_in=8, n_tighten=20):
    """Torque-angle run, for playback: run in, then tighten from snug.

    Run-in: from first engagement the screw advances one pitch per turn
    for n = L_e/P turns (`run_in_turns`) with NO preload; prevailing
    (running) torque is not modelled (free-running thread), so torque 0.
    Tightening from snug, angle θ past snug (rad):
      advance  δ = P·θ/(2π)
      preload  F = F_snug + k_s·δ,  k_s = k_b·k_c/(k_b + k_c)   (series springs)
      torque   T(F) = F·(0.159·P + 0.577·μ_th·d₂ + μ_head·D_m/2)  [ISO 16047]
    so F rises linearly with θ at slope k_s·P/(2π).

    d, pitch, d_m, engaged_length (m); μ (–); k_b, k_c (N/m);
    snug_preload F_snug (N, the preload at the snug point — an input,
    0 for a run that starts at first contact); stop at target_preload
    (N) or target_angle (rad past snug) — exactly one is required.
    -> {'states': [{'phase', 'angle' (rad, from first engagement),
    'angle_past_snug' (rad), 'advance' (m, total), 'preload' (N),
    'torque' (N·m)}], 'turns_run_in', 'turns_tighten', ...}.
    """
    if (target_preload is None) == (target_angle is None):
        return {'status': 'not-evaluated',
                'missing': ['target_preload or target_angle'],
                'why': 'give exactly one of target_preload, target_angle',
                'states': []}
    ks = series_stiffness(k_b, k_c)['value']
    slope = ks * pitch / (2 * PI)                # N per rad past snug
    theta_end = target_angle if target_angle is not None else \
        max(target_preload - snug_preload, 0.0) / slope
    run_in = run_in_turns(engaged_length, pitch)
    a_run = run_in['angle']
    states = []
    for i in range(n_run_in + 1):
        a = a_run * i / n_run_in
        states.append({'phase': 'run-in', 'angle': a, 'angle_past_snug': 0.0,
                       'advance': pitch * a / (2 * PI), 'preload': 0.0, 'torque': 0.0})
    for i in range(1, n_tighten + 1):
        th = theta_end * i / n_tighten
        f = snug_preload + slope * th
        t = torque_from_preload(f, d, pitch, mu_thread, mu_head, d_m)['value']
        states.append({'phase': 'tighten', 'angle': a_run + th, 'angle_past_snug': th,
                       'advance': pitch * (a_run + th) / (2 * PI),
                       'preload': f, 'torque': t})
    return {'status': 'evaluated', 'missing': [], 'states': states,
            'turns_run_in': run_in['value'], 'turns_tighten': theta_end / (2 * PI),
            'angle_past_snug': theta_end, 'series_stiffness': ks,
            'preload_per_rad': slope,
            'units': {'angle': 'rad', 'advance': 'm', 'preload': 'N', 'torque': 'N*m'},
            'inputs': {'d': d, 'pitch': pitch, 'mu_thread': mu_thread,
                       'mu_head': mu_head, 'd_m': d_m, 'k_b': k_b, 'k_c': k_c,
                       'engaged_length': engaged_length, 'snug_preload': snug_preload,
                       'target_preload': target_preload, 'target_angle': target_angle},
            'formula': 'F = F_snug + ks P theta/(2 pi); T = F (0.159 P + 0.577 mu_th '
                       'd2 + mu_head Dm/2); n_run_in = Le/P',
            'basis': 'series springs (Shigley §8-7) + ' + BASIS['iso16047'],
            'limits': ['running torque before snug not modelled',
                       'linear elastic to the end, no yield',
                       'no embedding or relaxation (F4)'],
            'engine_version': ENGINE_VERSION}
