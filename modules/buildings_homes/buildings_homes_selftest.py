"""@module buildings_homes.buildings_homes_selftest - bld-1: the Seed Eco-Home 4 buy list as the sheet prints it."""
import inspect
import json
import sys

from buildings import buildings_basis as B, buildings_seed as BS
from buildings.objects.building import _shared as W
from buildings_homes import buildings_homes_seed as S
from buildings_homes.buildings_homes_basis import HomeModel

_res = []


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def main():
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    from materialsScience.materials_basis import MaterialsScienceMaterial
    from tolerancing.tolerancing_basis import TolSizeTolerance
    from buildings_structure.buildings_structure_basis import StructureMemberCase
    cls = dict(Building=B.Building, HomeModel=HomeModel, BuildingOrder=B.BuildingOrder,
               BuildingOrderLine=B.BuildingOrderLine, BuildingCostLine=B.BuildingCostLine,
               BuildingProduct=B.BuildingProduct, MaterialsScienceMaterial=MaterialsScienceMaterial,
               MaterialSection=MaterialSection, MaterialPropertyValue=MaterialPropertyValue,
               TolSizeTolerance=TolSizeTolerance, StructureMemberCase=StructureMemberCase)
    check('1. every seeded row fits its class, has a unique name, and the pairs name the right classes', all(
        c is cls[n] and len({r['name'] for r in rows}) == len(rows)
        and all(set(r) - {'_converge'} <= set(inspect.signature(c.__init__).parameters) for r in rows)
        for n, c, rows in S.BUILDINGS_HOMES_SEED_PAIRS) and len(S.BUILDINGS_HOMES_SEED_PAIRS) == 11)
    b = {r['name']: r for r in S.SEED_HOME_BUILDINGS}
    check('1. two homes, each a listed kind with a quoted status and a page revision',
          set(b) == {S.S4, S.S5} and all(r['building_kind'] in W.BUILDING_KINDS and r['status_quote']
                                         and 'revision' in r['source'] for r in b.values()))
    h = {r['building_ref']: r for r in S.SEED_HOME_MODELS}
    check('2. Seed 4: 6 kW and $60,000 are in its quote; its floor area is not stated, so it is not given',
          h[S.S4]['pv_kw'] == 6.0 and '6kW' in h[S.S4]['cost_quote'] and h[S.S4]['materials_cost'] == 60000.0
          and '$60k' in h[S.S4]['cost_quote'] and 'floor_area_stated' not in h[S.S4])
    check('2. Seed 5: 2000 sf as printed is 185.80608 m2 (0.3048 squared per sf); nothing else is claimed',
          h[S.S5]['floor_area_m2'] == 185.80608 and '2000 sf' in h[S.S5]['floor_area_quote']
          and 'pv_stated' not in h[S.S5] and 'materials_cost_stated' not in h[S.S5])
    o, L, C = S.SEED_HOME_ORDERS[0], S.SEED_HOME_ORDER_LINES, S.SEED_HOME_COST_LINES
    by = {l['row']: l for l in L}
    skipped = json.loads(o['lines_skipped_json'])
    check('3. the order: 367 lines used, 206 left out for four counted reasons, source and sha1 kept',
          o['lines_used'] == 367 == len(L) and skipped == {
              'count 0': 6, 'count not a plain number': 5, 'names Savannah, the Seed Eco-Home 5 site': 1,
              'no count printed': 194} and len(o['source_sha1']) == 40 and 'docs.google.com' in o['source']
          and 'revision 307303' in o['linked_from'])
    check('3. it covers more than one house and says so in the sheet\'s words; both homes are named',
          json.loads(o['building_refs_json']) == [S.S4, S.S5] and 'both houses' in o['covers_note']
          and '150 R2000, 114 R1300' in by[41]['purpose'] and by[41]['quantity'] == 230.0
          and 'for 3 houses' in by[456]['purpose'])
    check('3. no unit is claimed: every count is "as printed"; 6220 for the PV panels stays as it is',
          {l['quantity_unit'] for l in L} <= set(W.ORDER_UNITS) and by[329]['quantity'] == 6220.0
          and by[329]['quantity_unit'] == 'as printed' and by[329]['item'] == 'PV Panels')
    check('3. by hand: row 190 is 588 of "2x6x9 precut studs" under the sheet\'s Framing header, at $9 and $5,574',
          (by[190]['quantity'], by[190]['item'], by[190]['section_printed'], by[190]['system_ref'],
           by[190]['price_printed'], by[190]['total_printed'])
          == (588.0, '2x6x9 precut studs', 'Framing', 'bsys-framing', '$9', '$5,574'))
    systems = {s['name'] for s in BS.SEED_BUILDING_SYSTEMS}
    check('3. every line sits under a printed section and a real system; each quote is its own row, with no link',
          all(l['section_printed'] and l['system_ref'] in systems and l['quote'].startswith('row %d: ' % l['row'])
              and 'http' not in l['quote'] and '@' not in l['quote'] and l['order_ref'] == o['name'] for l in L)
          and len({l['system_ref'] for l in L}) == 14)
    check('3. the Savannah line and the lines with no count are not rows', 96 not in by and 71 not in by and 33 in by)
    cb = {c['row']: c for c in C}
    check('4. costs that are not materials are kept apart: 21 lines in six printed groups',
          len(C) == 21 and {c['group_printed'] for c in C} == {
              'Land & Legal', 'Labor', 'Carrying Costs', 'Travel, Gas', 'Tools + Infrastructure', 'Mistakes'})
    check('4. by hand: land $10,000; the crew line $40,000; the Labor group total $44,590 is marked as a total',
          (cb[3]['amount'], cb[11]['amount'], cb[10]['amount'], cb[10]['is_group_total'], cb[11]['is_group_total'])
          == (10000.0, 40000.0, 44590.0, True, False))
    check('4. a blank amount is not 0: "1000 hours finishing + documentation" has none stated; "permits" states $0',
          cb[15]['amount_stated'] is False and cb[15]['currency'] == '' and cb[5]['amount_stated'] is True
          and cb[5]['amount'] == 0.0)
    labor = sum(c['amount'] for c in C if c['group_printed'] == 'Labor' and not c['is_group_total'] and c['amount_stated'])
    check('4. the Labor lines add up to the printed group total (40,000 + 1,530 + 1,980 + 1,080 = 44,590)',
          labor == 44590.0 == cb[10]['amount'])
    check('5. the sheet\'s materials total and the page agree: $60,000 and "$60k"',
          o['materials_total_printed'] == '$60,000' and h[S.S4]['materials_cost'] == 60000.0)
    # ---- bld-2 -------------------------------------------------------------------------------------------------
    from buildings.custom import materials as M
    from materialsScience.material_vocabulary import VOCAB
    mats = {m['name']: m for m in S.SEED_HOME_MATERIALS}
    vals, secs = S.SEED_HOME_MATERIAL_VALUES, S.SEED_HOME_MATERIAL_SECTIONS
    check('7. materials are CORE rows: buildings keeps no material class, and every section is contributed by buildings',
          not any('aterial' in c.__name__ for c in B.BUILDINGS_CLASSES) and len(mats) == 16
          and all(x['contributed_by'] == 'buildings' and x['material_name'] in mats for x in secs)
          and all(v['material_name'] in mats and v['section_name'] in {x['name'] for x in secs} for v in vals))
    check('7. every value uses a vocabulary key in its canonical unit, along the grain, with its printed line as source',
          all(v['property'] in VOCAB and v['unit'] == VOCAB[v['property']][1] == 'Pa' and v['direction'] == 'L'
              and 'Table 5-3a' in v['source'] for v in vals) and len(vals) == 96)
    nr = {v['name']: v for v in vals if v['material_name'] == 'wood-oak-red-northern-red'}
    check('7. northern red oak, hand-checked against the page: 12 %: MOR 99,000 kPa, MOE 12,500 MPa, crushing 46,600 kPa, '
          'shear 12,300 kPa; green: 57,000 / 9,300 / 23,700 / 8,300',
          [nr['wood-oak-red-northern-red#%s:%s:L' % k]['value'] for k in (
              ('strength', 'flexuralStrength'), ('elastic', 'flexuralModulus'), ('strength', 'compressiveStrength'),
              ('strength', 'shearStrength'), ('strength@green', 'flexuralStrength'), ('elastic@green', 'flexuralModulus'),
              ('strength@green', 'compressiveStrength'), ('strength@green', 'shearStrength'))]
          == [99e6, 12.5e9, 46.6e6, 12.3e6, 57e6, 9.3e9, 23.7e6, 8.3e6])
    bw = {v['name']: v for v in vals if v['material_name'] == 'wood-basswood-american'}
    check('7. American basswood at 12 %: MOR 60,000 kPa, MOE 10,100 MPa; the quote is the printed row',
          bw['wood-basswood-american#strength:flexuralStrength:L']['value'] == 60e6
          and bw['wood-basswood-american#elastic:flexuralModulus:L']['value'] == 10.1e9
          and '60,000' in bw['wood-basswood-american#strength:flexuralStrength:L']['source'])
    grp = [v for v in vals if v['material_name'] == 'wood-oak-red']
    sp = [v for v in vals if v['material_name'].startswith('wood-oak-red-')]
    check('8. "red oak" is a group of 9 species: its values are ranges marked derived, each spanning exactly its species',
          len(grp) == 8 and all(g['kind'] == 'range' and g['basis'] == 'derived' and g['value'] == 0.0 and (
              g['low'], g['high']) == (lambda xs: (min(xs), max(xs)))([
                  v['value'] for v in sp if v['property'] == g['property'] and v['section_name'].endswith('@green')
                  == g['section_name'].endswith('@green')]) for g in grp)
          and len({v['material_name'] for v in sp}) == 9)
    none = [n for n in mats if n.endswith('-not-specified')]
    check('8. a material named no closer than "oak", "hardwood", "pine" or "softwood" has no value at all',
          len(none) == 4 and not [v for v in vals if v['material_name'] in none]
          and not [x for x in secs if x['material_name'] in none])
    check('8. what the table prints but we do not take is said: specific gravity is not a density, compression '
          'perpendicular is a proportional limit', 'not a density' in M.__doc__ and 'proportional limit' in M.__doc__
          and not [v for v in vals if v['property'] in ('density', 'tensileStrength', 'youngsModulus')])
    P = {p['name']: p for p in S.SEED_HOME_PRODUCTS}
    check('9. every product fits BuildingProduct, is a listed kind, and names a seeded core material',
          len(P) == 9 and all(p['product_kind'] in W.PRODUCT_KINDS and p['size_basis'] in W.SIZE_BASES
                              and p['material_ref'] in mats for p in P.values()))
    q = P['lumber:softwood:2x6']
    check('9. a 2x6 is never 2 by 6 inches: 38.1 by 139.7 mm, the standard\'s least dry size (1-1/2 by 5-1/2 in)',
          (q['actual_thickness_mm'], q['actual_width_mm']) == (38.1, 139.7) and q['size_basis'] == 'standard-minimum'
          and q['actual_thickness_mm'] < 2 * 25.4 and q['actual_width_mm'] < 6 * 25.4 and '1-1/2' in q['notes']
          and q['material_stated'] is False and q['length_stated'] is False)
    ro = P['ose:seed-eco-home-4:product:red-oak-board-1-2x4']
    check('9. the red oak board: 7/16 by 3-1/2 in as the receipt prints it = 11.1125 by 88.9 mm, 4 ft = 1219.2 mm',
          (ro['actual_thickness_mm'], ro['actual_width_mm'], ro['length_mm']) == (11.1125, 88.9, 1219.2)
          and '7/16" x 3-1/2" x 4\' Actual Size' in ro['quote'] and ro['size_basis'] == 'printed-actual'
          and ro['material_ref'] == 'wood-oak-red' and ro['material_stated'] is True)
    mo = [p for p in P.values() if p['product_kind'] == 'moulding']
    check('9. a printed size that is not called actual is not stored as one: three mouldings, no cross-section',
          len(mo) == 3 and all(p['actual_size_stated'] is False and p['actual_thickness_mm'] == 0.0
                               and p['size_basis'] == 'not-stated' and p['length_stated'] for p in mo))
    T = {r['name']: r for n, _c, rows in S.BUILDINGS_HOMES_SEED_PAIRS if n == 'TolSizeTolerance' for r in rows}
    check('10. GD&T: a standard minimum is a one-sided limit (lower 0, upper not given); a printed actual size has none',
          len(T) == 12 and T['lumber:softwood:2x6:width']['nominal_mm'] == 139.7
          and (T['lumber:softwood:2x6:width']['lower_dev_um'], T['lumber:softwood:2x6:width']['upper_dev_um']) == ('0', '')
          and (T[ro['name'] + ':thickness']['lower_dev_um'], T[ro['name'] + ':thickness']['upper_dev_um']) == ('', '')
          and all(t['feature_ref'] in P for t in T.values()))
    from tolerancing.custom import gdt_rules
    def lim(n):
        t = T[n]
        return gdt_rules.size_limits(t['nominal_mm'], t['tolerance_class'], t['upper_dev_um'], t['lower_dev_um'], t['kind'], t['limit'])
    a, b = lim('lumber:softwood:2x6:width'), lim(ro['name'] + ':thickness')
    check('10. GD&T: the 8 standard-minimum rows say limit min, and tolerancing answers a least size of 139.7 mm with no '
          'greatest size for the 2x6 width; the printed actual sizes say nothing and stay unknown',
          sum(t['limit'] == 'min' for t in T.values()) == 8 and sum(t['limit'] == '' for t in T.values()) == 4
          and a['ok'] and a['min_mm'] == 139.7 and a['max_mm'] is None and a['one_sided'] == 'min'
          and not b['ok'] and b['verdict'] == 'unknown', (a, b))
    linked = {l['row']: l for l in L if l.get('product_ref')}
    check('10. 12 order lines name a softwood cross-section; each item text starts with its product\'s nominal name; '
          'the SmartSide and "primed" lines are not linked',
          sorted(linked) == sorted(S.LUMBER_ROWS) and len(linked) == 12
          and all(l['item'].startswith(l['product_ref'].rsplit(':', 1)[1]) and l['product_ref'] in P for l in linked.values())
          and not {493, 494, 514, 515} & set(linked))
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    sys.exit(main())
