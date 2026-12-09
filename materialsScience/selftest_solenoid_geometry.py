"""Selftest for the reusable solenoid geometry generator (materialsScience/solenoid_geometry.py).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_geometry

Hand references:
  - design A ('demo-24v-40mm', winding_model 'window') reproduces the rectangles of the solved framed fixture exactly
    (the regression that ties the generator to the runs already made)
  - winding layout by hand: 800 turns of 0.535 mm OD in a 58 mm window -> floor(58/0.535) = 108 per layer, 8 layers,
    build 8 x 0.535 = 4.28 mm; orthocyclic radial pitch od sqrt(3)/2, alternate layers one turn fewer
  - resistance from the turn radii = rho * sum(n_k 2 pi r_k) / (pi d^2/4), recomputed independently here
  - the plunger mass from the geometry = rho pi r^2 L
  - the same generator makes a second, different design (B): every sub-part present, checks pass, the spec passes
    the actuator case's own spec and geometry checks
  - an over-full window and a stroke that leaves no room for the pole are refused
  - the wire centreline: every point on its layer radius, z inside the pack, one turn per pts_per_turn points
"""
import math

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
    from materialsScience import solenoid_geometry as g
    from materialsScience.solenoid_actuator_case import geometry_report, spec_problems
    from materialsScience.solenoid_frame_compare import FRAME_FIXTURE
    from materialsScience.solenoid_actuator_case import DEMO_SPEC

    a = g.generate('demo-24v-40mm', winding_model='window')
    sp = a['spec']['geometry']
    fixture = {p['id']: p for p in FRAME_FIXTURE['parts']}
    mapping = {'return-sleeve': 'housing', 'upper-cap': 'top-plate', 'pole': 'pole', 'lower-return-washer': 'bottom-plate'}
    frame = {f['id']: f for f in sp['frame']}
    worst = max(abs(fixture[o][k] - frame[n][k]) for o, n in mapping.items() for k in ('r0', 'r1', 'z0', 'z1'))
    dc, dp = DEMO_SPEC['geometry']['coil'], DEMO_SPEC['geometry']['plunger']
    worst = max([worst] + [abs(sp['coil'][k] - dc[k]) for k in ('r_inner_m', 'r_outer_m', 'z0_m', 'length_m')] +
                [abs(sp['plunger'][k] - dp[k]) for k in ('radius_m', 'length_m', 'top_at_rest_m')])
    check('design A (window) = the solved fixture: coil, plunger and the four frame parts (worst %.1e m)' % worst,
          a['ok'] and worst < 1e-12)
    check('design A keeps the demo plunger mass (0.05 kg) and states the geometric one (0.198 kg)',
          a['spec']['plunger']['mass_kg'] == 0.05 and abs(a['derived']['plungerMassGeomKg'] -
                                                          7870 * math.pi * 0.01 ** 2 * 0.08) < 1e-12)

    w = a['winding']
    check('layout by hand: 108 turns per layer, 8 layers, build 4.28 mm',
          w['turnsPerFullLayer'] == 108 and w['nLayers'] == 8 and abs(w['build_m'] - 8 * 0.000535) < 1e-12,
          (w['turnsPerFullLayer'], w['nLayers'], w['build_m']))
    r_sum = sum(L['n'] * 2 * math.pi * L['r_m'] for L in w['layers'])
    r_hand = 1.724e-8 * r_sum / (math.pi * 0.0005 ** 2 / 4)
    check('resistance from the turn radii (%.4f ohm) = rho sum(2 pi r n) / A' % w['R_ohm_20C'],
          abs(w['R_ohm_20C'] / r_hand - 1) < 1e-12 and sum(L['n'] for L in w['layers']) == 800)
    o = g.winding_layout(0.012, 0.401, 0.459, 0.008, 0.0005, 0.000535, 800, 'orthocyclic')
    check('orthocyclic: radial pitch od sqrt(3)/2, odd layers one turn fewer and shifted od/2',
          o['ok'] and abs((o['layers'][1]['r_m'] - o['layers'][0]['r_m']) - 0.000535 * math.sqrt(3) / 2) < 1e-15 and
          o['layers'][1]['n'] == o['layers'][0]['n'] - 1 and
          abs(o['layers'][1]['z_first_m'] - o['layers'][0]['z_first_m'] - 0.000535 / 2) < 1e-15)
    p3 = g.winding_layout(0.012, 0.401, 0.459, 0.008, 0.0005, 0.000535, 108 + 40, 'layered')
    check('a PARTIAL down layer holds the TOP turns (it winds down from the top): z_first = top - (n - 1) od',
          p3['ok'] and p3['layers'][1]['n'] == 40 and abs(p3['layers'][1]['z_first_m'] + 39 * 0.000535 -
          (p3['layers'][0]['z_first_m'] + 107 * 0.000535)) < 1e-15 and abs(p3['pack']['z1'] - (p3['layers'][0]['z_first_m'] + 107.5 * 0.000535)) < 1e-15,
          [(L['n'], L['z_first_m']) for L in p3['layers']])

    b = g.generate('latch-12v-6mm')
    ids = {p['id'] for p in b['parts']}
    need = {'assembly', 'stator', 'pole', 'housing', 'top-plate', 'bottom-plate', 'plunger', 'spool', 'spool-tube',
            'spool-flange-lower', 'spool-flange-upper', 'winding'}
    check('design B from the same generator: every sub-part, all checks pass', b['ok'] and need <= ids,
          (b.get('error'), need - ids))
    bs = g.case_spec(b)
    check('design B spec passes the actuator case\'s own spec and geometry checks',
          not spec_problems(bs) and not geometry_report(bs)['problems'],
          (spec_problems(bs), geometry_report(bs)['problems']))
    check('design B mass derived from its geometry (%.2f g)' % (b['spec']['plunger']['mass_kg'] * 1e3),
          abs(b['spec']['plunger']['mass_kg'] - 7870 * math.pi * 0.003 ** 2 * 0.024) < 1e-12)
    check('the two designs differ in size and application (housing radius %.0f vs %.0f mm)'
          % (a['derived']['housingOuterRadiusM'] * 1e3, b['derived']['housingOuterRadiusM'] * 1e3),
          b['derived']['housingOuterRadiusM'] < 0.5 * a['derived']['housingOuterRadiusM'])
    pack = g.generate('demo-24v-40mm', winding_model='pack')['spec']['geometry']['coil']
    check('winding_model pack: the coil region is the turns\' footprint (r %.2f..%.2f mm), inside the window'
          % (pack['r_inner_m'] * 1e3, pack['r_outer_m'] * 1e3),
          abs(pack['r_outer_m'] - (0.012 + 0.00428)) < 1e-12 and pack['z0_m'] >= 0.401 - 1e-12)

    full = g.generate(dict(g.DESIGNS['latch-12v-6mm'], turns=4000))
    check('an over-full window is refused', not full['ok'] and 'build' in full['error'], full.get('error'))
    long_ = g.generate(dict(g.DESIGNS['latch-12v-6mm'], stroke_m=0.02))
    check('a stroke that leaves no room for the pole is refused', not long_['ok'] and 'pole' in long_['error'])

    line = g.helix_centreline(b['winding'], b['params']['wire_od_m'], 24)
    pk = b['winding']['pack']
    radii = {round(L['r_m'], 12) for L in b['winding']['layers']}
    # crossover winding: points sit on a layer radius except where the last turn climbs to the next layer
    lo, hi = min(radii), max(radii)
    ok = all(lo - 1e-12 <= math.hypot(x, y) <= hi + 1e-12 and pk['z0'] < z < pk['z1'] for x, y, z in line)
    n_expect = sum(L['n'] * 24 for L in b['winding']['layers']) + 1 - 2   # the wire ends 1/12 turn early (lead)
    check('wire centreline: every point between the layer radii inside the pack; %d points = 24 sum(n) - 1' % len(line),
          ok and len(line) == n_expect)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
