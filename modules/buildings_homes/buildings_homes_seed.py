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

# ---- bld-2: what the Seed Eco-Home 4 lists are made of ----------------------------------------------------------
from buildings.custom import materials as M  # noqa: E402
from buildings.buildings_basis import BuildingProduct  # noqa: E402

MASTER = ('Seed Eco-Home 4 "Master" sheet (sha1 3dc6b69df5, linked from ' + WIKI + 'Seed_Eco-Home_4_BOM revision 307303), '
          'a store receipt pasted into it')
IN = 25.4                                   # exact: 1 inch = 25.4 mm
FT = 304.8
#: the hardwoods the sheets name, and what each name allows us to say
_SPECIES = (('Oak, red', 'Northern red'), ('Oak, red', 'Black'), ('Oak, red', 'Cherrybark'), ('Oak, red', 'Laurel'),
            ('Oak, red', 'Pin'), ('Oak, red', 'Scarlet'), ('Oak, red', 'Southern red'), ('Oak, red', 'Water'),
            ('Oak, red', 'Willow'), ('', 'Basswood, American'))
_mats, _secs, _vals = [], [], []
for _g, _sp in _SPECIES:
    _m, _s, _v = M.species_rows(_g, _sp)
    _mats.append(_m); _secs += _s; _vals += _v                                            # noqa: E702
_m, _s, _v = M.group_rows('Oak, red', 'wood-oak-red', 'Red oak (commercial group, species not stated)',
                          'What a board sold as "red oak" is made of: one of several species, which the seller does not name.')
_mats.append(_m); _secs += _s; _vals += _v                                                # noqa: E702
_mats += [
    M.unspecified('wood-oak-not-specified', 'Oak (red or white not stated)',
                  'A moulding sold as "Unfinished Oak": the sheet does not say red or white oak.'),
    M.unspecified('wood-hardwood-not-specified', 'Hardwood (species not stated)',
                  'The "Final" sheet lists a "casing | white hardwood" and names no species.'),
    M.unspecified('wood-pine-not-specified', 'Pine (species not stated)',
                  'A casing sold as "Primed FJ Pine" (finger-jointed): the species of pine is not named.'),
    M.unspecified('wood-softwood-not-specified', 'Softwood lumber (species and grade not stated)',
                  'The framing lines ("2x6x9 precut studs", "2x12x16") name a size only. No species, species group or '
                  'grade is printed, so no strength can be given for them.'),
]
# bld-6: the framing's species is printed nowhere (the sheets, and OSE's wiki pages read 2026-12-18), so the frame is
# bounded by every softwood in the table instead of by a guess at one.
_m, _s, _v = M.class_rows('softwoods', 'wood-softwood', 'Softwood (any species of the Wood Handbook table)',
                          'The widest reading of "softwood lumber" when no species is named.')
_mats.append(_m); _secs += _s; _vals += _v                                                # noqa: E702
SEED_HOME_MATERIALS, SEED_HOME_MATERIAL_SECTIONS, SEED_HOME_MATERIAL_VALUES = _mats, _secs, _vals


def _trim(key, display, kind, material, stated, label, t_in, w_in, l_ft, actual, quote, notes):
    return _r(name='ose:seed-eco-home-4:product:' + key, display_name=display, product_kind=kind, material_ref=material,
              material_stated=stated, nominal_label=label, thickness_size_ref='', width_size_ref='',
              size_basis='printed-actual' if actual else 'not-stated',
              actual_thickness_mm=round(t_in * IN, 4) if actual else 0.0, actual_width_mm=round(w_in * IN, 4) if actual else 0.0,
              actual_size_stated=actual, length_mm=round(l_ft * FT, 1), length_stated=True, moisture_state='',
              source_ref=MASTER, quote=quote, notes=notes, provenance_id='bld-2')


_HW = ('A hardwood: PS 20, the softwood standard, does not govern it. Its actual size happens to equal the softwood '
       'minimum for the same nominal name; no hardwood size standard was read.')
