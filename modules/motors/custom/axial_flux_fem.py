"""
@module motors.custom.axial_flux_fem

Arc axf (axf-3): back-iron saturation of a coreless dual-rotor axial-flux motor by the saturating planar FEM engine
(materialsScience.engines.fem_planar_magnetostatic_nl). The machine is unrolled at the magnet pitch radius into an
(x, y) section: x along the circumference, y along the shaft; depth = the magnet diameter. Each disc magnet becomes
an area-equivalent bar (width pi R / 2 over depth 2 R) and is entered as its equivalent current sheets (an ideal
solenoid: the go / return conductor pair at its two sides, B_r h / mu0 ampere-turns each). The back-iron discs are
B-H regions; several pole pairs are modelled and the centre pair read.

Output: the ratio of the gap-field fundamental on the midplane with the saturating steel to the same model with
ideal iron (mu_r 1e5). Multiplying the 3-D analytic ideal-iron linkage (axial_flux.pm_card) by this ratio corrects it
for saturation (D-axf-7 amended): the 2-D section is only asked for the RATIO, so its 2-D geometry errors largely
cancel. Checked: mesh refinement, box margin and pole count move the v1909 ratio by < 0.01 (plan §12e).

Validity: 2-D at the mean radius (no radial variation of pole pitch or field, no end effects at the disc's inner and
outer edges); magnets mu_r = 1; the steel's B-H curve as named (frohlich-iron is a MODEL curve, its initial
permeability assumed); no armature reaction (coreless stator, small currents).
"""
import math

MM = 1e-3
POLES_MODELLED = 8
DELTA_M = 0.25 * MM


def _section(P, t_iron, iron, Br):
    R = float(P['magnet_d_mm']) * MM / 2
    h = float(P['magnet_h_mm']) * MM
    G = 2 * float(P['gap_mm']) * MM + float(P['stator_axial_mm']) * MM
    rp = float(P['magnet_pitch_radius_mm']) * MM
    tau = 2 * math.pi * rp / int(P['magnets_per_rotor'])
    w = math.pi * R / 2
    mx, my = 2 * tau, 10 * MM
    H = 2 * t_iron + 2 * h + G
    width, height = POLES_MODELLED * tau + 2 * mx, H + 2 * my
    coils, regions = [], []
    for i in range(POLES_MODELLED):
        xc, s = mx + (i + 0.5) * tau, (-1) ** i
        for y0 in (t_iron, t_iron + h + G):
            coils.append(dict(x0=xc - w / 2, x1=xc - w / 2 + DELTA_M, y0=my + y0, y1=my + y0 + h, sign=s, turns=1))
            coils.append(dict(x0=xc + w / 2 - DELTA_M, x1=xc + w / 2, y0=my + y0, y1=my + y0 + h, sign=-s, turns=1))
    if iron:
        for y0 in (0.0, H - t_iron):
            regions.append(dict(iron, x0=mx - tau / 2, x1=width - mx + tau / 2, y0=my + y0, y1=my + y0 + t_iron))
    return dict(width=width, height=height, depth=2 * R, coils=coils, regions=regions, tau=tau, mx=mx,
                y_mid=my + t_iron + h + G / 2, current=Br * h / (4e-7 * math.pi))


def _fundamental(sec, refine):
    import numpy as np
    from scipy.interpolate import LinearNDInterpolator
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl
    r = solve_planar_magnetostatic_nl(sec['width'], sec['height'], sec['depth'], coils=sec['coils'],
                                      regions=sec['regions'], turns=1.0, current=sec['current'], refine=refine,
                                      include_field=True, mesh_focus={'cell_m': 0.5 * MM})
    if not r.get('ok'):
        return None, r.get('error', 'solve refused')
    pts = np.array(r['field']['points'])
    if pts.shape[0] == 2:
        pts = pts.T
    ip = LinearNDInterpolator(pts, np.array(r['field']['aZ']))
    tau = sec['tau']
    xs = sec['mx'] + 3 * tau + np.linspace(0.0, 2 * tau, 129)[:-1]
    a = ip(xs, np.full_like(xs, sec['y_mid']))
    by = -np.gradient(a, xs[1] - xs[0])
    b1 = float(abs(np.fft.rfft(by)[1]) * 2 / len(by))
    rm = r.get('regionMeanBT')
    return dict(b1_t=round(b1, 5), iron_mean_b_t=round(float(rm[0]), 3) if rm else None,
                newton=r.get('newtonIterations'), dofs=r.get('dofs')), None


#: keys that change only the thermal / rating side, never the 2-D magnetic section
_NON_MAGNETIC = ('thermal_path', 't_ambient_c', 't_winding_max_c', 'h_w_m2k', 'bus_v')
_SAT_CACHE = {}


def saturation_ratio(P, Br, bh='frohlich-iron', mu_ri=1000.0, refine=4):
    """-> (dict with ratio, b1 ideal / saturating / no iron, iron mean B) or (None, refusal). Cached on the
    magnetic inputs only (thermal / rating keys excluded), so a campaign's potting / ambient variants share it."""
    import json
    key = (json.dumps({k: v for k, v in P.items() if k not in _NON_MAGNETIC}, sort_keys=True, default=str),
           float(Br), bh, float(mu_ri), int(refine))
    if key not in _SAT_CACHE:
        _SAT_CACHE[key] = _saturation_ratio(P, Br, bh, mu_ri, refine)
    return _SAT_CACHE[key]


def _saturation_ratio(P, Br, bh='frohlich-iron', mu_ri=1000.0, refine=4):
    t = float(P.get('back_iron_t_mm', 0.0) or 0.0) * MM
    if t <= 0:
        return None, 'no back iron: nothing saturates'
    from materialsScience.engines.bh_curves import CURVES as _CV
    _model = (_CV.get(bh) or {}).get('kind') == 'frohlich'
    iron = dict(bh=bh, mu_ri=mu_ri) if _model else dict(bh=bh)
    ideal, err = _fundamental(_section(P, t, dict(mu_r=1e5), Br), refine)
    if err:
        return None, err
    sat, err = _fundamental(_section(P, t, iron, Br), refine)
    if err:
        return None, err
    air, err = _fundamental(_section(P, t, None, Br), refine)
    if err:
        return None, err
    return dict(ratio=round(sat['b1_t'] / ideal['b1_t'], 4), no_iron_ratio=round(air['b1_t'] / ideal['b1_t'], 4),
                ideal=ideal, saturating=sat, no_iron=air, curve=bh, mu_ri=mu_ri if _model else None,
                refine=refine, poles_modelled=POLES_MODELLED,
                method='saturating planar FEM (fem_planar_magnetostatic_nl), unrolled at the pitch radius'), None
