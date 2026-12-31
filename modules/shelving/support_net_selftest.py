"""Selftest of shelving.custom.support_net.  From modules/: PYTHONPATH=.:.. python3 -m shelving.support_net_selftest"""
import sys
import time

from shelving.custom import support_net as S

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def refused(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


near = lambda a, b, r=1e-6: abs(a - b) <= r * max(abs(a), abs(b), 1e-12)
L, EI, q = 500.0, 4.0e7, 0.2
beam = dict(name='a', span=L, ei=EI, q=q)
r = S.solve([beam], [])
check('a plain beam: sag 5 q L4 / 384 EI, moment q L2 / 8, half the load at each end', near(r['sag']['a'], 5 * q * L ** 4 / 384 / EI) and near(r['moment']['a'], q * L * L / 8) and near(r['ends']['a'][0], q * L / 2) and near(r['ends']['a'][1], q * L / 2), r)
p = S.solve([dict(beam, q=0.0, points=[(L / 2, 30.0)])], [])
check('a load on its middle: P L3 / 48 EI and P L / 4', near(p['sag']['a'], 30 * L ** 3 / 48 / EI) and near(p['moment']['a'], 30 * L / 4), p)
ks = 48 * EI / L ** 3
mid = ('a', L / 2)
s = S.solve([beam], [dict(name='s', kind='prop', a=mid, b='ground', k=ks)])
h = S.solve([beam], [dict(name='s', kind='prop', a=mid, b='ground', k=ks * 1e7)])
check('THE DOCUMENT\'S EXAMPLE: a prop as stiff as the beam takes %.1f %% of the load, an unyielding one %.1f %% (it says 31.3 and 62.5), and the largest moment falls to a quarter' % (100 * s['ground'] / (q * L), 100 * h['ground'] / (q * L)),
      near(s['ground'], 0.3125 * q * L) and near(h['ground'], 0.625 * q * L, 1e-5) and near(h['moment']['a'], q * L * L / 32, 1e-4), (s, h))
two = [beam, dict(name='b', span=L, ei=EI, q=q)]
t = S.solve(two, [dict(name='s', kind='prop', a=mid, b=('b', L / 2), k=ks * 1e7)])
check('A PROP BETWEEN TWO LIKE SHELVES, LOADED ALIKE, CARRIES NOTHING: both sag together', abs(t['force']['s']) < 1e-3 * q * L and near(t['sag']['a'], r['sag']['a'], 1e-3), t)
u = S.solve([beam, dict(name='b', span=L, ei=EI, q=0.0)], [dict(name='s', kind='prop', a=mid, b=('b', L / 2), k=ks * 1e7)])
check('onto an empty shelf it shares: each then sags half, and what one shelf loses the other gets', near(u['sag']['a'], r['sag']['a'] / 2, 1e-3) and near(u['sag']['b'], u['sag']['a'], 1e-3) and near(sum(u['ends']['a']) + sum(u['ends']['b']), q * L)
      and near(sum(u['ends']['b']), u['force']['s']), u)
v = S.solve([dict(beam, q=0.0), dict(name='b', span=L, ei=EI, q=q)], [dict(name='s', kind='prop', a=mid, b=('b', L / 2), k=ks)])
w = S.solve([dict(beam, q=0.0), dict(name='b', span=L, ei=EI, q=q)], [dict(name='s', kind='hanger', a=('b', L / 2), b=mid, k=ks)])
check('a prop never pulls and a hanger never pushes: the shelf below, loaded alone, gets nothing from a prop over it, and something from a hanger', v['force']['s'] == 0 and near(v['sag']['b'], r['sag']['a']) and w['force']['s'] > 0 and w['sag']['b'] < r['sag']['a'], (v, w))
g = S.solve([beam], [dict(name='s', kind='prop', a=mid, b='ground', k=ks * 1e7, gap=r['sag']['a'] / 2)])
g2 = S.solve([beam], [dict(name='s', kind='prop', a=mid, b='ground', k=ks * 1e7, gap=2 * r['sag']['a'])])
check('a prop cut short holds only once the shelf comes down to it, or never', near(g['force']['s'], 0.3125 * q * L, 1e-4) and g2['force']['s'] == 0, (g, g2))
o = lambda *kg, **c: dict(dict(wide_mm=550.0, deep_mm=300.0, load_factor=2.0, shelves=[dict(kg=k, above_mm=150.0) for k in kg]), **c)
clock = time.time()
a = S.build(o(3.0, 40.0, 5.0, 2.0), S.STOCK)
sec = time.time() - clock
b = a['best']
print('  four shelves with 3, 40, 5 and 2 kg: %.2f kg, %d parts, %d trials in %.1f s' % (b['kg'], b['parts'], a['tried'], sec))
for i, x in enumerate(b['shelves']):
    print('    shelf %d: %g mm%s, sags %.1f mm' % (i + 1, x['sheet_mm'], ', %d ribs of %g' % (x['ribs'], x['rib_mm']) if x['ribs'] else '', x['sag_mm']))
print('    supports: %s' % '; '.join('%s from shelf %d to %s, %.0f N' % (x['kind'], x['shelf'], x['to'], x['bears_n']) for x in b['supports']))
none = S.build(o(3.0, 40.0, 5.0, 2.0, shelves=[dict(kg=k, above_mm=150.0, keep_clear=True) for k in (3.0, 40.0, 5.0, 2.0)]), dict(S.STOCK, ribs=(0.0,)))
check('EACH SHELF GETS WHAT IT NEEDS: %s; with thicker sheet alone it %s' % ('the heavy one is not the pattern for the others', 'would weigh %.2f kg' % none['best']['kg'] if none['fits'] else 'cannot be done: ' + none['why_not']), a['fits']
      and all(x['sag_mm'] <= 550 / 200.0 + 1e-9 for x in b['shelves']) and b['shelves'][1]['kg'] > b['shelves'][3]['kg'] and (not none['fits'] or b['kg'] < none['best']['kg']), (a['best'], none))
clear = S.build(o(3.0, 40.0, shelves=[dict(kg=3.0, above_mm=150.0, keep_clear=True), dict(kg=40.0, above_mm=150.0, keep_clear=True)]), S.STOCK)
check('where a hand or a gripper must get in, nothing is put: ribs only', clear['fits'] and not clear['best']['supports'])
check('it offers a choice: every other design is heavier and has fewer parts', all(x['kg'] >= b['kg'] and x['parts'] < b['parts'] for x in a['others']))
hv = lambda *kg, **c: S.build(o(*kg, shelves=[dict(kg=k, above_mm=250.0, keep_clear=c.get('clear', False)) for k in kg]), S.STOCK)
low, high = hv(80.0, 5.0, 2.0), hv(5.0, 2.0, 80.0)
check('SUPPORTS COME WHEN RIBS NO LONGER DO, AND WHERE THEY ARE NEEDED: 80 kg on the lowest shelf gets one prop to the floor (%.0f N); on the highest, props all the way down (%s N), and without supports neither can be built'
      % (low['best']['supports'][0]['bears_n'], ', '.join('%.0f' % x['bears_n'] for x in high['best']['supports'])), [x['shelf'] for x in low['best']['supports']] == [1] and [x['shelf'] for x in high['best']['supports']] == [1, 2, 3]
      and not hv(80.0, 5.0, 2.0, clear=True)['fits'] and not hv(5.0, 2.0, 80.0, clear=True)['fits'] and high['best']['supports'][0]['bears_n'] > high['best']['supports'][2]['bears_n'], (low, high))
check('a shelf longer than the laser is said to need a joint', 'JOINT' in S.build(o(5.0, wide_mm=900.0), S.STOCK)['not_checked'][0] and 'JOINT' not in a['not_checked'][0])
heavy = S.build(o(4000.0), S.STOCK)
check('what cannot be held is refused with the reason; a wrong order too', not heavy['fits'] and heavy['why_not'] and refused(lambda: S.build(o(5.0, load_factor=0.5), S.STOCK)) and refused(lambda: S.build(o(), S.STOCK)), heavy)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
