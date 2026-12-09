"""
@module materialsScience.engines.winding_thermal

mpe-9 thermal (MULTIPHYSICS_ENGINE_PLAN.md, weave point W7 coil heating): a two-node thermal model of a solenoid
winding and the iron case around it, with every resistance and capacity DERIVED from the geometry and cited
properties (replaces the assumed one-node R_th / C_th of the demo).

Nodes
  W  the winding: copper + enamel + the matrix between the wires (air, or varnish if impregnated). Temperature = the
     volume MEAN winding temperature (what the resistance R(T) sees). The hot spot (the insulation limit applies to
     it) is reported from the same radial solution.
  C  the case: the iron frame parts (optional; an open core has none and its winding surface sees the air directly).

Paths (all derived; module tests check each against a hand value)
  1. inside the winding, radially, heat leaving through the OUTER face only (the inner face looks at the plunger
     across the bore gap; that path is neglected -> hotter, conservative). Uniform heat q in r_i..r_o, k_eff:
         T(r) - T_o = q/(4 k) (r_o^2 - r^2) - q r_i^2/(2 k) ln(r_o / r)
     R_mean = (volume mean of T - T_o) / P,  R_hot = (T(r_i) - T_o) / P,  P = q pi (r_o^2 - r_i^2) h.
     Axial conduction to the end faces is also neglected (conservative; on the demo it carries < 10 %).
  2. k_eff of the winding across the wires: wires (coated cylinders) in a matrix, Maxwell / Rayleigh for aligned
     cylinders, which is the Hashin-Shtrikman LOWER bound (exact for the coated-cylinder assemblage):
         k_eff = k_m [(k_i + k_m) + phi (k_i - k_m)] / [(k_i + k_m) - phi (k_i - k_m)]
     phi = N pi od^2 / 4 / window (od = wire over enamel); k_i of the enamelled wire by the same formula with
     f = (d / od)^2. Wire-to-wire contact raises the real value: this is the conservative bound.
  3. the gap between the winding and the case (air in the demo geometry): conduction ln(r2/r1) / (2 pi k h) in
     parallel with radiation between concentric cylinders, q = sigma (T1^4 - T2^4) A1 / (1/e1 + A1/A2 (1/e2 - 1)).
     Convection in the gap is checked off: the gap Rayleigh number must stay below 1000 (warned otherwise).
  4. case (or bare winding) to still air: natural convection, Churchill-Chu correlations (vertical plate, laminar form below Ra 1e9, for a
     vertical cylinder's side; horizontal cylinder for a horizontal one; Lloyd-Moran / Radziemska for the hot
     upper / lower end faces), air properties at the film temperature, plus radiation to surroundings at T_amb.
     No conduction into a mount (the real mount cools it: conservative).

Air (1 atm, dry): Sutherland's laws (White, Viscous Fluid Flow, Tables 1-2 / 1-3: mu0 = 1.716e-5 Pa s, S = 111 K;
k0 = 0.0241 W/m K, S = 194 K; T0 = 273 K), ideal gas with R = 287.05 J/kg K, cp = 1005 J/kg K, beta = 1/T. At 300 K
these give mu 1.847e-5 and k 0.02625 (Incropera Table A.4: 1.846e-5, 0.0263).

Solid properties: Incropera & DeWitt, Fundamentals of Heat and Mass Transfer, Table A.1 at 300 K, as listed in SOLIDS.
Emissivities and the enamel's conductivity are INPUTS with a source string; no defaults (they vary by an order of
magnitude with surface finish).
"""
import math

SIGMA = 5.670374419e-8      # W/m^2 K^4 (CODATA 2018, exact from h, c, k)
G = 9.80665                 # m/s^2 (standard gravity)
P_ATM = 101325.0
R_AIR = 287.05
CP_AIR = 1005.0

SOLIDS = {
    'copper': {'rho': 8933.0, 'cp': 385.0, 'k': 401.0,
               'source': 'Incropera & DeWitt Table A.1, pure copper at 300 K'},
    'aisi-1010': {'rho': 7832.0, 'cp': 434.0, 'k': 63.9,
                  'source': 'Incropera & DeWitt Table A.1, plain carbon steel AISI 1010 at 300 K'},
    'pure-iron': {'rho': 7870.0, 'cp': 447.0, 'k': 80.2,
                  'source': 'Incropera & DeWitt Table A.1, pure iron at 300 K'},
}


