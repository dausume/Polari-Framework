"""
@module buildings_ground.custom.em1905

Ultimate bearing capacity of a shallow foundation, by the formulae of one manual (arc bld, slice bld-7):
U.S. Army Corps of Engineers, EM 1110-1-1905, "Bearing Capacity of Soils", 30 October 1992. No outside engine.

  factors(method, phi)      the dimensionless bearing capacity factors (Tables 4-1, 4-3, 4-5, 4-6; Table 4-4 lists them)
  effective_weights(...)    the water table's effect on the two unit weights (Equations 1-4, 1-6, 1-7)
  bearing(method, ...)      Equation 4-1 with the method's correction factors

Any consistent units work (the formulae are dimensionless apart from pressure = unit weight x length). The module's
rows and its served analysis use kPa, m, kN/m3, kN; the manual's own examples are in ksf, ft, kip/ft3, kips.

Honesty rules:
- a formula is written as the manual prints it. Where the manual's table leaves a case open (an interpolation it does
  not show, a factor printed in a form it does not say how to combine), the case is REFUSED by name, never guessed.
- every answer lists `unproved`: the parts of the formula it used that none of the manual's worked examples exercises.
  The examples (paragraph 4-5) cover: Terzaghi with phi = 0 on a strip; Meyerhof, Hansen and Vesic with c = 0, a
  rectangle, depth, an inclined load and a water table; Hansen and Vesic with c = 0, eccentricity, ground slope and
  base tilt.
- an ultimate capacity is not an allowable pressure. No factor of safety is applied here, and settlement, which the
  manual says usually controls (paragraph 4-1b), is not judged at all.
"""
import math

SOURCE = 'bsrc-usace-em-1110-1-1905'
METHODS = ('terzaghi', 'meyerhof', 'hansen', 'vesic')
#: "unit weight of water, 0.0625 kip/ft3" (Equation 1-6), in kN/m3: 0.0625 x 4.4482216152605 / 0.3048^3
GAMMA_W_KIP_FT3 = 0.0625
KN_PER_KIP = 4.4482216152605
M_PER_FT = 0.3048
KPA_PER_KSF = KN_PER_KIP / M_PER_FT ** 2
KN_M3_PER_KIP_FT3 = KN_PER_KIP / M_PER_FT ** 3
GAMMA_W = GAMMA_W_KIP_FT3 * KN_M3_PER_KIP_FT3

#: Table 4-1, "Terzaghi Dimensionless Bearing Capacity Factors (after Bowles 1988)": phi -> (Nq, Nc, Ngamma), as printed.
#: The manual gives formulae for Nq and Nc but says Ngamma "was backfigured from the original Terzaghi values", so only
#: the listed angles are answered.
TERZAGHI_TABLE = {
    0: (1.00, 5.70, 0.0), 2: (1.22, 6.30, 0.2), 4: (1.49, 6.97, 0.4), 6: (1.81, 7.73, 0.6), 8: (2.21, 8.60, 0.9),
    10: (2.69, 9.60, 1.2), 12: (3.29, 10.76, 1.7), 14: (4.02, 12.11, 2.3), 16: (4.92, 13.68, 3.0),
    18: (6.04, 15.52, 3.9), 20: (7.44, 17.69, 4.9), 22: (9.19, 20.27, 5.8), 24: (11.40, 23.36, 7.8),
    26: (14.21, 27.09, 11.7), 28: (17.81, 31.61, 15.7), 30: (22.46, 37.16, 19.7), 32: (28.52, 44.04, 27.9),
    34: (36.50, 52.64, 36.0), 35: (41.44, 57.75, 42.4), 36: (47.16, 63.53, 52.0), 38: (61.55, 77.50, 80.0),
    40: (81.27, 95.66, 100.4), 42: (108.75, 119.67, 180.0), 44: (147.74, 151.95, 257.0), 45: (173.29, 172.29, 297.5),
    46: (204.19, 196.22, 420.0), 48: (287.85, 258.29, 780.1), 50: (415.15, 347.51, 1153.2)}
#: Table 4-2, "Terzaghi Correction Factors": shape -> (zeta_c, zeta_gamma); "zeta_q = 1.0 (Bowles 1988)"
TERZAGHI_SHAPE = {'strip': (1.0, 1.0), 'square': (1.3, 0.8), 'circular': (1.3, 0.6)}

