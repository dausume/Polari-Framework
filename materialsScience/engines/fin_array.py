"""
@cross-cutting
@module materialsScience.engines.fin_array

arc tsc-fin (2026-12-27): GENERAL COOLING FINS - one fin law for any part that is "wrapped" with fins (a motor case or
stator face, a board's heat spreader, an aluminium extrusion, any device that must shed heat to air). The rows that say
which fins sit on which part live in thermal_schematics (ThermalFinShape, ThermalFinArray, ThermalFinWrap); this file
holds only the mathematics, so the motor cards (motors.custom.axf_thermal) and the thermal schematics share one law.

Every fin is the one-dimensional fin equation  d2 theta / dx2 = m^2 theta,  m = sqrt(h P / (k A_c))  (heat conducted
along the fin, lost by convection from its faces; uniform h and k; temperature uniform across the thickness - a thin
fin, Biot = h t / 2k << 1, which the result reports). Closed forms, derived from that equation (mathematics, no data);
printed in open sources: straight fin with the corrected length w' = w + t/2, f' = tanh(a w') / (a w'),
a = sqrt(2q / kt) - Harper & Brown, NACA Report 158 (1923) p.6 and Eq. (5) (US Government, public domain); annular
fin - Bosnjakovic et al., Energies 12:1787 (2019) Eqs. (24)-(27) (CC BY 4.0); pin fin m^2 = hP / kA_c - Wikipedia "Fin
(extended surface)" (CC BY-SA 4.0), with Lc = L + A_c / P = L + D/4 derived (not found printed in an open source):

  straight (plate) fin, thickness t, height H:    m = sqrt(2 h / (k t))   (edges neglected: fin length >> t)
      tip convection by the corrected length Lc = H + t / 2:  eta = tanh(m Lc) / (m Lc)
  pin fin, diameter D, height H:                  m = sqrt(4 h / (k D)),  Lc = H + D / 4,  eta = tanh(m Lc) / (m Lc)
  annular fin of rectangular profile on a cylinder, base radius r1, tip radius r2 = r1 + H, thickness t
      (the same equation in radial coordinates: modified Bessel functions), r2c = r2 + t / 2:
      eta = 2 r1 / (m (r2c^2 - r1^2)) * [K1(m r1) I1(m r2c) - I1(m r1) K1(m r2c)] /
                                        [I0(m r1) K1(m r2c) + K0(m r1) I1(m r2c)]
  longitudinal fins along a cylinder (an extruded motor housing): straight fins, pitch measured round the base.

A fin array is a periodic cell; per unit BASE area it offers
    exposed base fraction  +  eta x fin area per base area
so the finned surface's conductance is  G = h A_base (f_exposed + eta a_fin)  and its effective h over the bare base
is  h_eff = h (f_exposed + eta a_fin).

Layered fins (a skin of a better conductor on a printed or cheap core, plan SRM_RADIAL_AND_HYBRID A2): heat runs along
the layers in parallel, so k_eff = sum(k_i t_i) / sum(t_i) over the fin thickness (in-plane; the layers' own
interface resistance is not counted - the thin-fin assumption treats the section as isothermal).

NOT here (the caller states it, or it is a gap): the convection coefficient h (thermal_schematics correlations), the
channel effect when fins are close in still air (plate h on every fin face is an UPPER bound then), radiation between
fins, spreading resistance from a small source into the base, the bond / contact under the base.
"""
import math

#: the fin shapes this law knows (thermal_schematics ThermalFinShape rows name them)
SHAPES = ('straight', 'pin', 'annular', 'longitudinal')
#: how the tip is counted: 'corrected' = tip convection by the corrected length, in eta AND in the fin area (the
#: closed forms above); 'legacy-area' = eta from the corrected length but fin area 2H/pitch (no tip area) - the
#: motor cards' sink_resistance before arc tsc-fin, kept so their numbers stay comparable
TIPS = ('corrected', 'legacy-area')


class FinError(ValueError):
    pass


def k_layered(layers):
    """layers [(k W/mK, thickness m)] -> (k_eff, total thickness): parallel conduction along the fin."""
    if not layers:
        raise FinError('no fin layers')
    tt = sum(float(t) for _, t in layers)
    if tt <= 0:
        raise FinError('fin layers have no thickness')
    return sum(float(k) * float(t) for k, t in layers) / tt, tt


def _tanh_eta(mL):
    return 1.0 if mL < 1e-9 else math.tanh(mL) / mL


