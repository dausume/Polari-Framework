"""
@module materialsScience.engines.bh_curves

Nonlinear soft-magnetic material laws for the saturating field solves (mpe-9 saturation slice): H(B), dH/dB, the
reluctivity nu = H/B and its derivative, and the stored energy density w(B) = integral_0^B H dB'. Every curve carries
its source, licence and what is assumed; nothing is defaulted.

Curves (CURVES):
  M400-50A        pyleecan's material file (Apache-2.0), 44 measured-style points to 2.3 T at 170 kA/m. The file does
                  not say where its points come from: the curve is "typical M400-50A as shipped by pyleecan", not a
                  certified datasheet. Initial slope mu_r 3979 (0.5 T at 100 A/m), matching the existing
                  opt-electrical-steel row (mu_r_eff 4000). Its last segment already has slope mu0 (fully saturated),
                  so past 170 kA/m the curve continues on the exact asymptote B = J_s + mu0 H, J_s = 2.3 - mu0 170e3.
  frohlich-iron   a MODEL curve (Frohlich-Kennelly, J = J_s H / (H_k + H), B = mu0 H + J) for low-carbon steel, for
                  which no openly licensed curve was found (FEMM's are under the non-commercial Aladdin licence and
                  scanned from a copyrighted handbook). J_s = mu0 M_s of iron, M_s = 1707 G at room temperature
                  (Kittel, Introduction to Solid State Physics, table of ferromagnetic crystals) -> 2.145 T: an upper
                  bound for 1010-class steel (carbon and impurities lower it a little). H_k from the initial
                  permeability: dB/dH at 0 = mu0 + J_s / H_k = mu0 mu_ri. mu_ri is a parameter (the demo's mild-steel
                  core says 1000, ASSUMED). The knee's shape is the model's, not measured.

Validity: anhysteretic (single-valued) curves, no hysteresis, no temperature dependence, isotropic. Above the last
table point the asymptote is exact physics for a saturated ferromagnet; below it the table is interpolated by PCHIP
in (B, H), monotone, so the energy w(B) is convex and a Newton field solve has a unique solution.
"""
import math

MU0 = 4e-7 * math.pi

_M400_POINTS = [
    [0.0, 0.0], [100.0, 0.5], [150.0, 0.7], [180.0, 0.8], [200.0, 0.9], [250.0, 1.0], [300.0, 1.05], [350.0, 1.1],
    [450.0, 1.15], [550.0, 1.2], [650.0, 1.225], [750.0, 1.25], [850.0, 1.275], [950.0, 1.3], [1100.0, 1.325],
    [1250.0, 1.35], [1400.0, 1.375], [1550.0, 1.4], [1700.0, 1.425], [1900.0, 1.45], [2150.0, 1.475], [2450.0, 1.5],
    [2750.0, 1.525], [3150.0, 1.55], [3600.0, 1.575], [4100.0, 1.6], [4700.0, 1.625], [5250.0, 1.65], [6000.0, 1.675],
    [6700.0, 1.7], [7500.0, 1.725], [8650.0, 1.75], [9500.0, 1.775], [10750.0, 1.8], [14500.0, 1.85], [19500.0, 1.9],
    [25000.0, 1.95], [33000.0, 2.0], [44000.0, 2.05], [57000.0, 2.1], [74000.0, 2.15], [96000.0, 2.2],
    [130000.0, 2.25], [170000.0, 2.3]]

_SG = 'Sgobba S. (CERN), Physics and measurements of magnetic materials, CERN-2010-004, arXiv:1103.1069 (CC BY 3.0)'
_US = 'US 5,643,370 (Armco, expired full term) Eq. 1: rho[uOhm cm] = 9.2 + 12.2 Si + 4.6 (Mn + Cr) + 2 Cu + Ni (Mn, Cr, Cu, Ni taken 0)'

