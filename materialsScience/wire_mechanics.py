"""
@module materialsScience.wire_mechanics

Mechanics of enamelled round copper wire while it is wound and formed (arc swa, "wire behaviour physics"): tension,
friction over formed corners (capstan), elastic-plastic bending and springback, the winding pressure the turns put on
the printed tube / half shells, and the minimum bend radius. Pure functions; every value carries its source.

Sources (copies + text extractions in the swa scratchpad wire/ and cu/; to be re-homed with the citation rows)
  ELEK-DS   Elektrisola "Technical data for enamelled copper wire based on IEC 60317" datasheet: column
            "Max. Winding Tension" (cN) per nominal diameter (rows 0.100 .. 0.500 mm transcribed below).
  SHW       SynFlex / Schwering & Hasse "SHWire - Die Welt des Lackdrahtes" 2019-02 (already cited by magnet_wire):
            Grade 1 0.355 / 0.500 mm "Dehnbarkeit und Haftung (Lackfilm rissfrei nach dem Wickeln):
            Dorndurchmesser" = 1 x d (mandrel winding, IEC 60851-3 test 8); "Reibungskoeffizient mu <= 0,140";
            "Bruchdehnung >= 27 / 28 %".
  NIST177   N.J. Simon, E.S. Drexler, R.P. Reed, "Properties of Copper and Copper Alloys at Cryogenic Temperatures",
            NIST Monograph 177 (1992), oxygen-free copper C10100-C10700 annealed:
            eq. (2-1) yield sigma_y = 18.6 + 112 g^-1/2 MPa (g grain size in um, 295 K, S.D. 11 MPa; 48 points,
            plate/bar/WIRE);  eq. (6-1) E = 137 - 1.27e-4 T^2 GPa (S.D. 2.5 GPa) -> 125.9 GPa at 295 K.
  MATWEB    MatWeb "Copper, Cu; Annealed" (print 2023-05-15): E 110 GPa, yield 33.3 MPa (cross-check, low E bound).
ASSUMED (labelled): the annealed magnet-wire grain size range GRAIN_UM (sets the yield range); copper elastic-
perfectly-plastic in bending (no hardening: overstates springback a little at large curvature, conservative for
spring-out); winding pressure: the strict thin-ring sum (no relaxation, wind ... line_load) and the operating
relaxation model wind_stack (copper rows and printed rings share every new row by hoop stiffness; the pack is taken
radially rigid, no pack radial modulus is cited; pack compliance would relieve inner members further).
"""
import math

SRC_ELEK_DS = 'Elektrisola enamelled Cu wire datasheet (IEC 60317 based), column Max. Winding Tension'
SRC_SHW = 'SynFlex SHWire brochure 2019-02 (Grade 1 0.355 / 0.500 mm data tables)'
SRC_NIST = 'NIST Monograph 177 (1992) OF copper annealed, eq. (2-1) yield and (6-1) modulus, 295 K'
SRC_MATWEB = 'MatWeb "Copper, Cu; Annealed" (2023-05-15 print)'

# nominal d (mm) -> max winding tension (cN), ELEK-DS, transcribed from the datasheet text (sizes 0.100..0.500 mm)
MAX_WINDING_TENSION_CN = {
    0.100: 75, 0.106: 83, 0.110: 88, 0.112: 91, 0.118: 99, 0.120: 102, 0.125: 110, 0.130: 118, 0.132: 121, 0.140: 133,
    0.150: 150, 0.160: 168, 0.170: 186, 0.180: 206, 0.190: 226, 0.200: 247, 0.212: 274, 0.224: 302, 0.236: 331,
    0.250: 366, 0.265: 406, 0.280: 448, 0.300: 507, 0.315: 553, 0.335: 618, 0.355: 687, 0.375: 759, 0.400: 854,
    0.425: 954, 0.450: 1060, 0.475: 1170, 0.500: 1287}

