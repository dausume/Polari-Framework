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
# Dustin's document, 2026-12-31: a strip 80 wide of 3 mm plywood with edges 20 below it, against the same material flat (120 x 3)
p = F.pan(3.0, 80.0, 23.0)
check('THE DOCUMENT\'S STRIP: %.0f mm4 folded against 270 flat, %.1f times' % (p['i_mm4'], p['i_mm4'] / 270), round(p['i_mm4']) == 14760 and round(p['i_mm4'] / 270, 1) == 54.7)
# birch plywood for years indoors, load taken twice: shelving.custom.plywood_cabinet.allowed (Handbook of Finnish Plywood, 0.60 / 1.3); already allowed values, so use = 1
PLY = dict(e=16471.0 / 1.8, yield_mpa=30.4, kg_m3=680.0, e_across=1029.0 / 1.8, yield_across_mpa=4.89, glue_mpa=1.28)
w = F.choose(q, 300.0, 460.0, PLY, dict(sheets=[3.0], depths=[6.0, 9.0, 12.0, 15.0, 20.0], pans=[1, 2, 3, 4, 5, 6, 8], least_leg=4.0), 2.0, 1.0)
b = w['best']
solid = 9.0 * 0.68
print('  the same floor in 3 mm plywood: %d pans %g deep, %.2f kg/m2 (9 mm solid: %.2f); sag %.2f mm, glued corners at %.0f %% of what they may' % (b['pans'], b['deep_mm'], b['kg_m2'], solid, b['sag'], 100 * b['glue_used']))
check('PLYWOOD FOLDS PAY TOO, and by calculation the sag decides (%.0f %% of what is allowed), not the glued corner (%.0f %%) nor the wood (%.0f %%)' % (100 * b['sag'] / 2.0, 100 * b['glue_used'], 100 * b['used']), b['deep_mm'] > 0
      and b['kg_m2'] < 0.75 * solid and b['sag'] / 2.0 > 2 * max(b['glue_used'], b['used']) and w['flat'] is None, b)
i = F.pan(3.0, 80.0, 23.0)
check('by hand, the sliding at the corner: V S / (I t)', abs(F.slides(3.0, 80.0, 23.0, 0.001, 300.0) - 0.001 * 80 * 150 * (60 * (13 - 16.0 / 3)) / 14760 / 3) < 1e-9)
weak = F.choose(q, 300.0, 460.0, dict(PLY, glue_mpa=0.01), dict(sheets=[3.0], depths=[9.0, 12.0], pans=[3, 4], least_leg=4.0), 2.0, 1.0)
check('with bad glue nothing folded is offered, and the corner is named as the reason', weak['best'] is None and any('corners' in x['why'] for x in weak['ruled_out']))
full = 5 * q * b['pans'] ** -1 * 460 * 300 ** 4 / (384 * PLY['e'] * F.pan(3.0, 460.0 / b['pans'], b['deep_mm'])['i_mm4'])
need = [F.slip_needed(3.0, 460.0 / b['pans'], b['deep_mm'], q, 300.0, PLY['e'], full * m) for m in (0.99, 1.02, 1.1, 1.25)]
check('STIFF GLUE IS ANOTHER QUESTION THAN STRONG GLUE: for the floor above its corners may cost 10 %% of sag if they yield no more than 1 mm for %.0f N on each mm, 25 %% at %.0f; no glue makes it better than one piece' % (need[2], need[3]),
      need[0] is None and need[1] > need[2] > need[3] > 0 and F.slip_needed(3.0, 460.0 / b['pans'], b['deep_mm'], q, 300.0, PLY['e'], full * 100) == 0.0, need)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
