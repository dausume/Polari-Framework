"""
@module materialsScience.field_fixtures

mpe-2: the producer fixtures Codex asked for (codex-outbox 2026-12-05), written through field_results so each one
passes the same refusal list a consumer runs. Every value is either the unchanged output of an existing engine or a
closed form from engines/analytic_references.py (derivation in its docstring), so a render can be checked against a
number known in advance.

    F1 magnetic-vector   2d-planar, FEM (fem_engine.solve_magnetostatic_2d): two opposite coil sides in slots of an
                         iron block; A_z (point) as solved, B = curl A_z (cell), regions iron / coil+ / coil- / air
    F2 thermal-gradient  2d-planar, closed form (slab with uniform source): T_K (point) parabolic across the slab,
                         q_W_m2 (cell) = -k dT/dx; tolerance band from k +/- 5 %; uncertainty band absent
    F3 uniform-vector    2d-planar, closed form (long solenoid): uniform B = (0, B0, 0) in the bore section, with the
                         A_z = -B0 x whose curl it is (so curl_az is checked on an exact linear field)
    F4a axisym-azimuthal 2d-axisymmetric, closed form (Ampere): tube conductor carrying axial current; J (0, 0, J_z) and
                         B (0, B_theta, 0) in basis (r, theta, z)
    F4b axisym-radial    2d-axisymmetric, closed form (Lame, open ends): pressurised tube; u (u_r, 0, 0), sigma_r, sigma_t

`write_fixtures(out_dir)` writes all five; `fixtures_analysis` is the AnalysisDefinition entry point.
"""
import math

from materialsScience import field_results as fr
from materialsScience.engines import analytic_references as ar

MU0 = ar.MU0

#: the accountability of a closed form sampled on a display mesh (stated per point, reasons included)
ANALYTIC_AP = {
    'AP1': {'state': 'passed', 'reason': 'physics, dimension and simplification stated on the fixture'},
    'AP2': {'state': 'passed', 'reason': 'the field IS the closed-form reference (analytic_references, derived)'},
    'AP3': {'state': 'not-applicable', 'reason': 'closed form evaluated at nodes / centroids: no discretisation error'},
    'AP4': {'state': 'passed', 'reason': 'fixture inputs are exact by declaration (k carries a stated +/-5 % in F2)'},
    'AP5': {'state': 'not-yet', 'reason': 'a fixture describes no real part, so no simplification is justified'},
}


def _acc(points):
    return {'level': fr.accountability_level(points), 'points': points}


def _analytic_solver(method):
    return {'tier': 'T0', 'library': 'polari analytic_references', 'version': 'mpe-1', 'linearity': 'linear',
            'method': method}


def _centroids(pts, tris):
    import numpy as np
    return np.asarray(pts)[np.asarray(tris)].mean(axis=1)


def _inside(c, rect):
    return rect['x0'] <= c[0] <= rect['x1'] and rect['y0'] <= c[1] <= rect['y1']


# ------------------------------------------------------------------------------------------------------------------

F1_IRON = {'x0': 0.005, 'y0': 0.005, 'x1': 0.055, 'y1': 0.035, 'mu_r': 1000}
F1_COILS = [{'x0': 0.020, 'y0': 0.012, 'x1': 0.026, 'y1': 0.028, 'sign': 1},
            {'x0': 0.034, 'y0': 0.012, 'x1': 0.040, 'y1': 0.028, 'sign': -1}]
F1_ARGS = dict(width=0.06, height=0.04, regions=[F1_IRON], coils=F1_COILS, turns=50, current=0.2, depth=0.02,
               refine=3, include_field=True, flux_cut=((0.023, 0.02), (0.037, 0.02)))


