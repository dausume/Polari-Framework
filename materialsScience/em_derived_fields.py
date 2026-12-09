"""
@module materialsScience.em_derived_fields

Mechanical and thermal quantities DERIVED from an axisymmetric magnetostatic solve (linear or saturating), written
out for later coupling and NOT fed back into any solver (Dustin 2026-12-05: "derive the ones caused by electric for
now, not plugging them back in"). One-way: the field solve does not see these loads or heat.

What is derived (all from B per cell, the coil current and the winding resistance; derivations here):
  Lorentz body force on the winding    f = J x B, J = J_phi e_phi = N I / S_coil (uniform over the section):
                                       f_r = J_phi B_z (radial, outward for the usual polarity: hoop load on the
                                       winding), f_z = -J_phi B_r (axial: the winding is pushed along the axis).
  Joule heat in the winding            q = I^2 R / V_coil (W/m^3), V_coil = pi (r1^2 - r0^2) h: the coil's whole
                                       resistive power spread uniformly over its section (the winding fill is inside
                                       R; the copper-only density is higher by 1 / fill).
  Maxwell stress tensor (non-magnetic cells only: air and winding, mu = mu0)
                                       T_ij = (B_i B_j - delta_ij |B|^2 / 2) / mu0, cylindrical (r, theta, z);
                                       inside iron the vacuum form does not hold (the stress there depends on the
                                       material's magnetostriction / magnetisation model), so iron cells are NOT in
                                       this field: it is written on the non-magnetic sub-mesh only.
  Force on a part                      weighted Maxwell-stress shell (virtual-work equivalent of the stress
                                       integral): g = 1 on the part's nodes, 0 elsewhere,
                                       F_z = -integral (T_zr dg/dr + T_zz dg/dz) 2 pi r dA over the one-element air
                                       layer around the part (derived from integral g (div T)_z dV by parts). The
                                       layer must be non-magnetic: a part touching other iron is refused (merge the
                                       touching parts into one body). Where the layer crosses the winding, div T is
                                       the Lorentz force density there, so - integral g f_z dV over those cells is
                                       added (the winding's own force is not the part's).
  Surface traction on a part           t = T . n on every edge of the part's boundary, n outward from the part,
                                       T from the air-side cell: the distributed load a stress solve (W9) would take.
Not derived (labelled "not assessed", never zero): iron eddy-current and hysteresis heat (need time-varying fields
and loss data), magnetostrictive strain, the stress tensor inside iron.
"""
import math
import os

MU0 = 4e-7 * math.pi
TENSOR_COMPONENTS = ['rr', 'rt', 'rz', 'tr', 'tt', 'tz', 'zr', 'zt', 'zz']
NOT_ASSESSED = ['iron eddy-current heat: not assessed (needs time-varying field and resistivity; static solve)',
                'iron hysteresis heat: not assessed (no loss data on the curves)',
                'stress inside iron and magnetostrictive strain: not assessed (vacuum Maxwell stress is written on '
                'the non-magnetic cells only)',
                'one-way: these loads and heat are derived, not fed back into the field, thermal or elastic solves']


def shell_force_z(p, t, b, owner, j, members, magnetic_owners):
    """Axial force on the body made of the cells whose owner is in `members` (numpy arrays: points [n, 2],
    triangles [m, 3], B per cell [m, 2] (r, z), owner per cell, J_phi per cell) by the weighted Maxwell shell (module
    docstring), with the winding correction. -> (force_z, None) or (None, refusal reason)."""
    import numpy as np
    c = p[t].mean(axis=1)
    e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    vol = 2.0 * math.pi * c[:, 0] * 0.5 * np.abs(det)
    in_body = np.isin(owner, list(members))
    if not np.any(in_body):
        return None, 'no cells of this body in the mesh'
    nonmag = ~np.isin(owner, list(magnetic_owners))
    g = np.zeros(len(p))
    g[np.unique(t[in_body])] = 1.0
    gt = g[t]
    inv = 1.0 / det
    ggr = (gt[:, 0] * (e1[:, 1] - e2[:, 1]) + gt[:, 1] * e2[:, 1] - gt[:, 2] * e1[:, 1]) * inv
    ggz = (gt[:, 0] * (e2[:, 0] - e1[:, 0]) - gt[:, 1] * e2[:, 0] + gt[:, 2] * e1[:, 0]) * inv
    layer = (~in_body) & ((np.abs(ggr) + np.abs(ggz)) > 0)
    if np.any(layer & ~nonmag):
        return None, 'the body touches other iron (no air layer around it): merge the touching parts into one body'
    b2 = (b ** 2).sum(axis=1)
    t_zz = (b[:, 1] ** 2 - 0.5 * b2) / MU0
    t_rz = b[:, 0] * b[:, 1] / MU0
    fz = -float(((t_rz[layer] * ggr[layer] + t_zz[layer] * ggz[layer]) * vol[layer]).sum())
    wl = layer & (j != 0)
    fz -= float((gt[wl].mean(axis=1) * (-j[wl] * b[wl, 0]) * vol[wl]).sum())
    return fz, None


