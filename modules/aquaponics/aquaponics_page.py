"""
@module aquaponics.aquaponics_page

Seeds: the aquaponics-pot-shape phase 2 DisplayDefinition PAGE (the
materials-science page pattern — isPage + pageRoute + a hosted
registered component):

  /display/pot-geometry — edit demo-herb-pot's wall/base thickness,
                          overall size, and per-hole diameter/
                          elevation/azimuth/bore-angle. CRUDE PUT on
                          the durable PotDefinition/PotHole rows,
                          validated before/after, then re-derives the
                          math-shape render via POST /api/shapes/
                          from-pot/{name} — PLUS a bare sim-space-viewer
                          panel next to it so the re-derived scene is
                          actually visible on the page (2026-07-13: the
                          editor alone renders nothing, it only tells
                          the backend to re-derive and invalidates the
                          frontend mesh cache; something has to display
                          the scene it invalidated).

The editor component reads/writes live rows itself — this seed carries
only the page wiring, no data. Both items default to demo-herb-pot /
demo-herb-pot-viz (the reference pot + its scene); repoint either by
editing this Display or authoring a new one. The viewer is NOT wired
to follow the editor's potName dynamically — if you point the editor
at a different pot, update the viewer's simSpaceName to match
(<pot-name>-viz, per mathshapes.custom.pot_scene.ensure_pot_viz_scene).
"""

import json



# cpc-4 (Dustin 2026-12-08: "convert the bespoke pages"): /display/pot-flow as a CONFIGURED page. It replaces the hand-built
# `pot-flow-study` component (never on the Angular dev) with generic tables over the aquaponics-run-pot-flow-* solutions
# (pot_flow_analysis_seed) - same models, same inputs, no page component.
from polariApiServer.module_pages_seed import _page, _row, _tab, _table  # noqa: E402

_RUN = 'solution:aquaponics-run-pot-flow-'


def _act(solution, label, inputs, download=False, then_scope=None):
    a = {'label': label, 'method': 'POST', 'path': '/executeSolutionStepped',
         'body_template': {'solutionName': solution, 'inputParams': inputs, 'targetRuntime': 'python_backend'}}
    if download:
        a['then_download'] = True
    if then_scope:
        a['then_scope'] = then_scope
    return a


_CANDIDATE_BUTTONS = [
    _act('aquaponics-run-pot-flow-cad', 'Download CAD', {'variant': '{variant}', 'knobs': '{knobs}'}, download=True),
    _act('aquaponics-run-pot-flow-assembly', 'Download assembly', {'variant': '{variant}', 'knobs': '{knobs}'}, download=True),
    _act('aquaponics-run-pot-flow-to-bench', 'Save to bench',
         {'variant': '{variant}', 'knobs': '{knobs}', 'key': 'potflow-{variant}-r{rank}'},
         then_scope={'key': 'design', 'from': 'design'}),
]

_TOWER = _tab('tower', 'Tower study', [
    _row(0, [_table('pf-scenarios', 0, 12, 'Tower scenarios - click one to rank its candidates', 'PotFlowScenario',
                    columns='name,display_name,objective', select_field='name', select_scope='scenario',
                    selected_value='{scope:scenario}',
                    description='One row = one saved planting (tiers, hours, plants) with the pot candidates to compare.')]),
    _row(1, [_table('pf-ranked', 0, 12, 'Candidates, best first - click one for its tiers', '',
                    columns='rank,variant,knobs,plants,worst_water,worst_nutrient,catch_l',
                    column_formats='worst_water:percent,worst_nutrient:percent,catch_l:fixed:2',
                    data_path=_RUN + 'compare?scenario={scope:scenario}#ranked', select_field='rank',
                    select_scope='rank', selected_value='{scope:rank}', empty_text='Pick a scenario above.',
                    row_actions=_CANDIDATE_BUTTONS,
                    description='worst_water / worst_nutrient = the lowest share of plant demand served on any tier; '
                                'catch_l = drainage not returned (L). Well-mixed root and sump volumes - an estimate.')]),
    _row(2, [_table('pf-tiers', 0, 12, 'The picked candidate by tier', '',
                    columns='tier,plant,water_served,overflow_l,nutrient_served',
                    column_formats='water_served:percent,overflow_l:fixed:2',
                    data_path=_RUN + 'compare?scenario={scope:scenario}&rank={scope:rank}#tiers',
                    empty_text='Pick a candidate above.')]),
], description='Rank tower candidates by the water and dissolved nutrient each tier receives.')