def air(temp_k):
    """Dry air at 1 atm (module docstring) -> {'rho', 'mu', 'k', 'cp', 'nu', 'alpha', 'Pr', 'beta'}."""
    t = float(temp_k)
    mu = 1.716e-5 * (t / 273.0) ** 1.5 * (273.0 + 111.0) / (t + 111.0)
    k = 0.0241 * (t / 273.0) ** 1.5 * (273.0 + 194.0) / (t + 194.0)
    rho = P_ATM / (R_AIR * t)
    nu = mu / rho
    alpha = k / (rho * CP_AIR)
    return {'rho': rho, 'mu': mu, 'k': k, 'cp': CP_AIR, 'nu': nu, 'alpha': alpha, 'Pr': nu / alpha, 'beta': 1.0 / t}


def maxwell_cylinders(k_matrix, k_incl, phi):
    """Transverse conductivity of aligned cylinders (volume fraction phi) in a matrix: Maxwell / Rayleigh, the
    Hashin-Shtrikman lower bound when k_incl > k_matrix."""
    if not (0 <= phi < 1):
        raise ValueError('volume fraction must be in [0, 1)')
    a, b = k_incl + k_matrix, k_incl - k_matrix
    return k_matrix * (a + phi * b) / (a - phi * b)


def winding_conductivity(turns, wire_d, wire_od, window_area, k_matrix, k_enamel, k_copper=SOLIDS['copper']['k']):
    """k_eff of the winding across the wires (module docstring, path 2) -> (k_eff, fill phi, k of one wire)."""
    if not (0 < wire_d <= wire_od):
        raise ValueError('need 0 < wire_d <= wire_od')
    phi = turns * math.pi * wire_od ** 2 / 4.0 / window_area
    if phi >= math.pi / (2 * math.sqrt(3)):
        raise ValueError('fill %.3f exceeds hexagonal packing (0.907): the winding does not fit its window' % phi)
    k_wire = maxwell_cylinders(k_enamel, k_copper, (wire_d / wire_od) ** 2)
    return maxwell_cylinders(k_matrix, k_wire, phi), phi, k_wire


def radial_winding_resistances(r_i, r_o, height, k):
    """Uniform heat in the annulus, out through r_o only (module docstring, path 1) -> (R_mean, R_hot) in K/W."""
    if not (0 <= r_i < r_o and height > 0 and k > 0):
        raise ValueError('need 0 <= r_i < r_o, height > 0, k > 0')
    area = math.pi * (r_o ** 2 - r_i ** 2)
    q = 1.0 / (area * height)                       # per watt
    # volume mean of q/(4k)(r_o^2 - r^2) - q r_i^2/(2k) ln(r_o/r), weight 2 pi r dr / area (closed form)
    m1 = (r_o ** 2 - 0.5 * (r_o ** 2 + r_i ** 2))                       # mean of (r_o^2 - r^2)
    # mean of ln(r_o / r): integral r ln(r_o/r) dr = [r^2/2 ln(r_o/r) + r^2/4] from r_i to r_o
    lnm = ((r_o ** 2 / 4.0) - (r_i ** 2 / 2.0 * math.log(r_o / r_i) + r_i ** 2 / 4.0)) * 2.0 / (r_o ** 2 - r_i ** 2) \
        if r_i > 0 else 0.5
    r_mean = q / (4 * k) * m1 - q * r_i ** 2 / (2 * k) * (lnm if r_i > 0 else 0.0)
    r_hot = q / (4 * k) * (r_o ** 2 - r_i ** 2) - (q * r_i ** 2 / (2 * k) * math.log(r_o / r_i) if r_i > 0 else 0.0)
    return r_mean, r_hot