CURVES = {
    'M400-50A': {
        'kind': 'table', 'H_A_m': [p[0] for p in _M400_POINTS], 'B_T': [p[1] for p in _M400_POINTS],
        'material': 'non-oriented electrical steel M400-50A (EN 10106 grade name)',
        'source': 'pyleecan pyleecan/Data/Material/M400-50A.json, mag.BH_curve (Eomys/pyleecan master, fetched '
                  '2026-12-05, file sha256 07ea4b2de170371a0a9178b343b35288cf0cab5111b35d7f10056070e0c4dbee); '
                  'the file gives no origin for its points',
        'licence': 'Apache-2.0 (pyleecan repository licence)',
        'resistivity_ohm_m': 4.6e-7,
        'resistivity_source': 'same file, elec.rho (pyleecan SI convention, ohm m; unit not written in the file)',
        'labels': ['typical-grade curve as shipped by pyleecan, origin not stated: not a certified datasheet'],
    },
    'frohlich-iron': {
        'kind': 'frohlich', 'J_s_T': MU0 * 1707e3, 'mu_ri': None,
        'material': 'low-carbon steel, MODEL curve',
        'source': 'Frohlich-Kennelly form; J_s = mu0 M_s, M_s(iron, room temperature) = 1707 G = 1.707e6 A/m (Kittel, '
                  'Introduction to Solid State Physics, ferromagnetic crystals table); mu_ri given by the caller',
        'licence': 'derived here from a physical constant (no data file)',
        'resistivity_ohm_m': 1.0 / 8.41e6,
        'resistivity_source': 'conductivity 8.41 MS/m for 1010 steel, ASM Metals Handbook Desk Edition, as quoted on '
                              'femm.info/wiki/SoftMagneticMaterials (value only; FEMM data files are not used)',
        'labels': ['MODEL B-H curve (shape assumed, J_s of pure iron is an upper bound, mu_ri from the spec)'],
    },
    # arc mrg (mrg-3s): iron / silicon-steel grades as MODEL Frohlich curves (no open measured B-H table per grade);
    # J_s and resistivity cited per grade, mu_ri is given by the caller with its own basis
    'frohlich-fe-pure': {
        'kind': 'frohlich', 'J_s_T': 2.15, 'mu_ri': None, 'si_wt_pct': 0.0,
        'material': 'pure (electrolytic / H2-annealed) iron, MODEL curve',
        'source': 'J_s ~2.15 T: %s' % _SG,
        'licence': 'CC BY 3.0 (source); curve shape assumed',
        'resistivity_ohm_m': 105.0e-9,
        'resistivity_source': 'electrolytic iron 105.0 nOhm m at 300 K (RRR 22.5), Hust & Lankford, NBS SP 260-90 '
                              '(1984), US government work, measured',
        'labels': ['MODEL B-H curve (Frohlich shape assumed, J_s cited, mu_ri from the spec)'],
    },
    'frohlich-fesi-1': {
        'kind': 'frohlich', 'J_s_T': 2.10, 'mu_ri': None, 'si_wt_pct': 1.0,
        'material': 'low-silicon steel ~1 % Si, MODEL curve',
        'source': 'J_s 2.10 T INTERPOLATED (2.15 - 0.054 x %%Si) between pure iron (%s) and 6.5 %% Si 1.79 T measured '
                  '(Hiratani et al., AIP Advances 8, 056122, 2018, CC BY 4.0): no open measurement at 1 %% Si' % _SG,
        'licence': 'CC BY (sources); value derived here',
        'resistivity_ohm_m': (9.2 + 12.2 * 1.0) * 1e-8,
        'resistivity_source': _US,
        'labels': ['MODEL B-H curve; J_s interpolated, not measured'],
    },
    'frohlich-fesi-3': {
        'kind': 'frohlich', 'J_s_T': 2.0, 'mu_ri': None, 'si_wt_pct': 3.0,
        'material': 'conventional non-oriented electrical steel ~3 % Si, MODEL curve',
        'source': 'J_s ~2.0 T for 3-3.5 %% Si: %s' % _SG,
        'licence': 'CC BY 3.0 (source); curve shape assumed',
        'resistivity_ohm_m': (9.2 + 12.2 * 3.0) * 1e-8,
        'resistivity_source': _US,
        'labels': ['MODEL B-H curve (Frohlich shape assumed, J_s cited, mu_ri from the spec)'],
    },
    'frohlich-fesi-6.5': {
        'kind': 'frohlich', 'J_s_T': 1.79, 'mu_ri': None, 'si_wt_pct': 6.5,
        'material': 'high-silicon steel 6.5 % Si (CVD-siliconised sheet), MODEL curve',
        'source': 'J_s 1.79 T measured on CVD 6.5 % Si sheet: Hiratani et al., AIP Advances 8, 056122 (2018)',
        'licence': 'CC BY 4.0 (source); curve shape assumed',
        'resistivity_ohm_m': (9.2 + 12.2 * 6.5) * 1e-8,
        'resistivity_source': _US,
        'labels': ['MODEL B-H curve (Frohlich shape assumed, J_s measured, mu_ri from the spec)'],
    },
}