#: Table 4-4, "Meyerhof, Hansen, and Vesic Dimensionless Bearing Capacity Factors", as printed:
#: phi -> (Nphi, Nc, Nq, Ngamma Meyerhof, Ngamma Hansen, Ngamma Vesic). Held to check the formulae, not to answer from.
TABLE_4_4 = {
    0: (1.00, 5.14, 1.00, 0.00, 0.00, 0.00), 2: (1.07, 5.63, 1.20, 0.01, 0.01, 0.15),
    4: (1.15, 6.18, 1.43, 0.04, 0.05, 0.34), 6: (1.23, 6.81, 1.72, 0.11, 0.11, 0.57),
    8: (1.32, 7.53, 2.06, 0.21, 0.22, 0.86), 10: (1.42, 8.34, 2.47, 0.37, 0.39, 1.22),
    12: (1.52, 9.28, 2.97, 0.60, 0.63, 1.69), 14: (1.64, 10.37, 3.59, 0.92, 0.97, 2.29),
    16: (1.76, 11.63, 4.34, 1.37, 1.43, 3.06), 18: (1.89, 13.10, 5.26, 2.00, 2.08, 4.07),
    20: (2.04, 14.83, 6.40, 2.87, 2.95, 5.39), 22: (2.20, 16.88, 7.82, 4.07, 4.13, 7.13),
    24: (2.37, 19.32, 9.60, 5.72, 5.75, 9.44), 26: (2.56, 22.25, 11.85, 8.00, 7.94, 12.54),
    28: (2.77, 25.80, 14.72, 11.19, 10.94, 16.72), 30: (3.00, 30.14, 18.40, 15.67, 15.07, 22.40),
    32: (3.25, 35.49, 23.18, 22.02, 20.79, 30.21), 34: (3.54, 42.16, 29.44, 31.15, 28.77, 41.06),
    36: (3.85, 50.59, 37.75, 44.43, 40.05, 56.31), 38: (4.20, 61.35, 48.93, 64.07, 56.17, 78.02),
    40: (4.60, 75.31, 64.19, 93.69, 79.54, 109.41), 42: (5.04, 93.71, 85.37, 139.32, 113.95, 155.54),
    44: (5.55, 118.37, 115.31, 211.41, 165.58, 224.63), 46: (6.13, 152.10, 158.50, 328.73, 244.64, 330.33),
    48: (6.79, 199.26, 222.30, 526.44, 368.88, 495.99), 50: (7.55, 266.88, 319.05, 873.84, 568.56, 762.85)}


def _t(deg):
    return math.tan(math.radians(deg))


def factors(method, phi):
    """{N_phi, N_c, N_q, N_gamma} for one method, or {refused}. Meyerhof, Hansen and Vesic share N_c and N_q
    (Tables 4-3, 4-5, 4-6): N_q = N_phi e^(pi tan phi), N_c = (N_q - 1) cot phi, N_phi = tan^2(45 + phi/2)."""
    if method not in METHODS:
        return dict(refused='method %r is not one of %s' % (method, ', '.join(METHODS)))
    if not 0 <= phi <= 50:
        return dict(refused='the friction angle, %s deg, is outside the 0 to 50 deg the manual tabulates' % phi)
    if method == 'terzaghi':
        row = TERZAGHI_TABLE.get(phi if phi != int(phi) else int(phi))
        if row is None:
            return dict(refused='Table 4-1 does not list a friction angle of %s deg, and its N_gamma is a backfigured '
                                'column with no formula: only the listed angles are answered' % phi)
        return dict(N_q=row[0], N_c=row[1], N_gamma=row[2], basis='Table 4-1, as printed')
    n_phi = _t(45 + phi / 2.0) ** 2
    if phi == 0:
        return dict(N_phi=1.0, N_c=5.14, N_q=1.0, N_gamma=0.0, basis='Tables 4-3, 4-5, 4-6, row phi = 0')
    n_q = n_phi * math.exp(math.pi * _t(phi))
    n_c = (n_q - 1.0) / _t(phi)
    n_g = {'meyerhof': (n_q - 1.0) * _t(1.4 * phi),
           'hansen': 1.5 * (n_q - 1.0) * _t(phi),
           'vesic': 2.0 * (n_q + 1.0) * _t(phi)}[method]
    return dict(N_phi=n_phi, N_c=n_c, N_q=n_q, N_gamma=n_g, basis='formulae of Tables 4-3, 4-5, 4-6')