MANDREL_D_OVER_d = 1.0         # SHW: enamel crack-free wound on a mandrel of diameter 1 x d (0.355, 0.500 mm Grade 1)
MU_ENAMEL = 0.140              # SHW: enamel friction coefficient <= 0.140 (upper value: conservative for pulling)
E_CU_PA = (137.0 - 1.27e-4 * 295.0 ** 2) * 1e9     # NIST177 eq. (6-1) at 295 K: 125.9 GPa
E_CU_LOW_PA = 110e9            # MATWEB: low bound of the modulus range
GRAIN_UM = (5.0, 100.0)        # ASSUMED: annealed magnet-wire grain size range (sets the yield range below)


def yield_pa(grain_um):
    """NIST177 eq. (2-1): sigma_y = 18.6 + 112 / sqrt(g) MPa."""
    return (18.6 + 112.0 / math.sqrt(grain_um)) * 1e6


YIELD_RANGE_PA = (yield_pa(GRAIN_UM[1]), yield_pa(GRAIN_UM[0]))   # (29.8, 68.7) MPa


def min_bend_radius_m(d_m):
    """Smallest centreline bend radius proven by the mandrel test: mandrel 1 x d -> centreline radius (D + d) / 2 = d.
    Cited for 0.355 / 0.500 mm; for other sizes the outer-fibre strain d / (2 R) is the same at R = d (geometric
    similarity), so the same ratio is used (labelled)."""
    return (MANDREL_D_OVER_d * d_m + d_m) / 2


def max_winding_tension_n(d_m):
    """ELEK-DS max winding tension in N, or None when the size is not in the transcribed rows (REFUSED, no
    interpolation)."""
    key = round(d_m * 1e3, 3)
    v = MAX_WINDING_TENSION_CN.get(key)
    return None if v is None else v / 100.0


def area_m2(d_m):
    return math.pi * d_m ** 2 / 4


def moment(kappa, d_m, E=E_CU_PA, sy=YIELD_RANGE_PA[1]):
    """Bending moment of a round elastic-perfectly-plastic section at curvature kappa (1/m)."""
    a = d_m / 2
    if kappa <= 0:
        return 0.0
    c = sy / (E * kappa)               # elastic core half-depth
    n = 400
    h = 2 * a / n
    s = 0.0
    for i in range(n + 1):
        y = -a + i * h
        w = 2 * math.sqrt(max(0.0, a * a - y * y))
        sig = E * kappa * y if abs(y) < c else math.copysign(sy, y)
        s += (1 if i in (0, n) else (4 if i % 2 else 2)) * sig * y * w
    return s * h / 3


def springback(kappa, d_m, E=E_CU_PA, sy=YIELD_RANGE_PA[1]):
    """Curvature recovered on release: M(kappa) / (E I). Elastic if kappa <= kappa_y = 2 sy / (E d)."""
    I = math.pi * d_m ** 4 / 64
    return moment(kappa, d_m, E, sy) / (E * I)


def springback_range(kappa, d_m):
    """(smallest, largest) springback over the cited modulus and the assumed grain-size yield range."""
    vals = [springback(kappa, d_m, E, sy) for E in (E_CU_PA, E_CU_LOW_PA) for sy in YIELD_RANGE_PA]
    return min(vals), max(vals)


def overbend_radius(R_target, d_m, sy=None):
    """Radius to form so the bend relaxes to R_target on release (forming tool radius for the centreline).
    Uses the mid yield; returns (R_form, (R_free_low, R_free_high)) where R_free_* are the released radii over the
    whole springback range."""
    sy = sy or sum(YIELD_RANGE_PA) / 2
    k_t = 1.0 / R_target
    k = k_t
    for _ in range(30):                     # kappa_form - springback(kappa_form) = kappa_target
        k = k_t + springback(k, d_m, E_CU_PA, sy)
    lo, hi = springback_range(k, d_m)
    return 1.0 / k, (1.0 / (k - lo), 1.0 / (k - hi))


def total_turning(p):
    """Sum of |turning angles| along a polyline (rad): the wrap angle for the capstan equation."""
    tot = 0.0
    for i in range(1, len(p) - 1):
        u = [p[i][j] - p[i - 1][j] for j in range(3)]
        v = [p[i + 1][j] - p[i][j] for j in range(3)]
        nu, nv = math.sqrt(sum(x * x for x in u)), math.sqrt(sum(x * x for x in v))
        if nu < 1e-12 or nv < 1e-12:
            continue
        c = max(-1.0, min(1.0, sum(u[j] * v[j] for j in range(3)) / (nu * nv)))
        tot += math.acos(c)
    return tot


