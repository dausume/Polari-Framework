"""
Selftest for swa (materialsScience.solenoid_clamshell + solenoid_winding_assembly): the solenoid spool's winding
assembly with a deformable wire, its step tree rows and its replay through the real SimSpace compilers.
Run: PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_winding_assembly
"""
import copy
import json
import math
import sys
from types import SimpleNamespace

RESULTS = []


def check(name, ok):
    RESULTS.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name)


def _manager():
    return SimpleNamespace(objectTables={}, objectTypingDict={}, db=SimpleNamespace(saveInstanceInDB=lambda row: None))


def _design():
    from materialsScience import solenoid_viability as v, magnet_wire as mw
    d, _ = v.design_from_point(dict(plunger_r_mm=3.0, stroke_mm=6.0, coil_len_over_stroke=3.0,
                                    window_depth_over_r=1.5, wire_d_mm=0.25, fill=0.9, V=12.0, duty=0.2,
                                    force_req_N=0.2))
    outer = [{'wire_d_m': x, 'wire_od_m': mw.grade_od_m(x)[0], 'window_depth_m': 3e-3, 'fill': 0.9}
             for x in (0.4e-3, 0.5e-3)]
    return d, outer


def test_tools():
    from materialsScience import solenoid_winding_assembly as W
    r = 0.004
    poly = [(r * math.cos(2 * math.pi * i / 24), r * math.sin(2 * math.pi * i / 24), 0.0) for i in range(49)]
    check('discrete bend radius of a 24-gon on r = 4 mm is r (%.5f mm)' % (W.min_bend_radius(poly) * 1e3),
          abs(W.min_bend_radius(poly) - r) / r < 0.01)
    tiny = [(0, 0, 0), (1e-3, 0, 0), (1e-3 + 1e-12, 1e-15, 0), (2e-3, 1e-9, 0)]
    check('a tiny segment with a tiny turn is not a kink (%.3g m)' % W.min_bend_radius(tiny),
          W.min_bend_radius(tiny) > 1e-3)
    pts, rmin = W.fillet([(0, 0, 0), (0.01, 0, 0), (0.01, 0.01, 0)], 0.002)
    rb = W.min_bend_radius(pts)
    check('fillet: a 90 deg corner becomes an arc of the asked radius (used %.4f, measured %.4f mm)' % (
        rmin * 1e3, rb * 1e3), abs(rmin - 0.002) < 1e-12 and abs(rb - 0.002) / 0.002 < 0.02)
    pts, rmin = W.fillet([(0, 0, 0), (0.001, 0, 0), (0.001, 0.01, 0)], 0.002)
    check('fillet: a short leg limits the radius to half of it (%.4f mm)' % (rmin * 1e3), abs(rmin - 0.0005) < 1e-12)
    check('collinear points are dropped', len(W.collinear_free([(0, 0, 0), (1, 0, 0), (2, 0, 0), (2, 1, 0)])) == 3)
    pre = W.prefix([(0, 0, 0), (1, 0, 0), (1, 1, 0)], 1.5)
    check('prefix: the first 1.5 of a 2-long path ends at (1, 0.5)', math.dist(pre[-1], (1, 0.5, 0)) < 1e-12)