def layered_radial_resistances(layers, height, n_sub=400):
    """mpe-17 concentric spools: 1-D radial conduction through concentric annular LAYERS, inner face adiabatic, heat
    out through the outermost face only (as path 1). layers (inner to outer, contiguous):
        [{'r0', 'r1', 'k' (W/m K), 'p_frac' (share of the heat generated in this layer, 0 for passive layers:
          printed shell walls, epoxy, air)}]
    In a layer with uniform heat q (W/m^3) and Q_in the heat generated inside r0, the outward flow at r is
    Q(r) = Q_in + q pi (r^2 - r0^2) h, so (exact, per layer):
        T(r) = T(r1) + (Q_in - q pi r0^2 h) / (2 pi k h) ln(r1 / r) + q (r1^2 - r^2) / (4 k)
    -> (R_mean, R_hot, profile): R_mean = heat-weighted mean rise per watt over the heated layers (the winding
    node's temperature under fixed heat shares), R_hot = the largest rise per watt (the hot spot), profile = [(r, T)]
    per watt. With one heated layer this is radial_winding_resistances exactly."""
    lay = sorted(layers, key=lambda L: L['r0'])
    for a, b in zip(lay[:-1], lay[1:]):
        if abs(a['r1'] - b['r0']) > 1e-12:
            raise ValueError('layers must be contiguous: %g != %g' % (a['r1'], b['r0']))
    tot = sum(L['p_frac'] for L in lay)
    if not tot > 0:
        raise ValueError('no heated layer')
    q_in, info = 0.0, []
    for L in lay:
        if not (L['r1'] > L['r0'] >= 0 and L['k'] > 0):
            raise ValueError('layer needs 0 <= r0 < r1, k > 0')
        p = L['p_frac'] / tot
        vol = math.pi * (L['r1'] ** 2 - L['r0'] ** 2) * height
        info.append((L, p / vol, q_in))
        q_in += p
    t_out, prof = 0.0, []
    sums, rmax = 0.0, 0.0
    for L, q, qin in reversed(info):           # outer to inner, T(outer face of the stack) = 0
        r0, r1, k = L['r0'], L['r1'], L['k']
        c1 = (qin - q * math.pi * r0 ** 2 * height) / (2 * math.pi * k * height)

        def T(r, t1=t_out, c1=c1, q=q, k=k, r1=r1):
            return t1 + c1 * math.log(r1 / r) + q * (r1 ** 2 - r ** 2) / (4 * k)
        # heat-weighted mean over this layer (Simpson in r, weight q 2 pi r h dr)
        n = n_sub if n_sub % 2 == 0 else n_sub + 1
        hstep = (r1 - r0) / n
        acc = 0.0
        for i in range(n + 1):
            r = r0 + i * hstep
            w = 1 if i in (0, n) else (4 if i % 2 else 2)
            tr = T(r) if r > 0 else T(1e-15)
            acc += w * tr * r
            rmax = max(rmax, tr)
        sums += q * 2 * math.pi * height * acc * hstep / 3
        prof += [(r1, T(r1)), (r0, T(r0) if r0 > 0 else T(1e-15))]
        t_out = T(r0) if r0 > 0 else T(1e-15)
    return sums, rmax, sorted(prof)


def _nu_vertical(ra, pr):
    """Churchill-Chu, vertical plate: the laminar form (Incropera eq. 9.27, the more accurate one for Ra <= 1e9)
    below 1e9, the all-Ra form (eq. 9.26) above. The two agree within 8 % for Ra 1e4..1e7."""
    if ra <= 1e9:
        return 0.68 + 0.670 * ra ** 0.25 / (1 + (0.492 / pr) ** (9 / 16)) ** (4 / 9)
    return (0.825 + 0.387 * ra ** (1 / 6) / (1 + (0.492 / pr) ** (9 / 16)) ** (8 / 27)) ** 2


def _nu_horizontal_cylinder(ra, pr):
    """Churchill-Chu, horizontal cylinder, Ra_D <= 1e12 (Incropera eq. 9.34)."""
    return (0.60 + 0.387 * ra ** (1 / 6) / (1 + (0.559 / pr) ** (9 / 16)) ** (8 / 27)) ** 2