def derive(result, coils, turns, current, coil_resistance_ohm, magnetic_owners, bodies):
    """result: an ok solve with include_field (fem_axisym_magnetostatic or _nl). coils: the solve's coil rectangles.
    magnetic_owners: the region indices (solver order) that are iron. bodies: {name: [region indices]} to get forces
    and tractions for (touching parts belong in one body).
    -> {'ok', 'cells': {'J_A_m2', 'f_N_m3' [n,2] (r, z), 'q_W_m3', 'T_Pa' [n,4] (rr, zz, rz, tt), 'nonmagnetic'},
        'coilForceN': {'r_net', 'z'}, 'coilJouleW', 'bodies': {name: {'shellForceZN', 'surfaceForceZN', 'edges',
        'refused'?}}, 'labels'} or a refusal."""
    import numpy as np
    fld = (result or {}).get('field')
    if not (result or {}).get('ok') or not fld:
        return {'ok': False, 'error': 'needs an ok solve with include_field=True'}
    if not coil_resistance_ohm or coil_resistance_ohm <= 0:
        return {'ok': False, 'error': 'the Joule heat needs the coil resistance (ohm); none is defaulted'}
    p = np.asarray(fld['points'], float)
    t = np.asarray(fld['triangles'], np.int64)
    b = np.asarray(fld['B_rz_cell'], float)
    owner = np.asarray(fld['owner_cell'], np.int64)
    c = p[t].mean(axis=1)
    e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    area = 0.5 * np.abs(det)
    vol = 2.0 * math.pi * c[:, 0] * area                    # volume of revolution of each cell
    j = np.zeros(len(t))
    v_coil = 0.0
    for cl in coils:
        r0, z0, r1, z1 = (float(cl[k]) for k in ('r0', 'z0', 'r1', 'z1'))
        inside = (c[:, 0] >= r0) & (c[:, 0] <= r1) & (c[:, 1] >= z0) & (c[:, 1] <= z1)
        j[inside] = float(cl.get('sign', 1.0)) * turns * current / ((r1 - r0) * (z1 - z0))
        v_coil += math.pi * (r1 * r1 - r0 * r0) * (z1 - z0)
    f = np.stack([j * b[:, 1], -j * b[:, 0]], axis=1)
    p_joule = current * current * float(coil_resistance_ohm)
    q = np.where(j != 0, p_joule / v_coil, 0.0)
    nonmag = ~np.isin(owner, list(magnetic_owners))
    b2 = (b ** 2).sum(axis=1)
    T = np.stack([(b[:, 0] ** 2 - 0.5 * b2) / MU0, (b[:, 1] ** 2 - 0.5 * b2) / MU0, b[:, 0] * b[:, 1] / MU0,
                  -0.5 * b2 / MU0], axis=1)                 # rr, zz, rz, tt
    # P1 gradient of the shape functions per cell: dN_k/dr, dN_k/dz
    inv = 1.0 / det
    grads = np.stack([np.stack([(e1[:, 1] - e2[:, 1]) * inv, (e2[:, 0] - e1[:, 0]) * inv], axis=1),
                      np.stack([e2[:, 1] * inv, -e2[:, 0] * inv], axis=1),
                      np.stack([-e1[:, 1] * inv, e1[:, 0] * inv], axis=1)], axis=1)   # [cell, node, (r, z)]
    out_b = {}
    for name, members in bodies.items():
        in_body = np.isin(owner, list(members))
        if not np.any(in_body):
            out_b[name] = {'refused': 'no cells of this body in the mesh'}
            continue
        g = np.zeros(len(p))
        g[np.unique(t[in_body])] = 1.0
        gg = (grads * g[t][:, :, None]).sum(axis=1)          # grad g per cell
        layer = (~in_body) & (np.abs(gg).sum(axis=1) > 0)
        if np.any(layer & ~nonmag):
            out_b[name] = {'refused': 'the body touches other iron (no air layer around it): merge the touching '
                                      'parts into one body'}
            continue
        fz_shell = -float(((T[layer, 2] * gg[layer, 0] + T[layer, 1] * gg[layer, 1]) * vol[layer]).sum())
        # where the layer runs through the winding, div T = J x B there (not zero): integral g div T then holds part of
        # the winding's own Lorentz force, which is removed: F = -integral T : grad g dV - integral g f dV (layer)
        g_cell = g[t].mean(axis=1)
        wl = layer & (j != 0)
        fz_shell -= float((g_cell[wl] * f[wl, 1] * vol[wl]).sum())
        # surface traction on boundary edges (part cell | outside cell), T from the outside cell
        edges, fz_surf = [], 0.0
        edge_of = {}
        for ci in np.where(in_body | layer)[0]:
            tri = t[ci]
            for a_, b_ in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                edge_of.setdefault((min(a_, b_), max(a_, b_)), []).append(ci)
        for (a_, b_), cells in edge_of.items():
            if len(cells) != 2:
                continue
            ins = [ci for ci in cells if in_body[ci]]
            outs = [ci for ci in cells if not in_body[ci]]
            if len(ins) != 1 or len(outs) != 1:
                continue
            pa, pb = p[a_], p[b_]
            d = pb - pa
            length = float(np.hypot(*d))
            n = np.array([d[1], -d[0]]) / length
            if np.dot(n, c[outs[0]] - c[ins[0]]) < 0:
                n = -n
            to = T[outs[0]]
            tr = to[0] * n[0] + to[2] * n[1]
            tz = to[2] * n[0] + to[1] * n[1]
            rm = 0.5 * (pa[0] + pb[0])
            fz_surf += tz * 2.0 * math.pi * rm * length
            edges.append({'r0': float(pa[0]), 'z0': float(pa[1]), 'r1': float(pb[0]), 'z1': float(pb[1]),
                          'n': [float(n[0]), float(n[1])], 'traction_Pa': [float(tr), float(tz)]})
        out_b[name] = {'shellForceZN': fz_shell, 'surfaceForceZN': fz_surf, 'edges': edges, 'edgeCount': len(edges),
                       'note': 'shell = weighted Maxwell stress (preferred); surface = sum of T.n on the boundary '
                               'edges with T from the air-side cell (cruder; for the traction map)'}
    return {'ok': True, 'cells': {'J_A_m2': j, 'f_N_m3': f, 'q_W_m3': q, 'T_Pa': T, 'nonmagnetic': nonmag},
            'coilForceN': {'r_net': float((f[:, 0] * vol).sum()), 'z': float((f[:, 1] * vol).sum()),
                           'r_net_note': 'the radial body force sums to a net zero force by symmetry only around '
                                         'the full revolution; this is the integral of f_r (a hoop load), not a net'},
            'coilJouleW': p_joule, 'coilVolumeM3': v_coil, 'bodies': out_b, 'current_A': current,
            'labels': list(NOT_ASSESSED)}