def test_plan():
    from composition.objects.routing._shared import OPERATION_KINDS
    from materialsScience import solenoid_winding_assembly as W
    d, outer = _design()
    pl = W.plan(d, outer, gap_fill='epoxy-832c', liquid='epoxy-832c', name='selftest3')
    fails = [c['check'] for c in pl['checks'] + [c for s in pl['steps'] for c in s['checks']] if c['ok'] is False]
    check('3-spool design: the whole winding assembly proves out (%d steps, %d frames): %s' % (
        len(pl['steps']), len(pl['frames']), fails[:2]), pl['ok'] and not fails)
    u = pl['units']
    chain = ['fully-wound-spool', 'layer-3', 'layer-2', 'layer-1']
    check('tree (shelf structure): Fully Wound Spool Assembly <- layer 3 <- layer 2 <- layer 1, each a unit with '
          'base / children / hash / instances / proof_owner',
          all(b in u[a]['children'] and u[b]['parent'] == a for a, b in zip(chain, chain[1:]))
          and all(set(v) >= {'id', 'kind', 'parent', 'bodies', 'base', 'children', 'hash', 'instances', 'proof_owner'}
                  for v in u.values()))
    pre = u['layer-1/shell-2-in-jig']
    check('shell 2 halves are a preload unit in their clamp jig (base = the jig), placed into layer 1 as a unit',
          pre['kind'] == 'preload' and pre['base'] == 'clamp-jig-2' and pre['parent'] == 'layer-1'
          and any(s['kind'] == 'place-unit' and s['moved_unit'] == 'layer-1/shell-2-in-jig' for s in pl['steps']))
    seq = [s['kind'] for s in pl['steps'] if s['unit'] == 'layer-1']
    want = ['base', 'cut-wire', 'anchor', 'wind-a', 'wind-b', 'jig-fit', 'leads-out', 'place-unit', 'thread',
            'pull-taut', 'apply-liquid', 'jig-remove', 'close-snap', 'cure', 'jig-remove']
    check('layer 1 steps: wind from both ends, holders hold the turn, through the holes of the halves held open in '
          'the jig, taut, liquid, holders out, snap the halves into each other, cure, jig off: %s' % seq, seq == want)
    check('the preload unit: jig base, then both halves loaded',
          [s['kind'] for s in pl['steps'] if s['unit'] == 'layer-1/shell-2-in-jig'] == ['base', 'place', 'place'])
    check('layer 3 (outermost) is wound and its leads formed, no shell outside it',
          [s['kind'] for s in pl['steps'] if s['unit'] == 'layer-3'] ==
          ['base-unit', 'cut-wire', 'anchor', 'wind-a', 'wind-b', 'leads-out'])
    jg = [c for s in pl['steps'] if s['kind'] in ('jig-fit', 'jig-remove', 'base') for c in s['checks']]
    check('jig checks (relief window, printable holder tooth, holder bend >= min, axial withdrawal): %d, all pass'
          % len(jg), len(jg) >= 8 and all(c['ok'] for c in jg))
    check('every operation kind is a RoutingOperation kind (%s)' % sorted({s['op_kind'] for s in pl['steps']}),
          all(s['op_kind'] in OPERATION_KINDS for s in pl['steps']))
    # the wire really deforms: its centreline differs from frame to frame, while its length is conserved
    lens = [c for f in pl['frames'] for c in f['checks'] if 'length conserved' in c['check']]
    check('wire length conserved in every frame (%d states)' % len(lens), lens and all(c['ok'] for c in lens))
    w1 = [json.dumps(f['wires'].get(1), default=str) for f in pl['frames'] if 1 in f['wires']]
    check('wire 1 changes shape over the assembly (%d distinct states of %d)' % (len(set(w1)), len(w1)),
          len(set(w1)) >= 10)
    taut = [f for f in pl['frames'] if f['stepKind'] == 'pull-taut']
    slack = [f for f in pl['frames'] if f['stepKind'] == 'thread']
    sag_len = max(len(f['leads']['1A']) for f in slack)
    check('leads bow before they are pulled taut, and are straight after (%d -> %d points)' % (
        sag_len, len(taut[0]['leads']['1A'])), sag_len > len(taut[0]['leads']['1A']))
    arrive = [f for f in pl['frames'] if f['stepKind'] == 'place-unit']
    axial = all(abs(l[-1][2] - l[-2][2]) > 0.9 * math.dist(l[-1], l[-2]) for f in arrive for l in f['leads'].values())
    check('when a shell arrives in its jig every lead stands parked axially, out of its way (%d frames, %d leads)' % (
        len(arrive), sum(len(f['leads']) for f in arrive)), arrive and axial)
    ser = next(c for s in pl['steps'] if s['kind'] == 'terminate' for c in s['checks'] if 'series' in c['check'])
    check('series joins add: ' + ser['check'], ser['ok'])
    wt = [c for s in pl['steps'] if s['kind'] == 'close-snap' for c in s['checks'] if 'working time' in c['check']]
    check('the shell closes within the cited 832C working time (195 min): %d close steps' % len(wt),
          wt and all(c['ok'] is True and '195 min' in c['check'] for c in wt))
    from materialsScience import solenoid_winding_assembly as W2
    check('a liquid with no material row stays a named GAP (sol-gel)', W2._working_time('sol-gel')['ok'] is None)
    cure = [c for s in pl['steps'] if s['kind'] == 'cure' for c in s['checks'] if 'cure time held' in c['check']]
    check('cure time is the cited 832C value (24 h)', cure and all(c['cure_s'] == 86400 for c in cure))
    snaps = [c for c in pl['checks'] if 'snap arm' in c['check']]
    check('snap arms checked against the cited PLA allowable (%d)' % len(snaps),
          snaps and all(c['ok'] is True and 'Prusament' in c['check'] for c in snaps))
    return pl


