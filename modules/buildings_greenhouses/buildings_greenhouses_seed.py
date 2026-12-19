"""
@module buildings_greenhouses.buildings_greenhouses_seed

bld-4 seeds: OSE's two Aquaponic Greenhouses and its LongPond concept as buildings, what their pages state of them, and
the Modular Greenhouse BOM workbook: its buy list and its module sheets. The workbook's rows are generated from the
fetched file (custom/aquaponic_greenhouse_1_bom.json); nothing in them is typed by hand.
"""
import json
import os

from buildings.buildings_basis import Building, BuildingOrder, BuildingOrderLine, BuildingProduct
from buildings.custom import materials as M
from buildings_greenhouses.buildings_greenhouses_basis import GreenhouseModel, GreenhouseModule

PROV = 'bld-4'
WIKI = 'https://wiki.opensourceecology.org/wiki/'
FT = 304.8                                  # exact: 1 ft = 304.8 mm
G1, G2, LP = 'ose:aquaponic-greenhouse-1', 'ose:aquaponic-greenhouse-2', 'ose:longpond-greenhouse'
P_MAIN = WIKI + 'Aquaponic_Greenhouse (revision 319372)'
P_WORKSHOP = WIKI + 'Aquaponic_Greenhouse_Workshop (revision 249641)'
P_DEV = WIKI + 'Aquaponic_Greenhouse_Development (revision 237836)'
P_REVIEW = WIKI + 'Aquaponic_Greenhouse_2015_Review (revision 168551)'
P_LOG = WIKI + 'Aquaponic_Greenhouse_Log (revision 272556)'
P_CAD = WIKI + 'Aquaponic_Greenhouse_3D_CAD (revision 174928)'
P_LP = WIKI + 'LongPondGreenhouse (revision 148715)'
_Q_HEIGHT = ('Note that this is still Aquaponic Greenhouse 1 - with 7\' tall front to fit an 8\' building. Aquaponic '
             'Greenhouse 2 went to the full 8\' front walls, and made improvements in the design of the wall and roof '
             'modules.')
_Q_CENTERS = ('We went from 4\' centers to 2\' centers for the structural design in 2016 compared to 2015. This is for '
              'easy code compliance. The speculation is that the 2015 version may pass code, but only with engineering '
              'approval.')
_Q_LP = ('This is a concept for a simple greenhouse-like structure that has a long pond inside and is used exclusively '
         'for the production of floating plants such as [[duckweed]] and [[azolla]].')


def _r(**k):
    return dict(k, is_prior=True, provenance_id=PROV)


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'aquaponic_greenhouse_1_bom.json')) as _f:
    _D = json.load(_f)
ORDER = _D['order']['name']