def f1_magnetic_vector():
    from materialsScience.engines.fem_engine import solve_magnetostatic_2d
    res = solve_magnetostatic_2d(**F1_ARGS)
    if not res.get('ok'):
        return res
    import numpy as np
    pts = np.asarray(res['field']['points'], dtype=float)
    tris = np.asarray(res['field']['triangles'])
    rid = []
    for c in _centroids(pts, tris):
        rid.append(2 if _inside(c, F1_COILS[0]) else 3 if _inside(c, F1_COILS[1]) else
                   1 if _inside(c, F1_IRON) else 0)
    regions = {'0': {'name': 'air', 'part_ref': ''}, '1': {'name': 'iron block (mu_r 1000)', 'part_ref': ''},
               '2': {'name': 'coil side + (50 turns x 0.2 A, out of plane)', 'part_ref': ''},
               '3': {'name': 'coil side - (return)', 'part_ref': ''}}
    points = {'AP1': {'state': 'passed', 'reason': 'linear planar magnetostatics; Dirichlet A_z = 0 box stated'},
              'AP2': {'state': 'not-yet', 'reason': 'no analytic reference compared for this geometry in this run'}}
    m, p, t, arrays = fr.from_magnetostatic_2d(
        res, 'F1-magnetic-vector', run_ref='fixture:F1', regions=regions, region_of_cell=rid, accountability=_acc(points),
        labels=['fixture: two slotted coil sides in an iron block, depth 0.02 m'])
    m['notes'] += ' flux-cut/energy ratio=%r (thick coil sides: centre-point linkage overstates)' % res['crossCheckRatio']
    m['check'] = {'peakBT_engine': res['peakBT'], 'inductanceH': res['inductanceH']}
    return fr.write_field_result(_OUT[0], m, p, t, arrays)


# ------------------------------------------------------------------------------------------------------------------

F2 = {'t_m': 0.02, 'k_w_mk': 15.0, 'q_w_m3': 3.0e6, 'T_face_K': 300.0, 'height_m': 0.01, 'k_tol': 0.05}


def f2_thermal_gradient():
    """Slab 0 <= x <= t, both faces at T_face, uniform source q: T = T_face + q x (t - x) / (2 k) (Incropera 3.5);
    peak rise q t^2 / (8 k) at x = t/2 (the slab_conduction cell's value). Heat flux q_x = -k dT/dx = -q (t/2 - x),
    so the flux runs outward from the mid-plane. Tolerance band from k in [k(1-tol), k(1+tol)]: the rise is ~ 1/k."""
    import numpy as np
    s = F2
    pts, tris = fr.structured_triangles(0.0, s['t_m'], 0.0, s['height_m'], 20, 4)
    x = pts[:, 0]

    def temp(k):
        return s['T_face_K'] + s['q_w_m3'] * x * (s['t_m'] - x) / (2.0 * k)
    xc = _centroids(pts, tris)[:, 0]
    qx = -s['q_w_m3'] * (s['t_m'] / 2.0 - xc)
    arrays = {'T_K': temp(s['k_w_mk']),
              'T_K__tol_lo': temp(s['k_w_mk'] * (1 + s['k_tol'])),
              'T_K__tol_hi': temp(s['k_w_mk'] * (1 - s['k_tol'])),
              'q_W_m2': np.stack([qx, np.zeros_like(qx), np.zeros_like(qx)], axis=1)}
    ref = ar.slab_conduction({'k_w_mk': s['k_w_mk'], 'thickness_m': s['t_m'], 'area_m2': 1.0, 'delta_t_k': 0.0,
                              'q_w_m3': s['q_w_m3']})
    m = {'name': 'F2-thermal-gradient', 'run_ref': 'fixture:F2', 'step': 0,
         'sample': {'kind': 'static', 'time_s': None}, 'dimension': '2d-planar', 'reduction': {},
         'frame': fr.planar_frame(),
         'fields': [fr.field('T_K', 'K', 'point', description='temperature', bands=('tol_lo', 'tol_hi')),
                    fr.field('q_W_m2', 'W/m2', 'cell', kind='vector', description='heat flux -k grad T at centroid')],
         'solver': _analytic_solver('closed form: slab with uniform source, faces held (Incropera 3.5)'),
         'accountability': _acc(dict(ANALYTIC_AP)),
         'labels': ['fixture: 1-D slab drawn as a 2-D strip (no y variation)',
                    'tolerance band: k +/- 5 %; uncertainty band not assessed (absent, not zero)'],
         'check': {'peak_rise_K': s['q_w_m3'] * s['t_m'] ** 2 / (8 * s['k_w_mk']),
                   'slab_conduction_cell': ref}}
    return fr.write_field_result(_OUT[0], m, pts, tris, arrays)


# ------------------------------------------------------------------------------------------------------------------

F3 = {'turns': 400, 'current_a': 1.5, 'length_m': 0.2, 'bore_half_m': 0.01}


