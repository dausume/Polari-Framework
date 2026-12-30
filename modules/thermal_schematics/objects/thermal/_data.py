"""
@module thermal_schematics.objects.thermal._data

Cited physical data the thermal laws read (arc tsc). Sources and licences are in suite
AI-Notes/plans/research_notes/thermal_schematics_data.md (2026-12-12). Nothing here is estimated; a value not held is
absent, and the element that needs it is left out of the solve with the reason.

AIR       dry air at 101 325 Pa, -40..200 C: CoolProp 8.1.0 (MIT licence; Lemmon et al. pseudo-pure air model),
          computed 2026-12-12; the 20-80 C rows match the research notes' table. Interpolated linearly in T; outside
          the table the law raises (no extrapolation).
CORRELATIONS  h(Ta, Tb, L, v) in W/m2K at the film temperature (Ta + Tb) / 2:
  natural-vertical         Churchill-Chu: Nu^(1/2) = 0.825 + 0.387 Ra^(1/6) / [1 + (0.492/Pr)^(9/16)]^(8/27);
                           1 <= Ra <= 1e12; L = plate height. Restated in Jaffer, "Natural Convection Heat Transfer
                           From an Isothermal Plate", Thermo 3(1):148-175, 2023, Eq. (2) (CC BY 4.0), citing Churchill
                           & Chu, IJHMT 18:1323 (1975).
  natural-horizontal-up    Jaffer 2023 Eq. (30): Nu* = [0.642 + 0.370 Ra^(1/6)]^2; 1 < Ra < 1e12; L* = area / perimeter.
  natural-horizontal-down  Jaffer 2023 Eq. (56): Nu_R = 0.341 + 0.550 (Ra / Xi(Pr))^(1/5), Xi(Pr) = l_p-norm of
                           (1, 0.5/Pr) with p = sqrt(1/3) (Eq. 54); 1e6 < Ra < 1e12 as validated (the formula is
                           applied below 1e6 too, flagged); L_R = half the shorter side of a rectangle (Eq. 57).
  forced-plate             laminar flat plate, average: Nu_L = 0.664 Re_L^(1/2) Pr^(1/3), Pr >= 0.6, Re_L <= 1e5 as
                           stated in Guo, Kaneko, Le Bris, Patera, arXiv:2511.07138 (2025) p.51 (CC BY 4.0); above
                           that Re the law raises (turbulent form not held standalone).
  natural-fin-channel-vertical  (arc tsc-fin) vertical parallel-plate fins in still air, Bar-Cohen & Rohsenow (J. Heat
                           Transf. 106:116, 1984) as restated in Kirincic, Fadiga, Delac, Appl. Sci. 15:11410 (2025)
                           (CC BY 4.0) Eqs. (31)-(33): Nu_s = [576 / El^2 + 2.873 / El^0.5]^-0.5, El = Ra_s s / L,
                           Ra_s = g beta dT s^3 / (nu alpha), h = Nu_s k / s; s = gap between fins, L = fin length
                           up the plate. Stated for symmetric isothermal plates (zero thickness, infinitely wide); the
                           paper's finite 3 mm fins agreed within 0.4-4 % (T_base 42-60 C). Optimum gap, its Eq. (40):
                           s_opt = 2.714 L Ra_L^(-1/4) - the 1/4 power is not printed but the paper's stated result
                           (7.52 mm at L = 100 mm) needs it.
  Ra = g beta dT L^3 / (nu alpha), alpha = nu / Pr, g = 9.80665 m/s2 (standard gravity, exact by definition).
  At dT = 0 (a solve's first guess) each formula gives its Ra -> 0 value (the conduction term), never 0 W/K.
EMISSIVITY  normal emittance at room temperature: Henninger, NASA RP-1121 (1984) (public domain); untreated wood:
            Barreira et al., Sensors 21(6):1961 (2021), Table 7 (CC BY 4.0). Oxidised / bare mild steel: NOT FOUND
            from an acceptable source - not held.
STREAM_FLUIDS  rho and c_p of the stream at 20 C (CoolProp 8.1.0, MIT).
CONTACT   interface conductances, NASA TM-104554 (1992) p.1 and abstract (public domain).
"""
import math

