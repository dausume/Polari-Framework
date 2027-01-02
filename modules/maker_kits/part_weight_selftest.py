"""@module maker_kits.part_weight_selftest  mkw-1: every part's weight follows from its material; figures only where nobody can open the part. Run: python3 -m maker_kits.part_weight_selftest"""
import json
import re

from maker_kits import maker_kits_seed as S
from maker_kits.custom import part_weight as W

PASS = FAIL = 0


def check(what, ok, got=''):
    global PASS, FAIL
    PASS, FAIL = PASS + bool(ok), FAIL + (not ok)
    print('%s: %s%s' % ('PASS' if ok else 'FAIL', what, '' if ok else '  -> %s' % (got,)))


RHO = W.seeded_densities()
LISTS = {r['name']: json.loads(r['parts_json']) for r in S.SEED_KIT_PARTS_LISTS}
ALL = [(l, p) for l, ps in LISTS.items() for p in ps]
bad = []
for l, p in ALL:
    try:
        g, says = W.weigh(p, RHO)
        if abs(g - p['g']) > .006 or says != p['mass_basis']:
            bad.append((l, p['name'], round(g, 3), p['g']))
    except ValueError as e:
        bad.append((l, str(e)))
check('every weight of every list is what its material and volume give, to the last digit kept', not bad, bad[:5])
check('no part without a core material but for units nobody opens and our own drives', not [p['name'] for _, p in ALL if not p.get('material') and p['weight_from'] not in W.FIGURES])
check('a figure always says where it comes from', all(p.get('weight_says') for _, p in ALL if p['weight_from'] in W.FIGURES))
# a ball bearing is in the catalogue but is bought closed: balls, cage and gaps are not a solid
check('no screw, nut, washer, pin, beam, plate, panel or printed part carries a figure',
      not [p['name'] for _, p in ALL if p['weight_from'] in W.FIGURES and (p.get('printed') or p.get('screw') or (p.get('catalogue_ref') and p.get('kind') != 'bearing') or re.search(r'^M\d|slot|beam|Panel|plate$', p['name']))])
printed = [(l, p) for l, p in ALL if p.get('print') and p['print'].get('laid_mm3')]
share = [p['print']['laid_mm3'] / p['volume_mm3'] for _, p in printed]
check('printed parts: plastic laid down is 0.35 to 1.06 of the solid', len(printed) > 100 and .35 < min(share) and max(share) < 1.06, (len(printed), min(share), max(share)))
check('a printed part without settings says it is taken solid', all('taken solid' in p['mass_basis'] for _, p in ALL if p.get('printed') and not p.get('print')))
probe = dict(name='x', material='abs', volume_mm3=1000.0, material_from='ours', weight_from='material')
check('1 cm3 of ABS weighs 1.05 g', abs(W.weigh(probe, RHO)[0] - 1.05) < 1e-9)
two = dict(name='x', materials=[dict(material='abs', volume_mm3=1000.0), dict(material='carbon-steel', volume_mm3=1000.0)], material_from='ours', weight_from='material')
check('a part of two materials adds them up', abs(W.weigh(two, RHO)[0] - 8.9) < 1e-9)
refused = []
for p in (dict(probe, material='unobtainium'), dict(probe, weight_from='guess')):
    try:
        W.weigh(p, RHO)
    except ValueError as e:
        refused.append(str(e))
check('refused, not guessed: a material without a density, a way of weighing nobody knows', len(refused) == 2, refused)
for l, ps in LISTS.items():
    t = W.tally(ps)
    print('     %-26s %6.2f kg, of which %s' % (l, sum(t.values()) / 1000, ', '.join('%s %.2f' % (k, v / 1000) for k, v in t.items())))
print('\n%d/%d checks passed' % (PASS, PASS + FAIL))
raise SystemExit(FAIL > 0)