def effective_weights(phi, B, D, gamma_D, gamma_H, water_depth=None, gamma_w=GAMMA_W, c=0.0):
    """The unit weights Equation 4-1 uses, with the water table. `water_depth` is the depth of groundwater below the
    ground surface (None: no water table stated to matter). H = B tan(45 + phi/2) is the depth of the failure zone
    below the base (Equation 1-4)."""
    H = B * _t(45 + phi / 2.0)
    out = dict(H=H, gamma_H_eff=gamma_H, gamma_D_eff=gamma_D, case='no water table given', unproved=[])
    if water_depth is None:
        return out
    if water_depth >= D + H:
        out['case'] = 'water table below the failure zone: no influence (paragraph 1-2d(1))'
        return out
    if c > 0:
        return dict(refused='a water table within the failure zone of a soil with cohesion: the manual says "The wet or '
                            'saturated weight of soil above or below the water table is used in cohesive soil" '
                            '(paragraph 1-2d(4)) and does not say how that joins Equations 1-6 and 1-7; not computed')
    sub = gamma_H - gamma_w
    if water_depth >= D:
        out['gamma_H_eff'] = sub + (water_depth - D) / H * gamma_w
        out['case'] = 'water table between the base and the failure surface (Equation 1-6)'
        return out
    if D <= 0:
        return dict(refused='a water table above a footing at the ground surface is not a case the manual treats')
    out['gamma_D_eff'] = gamma_D - (D - max(water_depth, 0.0)) / D * gamma_w
    out['gamma_H_eff'] = sub
    out['case'] = 'water table above the base (Equation 1-7b for the surcharge; submerged weight below)'
    out['unproved'] = ['water table above the base (Equation 1-7): no worked example; the manual says the water table '
                       '"should not be above the base of the foundation", and the submerged weight below the base is '
                       'Equation 1-6 at its limit, not a statement of the manual']
    return out


def _refuse(why, **kw):
    return dict(ok=False, verdict='refused', refused=why, **kw)