SEED_GREENHOUSE_BUILDINGS = [
    _r(name=G1, display_name='Aquaponic Greenhouse 1', building_kind='greenhouse', project_ref='ose:aquaponic-greenhouse',
       model_name='Aquaponic Greenhouse 1', place='Factor e Farm', build_began='2015',
       status_quote='*[[Aquaponic Greenhouse]] - build from 2015.', source=P_WORKSHOP,
       notes='The place is the heading the build\'s pictures stand under on ' + P_MAIN + ' ("Results" / "Factor e '
             'Farm"). OSE also calls this design the Modular Greenhouse: its page "Aquaponic Greenhouse v2015" '
             'redirects there. No page read states its length, width or floor area.'),
    _r(name=G2, display_name='Aquaponic Greenhouse 2', building_kind='greenhouse', project_ref='ose:aquaponic-greenhouse',
       model_name='Aquaponic Greenhouse 2', place='', build_began='2016',
       status_quote='*[[Aquaponic Greenhouse 2]] - build from 2016.', source=P_WORKSHOP,
       notes='Where it stands is not stated on the pages read. ' + P_LOG + ': "The aquaponic greenhouse II does not '
             'have a separate room. It is also smaller." No size is given. Its documents are in a Drive folder that was '
             'not read.'),
    _r(name=LP, display_name='LongPond Greenhouse', building_kind='greenhouse', project_ref=LP, model_name='', place='',
       build_began='', status_quote=_Q_LP, source=P_LP,
       notes='A concept: the page describes no build.'),
]
SEED_GREENHOUSE_MODELS = [
    _r(name=G1 + ':greenhouse', building_ref=G1, height_kind='front-wall', height_printed='7\'',
       height_low_mm=round(7 * FT, 1), height_high_mm=round(7 * FT, 1), height_stated=True, height_quote=_Q_HEIGHT,
       frame_spacing_printed='4\' centers', frame_spacing_mm=round(4 * FT, 1), frame_spacing_stated=True,
       frame_spacing_quote=_Q_CENTERS, glazing_stated=True,
       glazing_quote='Polycarbonate - like at Menards - [a link whose address names "6mm-twinwall-polycarbonate"] but '
                     'needed longer sheets for the roof, so got them from Regal Plastics in Kansas City. | ' +
                     _D['glazing_actual_order'],
       licence_quote='[[OSHWA]] and [[OSI]] compliant. CC-BY-SA-4.0 International, GPLv3, [[DIN SPEC 3105]].',
       source=P_DEV + '; ' + P_REVIEW + '; ' + P_MAIN,
       notes='Glazing thickness differs by module and between sheets: see the GreenhouseModule rows. The licence line '
             'is from an infobox titled "Aquaponic Greenhouse 1" whose other fields are unfilled template text. A base '
             'plan on ' + P_CAD + ' notes "Actual length is 26 feet to allow for shelves on the East and West Walls, '
             'as well as the 4x8 growing bed on the West side."; that page covers both builds and does not say which '
             'the plan is, so no length is stored. ' + P_LOG + ' holds pond temperatures and heater notes that are '
             'not read into rows.'),
    _r(name=G2 + ':greenhouse', building_ref=G2, height_kind='front-wall', height_printed='8\'',
       height_low_mm=round(8 * FT, 1), height_high_mm=round(8 * FT, 1), height_stated=True, height_quote=_Q_HEIGHT,
       frame_spacing_printed='2\' centers', frame_spacing_mm=round(2 * FT, 1), frame_spacing_stated=True,
       frame_spacing_quote=_Q_CENTERS, source=P_DEV + '; ' + P_REVIEW,
       notes='Glazing, purpose and licence are not stated on the pages read. ' + P_REVIEW + ': "The 2016 version '
             'window opens on a hinge, meaning that you can\'t use the space where the window opens. A sliding window '
             'is better, like in the 2015 version."'),
    _r(name=LP + ':greenhouse', building_ref=LP, height_kind='whole-installation', height_printed='1-2 m',
       height_low_mm=1000.0, height_high_mm=2000.0, height_stated=True,
       height_quote='The installation has a low height (1-2 m), which helps to greatly reduce costs for the structural '
                    'supports.',
       purpose_quote=_Q_LP, source=P_LP,
       notes='No covering is chosen. The page lists what could serve: "Transparent covering/foil (polyethylene, '
             'teflon, polycarbonate, glass…)". No frame spacing, length or width is given.'),
]

SEED_GREENHOUSE_ORDERS = [_r(
    display_name='Modular Greenhouse BOM workbook', building_refs_json=json.dumps([G1]),
    covers_note='The workbook does not name the build. It is the BOM of the Modular Greenhouse, which is what OSE\'s '
                'page "Aquaponic Greenhouse v2015" redirects to, and one of its blocks is headed "ADDED Nov 2". Beside '
                'the greenhouse it lists a chicken coop, material "Used In" the fish ponds, tools, and eight glazing '
                'pieces under "Fac House", which is another building.',
    unit_note='There is no unit column. Most counts are of the item as named (a board, a bucket, a pack). The count '
              'for pile weatherstrip, 624, is feet: the glazing sheet says "1800 ft, need 624 ft". Three lines print '
              'a length or volume in place of a count ("46\'", "5 gl", "1 gl") and are left out. The cost columns hold '
              'bare numbers; the workbook names no currency.',
    notes='Read: the three purchase sheets ("Menards - Delivery", "Menards - Pick-up", "Online Orders"). Printed '
          'totals: ' + '; '.join(_D['totals_printed']) + '. No total for the whole build is printed. Not copied: link '
          'and SKU columns. The module sheets and the glazing table are GreenhouseModule rows. A second sheet OSE '
          'calls "the experimental build cost" was not read.', **_D['order'])]
SEED_GREENHOUSE_ORDER_LINES = [_r(**l) for l in _D['lines']]

_SRC = 'Modular Greenhouse BOM workbook (sha1 %s), sheet "%%s"' % _D['order']['source_sha1'][:10]
_TOP = ('The glazing sheet has two tables. The lower one is kept here. The upper summary counts 19 full-wall panels of '
        '48 x 84 (16 for "Glazed Wall w/ Vent", 3 for "Glazed Wall"), which the lower table does not repeat.')