class BHCurve:
    """Single-valued B-H law. Methods take |B| in T (arrays or scalars) and work on the magnitude."""

    def __init__(self, name, mu_ri=None, stack=None):
        """stack: lamination stacking factor k in (0, 1] (arc mrg, mrg-3). The region is a stack of sheets with the
        flux ALONG them, homogenised: B = k B_steel(H) + (1 - k) mu0 H (the same H in steel and the gaps between
        sheets). Flux ACROSS the sheets is not this law (the gaps are in series): the caller must orient the stack.
        For the Frohlich model this is exactly a Frohlich curve with J_s -> k J_s and (mu_ri - 1) -> k (mu_ri - 1);
        a table is transformed point by point. None or 1 = solid."""
        import numpy as np
        if name not in CURVES:
            raise ValueError('unknown B-H curve %r (known: %s)' % (name, ', '.join(sorted(CURVES))))
        k = 1.0 if stack in (None, '', 0) else float(stack)
        if not 0.0 < k <= 1.0:
            raise ValueError('stacking factor must be in (0, 1], got %r' % stack)
        self.name, self.spec = name, dict(CURVES[name])
        self.stack = k
        if k < 1.0:
            self.spec['stacking_factor'] = k
        self._np = np
        if self.spec['kind'] == 'table':
            from scipy.interpolate import PchipInterpolator
            h = np.asarray(self.spec['H_A_m'], float)
            b = np.asarray(self.spec['B_T'], float)
            if k < 1.0:
                b = k * b + (1.0 - k) * MU0 * h
            if np.any(np.diff(b) <= 0) or np.any(np.diff(h) <= 0) or b[0] != 0 or h[0] != 0:
                raise ValueError('B-H table must start at (0, 0) and increase in both H and B')
            self._h_of_b = PchipInterpolator(b, h)
            self._dh = self._h_of_b.derivative()
            self._w = self._h_of_b.antiderivative()
            self.b_last, self.h_last = float(b[-1]), float(h[-1])
            self.J_s = self.b_last - MU0 * self.h_last
            self.mu_ri = 1.0 / (MU0 * float(self._dh(0.0)))
        else:
            if not (mu_ri and mu_ri > 1):
                raise ValueError('the %s model needs mu_ri > 1 (initial relative permeability, with its source)' % name)
            # the solid steel's knee field H_k is unchanged by stacking; J_s and (mu_ri - 1) scale by k
            H_k = float(self.spec['J_s_T']) / (MU0 * (float(mu_ri) - 1.0))
            self.J_s = k * float(self.spec['J_s_T'])
            self.mu_ri = 1.0 + k * (float(mu_ri) - 1.0)
            self.H_k = H_k
            self.spec['mu_ri'] = self.mu_ri

    # --- H(B) and its derivative ------------------------------------------------------------------------------------
    def H(self, b):
        np = self._np
        b = np.abs(np.asarray(b, float))
        if self.spec['kind'] == 'table':
            out = np.where(b <= self.b_last, self._h_of_b(np.minimum(b, self.b_last)),
                           (b - self.J_s) / MU0)
            return out
        # Frohlich: mu0 H^2 + (mu0 H_k + J_s - B) H - B H_k = 0, positive root, written without cancellation
        c = MU0 * self.H_k + self.J_s - b
        disc = np.sqrt(c * c + 4.0 * MU0 * b * self.H_k)
        return np.where(c > 0, 2.0 * b * self.H_k / (c + disc), (disc - c) / (2.0 * MU0))

    def dHdB(self, b):
        np = self._np
        b = np.abs(np.asarray(b, float))
        if self.spec['kind'] == 'table':
            return np.where(b <= self.b_last, self._dh(np.minimum(b, self.b_last)), 1.0 / MU0)
        h = self.H(b)
        return 1.0 / (MU0 + self.J_s * self.H_k / (self.H_k + h) ** 2)

    def w(self, b):
        """Stored energy density integral_0^|B| H dB' (J/m^3)."""
        np = self._np
        b = np.abs(np.asarray(b, float))
        if self.spec['kind'] == 'table':
            w_last = float(self._w(self.b_last))
            tail = self.h_last * (b - self.b_last) + 0.5 * (b - self.b_last) ** 2 / MU0
            return np.where(b <= self.b_last, self._w(np.minimum(b, self.b_last)), w_last + tail)
        h = self.H(b)
        # integral H dB = B H - integral B dH, integral_0^H B dH' = mu0 H^2 / 2 + J_s (H - H_k ln(1 + H / H_k))
        return b * h - (0.5 * MU0 * h * h + self.J_s * (h - self.H_k * np.log1p(h / self.H_k)))

    # --- reluctivity for the Newton solve ---------------------------------------------------------------------------
    def nu(self, b):
        """H / B (m/H); the B -> 0 limit is dH/dB(0)."""
        np = self._np
        b = np.abs(np.asarray(b, float))
        small = b < 1e-9
        return np.where(small, self.dHdB(0.0) + 0.0 * b, self.H(np.where(small, 1.0, b)) / np.where(small, 1.0, b))

    def dnu_db2(self, b):
        """d nu / d(B^2) = (B dH/dB - H) / (2 B^3); 0 at B -> 0 (nu is even and smooth in B there)."""
        np = self._np
        b = np.abs(np.asarray(b, float))
        small = b < 1e-6
        bb = np.where(small, 1.0, b)
        return np.where(small, 0.0, (bb * self.dHdB(bb) - self.H(bb)) / (2.0 * bb ** 3))

    def describe(self):
        return {'name': self.name, 'kind': self.spec['kind'], 'material': self.spec['material'],
                'source': self.spec['source'], 'licence': self.spec['licence'], 'mu_ri': self.mu_ri,
                'J_s_T': self.J_s, 'labels': self.spec['labels'],
                'resistivity_ohm_m': self.spec.get('resistivity_ohm_m'),
                'resistivity_source': self.spec.get('resistivity_source')}