def _nu_upper_hot(ra):
    """Hot surface facing up (Incropera eqs. 9.30 / 9.31; Lloyd & Moran): L = area / perimeter."""
    return 0.54 * ra ** 0.25 if ra < 1e7 else 0.15 * ra ** (1 / 3)


def _nu_lower_hot(ra):
    """Hot surface facing down (Incropera eq. 9.32; Radziemska & Lewandowski)."""
    return 0.52 * ra ** 0.2


def convection_loss(surface, t_s, t_amb, emissivity, orientation='vertical'):
    """Heat (W) from a closed cylinder {'r_m', 'h_m'} at t_s to still air and surroundings at t_amb: side + top +
    bottom natural convection + radiation. -> (watts, details)."""
    r, h = float(surface['r_m']), float(surface['h_m'])
    dt = t_s - t_amb
    a_side, a_end = 2 * math.pi * r * h, math.pi * r * r
    rad = emissivity * SIGMA * (a_side + 2 * a_end) * (t_s ** 4 - t_amb ** 4)
    if abs(dt) < 1e-9:
        return rad, {'h_side': 0.0, 'h_top': 0.0, 'h_bottom': 0.0, 'radiationW': rad, 'convectionW': 0.0}
    p = air(0.5 * (t_s + t_amb))
    adt = abs(dt)

    def ra(length):
        return G * p['beta'] * adt * length ** 3 / (p['nu'] * p['alpha'])
    notes = []
    if orientation == 'vertical':
        ra_s = ra(h)
        h_side = _nu_vertical(ra_s, p['Pr']) * p['k'] / h
        gr = ra_s / p['Pr']
        if 2 * r / h < 35.0 / gr ** 0.25:
            notes.append('vertical side: D/L %.2f below 35/Gr^(1/4) = %.2f, the plate correlation ignores curvature '
                         '(h low by curvature: conservative)' % (2 * r / h, 35.0 / gr ** 0.25))
        l_end = r / 2.0                               # area / perimeter of a disc
        ra_e = ra(l_end)
        h_top = _nu_upper_hot(ra_e) * p['k'] / l_end
        h_bot = _nu_lower_hot(ra_e) * p['k'] / l_end
        if ra_e < 1e4:
            notes.append('end faces: Ra_L %.3g below the correlations\' 1e4 lower limit' % ra_e)
    elif orientation == 'horizontal':
        ra_s = ra(2 * r)
        h_side = _nu_horizontal_cylinder(ra_s, p['Pr']) * p['k'] / (2 * r)
        ra_e = ra(2 * r)
        h_top = h_bot = _nu_vertical(ra_e, p['Pr']) * p['k'] / (2 * r)
    else:
        raise ValueError("orientation must be 'vertical' or 'horizontal'")
    conv = (h_side * a_side + (h_top + h_bot) * a_end) * dt
    return conv + rad, {'h_side': h_side, 'h_top': h_top, 'h_bottom': h_bot, 'radiationW': rad, 'convectionW': conv,
                        'filmK': 0.5 * (t_s + t_amb), 'notes': notes}