SEED_HOME_PRODUCTS = [
    _trim('red-oak-board-1-2x4', 'Red oak board, nominal 1/2 x 4, 4 ft', 'board', 'wood-oak-red', True, '1/2 x 4',
          7 / 16, 3.5, 4, True,
          'rows 719-723: 1/2X4-4\' CLR RED OAK BRD S4S | Size: 7/16" x 3-1/2" x 4\' Actual Size | Mastercraft® 1/2 x 4 x 4\' Red Oak Board',
          _HW),
    _trim('red-oak-board-1x2', 'Red oak board, nominal 1 x 2, 8 ft', 'board', 'wood-oak-red', True, '1 x 2',
          3 / 4, 1.5, 8, True,
          'rows 740-744: 1X2-8\' CLR RED OAK BOARD S4S | Size: 3/4" x 1-1/2" x 8\' Actual Size | Mastercraft® 1 x 2 x 8\' Red Oak Board',
          _HW),
    _trim('oak-cove-moulding', 'Oak cove / inside corner moulding, 3/8 x 3/8, 4 ft', 'moulding', 'wood-oak-not-specified',
          False, '3/8 x 3/8', 0, 0, 4, False,
          'rows 798-802: OAK INSIDE CORNER 3/8X3/8X4\' | Size: 3/8 x 3/8 x 4\' | Color: Unfinished Oak | Mastercraft® 3/8 x 3/8 x 4\' Unfinished Oak Cove/Inside Corner Moulding',
          'The printed size is not called an actual size, and a cove is not a rectangle: no cross-section is stored.'),
    _trim('basswood-fluted-moulding', 'Basswood reversible fluted moulding, 1/4 x 1, 4 ft', 'moulding',
          'wood-basswood-american', False, '1/4 x 1', 0, 0, 4, False,
          'rows 726-730: HARDWOOD REVERSE FLUTE 1/4X1X4\' | Mastercraft® 1/4 x 1 x 4\' Unfinished Hardwood Reversible Fluted Moulding | Size: 1/4 x 1 x 4\' | Color: Unfinished Basswood',
          'The sheet says basswood and not which: American basswood is the one basswood in the Wood Handbook\'s table, '
          'so the species is marked not stated. The printed size is not called an actual size.'),
    _trim('pine-fluted-casing', 'Primed finger-jointed pine fluted casing, 7/16 x 3, 7 ft', 'moulding',
          'wood-pine-not-specified', False, '7/16 x 3', 0, 0, 7, False,
          'rows 733-737: FLTD CASE HOF9588 PFJPINE7/16X3X7\' | Size: 7/16 x 3 x 7\' Long | Color: Primed White | Mastercraft® 7/16 x 3 x 7\' Primed FJ Pine Fluted Casing M586',
          'Finger-jointed: glued from short pieces. The printed size is not called an actual size.'),
] + [dict(M.lumber_product(*k)) for k in (('dimension', '2', '4'), ('dimension', '2', '6'), ('dimension', '2', '12'),
                                         ('boards', '1', '4'))]
#: "Final" sheet rows whose item names a softwood cross-section -> the product. Lengths and "treated" stay in the item
#: text. Not linked: rows 493, 494 ("primed", material not said) and 514, 515 (the Purpose column says LP SmartSide,
#: an engineered siding, not lumber).
LUMBER_ROWS = {189: '2x4', 190: '2x6', 191: '2x6', 192: '2x6', 193: '2x12', 209: '2x6', 210: '2x6', 214: '2x12',
               513: '1x4', 517: '2x4', 518: '2x6', 534: '2x6'}
for _l in SEED_HOME_ORDER_LINES:
    if _l['row'] in LUMBER_ROWS:
        _l['product_ref'] = 'lumber:softwood:' + LUMBER_ROWS[_l['row']]

# ---- bld-6: the joists, as questions for the structure engine ---------------------------------------------------
_JOIST_NOTE = ('The sheet prints "%s" and no unit; the last number is read as a length in feet, as lumber is sold. A '
               'bought length is the longest the piece can span, not its span: the design spans, the spacing and the '
               'loads are not in the sheets. The load is 1 N/mm (1 kN/m) to show stiffness and stress per unit of load.')
SEED_HOME_MEMBER_CASES = [_r(
    name='ose:seed-eco-home-4:member:r%d' % row, display_name=display, building_ref=S4,
    order_line_ref='ose:seed-eco-home-4:order:final:r%d' % row, product_ref='lumber:softwood:2x12',
    material_ref='wood-softwood', orientation='edge', span_mm=round(feet * FT, 1), span_basis='bought-length-upper-bound',
    span_quote=quote, load_N_per_mm=1.0, load_basis='unit', load_quote='', provenance_id='bld-6',
    notes=_JOIST_NOTE % item)
    for row, feet, item, display, quote in (
        (193, 16, '2x12x16', 'Seed Eco-Home 4 joist, 2x12, at its full bought length (16 ft)',
         'row 193: 2x12x16 | Purpose joists. One house done. | QTY 110'),
        (214, 20, '2x12x20 joists', 'Seed Eco-Home 4 exterior-structure joist, 2x12, at its full bought length (20 ft)',
         'row 214: 2x12x20 joists | Purpose joists | QTY 34'))]


def member_case_pairs(cases):
    """[] when buildings_structure is not enabled on this instance (its class would not exist)."""
    try:
        from polariApiServer.module_gating import module_enabled
        if not module_enabled('buildings_structure'):
            return []
    except Exception:                                       # noqa: BLE001 - gating absent: treat as all modules on
        pass
    import importlib
    try:
        cls = importlib.import_module('buildings_structure.buildings_structure_basis').StructureMemberCase
    except ModuleNotFoundError:                             # the sub-module is not in this checkout: no rows, as when off
        return []
    return [('StructureMemberCase', cls, cases)]


BUILDINGS_HOMES_SEED_PAIRS = [
    ('Building', Building, SEED_HOME_BUILDINGS), ('HomeModel', HomeModel, SEED_HOME_MODELS),
    ('BuildingOrder', BuildingOrder, SEED_HOME_ORDERS), ('BuildingOrderLine', BuildingOrderLine, SEED_HOME_ORDER_LINES),
    ('BuildingCostLine', BuildingCostLine, SEED_HOME_COST_LINES),
    ('BuildingProduct', BuildingProduct, SEED_HOME_PRODUCTS),
] + M.core_pairs(SEED_HOME_MATERIALS, SEED_HOME_MATERIAL_SECTIONS, SEED_HOME_MATERIAL_VALUES) \
  + M.tolerance_pairs(SEED_HOME_PRODUCTS) + member_case_pairs(SEED_HOME_MEMBER_CASES)
