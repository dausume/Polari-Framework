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
    cls = dict(Building=B.Building, HomeModel=HomeModel, BuildingOrder=B.BuildingOrder,
               BuildingOrderLine=B.BuildingOrderLine, BuildingCostLine=B.BuildingCostLine)
    check('1. every seeded row fits its class, has a unique name, and the pairs name the right classes', all(
        c is cls[n] and len({r['name'] for r in rows}) == len(rows)
        and all(set(r) <= set(inspect.signature(c.__init__).parameters) for r in rows)
        for n, c, rows in S.BUILDINGS_HOMES_SEED_PAIRS) and len(S.BUILDINGS_HOMES_SEED_PAIRS) == 5)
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
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    sys.exit(main())
