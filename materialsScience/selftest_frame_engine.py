"""
@module materialsScience.selftest_frame_engine

cft-8: the 3-D frame solver (engines/frame_engine). Its proofs (AWC Design Aid No. 6 Figures 1, 15, 23, 29 and
three statics facts), its two refusals, and, where Pynite (PyNiteFEA, MIT) is installed, agreement with Pynite on
3-D frames that both can express (beams and supports aligned with the global axes; doubly symmetric sections so the
two programs' local-axis conventions cannot differ). Pynite is not in every image: without it those checks are
reported as not run, never as passed.

  PYTHONPATH=.:modules python3 materialsScience/selftest_frame_engine.py
"""
import sys

import numpy as np

from materialsScience.engines import frame_engine as fe

_results = []
_skipped = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


F = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
pr = fe.proofs()
for p in pr['proofs']:
    check('proof %s %s at %s: printed %s, engine %s (%s)' % (p['proof'], p.get('quantity'), p.get('at', '-'),
                                                             p.get('printed'), p.get('engine'), p.get('quote', '')[:60]),
          p['ok'])
check('21 proofs, all pass', len(pr['proofs']) == 21 and pr['ok'])

nodes = {'c': [300, 150, 0], 'p1': [0, 0, 0], 'p2': [600, 0, 0], 'p3': [0, 300, 0], 'p4': [600, 300, 0]}
r = fe.solve(nodes, [], links=[dict(name='l' + k, master='c', slave=k) for k in ('p1', 'p2', 'p3', 'p4')],
             joints=[dict(name='post' + k, a=None, b=k, frame=F, transmits=['tx', 'ty', 'tz'])
                     for k in ('p1', 'p2', 'p3', 'p4')], loads=[dict(node='c', F=[0, 0, -100])])
check('a rigid plate on four ball supports: refused as rigid redundancy, the four supports named, no numbers',
      r['ok'] is False and r['verdict'] == 'rigid redundancy' and 'joints' not in r
      and {d['name'] for d in r['dependent'] if d['kind'] == 'joint'} == {'postp1', 'postp2', 'postp3', 'postp4'})
r = fe.solve(nodes, [], links=[dict(name='l' + k, master='c', slave=k) for k in ('p1', 'p2', 'p3', 'p4')],
             joints=[dict(name='post' + k, a=None, b=k, frame=F, transmits=['tx', 'ty', 'tz'])
                     for k in ('p1', 'p2', 'p3', 'p4')], loads=[dict(node='c', F=[0, 0, -100])], redundant='combine')
check("cft-8b: redundant='combine' still refuses when ground joints are in the dependent set (the support share "
      "would be a guess), naming them", r['ok'] is False and r['verdict'] == 'rigid redundancy'
      and 'ground joints' in r['error'])

# cft-8b: a cantilever 400 mm along x, fixed at ground; at its tip a block node held by TWO joints at the same point,
# each on all six axes (two screws into one rigid pair): 6 dependent rows. 100 N down on the block.
SEC8 = dict(E=2000.0, G=700.0, A=300.0, Iy=2.0e4, Iz=3.0e4, J=1.0e4)
cn = {'a': [0, 0, 0], 't': [400, 0, 0], 'k': [400, 0, 0]}
cb = [dict(name='at', i='a', j='t', **SEC8)]
fix = dict(name='fix', a=None, b='a', frame=F, transmits=list(fe.AXES))
one = fe.solve(cn, cb, joints=[fix, dict(name='j1', a='t', b='k', frame=F, transmits=list(fe.AXES))],
               loads=[dict(node='k', F=[0, 0, -100.0])])
two_j = [fix] + [dict(name=n, a='t', b='k', frame=F, transmits=list(fe.AXES)) for n in ('j1', 'j2')]
ref = fe.solve(cn, cb, joints=two_j, loads=[dict(node='k', F=[0, 0, -100.0])])
check('two joints joining one pair at one point: refused by default (rigid redundancy, 6 dependent, j1 and j2 named)',
      ref['ok'] is False and ref['verdict'] == 'rigid redundancy' and ref['dependent_count'] == 6
      and {d['name'] for d in ref['dependent']} == {'j1', 'j2'}, extra=str(ref.get('error')))