def test_mechanics(pl):
    from materialsScience import wire_mechanics as M
    from materialsScience import solenoid_winding_assembly as W
    d = 0.25e-3
    ky = 2 * M.YIELD_RANGE_PA[1] / (M.E_CU_PA * d)
    check('springback: below first yield a bend recovers fully (%.3f of %.3f 1/m)' % (
        M.springback(0.5 * ky, d), 0.5 * ky), abs(M.springback(0.5 * ky, d) - 0.5 * ky) < 1e-3 * ky)
    mp = 32 * M.YIELD_RANGE_PA[1] / (3 * math.pi * M.E_CU_PA * d)        # fully plastic M_p / (E I), round section
    check('springback: far past yield it tends to M_p / EI = %.3f 1/m (%.3f at R = d)' % (
        mp, M.springback(1 / d, d)), abs(M.springback(1 / d, d) - mp) < 0.01 * mp)
    Rf, _rng = M.overbend_radius(1e-3, d)
    k = 1 / Rf
    check('overbend: formed at %.4f mm, the mid-yield springback relaxes it to the 1.000 mm target' % (Rf * 1e3),
          abs(1 / (k - M.springback(k, d, M.E_CU_PA, sum(M.YIELD_RANGE_PA) / 2)) - 1e-3) < 1e-9)
    check('capstan: a quarter wrap at mu 0.14 multiplies the pull by e^(0.14 pi/2)',
          abs(M.capstan(1.0, math.pi / 2) - math.exp(0.14 * math.pi / 2)) < 1e-12)
    check('max winding tension is cited for 0.25 / 0.40 / 0.50 mm (366 / 854 / 1287 cN) and refused off-table',
          [M.max_winding_tension_n(x) for x in (0.25e-3, 0.4e-3, 0.5e-3)] == [3.66, 8.54, 12.87]
          and M.max_winding_tension_n(0.33e-3) is None)
    check('mandrel 1 x d gives a centreline bend radius of d', abs(M.min_bend_radius_m(d) - d) < 1e-15)
    st = M.wind_stack([{'name': 'core', 'k': 1e15, 'layer_from': 1}], [{'layer': 1, 'r': 0.005, 'N0': 100.0, 'k': 1e9}])
    check('wind_stack: on a rigid core the ring keeps its tension and the core carries it (%.3f / %.3f N/m)' % (
        st['rings'][0], st['members']['core']), abs(st['rings'][0] - 100) < 1e-3 and abs(st['members']['core'] - 100) < 1e-3)
    rows = [{'layer': 1, 'r': 0.004 + i * 3e-4, 'N0': 1e4, 'k': 4e9} for i in range(12)]
    st = M.wind_stack([{'name': 'tube', 'k': 5e8, 'layer_from': 1}], rows)
    check('wind_stack: equilibrium (core compression = sum of ring tensions %.1f / %.1f N/m), inner rows relax first '
          '(%d slack)' % (st['members']['tube'], sum(st['rings']), len(st['slack'])),
          abs(st['members']['tube'] - sum(st['rings'])) < 1e-6 * st['members']['tube'] and
          st['rings'] == sorted(st['rings']) and 0 < len(st['slack']) < 12)
    e, used = M.pla_creep_strain_3h(13e6, 25)
    check('PLA creep is bracketed up to the next tested stress (13 MPa -> 20 MPa: %.2f %%), rupture at 60 C, refused '
          'above 20 MPa' % (e * 100), used == (25, 20) and abs(e - 0.0112) < 1e-9 and
          M.pla_creep_strain_3h(5e6, 50)[0] == 'rupture' and M.pla_creep_strain_3h(25e6)[0] is None)
    tc = [c for c in pl['mechanics']['checks'] if c.get('member') == 'spool tube' and 'creep' in c]
    check('a printed PLA tube under winding pressure is a creep GAP, never a pass (Dustin: creep within days = '
          'failure): ' + (tc[0]['check'][:80] if tc else 'missing'), tc and tc[0]['ok'] is None and
          tc[0]['creep']['strain']['1 day'] > 0)
    mech = pl['mechanics']
    T = mech['tension_N']
    check('each layer\'s winding tension is set by its lowest limit (%s), the strict no-relaxation bound (%.1f %%) '
          'reported below it' % (mech['limited_by'], mech['fraction_strict'] * 100),
          all(0 < mech['fraction_by_layer'][k] <= W.WIND_FRAC_MAX for k in T) and
          mech['fraction_strict'] < min(mech['fraction_by_layer'].values()))
    check('every mechanics check passes (%d plan + %d per layer)' % (
        len(mech['checks']), sum(len(v['checks']) for v in mech['layers'].values())),
        all(c['ok'] is not False for c in mech['checks']) and
        all(c['ok'] for v in mech['layers'].values() for c in v['checks']))
    check('the wire stays elastic at the winding tension (cut length holds)',
          all(v['sigma_pa'] <= M.YIELD_RANGE_PA[0] * (1 + 1e-9) for v in mech['layers'].values()))
    check('released ends would spring the outer turns out further than the gap under the next shell (so they are '
          'held): %s' % ['%.2f/%.2f mm' % (v['springout_m'] * 1e3, v['gap_m'] * 1e3) for v in mech['layers'].values()
                         if v['gap_m'] is not None],
          all(v['springout_m'] > v['gap_m'] for v in mech['layers'].values() if v['gap_m'] is not None))
    hs = pl['jig']['holders']
    check('holder noses are overbent for springback (formed < target, released within the hole limit)',
          all(h['bend_r_m'] < h['target_r_m'] and h['free_r_m'][1] <= h['target_r_m'] / 0.98 for h in hs.values()))
    kinds = {s['kind'] for s in pl['steps'] if any('cN' in c['check'] or 'MPa' in c['check'] for c in s['checks'])}
    check('mechanics checks sit on the cut-wire, wind and pull-taut steps (%s)' % sorted(kinds),
          {'cut-wire', 'wind-a', 'pull-taut'} <= kinds)