def f3_uniform_vector():
    """The bore section of a long solenoid whose axis is +y: B = mu0 N I / L along +y everywhere inside (Ampere,
    Griffiths ex. 5.9). The planar vector potential with that curl is A_z = -B0 x (curl(A_z e_z) = (dA/dy, -dA/dx))."""
    import numpy as np
    s = F3
    b0 = ar.long_solenoid_b({'turns': s['turns'], 'current_a': s['current_a'], 'length_m': s['length_m']})['B_T']
    h = s['bore_half_m']
    pts, tris = fr.structured_triangles(-h, h, -2 * h, 2 * h, 6, 12)
    n = len(tris)
    arrays = {'A_z_Wb_m': -b0 * pts[:, 0],
              'B_T': np.tile([0.0, b0, 0.0], (n, 1))}
    m = {'name': 'F3-uniform-vector', 'run_ref': 'fixture:F3', 'step': 0,
         'sample': {'kind': 'static', 'time_s': None}, 'dimension': '2d-planar', 'reduction': {},
         'frame': fr.planar_frame(),
         'fields': [fr.field('A_z_Wb_m', 'Wb/m', 'point', description='A_z = -B0 x'),
                    fr.field('B_T', 'T', 'cell', kind='vector', description='uniform B0 along +y')],
         'solver': _analytic_solver('closed form: long solenoid B = mu0 N I / L (Griffiths ex. 5.9)'),
         'accountability': _acc(dict(ANALYTIC_AP)),
         'labels': ['fixture: ideal (infinitely long) solenoid interior; end effects absent by assumption'],
         'check': {'B0_T': b0, 'B_from_curl_of_A_z': fr.curl_az(pts, tris, arrays['A_z_Wb_m'])[0].tolist()}}
    return fr.write_field_result(_OUT[0], m, pts, tris, arrays)


# ------------------------------------------------------------------------------------------------------------------

F4A = {'a_m': 0.004, 'b_m': 0.006, 'current_a': 100.0, 'r_max_m': 0.012, 'z_half_m': 0.01}


def b_theta_tube(r, a, b, current):
    """Ampere on a circle of radius r around a tube a <= r <= b carrying I uniformly along +z:
    B 2 pi r = mu0 I_enclosed;  I_enc = 0 (r < a), I (r^2 - a^2)/(b^2 - a^2) (a <= r <= b), I (r > b)."""
    if r < a:
        return 0.0
    enc = current * (min(r, b) ** 2 - a * a) / (b * b - a * a)
    return MU0 * enc / (2.0 * math.pi * r)


def f4a_axisym_azimuthal():
    import numpy as np
    s = F4A
    pts, tris = fr.structured_triangles(0.0, s['r_max_m'], -s['z_half_m'], s['z_half_m'], 24, 8)
    rc = _centroids(pts, tris)[:, 0]
    j = s['current_a'] / (math.pi * (s['b_m'] ** 2 - s['a_m'] ** 2))
    wall = (rc >= s['a_m']) & (rc <= s['b_m'])
    bt = np.array([b_theta_tube(r, s['a_m'], s['b_m'], s['current_a']) for r in rc])
    zeros = np.zeros_like(rc)
    arrays = {'B_T': np.stack([zeros, bt, zeros], axis=1),
              'J_A_m2': np.stack([zeros, zeros, np.where(wall, j, 0.0)], axis=1),
              'region_id': np.where(rc < s['a_m'], 0, np.where(wall, 1, 2)).astype(np.int32)}
    m = {'name': 'F4a-axisym-azimuthal', 'run_ref': 'fixture:F4a', 'step': 0,
         'sample': {'kind': 'static', 'time_s': None}, 'dimension': '2d-axisymmetric',
         'reduction': {'axis': {'point': [0.0, 0.0, 0.0], 'direction': [0.0, 0.0, 1.0]}},
         'frame': fr.axisymmetric_frame(),
         'fields': [fr.field('B_T', 'T', 'cell', kind='vector', basis='cylindrical',
                             description='azimuthal B of an axial current, at cell centroids'),
                    fr.field('J_A_m2', 'A/m2', 'cell', kind='vector', basis='cylindrical',
                             description='axial current density, uniform in the wall')],
         'regions': {'0': {'name': 'bore (air)', 'part_ref': ''}, '1': {'name': 'tube wall (conductor)',
                                                                       'part_ref': ''},
                     '2': {'name': 'outside (air)', 'part_ref': ''}},
         'solver': _analytic_solver("closed form: Ampere's law on a tube conductor"),
         'accountability': _acc(dict(ANALYTIC_AP)),
         'labels': ['fixture: infinitely long tube; B is independent of z'],
         'render_labels': [fr.REVOLVED_LABEL],
         'check': {'B_theta_at_b_T': MU0 * s['current_a'] / (2 * math.pi * s['b_m']), 'J_z_A_m2': j}}
    return fr.write_field_result(_OUT[0], m, pts, tris, arrays)


