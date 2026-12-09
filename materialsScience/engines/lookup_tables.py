"""
@module materialsScience.engines.lookup_tables

mpe-8 (MULTIPHYSICS_ENGINE_PLAN.md): lookup-table cells — a field solve repeated over a grid of positions, reduced to
the lumped quantities a transient model steps with. First table: a solenoid plunger, inductance L(x) and the force.

Force by virtual work (derived). With the current held, a displacement dx of the plunger changes the co-energy
W' = 1/2 L(x) I^2 (linear material) and the magnetic force does the work: F = dW'/dx |_I = 1/2 I^2 dL/dx. So one
table of L(x) gives the force at EVERY current; F/I^2 = 1/2 dL/dx is what is tabulated. This holds only while the
material is linear (no saturation): the axisymmetric cell is linear, so the table says so in its validity, and a
table built past the knee (peak B > 1.2 T in iron) carries the solver's warning on that row.

dL/dx is a central difference of the solved L at neighbouring grid positions (one-sided at the ends). The plunger's
moving edges are mesh cuts at every position, so the mesh changes with x and that change is noise in dL/dx; keep the
grid spacing well above the element size and raise refine to judge it (selftest_lookup_tables: refine 32 is within
1 % of the long-solenoid reference at mu_r 1.1).

Output 'force_table' is in the motion engine's terms (modules/mech/custom/motion_engine: model.force_table):
q in mm along +z (the axis direction), value = 1/2 dL/dx (N/A^2), per = 'current_squared'.
"""


def solenoid_inductance_table(r_max, z_max, coils, regions, positions_m, turns=1.0, current=1.0,
                              background_mu_r=1.0, refine=8, field_sink=None, cell_m=None):
    """L(x) and the force per I^2 for the regions marked {"moves": true}, shifted along +z by each position.

    r_max, z_max, coils, turns, current, refine: as fem_axisym_magnetostatic.solve_axisym_magnetostatic
    regions      [{r0, z0, r1, z1, mu_r, moves?}] — moving regions are shifted by x; fixed ones are not
    positions_m  increasing plunger offsets (m), at least 3
    field_sink   optional callable(index, x, result): each solve is then run with include_field=True and handed over
                 (mpe-9 writes one field result per position); the table itself never keeps the fields
    cell_m       optional graded mesh (solve_axisym_magnetostatic mesh_focus): cells <= cell_m over ONE window that
                 holds the coils and every region at every position, so only the moving edges change the mesh
    -> {'ok', 'positions_m', 'inductance_H', 'dLdx_H_m', 'force_per_A2_N', 'force_at_current_N', 'force_table',
        'peakB_T', 'regionMeanB_T' (per position, per input region), 'warnings', 'method', 'validity'}
       or {'ok': False, 'error'}"""
    from materialsScience.engines.fem_axisym_magnetostatic import solve_axisym_magnetostatic
    xs = [float(x) for x in positions_m or ()]
    if len(xs) < 3 or any(b <= a for a, b in zip(xs[:-1], xs[1:])):
        return {'ok': False, 'error': 'positions_m must be at least 3 increasing offsets (m)'}
    if not any(r.get('moves') for r in regions or ()):
        return {'ok': False, 'error': 'mark the plunger region(s) with "moves": true'}
    focus = None
    if cell_m:
        allr = [dict(r, z0=float(r['z0']) + x, z1=float(r['z1']) + x) if r.get('moves') else r
                for x in xs for r in regions] + list(coils)
        focus = {'cell_m': float(cell_m), 'r0': min(float(r['r0']) for r in allr),
                 'r1': max(float(r['r1']) for r in allr), 'z0': min(float(r['z0']) for r in allr),
                 'z1': max(float(r['z1']) for r in allr)}
    ls, peaks, means, warnings = [], [], [], []
    for x in xs:
        regs = [dict(r, z0=float(r['z0']) + x, z1=float(r['z1']) + x) if r.get('moves') else dict(r)
                for r in regions]
        res = solve_axisym_magnetostatic(r_max, z_max, coils=coils, regions=[{k: v for k, v in r.items()
                                                                              if k != 'moves'} for r in regs],
                                         turns=turns, current=current, background_mu_r=background_mu_r,
                                         refine=refine, include_field=field_sink is not None,
                                         mesh_focus=focus)
        if not res.get('ok'):
            return {'ok': False, 'error': 'solve at x = %g m failed: %s' % (x, res.get('error')), 'position_m': x}
        if field_sink is not None:
            field_sink(len(ls), x, res)
        ls.append(res['inductanceH'])
        peaks.append(res['peakBT'])
        means.append(res.get('regionMeanBT'))
        warnings += ['x = %g m: %s' % (x, w) for w in res.get('warnings') or []]
    n = len(xs)
    dldx = []
    for i in range(n):
        a, b = (i - 1, i + 1) if 0 < i < n - 1 else ((0, 1) if i == 0 else (n - 2, n - 1))
        dldx.append((ls[b] - ls[a]) / (xs[b] - xs[a]))
    per_a2 = [0.5 * d for d in dldx]
    return {'ok': True, 'positions_m': xs, 'inductance_H': ls, 'dLdx_H_m': dldx, 'force_per_A2_N': per_a2,
            'force_at_current_N': [p * float(current) ** 2 for p in per_a2], 'peakB_T': peaks,
            'regionMeanB_T': means, 'mesh': {'refine': int(refine), 'focus': focus},
            'current_A': float(current),
            'force_table': {'q': [x * 1e3 for x in xs], 'value': per_a2, 'per': 'current_squared',
                            'units': {'q': 'mm', 'value': 'N/A^2'}},
            'warnings': sorted(set(warnings)),
            'method': 'axisymmetric linear magnetostatics (fem.axisym-magnetostatic) at each position; '
                      'F = 1/2 I^2 dL/dx (virtual work at constant current), dL/dx by central differences',
            'validity': 'LINEAR material only (no saturation): F scales as I^2 and L does not depend on I; past the '
                        'iron knee both are overstated. Positive force points along +z (the axis direction).'}