def write_derived(out_dir, name, result, derived, regions, region_of_cell, axis, model_ref='', run_ref='', step=0,
                  labels=(), accountability=None, sample=None, linearity='linear'):
    """Two field results + one JSON: <name>-loads (full mesh: f = J x B, Joule q), <name>-maxwell (non-magnetic
    sub-mesh: Maxwell stress tensor), <name>-tractions.json (forces and edge tractions per body). linearity: the
    source solve's (linear | nonlinear-material), carried because these fields inherit it. -> list of entries."""
    import json
    import numpy as np
    from importlib.metadata import version
    from materialsScience import field_results as fr
    fld = result['field']
    p2 = np.asarray(fld['points'], float)
    pts = np.column_stack([p2, np.zeros(len(p2))])
    tris = np.asarray(fld['triangles'], np.int64)
    cells = derived['cells']
    origin, direction = axis.get('point') or [0.0, 0.0, 0.0], axis.get('direction') or [0.0, 0.0, 1.0]
    frame = fr.axisymmetric_frame(origin=origin, direction=direction, zero_angle=[1.0, 0.0, 0.0])
    base_labels = list(labels) + ['derived from the magnetostatic solve at I = %.4g A (one-way, not fed back)'
                                  % derived['current_A']] + derived['labels']

    def manifest(nm, fields, extra_labels):
        m = {'name': nm, 'model_ref': model_ref, 'run_ref': run_ref, 'step': int(step),
             'sample': dict(sample or {'kind': 'static', 'time_s': None}), 'dimension': '2d-axisymmetric',
             'reduction': {'axis': {'point': list(origin), 'direction': list(direction)}}, 'frame': frame,
             'fields': fields, 'solver': {'tier': 'T1', 'library': 'scikit-fem', 'version': version('scikit-fem'),
                                          'linearity': linearity, 'method': 'derived by post-processing B per '
                                          'cell of the source solve (materialsScience.em_derived_fields)'},
             'accountability': accountability or {'level': 'AP1', 'points': {
                 'AP1': {'state': 'passed', 'reason': 'derived quantities with stated formulas'}}},
             'labels': base_labels + list(extra_labels), 'render_labels': [fr.REVOLVED_LABEL],
             'regions': regions}
        if sample and sample.get('kind') == 'static-sweep':
            m['labels'].append(fr.SWEEP_LABEL)
        return m
    f3 = np.column_stack([cells['f_N_m3'][:, 0], np.zeros(len(tris)), cells['f_N_m3'][:, 1]])
    m1 = manifest(name + '-loads',
                  [fr.field('f_lorentz_N_m3', 'N/m^3', 'cell', kind='vector', basis='cylindrical',
                            description='J x B body force density on the winding (zero where no current flows)'),
                   fr.field('q_joule_W_m3', 'W/m^3', 'cell', description='coil Joule heat I^2 R / V_coil, uniform over '
                            'the winding section; iron loss is NOT in this field (not assessed)')],
                  ['coil Joule heat only: iron eddy and hysteresis heat are not assessed (not zero)'])
    r1 = fr.write_field_result(out_dir, m1, pts, tris, {'f_lorentz_N_m3': f3, 'q_joule_W_m3': cells['q_W_m3'],
                                                       'region_id': np.asarray(region_of_cell, np.int32)})
    # Maxwell stress on the non-magnetic sub-mesh
    keep = np.where(cells['nonmagnetic'])[0]
    sub = tris[keep]
    used = np.unique(sub)
    remap = -np.ones(len(pts), np.int64)
    remap[used] = np.arange(len(used))
    T = cells['T_Pa'][keep]
    zero = np.zeros(len(keep))
    t9 = np.stack([T[:, 0], zero, T[:, 2], zero, T[:, 3], zero, T[:, 2], zero, T[:, 1]], axis=1)
    m2 = manifest(name + '-maxwell',
                  [fr.field('T_maxwell_Pa', 'Pa', 'cell', kind='tensor', basis='cylindrical',
                            components=TENSOR_COMPONENTS,
                            description='vacuum Maxwell stress (B_i B_j - delta_ij B^2 / 2) / mu0 per cell')],
                  ['NON-MAGNETIC SUB-MESH: air and winding cells only; iron cells are absent because the vacuum '
                   'Maxwell stress does not hold inside magnetised material'])
    r2 = fr.write_field_result(out_dir, m2, pts[used], remap[sub], {
        'T_maxwell_Pa': t9, 'region_id': np.asarray(region_of_cell, np.int32)[keep]})
    path = os.path.join(out_dir, name + '-tractions.json')
    with open(path, 'w') as fh:
        json.dump({'format': 'polari-em-tractions/1', 'name': name, 'current_A': derived['current_A'],
                   'coilForceN': derived['coilForceN'], 'coilJouleW': derived['coilJouleW'],
                   'bodies': derived['bodies'], 'labels': base_labels,
                   'units': {'traction_Pa': 'Pa (r, z) on the part surface, n outward from the part',
                             'r0/z0/r1/z1': 'm, section coordinates'}}, fh)
    return [{'name': name + '-loads', 'ok': r1.get('ok'), 'vtu': r1.get('vtu'), 'manifest': r1.get('manifest_path'),
             'sha256': r1.get('sha256'), 'error': r1.get('error', '')},
            {'name': name + '-maxwell', 'ok': r2.get('ok'), 'vtu': r2.get('vtu'), 'manifest': r2.get('manifest_path'),
             'sha256': r2.get('sha256'), 'error': r2.get('error', '')},
            {'name': name + '-tractions', 'ok': True, 'json': path}]

