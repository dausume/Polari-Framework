"""
@module buildings_homes.buildings_homes_seed

bld-1 seeds: OSE's Seed Eco-Home 4 and 5 as buildings, what their pages state of them, and the buy list the Seed
Eco-Home 4 BOM page links first. The list's rows are generated from the fetched sheet (custom/seed_eco_home_4_order.json);
nothing in it is typed by hand.
"""
import json
import os

from buildings.buildings_basis import Building, BuildingCostLine, BuildingOrder, BuildingOrderLine
from buildings_homes.buildings_homes_basis import HomeModel

PROV = 'bld-1'
WIKI = 'https://wiki.opensourceecology.org/wiki/'
SQFT_M2 = 0.3048 ** 2                      # exact: 1 ft = 0.3048 m
_Q4 = ('Seed 4 is OSE\'s first Production Model, build began in Maysville, MO, Dec 2022. Materials cost = $60k including '
       '6kW PV. House was sold in 2026 to prove the economic model.')
_Q5 = ('First production build of the 2000 sf version of the Seed Eco-Home. This is Rosebud Model 2000. First build in '
       'Savanna, Missouri.')
S4, S5 = 'ose:seed-eco-home-4', 'ose:seed-eco-home-5'


def _r(**k):
    return dict(k, is_prior=True, provenance_id=PROV)


SEED_HOME_BUILDINGS = [
    _r(name=S4, display_name='Seed Eco-Home 4', building_kind='home', project_ref=S4, model_name='Rosebud 3',
       place='Maysville, MO', build_began='Dec 2022', status_quote=_Q4, source=WIKI + 'Seed_Eco-Home_4 (revision 329825)',
       notes='Model name from Microhouse Genealogy: "Seed Eco-Home 4 aka Rosebud 3 - the third model of Rosebud." The buy '
             'list calls the Maysville house "Rosebud 1300" and "R1300"; no page read says what 1300 measures.'),
    _r(name=S5, display_name='Seed Eco-Home 5', building_kind='home', project_ref=S5, model_name='Rosebud Model 2000',
       place='Savanna, Missouri', build_began='', status_quote=_Q5, source=WIKI + 'Seed_Eco-Home_5 (revision 278233)',
       notes='The buy list spells the place "Savannah".'),
]
SEED_HOME_MODELS = [
    _r(name=S4 + ':home', building_ref=S4, pv_kw=6.0, pv_stated=True, materials_cost=60000.0,
       materials_cost_currency='USD', materials_cost_stated=True, cost_quote='Materials cost = $60k including 6kW PV.',
       sold_quote='House was sold in 2026 to prove the economic model.', source=WIKI + 'Seed_Eco-Home_4 (revision 329825)',
       notes='Floor area is not stated on the page. The buy list\'s own materials total is also $60,000.'),
    _r(name=S5 + ':home', building_ref=S5, floor_area_printed=2000.0, floor_area_unit='sf',
       floor_area_m2=round(2000 * SQFT_M2, 6), floor_area_stated=True, floor_area_quote=_Q5,
       source=WIKI + 'Seed_Eco-Home_5 (revision 278233)', notes='PV size, materials cost and sale are not stated on the page.'),
]

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'seed_eco_home_4_order.json')) as _f:
    _D = json.load(_f)
ORDER = _D['order']['name']
SEED_HOME_ORDERS = [_r(
    display_name='Seed Eco-Home 4 buy list ("Final" sheet)', building_refs_json=json.dumps([S4, S5]),
    covers_note='More than one house. The Purpose column says "both houses", "2 houses", "for 3 houses", "150 R2000, 114 '
                'R1300" and "One house done.": a count is not the count for one Seed Eco-Home 4. Which third house is '
                'meant is not said.',
    unit_note='The sheet states no unit for its counts: pieces, boxes, sheets or feet. The PV panels line prints 6220, '
              'which may be watts. The Purpose column sometimes gives the real unit.',
    notes='Not copied: the link columns and the NOTES column. Left out and counted in lines_skipped_json: lines with '
          'no count, count 0, a count that is not a plain number, and the one line that names Savannah. The "Master" '
          'sheet the same page links is a different tally and was not read.', **_D['order'])]
SEED_HOME_ORDER_LINES = [_r(**l) for l in _D['lines']]
SEED_HOME_COST_LINES = [_r(**c) for c in _D['costs']]

BUILDINGS_HOMES_SEED_PAIRS = [
    ('Building', Building, SEED_HOME_BUILDINGS), ('HomeModel', HomeModel, SEED_HOME_MODELS),
    ('BuildingOrder', BuildingOrder, SEED_HOME_ORDERS), ('BuildingOrderLine', BuildingOrderLine, SEED_HOME_ORDER_LINES),
    ('BuildingCostLine', BuildingCostLine, SEED_HOME_COST_LINES),
]