cmb = fe.solve(cn, cb, joints=two_j, loads=[dict(node='k', F=[0, 0, -100.0])], redundant='combine')
grp = (cmb.get('redundant_groups') or [{}])[0]
check("combine: ok; the tip deflection, the wall reaction and the member end forces equal the one-joint frame's "
      "(they do not depend on the split): P L^3 / (3 E Iz) = 100 x 400^3 / (3 x 2000 x 3e4) = %.6f mm (the default "
      "ref is global Z, so local y is +Z and Iz bends toward z)" % (100 * 400 ** 3 / (3 * 2000 * 3.0e4)),
      cmb.get('ok') and abs(cmb['displacements']['t'][2] + 100 * 400 ** 3 / (3 * 2000 * 3.0e4)) <= 1e-9 * 36
      and np.allclose(cmb['displacements']['k'], one['displacements']['k'], rtol=0, atol=1e-9)
      and np.allclose(cmb['joints']['fix']['force_n'], one['joints']['fix']['force_n'], atol=1e-9)
      and np.allclose(cmb['beams']['at']['end_forces_local'], one['beams']['at']['end_forces_local'], atol=1e-7),
      extra=str(cmb.get('error')))
check('combine: j1 and j2 are flagged not unique on all six axes, the fixed support unique; one group {j1, j2} of 6 '
      'dependent rows joining one node pair, its resultant = the one joint\'s force (0, 0, -100) N on k, moment 0',
      cmb.get('ok') and not cmb['joints']['j1']['unique'] and not cmb['joints']['j2']['unique']
      and sorted(cmb['joints']['j1']['shared_components']) == sorted(fe.AXES) and cmb['joints']['fix']['unique']
      and len(cmb['redundant_groups']) == 1 and grp['joints'] == ['j1', 'j2'] and grp['dependent'] == 6
      and grp['unique'] and np.allclose(grp['force_n'], one['joints']['j1']['force_n'], atol=1e-9)
      and np.allclose(grp['moment_nmm'], [0, 0, 0], atol=1e-6), extra=str(grp))
# cft-8c: two rigid blocks B and C, each held to the same cantilever at t (300 mm) and u (400 mm) by fully fixed
# joints: each block alone ties t to u (6 rows); both together repeat it, 6 dependent rows over FOUR node pairs, so no
# single resultant. The joints on B carry what B's own equilibrium fixes: minus its load, (0, 0, +100) N, moment 0
# about B's centre where the load acts; on C (0, 0, +50) N.
bn = {'a': [0, 0, 0], 't': [300, 0, 0], 'u': [400, 0, 0], 'B': [350, 0, 20], 'B1': [300, 0, 0], 'B2': [400, 0, 0],
      'C': [350, 0, -20], 'C1': [300, 0, 0], 'C2': [400, 0, 0]}
bb = [dict(name='at', i='a', j='t', **SEC8), dict(name='tu', i='t', j='u', **SEC8)]
bl = [dict(name='l' + s_, master=s_[0], slave=s_) for s_ in ('B1', 'B2', 'C1', 'C2')]
bj = [fix] + [dict(name='j' + s_, a=('t' if s_[1] == '1' else 'u'), b=s_, frame=F, transmits=list(fe.AXES))
              for s_ in ('B1', 'B2', 'C1', 'C2')]
two = fe.solve(bn, bb, links=bl, joints=bj, loads=[dict(node='B', F=[0, 0, -100.0]), dict(node='C', F=[0, 0, -50.0])],
               redundant='combine')
