"""
@module materialsScience.solenoid_frame_compare

mpe-9 follow-up: the open-core actuator against the same actuator inside an iron frame (return sleeve, upper cap,
pole, lower return washer), both core materials, one drive, one set of sample positions, one mesh. Asked for by
Codex (~/collab/codex-outbox/2026-12-05-codex-mpe9-consumer-and-geometry.txt section 2) as an inexpensive preview,
not an optimisation and not the final hardware.

Each geometry runs the whole solenoid_actuator_case chain (table, fields, transient, corners, thermal). On top:

  mesh check    the table again at half the cell size, highest-mu_r core: relative change of L, of F/I^2 and of the
                largest region-mean |B| at every position. Peak cell |B| is NOT compared: it sits on a corner
                singularity and grows with every refinement.
  domain check  the table again in a box twice as wide and 0.5 m taller with the parts lifted 0.25 m (more air
                on every side): relative change of L and F/I^2. A = 0 on the box confines the flux.
  saturation    per geometry and core (solenoid_actuator_case.saturation_check): past the knee the run is
                PROVISIONAL and does not qualify anything.

Nothing here is a reference value: these are self-consistency checks (AP1). AP2 needs an independent reference on
this geometry (a magnetic-circuit hand estimate does not hold here: the plunger leaves the lower washer after
10 mm, so the lower return path is an axial air gap that changes with x).
"""
import copy
import json
import os

#: Codex's provisional comparison fixture, rectangles in the case's (r, z) metres. No part rows exist for these yet:
#: part_ref names the fixture entry so a later part row can take its place.
FRAME_FIXTURE = {
    'source': 'Codex (local), ~/collab/codex-outbox/2026-12-05-codex-mpe9-consumer-and-geometry.txt section 2: '
              'provisional comparison fixture, not the final hardware specification',
    'parts': [
        {'id': 'return-sleeve', 'r0': 0.022, 'z0': 0.320, 'r1': 0.028, 'z1': 0.480},
        {'id': 'upper-cap', 'r0': 0.0, 'z0': 0.460, 'r1': 0.022, 'z1': 0.480},
        {'id': 'pole', 'r0': 0.0, 'z0': 0.4405, 'r1': 0.010, 'z1': 0.460},
        {'id': 'lower-return-washer', 'r0': 0.0105, 'z0': 0.320, 'r1': 0.022, 'z1': 0.330}],
}

#: Common sample positions: two guard points behind the rest stop (the plunger further out: collision-free for both
#: geometries, so the force at rest is a two-sided slope), 5 mm steps, then finer as the 0.5 mm pole gap closes
#: (gap 2.5, 1.5, 1.0, 0.5 mm). No guard past full stroke: that would enter pole contact (Codex: keep it one-sided).
COMPARE_POSITIONS = [-0.005, -0.0025, 0.0, 0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.035, 0.038, 0.039, 0.0395, 0.04]
STROKE = [0.0, 0.04]
#: Field files at rest, mid-stroke and the last two gaps (1.5 and 0.5 mm): ~7.5 MB each on the 0.5 mm graded mesh.
FIELD_POSITIONS = [0.0, 0.02, 0.039, 0.04]


def frame_parts(fixture=None, material='core'):
    fx = fixture or FRAME_FIXTURE
    return [dict(p, material=material, part_ref=p.get('part_ref') or 'fixture:solenoid-frame-20261205/%s' % p['id'])
            for p in fx['parts']]


def variant_specs(base=None, fixture=None, positions=None, field_positions=None, cell_m=0.0005):
    """(open spec, framed spec): identical except geometry.frame."""
    from materialsScience.solenoid_actuator_case import DEMO_SPEC
    base = copy.deepcopy(base or DEMO_SPEC)
    base['positions_m'] = list(positions or COMPARE_POSITIONS)
    base['field_positions_m'] = list(FIELD_POSITIONS if field_positions is None else field_positions)
    base['mesh'] = {'cell_m': float(cell_m)}
    base['stroke_m'] = list(STROKE)
    name = base['name']
    open_ = dict(copy.deepcopy(base), name=name + '-open')
    open_['geometry'].pop('frame', None)
    framed = dict(copy.deepcopy(base), name=name + '-framed')
    framed['geometry']['frame'] = frame_parts(fixture)
    return open_, framed