class WindingThermal:
    """Two-node winding / case network from geometry (module docstring). Build with winding_network(spec)."""

    def __init__(self, d):
        self.__dict__.update(d)

    # ---- network
    def gap_watts(self, t_w_surface, t_c):
        """Winding outer surface -> case inner surface across the gap (conduction + radiation)."""
        cond = (t_w_surface - t_c) / self.r_gap_cond
        rad = SIGMA * (t_w_surface ** 4 - t_c ** 4) * self.gap_rad_factor
        return cond + rad

    def derivatives(self, t_w, t_c, p_w, t_amb, p_c=0.0):
        """dT_w/dt, dT_c/dt (K/s) with winding heat p_w (W). The winding is a lumped mean node linked to its outer
        surface by R_mean (exact at steady state, the radial solution; quasi-steady in a transient); the surface
        temperature is where that flow meets the gap (or air) flow. p_c: heat made in the case itself (iron eddy
        loss); ignored without a case node (stated by the caller)."""
        if self.case is None:
            # winding surface convects directly: surface temperature t_s with (t_w - t_s)/R_mean' = loss(t_s), where
            # R_mean' links the mean to the surface for a pure through-flow equal to p_w at steady state; transient
            # surface flow uses the same resistance (quasi-steady winding).
            t_s = self._surface_temp(t_w, lambda ts: self.surface_loss(ts, t_amb), guess=t_w - 0.5 * p_w * self.r_w_mean)
            q_out = (t_w - t_s) / self.r_w_mean
            return (p_w - q_out) / self.c_w, 0.0
        t_s = self._surface_temp(t_w, lambda ts: self.gap_watts(ts, t_c),
                                 guess=t_w - (t_w - t_c) * self.r_w_mean / (self.r_w_mean + self.r_gap_cond))
        q_gap = (t_w - t_s) / self.r_w_mean
        q_amb = self.surface_loss(t_c, t_amb)
        return (p_w - q_gap) / self.c_w, (q_gap - q_amb + p_c) / self.c_c

    def _surface_temp(self, t_w, outflow, guess=None):
        """Solve (t_w - t_s) / R_mean = outflow(t_s) for t_s. f is strictly decreasing in t_s: Newton with a numeric
        slope from a guess, bracketed and finished by bisection if Newton leaves the bracket."""
        f = lambda ts: (t_w - ts) / self.r_w_mean - outflow(ts)
        ts = t_w - 1.0 if guess is None else guess
        for _ in range(12):
            fv = f(ts)
            hstep = 1e-4
            der = (f(ts + hstep) - fv) / hstep
            if der >= 0:
                break
            nxt = ts - fv / der
            if abs(nxt - ts) < 1e-10:
                return nxt
            ts = nxt
        lo, hi = t_w - 2000.0, t_w + 2000.0
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if f(mid) > 0:
                lo = mid
            else:
                hi = mid
            if hi - lo < 1e-10:
                break
        return 0.5 * (lo + hi)

    def surface_loss(self, t_s, t_amb):
        return convection_loss(self.outer_surface, t_s, t_amb, self.e_outer, self.orientation)[0]

    def surface_temp(self, t_w, t_c, t_amb):
        """Winding outer-surface temperature where the winding's own flow (T_w - T_s) / R_mean meets the gap flow
        (to the case at t_c) or the air (open core)."""
        if self.case is None:
            return self._surface_temp(t_w, lambda ts: self.surface_loss(ts, t_amb))
        return self._surface_temp(t_w, lambda ts: self.gap_watts(ts, t_c),
                                  guess=t_w - (t_w - t_c) * self.r_w_mean / (self.r_w_mean + self.r_gap_cond))

    def hot_spot(self, t_w, t_c, t_amb):
        """Hot spot (inner winding face) from the winding's own profile: the radial solution has
        T_hot - T_s = (T_w - T_s) R_hot / R_mean (exact at steady state; the profile shape is kept in a transient).
        Not from the instantaneous power: the winding's internal diffusion time (minutes) smooths drive pulses."""
        t_s = self.surface_temp(t_w, t_c, t_amb)
        return t_s + (t_w - t_s) * self.r_w_hot / self.r_w_mean

    def steady(self, p_of_tw, t_amb, p_case=0.0):
        """Steady state with the winding heat a function of its mean temperature (R(T) under a drive) ->
        {'T_w', 'T_c', 'T_hot', 'P_W'}; refused (None) if no balance below 2000 K (thermal runaway)."""
        from scipy.optimize import brentq

        def tc_for(t_w):
            if self.case is None:
                return None
            # case balance: gap flow from the winding mean = loss to ambient
            def g(tc):
                ts = self._surface_temp(t_w, lambda s: self.gap_watts(s, tc))
                return (t_w - ts) / self.r_w_mean + p_case - self.surface_loss(tc, t_amb)
            hi_c = t_w
            while g(hi_c) > 0:                       # the case's own heat can lift it above the winding
                hi_c = t_amb + 2 * (hi_c - t_amb) + 1.0
            return brentq(g, t_amb, hi_c) if g(t_amb) > 0 else t_amb

        def out_of(t_w):
            if self.case is None:
                ts = self._surface_temp(t_w, lambda s: self.surface_loss(s, t_amb))
                return (t_w - ts) / self.r_w_mean
            tc = tc_for(t_w)
            return self.surface_loss(tc, t_amb) - p_case

        f = lambda tw: p_of_tw(tw) - out_of(tw)
        hi = t_amb + 1.0
        while f(hi) > 0:
            hi = t_amb + 2 * (hi - t_amb)
            if hi > 2000.0:
                return None
        t_w = brentq(f, t_amb + 1e-9, hi, xtol=1e-9) if f(t_amb + 1e-9) > 0 else t_amb
        p = p_of_tw(t_w)
        t_c = tc_for(t_w)
        return {'T_w': t_w, 'T_c': t_c, 'T_hot': self.hot_spot(t_w, t_c, t_amb), 'P_W': p}

    def describe(self, t_amb=293.15, dt_ref=50.0):
        """Derived values (JSON-safe) and the conductances at a reference rise, for the record."""
        out = {k: getattr(self, k) for k in ('k_eff_W_mK', 'fill', 'k_wire_W_mK', 'r_w_mean', 'r_w_hot', 'r_gap_cond',
                                              'c_w', 'c_c', 'orientation', 'e_outer', 'sources', 'labels',
                                              'gap_rayleigh_note')}
        out['case'] = None if self.case is None else {k: v for k, v in self.case.items() if k != 'rects'}
        t_s = t_amb + dt_ref
        w, det = convection_loss(self.outer_surface, t_s, t_amb, self.e_outer, self.orientation)
        out['outerSurface'] = dict(self.outer_surface)
        out['atReferenceRise'] = {'dT_K': dt_ref, 'lossW': w, 'R_surface_K_W': dt_ref / w, **det}
        if self.case is not None:
            g = self.gap_watts(t_amb + dt_ref, t_amb)
            out['atReferenceRise']['R_gap_K_W_with_radiation'] = dt_ref / g
        return out