# ------------------------------------------------------------------------------------------------------------------

F4B = {'p_inner_pa': 20e6, 'a_m': 0.01, 'b_m': 0.02, 'e_pa': 200e9, 'nu': 0.3, 'z_half_m': 0.01}


def u_r_lame(r, p, a, b, e, nu):
    """Radial displacement of an open-ended (plane-stress) Lame cylinder: the hoop strain is u/r, and Hooke's law in
    plane stress gives u/r = (sigma_t - nu sigma_r)/E with sigma_r = A - B/r^2, sigma_t = A + B/r^2 (thick_cylinder),
    so u = [(1 - nu) A r + (1 + nu) B / r] / E."""
    A = p * a * a / (b * b - a * a)
    B = A * b * b
    return ((1 - nu) * A * r + (1 + nu) * B / r) / e


def f4b_axisym_radial():
    import numpy as np
    s = F4B
    pts, tris = fr.structured_triangles(s['a_m'], s['b_m'], -s['z_half_m'], s['z_half_m'], 10, 10)
    r = pts[:, 0]
    ur = np.array([u_r_lame(x, s['p_inner_pa'], s['a_m'], s['b_m'], s['e_pa'], s['nu']) for x in r])
    sig = [ar.thick_cylinder({'p_inner_pa': s['p_inner_pa'], 'a_m': s['a_m'], 'b_m': s['b_m'], 'r_m': float(x)})
           for x in r]
    zeros = np.zeros_like(r)
    arrays = {'u_m': np.stack([ur, zeros, zeros], axis=1),
              'sigma_r_Pa': np.array([x['sigma_r_Pa'] for x in sig]),
              'sigma_t_Pa': np.array([x['sigma_t_Pa'] for x in sig])}
    m = {'name': 'F4b-axisym-radial', 'run_ref': 'fixture:F4b', 'step': 0,
         'sample': {'kind': 'static', 'time_s': None}, 'dimension': '2d-axisymmetric',
         'reduction': {'axis': {'point': [0.0, 0.0, 0.0], 'direction': [0.0, 0.0, 1.0]}},
         'frame': fr.axisymmetric_frame(),
         'fields': [fr.field('u_m', 'm', 'point', kind='vector', basis='cylindrical',
                             description='radial displacement (show magnification explicitly)'),
                    fr.field('sigma_r_Pa', 'Pa', 'point', description='radial stress'),
                    fr.field('sigma_t_Pa', 'Pa', 'point', description='hoop stress')],
         'solver': _analytic_solver('closed form: Lame thick cylinder, open ends (Timoshenko & Goodier s. 28)'),
         'accountability': _acc(dict(ANALYTIC_AP)),
         'labels': ['fixture: open-ended tube, plane stress; displacements are micrometres, magnify to see them'],
         'render_labels': [fr.REVOLVED_LABEL],
         'check': {'u_r_inner_m': float(ur.max()), 'sigma_t_inner_Pa': sig[0]['sigma_t_Pa']}}
    return fr.write_field_result(_OUT[0], m, pts, tris, arrays)


# ------------------------------------------------------------------------------------------------------------------

_OUT = ['']
FIXTURES = (f1_magnetic_vector, f2_thermal_gradient, f3_uniform_vector, f4a_axisym_azimuthal, f4b_axisym_radial)


def write_fixtures(out_dir=''):
    """Write every fixture into out_dir (default <results_dir>/fixtures). -> {'ok', 'written': [...], 'refused'}."""
    import os
    _OUT[0] = out_dir or os.path.join(fr.results_dir(), 'fixtures')
    written, refused = [], []
    for fn in FIXTURES:
        res = fn()
        (written if res.get('ok') else refused).append(
            {'fixture': fn.__name__, 'vtu': res.get('vtu'), 'manifest': res.get('manifest_path'),
             'sha256': res.get('sha256'), 'error': res.get('error', '')})
    return {'ok': not refused, 'out_dir': _OUT[0], 'written': written, 'refused': refused}


def fixtures_analysis(manager, out_dir=''):
    """AnalysisDefinition entry point (msci-field-fixtures): write the five producer fixtures."""
    return write_fixtures(out_dir)
