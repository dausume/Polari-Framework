"""Selftest of material_origami.custom.folded_deck.  From modules/: PYTHONPATH=.:.. python3 -m material_origami.folded_deck_selftest"""
import sys

from material_origami.custom import folded_deck as F

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


AL = dict(e=70000.0, yield_mpa=193.0, kg_m3=2680.0)            # 5052-H32, as shelving.custom.case_studies holds it
STOCK = dict(sheets=[0.5, 0.8, 1.0, 1.5, 2.0, 3.0], depths=[6.0, 10.0, 15.0], pans=[1, 2, 3, 4, 6], least_leg=6.0)
flat, deep = F.pan(1.0, 100.0, 0.0), F.pan(1.0, 100.0, 11.0)
check('a flat sheet is a plain rectangle: 100 x 1 has 8.33 mm4', abs(flat['i_mm4'] - 100 / 12.0) < 1e-9 and abs(flat['top_mm3'] - 100 / 6.0) < 1e-9)
c = (100 * 0.5 + 20 * 6.0) / 120.0
check('by hand: with edges of 11 turned down it has %.0f mm4, %.0f times as much, for %.0f %% more metal' % (deep['i_mm4'], deep['i_mm4'] / flat['i_mm4'], 100 * (deep['area_mm2'] / flat['area_mm2'] - 1)),
      abs(deep['i_mm4'] - (100 / 12.0 + 100 * (c - 0.5) ** 2 + 2 * (1000 / 12.0 + 10 * (6 - c) ** 2))) < 1e-9 and deep['area_mm2'] == 120.0)
q = 10.4 * 9.80665 * 2 / (460.0 * 300.0)                       # 10.4 kg on 460 x 300, taken twice
r = F.choose(q, 300.0, 460.0, AL, STOCK, 2.0, 0.75)
b, f = r['best'], r['flat']
print('  a drawer floor 460 x 300 for 10.4 kg, taken twice, sagging 2 mm at most: flat %.1f mm, %.2f kg/m2; folded %.1f mm in %d pans %g deep, %.2f kg/m2, %d bends' % (f['sheet_mm'], f['kg_m2'], b['sheet_mm'], b['pans'], b['deep_mm'], b['kg_m2'], b['bends']))
check('FOLDING PAYS: the lightest answer is folded and weighs %.0f %% of the flat one' % (100 * b['kg_m2'] / f['kg_m2']), b['deep_mm'] > 0 and b['kg_m2'] < 0.7 * f['kg_m2'] and all(x['kg_m2'] >= b['kg_m2'] for x in r['good']))
h = F.choose(4 * q, 300.0, 460.0, AL, STOCK, 2.0, 0.75)['best']
l = F.choose(q / 50, 300.0, 460.0, AL, STOCK, 2.0, 0.75)['best']
check('IT ADJUSTS TO THE REQUIREMENT: four times the load gives %.1f mm in %d pans %g deep; a fiftieth gives %.1f mm, %d bends' % (h['sheet_mm'], h['pans'], h['deep_mm'], l['sheet_mm'], l['bends']), h['kg_m2'] > b['kg_m2'] and l['bends'] <= b['bends'] and l['kg_m2'] < b['kg_m2'], (h, l))
check('whatever is not taken says why, and nothing is lost: %d good, %d ruled out' % (len(r['good']), len(r['ruled_out'])), len(r['good']) + len(r['ruled_out']) == 6 * 16 and all(x['why'] for x in r['ruled_out']))
none = F.choose(1.0, 2000.0, 460.0, AL, STOCK, 2.0, 0.75)
check('when nothing in stock will do, nothing is offered', none['best'] is None and none['flat'] is None)
check('an edge the leaf cannot turn is not offered', all(x['deep_mm'] != 6.0 for x in F.choose(q, 300.0, 460.0, AL, dict(STOCK, least_leg=8.0), 2.0, 0.75)['good']))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