_MODULE_TEXT = {
    'roof': ('Roof module, glazed, with vent',
             'The two sheets disagree on the main panel: the module sheet lists one "6mm x 48” x 192” polycarbonate '
             'panel" for each module, the glazing table 48"x168". The module sheet names its lumber "SYP #1" and '
             '"SYP #2"; the purchase sheets list the same sizes under "Treated Lumber" with no species. Rows left '
             'out are screws with no amount for one module.'),
    'wall-with-vent': ('Wall module, glazed, with vent', _TOP),
    'glazed-wall': ('Wall module, glazed, fixed', _TOP),
    'door': ('Door module, glazed',
             'The sheet name says 3 doors; the glazing table counts 4 modules and 4 panels. Both are kept. The row '
             'left out is a door handle with no amount.'),
    'triangle': ('Triangle module, glazed', 'The glazing table gives no panel count or total for it.'),
    'plywood-wall': ('Wall module, plywood', 'Not glazed. The row left out is packing tape with no amount.'),
    'glass-window': ('Glass window module', 'No glass size is given in the workbook.'),
    'chicken-coop': ('Chicken coop', 'The sheet name gives no count. It is not part of the glazed structure.'),
}
SEED_GREENHOUSE_MODULES = [_r(display_name=_MODULE_TEXT[m['name'].rsplit(':', 1)[1]][0],
                              source=_SRC % m['module_printed'], notes=_MODULE_TEXT[m['name'].rsplit(':', 1)[1]][1], **m)
                           for m in _D['modules']]

#: the softwood cross-sections the purchase sheets name; furring strips, "Select Lumber" and plywood are not linked
SEED_GREENHOUSE_PRODUCTS = [dict(M.lumber_product(*k)) for k in (
    ('dimension', '2', '4'), ('dimension', '2', '6'), ('dimension', '2', '8'), ('dimension', '2', '12'),
    ('boards', '1', '4'))]
SEED_GREENHOUSE_MATERIALS = [M.softwood_not_specified()]

ROOF_ANALYSIS = 'bld-greenhouse-roof-rafters'
_ROOF_DESC = ('A greenhouse\'s longest named roof lumber against the rafter span tables held (IRC 2012 R802.5.1(1) to '
              '(8)), at its stated frame spacing. Give a Building name, or none for every greenhouse. A spacing the '
              'tables do not list is "not-covered": neither a pass nor a failure. What is not stated is listed as missing.')
SEED_GREENHOUSE_ANALYSES = [dict(
    name=ROOF_ANALYSIS, domain='buildings_greenhouses',
    callable_ref='buildings_greenhouses.custom.roof_check:greenhouse_roof', description=_ROOF_DESC,
    params_json=json.dumps({'building': ''}), enabled=True, is_prior=True, provenance_id=PROV, notes='arc bld, slice bld-4b')]


def _roof_solution():
    """The no-code solution that runs the analysis (as buildings_structure does): the way to ask over the API."""
    from polariNoCode import graph_builder as gb
    name = 'bld-greenhouse-run-roof-rafters'
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': ROOF_ANALYSIS, 'params': {'building': gb.var_src('building')},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({'description': _ROOF_DESC,
                                         'inputs': [{'name': 'building', 'required': False,
                                                     'description': 'Building name of a greenhouse; empty for all'}],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                         'executionRights': 'invoker'}),
            'category': ''}


SEED_GREENHOUSE_SOLUTIONS = [_roof_solution()]


def _analysis_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition,
             [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_GREENHOUSE_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition,
             [dict(r, _converge=('definition', 'contract_json')) for r in SEED_GREENHOUSE_SOLUTIONS])]


BUILDINGS_GREENHOUSES_SEED_PAIRS = [
    ('Building', Building, SEED_GREENHOUSE_BUILDINGS), ('GreenhouseModel', GreenhouseModel, SEED_GREENHOUSE_MODELS),
    ('GreenhouseModule', GreenhouseModule, SEED_GREENHOUSE_MODULES),
    ('BuildingOrder', BuildingOrder, SEED_GREENHOUSE_ORDERS),
    ('BuildingOrderLine', BuildingOrderLine, SEED_GREENHOUSE_ORDER_LINES),
    ('BuildingProduct', BuildingProduct, SEED_GREENHOUSE_PRODUCTS),
] + M.core_pairs(SEED_GREENHOUSE_MATERIALS, [], [])[:1] + _analysis_pairs() + M.tolerance_pairs(SEED_GREENHOUSE_PRODUCTS)