def test_liner():
    from materialsScience import solenoid_bore_liner as BL, solenoid_winding_assembly as W
    d0, outer = _design()
    d1, c = BL.apply(d0, 'brass-7x0.45')
    check('brass 7 x 0.45 liner: 6.10 mm bore, plunger clearance from the stock tube (%s)' % c[0]['check'][-40:],
          d1 and abs(d1['bore_liner']['id_m'] - 6.1e-3) < 1e-12 and c[0]['ok'])
    check('a plunger that does not fit the stock liner is refused', BL.apply(dict(d0, plunger_r_m=3.04e-3),
                                                                             'brass-7x0.45')[0] is None)
    check('liner eddy time constant (mu0 sigma t r / 2) is tens of microseconds (%.1f us)' % (
        BL.eddy_tau_s(BL.liner('brass-7x0.45')) * 1e6), BL.eddy_tau_s(BL.liner('brass-7x0.45')) < 1e-4)
    pl = W.plan(d1, outer, gap_fill='epoxy-832c', liquid='epoxy-832c', name='liner')
    mc = pl['mechanics']['checks']
    tube = [c for c in mc if c['check'].startswith('spool tube:') and 'creep' in c]
    sh = [c for c in mc if c['check'].startswith('shell') and 'creep' in c]
    check('with the liner the whole assembly still proves out (%d steps): %s' % (len(pl['steps']), pl['error'][:120]),
          pl['ok'])
    check('the brass liner carries the tube load without creep; the PLA shells\' creep is reported (GAP until '
          'the threshold is set): %s' % [c['check'][:60] for c in sh],
          tube and tube[0]['ok'] is True and tube[0]['creep'] == 'none' and all(c['ok'] is None for c in sh))
    return pl