def winding_network(spec):
    """Build the network from a spec:
      winding  {'r_inner_m', 'r_outer_m', 'height_m', 'turns', 'wire_d_m', 'wire_od_m', 'k_enamel_W_mK',
                'matrix': 'air' | {'k_W_mK', 'source'}, 'emissivity' (outer surface of the winding), 'sources'}
      case     None (open core: the winding surface sees the air) or
               {'rects': [{r0, z0, r1, z1}], 'material': SOLIDS key, 'emissivity', 'gap_inner_r_m' (case surface
                facing the winding; default = the smallest r0 of a rect overlapping the winding axially and lying
                outside it), 'sources'}
      orientation  'vertical' | 'horizontal' (axis direction; still air)
    -> WindingThermal"""
    w = spec['winding']
    r_i, r_o, h = float(w['r_inner_m']), float(w['r_outer_m']), float(w['height_m'])
    t_ref = 300.0
    if w.get('matrix', 'air') == 'air':
        k_m, m_src = air(t_ref)['k'], 'air at 300 K (Sutherland, module docstring)'
    else:
        k_m, m_src = float(w['matrix']['k_W_mK']), w['matrix']['source']
    if w.get('k_enamel_W_mK') is None or w.get('emissivity') is None and spec.get('case') is None:
        raise ValueError('winding needs k_enamel_W_mK (and an emissivity when it faces the air): no defaults')
    cu = SOLIDS['copper']
    if w.get('layers'):
        # mpe-17 concentric spools: each winding layer its own k_eff (own wire, turns, annulus) + passive layers
        # (printed shells, epoxy, air) with cited k; heat shares fixed (series circuit, shares at 20 C: stated)
        lay, m_cu, fills = [], 0.0, []
        for L in w['layers']:
            if L.get('turns'):
                k_l, phi_l, k_wire = winding_conductivity(float(L['turns']), float(L['wire_d_m']),
                                                          float(L['wire_od_m']), (L['r1'] - L['r0']) * h, k_m,
                                                          float(w['k_enamel_W_mK']))
                fills.append(phi_l)
                m_cu += cu['rho'] * float(L['turns']) * math.pi * (L['r0'] + L['r1']) * math.pi * \
                    float(L['wire_d_m']) ** 2 / 4
                lay.append({'r0': L['r0'], 'r1': L['r1'], 'k': k_l, 'p_frac': float(L['p_frac'])})
            else:
                lay.append({'r0': L['r0'], 'r1': L['r1'], 'k': float(L['k_W_mK']), 'p_frac': 0.0})
        r_mean, r_hot, _prof = layered_radial_resistances(lay, h)
        k_eff, phi = None, fills
        r_i, r_o = lay[0]['r0'], lay[-1]['r1']
    else:
        k_eff, phi, k_wire = winding_conductivity(float(w['turns']), float(w['wire_d_m']), float(w['wire_od_m']),
                                                  (r_o - r_i) * h, k_m, float(w['k_enamel_W_mK']))
        r_mean, r_hot = radial_winding_resistances(r_i, r_o, h, k_eff)
        wire_len = float(w['turns']) * 2 * math.pi * 0.5 * (r_i + r_o)
        m_cu = cu['rho'] * wire_len * math.pi * float(w['wire_d_m']) ** 2 / 4
    c_w = m_cu * cu['cp']                    # enamel and air add < 2 %: neglected (stated)
    labels = ['two-node lumped thermal (winding mean + case), properties at 300 K except air (film temperature)',
              'winding k_eff: Maxwell / Hashin-Shtrikman lower bound (wire contact ignored): hot side',
              'heat leaves the winding through its outer face only (bore and end paths neglected): hot side',
              'still air, no mount conduction: hot side']
    sources = {'copper': cu['source'], 'matrix': m_src, 'enamel_k': w.get('sources', {}).get('k_enamel', ''),
               'winding_emissivity': w.get('sources', {}).get('emissivity', '')}
    d = {'k_eff_W_mK': k_eff, 'fill': phi, 'k_wire_W_mK': k_wire, 'r_w_mean': r_mean, 'r_w_hot': r_hot, 'c_w': c_w,
         'orientation': spec.get('orientation', 'vertical'), 'labels': labels, 'sources': sources, 't_floor': 200.0,
         'case': None, 'c_c': None, 'r_gap_cond': None, 'gap_rad_factor': 0.0, 'gap_rayleigh_note': None}
    case = spec.get('case')
    if case is None:
        d['outer_surface'] = {'r_m': r_o, 'h_m': h}
        d['e_outer'] = float(w['emissivity'])
        return WindingThermal(d)
    if case.get('emissivity') is None:
        raise ValueError('case needs an emissivity (with a source): no default')
    mat = SOLIDS[case['material']]
    rects = case['rects']
    vol = sum(math.pi * (q['r1'] ** 2 - q['r0'] ** 2) * (q['z1'] - q['z0']) for q in rects)
    r_case_out = max(q['r1'] for q in rects)
    z0, z1 = min(q['z0'] for q in rects), max(q['z1'] for q in rects)
    r_gap = case.get('gap_inner_r_m')
    if r_gap is None:
        cand = [q['r0'] for q in rects if q['r0'] >= r_o - 1e-12 and q['z1'] > w.get('z0_m', z0) and
                q['z0'] < w.get('z0_m', z0) + h]
        if not cand:
            raise ValueError('no case part outside the winding to take its heat: give case.gap_inner_r_m')
        r_gap = min(cand)
    if r_gap < r_o - 1e-12:
        raise ValueError('the case inner surface lies inside the winding')
    k_air = air(t_ref)['k']
    fill = case.get('gap_fill')                # mpe-17: epoxy (or other solid) potting the winding-to-case gap
    k_gap = float(fill['k_W_mK']) if fill else k_air
    if fill:
        labels.append('winding-to-case gap potted with %s (k %.3g W/m K, %s): conduction only, opaque (no '
                      'radiation), perfect contact on both faces (contact resistance not modelled)'
                      % (fill.get('name', 'a solid fill'), k_gap, fill.get('source', '')))
    if r_gap > r_o + 1e-12:
        r_gap_cond = math.log(r_gap / r_o) / (2 * math.pi * k_gap * h)
    else:
        r_gap_cond = 1e-6                    # touching: contact resistance not modelled (stated)
        labels.append('winding touches the case: gap resistance taken as zero (contact resistance not modelled)')
    e1, e2 = float(w['emissivity']), float(case['emissivity'])
    a1, a2 = 2 * math.pi * r_o * h, 2 * math.pi * r_gap * h
    d['gap_rad_factor'] = 0.0 if fill else a1 / (1.0 / e1 + a1 / a2 * (1.0 / e2 - 1.0))
    # gap convection check at a 100 K difference, film 350 K
    p = air(350.0)
    delta = r_gap - r_o
    ra_gap = G * p['beta'] * 100.0 * delta ** 3 / (p['nu'] * p['alpha'])
    d['gap_rayleigh_note'] = 'gap potted: no convection' if fill else ('gap %.2f mm: Ra_delta %.3g at a 100 K difference (< 1000: conduction, no convection)'
                              % (delta * 1e3, ra_gap)) if ra_gap < 1000 else \
        ('gap %.2f mm: Ra_delta %.3g at 100 K exceeds 1000: convection in the gap is NOT modelled (conduction only '
         'understates the flow: hot side)' % (delta * 1e3, ra_gap))
    d.update({'r_gap_cond': r_gap_cond, 'c_c': vol * mat['rho'] * mat['cp'], 'e_outer': e2,
              'outer_surface': {'r_m': r_case_out, 'h_m': z1 - z0},
              'case': {'material': case['material'], 'volume_m3': vol, 'mass_kg': vol * mat['rho'],
                       'gap_inner_r_m': r_gap, 'source': mat['source'], 'rects': rects}})
    sources.update({'case_material': mat['source'], 'case_emissivity': case.get('sources', {}).get('emissivity', '')})
    return WindingThermal(d)