def saturating_flux_table(r_max, z_max, coils, regions, positions_m, currents_A, turns=1.0, refine=8, cell_m=None,
                          field_sink=None, field_current_A=None):
    """Saturating (nonlinear B-H) version of the table: flux linkage lambda(x, I) on a position x current grid.

    regions      as solenoid_inductance_table, iron regions may carry {bh: curve name, mu_ri?} (engines/bh_curves)
    currents_A   increasing positive currents (A); 0 is added (lambda(x, 0) = 0). The transient refuses any current
                 above the last one: no extrapolation of a field solve.
    field_sink   optional callable(index, x, result) at field_current_A (must be one of currents_A): one field per x
    Force: the axial force on the moving body (the regions marked moves) at every (x, I) by the weighted Maxwell
    stress shell, force_N [x][I]. The transient (engines/solenoid_actuator) uses these as the x-SLOPES of the
    co-energy W'(x, I) = integral_0^I lambda dI' (cubic Hermite in x through W'_j with slopes F_j), so flux and force
    still come from one function and the energy balance closes. Slopes from the solves themselves, not from
    neighbouring positions: near the pole the force rises so fast that secant slopes were 29 % low at x = 39 mm
    (fine virtual work 207.3 N, Maxwell shell 208.4 N, PCHIP secants 147 N), and at the last position the slope is
    local instead of one-sided.
    Check carried in the result: the field's stored energy W(x, I) solved directly against lambda I - W'(x, I) with
    W' by PCHIP quadrature of the table (energyConsistencyRel): a coarse current grid shows up here.
    -> {'ok', 'positions_m', 'currents_A', 'flux_linkage_Wb' [x][I], 'energy_J' [x][I], 'regionMeanB_T' [x][I][region],
        'peakB_T' [x][I], 'force_N' [x][I], 'newtonIterations', 'energyConsistencyRel', 'curves', 'mesh', 'warnings',
        'method',
        'validity'} or a refusal"""
    import numpy as np
    from scipy.interpolate import PchipInterpolator
    from materialsScience.engines.fem_axisym_magnetostatic_nl import solve_axisym_magnetostatic_nl
    xs = [float(x) for x in positions_m or ()]
    cur = [float(i) for i in currents_A or ()]
    if len(xs) < 3 or any(b <= a for a, b in zip(xs[:-1], xs[1:])):
        return {'ok': False, 'error': 'positions_m must be at least 3 increasing offsets (m)'}
    if len(cur) < 3 or cur[0] <= 0 or any(b <= a for a, b in zip(cur[:-1], cur[1:])):
        return {'ok': False, 'error': 'currents_A must be at least 3 increasing positive currents (A)'}
    if field_sink is not None and not any(abs(i - float(field_current_A or -1)) < 1e-12 for i in cur):
        return {'ok': False, 'error': 'field_current_A must be one of currents_A (fields are written at a solved point)'}
    if not any(r.get('moves') for r in regions or ()):
        return {'ok': False, 'error': 'mark the plunger region(s) with "moves": true'}
    focus = None
    if cell_m:
        allr = [dict(r, z0=float(r['z0']) + x, z1=float(r['z1']) + x) if r.get('moves') else r
                for x in xs for r in regions] + list(coils)
        focus = {'cell_m': float(cell_m), 'r0': min(float(r['r0']) for r in allr),
                 'r1': max(float(r['r1']) for r in allr), 'z0': min(float(r['z0']) for r in allr),
                 'z1': max(float(r['z1']) for r in allr)}
    lam, en, means, peaks, its, forces, warnings, curves = [], [], [], [], [], [], [], None
    for j, x in enumerate(xs):
        regs = [{k: v for k, v in (dict(r, z0=float(r['z0']) + x, z1=float(r['z1']) + x) if r.get('moves')
                                   else dict(r)).items() if k != 'moves'} for r in regions]
        row_l, row_e, row_m, row_p, row_i, row_f, a_prev = [0.0], [0.0], [], [], [], [0.0], None
        moving = [k for k, r in enumerate(regions) if r.get('moves')]
        for i in cur:
            want_field = field_sink is not None and abs(i - float(field_current_A)) < 1e-12
            res = solve_axisym_magnetostatic_nl(r_max, z_max, coils=coils, regions=regs, turns=turns, current=i,
                                                refine=refine, mesh_focus=focus, include_field=want_field,
                                                a_start=a_prev, force_bodies={'moving': moving})
            if not res.get('ok'):
                return {'ok': False, 'error': 'solve at x = %g m, I = %g A failed: %s' % (x, i, res.get('error')),
                        'position_m': x, 'current_A': i}
            a_prev = res['a']                         # continuation: the next current starts from this field
            if want_field:
                field_sink(j, x, res)
            row_l.append(res['fluxLinkageWb'])
            row_e.append(res['energyJ'])
            row_m.append(res['regionMeanBT'])
            row_p.append(res['peakBT'])
            row_i.append(res['newtonIterations'])
            if res['bodyForceRefused'].get('moving'):
                return {'ok': False, 'error': 'force on the moving body at x = %g m: %s'
                                              % (x, res['bodyForceRefused']['moving'])}
            row_f.append(res['bodyForceZN']['moving'])
            warnings += ['x = %g m: %s' % (x, w) for w in res.get('warnings') or []]
            curves = curves or res['curves']
        forces.append(row_f)
        lam.append(row_l)
        en.append(row_e)
        means.append(row_m)
        peaks.append(row_p)
        its.append(row_i)
    grid = [0.0] + cur
    worst = 0.0
    for j in range(len(xs)):
        if any(b <= a for a, b in zip(lam[j][:-1], lam[j][1:])):
            return {'ok': False, 'error': 'lambda(I) is not increasing at x = %g m: the solve is not physical' % xs[j]}
        wco = PchipInterpolator(grid, lam[j]).antiderivative()
        for k in range(1, len(grid)):
            w_from_table = lam[j][k] * grid[k] - float(wco(grid[k]))
            worst = max(worst, abs(w_from_table - en[j][k]) / max(en[j][k], 1e-300))
    if worst > 0.02:
        warnings.append('stored energy from the table differs from the field energy by %.1f %%: refine the current '
                        'grid' % (100 * worst))
    return {'ok': True, 'positions_m': xs, 'currents_A': grid, 'flux_linkage_Wb': lam, 'energy_J': en,
            'force_N': forces,
            'regionMeanB_T': means, 'peakB_T': peaks, 'newtonIterations': its, 'energyConsistencyRel': worst,
            'curves': curves, 'mesh': {'refine': int(refine), 'focus': focus}, 'warnings': sorted(set(warnings)),
            'magnetics': 'saturating',
            'method': 'nonlinear axisymmetric magnetostatics (fem_axisym_magnetostatic_nl, Newton) at every '
                      '(x, I); continuation in I at each x; lambda = 2 pi integral J A r / I',
            'validity': 'anhysteretic B-H curves (no hysteresis loss, no eddy currents, curves at room temperature); '
                        'currents above the last grid point and positions outside the table are refused'}
