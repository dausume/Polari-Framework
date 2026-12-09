"""
@module materialsScience.solenoid_actuator_case

mpe-9: the solenoid linear actuator end to end, engine side (Claude). One spec runs the whole woven chain and writes
what the actuator lead (Codex) consumes:

  geometry --(fem.axisym-magnetostatic at each plunger position, W4)--> L(x) table + one FieldResultSet per position
           --(engines/solenoid_actuator: circuit + motion + coil heat, W5/W7)--> timeline (state rows) per core
           --(wire-diameter corners)--> pull-in / current / temperature band
           --(core material swap)--> the same chain per core material; only the material binding changes
           --(impact speed and energy at the seat)--> the stop-stress input (W9, not run here)

Values: nothing is defaulted silently. Core mu_r and resistivity come in the spec with a `source`; a material with
no resistivity gets its eddy-loss line REFUSED (electrical-steel:note:3), not zeroed. The demo spec
(DEMO_SPEC) states which of its numbers are assumed for the demo and which are cited.

Iron frame (optional, geometry.frame): fixed rectangles [{id, part_ref, r0, z0, r1, z1, material}] solved with the
plunger and coil. material 'core' follows the core being swapped (the whole magnetic circuit is one material);
{mu_r, source} pins it. geometry_report() refuses overlaps (fixed/fixed, plunger/fixed at ANY sampled position),
contact between the plunger and fixed iron (a zero gap makes the linear field singular) and parts outside the box,
and reports the plunger's gap to every fixed part per position. Every field file carries region_id per cell with
{id: {name, part_ref}}: 0 air, 1 coil, 2 plunger, 3.. frame parts in spec order.

Mesh (optional, spec.mesh.cell_m): graded mesh, cells <= cell_m over the parts. Without it the uniform mesh on the
1 m box is coarse at the parts: at refine 12 it understated L at full stroke by ~27 % (open core, mu_r 4000).

Stroke (optional, stroke_m = [rest, full]): positions_m may run past a stop as guard points, so the force AT that
stop is a two-sided slope. Without one the end slope is one-sided; for the open-core demo that one-sided slope at
rest decided whether the plunger broke away at all (0.41 N vs a centred 0.48 N, against 0.5 N preload).

Saturation: the solver is linear. The check uses the volume-mean |B| of each iron region (the peak cell |B| sits
on a corner singularity and grows with refinement), scaled to the run's current at each instant, against a
screening knee of 1.2 T (generic soft-iron value, not a cited curve for the material). Past it, the run is
PROVISIONAL: force and inductance are overstated and nothing from it qualifies a design.

Saturating magnetics (optional, spec.magnetics = 'saturating'): every core names a B-H curve (core.bh, a name in
engines/bh_curves.CURVES; core.mu_ri for model curves) and the table becomes lambda(x, I) from the nonlinear solver
(lookup_tables.saturating_flux_table) on a current grid up to SATURATING_HEADROOM x the largest steady current of any
wire corner at ambient (a plunger moving out with the drive off can push the current above V/R). The transient takes
force from the co-energy; the saturation check then reports the region-mean |B| reached instead of a knee verdict.

Output directory layout (out_dir):
  <case>/summary.json                       every result below, honesty labels, hand-off list, files with sha256
  <case>/<core>/fields/<case>-<core>-x<i>.vtu/.json   FieldResultSet per plunger position (A_phi, B), static samples
  <case>/<core>/derived/<field>-loads.vtu/.json, -maxwell.vtu/.json, -tractions.json
                                            one-way derived loads at each field position (em_derived_fields):
                                            J x B and Joule heat, Maxwell stress (non-magnetic cells), forces and
                                            edge tractions per body; not fed back into any solve
  <case>/<core>/series-nominal.json         timeline rows (STATE_FIELDS; MechMotionSimState names + electrical)
"""
import copy
import hashlib
import json
import os

PLAN = 'MULTIPHYSICS_ENGINE_PLAN.md'

#: The demo actuator. Geometry, winding and drive are a design choice (not a claim about a real part).
DEMO_SPEC = {
    'name': 'solenoid-demo',
    # box: r_max 0.4 m. The open core returns its flux through air; at r_max 0.1 m the box squeezed it (L -4 %,
    # force at rest -6 %, which flipped the pull-in verdict). 0.3 -> 0.4 m changes the open core by 0.1 %.
    'geometry': {'box': {'r_max_m': 0.4, 'z_max_m': 1.0},
                 'coil': {'r_inner_m': 0.012, 'r_outer_m': 0.020, 'z0_m': 0.4, 'length_m': 0.06,
                          'part_ref': 'fixture:solenoid-demo/coil'},
                 'plunger': {'radius_m': 0.010, 'length_m': 0.08, 'top_at_rest_m': 0.4,
                             'part_ref': 'fixture:solenoid-demo/plunger'}},
    'winding': {'turns': 800, 'wire_d_m': 0.0005, 'wire_d_tol_m': 0.000005},
    'cores': [
        {'name': 'electrical-steel', 'mu_r': 4000.0, 'resistivity_ohm_m': None, 'bh': 'M400-50A',
         'source': 'modules/magnetics/magnet_seed.py opt-electrical-steel mu_r_eff (literature-est); resistivity '
                   'absent on the row (electrical-steel:note:3)'},
        {'name': 'low-carbon-steel', 'mu_r': 1000.0, 'resistivity_ohm_m': None, 'bh': 'frohlich-iron', 'mu_ri': 1000.0,
         'source': 'ASSUMED for the demo (not cited): no low-carbon-steel core row yet (orl-9)'}],
    # two guard points behind rest (collision-free), 5 mm steps, finer near full stroke; stroke 0..40 mm. With rest
    # on the table edge the one-sided slope there decided whether the plunger moved at all (module docstring).
    'positions_m': [-0.005, -0.0025, 0.0, 0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.035, 0.038, 0.039, 0.0395, 0.04],
    'stroke_m': [0.0, 0.04],
    'field_positions_m': [0.0, 0.02, 0.039, 0.04],
    'refine': 12,
    'plunger': {'mass_kg': 0.05, 'spring_N_m': 20.0, 'preload_N': 0.5, 'external_N': 0.0},
    # 10 % duty: the first demo ran 50 % and its coil headed for ~870 K (far past any enamel class); kept as a check
    'drive': {'kind': 'voltage', 'value': 24.0, 'on_s': 0.2, 'period_s': 2.0},
    't_end_s': 10.0,
    # two-node thermal from the geometry (engines/winding_thermal); the inputs below with ASSUMED sources are the
    # ones a datasheet or a measurement must replace, and the summary brackets the case emissivity (0.1 .. 0.9)
    'thermal': {'model': 'two-node', 'T_amb_K': 293.15, 'orientation': 'vertical',
                'wire_od_m': 0.000535, 'k_enamel_W_mK': 0.2, 'winding_emissivity': 0.9,
                'case_emissivity': 0.6, 'case_material': 'aisi-1010',
                'insulation_class': 'F', 'insulation_limit_K': 428.15,
                'sources': {'wire_od': 'ASSUMED: about a grade-1 enamel build on 0.5 mm wire (check IEC 60317-0-1)',
                            'k_enamel': 'ASSUMED: polymer enamel order of magnitude; k_eff moves < 3 % for 0.1..0.4',
                            'winding_emissivity': 'ASSUMED: organic enamel coating',
                            'case_emissivity': 'ASSUMED: oxidised / blackened steel; bracketed 0.1 .. 0.9',
                            'case_material': 'AISI 1010 heat capacity for both cores (a silicon-steel row has none;'
                                             ' it sets the time constant only, not the steady state)',
                            'insulation': 'thermal class F = 155 C (IEC 60085 thermal classes)'}},
    'lamination': None,
    # iron eddy currents (solid plunger and frame): fitted networks from time-harmonic solves over 1..100 Hz on a
    # 0.25 mm mesh (skin depth resolved; fit within ~2 % on the framed demo), bracketed at mu_r / 8
    'eddy': {'frequencies_hz': [1.0, 1.778, 3.162, 5.623, 10.0, 17.78, 31.62, 56.23, 100.0], 'cell_m': 0.00025,
             'mu_r_low_factor': 0.125},
    # graded mesh over the parts (0.5 mm cells): L within ~1 % of a 0.125 mm mesh on this geometry and the framed
    # one (frame comparison, 2026-12-05); the uniform refine-12 mesh used before understated L at full stroke ~27 %
    'mesh': {'cell_m': 0.0005},
}


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