G0 = 9.80665
AIR_SOURCE = 'CoolProp 8.1.0 (MIT), dry air at 101325 Pa, computed 2026-12-12'
#: (T C, k W/mK, cp J/kgK, rho kg/m3, nu m2/s, Pr, beta 1/K)
TABLE = [
    (-40, 0.02122, 1005.7, 1.5160, 9.9946e-06, 0.7179, 4.3132e-03),
    (-20, 0.02281, 1005.5, 1.3956, 1.1608e-05, 0.7141, 3.9677e-03),
    (0, 0.02436, 1005.7, 1.2931, 1.3316e-05, 0.7108, 3.6740e-03),
    (20, 0.02587, 1006.1, 1.2046, 1.5114e-05, 0.7080, 3.4210e-03),
    (40, 0.02735, 1006.9, 1.1274, 1.6999e-05, 0.7055, 3.2008e-03),
    (60, 0.02880, 1008.0, 1.0596, 1.8968e-05, 0.7034, 3.0074e-03),
    (80, 0.03023, 1009.5, 0.9995, 2.1019e-05, 0.7017, 2.8361e-03),
    (100, 0.03162, 1011.2, 0.9459, 2.3150e-05, 0.7003, 2.6834e-03),
    (120, 0.03299, 1013.3, 0.8977, 2.5357e-05, 0.6992, 2.5463e-03),
    (140, 0.03434, 1015.8, 0.8542, 2.7640e-05, 0.6985, 2.4226e-03),
    (160, 0.03566, 1018.5, 0.8147, 2.9997e-05, 0.6980, 2.3104e-03),
    (180, 0.03696, 1021.6, 0.7787, 3.2425e-05, 0.6979, 2.2081e-03),
    (200, 0.03825, 1025.0, 0.7458, 3.4923e-05, 0.6980, 2.1145e-03),
]


def air(t_C, clamp=False):
    """dict k, cp, rho, nu, Pr, beta at t_C (linear interpolation); ValueError outside the table. clamp=True is for a
    solver's intermediate iterates only - the converged state is checked again without it."""
    if clamp:
        t_C = min(max(t_C, TABLE[0][0]), TABLE[-1][0])
    if not (TABLE[0][0] <= t_C <= TABLE[-1][0]):
        raise ValueError('air properties held for %g..%g C only, asked %.1f C' % (TABLE[0][0], TABLE[-1][0], t_C))
    for lo, hi in zip(TABLE, TABLE[1:]):
        if lo[0] <= t_C <= hi[0]:
            f = (t_C - lo[0]) / (hi[0] - lo[0])
            v = [a + f * (b - a) for a, b in zip(lo[1:], hi[1:])]
            return dict(zip(('k', 'cp', 'rho', 'nu', 'Pr', 'beta'), v))
    raise ValueError('unreachable')


def _ra(p, dT, L):
    return G0 * p['beta'] * abs(dT) * L ** 3 / (p['nu'] * p['nu'] / p['Pr'])


def _xi(pr):
    q = math.sqrt(1.0 / 3.0)
    return (1.0 + (0.5 / pr) ** q) ** (1.0 / q)


def h_natural_vertical(ta, tb, L, v=None, clamp=False):
    p = air((ta + tb) / 2.0, clamp)
    ra = _ra(p, ta - tb, L)
    nu = (0.825 + 0.387 * ra ** (1 / 6) / (1 + (0.492 / p['Pr']) ** (9 / 16)) ** (8 / 27)) ** 2
    return nu * p['k'] / L


def _hot_face(ta, tb, face):
    """a horizontal face is 'up' for the hotter plate's upper face; a hot plate's lower face is 'down' - and the
    reverse when the plate is colder than the air (cold face up behaves as hot face down)."""
    hot = ta >= tb
    return face if hot else ('down' if face == 'up' else 'up')


def h_natural_horizontal(face):
    def h(ta, tb, L, v=None, clamp=False):
        p = air((ta + tb) / 2.0, clamp)
        ra = _ra(p, ta - tb, L)
        if _hot_face(ta, tb, face) == 'up':
            nu = (0.642 + 0.370 * ra ** (1 / 6)) ** 2
        else:
            nu = 0.341 + 0.550 * (ra / _xi(p['Pr'])) ** 0.2
        return nu * p['k'] / L
    return h


