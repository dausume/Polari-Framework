"""
@module openmachines.openmachines_rating_samples

mfc-0 (MICROFACTORY_CONFIG_PLAN, D-mfc-2, Dustin 2026-12-23): sample assemblies for the microfactory rating classes. A
part or sub-assembly moved as one piece, up to 1, 5, 10, 25, 50, 75 or 100 kg (100 kg at most). Our own assemblies
have no part above 0.131 kg (the shelf), so the samples come from OSE machines: modules and parts with a STATED mass,
each quoted verbatim, page by page, with the page's last-edited date.

Rules kept here:
  - The mass is the page's own figure. lb converts exactly (1 lb = 0.45359237 kg, openmachines_units.LB); a figure
    with no unit on its page is NOT converted and is not a sample (kept in REJECTED with the reason).
  - A design requirement ("under 25 lbs") is not a mass. A row weight whose per-unit or total status the page
    does not state, with qty > 1, is not a sample.
  - A class's sample is the heaviest stated mass at or under the class; the nearest one above is kept as a
    reference. A class with no sample says so.
  - Licence: every page footer says "Content is available under CreativeCommons by-sa4.0 unless otherwise noted."

Writes nothing; pure data and lookups.
"""
from openmachines.openmachines_units import LB

#: SHELF-level classes (D-mfc-2): what a shelf microfactory may be rated for.
SHELF_CLASSES_KG = (1.0, 5.0, 10.0, 25.0, 50.0, 75.0, 100.0)
#: ARRAY-level classes (D-mfc-3): above 100 kg is too dangerous on a shelving unit, and making a shelf stable for it
#: would push its cost too high, so these belong to non-shelf assembly arrays only.
ARRAY_CLASSES_KG = (150.0, 200.0, 300.0)
#: ARRAY-level GOAL classes (D-mfc-4): a long-term upper boundary, not a near-term target - up to a whole tractor
#: assembled by automation. Basis: LIFETRAC_BRACKET below (a bracket of cited figures, not a computed mass).
ARRAY_GOAL_CLASSES_KG = (500.0, 1000.0, 1500.0)
CLASSES_KG = SHELF_CLASSES_KG + ARRAY_CLASSES_KG + ARRAY_GOAL_CLASSES_KG
SHELF_MAX_KG = SHELF_CLASSES_KG[-1]
RULING = ('D-mfc-2 (Dustin, 2026-12-23): shelf classes 1, 5, 10, 25, 50, 75, 100 kg; D-mfc-3 (Dustin, 2026-12-23): '
          'array-level classes 150, 200, 300 kg - above 100 kg is too dangerous on a shelf and makes shelf '
          'stability too expensive; D-mfc-4 (Dustin, 2026-12-23): array goal classes 500, 1000, 1500 kg - a full '
          'tractor by automation as the higher boundary goal, not realistic short term')
LICENCE = 'CC BY-SA 4.0 (page footer: "Content is available under CreativeCommons by-sa4.0 unless otherwise noted.")'
READ_ON = '2026-12-23'
W = 'https://wiki.opensourceecology.org/wiki/'

PAGES = {
    'mt-bom': (W + 'Microtractor/Bill_of_Materials', 'last edited 20 September 2011', 'table Part | Qty | Weight'),
    'pc2-bom': (W + 'Power_Cube_II_Bill_of_Materials', 'last edited 7 June 2011', 'section "Weight"'),
    'd3d-calc': (W + 'D3D_v20.04_Calculations', 'last edited 7 May 2020', 'section "Bed Weight and Lifting Capacity"'),
    'd3d-design': (W + 'D3D_Printer_Design', 'last edited 8 March 2016 (reached via D3D_Requirements)',
                   'section 8.1 "Weight calculation for steel sheet frame"'),
    'pc-engines': (W + 'OSHW-OSE-Power_Cube-Engine_Options', 'last edited 27 December 2013', 'Options > Engine'),
    'ergonomics': (W + 'Build_Ergonomics', 'last edited 19 December 2023', 'section "Example for Seed Home 2"'),
    'sh2-prod': (W + 'Seed_Home_2_Production', 'last edited 3 March 2026', 'section "Assessment of Weights"'),
    'pc7': (W + 'Power_Cube_VII', 'last edited 5 August 2017 (reached via Powercube_7)', 'section 1.2 "Specifications"'),
    'genealogy': (W + 'LifeTrac_Genealogy', 'last edited 27 August 2026', 'version list (v20.12 check-marked)'),
    'utu': (W + 'Universal_Track_Unit', 'last edited 14 February 2026', ''),
    'v2025': (W + 'Lifetrac_v2025', 'last edited 1 February 2026 (with LifeTrac_v25)', 'design estimate, unbuilt'),
    'micro-pc': (W + 'Micro_Power_Cube', 'last edited 16 February 2022 (reached via Power_Cute)',
                 'section "Marcin Feedback", item 4'),
}