SATURATING_HEADROOM = 1.25
SATURATING_FRACTIONS = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
KNEE_T = 1.2          # screening value, matches fem_axisym_magnetostatic's knee warning; not a material curve
REGION_AIR, REGION_COIL, REGION_PLUNGER = 0, 1, 2


def _gap(a, b):
    """Clearance between two rectangles {r0, z0, r1, z1}: > 0 apart (Euclidean), 0 touching, < 0 overlapping (minus
    the smaller penetration depth)."""
    dr = max(a['r0'] - b['r1'], b['r0'] - a['r1'])
    dz = max(a['z0'] - b['z1'], b['z0'] - a['z1'])
    if dr < 0 and dz < 0:
        return max(dr, dz)
    return (max(dr, 0.0) ** 2 + max(dz, 0.0) ** 2) ** 0.5


def _rect(d):
    return {k: float(d[k]) for k in ('r0', 'z0', 'r1', 'z1')}


def geometry_report(spec):
    """Overlap / contact / box checks over every sampled plunger position. -> {'problems': [...], 'gaps': {part id:
    [gap_m per position]}, 'regions': {id: {name, part_ref}}}. Fixed parts may touch each other (a cap seated on a
    sleeve); the plunger may not touch or enter any fixed part at a sampled position."""
    g = spec.get('geometry') or {}
    out, gaps = [], {}
    try:
        coil_g, pl_g, box = g['coil'], g['plunger'], g['box']
        coil = {'r0': float(coil_g['r_inner_m']), 'r1': float(coil_g['r_outer_m']), 'z0': float(coil_g['z0_m']),
                'z1': float(coil_g['z0_m']) + float(coil_g['length_m'])}
        rod = {'r0': 0.0, 'r1': float(pl_g['radius_m']), 'z0': float(pl_g['top_at_rest_m']) - float(pl_g['length_m']),
               'z1': float(pl_g['top_at_rest_m'])}
        xs = [float(x) for x in spec.get('positions_m') or ()]
        frame = [dict(_rect(f), id=f.get('id'), part_ref=f.get('part_ref')) for f in g.get('frame') or ()]
    except (KeyError, TypeError, ValueError) as e:
        return {'problems': ['geometry incomplete for the overlap check (%s)' % e], 'gaps': {}, 'regions': {}}
    regions = {str(REGION_AIR): {'name': 'air (background)', 'part_ref': ''},
               str(REGION_COIL): {'name': 'coil winding', 'part_ref': (coil_g.get('part_ref') or '')},
               str(REGION_PLUNGER): {'name': 'plunger', 'part_ref': (pl_g.get('part_ref') or '')}}
    ids = set()
    for i, f in enumerate(frame):
        if not f['id'] or f['id'] in ids:
            out.append('frame[%d] needs a unique id' % i)
        ids.add(f['id'])
        if not f.get('part_ref'):
            out.append('frame part %r needs a part_ref (the actual part it stands for)' % f['id'])
        if not (f['r1'] > f['r0'] >= 0 and f['z1'] > f['z0']):
            out.append('frame part %r must have 0 <= r0 < r1 and z0 < z1' % f['id'])
        regions[str(3 + i)] = {'name': 'frame: %s' % f['id'], 'part_ref': f.get('part_ref') or ''}
    fixed = [('coil', coil)] + [(f['id'], f) for f in frame]
    for i in range(len(fixed)):
        for j in range(i + 1, len(fixed)):
            d = _gap(fixed[i][1], fixed[j][1])
            if d < -1e-12:
                out.append('%s and %s overlap (%.3g mm)' % (fixed[i][0], fixed[j][0], -d * 1e3))
    r_max, z_max = float(box['r_max_m']), float(box['z_max_m'])
    for x in xs:
        moved = dict(rod, z0=rod['z0'] + x, z1=rod['z1'] + x)
        for name, r in [('plunger at x = %g m' % x, moved)] + fixed:
            if r['r1'] > r_max + 1e-12 or r['z1'] > z_max + 1e-12 or r['z0'] < -1e-12:
                out.append('%s lies outside the box' % name)
        for name, r in fixed:
            d = _gap(moved, r)
            gaps.setdefault(name, []).append(d)
            if d < -1e-12:
                out.append('the plunger at x = %g m overlaps %s (%.3g mm)' % (x, name, -d * 1e3))
            elif d <= 1e-12:
                out.append('the plunger at x = %g m touches %s: a zero magnetic gap is singular in a linear solve; '
                           'stop the sampled stroke short of contact' % (x, name))
    return {'problems': sorted(set(out)), 'gaps': gaps, 'regions': regions}


def magnetic_regions(spec, core):
    """The solver's region list for one core: [plunger (moves), frame parts in spec order] and a source line per
    frame part. Index 0 -> region_id 2, index i >= 1 -> region_id 2 + i (geometry_report's map)."""
    g = spec['geometry']
    pl_g = g['plunger']
    regs = [{'r0': 0.0, 'z0': pl_g['top_at_rest_m'] - pl_g['length_m'], 'r1': pl_g['radius_m'],
             'z1': pl_g['top_at_rest_m'], 'mu_r': float(core['mu_r']), 'moves': True}]
    src = []
    sat = spec.get('magnetics') == 'saturating'

    def law(m):
        return {k: m[k] for k in ('bh', 'mu_ri') if m.get(k) is not None} if sat else {}
    regs[0].update(law(core))
    for f in g.get('frame') or ():
        m = f['material']
        mat = core if m == 'core' else m
        why = 'core %s' % core['name'] if m == 'core' else m['source']
        regs.append(dict(_rect(f), mu_r=float(mat['mu_r']), **law(mat)))
        src.append('%s %s (%s)' % (f['id'], ('B-H %s' % mat['bh']) if sat else 'mu_r %g' % float(mat['mu_r']), why))
    return regs, src


def coil_rects(spec):
    c = spec['geometry']['coil']
    return [{'r0': c['r_inner_m'], 'z0': c['z0_m'], 'r1': c['r_outer_m'], 'z1': c['z0_m'] + c['length_m']}]