def bearing(method, phi, c, B, D, gamma_D, gamma_H, W=None, shape='', Q=None, T=0.0, M_B=0.0, M_W=0.0,
            slope=0.0, tilt=0.0, water_depth=None, gamma_w=GAMMA_W, adhesion=0.0):
    """Equation 4-1: q_u = c N_c zeta_c + 1/2 B' gamma'_H N_gamma zeta_gamma + sigma'_D N_q zeta_q.

    phi deg; c cohesion; B width and W length (None = strip); D depth of the base; gamma_D the wet unit weight of the
    soil above the base, gamma_H below it; Q vertical load, T horizontal load parallel with B, M_B and M_W bending
    moments; slope = ground slope beta and tilt = base tilt delta, deg; water_depth below the ground surface.
    Returns q_u, the net q'_u = q_u - gamma_D D (Equation 4-2), each term, each factor, and `unproved`."""
    f = factors(method, phi)
    if 'refused' in f:
        return _refuse(f['refused'])
    for label, v in (('width B', B), ('unit weight gamma_H', gamma_H)):
        if not v or v <= 0:
            return _refuse('%s is missing or not positive' % label)
    if D < 0 or c < 0 or (W is not None and W <= 0) or (D > 0 and (not gamma_D or gamma_D <= 0)):
        return _refuse('depth, cohesion, length and the surcharge unit weight must not be negative or missing')
    if W is not None and W < B:
        return _refuse('length W, %s, is less than width B, %s: B is the minimum width' % (W, B))
    loaded = bool(T) or bool(M_B) or bool(M_W)
    if loaded and (Q is None or Q <= 0):
        return _refuse('a horizontal load or a moment needs the vertical load Q')
    if T and (M_B or M_W):
        return _refuse('"Eccentricity and inclined loading correction factors may not be used simultaneously" '
                       '(note to Tables 4-3, 4-5, 4-6)')
    if T < 0:
        return _refuse('the horizontal load is taken positive (the tables: "right +")')
    unproved = []
    e_B = (M_B / Q) if M_B else 0.0
    e_W = (M_W / Q) if M_W else 0.0
    Bp = B - 2 * e_B
    Wp = None if W is None else W - 2 * e_W
    if Bp <= 0 or (Wp is not None and Wp <= 0):
        return _refuse('the eccentricity leaves no effective footing (B\' = B - 2 e_B, W\' = W - 2 e_W)')
    if Wp is not None and Wp < Bp:
        return _refuse('the effective length W\' is less than the effective width B\': which one is then the minimum '
                       'width of Equation 4-1 is not shown by the manual; not computed')
    ratio = 0.0 if Wp is None else Bp / Wp          # B'/W'; a strip has none
    w = effective_weights(phi, B, D, gamma_D, gamma_H, water_depth, gamma_w, c)
    if 'refused' in w:
        return _refuse(w['refused'])
    unproved += w['unproved']
    sigma_D = w['gamma_D_eff'] * D
    z = dict(c={}, g={}, q={})

    if method == 'terzaghi':
        if loaded or slope or tilt:
            return _refuse('the Terzaghi model has no factor for an inclined or eccentric load, a slope or a tilted base '
                           '(Table 4-2: "consider foundation shape only")')
        shp = shape or ('strip' if W is None else 'square' if W == B else '')
        if shp not in TERZAGHI_SHAPE:
            return _refuse('Table 4-2 gives Terzaghi factors for a strip, a square and a circular footing only')
        if D >= B and D > 0:
            return _refuse('the Terzaghi model is "applicable to level strip footings placed on or near a level ground '
                           'surface where foundation depth D is less than the minimum width B" (paragraph 4-2b)')
        z['c']['s'], z['g']['s'] = TERZAGHI_SHAPE[shp]
        if not (phi == 0 and shp == 'strip'):
            unproved.append('Terzaghi with phi > 0 or a square or circular footing: the worked example is phi = 0 on a strip')
    else:
        if shape == 'circular':
            return _refuse('Tables 4-3, 4-5 and 4-6 give no factor for a circular footing')
        n_phi = f['N_phi']
        if Q is not None and Q > 0:
            limit = Q * _t(phi) + Bp * (Wp if Wp is not None else 1.0) * adhesion
            if T > limit and method != 'meyerhof':
                return _refuse('the horizontal load exceeds Q tan(phi) + A_e c_a, the limit Tables 4-5 and 4-6 set '
                               '(with the base friction angle taken as phi)')
        if adhesion and Wp is None:
            return _refuse('base adhesion on a strip needs loads per unit length worked through; not done')
        if adhesion:
            unproved.append('base adhesion c_a: the worked examples have c_a = 0')
        Ae = Bp * Wp if Wp is not None else 0.0
        if method == 'meyerhof':
            if slope or tilt:
                return _refuse('the Meyerhof model has no factor for a ground slope or a tilted base (Table 4-3)')
            if 0 < phi <= 10:
                return _refuse('for 0 < phi <= 10 deg Table 4-3 asks for "Linear Interpolation Between phi = 0 and '
                               'phi = 10 Degrees" of its shape and depth factors and shows no worked case; not computed')
            theta = math.degrees(math.atan2(T, Q)) if T else 0.0
            z['c']['s'] = 1 + 0.2 * n_phi * ratio
            z['g']['s'] = z['q']['s'] = 1.0 if phi == 0 else 1 + 0.1 * n_phi * ratio
            z['c']['d'] = 1 + 0.2 * math.sqrt(n_phi) * D / B
            z['g']['d'] = z['q']['d'] = 1.0 if phi == 0 else 1 + 0.1 * math.sqrt(n_phi) * D / B
            if T:
                z['c']['i'] = z['q']['i'] = (1 - theta / 90.0) if phi == 0 else (1 - theta / 90.0) ** 2
                z['g']['i'] = 1.0 if phi == 0 else ((1 - theta / phi) ** 2 if theta <= phi else 0.0)
            if phi == 0:
                unproved.append('Meyerhof with phi = 0: the worked example gives only the result of program CBEAR')
            if M_B or M_W:
                unproved.append('Meyerhof with eccentricity: no worked example')
        else:
            if phi == 0:
                return _refuse('for phi = 0 Tables 4-5 and 4-6 print cohesion factors (0.2 B\'/W\', 0.4k) in a form the '
                               'manual does not say how to combine; the %s model is not computed at phi = 0' % method.title())
            if slope < 0 or tilt < 0 or slope + tilt > 90 or (slope and slope >= phi):
                return _refuse('slope and tilt must satisfy beta + delta <= 90 deg and beta < phi (Tables 4-5, 4-6)')
            k = D / B if D / B <= 1 else math.atan(D / B)
            if D / B > 1:
                unproved.append('depth D greater than width B (k = arctan(D/B)): the worked examples have D < B')
            z['c']['s'] = 1.0 if Wp is None else 1 + f['N_q'] * ratio / f['N_c']
            z['g']['s'] = 1 - 0.4 * ratio
            z['q']['s'] = 1 + ratio * _t(phi)
            z['c']['d'] = 1 + 0.4 * k
            z['g']['d'] = 1.0
            z['q']['d'] = 1 + 2 * _t(phi) * (1 - math.sin(math.radians(phi))) ** 2 * k
            if T:
                base = Q + Ae * adhesion / _t(phi)
                if method == 'hansen':
                    z['q']['i'] = (1 - 0.5 * T / base) ** 5
                    z['g']['i'] = (1 - (0.7 - tilt / 450.0) * T / base) ** 5
                    if tilt:
                        unproved.append('Hansen with an inclined load on a tilted base: no worked example')
                else:
                    r_bw = 0.0 if W is None else B / W
                    m = (2 + r_bw) / (1 + r_bw)
                    z['q']['i'] = (1 - T / base) ** m
                    z['g']['i'] = (1 - T / base) ** (m + 1)
                    z['m'] = m
                z['c']['i'] = z['q']['i'] - (1 - z['q']['i']) / (f['N_q'] - 1)
            if slope:
                z['g']['beta'] = z['q']['beta'] = ((1 - 0.5 * _t(slope)) ** 5 if method == 'hansen'
                                                   else (1 - _t(slope)) ** 2)
                z['c']['beta'] = z['q']['beta'] - (1 - z['q']['beta']) / 147.3
            if tilt:
                if method == 'hansen':
                    z['g']['delta'] = math.exp(-0.047 * tilt * _t(phi))
                    z['q']['delta'] = math.exp(-0.035 * tilt * _t(phi))
                else:
                    z['g']['delta'] = z['q']['delta'] = (1 - 0.017 * tilt * _t(phi)) ** 2
                z['c']['delta'] = z['q']['delta'] - (1 - z['q']['delta']) / 147.3
        if c > 0 and phi > 0:
            unproved.append('the cohesion term with phi > 0: every worked example with phi > 0 has c = 0')
        if W is None and phi > 0:
            unproved.append('a strip footing with phi > 0: the worked examples with phi > 0 are rectangles')

    def prod(d):
        p = 1.0
        for v in d.values():
            p *= v
        return p
    zc, zg, zq = prod(z['c']), prod(z['g']), prod(z['q'])
    term_c = c * f['N_c'] * zc
    term_g = 0.5 * Bp * w['gamma_H_eff'] * f['N_gamma'] * zg
    term_q = sigma_D * f['N_q'] * zq
    qu = term_c + term_g + term_q
    out = dict(ok=True, verdict='computed', method=method, source=SOURCE, equation='4-1',
               q_u=qu, q_u_net=qu - gamma_D * D if D > 0 else qu,
               terms=dict(cohesion=term_c, wedge=term_g, surcharge=term_q),
               N={k: v for k, v in f.items() if k.startswith('N_')}, N_basis=f['basis'],
               zeta=dict(c=zc, gamma=zg, q=zq), zeta_parts=dict(c=z['c'], gamma=z['g'], q=z['q']),
               B_eff=Bp, W_eff=Wp, H=w['H'], gamma_H_eff=w['gamma_H_eff'], gamma_D_eff=w['gamma_D_eff'],
               sigma_D=sigma_D, water=w['case'], unproved=unproved,
               not_judged='This is an ultimate capacity. No factor of safety is applied, and settlement, which the '
                          'manual says controls in most cases (paragraph 4-1b), is not judged.')
    if 'm' in z:
        out['m'] = z['m']
    if Q is not None and Q > 0 and Wp is not None:
        out['Q_u'] = qu * Bp * Wp                           # Equation 4-5: Q_u = q_u A_e
    return out
