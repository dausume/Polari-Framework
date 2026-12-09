"""Selftest for simulations/design_space.py on an analytic problem whose boundaries are known exactly.

  PYTHONPATH=.:modules python3 -m simulations.selftest_design_space

Problem: x, y in [0, 1]; size = x.
  heat   margin = 0.8 - x - 0.3 y      (worse as x or y rise)
  force  margin = y - 0.2              (worse as y falls)
Success: y > 0.2 and x < 0.8 - 0.3 y. Largest viable x -> 0.8 - 0.3 * 0.2 = 0.74 (at y -> 0.2).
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


def ev(p):
    x, y = p['x'], p['y']
    modes = {'heat': {'margin': 0.8 - x - 0.3 * y, 'unit': '-'}, 'force': {'margin': y - 0.2, 'unit': '-'}}
    for m in modes.values():
        m['ok'] = m['margin'] > 0
    return {'ok': all(m['ok'] for m in modes.values()), 'modes': modes, 'size': {'x': x}}


def main():
    from simulations.design_space import Explorer
    axes = [{'name': 'x', 'kind': 'continuous', 'range': [0.0, 1.0]},
            {'name': 'y', 'kind': 'continuous', 'range': [0.0, 1.0]}]
    hints = {'heat': {'x': +1, 'y': +1}, 'force': {'y': -1}}
    E = Explorer(axes, ev, hints=hints, size_key=lambda p: p['point']['x'], seed=1, tol=1e-3)
    E.seed(24)
    check('seed: 24 Latin-hypercube points, some pass and some fail',
          len(E.points) == 24 and 0 < sum(p['ok'] for p in E.points) < 24)

    # elimination: a heat failure implies failure up and right of it (both axes hinted for heat)
    E.evaluate({'x': 0.9, 'y': 0.5}, 'manual')
    hit = E.eliminated_by({'x': 0.95, 'y': 0.6})
    check('a heat failure at (0.9, 0.5) eliminates (0.95, 0.6) with reason heat', hit is not None and hit[0] == 'heat')
    check('... but not (0.5, 0.6) (better along x)', E.eliminated_by({'x': 0.5, 'y': 0.6}) is None or
          E.eliminated_by({'x': 0.5, 'y': 0.6})[0] != 'heat' or ev({'x': 0.5, 'y': 0.6})['ok'] is False)
    elim_wrong = [c for c in ({'x': u / 20, 'y': v / 20} for u in range(21) for v in range(21))
                  if E.eliminated_by(c) and ev(c)['ok']]
    check('no viable grid point is ever eliminated (elimination only follows declared + checked hints)',
          not elim_wrong, elim_wrong[:3])

    # creep from the start (0.3, 0.5): x up -> heat at 0.8 - 0.15 = 0.65; y down -> force at 0.2
    s = E.evaluate({'x': 0.3, 'y': 0.5}, 'manual')
    bx = E.creep(s, 'x', +1)
    check('creep x up from (0.3, 0.5): boundary 0.65 within tol, reason heat',
          bx['reason'] == 'heat' and abs(bx['boundary'] - 0.65) <= 1e-3, bx)
    by = E.creep(s, 'y', -1)
    check('creep y down: boundary 0.2 within tol, reason force', by['reason'] == 'force' and
          abs(by['boundary'] - 0.2) <= 1e-3, by)
    byu = E.creep(s, 'y', +1)
    check('creep y up: heat boundary at y = (0.8 - 0.3) / 0.3 > 1 -> range end', byu['reason'] == 'range end', byu)
    sens = E.sensitivities()
    check('measured sensitivity: heat margin falls with x (-1 per range) and force rises with y (+1 per range)',
          abs(sens['heat']['x']['median_per_range'] + 1) < 1e-9 and abs(sens['force']['y']['median_per_range'] - 1)
          < 1e-9 and sens['heat']['x']['toGainMargin'] == 'lower x')

    # a WRONG hint is dropped by the data
    E2 = Explorer(axes, ev, hints={'heat': {'x': +1, 'y': -1}}, seed=2, tol=1e-3)
    s2 = E2.evaluate({'x': 0.3, 'y': 0.5}, 'manual')
    E2.creep(s2, 'y', +1)
    E2.check_hints()
    check('declared "heat worse as y FALLS" is contradicted by creep pairs and dropped',
          'y' not in E2.hints['heat'] and E2.dropped_hints and E2.dropped_hints[0]['axis'] == 'y')

    # full loop: seed, explore, creep from the largest -> largest viable close to 0.74 and boundaries with reasons
    E3 = Explorer(axes, ev, hints=hints, size_key=lambda p: p['point']['x'], seed=3, tol=1e-3)
    E3.seed(30)
    E3.explore(15)
    bnds = E3.creep_all(growth={'x': +1, 'y': -1})
    ex = E3.expand('x', +1)
    bnds.append({'axis': 'x', 'direction': 1, 'boundary': ex['reached'], 'reason': ex['limitedBy']})
    check('expand x: traded y DOWN to gain heat margin, that trade blocked by force; growth limited by heat',
          ex['limitedBy'] == 'heat' and any(tr['axis'] == 'y' and tr['direction'] == -1 and tr['forMode'] == 'heat'
                                            and tr['blockedBy'] == 'force' for tr in ex['trades']), ex['trades'])
    rep = E3.report(bnds)
    lx = rep['largestViable']['point']['x']
    check('loop: largest viable x %.4f approaches the true 0.74 from below (within 0.02)' % lx, 0.72 <= lx < 0.74)
    check('report: failures grouped by reason (heat and force both present), every boundary has a reason',
          {'heat', 'force'} <= set(rep['failuresByReason']) and all(b['reason'] for b in rep['boundaries']))
    check('report: every point carries its origin (seed / explore / creep / bisect)',
          set(rep['byOrigin']) <= {'seed', 'explore', 'creep', 'bisect', 'probe', 'manual'} and rep['byOrigin'].get('bisect', 0) > 0)
    check('success box lies inside the true region (max x < 0.8, min y > 0.2)',
          rep['successBox']['x'][1] < 0.8 and rep['successBox']['y'][0] > 0.2)
    # limit-state surfaces: heat boundary x + 0.3 y = 0.8, normal toward safety (-1, -0.3)/|.|; force y = 0.2
    ls = E3.map_limit_states(n_pairs=6)
    hp = ls['heat']['boundaryPoints']
    worst = max(abs(0.8 - q['point']['x'] - 0.3 * q['point']['y']) for q in hp) if hp else 1
    check('heat limit-state points lie on x + 0.3 y = 0.8 (worst %.1e)' % worst, hp and worst < 1e-6)
    nx = -1 / math.hypot(1, 0.3)
    okn = all(abs(q['normal']['x'] - nx) < 1e-6 and abs(q['normal']['y'] - 0.3 * nx) < 1e-6 for q in hp)
    check('heat normals = (-1, -0.3)/|.| toward safety; importance x > y, safe direction lower x', okn and
          ls['heat']['importance'][0]['axis'] == 'x' and ls['heat']['importance'][0]['safeDirection'] == 'lower')
    fp = ls['force']['boundaryPoints']
    check('force limit-state points at y = 0.2, normal +y', fp and all(abs(q['point']['y'] - 0.2) < 1e-6 and
                                                                     abs(q['normal']['y'] - 1) < 1e-6 for q in fp))
    sur = ls['heat']['surrogate']
    pf_in = ls['heat']['_predict']({'x': 0.2, 'y': 0.5})[2]
    pf_out = ls['heat']['_predict']({'x': 0.95, 'y': 0.5})[2]
    check('heat surrogate for a linear margin: exact (R2 %.6f, %s / %s) -> P(fail) 0 inside, 1 outside'
          % (sur['r2'], sur['basis'], sur['target']), sur['r2'] > 1 - 1e-9 and pf_in < 1e-6 and pf_out > 1 - 1e-6)
    fr = ls['heat']['spaceFractions']
    check('likely-fail fraction of the box for heat = area x + 0.3 y > 0.8 = 0.335 (MC 4000: %.3f)' % fr['likelyFail'],
          abs(fr['likelyFail'] - (0.2 * 1 + 0.3 / 2 - 0)) < 0.03 if False else abs(fr['likelyFail'] - 0.335) < 0.03)

    # masking: a mode only evaluated where another passes; its boundary hidden behind the gate is reported masked
    def ev2(p):
        x, y = p['x'], p['y']
        modes = {'gate': {'margin': 0.5 - y}}
        modes['gate']['ok'] = modes['gate']['margin'] > 0
        if modes['gate']['ok']:
            modes['heat'] = {'margin': 0.8 - x - 0.3 * y}
            modes['heat']['ok'] = modes['heat']['margin'] > 0
        return {'ok': all(m['ok'] for m in modes.values()), 'modes': modes}
    E4 = Explorer(axes, ev2, seed=4, tol=1e-3)
    E4.evaluate({'x': 0.1, 'y': 0.1}, 'manual')
    E4.evaluate({'x': 0.95, 'y': 0.3}, 'manual')
    E4.evaluate({'x': 0.9, 'y': 0.45}, 'manual')
    m4 = E4.limit_state_points('heat', normals=False)
    check('limit state behind no gate is found; points only where heat was evaluated', m4['points'] and
          all(q['point']['y'] < 0.5 for q in m4['points']))
    # switch effects: a discrete 'pot' axis adds exactly +0.15 to the heat margin when potted
    def ev3(p):
        g = 0.8 - p['x'] - 0.3 * p['y'] + (0.15 if p['pot'] == 'epoxy' else 0.0)
        return {'ok': g > 0, 'modes': {'heat': {'margin': g, 'ok': g > 0}}}
    ax3 = axes + [{'name': 'pot', 'kind': 'discrete', 'values': ['air', 'epoxy']}]
    E5 = Explorer(ax3, ev3, seed=5, tol=1e-3)
    E5.seed(30)
    l5 = E5.map_limit_states(n_pairs=6)
    sw = l5['heat']['switchEffects']['pot']
    check('switch effect measured at the boundary: air -> epoxy +0.15, epoxy -> air -0.15 on the heat margin',
          abs(sw["'epoxy'"]['meanDg'] - 0.15) < 1e-9 if "'epoxy'" in sw else False, sw)
    check('...and potting rescues every air boundary point it was tried on (passes all after)',
          sw["'epoxy'"]['passesAllAfter'] == sw["'epoxy'"]['n'] if "'epoxy'" in sw else False)

    # surrogate basis by cross-validation: a margin linear in LOG coordinates (a power law) picks 'log' and fits exactly
    def ev4(p):
        g = 1.0 - math.log(p['a']) - 0.5 * math.log(p['b'])
        return {'ok': g > 0, 'modes': {'pow': {'margin': g, 'ok': g > 0}}}
    ax4 = [{'name': 'a', 'kind': 'continuous', 'range': [1.0, 10.0]}, {'name': 'b', 'kind': 'continuous', 'range': [1.0, 10.0]}]
    E6 = Explorer(ax4, ev4, seed=6)
    E6.seed(40)
    s6 = E6.margin_surrogate('pow')
    check('power-law margin: cross-validation picks the log basis with the identity target (exact: R2 = 1, no '
          'held-out misclassification)', s6['basis'] == 'log' and s6['target'] == 'identity' and s6['r2'] > 1 - 1e-9
          and s6['cvChosen']['misclassified'] == 0, (s6['basis'], s6['target'], s6['cvChosen']))

    # LimitStateSurface rows: one per mode; P(fail) recomputed from the row alone
    from types import SimpleNamespace
    from simulations.design_space_rows import write_limit_state_surfaces, p_fail
    mgr = SimpleNamespace(objectTables={})
    names = write_limit_state_surfaces(mgr, 'analytic', E3, ls, 'selftest:ev')
    rows = mgr.objectTables['LimitStateSurface']
    check('one LimitStateSurface row per mode (heat, force), status located', sorted(names) ==
          ['analytic/force', 'analytic/heat'] and all(r.status == 'located' for r in rows.values()))
    hr = rows['analytic/heat']
    check('P(fail) from the stored row alone = the explorer surrogate (inside 0, outside 1)',
          p_fail(hr, {'x': 0.2, 'y': 0.5}) < 1e-6 and p_fail(hr, {'x': 0.95, 'y': 0.5}) > 1 - 1e-6 and
          abs(p_fail(hr, {'x': 0.7, 'y': 0.4}) - ls['heat']['_predict']({'x': 0.7, 'y': 0.4})[2]) < 1e-9)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