def spec_problems(spec):
    out = []
    g = spec.get('geometry') or {}
    for k, keys in (('box', ('r_max_m', 'z_max_m')), ('coil', ('r_inner_m', 'r_outer_m', 'z0_m', 'length_m')),
                    ('plunger', ('radius_m', 'length_m', 'top_at_rest_m'))):
        for kk in keys:
            if not isinstance((g.get(k) or {}).get(kk), (int, float)):
                out.append('geometry.%s.%s is required (m)' % (k, kk))
    w = spec.get('winding') or {}
    if not (w.get('turns') and w.get('wire_d_m')):
        out.append('winding.turns and winding.wire_d_m are required')
    cores = spec.get('cores') or []
    if not cores:
        out.append('cores: at least one core material {name, mu_r, source}')
    for c in cores:
        if not (c.get('name') and isinstance(c.get('mu_r'), (int, float)) and c.get('source')):
            out.append('core %r needs name, mu_r and a source' % c.get('name'))
    if len(spec.get('positions_m') or []) < 3:
        out.append('positions_m: at least 3 plunger offsets')
    st = spec.get('stroke_m')
    if st is not None and not (isinstance(st, (list, tuple)) and len(st) == 2 and
                               all(isinstance(v, (int, float)) for v in st)):
        out.append('stroke_m is [rest, full stroke] in m (optional; default: the first and last position)')
    if not (spec.get('plunger') or {}).get('mass_kg'):
        out.append('plunger.mass_kg is required')
    if not spec.get('drive') or not spec.get('t_end_s'):
        out.append('drive and t_end_s are required')
    for f in g.get('frame') or ():
        m = f.get('material')
        if m != 'core' and not (isinstance(m, dict) and isinstance(m.get('mu_r'), (int, float)) and m.get('source')):
            out.append('frame part %r: material is "core" or {mu_r, source}' % f.get('id'))
        elif spec.get('magnetics') == 'saturating' and isinstance(m, dict) and not m.get('bh'):
            out.append('frame part %r: saturating magnetics needs material.bh (a B-H curve name)' % f.get('id'))
    if spec.get('magnetics') not in (None, 'linear', 'saturating'):
        out.append("magnetics is 'linear' (default) or 'saturating'")
    if spec.get('magnetics') == 'saturating':
        from materialsScience.engines.bh_curves import BHCurve
        for c in cores:
            try:
                BHCurve(c.get('bh') or '', mu_ri=c.get('mu_ri'))
            except ValueError as e:
                out.append('core %r: saturating magnetics needs a usable bh curve (%s)' % (c.get('name'), e))
    if not out:
        out += geometry_report(spec)['problems']
    return out