def capstan(T_hold, wrap_rad, mu=MU_ENAMEL):
    """Pull needed at one end to move the wire against T_hold at the other over wrap_rad (Euler-Eytelwein)."""
    return T_hold * math.exp(mu * wrap_rad)


def winding_pressure_line_load(layers_on):
    """Hoop line load (N/m of axial length) on the member under a set of wound layers, thin-ring sum with no
    relaxation: each radial row of turns at axial pitch OD adds T / OD (UPPER bound).
    layers_on: [(n_radial_rows, T_N, od_m)]."""
    return sum(n * T / od for n, T, od in layers_on)


def ring_buckling_pressure(E, t, r):
    """External pressure at which a long thin ring buckles (n = 2 mode): 3 E I / r^3, I = t^3 / 12 per unit length."""
    return E * t ** 3 / (4 * r ** 3)


def labels():
    return ['wire mechanics: max winding tension %s; mandrel 1 x d, mu <= %.3f (%s); copper E %.1f GPa (%s, low bound '
            '%.0f GPa %s), yield %.1f..%.1f MPa from grain size %g..%g um (ASSUMED range) in %s' % (
                SRC_ELEK_DS, MU_ENAMEL, SRC_SHW, E_CU_PA / 1e9, SRC_NIST, E_CU_LOW_PA / 1e9, SRC_MATWEB,
                YIELD_RANGE_PA[0] / 1e6, YIELD_RANGE_PA[1] / 1e6, GRAIN_UM[0], GRAIN_UM[1], SRC_NIST),
            'winding pressure: relaxation model (radially rigid pack, copper rows and printed rings share by hoop '
            'stiffness; no pack radial modulus cited) with the no-relaxation sum reported as the strict bound; '
            'elastic-perfectly-plastic bending (no hardening); PLA creep under the residual pressure not modelled']


def wind_stack(members, rows):
    """Winding with relaxation (core-compliance model): every radial row of turns is a thin copper ring of hoop
    stiffness k = E_cu (A_wire / OD) / r (N per m of axial length per m of radial displacement); printed members
    (tube, half shells) are thin rings in hoop compression with k = E t / r. The pack is taken RADIALLY RIGID (all
    members and laid rings move inward together: no pack compliance, which would relieve the inner members further,
    so this is the upper bound among elastic relaxation models). Laying a row at line load N0 moves everything in by
    du = N0 / sum(k): each member gains k du of compression, every ring already laid (and the new one) loses k du of
    tension; a ring cannot push (floor 0: a SLACK turn row, then it drops out of the stiffness).
    members: [{'name', 'k', 'layer_from'}] (a member exists once the layer it belongs under is reached);
    rows: [{'layer', 'r', 'N0', 'k'}] in winding order. -> {'members': {name: N}, 'rings': [N...], 'slack': [...]}"""
    Nm = {m['name']: 0.0 for m in members}
    rings = []
    for row in rows:
        act = [m for m in members if m['layer_from'] <= row['layer']]
        rings.append({'layer': row['layer'], 'r': row['r'], 'N': row['N0'], 'k': row['k']})
        # the new row's tension is shared out; repeat while some ring goes slack
        live = [x for x in rings if x['N'] > 0]
        excess = row['N0']
        # equilibrium of the increment: sum(member k) du = excess - sum(live ring k) du
        while True:
            ksum = sum(m['k'] for m in act) + sum(x['k'] for x in live)
            du = excess / ksum
            neg = [x for x in live if x is not rings[-1] and x['N'] - x['k'] * du < 0]
            if not neg:
                break
            # a ring that reaches zero stops pulling: take it to zero, re-share the rest
            x = min(neg, key=lambda y: y['N'] / y['k'])
            du0 = x['N'] / x['k']
            for m in act:
                Nm[m['name']] += m['k'] * du0
            for y in live:
                y['N'] -= y['k'] * du0
            excess -= ksum * du0
            x['N'] = 0.0
            live = [y for y in live if y['N'] > 0 or y is rings[-1]]
        for m in act:
            Nm[m['name']] += m['k'] * du
        for y in live:
            y['N'] -= y['k'] * du
    return {'members': Nm, 'rings': [x['N'] for x in rings], 'ring_layers': [x['layer'] for x in rings],
            'slack': [i for i, x in enumerate(rings) if x['N'] <= 1e-12]}