def h_forced_plate(ta, tb, L, v, clamp=False):
    p = air((ta + tb) / 2.0, clamp)
    re = v * L / p['nu']
    if re > 1e5:
        raise ValueError('forced plate Re = %.3g beyond the held laminar range (<= 1e5)' % re)
    return 0.664 * re ** 0.5 * p['Pr'] ** (1 / 3) * p['k'] / L


def h_fin_channel_vertical(ta, tb, L, s, clamp=False):
    """h on the faces of vertical parallel-plate fins with gap s (m), fins L (m) tall: Bar-Cohen & Rohsenow."""
    p = air((ta + tb) / 2.0, clamp)
    el = max(_ra(p, ta - tb, s) * s / L, 1e-12)
    nu = (576.0 / el ** 2 + 2.873 / el ** 0.5) ** -0.5
    return nu * p['k'] / s


def fin_gap_optimum(ta, tb, L, clamp=False):
    """Bar-Cohen & Rohsenow optimum gap of vertical parallel plates, s_opt = 2.714 L Ra_L^(-1/4) (m)."""
    p = air((ta + tb) / 2.0, clamp)
    return 2.714 * L * max(_ra(p, ta - tb, L), 1e-12) ** -0.25


CORRELATIONS = {
    'natural-vertical': h_natural_vertical,
    'natural-horizontal-up': h_natural_horizontal('up'),
    'natural-horizontal-down': h_natural_horizontal('down'),
    'forced-plate': h_forced_plate,
}
#: characteristic length each correlation expects (said on the element kind)
LENGTHS = {'natural-vertical': 'plate height', 'natural-horizontal-up': 'area / perimeter',
           'natural-horizontal-down': 'half the shorter side', 'forced-plate': 'plate length along the flow'}

_H84 = 'Henninger, NASA RP-1121 (1984), normal emittance at room temperature (public domain)'
EMISSIVITY = {
    'aluminium-polished': {'value': 0.03, 'source': _H84 + ', buffed aluminium'},
    'aluminium-anodised-black': {'value': 0.82, 'source': _H84 + ', black anodise (lower of two samples, 0.82/0.86)'},
    'aluminium-anodised-clear': {'value': 0.76, 'source': _H84 + ', clear anodise (lower of two samples, 0.76/0.84)'},
    'stainless-machined': {'value': 0.14, 'source': _H84 + ', stainless steel machined'},
    'stainless-sandblasted': {'value': 0.38, 'source': _H84 + ', stainless steel sandblasted'},
    'copper-buffed': {'value': 0.03, 'source': _H84 + ', buffed copper'},
    'black-paint': {'value': 0.84, 'source': _H84 + ', black paints 0.84-0.94 over 15 products (lowest taken)'},
    'white-paint': {'value': 0.82, 'source': _H84 + ', white paints 0.82-0.92 (lowest taken)'},
    'wood-untreated': {'value': 0.84, 'source': 'Barreira et al., Sensors 21(6):1961 (2021) Table 7, emissometer '
                                                '(CC BY 4.0); species not stated'},
}

STREAM_FLUIDS = {
    'air': {'rho_kg_m3': 1.2046, 'cp_J_kgK': 1006.1, 'at_C': 20.0, 'source': AIR_SOURCE},
    'water': {'rho_kg_m3': 998.21, 'cp_J_kgK': 4184.1, 'at_C': 20.0,
              'source': 'CoolProp 8.1.0 (MIT), liquid water at 101325 Pa'},
}

_S92 = 'Scialdone, Clatterbuck, Wall, NASA TM-104554 (1992) (public domain)'
CONTACT = {
    'bare-metal': {'h_W_m2K': 142.0, 'source': _S92 + ' p.1: bare metal joint design value 9.16e-2 W/in2.C'},
    'silicone-grease': {'h_W_m2K': 558.0, 'source': _S92 + ' p.1: 0.36 W/in2.C (the cm2 figure prints 568)'},
    'thermal-pad': {'h_W_m2K': 5270.0, 'source': _S92 + ' abstract: Cho-Therm 1671 steady state 3.4 W/in2.C'},
}