def _annular_eta(m, r1, r2c):
    from scipy.special import i0, i1, k0, k1
    if r2c <= r1:
        raise FinError('annular fin tip radius %.4g is not beyond the base radius %.4g' % (r2c, r1))
    a, b = m * r1, m * r2c
    if a < 1e-9:
        raise FinError('annular fin with zero base radius')
    num = k1(a) * i1(b) - i1(a) * k1(b)
    den = i0(a) * k1(b) + k0(a) * i1(b)
    return (2.0 * r1 / (m * (r2c * r2c - r1 * r1))) * num / den


def cell(shape, h, k, dims, tip='corrected'):
    """One periodic cell of a fin array, per unit base area.

    shape 'straight' | 'longitudinal': dims fin_height_m, fin_thickness_m, pitch_m
          'pin':                        dims fin_height_m, pin_diameter_m, pitch_m (square pitch)
          'annular':                    dims fin_height_m, fin_thickness_m, pitch_m (axial), base_radius_m
    h W/m2K on the fin and exposed base faces; k W/mK of the fin (k_layered for skins).
    Returns dict eta, m, Lc_m, fin_area_per_base, exposed_fraction, multiplier (= f_exposed + eta a_fin; h_eff = h x
    multiplier), biot (h t / 2k: the thin-fin assumption wants << 1), basis."""
    if shape not in SHAPES:
        raise FinError('fin shape %r not in %s' % (shape, SHAPES))
    if tip not in TIPS:
        raise FinError('tip %r not in %s' % (tip, TIPS))
    if h <= 0 or k <= 0:
        raise FinError('h and k must be positive (h %g, k %g)' % (h, k))
    H = float(dims['fin_height_m'])
    p = float(dims['pitch_m'])
    if H < 0 or p <= 0:
        raise FinError('fin height must be >= 0 and pitch > 0')
    if shape == 'pin':
        D = float(dims['pin_diameter_m'])
        if D >= p:
            raise FinError('pin diameter %.4g fills the pitch %.4g' % (D, p))
        m = math.sqrt(4.0 * h / (k * D))
        Lc = H + D / 4.0
        eta = _tanh_eta(m * Lc)
        a_fin = math.pi * D * (Lc if tip == 'corrected' else H) / (p * p)
        f_exp = 1.0 - math.pi * D * D / (4.0 * p * p)
        t = D
        basis = 'pin fin, 1-D fin equation, corrected length H + D/4'
    else:
        t = float(dims['fin_thickness_m'])
        if t >= p:
            raise FinError('fin thickness %.4g fills the pitch %.4g' % (t, p))
        m = math.sqrt(2.0 * h / (k * t))
        Lc = H + t / 2.0
        if shape == 'annular':
            r1 = float(dims['base_radius_m'])
            r2c = r1 + Lc
            eta = _annular_eta(m, r1, r2c) if H > 0 else 1.0
            r_area = r2c if tip == 'corrected' else r1 + H
            a_fin = 2.0 * (r_area * r_area - r1 * r1) / (2.0 * r1 * p)     # 2 pi (r2^2 - r1^2) / (2 pi r1 p)
            basis = 'annular fin of rectangular profile, 1-D fin equation in radial coordinates (Bessel I, K)'
        else:
            eta = _tanh_eta(m * Lc)
            a_fin = 2.0 * (Lc if tip == 'corrected' else H) / p
            basis = ('straight fin, 1-D fin equation, corrected length H + t/2' +
                     (' (fins along a cylinder: pitch round the base)' if shape == 'longitudinal' else ''))
        f_exp = 1.0 - t / p
    if H == 0:
        eta, a_fin = 1.0, 0.0
    return dict(eta=eta, m=m, Lc_m=Lc, fin_area_per_base=a_fin, exposed_fraction=f_exp,
                multiplier=f_exp + eta * a_fin, biot=h * t / (2.0 * k), tip=tip, basis=basis)


def conductance(shape, h, k, dims, base_area_m2, tip='corrected'):
    """G W/K of a finned base of base_area_m2 (h on every face), with the cell record."""
    c = cell(shape, h, k, dims, tip)
    return h * base_area_m2 * c['multiplier'], c


def base_area(base):
    """the bare area the fins stand on: {'kind': 'flat', 'length_m', 'width_m'} | {'kind': 'cylinder',
    'diameter_m', 'length_m'} (outer surface, ends not counted) | {'kind': 'area', 'area_m2'}."""
    kind = base.get('kind')
    if kind == 'flat':
        return float(base['length_m']) * float(base['width_m'])
    if kind == 'cylinder':
        return math.pi * float(base['diameter_m']) * float(base['length_m'])
    if kind == 'area':
        return float(base['area_m2'])
    raise FinError('base kind %r not flat | cylinder | area' % kind)
