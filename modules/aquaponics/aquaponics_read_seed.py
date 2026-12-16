"""
@module aquaponics.aquaponics_read_seed

The /api/aquaponics/* doors' routes as rows (backend-first, Dustin 2026-12-09/10): one AnalysisDefinition per handler
lifted into custom/<door>_read and one DirectInvocation -> AnalysisCall -> ReturnValue solution each
(`aquaponics-run-read-*`), so a configured page reads `solution:aquaponics-run-read-<x>?name=..` and each door can go once
its frontend callers have moved. Params: the route's path params, the query keys the handler read, and `payload` for a
POST. The pot-flow CAD download is not here: the cpc-4 analysis aquaponics-pot-flow-cad already serves it. Appended to
AQUAPONICS_SEED_PAIRS (pot_flow_analysis_seed).
"""
import json

from polariNoCode import graph_builder as gb

PROV = 'cea-5'

#: (name suffix, callable_ref, params, the door route it answers)
READS = (
    ('atmosphere-get-state', 'aquaponics.custom.atmosphere_read:get_state', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/atmospheres/{name}/state'),
    ('atmosphere-get-exchange', 'aquaponics.custom.atmosphere_read:get_exchange', {'name': 'path param {name} of the door route', 'plant': 'query param ?plant= of the door'},
     'GET /api/aquaponics/atmospheres/{name}/exchange'),
    ('hydraulics-get-capability', 'aquaponics.custom.hydraulics_read:get_capability', {},
     'GET /api/aquaponics/hydraulics/capability'),
    ('hydraulics-get-drains', 'aquaponics.custom.hydraulics_read:get_drains', {'name': 'path param {name} of the door route', 'fidelity': 'query param ?fidelity= of the door', 'soil': 'query param ?soil= of the door', 'water_level_mm': 'query param ?water_level_mm= of the door'},
     'GET /api/aquaponics/pots/{name}/drains'),
    ('hydraulics-post-headfield', 'aquaponics.custom.hydraulics_read:post_headfield', {'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/hydraulics/head-field'),
    ('hydraulics-get-water-slice', 'aquaponics.custom.hydraulics_read:get_water_slice', {'name': 'path param {name} of the door route', 'refine': 'query param ?refine= of the door', 'soil': 'query param ?soil= of the door', 'waterLevelMm': 'query param ?waterLevelMm= of the door'},
     'GET /api/aquaponics/pots/{name}/water-slice'),
    ('light-field-get-light-absorption', 'aquaponics.custom.light_field_read:get_light_absorption', {'name': 'path param {name} of the door route', 'lightSource': 'query param ?lightSource= of the door'},
     'GET /api/aquaponics/plantings/{name}/light-absorption'),
    ('light-field-get-ppfd', 'aquaponics.custom.light_field_read:get_ppfd', {'name': 'path param {name} of the door route', 'intensityWm2': 'query param ?intensityWm2= of the door'},
     'GET /api/aquaponics/light-spectra/{name}/ppfd'),
    ('media-get-analyze', 'aquaponics.custom.media_read:get_analyze', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/nutrient-profiles/{name}/analyze'),
    ('media-get-soil', 'aquaponics.custom.media_read:get_soil', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/soils/{name}/capacity'),
    ('media-get-water', 'aquaponics.custom.media_read:get_water', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/waters/{name}/summary'),
    ('plant-get-plants', 'aquaponics.custom.plant_read:get_plants', {},
     'GET /api/aquaponics/plants'),
    ('plant-get-capture', 'aquaponics.custom.plant_read:get_capture', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/plants/{name}/capture'),
    ('plant-get-budget', 'aquaponics.custom.plant_read:get_budget', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/plants/{name}/budget'),
    ('plant-growth-normalized-get-free-soil', 'aquaponics.custom.plant_growth_normalized_read:get_free_soil', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/plants/{name}/free-soil-constants'),
    ('plant-growth-normalized-get-constrained', 'aquaponics.custom.plant_growth_normalized_read:get_constrained', {'name': 'path param {name} of the door route', 'plant_name': 'path param {plant_name} of the door route'},
     'GET /api/aquaponics/pots/{name}/plants/{plant_name}/constrained-limits'),
    ('plant-growth-normalized-get-planting', 'aquaponics.custom.plant_growth_normalized_read:get_planting', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/plantings/{name}'),
    ('plant-growth-normalized-post-advance', 'aquaponics.custom.plant_growth_normalized_read:post_advance', {'name': 'path param {name} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/plantings/{name}/advance'),
    ('plant-growth-normalized-get-skeleton', 'aquaponics.custom.plant_growth_normalized_read:get_skeleton', {'name': 'path param {name} of the door route', 'maxBones': 'query param ?maxBones= of the door', 'maxGenerations': 'query param ?maxGenerations= of the door'},
     'GET /api/aquaponics/plantings/{name}/skeleton'),
    ('plant-growth-normalized-get-stress', 'aquaponics.custom.plant_growth_normalized_read:get_stress', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/plantings/{name}/stress'),
    ('plant-growth-normalized-get-sweep', 'aquaponics.custom.plant_growth_normalized_read:get_sweep', {'name': 'path param {name} of the door route', 'steps': 'query param ?steps= of the door'},
     'GET /api/aquaponics/stress-curves/{name}/sweep'),
    ('plant-growth-simplified-post-grow', 'aquaponics.custom.plant_growth_simplified_read:post_grow', {'name': 'path param {name} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/plants/{name}/grow'),
    ('plant-growth-simplified-get-interactions', 'aquaponics.custom.plant_growth_simplified_read:get_interactions', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/plants/{name}/interactions'),
    ('pot-get-pots', 'aquaponics.custom.pot_read:get_pots', {},
     'GET /api/aquaponics/pots'),
    ('pot-get-validate', 'aquaponics.custom.pot_read:get_validate', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/pots/{name}/validate'),
    ('pot-post-generate', 'aquaponics.custom.pot_read:post_generate', {'name': 'path param {name} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/pots/{name}/generate-holes'),
    ('pot-flow-get-scenarios', 'aquaponics.custom.pot_flow_read:get_scenarios', {},
     'GET /api/aquaponics/pot-flow/scenarios'),
    ('pot-flow-get-variants', 'aquaponics.custom.pot_flow_read:get_variants', {},
     'GET /api/aquaponics/pot-flow/variants'),
    ('pot-flow-post-geometry', 'aquaponics.custom.pot_flow_read:post_geometry', {'name': 'path param {name} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/pot-flow/variants/{name}/geometry'),
    ('pot-flow-get-assembly', 'aquaponics.custom.pot_flow_read:get_assembly', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/pot-flow/variants/{name}'),
    ('pot-flow-post-assembly', 'aquaponics.custom.pot_flow_read:post_assembly', {'name': 'path param {name} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/pot-flow/variants/{name}'),
    ('pot-flow-post-bench', 'aquaponics.custom.pot_flow_read:post_bench', {'name': 'path param {name} of the door route', 'key': 'path param {key} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/pot-flow/variants/{name}/bench/{key}'),
    ('pot-flow-post-soil-pulse', 'aquaponics.custom.pot_flow_read:post_soil_pulse', {'name': 'path param {name} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/pot-flow/variants/{name}/soil-pulse'),
    ('pot-flow-post-simulate', 'aquaponics.custom.pot_flow_read:post_simulate', {'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/pot-flow/simulate'),
    ('pot-flow-post-compare', 'aquaponics.custom.pot_flow_read:post_compare', {'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/pot-flow/compare'),
    ('pot-system-get-systems', 'aquaponics.custom.pot_system_read:get_systems', {},
     'GET /api/aquaponics/systems'),
    ('pot-system-get-survival', 'aquaponics.custom.pot_system_read:get_survival', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/systems/{name}/survival'),
    ('pot-system-post-impact', 'aquaponics.custom.pot_system_read:post_impact', {'name': 'path param {name} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/systems/{name}/impact'),
    ('pot-system-get-impact', 'aquaponics.custom.pot_system_read:get_impact', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/systems/{name}/impact'),
    ('vermicompost-get-release', 'aquaponics.custom.vermicompost_read:get_release', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/compost-bins/{name}/release'),
    ('vermicompost-post-simulate', 'aquaponics.custom.vermicompost_read:post_simulate', {'name': 'path param {name} of the door route', 'payload': 'the POST body (JSON object)'},
     'POST /api/aquaponics/compost-loops/{name}/simulate'),
    ('vermicompost-get-compare', 'aquaponics.custom.vermicompost_read:get_compare', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/compost-loops/{name}/compare-modes'),
    ('vermicompost-get-enriched', 'aquaponics.custom.vermicompost_read:get_enriched', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/compost-loops/{name}/enriched-water'),
    ('water-batch-get-active', 'aquaponics.custom.water_batch_read:get_active', {'name': 'path param {name} of the door route', 'elapsedDays': 'query param ?elapsedDays= of the door'},
     'GET /api/aquaponics/water-batches/{name}/active'),
    ('water-batch-get-nutrient-availability', 'aquaponics.custom.water_batch_read:get_nutrient_availability', {'name': 'path param {name} of the door route'},
     'GET /api/aquaponics/plantings/{name}/nutrient-availability'),
    ('water-level-get-water-level', 'aquaponics.custom.water_level_read:get_water_level', {'name': 'path param {name} of the door route', 'hours': 'query param ?hours= of the door', 'sampleHours': 'query param ?sampleHours= of the door'},
     'GET /api/aquaponics/plantings/{name}/water-level'),
)

SEED_AQUAPONICS_READ_ANALYSES, SEED_AQUAPONICS_READ_SOLUTIONS = [], []
for _suffix, _ref, _params, _route in READS:
    _name = 'aquaponics-read-' + _suffix
    _desc = 'What %s answered (%s); a refusal carries http_status.' % (_route, _ref)
    SEED_AQUAPONICS_READ_ANALYSES.append(dict(
        name=_name, domain='aquaponics', callable_ref=_ref, description=_desc,
        params_json=json.dumps(_params), enabled=True, is_prior=True, provenance_id=PROV,
        notes='the /api/aquaponics door route, as a row (backend-first, 2026-12-10)'))
    _sol = 'aquaponics-run-read-' + _suffix
    _graph = gb.solution(_sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                         gb.node('Call', 'AnalysisCall', {'analysis': _name,
                                                          'params': {p: gb.var_src(p) for p in _params},
                                                          'resultVariable': 'result'}, outs=[['Return']]),
                         gb.ret('Return', 'result'))
    SEED_AQUAPONICS_READ_SOLUTIONS.append(dict(
        name=_sol, function_name=_sol.replace('-', '_'), target_runtime='python_backend', definition=json.dumps(_graph),
        category='', contract_json=json.dumps({
            'description': _desc,
            'inputs': [{'name': p, 'required': False, 'description': d} for p, d in _params.items()],
            'returns': [{'name': 'result', 'description': 'what the door answered'}],
            'executionRights': 'invoker'})))


def read_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_AQUAPONICS_READ_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_AQUAPONICS_READ_SOLUTIONS)]