def run_case(spec, out_dir, write_fields=True, corners=True, manager=None):
    """Run the chain (module docstring). -> summary dict (also written to <out_dir>/<case>/summary.json).
    With a manager, every written field also becomes a FieldResultSet row (field_results.save_row)."""
    from materialsScience import em_derived_fields as emd
    from materialsScience import field_results as fr
    from materialsScience.engines import solenoid_actuator as sa
    from materialsScience.engines.lookup_tables import solenoid_inductance_table
    problems = spec_problems(spec)
    if problems:
        return {'ok': False, 'error': 'actuator spec invalid: ' + '; '.join(problems), 'problems': problems}
    geo = geometry_report(spec)
    cell_m = (spec.get('mesh') or {}).get('cell_m')
    field_xs = spec.get('field_positions_m')
    case = spec['name']
    root = os.path.join(out_dir, case)
    os.makedirs(root, exist_ok=True)
    g = spec['geometry']
    coil_g, pl_g = g['coil'], g['plunger']
    coil_rect = [{'r0': coil_g['r_inner_m'], 'z0': coil_g['z0_m'], 'r1': coil_g['r_outer_m'],
                  'z1': coil_g['z0_m'] + coil_g['length_m']}]
    if pl_g['radius_m'] >= coil_g['r_inner_m']:
        return {'ok': False, 'error': 'the plunger radius must be inside the coil bore'}
    w = spec['winding']
    winding = sa.coil_from_winding(w['turns'], coil_g['r_inner_m'], coil_g['r_outer_m'], w['wire_d_m'],
                                   wire_d_tol=w.get('wire_d_tol_m', 0.0))
    xs = [float(x) for x in spec['positions_m']]
    th = spec.get('thermal')
    net = None
    if th and th.get('model') == 'two-node':
        try:
            net = thermal_network(spec)
        except (KeyError, ValueError) as e:
            return {'ok': False, 'error': 'thermal: %s' % e}
        thermal = {'network': net, 'T_amb_K': float(th['T_amb_K'])}
    else:
        thermal = {k: th[k] for k in ('R_th_K_W', 'C_th_J_K', 'T_amb_K')} if th else None
    lo, hi = [float(v) for v in (spec.get('stroke_m') or (xs[0], xs[-1]))]
    if not (xs[0] - 1e-12 <= lo < hi <= xs[-1] + 1e-12):
        return {'ok': False, 'error': 'stroke_m [%g, %g] must lie inside positions_m [%g, %g]' % (lo, hi, xs[0], xs[-1])}
    # positions beyond a stop are guard points: the force at that stop is then a two-sided slope, not an end formula
    stroke = {'x0_m': lo, 'x_min_m': lo, 'x_max_m': hi, 'x_free_m': lo}
    plunger = dict(spec['plunger'], **stroke)
    files, per_core = [], {}
    axis = {'point': [0.0, 0.0, 0.0], 'direction': [0.0, 0.0, 1.0]}
    saturating = spec.get('magnetics') == 'saturating'
    i_grid = i_field = None
    if saturating:
        from materialsScience.engines.lookup_tables import saturating_flux_table
        dv = spec['drive']
        r_min = min(winding['R_corners'].values()) if w.get('wire_d_tol_m') else winding['R_ohm']
        i_top = (float(dv['value']) / r_min if dv.get('kind', 'voltage') == 'voltage' else abs(float(dv['value'])))
        i_top *= SATURATING_HEADROOM
        i_field = (float(dv['value']) / winding['R_ohm'] if dv.get('kind', 'voltage') == 'voltage'
                   else abs(float(dv['value'])))        # fields at the nominal steady current, a solved grid point
        i_grid = sorted({round(f * i_top, 12) for f in spec.get('current_fractions', SATURATING_FRACTIONS)} |
                        {round(i_field, 12)})
    for core in spec['cores']:
        cdir = os.path.join(root, core['name'])
        os.makedirs(cdir, exist_ok=True)
        rod, frame_src = magnetic_regions(spec, core)
        written, derived_out = [], []

        def sink(i, x, res, core=core, cdir=cdir, written=written, derived_out=derived_out, rod=rod):
            if not write_fields:
                return
            if field_xs is not None and not any(abs(x - float(fx)) < 1e-12 for fx in field_xs):
                return
            name = '%s-%s-x%d' % (case, core['name'], i)
            acc = {'level': 'AP1', 'points': {
                'AP1': {'state': 'passed', 'reason': 'magnetostatics, 2d-axisymmetric, %s; stated by the case'
                                                     % ('nonlinear B-H' if saturating else 'linear')},
                'AP2': {'state': 'not-yet', 'reason': 'the cell has references (selftest_axisym_magnetostatic, '
                                                      'selftest_lookup_tables) but none is compared on this geometry'}}}
            owner = res['field'].get('owner_cell') or []
            region_of_cell = [REGION_AIR if o == -2 else REGION_COIL if o == -1 else
                              (REGION_PLUNGER if o == 0 else 2 + o) for o in owner]
            man, pts, tris, arrays = fr.from_axisym_magnetostatic(
                res, name, model_ref=case, run_ref='%s:%s:table' % (case, core['name']), step=i,
                reduction={'axis': axis}, accountability=acc,
                labels=['plunger offset x = %g m (static sample of the %s sweep)'
                        % (x, 'lambda(x, I)' if saturating else 'L(x)'),
                        ('core %s, B-H curve %s (%s)' % (core['name'], core.get('bh'), core['source'])) if saturating
                        else 'core %s, mu_r %g (%s)' % (core['name'], core['mu_r'], core['source'])] +
                       (['coil current I = %.4g A (nominal steady current; saturating solve)' % i_field]
                        if saturating else []) +
                       (['frame: ' + '; '.join(frame_src)] if frame_src else []),
                regions=geo['regions'] if owner else None, region_of_cell=region_of_cell)
            # the positions are independent static solves of one sweep, not a timeline (contract: static-sweep)
            man['sample'] = {'kind': 'static-sweep', 'time_s': None,
                             'sweep_ref': '%s:%s:plunger-sweep' % (case, core['name']),
                             # machine-readable sample keys (the labels round): a STATIC solve at this plunger
                             # offset and coil current, not an instant of the transient
                             'plunger_offset_m': float(x), 'position_index': int(i),
                             'coil_current_A': float(i_field) if saturating else 1.0,
                             'coil_current_meaning': ('nominal steady current V/R at ambient (saturating solve)'
                                                      if saturating else 'unit current (linear: scale by I)')}
            man['labels'] = list(man['labels']) + [fr.SWEEP_LABEL]
            if saturating:
                man['solver']['linearity'] = 'nonlinear-material'
                man['labels'] += [lb for c in res.get('curves') or () for lb in c['labels']]
            out = fr.write_field_result(os.path.join(cdir, 'fields'), man, pts, tris, arrays)
            entry = {'name': name, 'position_m': x, 'ok': out.get('ok'), 'vtu': out.get('vtu'),
                     'manifest': out.get('manifest_path'), 'sha256': out.get('sha256'), 'error': out.get('error', '')}
            if out.get('ok') and manager is not None:
                entry.update(fr.save_row(manager, name, out['row']))
            written.append(entry)
            # one-way derived mechanical / thermal quantities at the same solve (em_derived_fields)
            i_solve = i_field if saturating else 1.0
            bodies = {'plunger': [0]}
            if len(rod) > 1:
                bodies['frame'] = list(range(1, len(rod)))         # touching frame parts form one body
            der = emd.derive(res, coil_rect, w['turns'], i_solve, winding['R_ohm'], range(len(rod)), bodies)
            if not der.get('ok'):
                derived_out.append({'position_m': x, 'ok': False, 'error': der.get('error')})
                return
            ents = emd.write_derived(os.path.join(cdir, 'derived'), name, res, der, geo['regions'], region_of_cell,
                                     axis, model_ref=case, run_ref=man['run_ref'], step=i, accountability=acc,
                                     sample=man['sample'], labels=[lb for lb in man['labels'][:3]],
                                     linearity=man['solver']['linearity'])
            derived_out.append({'position_m': x, 'ok': all(e.get('ok') for e in ents), 'current_A': i_solve,
                                'files': ents, 'coilForceZN': der['coilForceN']['z'], 'coilJouleW': der['coilJouleW'],
                                'bodyForceZN': {b: v.get('shellForceZN') for b, v in der['bodies'].items()},
                                'refused': {b: v['refused'] for b, v in der['bodies'].items() if 'refused' in v}})
        if saturating:
            tab = saturating_flux_table(g['box']['r_max_m'], g['box']['z_max_m'], coil_rect, rod, xs, i_grid,
                                        turns=w['turns'], refine=int(spec.get('refine', 12)), cell_m=cell_m,
                                        field_sink=sink, field_current_A=i_field)
        else:
            tab = solenoid_inductance_table(g['box']['r_max_m'], g['box']['z_max_m'], coil_rect, rod, xs,
                                            turns=w['turns'], current=1.0, refine=int(spec.get('refine', 12)),
                                            field_sink=sink, cell_m=cell_m)
        if not tab['ok']:
            return {'ok': False, 'error': 'core %s table: %s' % (core['name'], tab['error'])}
        # Maxwell-stress force on the plunger against the table's virtual-work force at the same (x, I)
        mag = sa.magnetics_of(tab)
        for d in derived_out:
            if d.get('ok') and d['bodyForceZN'].get('plunger') is not None:
                vw = mag.force(d['current_A'], d['position_m'])
                d['plungerForceCheck'] = {'maxwellShellN': d['bodyForceZN']['plunger'], 'virtualWorkTableN': vw,
                                          'relDiff': abs(d['bodyForceZN']['plunger'] - vw) / max(abs(vw), 1e-30)}
                if 'frame' in d['bodyForceZN']:
                    tot = d['coilForceZN'] + d['bodyForceZN']['plunger'] + d['bodyForceZN']['frame']
                    d['thirdLawResidualN'] = tot
        coil = {'R_ohm': winding['R_ohm'], 'alpha': winding['alpha'], 't_ref': winding['t_ref']}
        eddy_net, eddy_report = None, None
        if spec.get('eddy'):
            eddy_net, eddy_report = eddy_networks(spec, core, coil_rect, w['turns'], plunger)
            if eddy_net is None:
                return {'ok': False, 'error': 'core %s eddy network: %s' % (core['name'], eddy_report)}
        run = sa.simulate_actuator(tab, coil, plunger, spec['drive'], float(spec['t_end_s']), thermal=thermal,
                                   eddy=eddy_net)
        if not run['ok']:
            return {'ok': False, 'error': 'core %s transient: %s' % (core['name'], run['error'])}
        if eddy_net is not None:
            # the effect, bracketed: no eddy network, and the network fitted at the low mu_r
            for label, net_e in (('withoutEddy', None), ('lowMuEddy', eddy_report['lowMu']['network'])):
                alt = sa.simulate_actuator(tab, coil, plunger, spec['drive'], float(spec['t_end_s']),
                                           thermal=thermal, eddy=net_e)
                eddy_report['effect'][label] = ({k: alt['summary'][k] for k in (
                    'pullInTimeS', 'impactSpeedMS', 'impactEnergyJ', 'eddyLossJ', 'peakEddyPowerW')}
                    if alt['ok'] else {'error': alt['error']})
            eddy_report['effect']['nominal'] = {k: run['summary'][k] for k in (
                'pullInTimeS', 'impactSpeedMS', 'impactEnergyJ', 'eddyLossJ', 'peakEddyPowerW')}
            rel = [ev for ev in run['events'] if ev['event'] in ('released', 'leaves seat')]
            eddy_report['effect']['nominal']['releaseEvents'] = rel[:4]
        series_path = os.path.join(cdir, 'series-nominal.json')
        with open(series_path, 'w') as f:
            json.dump({'format': 'polari-actuator-series/1', 'case': case, 'core': core['name'],
                       'fields': list(sa.STATE_FIELDS),
                       # 'drive' keeps the mech motion-series meaning (the actuating force on the moving part,
                       # = force_N here); the ELECTRICAL drive is voltage_V / current_A and electricalDrive below
                       'fieldMeanings': {'drive': 'magnetic actuating force on the plunger along +q (= force_N); '
                                                  'not the electrical drive',
                                         'voltage_V': 'coil terminal voltage (the electrical drive)',
                                         'current_A': 'coil terminal current = magnetizing_current_A + eddy_current_A',
                                         'q': 'plunger travel from rest along +z, mm (geometry is in m: '
                                              'z_plunger = z_rest + q / 1000)'},
                       'electricalDrive': dict(spec['drive']),
                       'eddyNetworkInTransient': eddy_net is not None,
                       'thermalModel': ('two-node' if net is not None else ('one-node' if th else None)),
                       'units': {'t_s': 's', 'q': 'mm', 'q_dot': 'mm/s', 'q_ddot': 'mm/s2', 'drive': 'N',
                                 'current_A': 'A', 'voltage_V': 'V', 'flux_linkage_Wb': 'Wb-turn',
                                 'inductance_H': 'H', 'force_N': 'N', 'coil_T_K': 'K', 'case_T_K': 'K',
                                 'hot_spot_T_K': 'K', 'coil_R_ohm': 'ohm', 'magnetizing_current_A': 'A',
                                 'eddy_current_A': 'A', 'eddy_power_W': 'W',
                                 'power_W': 'W', 'at_limit': 'bool'},
                       'q_axis': '+q = plunger travel into the coil along the study axis (+z), 0 = rest',
                       'honesty_labels': run['honesty_labels'] + ([str(th['source'])] if th and th.get('source') else []),
                       'rows': run['series'], 'events': run['events']}, f)
        files.append({'path': series_path, 'sha256': _sha(series_path)})
        files += [{'path': x['vtu'], 'sha256': x['sha256']} for x in written if x['ok']]
        files += [{'path': e.get('vtu') or e.get('json'), 'sha256': e.get('sha256') or _sha(e.get('json'))}
                  for d in derived_out if d.get('ok') for e in d['files']]
        band, over = None, []
        if corners and w.get('wire_d_tol_m'):
            cs = sa.corner_sweep(tab, winding['R_corners'], plunger, spec['drive'], float(spec['t_end_s']),
                                 thermal=thermal, alpha=winding['alpha'], t_ref=winding['t_ref'], eddy=eddy_net)
            band = cs['band'] if cs['ok'] else {'error': cs['error']}
            for corner in (band.get('missing') or {}).get('pullInTimeS') or ():
                over.append('wire corner %s never pulls in within the run (the pull-in band leaves it out): no '
                            'pull-in margin at that tolerance' % corner)
        eddy = _eddy_line(core, spec.get('lamination'))
        sat = saturation_check(tab, run, geo['regions'])
        if net is not None:
            settling = _thermal_long_run(run, net, thermal, spec, tab, plunger, winding, cdir, eddy_net=eddy_net)
        else:
            settling = _thermal_settling(run, thermal, spec['drive'])
        limit = (th or {}).get('insulation_limit_K')
        hot = []
        if net is not None and settling and limit and settling.get('ok'):
            settling['insulationLimitK'] = float(limit)
            for what, temp in (('peak hot spot in the run', run['summary']['peakHotSpotK']),
                               ('steady hot spot (cycle-averaged)', settling['steady']['T_hot'])):
                if temp > float(limit):
                    hot.append('%s %.0f K exceeds the insulation limit %.0f K (class %s): the coil would fail at '
                               'this drive and duty' % (what, temp, float(limit), th.get('insulation_class', '?')))
            settling['withinInsulationLimit'] = not hot
            settling['marginK'] = float(limit) - settling['steady']['T_hot']
            over += hot
        if net is not None and settling and settling.get('ok') and settling.get('hotPullIn'):
            hp = settling['hotPullIn']
            if hp['atSteadyPullInS'] is None:
                over.append('at the steady winding temperature %.0f K (R %.2f ohm) the plunger does not pull in '
                            'within one drive period%s: the actuator fails hot at this drive and duty (the wire-corner '
                            'band is at ambient)' % (hp['atSteadyWindingK'],
                                                      winding['R_ohm'] * (1 + winding['alpha'] *
                                                                          (hp['atSteadyWindingK'] - winding['t_ref'])),
                                                      (' (the hottest winding that still pulls in: %.0f K)'
                                                       % hp['hottestPullingWindingK'])
                                                      if hp['hottestPullingWindingK'] else ''))
        elif net is not None and settling and not settling.get('ok'):
            settling['withinInsulationLimit'] = False
            over.append('thermal long run: %s: the coil would fail at this drive and duty' % settling.get('error'))
        if net is None and settling and limit and settling.get('steadyMeanTempEstimateK') is not None:
            settling['insulationLimitK'] = float(limit)
            for what, temp in (('peak temperature in the run', run['summary']['peakTempK']),
                               ('steady mean estimate', settling['steadyMeanTempEstimateK'])):
                if temp > float(limit):
                    hot.append('%s %.0f K exceeds the insulation limit %.0f K (class %s): the coil would fail at '
                               'this drive and duty' % (what, temp, float(limit), th.get('insulation_class', '?')))
            settling['withinInsulationLimit'] = not hot
            over += hot
        per_core[core['name']] = {
            'mu_r': core['mu_r'], 'source': core['source'],
            'table': {k: tab[k] for k in ('positions_m', 'inductance_H', 'dLdx_H_m', 'force_per_A2_N', 'peakB_T',
                                          'regionMeanB_T', 'force_table', 'validity', 'method', 'mesh',
                                          'currents_A', 'flux_linkage_Wb', 'energy_J', 'energyConsistencyRel',
                                          'curves', 'magnetics', 'newtonIterations', 'force_N') if k in tab},
            'summary': run['summary'], 'events': run['events'][:40],
            'warnings': over + ([sat['verdict']] if sat.get('provisional') else []) + run['warnings'] +
                        tab['warnings'],
            'saturation': sat, 'frameMaterials': frame_src, 'derivedLoads': derived_out, 'eddyNetwork': eddy_report,
            'cornerBand': band, 'eddyLoss': eddy, 'thermalSettling': settling, 'fieldResults': written, 'series': series_path}
    out = {'ok': True, 'case': case, 'winding': winding, 'cores': per_core,
           'regions': geo['regions'], 'plungerGapsM': {'positions_m': xs, 'gap_m': geo['gaps']},
           'comparison': _compare(per_core), 'files': files,
           'handoffs': [
               {'id': 'W4', 'what': 'force and inductance vs position', 'from': 'fem.axisym-magnetostatic sweep',
                'to': 'engines/solenoid_actuator', 'carried': 'L(x) table (PCHIP, force = its derivative)'},
               {'id': 'W5', 'what': 'current waveform with back-EMF', 'carried': 'series rows current_A, voltage_V'},
               {'id': 'W7', 'what': 'coil temperature over the duty cycle',
                'carried': 'series rows coil_T_K (+ case_T_K, hot_spot_T_K with the two-node model); thermalSettling',
                'note': ('two-node winding / case network derived from the geometry; R(T) of copper' if net is not None
                         else 'one-node coil; R(T) of copper')},
               {'id': 'W9', 'what': 'stop stress (not run here)', 'carried': 'summary impactSpeedMS / impactEnergyJ'},
               {'id': 'corners', 'what': 'wire-diameter tolerance band', 'carried': 'cornerBand'}],
           'magnetics': 'saturating' if saturating else 'linear',
           'honesty_labels': [('saturating magnetics (anhysteretic B-H curves; no hysteresis loss)'
                               if saturating else 'linear magnetics (no saturation)'), 'revolved axisymmetric field',
                              ('two-node lumped thermal (winding mean + case)' if net is not None
                               else 'lumped coil temperature'), 'hard inelastic stops',
                              ('iron eddy currents in the transient from a fitted passive network (linear harmonic '
                               'solves); magnetostatic field files carry no eddy currents' if spec.get('eddy')
                               else 'no core eddy currents in the transient'), 'prior values, not measured'],
           'plan': PLAN}
    # the exact spec this run used: the study export's geometry of record (DEMO_SPEC is mutable)
    with open(os.path.join(root, 'spec.json'), 'w') as f:
        json.dump(spec, f, indent=1, default=str)
    out['specPath'] = os.path.join(root, 'spec.json')
    out['specSha256'] = _sha(out['specPath'])
    with open(os.path.join(root, 'summary.json'), 'w') as f:
        json.dump(out, f, indent=1, default=str)
    out['summaryPath'] = os.path.join(root, 'summary.json')
    return out