def _s(name, item, machine, page, quote, value, unit, one_piece=True, basis='stated', notes=''):
    kg = value * LB if unit == 'lb' else value if unit == 'kg' else None
    return dict(name=name, item=item, machine=machine, page=page, quote=quote, value=value, unit=unit,
                mass_kg=kg, basis=basis, one_piece=one_piece, notes=notes)


SAMPLES = [
    _s('ose-mass:mt-filter', 'NT filter or SC filter (hydraulic)', 'Microtractor', 'mt-bom',
       'NT filter or SC filter | 1 | 2 lbs', 2.0, 'lb'),
    _s('ose-mass:mt-pump', 'Hydraulic Pump .677 cu in, 10.1 gmp @3600 RPM, 3000 PSI max', 'Microtractor', 'mt-bom',
       'Hydraulic Pump ... | 1 | 9 lbs', 9.0, 'lb'),
    _s('ose-mass:d3d-steel-frame', 'steel sheet frame (2016 design)', 'D3D printer', 'd3d-design',
       '"Resulting total weight of frame/kg" "~ 4.9"', 4.9, 'kg', basis='estimate on the page',
       notes='the page\'s own estimate from "Resulting steel volume/m^3" 0.0006048 x "Density of steel/(kg/m^3)" '
             '~8000 = 4.84 kg; the page reports ~4.9 and does not show how'),
    _s('ose-mass:d3d-bed', 'print bed', 'D3D v20.04', 'd3d-calc', '"Total bed weight: about 12 lb"', 12.0, 'lb',
       basis='approximate on the page'),
    _s('ose-mass:mt-battery', 'Battery', 'Microtractor', 'mt-bom', 'Battery | 1 | 20 lbs', 20.0, 'lb'),
    _s('ose-mass:pc2-motor-mounting', 'motor mounting', 'Power Cube II', 'pc2-bom', '"Motor mounting - 20 lb"',
       20.0, 'lb'),
    _s('ose-mass:mt-valve', '3 spool valve (about 1900-3400 PSI relief setting)', 'Microtractor', 'mt-bom',
       '3 spool valve ... | 1 | 35 lbs', 35.0, 'lb'),
    _s('ose-mass:mt-engine', '17.5 HP gas engine', 'Microtractor', 'mt-bom', '17.5 HP gas engine | 1 | 60 lbs',
       60.0, 'lb'),
    _s('ose-mass:pc2-engine-81', 'engine (lighter of the two stated)', 'Power Cube II', 'pc2-bom',
       '"Engine - 81 lb or 106 lb"', 81.0, 'lb', notes='the page gives two engines; both are kept'),
    _s('ose-mass:pc2-engine-106', 'engine (heavier of the two stated)', 'Power Cube II', 'pc2-bom',
       '"Engine - 81 lb or 106 lb"', 106.0, 'lb', notes='the page gives two engines; both are kept'),
    _s('ose-mass:pc-bs28-actual', '28 HP Briggs & Stratton engine', 'Power Cube', 'pc-engines',
       '"Shipping weight: 100 lbs (in reality: 85 lbs):"', 85.0, 'lb', notes='85 lb is the actual weight; 100 lb '
       'is shipping'),
    _s('ose-mass:sh2-wall-panel-avg', 'wall panel, average of 32', 'Seed Home 2', 'ergonomics',
       '"There are 32 wall panels, on average 157 lb."', 157.0, 'lb',
       notes='an AVERAGE: individual panels are lighter and heavier'),
    _s('ose-mass:pc-cat-diesel', '26.4 HP Cat diesel engine', 'Power Cube option', 'pc-engines',
       '"this 26.4 HP engine weighs 171 lbs dry and without radiator, fan or water"', 171.0, 'lb',
       notes='dry, without radiator, fan or water'),
    _s('ose-mass:pc2-frame', 'frame (one welded piece)', 'Power Cube II', 'pc2-bom', '"Frame - 286 lb"', 286.0, 'lb',
       notes='above the shelf maximum (100 kg): an array-level sample (150 kg class)'),
    _s('ose-mass:pc7-whole', 'Power Cube VII, whole (28 HP Briggs & Stratton)', 'Power Cube VII', 'pc7',
       '"Weight (approximate): 400 lbs"', 400.0, 'lb', basis='approximate on the page',
       notes='a whole module moved as one piece onto a machine; array level (200 kg class)'),
]