g2 = (two.get('redundant_groups') or [{}])[0]
on = {o['node']: o for o in g2.get('resultants_on') or []}
check('cft-8c: two blocks each held at two points of one beam: one group of 4 joints, 6 dependent, 4 node pairs, no '
      'single resultant; the resultant the group applies to block B is (0, 0, 100) N with 0 moment about B, to block '
      'C (0, 0, 50) N (each block\'s own equilibrium); the wall reaction is 150 N (statics)',
      two.get('ok') and len(two['redundant_groups']) == 1 and g2['dependent'] == 6 and g2['pairs'] == 4
      and not g2['unique'] and {'B', 'C'} <= set(on) and sorted(on['B']['joints']) == ['jB1', 'jB2']
      and np.allclose(on['B']['force_n'], [0, 0, 100], atol=1e-7) and np.allclose(on['B']['moment_nmm'], 0, atol=1e-5)
      and np.allclose(on['C']['force_n'], [0, 0, 50], atol=1e-7) and np.allclose(on['C']['moment_nmm'], 0, atol=1e-5)
      and np.allclose(two['joints']['fix']['force_n'], [0, 0, 150], atol=1e-7),
      extra=str({k: (v['joints'], v['force_n'], v['moment_nmm']) for k, v in on.items()}) + str(two.get('error')))
r = fe.solve({'a': [0, 0, 0], 'b': [500, 0, 0]},
             [dict(name='ab', i='a', j='b', E=1e3, G=400, A=100, Iy=1e4, Iz=1e4, J=2e4)],
             joints=[dict(name='s', a=None, b='a', frame=F, transmits=['tx', 'ty', 'tz'])],
             loads=[dict(node='b', F=[0, 0, -1])])
check('a beam on one ball joint: refused as a mechanism (3 free rotations), nodes named',
      r['ok'] is False and r['verdict'] == 'mechanism' and r['free_motions'] == 3 and set(r['moving_nodes']) == {'a', 'b'})
r = fe.solve({'a': [0, 0, 0], 'b': [500, 0, 0]},
             [dict(name='ab', i='a', j='b', E=1e3, G=400, A=100, Iy=1e4, Iz=0.0, J=2e4)],
             joints=[dict(name='s', a=None, b='a', frame=F, transmits=list(fe.AXES))])
check('a section with Iz = 0 is refused naming the beam and the property', r['ok'] is False and r['knob'] == 'Iz')
r = fe.solve({'a': [0, 0, 0], 'b': [500, 0, 0]},
             [dict(name='ab', i='a', j='b', E=1e3, G=400, A=100, Iy=1e4, Iz=1e4, J=2e4)],
             joints=[dict(name='s', a='a', b=None, frame=F, transmits=list(fe.AXES))],
             loads=[dict(node='b', F=[0, 0, -10])])
check('ground may be either side of a joint: with ground as b the joint force is what the beam applies to ground '
      '(-10 N z, moment 10 x 500 = 5000 N*mm about +y), and equilibrium holds',
      r['ok'] and np.allclose(r['joints']['s']['force_n'], [0, 0, -10]) and
      np.allclose(r['joints']['s']['moment_nmm'], [0, 5000, 0]) and r['equilibrium']['ok'])

# ---- against Pynite ---------------------------------------------------------------------------------------------
try:
    from Pynite import FEModel3D
except ImportError:
    FEModel3D = None


def pynite(nodes, beams, supports, loads, mloads=()):
    m = FEModel3D()
    m.add_material('mat', 1.0, 1.0, 0.3, 1.0)
    for n, p in nodes.items():
        m.add_node(n, *map(float, p))
    for b in beams:
        sec = 's_' + b['name']
        m.add_section(sec, b['A'], b['Iy'], b['Iz'], b['J'])
        m.materials['mat'].E, m.materials['mat'].G = b['E'], b['G']
        m.add_member(b['name'], b['i'], b['j'], 'mat', sec)
    for n, t in supports.items():
        m.def_support(n, *[a in t for a in fe.AXES])
    for ld in loads:
        for k, d in enumerate(('FX', 'FY', 'FZ')):
            if ld['F'][k]:
                m.add_node_load(ld['node'], d, float(ld['F'][k]))
    for ml in mloads:
        for k, d in enumerate(('FX', 'FY', 'FZ')):
            if ml['w'][k]:
                m.add_member_dist_load(ml['beam'], d, float(ml['w'][k]), float(ml['w'][k]))
    m.analyze(check_statics=False)
    return {n: np.array([m.nodes[n].RxnFX['Combo 1'], m.nodes[n].RxnFY['Combo 1'], m.nodes[n].RxnFZ['Combo 1'],
                         m.nodes[n].RxnMX['Combo 1'], m.nodes[n].RxnMY['Combo 1'], m.nodes[n].RxnMZ['Combo 1']])
            for n in supports}