def test_failures(pl):
    """The checks catch what they claim to."""
    from materialsScience import solenoid_winding_assembly as W
    from materialsScience.solenoid_clamshell import _turning
    b = pl['build']
    L = b['layers'][0]
    final = {j: (0.0, 0.0) for j in range(2, len(b['layers']) + 1)}
    lead, _r, _t = W._lead(b, L, 'A', final, pl['wires'][1]['leadA_m'])
    sol = W._Solids(b)
    state = {j: {'A': (0.0, 0.0), 'B': (0.0, 0.0)} for j in final}
    ok_now = sol.violations(W.resample(lead, 1e-4)[2:], 1, L['wire_od_m'], state, [1, 2, 3])
    b2 = copy.copy(b)
    b2['holes'] = []
    b2['slots'] = b['slots']
    bad = W._Solids(b2).violations(W.resample(lead, 1e-4)[2:], 1, L['wire_od_m'], state, [1, 2, 3])
    check('without its holes the same lead is caught passing the shells (%d points; with holes %d)' % (
        len(bad), len(ok_now)), bad and not ok_now)
    b3 = copy.copy(b)
    b3['slots'] = [dict(s, width_m=L['wire_od_m'] * 0.5, leadin_m=0.0) for s in b['slots']]
    bad = W._Solids(b3).violations(W.resample(lead, 1e-4)[2:], 1, L['wire_od_m'], state, [1, 2, 3])
    check('a slot narrower than the wire is caught (%d points)' % len(bad), bad)
    short, _r, tail = W._lead(b, L, 'A', final, pl['wires'][1]['leadA_m'] - 0.05)
    check('a wire cut 50 mm short leaves a negative free tail (%.1f mm)' % (tail * 1e3), tail < 0)
    same = list(reversed(L['halfA']['path_m'])) + [(x, -y, z) for x, y, z in L['halfB']['path_m']][1:]
    _tot, pos, neg = _turning(same)
    check('winding half B in the SAME sense as A would cancel: caught (%d steps against)' % min(pos, neg),
          min(pos, neg) > 0)
    sharp = [(0, 0, 0), (0.01, 0, 0), (0.01, 0.01, 0)]
    check('a kinked wire (an unrounded 90 deg corner) fails the bend radius (%.4f mm < d %.2f mm)' % (
        W.bend_radius(sharp, L['wire_d_m']) * 1e3, L['wire_d_m'] * 1e3),
        W.bend_radius(sharp, L['wire_d_m']) < L['wire_d_m'])
    arc = W.fillet(sharp, 0.002)[0]
    check('the same corner formed round (R 2 mm) passes (%.3f mm)' % (W.bend_radius(arc, L['wire_d_m']) * 1e3),
          W.bend_radius(arc, L['wire_d_m']) > 1.5e-3)