def _table(spec, core, cell_m, lift_m=0.0, r_scale=1.0, z_extra=0.0):
    from materialsScience.engines.lookup_tables import solenoid_inductance_table
    from materialsScience.solenoid_actuator_case import coil_rects, magnetic_regions
    regs, _ = magnetic_regions(spec, core)
    coils = coil_rects(spec)
    lift = lambda r: dict(r, z0=float(r['z0']) + lift_m, z1=float(r['z1']) + lift_m)
    box = spec['geometry']['box']
    return solenoid_inductance_table(box['r_max_m'] * r_scale, box['z_max_m'] + z_extra, [lift(c) for c in coils],
                                     [lift(r) for r in regs], spec['positions_m'], turns=spec['winding']['turns'],
                                     current=1.0, refine=int(spec.get('refine', 12)), cell_m=cell_m)


def _rel(a, b):
    return [abs(y - x) / abs(x) if x else None for x, y in zip(a, b)]


def _maxmean(tab):
    return [max(b for b in row if b is not None) for row in tab['regionMeanB_T']]


def convergence(spec, core, cell_m, check_cell_m):
    """Mesh and domain sensitivity of the table (module docstring)."""
    base = _table(spec, core, cell_m)
    fine = _table(spec, core, check_cell_m)
    wide = _table(spec, core, cell_m, lift_m=0.25, r_scale=2.0, z_extra=0.5)
    for t in (base, fine, wide):
        if not t['ok']:
            return {'ok': False, 'error': t['error']}
    out = {'ok': True, 'core': core['name'], 'positions_m': base['positions_m'],
           'mesh': {'cell_m': [cell_m, check_cell_m],
                    'L_rel': _rel(base['inductance_H'], fine['inductance_H']),
                    'forcePerA2_rel': _rel(base['force_per_A2_N'], fine['force_per_A2_N']),
                    'regionMeanB_rel': _rel(_maxmean(base), _maxmean(fine)),
                    'L_fine_H': fine['inductance_H'], 'forcePerA2_fine_N': fine['force_per_A2_N']},
           'domain': {'box': ['as specified', 'r_max x 2, z_max + 0.5 m, parts lifted 0.25 m'],
                      'L_rel': _rel(base['inductance_H'], wide['inductance_H']),
                      'forcePerA2_rel': _rel(base['force_per_A2_N'], wide['force_per_A2_N'])}}
    for k in ('mesh', 'domain'):
        out[k]['max'] = {m: max(v for v in out[k][m] if v is not None) for m in ('L_rel', 'forcePerA2_rel')}
    out['mesh']['max']['regionMeanB_rel'] = max(v for v in out['mesh']['regionMeanB_rel'] if v is not None)
    return out


