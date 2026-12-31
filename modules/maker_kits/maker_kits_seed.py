"""
@module maker_kits.maker_kits_seed

Seed rows of maker_kits (arc kit-1): the analyses with one-node solutions and the Maker Kits page. Kits are derived
by the user (maker-kit-derive); none are seeded.
"""
import json

from polariNoCode import graph_builder as gb

from maker_kits.custom.shared_features import FEATURES as SHARED_FEATURES
from maker_kits.custom.kit_handlers import GRIP_OPTIONS, HANDLERS, NOTES, fits
from maker_kits.objects.kit._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


_A = [
    ('maker-kit-derive', 'kit_derive:derive', {
        'title': 'kit title (the kit name is kit:<slug of the title>)',
        'assembly': 'the MechAssembly the kit becomes (a machine or one sub-assembly)',
        'container_design': 'a recorded ShelvingDesign to pack it in (blank = generate a new kit box)',
        'container_generator': 'shelving generator for a new kit box (default cubby)',
        'container_params_json': 'generator parameters for a new kit box, JSON',
        'destination': 'maker | assembly-microfactory', 'parent_kit': 'the kit this is a sub-assembly of (optional)',
        'capability': 'the printer that prints the box and bins, e.g. voron-0.2-fdm',
        'profile': 'whose access profile prices and feasibility use (blank: none, no one\'s access is assumed)',
        'currency': 'price currency (blank = every currency held; never converted)',
        'write': 'yes (default) writes MakerKit + MakerKitLine rows; no = preview'},
     'Derive the maker kit for one assembly: its lines from the bill of materials, each part\'s size, a printed '
     'shelving box with a Gridfinity grid of bins for the parts, cost per currency and print hours.'),
    ('maker-kit-set-status', 'kit_derive:set_status', {
        'kit': 'kit name (kit:...)', 'status': 'planned | kitted | shipped | ingested | assembled'},
     'Move a kit along its life: planned, kitted, shipped, ingested (by an assembly microfactory), assembled.'),
]

SEED_KIT_ANALYSES = [dict(name=n, domain='maker_kits', callable_ref='maker_kits.custom.' + fn, description=d,
                          params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc kit')
                     for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('maker-kit-', 'maker-kit-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': ''}


_HF = ('label', 'kind', 'licence', 'open_by_rule', 'payload_g', 'payload_basis', 'jaw_min_mm', 'jaw_max_mm',
       'jaw_basis', 'finger_mm', 'finger_basis', 'pull_N', 'pull_basis', 'source', 'read_on', 'notes')
#: kit-1e: who handles kit containers, and the grip options; code-owned, so their fields follow the code
SEED_KIT_HANDLERS = [dict(h, is_prior=True, provenance_id='kit-1e', _converge=_HF) for h in HANDLERS]
SEED_KIT_GRIP_OPTIONS = [dict(name=o['name'], label=o['label'], access_mode=o['access_mode'], use=o['use'],
                              dims_json=o['dims_json'], needs_json=_j(o['needs']), handlers_json=_j(fits(o)),
                              basis=o['basis'], status=o['status'], is_prior=True, provenance_id='kit-1e',
                              notes=NOTES,
                              _converge=('label', 'access_mode', 'use', 'dims_json', 'needs_json', 'handlers_json',
                                         'basis', 'status', 'notes'))
                         for o in GRIP_OPTIONS]

#: kit-shared-1 (Dustin 2026-12-30): what can be configured to work for people and robots alike, how and why; code-owned
SEED_KIT_SHARED_FEATURES = [dict(f, _converge=tuple(k for k in f if k not in ('name', 'is_prior', 'provenance_id', 'tried'))) for f in SHARED_FEATURES]

SEED_KIT_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from maker_kits.maker_kits_basis import KitGripOption, KitHandler, KitSharedFeature, MakerKit, MakerKitContainerPart, MakerKitLine
    from maker_kits.maker_kits_page import SEED_KITS_PAGE_DISPLAYS
    return [('MakerKit', MakerKit, []), ('MakerKitLine', MakerKitLine, []),
            ('MakerKitContainerPart', MakerKitContainerPart, []),
            ('KitHandler', KitHandler, SEED_KIT_HANDLERS), ('KitGripOption', KitGripOption, SEED_KIT_GRIP_OPTIONS),
            ('KitSharedFeature', KitSharedFeature, SEED_KIT_SHARED_FEATURES),
            ('AnalysisDefinition', AnalysisDefinition, SEED_KIT_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_KIT_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_KITS_PAGE_DISPLAYS)]


MAKER_KITS_SEED_PAIRS = _pairs()
