"""
@module shelving.shelving_seed

The shelving analyses as runnable solutions (Dustin 2026-11-29: "make a module for shelving specifically that stores
that data"). Each runs mech's analyses BY NAME (call_analysis) and keeps their results as shelving rows
(custom/shelving_records):

  shelving-design-record -> shelving-run-design-record     ShelvingDesign + ShelvingInterior
  shelving-load-study -> shelving-run-load-study           ShelvingLoadCheck + ShelvingOptionStudy + ShelvingOptionResult
  shelving-stowage-record -> shelving-run-stowage-record   ShelvingStowageResult
  shelving-cost-record -> shelving-run-cost-record         ShelvingCostResult
  shelving-evaluate -> shelving-run-evaluate               all of the above for one design

No rows are seeded besides the analyses and solutions: the analyses write the rows.

@consumers polari-app.json seedPairs, polariServer seed pass (gated on the module), shelving.shelving_selftest
"""
import json

from polariNoCode import graph_builder as gb

_OPS = (
    ('shelving-design-record', 'shelving.custom.shelving_records:design_record',
     {'design': 'design id (default <kind>-<corner>)', 'generator': "cubby | shelf-unit (mech-parametric-assembly)",
      'parameters_json': 'JSON generator parameters', 'assembly': 'or: an existing generated MechAssembly name',
      'profile': 'AccessProfile for the counts (mech-bom-cost / manufacturing report)'},
     'Run (or re-read) one cubby / shelf-unit design through mech-parametric-assembly and keep it: a ShelvingDesign '
     'row (parameters, assembly, counts, printed mass and volume) and one ShelvingInterior row per space (opening, '
     'clear box, well, volumes, bounding bodies), keyed by revision.'),
    ('shelving-load-study', 'shelving.custom.shelving_records:load_study',
     {'design_ref': 'ShelvingDesign name', 'panel': "panel (default 'bottom' / the first tile)",
      'load_kg': 'uniform load for the check row', 'masses_kg_json': 'JSON loads for the sag column',
      'capability': 'ManufacturingCapability the rails are printed on (for the hybrid ladder)'},
     'The floor panel of one design: mech-panel-load-check, mech-panel-option-study and mech-panel-hybrid-ladder, kept '
     'as a ShelvingLoadCheck, a ShelvingOptionStudy and one ShelvingOptionResult per option or ladder step (options '
     'the core cannot evaluate are kept with their missing values named).'),
    ('shelving-stowage-record', 'shelving.custom.shelving_records:stowage_record',
     {'design_ref': 'ShelvingDesign name', 'item_json': 'JSON {name, l_mm, w_mm, h_mm, mass_g, upright_only} (input)',
      'panel': 'floor panel (default as mech-stowage-count)'},
     'How many of one item fit in one design (mech-stowage-count), with the floor check and the safe count, kept as a '
     'ShelvingStowageResult.'),
    ('shelving-cost-record', 'shelving.custom.shelving_records:cost_record',
     {'design_ref': 'ShelvingDesign name', 'profile': 'AccessProfile for the manufacturing report',
      'currency': 'only this currency', 'infill_fraction': 'knob (default 1.0 solid)',
      'waste_fraction': 'knob (default 0)', 'rate_g_per_h_json': 'JSON {material: g/h} knob for print hours'},
     'The raw material cost of one design (mech-bom-cost), one ShelvingCostResult per currency: printed and bought '
     'cost, consumed and purchase totals, grade, unpriced lines, the PriceCitation rows used with their dates, print '
     'hours (a separate account) or the gap.'),
    ('shelving-evaluate', 'shelving.custom.shelving_records:evaluate',
     {'design': 'design id', 'generator': 'cubby | shelf-unit', 'parameters_json': 'JSON generator parameters',
      'assembly': 'or an existing generated MechAssembly', 'profile': 'AccessProfile',
      'capability': 'ManufacturingCapability for the ladder', 'items_json': 'JSON list of items (inputs)',
      'panel': 'floor panel', 'masses_kg_json': 'JSON loads (default: the stowage totals)',
      'rate_g_per_h_json': 'JSON print-rate knob'},
     'Everything for one design: the design and interior rows, the cost rows, a stowage row per item and the load '
     'study rows; returns the row names.'),
)

SEED_SHELVING_ANALYSES = [dict(
    name=n, domain='shelving', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True,
    is_prior=False, provenance_id='shelving',
    notes='Dustin 2026-11-29: a module for shelving that stores the cubby / shelf-unit results; runs mech by name.')
    for n, ref, p, d in _OPS]


def _solution(analysis_name, params, description):
    """DirectInvocation -> AnalysisCall -> ReturnValue (the same shape mech's analyses use)."""
    name = analysis_name.replace('shelving-', 'shelving-run-')
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({
                'description': description,
                'inputs': [{'name': p, 'required': False, 'description': meaning} for p, meaning in params.items()],
                'returns': [{'name': 'result', 'description': 'the analysis dict (ok, row names, _analysis provenance)'}],
                'executionRights': 'invoker'}),
            'category': ''}


SEED_SHELVING_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def shelving_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from shelving import shelving_basis as b
    pairs = [('AnalysisDefinition', AnalysisDefinition, [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_SHELVING_ANALYSES]),
             ('SolutionDefinition', SolutionDefinition, [dict(r, _converge=('definition', 'contract_json')) for r in SEED_SHELVING_SOLUTIONS])] + [
        (c, getattr(b, c), []) for c in SHELVING_CLASSES]
    # Gridfinity (shelving_gridfinity_seed): its analysis appended to the existing entries, its 2 classes as new ones
    from shelving.shelving_gridfinity_seed import shelving_gridfinity_seed_pairs
    # Scenarios (shelving_scenario_seed): shelving-design-for-scenario + ShelvingScenario, appended the same way
    from shelving.shelving_scenario_seed import shelving_scenario_seed_pairs
    # Printed stand-ins for real building systems and the real partners they owe
    from shelving.shelving_emulation_seed import shelving_emulation_seed_pairs
    # Structural Shelving: case studies, test pieces, search ranges and their page
    from shelving.structural_shelving_seed import structural_shelving_seed_pairs
    for cname, cls, rows in shelving_gridfinity_seed_pairs() + shelving_scenario_seed_pairs() + shelving_emulation_seed_pairs() + structural_shelving_seed_pairs():
        hit = [k for k, e in enumerate(pairs) if e[0] == cname]
        if hit:
            pairs[hit[-1]] = (cname, pairs[hit[-1]][1], list(pairs[hit[-1]][2]) + list(rows))
        else:
            pairs.append((cname, cls, list(rows)))
    return pairs


SHELVING_CLASSES = ('ShelvingDesign', 'ShelvingInterior', 'ShelvingLoadCheck', 'ShelvingOptionStudy',
                    'ShelvingOptionResult', 'ShelvingStowageResult', 'ShelvingCostResult')


class _LazySeedPairs(list):
    def _fill(self):
        if not list.__len__(self):
            self.extend(shelving_seed_pairs())

    def __iter__(self):
        self._fill(); return list.__iter__(self)

    def __len__(self):
        self._fill(); return list.__len__(self)


SHELVING_SEED_PAIRS = _LazySeedPairs()