def _row(core_out, xs, i_ss):
    t, s, sat = core_out['table'], core_out['summary'], core_out['saturation']
    pick = lambda arr, x: arr[xs.index(x)] if x in xs else None
    from scipy.interpolate import PchipInterpolator
    rest = float(STROKE[0])
    slope = float(PchipInterpolator(t['positions_m'], t['inductance_H']).derivative()(rest))
    return {'L_mH': {str(x): pick(t['inductance_H'], x) * 1e3 for x in (rest, xs[-1])},
            'forceAtRestSteadyN': {'value': 0.5 * i_ss ** 2 * slope, 'current_A': i_ss,
                                   'what': '1/2 I^2 dL/dx at rest on the transient engine\'s own PCHIP curve, I = V/R '
                                           'at ambient (the most the drive gives with the plunger held)'},
            'forcePerA2_N': {str(x): pick(t['force_per_A2_N'], x) for x in (0.0, 0.02, 0.039, xs[-1]) if x in xs},
            'pullInTimeS': s.get('pullInTimeS'), 'impactSpeedMS': s.get('impactSpeedMS'),
            'impactEnergyJ': s.get('impactEnergyJ'), 'peakCurrentA': s.get('peakCurrentA'),
            'cornerBandPullInS': (core_out.get('cornerBand') or {}).get('pullInTimeS'),
            'cornersWithoutPullIn': ((core_out.get('cornerBand') or {}).get('missing') or {}).get('pullInTimeS', []),
            'maxRegionMeanBT': sat.get('maxRegionMeanBT'), 'provisional': sat.get('provisional'),
            'kneeCurrentA': {str(x): sat['kneeCurrentA_perPosition'].get(x) for x in (rest, xs[-1])},
            'verdict': sat.get('verdict')}


def run_frame_comparison(out_dir, base=None, fixture=None, positions=None, field_positions=None, cell_m=0.0005,
                         check_cell_m=0.00025, write_fields=True, corners=True, checks=True, manager=None):
    """Run both variants and the checks; write <out_dir>/frame-comparison.json. -> the comparison dict."""
    from materialsScience.solenoid_actuator_case import run_case
    open_, framed = variant_specs(base, fixture, positions, field_positions, cell_m)
    for sp in (open_, framed):
        sp.pop('eddy', None)            # the linear comparison stays the linear, eddy-free reference
    os.makedirs(out_dir, exist_ok=True)
    runs, conv = {}, {}
    for label, spec in (('open', open_), ('framed', framed)):
        res = run_case(spec, out_dir, write_fields=write_fields, corners=corners, manager=manager)
        if not res.get('ok'):
            return {'ok': False, 'error': '%s: %s' % (label, res.get('error')), 'problems': res.get('problems')}
        runs[label] = res
        if checks:
            core = max(spec['cores'], key=lambda c: c['mu_r'])
            conv[label] = convergence(spec, core, cell_m, check_cell_m)
    xs = [float(x) for x in open_['positions_m']]
    hold = float(open_['plunger'].get('preload_N', 0.0)) + float(open_['plunger'].get('external_N', 0.0))
    drive = open_['drive']
    i_ss = (float(drive['value']) / runs['open']['winding']['R_ohm'] if drive.get('kind') == 'voltage'
            else float(drive['value']))
    table = {label: {core: _row(c, xs, i_ss) for core, c in r['cores'].items()} for label, r in runs.items()}
    out = {'ok': True, 'format': 'polari-actuator-frame-comparison/1',
           'fixture': (fixture or FRAME_FIXTURE)['source'],
           'common': {'positions_m': xs, 'stroke_m': open_['stroke_m'], 'field_positions_m': open_['field_positions_m'], 'mesh_cell_m': cell_m,
                      'drive': open_['drive'], 'winding': open_['winding'], 'plunger': open_['plunger'],
                      't_end_s': open_['t_end_s']},
           'regions': runs['framed']['regions'],
           'plungerGapsM': runs['framed']['plungerGapsM'],
           'comparison': table, 'convergence': conv,
           'restHoldBackN': {'value': hold, 'what': 'spring preload + external load at rest: the magnetic force at '
                                                    'rest must exceed it for the plunger to move'},
           'summaries': {label: r['summaryPath'] for label, r in runs.items()},
           'files': [f for r in runs.values() for f in r['files']],
           'labels': ['provisional comparison fixture (Codex), not the final hardware',
                      'mechanical stop at the last sampled position is an ideal constraint; no stop material or '
                      'compliance, no stress qualification',
                      'axisymmetric: does not stand in for a slotted or laminated rectangular design',
                      'linear magnetics; saturated runs are PROVISIONAL',
                      'force/I^2 at full stroke is one-sided (the table is not extended into pole contact); at '
                      'rest it is two-sided (guard points behind the rest stop)']}
    path = os.path.join(out_dir, 'frame-comparison.json')
    with open(path, 'w') as f:
        json.dump(out, f, indent=1, default=str)
    out['path'] = path
    return out