def test_rows(pl):
    from materialsScience import solenoid_winding_assembly as W
    from simSpace.compilers.compile_2d import compile_2d
    from simSpace.compilers.compile_3d import compile_3d
    m = _manager()
    out = W.write_rows(m, pl)
    T = m.objectTables
    check('rows: %d RoutingDefinition (one per unit), %d RoutingOperation + MechAssemblyOperation (one per step)' % (
        len(T['RoutingDefinition']), len(T['RoutingOperation'])),
        len(T['RoutingDefinition']) == len(pl['units']) and len(T['RoutingOperation']) == len(pl['steps'])
        == len(T['MechAssemblyOperation']))
    root = next(r for r in T['RoutingDefinition'].values() if '/fully-wound-spool@' in r.name)
    kids = json.loads(root.notes)['children']
    check('the root routing names layer 3 as its child (%s)' % kids, len(kids) == 1 and '/layer-3@' in kids[0])
    frames = [r for r in T['SolenoidAssemblyFrame'].values() if r.simulation_run_ref == out['run']]
    size = sum(len(r.display_json) for r in frames)
    check('replay rows: %d (change-only groups), %.2f MB of payload' % (len(frames), size / 1e6),
          len(frames) < 8 * len(pl['frames']) and size < 8e6)
    rig = [r for r in frames if r.group == 'rigid-3d']
    check('one rigid row per frame (%d) carrying the caption and checks' % len(rig),
          len(rig) == len(pl['frames']) and all(r.caption and r.checks_ok for r in rig))
    sp = {r.name: r for r in T['SimSpaceDefinition'].values()}
    s2 = sp['%s--%s' % (W.SPACE_2D, out['run'])]
    s3 = sp['%s--%s' % (W.SPACE_3D, out['run'])]
    o2 = compile_2d(m, s2, [], [], run_filter=out['run'])[0]
    o3 = compile_3d(m, s3, [], [], run_filter=out['run'])[0]
    by_b = {}
    for o in o2 + o3:
        by_b.setdefault(o['userData'].get('bindingName'), []).append(o)
    rows_of = {}
    for r in frames:
        rows_of[r.group] = rows_of.get(r.group, 0) + 1
    # each binding draws exactly its own group's rows (display.whenField): binding ...-<group> <-> rows of <group>
    ok_bind = all(len(os_) == rows_of.get(bn[len('SolenoidAssemblyFrame-'):], -1) for bn, os_ in by_b.items())
    groups_ok = all(o['shapeRef'] in ('display:section-polygon', 'display:wire-tube', 'display:assembly-sectors')
                    for o in o2 + o3)
    check('compiled: 2-D %d / 3-D %d objects over %d bindings, every one a group shape' % (
        len(o2), len(o3), len(by_b)), o2 and o3 and groups_ok and ok_bind)
    cu = [o for o in o2 if 'copper-1' in o['userData'].get('bindingName', '')]
    check('2-D copper of layer 1 grows as it is wound (%d rows, %d -> %d circles)' % (
        len(cu), len(cu[0]['userData']['sectionPolygons']), len(cu[-1]['userData']['sectionPolygons'])),
        len(cu) >= 8 and len(cu[-1]['userData']['sectionPolygons']) == pl['build']['layers'][0]['turns'])
    tubes = [o for o in o3 if o['shapeRef'] == 'display:wire-tube']
    check('3-D wires are tubes with an OD and polylines (%d rows)' % len(tubes),
          tubes and all(o['userData']['wireTube']['od_m'] > 0 and o['userData']['wireTube']['polylines_m']
                        for o in tubes))
    check('every compiled object carries a time (the scrubber)', all(o.get('temporalValue') is not None
                                                                     for o in o2 + o3))
    page = T['MultiScaleSimulationDefinition'][out['page']]
    check('page %s pins both scenes to the run' % out['page'],
          [p['simSpaceRef'] for p in json.loads(page.panels_json)] == [s3.name, s2.name])


def main():
    test_tools()
    pl = test_plan()
    test_mechanics(pl)
    test_liner()
    test_failures(pl)
    test_rows(pl)
    n = sum(ok for _, ok in RESULTS)
    print('%d/%d passed' % (n, len(RESULTS)))
    return 0 if n == len(RESULTS) else 1


if __name__ == '__main__':
    sys.exit(main())