def saturation_check(tab, run, regions):
    """Largest iron-region mean |B| over the run (linear: table value at 1 A x |I| at that instant, interpolated in
    x), against KNEE_T; and per sampled position the current at which some region's mean reaches the knee."""
    import numpy as np
    xs = np.asarray(tab['positions_m'], dtype=float)
    if tab.get('magnetics') == 'saturating':
        return _saturating_b_check(tab, run, regions)
    per_a = np.asarray([[b if b is not None else 0.0 for b in row] for row in tab.get('regionMeanB_T') or []],
                       dtype=float) / float(tab.get('current_A') or 1.0)
    if per_a.size == 0:
        return {'refused': 'the table carries no region-mean B'}
    names = [regions.get(str(REGION_PLUNGER if i == 0 else 2 + i), {}).get('name', 'region %d' % i)
             for i in range(per_a.shape[1])]
    worst = {'B_T': 0.0}
    for row in run['series']:
        q = min(max(row['q'] * 1e-3, xs[0]), xs[-1])
        b = np.array([np.interp(q, xs, per_a[:, k]) for k in range(per_a.shape[1])]) * abs(row['current_A'])
        k = int(b.argmax())
        if b[k] > worst['B_T']:
            worst = {'B_T': float(b[k]), 'region': names[k], 'time_s': row['t_s'], 'position_m': float(q),
                     'current_A': row['current_A']}
    knee_i = [float(KNEE_T / m) if m > 0 else None for m in per_a.max(axis=1)]
    out = {'kneeT': KNEE_T, 'kneeSource': 'screening value for soft iron (fem_axisym_magnetostatic), not a cited '
                                          'B-H curve for this material',
           'measure': 'volume-mean |B| per iron region (peak cell |B| is a corner singularity, mesh-dependent)',
           'maxRegionMeanBT': worst, 'kneeCurrentA_perPosition': dict(zip([float(x) for x in xs], knee_i)),
           'provisional': worst['B_T'] > KNEE_T}
    out['verdict'] = (('PROVISIONAL: %s reaches a mean |B| of %.2f T at x = %.4g m, I = %.2f A (knee %.1f T): the '
                       'linear table overstates force and inductance there; not for qualification'
                       % (worst['region'], worst['B_T'], worst['position_m'], worst['current_A'], KNEE_T))
                      if out['provisional'] else 'region-mean |B| stays below the %.1f T knee over the run' % KNEE_T)
    return out