def frame_comparison_analysis(manager, out_dir='', write_fields='1'):
    """AnalysisDefinition entry point (msci-solenoid-frame-compare): the demo actuator, open vs Codex's frame."""
    from materialsScience.field_results import results_dir
    return run_frame_comparison(out_dir or os.path.join(results_dir(), 'actuator-frame-compare'),
                                write_fields=str(write_fields) not in ('0', 'false', 'False', ''), manager=manager)


# ------------------------------------------------------------------------------------------------------------------
# saturating comparison (B-H curves): the same two geometries and cores, nonlinear tables, side by side with the linear

def _sat_job(args):
    spec, out_dir, write_fields, corners = args
    from materialsScience.solenoid_actuator_case import run_case
    return run_case(spec, out_dir, write_fields=write_fields, corners=corners)


def _sat_row(core_out, i_ss):
    from materialsScience.engines.solenoid_actuator import magnetics_of
    t, s, sat = core_out['table'], core_out['summary'], core_out['saturation']
    mag = magnetics_of(t)
    rest, full = float(STROKE[0]), float(STROKE[1])
    return {'secantL_mH_at_Iss': {str(x): mag.inductance(i_ss, x) * 1e3 for x in (rest, full)},
            'forceN_at_Iss': {str(x): mag.force(i_ss, x) for x in (rest, 0.02, 0.039, full)},
            'pullInTimeS': s.get('pullInTimeS'), 'impactSpeedMS': s.get('impactSpeedMS'),
            'impactEnergyJ': s.get('impactEnergyJ'), 'peakCurrentA': s.get('peakCurrentA'),
            'cornerBandPullInS': (core_out.get('cornerBand') or {}).get('pullInTimeS'),
            'cornersWithoutPullIn': ((core_out.get('cornerBand') or {}).get('missing') or {}).get('pullInTimeS', []),
            'maxRegionMeanBT': sat.get('maxRegionMeanBT'), 'balanceErrorRel': s.get('balanceErrorRel'),
            'energyConsistencyRel': t.get('energyConsistencyRel'), 'currentGridA': t.get('currents_A'),
            'thermal': _thermal_row(core_out.get('thermalSettling')),
            'eddy': _eddy_row(core_out.get('eddyNetwork')),
            'warnings': core_out.get('warnings', [])[:8]}


def _eddy_row(en):
    """The eddy network's effect in one line per quantity (None without an eddy block)."""
    if not en:
        return None
    eff = en.get('effect') or {}
    pick = lambda d: {k: d.get(k) for k in ('pullInTimeS', 'impactEnergyJ', 'eddyLossJ', 'peakEddyPowerW')} if d else None
    rel = (eff.get('nominal') or {}).get('releaseEvents') or []
    return {'withoutEddy': pick(eff.get('withoutEddy')), 'nominal': pick(eff.get('nominal')),
            'lowMu': pick(eff.get('lowMuEddy')), 'nominalRelease': rel,
            'fitWorst': {'nominal': en['nominal']['fitWorst'], 'lowMu': en['lowMu']['fitWorst']},
            'R_eddy_ohm_full_stroke': en['nominal']['solves'][-1]['R_eddy_ohm_at'],
            'resistivitySource': en['resistivitySource']}