SRC_CREEP = ('O. Dogan, "Short-term Creep Behaviour of Different Polymers Used in Additive Manufacturing under Different '
             'Thermal and Loading Conditions", Strojniski vestnik - J. Mech. Eng. 68(2022)7-8, 451-460, '
             'DOI:10.5545/sv-jme.2022.191, CC BY 4.0: Fig. 4a/4b, printed PLA, ASTM D2990-17, 3 h')
CREEP_GAUGE_M = 0.025          # ASSUMED: elongation taken over the ASTM D638 Type IV gauge length (25 mm)
CREEP_TEST_S = 10800.0
# (temperature C, stress MPa) -> elongation (m) at the end of the 3 h test, READ OFF Fig. 4 (graph only, +-10 um),
# or 'rupture' (the text: PLA "breaks after a while" at 60 C - 10 MPa; 60 C - 20 MPa ruptures at once)
PLA_CREEP_3H = {(25, 10): 70e-6, (25, 20): 280e-6, (40, 10): 140e-6, (40, 20): 1850e-6,
                (60, 10): 'rupture', (60, 20): 'rupture'}


PLA_LOADED_MAX_C = 40.0        # highest tested temperature with no rupture / tertiary creep for printed PLA (Dogan 2022
                               # Fig. 4: 25 and 40 C held 3 h at 10 and 20 MPa; 60 C ruptured): the service limit for a
                               # PLA spool that carries winding load


def pla_creep_strain_3h(sigma_pa, temp_c=25):
    """Creep strain after 3 h at the next tested stress at or above sigma and the next tested temperature at or above
    temp_c (conservative bracket; no extrapolation): -> (strain or 'rupture' or None, (T, S) used)."""
    s = next((x for x in (10, 20) if sigma_pa <= x * 1e6 * (1 + 1e-9)), None)
    t = next((x for x in (25, 40, 60) if temp_c <= x), None)
    if s is None or t is None:
        return None, None
    v = PLA_CREEP_3H[(t, s)]
    return (v / CREEP_GAUGE_M if v != 'rupture' else v), (t, s)


CREEP_N_FINDLEY = 0.33         # Findley time exponent, Bertocco et al. Materials 15(10) 3509 (2022) Table 8, untreated
                               # 0 deg (0.26-0.36 over the set; from the fetched summary, not verbatim-checked)
SRC_RELAX = ('Bertocco et al., "Stress Relaxation Behavior of Additively Manufactured PLA", Materials 15(10) 3509 '
             '(2022), DOI 10.3390/ma15103509: 11-14 % stress decay in 500 s at room temperature')


def pla_creep_estimate(sigma_pa, temp_c=40):
    """Creep strain of printed PLA at a SUSTAINED stress: Dogan 2022's 3 h point at 10 MPa and the next tested
    temperature >= temp_c, linear in stress (low-stress viscoelastic: ASSUMED), times (t / 3 h)^n (Findley n,
    Bertocco 2022): an extrapolation far past the 3 h data, labelled."""
    t = next((x for x in (25, 40, 60) if temp_c <= x), None)
    v = PLA_CREEP_3H.get((t, 10)) if t else None
    if v is None or v == 'rupture':
        return {'strain': {}, 'basis': 'no non-rupture creep data at %s C' % temp_c}
    e3 = v / CREEP_GAUGE_M * sigma_pa / 10e6
    hours = {'1 day': 24.0, '1 month': 730.0, '1 year': 8760.0, '10 years': 87600.0}
    return {'strain': {k: e3 * (h / 3.0) ** CREEP_N_FINDLEY for k, h in hours.items()},
            'basis': 'Dogan 2022 3 h at %d C / 10 MPa, linear in stress, (t/3h)^%.2f Findley (Bertocco 2022): '
                     'EXTRAPOLATED' % (t, CREEP_N_FINDLEY)}
