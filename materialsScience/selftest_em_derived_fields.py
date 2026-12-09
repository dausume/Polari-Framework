"""Selftest for the one-way derived mechanical / thermal quantities (em_derived_fields).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_em_derived_fields

Hand references:
  - infinite air-core solenoid (coil the full height, A = 0 only on the axis): B0 = mu0 N I / h inside, so the
    Maxwell stress there is T_zz = +B0^2 / 2 mu0, T_rr = T_tt = -B0^2 / 2 mu0, T_rz = 0; and through the thin winding
    B_z falls linearly from B0 to 0, so integral f_r dr = J B0 t / 2 = B0^2 / 2 mu0 (the magnetic pressure).
  - Joule: the volume integral of q over the winding is I^2 R exactly (Pappus: 2 pi r_c A per cell).
  - plunger force: the Maxwell shell force equals the virtual-work force 1/2 I^2 dL/dx (central difference of the
    linear solver's L at +-0.25 mm) on the framed actuator at x = 39 mm (1 %).
  - Newton's third law: coil + plunger + frame axial forces sum to a residual below 5 % of the plunger force (the
    winding touches the high-mu cap: discretisation, stated not hidden).
"""
import math
import os
import shutil
import tempfile

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def main():
    import numpy as np
    from materialsScience import em_derived_fields as emd
    from materialsScience import field_results as fr
    from materialsScience.engines.fem_axisym_magnetostatic import solve_axisym_magnetostatic as LIN
    from materialsScience.engines.fem_axisym_magnetostatic_nl import solve_axisym_magnetostatic_nl as NL
    mu0 = emd.MU0

    coil = [dict(r0=0.010, z0=0.0, r1=0.011, z1=0.1)]
    n_t, cur, r_coil = 1000, 2.0, 3.0
    res = NL(0.011, 0.1, coil, [dict(r0=0, z0=0, r1=0.005, z1=0.1, mu_r=1.0)], turns=n_t, current=cur, refine=32,
             dirichlet_edges=(), include_field=True)
    d = emd.derive(res, coil, n_t, cur, r_coil, magnetic_owners=[], bodies={})
    b0 = mu0 * n_t * cur / 0.1
    p = np.asarray(res['field']['points'])
    t = np.asarray(res['field']['triangles'])
    c = p[t].mean(axis=1)
    air = c[:, 0] < 0.009
    T = d['cells']['T_Pa']
    pm = b0 ** 2 / (2 * mu0)
    check('air core: T_zz = +B0^2/2mu0 = %.3f Pa (0.1 %%)' % pm, abs(T[air, 1].mean() / pm - 1) < 1e-3)
    check('air core: T_rr = T_tt = -B0^2/2mu0, T_rz = 0', abs(T[air, 0].mean() / -pm - 1) < 1e-3 and
          abs(T[air, 3].mean() / -pm - 1) < 1e-3 and np.abs(T[air, 2]).max() < 1e-3 * pm)
    wnd = (c[:, 0] > 0.010) & (c[:, 0] < 0.011)
    check('winding: integral f_r dr = magnetic pressure B0^2/2mu0 (0.1 %)',
          abs(d['cells']['f_N_m3'][wnd, 0].mean() * 0.001 / pm - 1) < 1e-3)
    e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    vol = 2 * math.pi * c[:, 0] * 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    check('Joule: integral q dV = I^2 R = 12 W', abs((d['cells']['q_W_m3'] * vol).sum() - cur ** 2 * r_coil) < 1e-9)
    check('Joule heat is zero outside the winding (no current there), iron loss labelled not assessed',
          np.all(d['cells']['q_W_m3'][~wnd] == 0) and any('not assessed' in lb for lb in d['labels']))
    check('no resistance: the Joule heat is refused, not defaulted',
          not emd.derive(res, coil, n_t, cur, None, [], {})['ok'])

    # framed actuator, linear, x = 39 mm
    c_d = [dict(r0=0.012, z0=0.40, r1=0.020, z1=0.46)]
    frame = [dict(r0=0.022, z0=0.32, r1=0.028, z1=0.48), dict(r0=0, z0=0.46, r1=0.022, z1=0.48),
             dict(r0=0, z0=0.4405, r1=0.010, z1=0.46), dict(r0=0.0105, z0=0.32, r1=0.022, z1=0.33)]
    foc = {'cell_m': 5e-4, 'r0': 0.0, 'r1': 0.028, 'z0': 0.315, 'z1': 0.48}

    def solve(x, fld=True):
        regs = [dict(r0=0, z0=0.32 + x, r1=0.01, z1=0.40 + x, mu_r=4000.0)] + [dict(f, mu_r=4000.0) for f in frame]
        return LIN(0.4, 1.0, c_d, regs, turns=800, current=1.0, refine=12, mesh_focus=foc, include_field=fld)
    x = 0.039
    rr = solve(x)
    d = emd.derive(rr, c_d, 800, 1.0, 7.06, magnetic_owners=range(5),
                   bodies={'plunger': [0], 'frame': [1, 2, 3, 4], 'pole-alone': [3]})
    h = 2.5e-4
    vw = 0.5 * (solve(x + h, False)['inductanceH'] - solve(x - h, False)['inductanceH']) / (2 * h)
    fp = d['bodies']['plunger']['shellForceZN']
    check('plunger: Maxwell shell force %.3f N = virtual work %.3f N (1 %%)' % (fp, vw), abs(fp / vw - 1) < 0.01)
    resid = d['coilForceN']['z'] + fp + d['bodies']['frame']['shellForceZN']
    check('third law: coil + plunger + frame = %.3f N, < 5 %% of the plunger force' % resid, abs(resid) < 0.05 * fp)
    check('a body touching other iron is refused (merge touching parts)', 'refused' in d['bodies']['pole-alone'])
    check('the plunger traction map has edges with outward normals and finite tractions',
          d['bodies']['plunger']['edgeCount'] > 10 and
          all(np.isfinite(e['traction_Pa']).all() for e in d['bodies']['plunger']['edges']))

    tmp = tempfile.mkdtemp(prefix='em-derived-')
    try:
        owner = np.asarray(rr['field']['owner_cell'])
        region_of_cell = np.where(owner == -2, 0, np.where(owner == -1, 1, np.where(owner == 0, 2, owner + 2)))
        regions = {str(k): {'name': n, 'part_ref': ''} for k, n in enumerate(
            ['air', 'coil', 'plunger', 'sleeve', 'cap', 'pole', 'washer'])}
        ents = emd.write_derived(tmp, 'probe', rr, d, regions, region_of_cell,
                                 {'point': [0, 0, 0], 'direction': [0, 0, 1]}, model_ref='selftest-probe')
        check('three outputs written (loads, maxwell, tractions)', len(ents) == 3 and all(e['ok'] for e in ents),
              [e.get('error') for e in ents])
        lb = fr.read_field_result(ents[0]['manifest'])
        mx = fr.read_field_result(ents[1]['manifest'])
        check('loads field reads back through the contract (vector + scalar + region_id)', lb.get('ok') and
              {'f_lorentz_N_m3', 'q_joule_W_m3', 'region_id'} <= set(lb['arrays']), lb.get('error'))
        check('Maxwell field: 9-component cylindrical tensor on the non-magnetic sub-mesh only (no iron cells)',
              mx.get('ok') and mx['arrays']['T_maxwell_Pa'].shape[1] == 9 and
              set(int(i) for i in mx['arrays']['region_id']) <= {0, 1}, mx.get('error'))
        check('both carry the one-way and not-assessed labels', all(
            any('one-way' in x_ for x_ in r_['manifest']['labels']) and
            any('not assessed' in x_ for x_ in r_['manifest']['labels']) for r_ in (lb, mx)))
        check('tractions JSON exists', os.path.exists(ents[2]['json']))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