def _thermal_row(ts):
    """The two-node long-run thermal result in one line per quantity (None for the one-node model)."""
    if not ts or not ts.get('ok') or 'steady' not in ts:
        return None
    st, net = ts['steady'], ts['network']
    return {'steadyWindingMeanK': st['T_w'], 'steadyHotSpotK': st['T_hot'], 'steadyCaseK': st['T_c'],
            'meanHeatW': st['P_W'], 'marginToClassK': ts.get('marginK'), 'within1K_s': ts['within1K_s'],
            'ripplePerPulseK': ts['ripplePerPulseK'], 'emissivitySensitivity': ts.get('emissivitySensitivity'),
            'R_K_W': {'winding_mean': net['r_w_mean'], 'winding_hot': net['r_w_hot'], 'gap_conduction':
                      net['r_gap_cond'], 'surface_at_50K': net['atReferenceRise']['R_surface_K_W']},
            'powerLawCheckRel': ts['powerLawCheck']['rel'], 'eddyHeatToCaseW': ts.get('eddyHeatToCaseW'),
            'hotPullIn': {k: (ts.get('hotPullIn') or {}).get(k) for k in
                          ('hottestPullingWindingK', 'atSteadyWindingK', 'atSteadyPullInS')}}


def sat_mesh_check(spec, core, cell_m, check_cell_m, i_ss, positions=(0.0, 0.039, 0.04)):
    """Saturating flux at the nominal current on two meshes (selected positions): relative change of lambda."""
    from materialsScience.engines.fem_axisym_magnetostatic_nl import solve_axisym_magnetostatic_nl
    from materialsScience.solenoid_actuator_case import coil_rects, magnetic_regions
    regs, _ = magnetic_regions(spec, core)
    box = spec['geometry']['box']
    allr = [dict(r, z0=float(r['z0']) + x, z1=float(r['z1']) + x) if r.get('moves') else r
            for x in spec['positions_m'] for r in regs] + coil_rects(spec)
    win = {'r0': min(float(r['r0']) for r in allr), 'r1': max(float(r['r1']) for r in allr),
           'z0': min(float(r['z0']) for r in allr), 'z1': max(float(r['z1']) for r in allr)}
    out = {'core': core['name'], 'current_A': i_ss, 'cell_m': [cell_m, check_cell_m], 'positions_m': list(positions),
           'lambda_rel': [], 'regionMeanB_rel': []}
    for x in positions:
        moved = [{k: v for k, v in (dict(r, z0=float(r['z0']) + x, z1=float(r['z1']) + x) if r.get('moves')
                                    else dict(r)).items() if k != 'moves'} for r in regs]
        a, b = (solve_axisym_magnetostatic_nl(box['r_max_m'], box['z_max_m'], coil_rects(spec), moved,
                                              turns=spec['winding']['turns'], current=i_ss,
                                              refine=int(spec.get('refine', 12)), mesh_focus=dict(win, cell_m=c))
                for c in (cell_m, check_cell_m))
        if not (a['ok'] and b['ok']):
            return {'ok': False, 'error': a.get('error') or b.get('error')}
        out['lambda_rel'].append(abs(b['fluxLinkageWb'] - a['fluxLinkageWb']) / a['fluxLinkageWb'])
        ma, mb = max(v for v in a['regionMeanBT'] if v), max(v for v in b['regionMeanBT'] if v)
        out['regionMeanB_rel'].append(abs(mb - ma) / ma)
    out['ok'] = True
    out['max'] = {'lambda_rel': max(out['lambda_rel']), 'regionMeanB_rel': max(out['regionMeanB_rel'])}
    return out