def _saturating_b_check(tab, run, regions):
    """Saturating table: the largest region-mean |B| over the run, interpolated (bilinear) in x and |I| from the
    solved values; no knee verdict (the B-H curve carries the saturation)."""
    import numpy as np
    from scipy.interpolate import RegularGridInterpolator
    xs = np.asarray(tab['positions_m'], float)
    ig = np.asarray(tab['currents_A'], float)
    means = np.asarray([[[b if b is not None else 0.0 for b in row] for row in per_x] for per_x in tab['regionMeanB_T']],
                       float)                                    # [x][I without 0][region]
    data = np.concatenate([np.zeros((means.shape[0], 1, means.shape[2])), means], axis=1)
    names = [regions.get(str(REGION_PLUNGER if i == 0 else 2 + i), {}).get('name', 'region %d' % i)
             for i in range(means.shape[2])]
    f = RegularGridInterpolator((xs, ig), data)
    worst = {'B_T': 0.0}
    for row in run['series']:
        q = min(max(row['q'] * 1e-3, xs[0]), xs[-1])
        b = f([[q, min(abs(row['current_A']), ig[-1])]])[0]
        k = int(b.argmax())
        if b[k] > worst['B_T']:
            worst = {'B_T': float(b[k]), 'region': names[k], 'time_s': row['t_s'], 'position_m': float(q),
                     'current_A': row['current_A']}
    return {'measure': 'volume-mean |B| per iron region from the saturating solves (bilinear in x and |I|)',
            'maxRegionMeanBT': worst, 'provisional': False, 'magnetics': 'saturating',
            'verdict': 'saturation modelled with the B-H curves (%s); largest region-mean |B| %.2f T in %s'
                       % (', '.join(c['name'] for c in tab.get('curves') or ()), worst['B_T'], worst.get('region'))}


def _eddy_line(core, lam):
    from materialsScience.engines.solenoid_actuator import lamination_eddy_loss
    if not lam:
        return {'refused': 'no lamination block (thickness_m, b_peak_T, frequency_hz) in the spec'}
    if not core.get('resistivity_ohm_m'):
        return {'refused': 'no cited resistivity for %s (electrical-steel:note:3): the eddy-loss line is refused, '
                           'not zeroed' % core['name']}
    p = lamination_eddy_loss(lam['thickness_m'], core['resistivity_ohm_m'], lam['b_peak_T'], lam['frequency_hz'])
    return {'W_m3': p, 'formula': '(pi d f B)^2 / (6 rho), classical thin sheet', 'inputs': dict(lam)}


def core_resistivity(core):
    """The core's resistivity: the spec's own (with its source), else the B-H curve's (engines/bh_curves, with the
    curve's source) -> (ohm m, source) or (None, reason)."""
    if core.get('resistivity_ohm_m'):
        return float(core['resistivity_ohm_m']), core.get('resistivity_source') or core.get('source', '')
    if core.get('bh'):
        from materialsScience.engines.bh_curves import BHCurve
        d = BHCurve(core['bh'], mu_ri=core.get('mu_ri')).describe()
        if d.get('resistivity_ohm_m'):
            return float(d['resistivity_ohm_m']), 'B-H curve %s: %s' % (core['bh'], d.get('resistivity_source'))
    return None, 'no resistivity on the core or its B-H curve'