def long_run(net, p_of_tw, t_amb, t_end=None, t0_w=None, t0_c=None, p_case=0.0):
    """The network over the thermal time scale with a CYCLE-AVERAGED winding heat p_of_tw(T_w) (W) and case heat
    p_case (W, iron eddy loss; constant) — the drive's
    pulses are averaged out (the ripple per pulse is reported separately by the caller). Integrates to t_end (default
    6 x the slowest time constant estimate) -> {'t_s', 'T_w', 'T_c', 'T_hot'} at 200 points, plus 'steady' and the
    time to come within 1 K of it."""
    import numpy as np
    from scipy.integrate import solve_ivp
    st = net.steady(p_of_tw, t_amb, p_case=p_case)
    if st is None:
        return {'ok': False, 'error': 'no steady state below 2000 K (thermal runaway under this drive)'}
    tau_w = net.c_w * (net.r_w_mean + (net.r_gap_cond or 0.0))
    tau = tau_w + ((net.c_c or 0.0) + net.c_w) * max(st['T_w'] - t_amb, 1.0) / max(st['P_W'], 1e-12)
    t_end = t_end or 6.0 * tau
    tw0 = t_amb if t0_w is None else t0_w
    tc0 = t_amb if t0_c is None else t0_c

    def rhs(t, y):
        dw, dc = net.derivatives(y[0], y[1], p_of_tw(y[0]), t_amb, p_c=p_case)
        return [dw, dc]
    ts = np.linspace(0.0, t_end, 200)
    sol = solve_ivp(rhs, (0.0, t_end), [tw0, tc0], method='LSODA', t_eval=ts, rtol=1e-8, atol=1e-6)
    if sol.status < 0:
        return {'ok': False, 'error': 'thermal integration failed: %s' % sol.message}
    tw, tc = sol.y
    hot = [net.hot_spot(a, b, t_amb) for a, b in zip(tw, tc)]
    within = [t for t, a in zip(sol.t, tw) if abs(a - st['T_w']) <= 1.0]
    return {'ok': True, 't_s': sol.t.tolist(), 'T_w': tw.tolist(), 'T_c': (tc.tolist() if net.case else None),
            'T_hot': hot, 'steady': st, 'tauEstimateS': tau, 'within1K_s': (within[0] if within else None)}