def stacked_curve(base, stacking_factor, orientation='along', source=''):
    """mpe-17 V4: register (idempotently) and return the NAME of a homogenised laminated-stack curve built from a
    table curve, so regions use it by name ({'bh': name}) and the solver is unchanged.
      along   flux in the sheet plane (parallel paths): B_eff(H) = SF B(H) + (1 - SF) mu0 H
      across  flux through the sheets (series: every coat is an air-like gap): H_eff(B) = SF H(B) + (1 - SF) B / mu0
    SF = steel thickness / (steel + coats) (electrical_steel_laminations.stack_factor). Both keep slope mu0 on the
    saturated asymptote (SF mu0 + (1 - SF) mu0). 'across' exists to SHOW why a stack must lie along the flux."""
    spec = CURVES.get(base)
    if spec is None or spec['kind'] != 'table':
        raise ValueError('stacked curves are built from a table curve (%r is not one)' % base)
    sf = float(stacking_factor)
    if not 0 < sf <= 1:
        raise ValueError('stacking factor must be in (0, 1]')
    if orientation not in ('along', 'across'):
        raise ValueError("orientation is 'along' or 'across'")
    name = '%s@stack-%s-sf%.6f' % (base, orientation, sf)
    if name not in CURVES:
        h0, b0 = list(spec['H_A_m']), list(spec['B_T'])
        if orientation == 'along':
            h, b = h0, [sf * bb + (1 - sf) * MU0 * hh for hh, bb in zip(h0, b0)]
        else:
            b, h = b0, [sf * hh + (1 - sf) * bb / MU0 for hh, bb in zip(h0, b0)]
        CURVES[name] = dict(spec, H_A_m=h, B_T=b, stacking_factor=sf, orientation=orientation, base=base,
                            material='%s laminated stack, flux %s the sheets, SF %.4f' % (spec['material'],
                                                                                         orientation, sf),
                            source='homogenised from %s (%s); SF %s' % (base, spec['source'][:80], source or 'given'),
                            labels=list(spec['labels']) + ['homogenised laminated stack (flux %s the sheets): no '
                                                           'inter-sheet fringing, no in-sheet anisotropy' % orientation])
    return name


def curve(name, mu_ri=None):
    return BHCurve(name, mu_ri=mu_ri)