def eddy_networks(spec, core, coil_rect, turns, plunger):
    """The fitted eddy networks for one core (engines/eddy_lumped): at the core's mu_r (used in the run) and at
    mu_r x mu_r_low_factor (the bracket for saturated iron, whose incremental permeability is far lower). Conductors:
    the plunger and the frame parts of the core material (sigma = 1 / resistivity); frame parts of another material
    need their own resistivity_ohm_m, else they are entered non-conducting and listed.
    spec.eddy: {'frequencies_hz', 'positions_m' (default: the stops and five points between), 'cell_m',
                'mu_r_low_factor' (default 1/8)} -> (network for the run, report) or (None, reason)."""
    import numpy as np
    from materialsScience.engines.eddy_lumped import eddy_network_table
    e = spec['eddy']
    rho, rho_src = core_resistivity(core)
    if not rho:
        return None, rho_src
    regs0, _ = magnetic_regions(dict(spec, magnetics='linear'), core)
    g = spec['geometry']
    non_cond = []
    sig = [1.0 / rho]
    for f in g.get('frame') or ():
        if f['material'] == 'core':
            sig.append(1.0 / rho)
        elif f['material'].get('resistivity_ohm_m'):
            sig.append(1.0 / float(f['material']['resistivity_ohm_m']))
        else:
            sig.append(0.0)
            non_cond.append(f.get('id'))
    lo, hi = plunger['x_min_m'], plunger['x_max_m']
    xs = [float(x) for x in (e.get('positions_m') or list(np.linspace(lo, hi, 7)))]
    freqs = e.get('frequencies_hz') or list(np.geomspace(1.0, 100.0, 9))
    factor = float(e.get('mu_r_low_factor', 0.125))
    out = {}
    for label, fac in (('nominal', 1.0), ('lowMu', factor)):
        def regions_at(x, fac=fac):
            rr = []
            for k, r in enumerate(regs0):
                q = {kk: r[kk] for kk in ('r0', 'z0', 'r1', 'z1')}
                if r.get('moves'):
                    q['z0'], q['z1'] = q['z0'] + x, q['z1'] + x
                q['mu_r'] = float(r['mu_r']) * fac
                q['sigma_S_m'] = sig[k]
                rr.append(q)
            return rr
        tab = eddy_network_table(g['box']['r_max_m'], g['box']['z_max_m'], coil_rect, regions_at, xs, freqs, turns,
                                 refine=int(spec.get('refine', 12)), cell_m=float(e.get('cell_m', 2.5e-4)))
        if not tab['ok']:
            return None, tab['error']
        out[label] = {'mu_r_factor': fac, 'network': {k: tab[k] for k in ('positions_m', 'tau_s', 'g_S')},
                      'L0_H': tab['L0_H'], 'fitWorst': {
                          'eddyResistanceRel': max(f['eddyResistanceRelErrMax'] for f in tab['fit']),
                          'inductanceDropRel': max(f['inductanceDropRelErrMax'] for f in tab['fit'])},
                      'solves': [{'x_m': f['x_m'], 'R_eddy_ohm_at': {('%g Hz' % r['f_hz']): r['R_eddy_ohm']
                                                                     for r in f['solves']}} for f in tab['fit']],
                      'warnings': tab['warnings'], 'method': tab['method'], 'validity': tab['validity']}
    report = {'resistivity_ohm_m': rho, 'resistivitySource': rho_src, 'nonConductingFrameParts': non_cond,
              'nominal': out['nominal'], 'lowMu': out['lowMu'], 'effect': {},
              'labels': ['iron eddy currents: passive Foster network fitted to linear time-harmonic solves; solid '
                         '(unlaminated) parts; sigma at room temperature',
                         'bracket: the same fit at mu_r x %g (saturated iron)' % factor]}
    return out['nominal']['network'], report


def thermal_network(spec):
    """The two-node winding / case network (engines/winding_thermal) from the case geometry and spec.thermal:
    {'model': 'two-node', 'T_amb_K', 'wire_od_m', 'k_enamel_W_mK', 'winding_emissivity', 'case_emissivity' (framed),
     'case_material' (winding_thermal.SOLIDS key, framed), 'orientation', 'matrix'?, 'sources'}. The case is the
    frame parts (none -> the winding surface sees the air)."""
    from materialsScience.engines import winding_thermal as wt
    th, g = spec['thermal'], spec['geometry']
    c, w = g['coil'], spec['winding']
    src = th.get('sources') or {}
    wind = {'r_inner_m': c['r_inner_m'], 'r_outer_m': c['r_outer_m'], 'height_m': c['length_m'], 'z0_m': c['z0_m'],
            'turns': w['turns'], 'wire_d_m': w['wire_d_m'], 'wire_od_m': th['wire_od_m'],
            'k_enamel_W_mK': th['k_enamel_W_mK'], 'emissivity': th['winding_emissivity'],
            'matrix': th.get('matrix', 'air'),
            'sources': {'k_enamel': src.get('k_enamel', ''), 'emissivity': src.get('winding_emissivity', '')}}
    frame = g.get('frame') or []
    case = None
    if frame:
        case = {'rects': [_rect(f) for f in frame], 'material': th['case_material'],
                'emissivity': th['case_emissivity'], 'sources': {'emissivity': src.get('case_emissivity', '')}}
    return wt.winding_network({'winding': wind, 'case': case, 'orientation': th.get('orientation', 'vertical')})