def ours(nodes, beams, supports, loads, mloads=()):
    r = fe.solve(nodes, beams, joints=[dict(name='s_' + n, a=None, b=n, frame=F, transmits=list(t))
                                       for n, t in supports.items()], loads=loads, member_loads=mloads)
    assert r['ok'], r.get('error')
    return {n: np.concatenate([r['joints']['s_' + n]['force_n'], r['joints']['s_' + n]['moment_nmm']])
            for n in supports}


SEC = dict(E=3500.0, G=1300.0, A=200.0, Iy=4.0e4, Iz=4.0e4, J=6.0e4)
CASES = []
# 1. a portal frame, fixed feet, sideways and downward loads
CASES.append(('portal frame, fixed feet, 50 N sideways at a knee and 200 N down at mid-beam',
              {'f1': [0, 0, 0], 'k1': [0, 0, 800], 'm': [300, 0, 800], 'k2': [600, 0, 800], 'f2': [600, 0, 0]},
              [dict(name='c1', i='f1', j='k1', **SEC), dict(name='b1', i='k1', j='m', **SEC),
               dict(name='b2', i='m', j='k2', **SEC), dict(name='c2', i='f2', j='k2', **SEC)],
              {'f1': fe.AXES, 'f2': fe.AXES}, [dict(node='k1', F=[50, 0, 0]), dict(node='m', F=[0, 0, -200])], []))
# 2. an L frame in plan, out-of-plane load: torsion and bending together
CASES.append(('L frame in plan, fixed at both far ends, 100 N down at the corner (torsion and bending)',
              {'a': [0, 0, 0], 'c': [500, 0, 0], 'b': [500, 400, 0]},
              [dict(name='ac', i='a', j='c', **SEC), dict(name='cb', i='c', j='b', **SEC)],
              {'a': fe.AXES, 'b': fe.AXES}, [dict(node='c', F=[0, 0, -100])], []))
# 3. a four-post table: posts pinned at the floor, a top frame, off-centre load and a spread load
CASES.append(('four-post table, posts pinned at the floor, off-centre 150 N and 0.1 N/mm on one rail',
              {'f00': [0, 0, 0], 'f10': [600, 0, 0], 'f01': [0, 300, 0], 'f11': [600, 300, 0],
               't00': [0, 0, 700], 't10': [600, 0, 700], 't01': [0, 300, 700], 't11': [600, 300, 700],
               'q': [150, 0, 700]},
              [dict(name='p00', i='f00', j='t00', **SEC), dict(name='p10', i='f10', j='t10', **SEC),
               dict(name='p01', i='f01', j='t01', **SEC), dict(name='p11', i='f11', j='t11', **SEC),
               dict(name='r0a', i='t00', j='q', **SEC), dict(name='r0b', i='q', j='t10', **SEC),
               dict(name='r1', i='t01', j='t11', **SEC), dict(name='s0', i='t00', j='t01', **SEC),
               dict(name='s1', i='t10', j='t11', **SEC)],
              {n: ('tx', 'ty', 'tz') for n in ('f00', 'f10', 'f01', 'f11')},
              [dict(node='q', F=[0, 0, -150])], [dict(beam='r1', w=[0, 0, -0.1])]))
if FEModel3D is None:
    _skipped.append('Pynite comparison (Pynite is not installed here): %d cases not run' % len(CASES))
    print('NOT RUN: ' + _skipped[-1])
else:
    for label, nodes, beams, sup, loads, mls in CASES:
        a, b = ours(nodes, beams, sup, loads, mls), pynite(nodes, beams, sup, loads, mls)
        worst = max(float(np.max(np.abs(a[n] - b[n]))) for n in sup)
        scale = max(float(np.max(np.abs(b[n]))) for n in sup)
        check('agrees with Pynite: %s (largest difference %.3g of largest reaction %.4g; within 1e-6 relative)'
              % (label, worst, scale), worst <= 1e-6 * scale, extra=str({n: (a[n], b[n]) for n in sup}))

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed%s' % (ok, n_, ('; ' + '; '.join(_skipped)) if _skipped else ''))
if ok != n_:
    sys.exit(1)