def run_saturation_comparison(out_dir, base=None, fixture=None, positions=None, field_positions=None,
                              cell_m=0.0005, check_cell_m=0.00025, write_fields=True, corners=True, checks=True,
                              linear_comparison=None, workers=2, current_fractions=None):
    """Both geometries x both cores with SATURATING tables (spec.magnetics = 'saturating'), run in `workers`
    processes (one per geometry), compared with the linear frame comparison (path to its frame-comparison.json, or
    None to leave the linear columns out). Writes <out_dir>/saturation-comparison.json."""
    import multiprocessing
    open_, framed = variant_specs(base, fixture, positions, field_positions, cell_m)
    for sp in (open_, framed):
        sp['magnetics'] = 'saturating'
        sp['name'] = sp['name'] + '-sat'
        if current_fractions:
            sp['current_fractions'] = list(current_fractions)
    os.makedirs(out_dir, exist_ok=True)
    jobs = [(open_, out_dir, write_fields, corners), (framed, out_dir, write_fields, corners)]
    if workers and workers > 1:
        with multiprocessing.get_context('fork').Pool(min(workers, 2)) as pool:
            res = pool.map(_sat_job, jobs)
    else:
        res = [_sat_job(j) for j in jobs]
    runs = dict(zip(('open', 'framed'), res))
    for label, r in runs.items():
        if not r.get('ok'):
            return {'ok': False, 'error': '%s: %s' % (label, r.get('error')), 'problems': r.get('problems')}
    i_ss = float(open_['drive']['value']) / runs['open']['winding']['R_ohm']
    table = {label: {core: _sat_row(c, i_ss) for core, c in r['cores'].items()} for label, r in runs.items()}
    linear = None
    if linear_comparison and os.path.exists(linear_comparison):
        with open(linear_comparison) as fh:
            lin = json.load(fh)
        linear = {g: {c: {k: v.get(k) for k in ('pullInTimeS', 'impactSpeedMS', 'impactEnergyJ', 'cornerBandPullInS',
                                                  'cornersWithoutPullIn', 'forceAtRestSteadyN', 'maxRegionMeanBT')}
                      for c, v in cs.items()} for g, cs in lin['comparison'].items()}
    conv = {}
    if checks:
        core = max(framed['cores'], key=lambda c: c['mu_r'])
        conv['framed'] = sat_mesh_check(framed, core, cell_m, check_cell_m, i_ss)
    out = {'ok': True, 'format': 'polari-actuator-saturation-comparison/1',
           'fixture': (fixture or FRAME_FIXTURE)['source'],
           'curves': {c['name']: {'bh': c.get('bh'), 'mu_ri': c.get('mu_ri')} for c in open_['cores']},
           'curveDetails': runs['framed']['cores'][framed['cores'][0]['name']]['table'].get('curves'),
           'common': {'positions_m': open_['positions_m'], 'stroke_m': open_['stroke_m'], 'mesh_cell_m': cell_m,
                      'nominalSteadyCurrentA': i_ss, 'drive': open_['drive'], 'plunger': open_['plunger']},
           'saturating': table, 'linear': linear, 'meshCheck': conv,
           'summaries': {label: r['summaryPath'] for label, r in runs.items()},
           'files': [f for r in runs.values() for f in r['files']],
           'labels': ['saturating magnetics: anhysteretic B-H curves (no hysteresis or eddy loss, room temperature)',
                      'electrical steel: pyleecan M400-50A curve (Apache-2.0, origin of points not stated)',
                      'low-carbon steel: Frohlich MODEL curve (J_s of pure iron, mu_ri 1000 ASSUMED): its knee '
                      'shape is assumed, not measured',
                      'provisional comparison fixture (Codex), ideal stop, axisymmetric']}
    path = os.path.join(out_dir, 'saturation-comparison.json')
    with open(path, 'w') as fh:
        json.dump(out, fh, indent=1, default=str)
    out['path'] = path
    return out


def saturation_comparison_analysis(manager, out_dir='', write_fields='1', linear_comparison=''):
    """AnalysisDefinition entry point (msci-solenoid-saturation-compare): the demo actuator open vs framed, both
    cores, with saturating B-H tables, side by side with a linear frame comparison if its JSON path is given."""
    from materialsScience.field_results import results_dir
    return run_saturation_comparison(out_dir or os.path.join(results_dir(), 'actuator-saturation-compare'),
                                     write_fields=str(write_fields) not in ('0', 'false', 'False', ''),
                                     linear_comparison=linear_comparison or None)