def _thermal_long_run(run, net, thermal, spec, tab, plunger, winding, cdir, eddy_net=None):
    """The coil over the thermal time scale (hours) with the two-node network and the drive's heat averaged per
    period. The mean heat at winding temperature T comes from full electromechanical drive periods run isothermal at
    four temperatures; it is CHECKED by one more such period at the steady temperature (the law: isothermal one-period runs at four temperatures). Also: the temperature ripple per pulse, and the steady state at case emissivity 0.1 and
    0.9 (surface finish brackets)."""
    from materialsScience.engines import solenoid_actuator as sa
    from materialsScience.engines import winding_thermal as wt
    drive = spec['drive']
    rows = run['series']
    t_end = rows[-1]['t_s']
    period = float(drive.get('period_s') or 0) or t_end
    if t_end < period - 1e-12:
        return {'ok': False, 'error': 'the run (%g s) is shorter than one drive period (%g s)' % (t_end, period)}
    tail = [r for r in rows if r['t_s'] >= t_end - period - 1e-12]
    e = sum(0.5 * (a['power_W'] + b['power_W']) * (b['t_s'] - a['t_s']) for a, b in zip(tail[:-1], tail[1:]))
    span = tail[-1]['t_s'] - tail[0]['t_s']
    p_run = e / span
    t_run = sum(r['coil_T_K'] for r in tail) / len(tail)
    r_ref, alpha, t_ref = winding['R_ohm'], winding['alpha'], winding['t_ref']
    res = lambda tt: r_ref * (1 + alpha * (tt - t_ref))
    t_amb = float(thermal['T_amb_K'])

    def period_power(tt):
        """Mean winding heat over one drive period with the coil isothermal at tt (a full electromechanical period:
        pull-in, hold, release)."""
        rr = sa.simulate_actuator(tab, {'R_ohm': res(tt), 'alpha': 0.0, 't_ref': t_amb}, plunger, drive, period,
                                  eddy=eddy_net)
        if not rr['ok']:
            raise ValueError('isothermal period at %.0f K: %s' % (tt, rr['error']))
        eddy_w[tt] = (rr['summary']['eddyLossJ'] or 0.0) / period
        pull_at[tt] = rr['summary']['pullInTimeS']
        return rr['summary']['resistiveJ'] / period
    eddy_w, pull_at = {}, {}
    # P(T) through isothermal periods at 0 / 100 / 200 / 300 K above ambient (PCHIP in T; linear beyond)
    from scipy.interpolate import PchipInterpolator
    t_nodes = [t_amb + d for d in (0.0, 100.0, 200.0, 300.0)]
    try:
        p_nodes = [period_power(tt) for tt in t_nodes]
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    pp = PchipInterpolator(t_nodes, p_nodes)
    slope_hi = (p_nodes[-1] - p_nodes[-2]) / 100.0

    def p_of(tw):
        if tw <= t_nodes[-1]:
            return float(pp(max(tw, t_nodes[0])))
        return max(p_nodes[-1] + slope_hi * (tw - t_nodes[-1]), 0.0)
    law = 'P(T): isothermal drive periods at T_amb + 0 / 100 / 200 / 300 K, PCHIP in T'
    # iron eddy heat (per period) goes to the case node; with no case node (open core) it is not counted (stated).
    # The eddy loss depends strongly on whether the plunger pulls in (motion EMF), which depends on the winding
    # temperature: it is taken at the steady winding temperature (PCHIP over the nodes; one fixed-point pass from
    # the T_amb + 100 K value; the case node takes milliwatts against watts in the winding, so one pass suffices)
    count_eddy = eddy_net is not None and net.case is not None
    e_of = PchipInterpolator(t_nodes, [eddy_w[tt] for tt in t_nodes]) if count_eddy else None
    p_case = max(float(e_of(t_nodes[1])), 0.0) if count_eddy else 0.0
    lr = wt.long_run(net, p_of, t_amb, p_case=p_case)
    if lr['ok'] and count_eddy:
        p_case = max(float(e_of(min(max(lr['steady']['T_w'], t_nodes[0]), t_nodes[-1]))), 0.0)
        lr = wt.long_run(net, p_of, t_amb, p_case=p_case)
    if not lr['ok']:
        return lr
    st = lr['steady']
    # check the power law by one isothermal period at the steady temperature
    try:
        p_chk = period_power(st['T_w'])
    except ValueError:
        p_chk = None
    # pull-in with the coil hot: the wire corners run from ambient; these isothermal periods show whether the
    # actuator still pulls in once the coil has reached its steady temperature (None = no pull-in in the period)
    # the hottest winding temperature that still pulls in: bisection between the hottest pulling and the coolest
    # failing temperature found (to 1 K); None when every temperature pulls in, or none does
    ok_t = [k for k in pull_at if pull_at[k] is not None]
    bad_t = [k for k in pull_at if pull_at[k] is None]
    t_crit = None
    if ok_t and bad_t and max(ok_t) < min(bad_t):
        lo_t, hi_t = max(ok_t), min(bad_t)
        try:
            while hi_t - lo_t > 1.0:
                mid = 0.5 * (lo_t + hi_t)
                period_power(mid)
                lo_t, hi_t = (mid, hi_t) if pull_at[mid] is not None else (lo_t, mid)
            t_crit = lo_t
        except ValueError:
            t_crit = None
    hot_pull = {'T_K': sorted(pull_at), 'pullInTimeS': [pull_at[k] for k in sorted(pull_at)],
                'hottestPullingWindingK': t_crit,
                'atSteadyWindingK': st['T_w'], 'atSteadyPullInS': pull_at.get(st['T_w']),
                'note': 'isothermal one-period runs (winding mean temperature sets R); nominal wire'}
    on_s = float(drive.get('on_s') or period)
    p_on = max(r['power_W'] for r in tail)
    sens = {}
    for eps in (0.1, 0.9):
        if net.case is None:
            break
        alt = wt.WindingThermal(dict(net.__dict__, e_outer=eps))
        s2 = alt.steady(p_of, t_amb)
        sens['case_emissivity_%g' % eps] = None if s2 is None else {'T_w': s2['T_w'], 'T_hot': s2['T_hot']}
    curve_path = os.path.join(cdir, 'thermal-long-run.json')
    with open(curve_path, 'w') as f:
        json.dump({'t_s': lr['t_s'], 'winding_mean_K': lr['T_w'], 'case_K': lr['T_c'], 'hot_spot_K': lr['T_hot'],
                   'note': 'cycle-averaged heat; the per-pulse ripple is in the case summary'}, f)
    return {'ok': True, 'model': 'two-node (engines/winding_thermal)', 'network': net.describe(t_amb),
            'meanPowerLastPeriodW': p_run, 'runWindingMeanK': t_run, 'powerLaw': law,
            'eddyHeatToCaseW': p_case, 'eddyHeatAtNodesW': {'T_K': t_nodes, 'W': [eddy_w[k] for k in t_nodes]},
            'hotPullIn': hot_pull, 'eddyHeatNote': ('iron eddy loss per period at the steady winding temperature, added to the case node'
                                                        if count_eddy else ('no eddy network' if eddy_net is None else
                                                        'open core: no case node, iron eddy heat not counted')),
            'powerNodes': {'T_K': t_nodes, 'P_W': p_nodes},
            'steady': st, 'tauEstimateS': lr['tauEstimateS'], 'within1K_s': lr['within1K_s'],
            'powerLawCheck': {'isothermalPeriodMeanW': p_chk, 'lawW': st['P_W'],
                              'rel': (abs(p_chk - st['P_W']) / st['P_W']) if p_chk else None},
            'ripplePerPulseK': p_on * on_s / net.c_w, 'emissivitySensitivity': sens or None,
            'curve': curve_path, 'labels': net.labels}


def _thermal_settling(run, thermal, drive):
    """Where the coil temperature is heading (one-node coil: tau = R_th C_th). Over a run much shorter than tau the
    coil has NOT settled; the estimate is T_amb + (mean power over the last drive period) x R_th, exact for a
    constant coil resistance and approximate when R rises with T (the power then falls as it warms, for a voltage
    drive, so the estimate is high)."""
    if not thermal:
        return None
    rows = run['series']
    t_end = rows[-1]['t_s']
    period = float(drive.get('period_s') or 0) or t_end
    tau = thermal['R_th_K_W'] * thermal['C_th_J_K']
    if t_end < period - 1e-12:
        return {'tau_s': tau, 'runOverTau': t_end / tau, 'settled': False, 'steadyMeanTempEstimateK': None,
                'refused': 'the run (%g s) is shorter than one drive period (%g s): no mean power to extrapolate'
                           % (t_end, period)}
    tail = [r for r in rows if r['t_s'] >= t_end - period - 1e-12]
    if len(tail) < 2:
        return None
    energy = sum(0.5 * (a['power_W'] + b['power_W']) * (b['t_s'] - a['t_s']) for a, b in zip(tail[:-1], tail[1:]))
    p_mean = float(energy / (tail[-1]['t_s'] - tail[0]['t_s']))
    return {'tau_s': tau, 'runOverTau': t_end / tau, 'settled': t_end > 5 * tau,
            'meanPowerLastPeriodW': p_mean, 'steadyMeanTempEstimateK': thermal['T_amb_K'] + p_mean * thermal['R_th_K_W'],
            'note': 'one-node estimate; high when R(T) rises under a voltage drive; settled only past ~5 tau'}


def _compare(per_core):
    names = list(per_core)
    if len(names) < 2:
        return None
    a, b = per_core[names[0]]['summary'], per_core[names[1]]['summary']
    out = {'cores': names[:2]}
    for k in ('pullInTimeS', 'impactEnergyJ', 'finalTempK', 'peakCurrentA', 'peakBT'):
        if a.get(k) is not None and b.get(k) is not None:
            out[k] = {names[0]: a[k], names[1]: b[k], 'difference': b[k] - a[k]}
    return out


def actuator_analysis(manager, spec_json='', out_dir='', write_fields='1'):
    """AnalysisDefinition entry point (msci-solenoid-actuator): run a spec (JSON; '' = DEMO_SPEC)."""
    from materialsScience.field_results import results_dir
    spec = json.loads(spec_json) if spec_json else copy.deepcopy(DEMO_SPEC)
    return run_case(spec, out_dir or os.path.join(results_dir(), 'actuator'),
                    write_fields=str(write_fields) not in ('0', 'false', 'False', ''), manager=manager)