REJECTED = [
    dict(item='Seed Home 2 total panel weight', page='sh2-prod',
         quote='"[Total Panel Weight] - 139 for regular and 211 for window:"',
         why='the page states no unit for these figures; not converted, not a sample'),
    dict(item='Micro Power Cube', page='micro-pc', quote='"Weight is under 25 lbs"',
         why='a design requirement in a feedback list, not a stated mass'),
    dict(item='type E coupler half', page='mt-bom', quote='qty 2 | 1 lbs',
         why='qty 2 and the page does not say whether 1 lbs is per unit or the row total (its Total of 251 lbs '
             'only adds up as a row total); not a sample'),
]

#: OSE's own rules for lifting by people (Seed_Home_2_Production, "Production Engineering", item 2). Lifting by
#: HAND, kept for the anyone-can-assemble rule; not a hoist rating.
HUMAN_LIFT = dict(page='sh2-prod', quote='"any part is under 100 lb of weight per person" ... "no more than 150 lb for '
                                         '2 people, in general"',
                  per_person_kg=100 * LB, two_people_kg=150 * LB)


#: The whole-tractor bracket behind the goal classes (2026-12-23). The latest STABLE LifeTrac is v20.12 (the last
#: built version, check-marked on the Genealogy page); its own pages state no mass (specification templates empty,
#: no BOM or cut list), so its mass is BRACKETED from cited figures, never computed here.
LIFETRAC_BRACKET = dict(
    version='v20.12', version_basis=('genealogy', '"v11 - Build during Summer X 2021. Includes work on UTU and UWU."'),
    modules=('v20.12 Module Breakdown (edited 5 Mar 2022)',
             '"Universal Track Unit / Frame / Power Cube / Loader / 3 Point Hitch / Shaft + PTO" - no counts'),
    inputs=[
        dict(what='Universal Track Unit, each', page='utu', quote='"300-600 lb each Universal Track Unit"',
             low_kg=300 * LB, high_kg=600 * LB,
             note='the page builds upon v20.12; it does not state it is v20.12\'s part'),
        dict(what='Power Cube, each', ref='ose-mass:pc7-whole', low_kg=400 * LB, high_kg=400 * LB,
             note='Power Cube VII, approximate; the count on v20.12 is not stated'),
        dict(what='next version (v2025, unbuilt), OSE design estimate', page='v2025',
             quote='"Machine weight is estimated at 800-1,000 kg (1,760-2,200 lbs)"; elsewhere "~1,200 kg (~2,646 lbs)"',
             low_kg=800.0, high_kg=1200.0, note='an estimate on the page, stated two ways; not v20.12 data'),
    ],
    floor_kg=2 * 300 * LB + 400 * LB,
    floor_basis='at least two track units (a tracked machine) plus one Power Cube, before frame, loader and hydraulics',
    reading='about 1000 kg give or take a few hundred: a bracket, not a computed mass',
    to_compute='the v25 CAD (github.com/OpenSourceEcology/LifeTrac, LifeTrac-v25) through the FreeCAD mass path - '
               'a real number, but for the unbuilt v25',
)


def by_class(samples=SAMPLES, classes=CLASSES_KG):
    """-> [{class_kg, sample (heaviest at or under, or None), above (lightest over, or None)}]. Only one-piece items
    with a mass count."""
    pts = [s for s in samples if s['mass_kg'] is not None and s['one_piece']]
    out = []
    for c in classes:
        under = [s for s in pts if s['mass_kg'] <= c]
        over = [s for s in pts if s['mass_kg'] > c]
        out.append(dict(class_kg=c, sample=max(under, key=lambda s: s['mass_kg']) if under else None,
                        above=min(over, key=lambda s: s['mass_kg']) if over else None))
    return out


def class_of(mass_kg, classes=CLASSES_KG):
    """The smallest rating class holding a mass, or None above the largest (or for an unknown mass)."""
    if mass_kg is None:
        return None
    return next((c for c in classes if mass_kg <= c), None)


def level_of(class_kg):
    """'shelf' | 'array' | None: where work of a class may be done."""
    if class_kg is None:
        return None
    return ('shelf' if class_kg in SHELF_CLASSES_KG else 'array' if class_kg in ARRAY_CLASSES_KG
            else 'array-goal' if class_kg in ARRAY_GOAL_CLASSES_KG else None)