_WETTING = _tab('wetting', 'Soil wetting', [
    _row(0, [_table('pf-variants', 0, 12, 'Pot variants - click a bottom-feed or aqueduct variant', '',
                    columns='name,title,root_feed,hydraulic_model', data_path=_RUN + 'variants#variants',
                    select_field='name', select_scope='variant', selected_value='{scope:variant}',
                    row_actions=[_act('aquaponics-run-pot-flow-cad', 'Download CAD', {'variant': '{name}'}, download=True),
                                 _act('aquaponics-run-pot-flow-to-bench', 'Save to bench',
                                      {'variant': '{name}', 'key': 'potflow-{name}'})],
                    description='hydraulic_model = which flow study applies (bottom-feed and aqueduct have a soil-wetting run).')]),
    _row(1, [_table('pf-pulse', 0, 12, 'Soil wetting after one dose', '',
                    columns='hours,soil_gain_ml,saturated_soil_ml,remaining_dose_ml,outlet_ml',
                    column_formats='hours:fixed:2,soil_gain_ml:fixed:1,saturated_soil_ml:fixed:1,remaining_dose_ml:fixed:1,outlet_ml:fixed:1',
                    data_path=_RUN + 'soil-pulse?variant={scope:variant}#samples', empty_text='Pick a variant above.',
                    description='Illustrative retention parameters (coir-perlite mix, not measured). Saturation is '
                                'averaged across each horizontal soil layer.')]),
])

POT_FLOW_PAGE = [_page('pot-flow', 'pot-flow', 'Compare planted tower scenarios, simulate soil wetting, and send a pot '
                       'to the Assembly Bench.', 'PotFlowVariant', [], title='Pot and tower studies',
                       tabs=[_TOWER, _WETTING])]


SEED_AQUAPONICS_PAGE_DISPLAYS = [
    {
        'name': 'pot-geometry',
        'description': (
            'Edit an aqp-1 self-watering pot: wall/base thickness, '
            'overall size, and per-hole diameter/elevation/azimuth/'
            'bore-angle. Every edit is validated against the gravity '
            'self-watering invariant before and after, then re-derives '
            'the math-defined render (aquaponics-pot-shape phase 2).'
        ),
        'source_class': 'PotDefinition',
        'isPage': True,
        'pageRoute': 'pot-geometry',
        'linkedSolutions': '[]',
        'definition': json.dumps({'rows': [{
            'index': 0, 'rowSegments': 12, 'minRowHeight': 480,
            'maxRowHeight': 0, 'autoHeight': True, 'cssClass': '',
            'items': [
                {
                    'id': 'pot-geometry-item', 'index': 0,
                    'type': 'component', 'rowSegmentsUsed': 5,
                    'gridColumnStart': None,
                    'title': 'Pot geometry — demo-herb-pot',
                    'visible': True, 'collapsed': False, 'cssClass': '',
                    'componentProps': {
                        'componentName': 'pot-geometry-editor',
                        'inputs': {'potName': 'demo-herb-pot'},
                    },
                    'item': None, 'nestedRows': [],
                },
                {
                    'id': 'pot-geometry-scene-item', 'index': 1,
                    'type': 'component', 'rowSegmentsUsed': 7,
                    'gridColumnStart': None,
                    'title': 'Rendered scene',
                    'visible': True, 'collapsed': False, 'cssClass': '',
                    'componentProps': {
                        'componentName': 'sim-space-viewer',
                        'inputs': {'simSpaceName': 'demo-herb-pot-viz'},
                    },
                    'item': None, 'nestedRows': [],
                },
            ],
        }]}),
    },
    *POT_FLOW_PAGE,
]
