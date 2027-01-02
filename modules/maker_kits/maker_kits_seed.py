"""
@module maker_kits.maker_kits_seed

Seed rows of maker_kits (arc kit-1): the analyses with one-node solutions and the Maker Kits page. Kits are derived
by the user (maker-kit-derive); none are seeded.
"""
import json
import os

from polariNoCode import graph_builder as gb

from maker_kits.custom.shared_features import FEATURES as SHARED_FEATURES
from maker_kits.custom.kit_handlers import GRIP_OPTIONS, HANDLERS, NOTES, fits
from maker_kits.custom.kit_storage import KNOB_BASIS, KNOBS as STORAGE_KNOBS, VERSION as KST
from maker_kits.custom.arm_pose_knobs import BASIS as ARM_POSE_BASIS, KNOBS as ARM_POSE_KNOBS
from maker_kits.objects.kit._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


_STORE_PARAMS = {
        'parts_list': 'a KitPartsList by name, e.g. voron-0.2', 'parts_json': 'or the parts themselves, JSON as in KitPartsList.parts_json',
        'kits': 'how many products the store holds parts for (default 1)',
        'products_json': 'several products in one store, JSON [{name, parts_list | parts, kits, product, order}]; equal parts become one stock',
        'form': 'auto (default) | kit: boxes a person carries | bench: drawers under the top the thing is put together on',
        'arrangement': 'auto (default) | part kits: a lift-out tray for each section | by need | mixed',
        'arms': 'robot arms on the bench top (default 0)', 'arm': 'which: openarm-own-a (default, our own drives, four joints) | openarm-own-b7 | openarm-published | so-arm-102 | openmanipulator-x',
        'robot_ready': 'for how many of the products every small part lies in a place of its own with a grip, in trays by shelving-part-trays (default 1 with an arm, else 0); the rest stays poured',
        'cradle': 'yes: the bench gets a bay without a cabinet, open at the top, for the cradle that turns the half-made product over (KitPartsList.turning_json)',
        'trays_made': 'laser (default): trays for a robot from plywood layers | printed',
        'access': 'who must get hold of every larger part: hand | gripper | both; they are then piled, in lanes, lying, on edge or standing, whichever keeps all in reach and stacks lowest (left out: piled tight, not judged)',
        'carriage': 'a KitArmCarriage by name: the arm that fetches rides on it, and the best benches are judged by its real poses (needs arms; access is then gripper unless both is said)',
        'top_use': 'workspace: the product is put together on its top (default for a bench) | storage only',
        'tray_place': 'a KitTrayPlace by name: the one marked place on the top where trays are set, by a person or a gantry (default: the row marked so, when the top is the workspace)',
        'handover': 'how what is taken out comes to where it is put together: the gantry sets trays on the top (found by itself when the carriage does) | on the same top | a person carries it | a machine carries it (left out: recorded as not settled)',
        'assembly_ref': 'the assembly plan or simulation that starts from what this store hands out (left out: recorded that there is none)',
        'rank': 'cost (default) | retrieval: fewest drawers opened for a build',
        'product_json': 'JSON {size_mm: [wide, deep, high]} of the finished thing, for a bench', 'materials_json': 'JSON list of plywood, steel (default both)',
        'knobs_json': 'JSON of any knob of KitStorageKnobs to use other than the row says'}
_KEEP_PARAMS = {'title': 'the name the store is kept under', **_STORE_PARAMS}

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
    ('kit-storage-search', 'kit_storage:storage_search', _STORE_PARAMS,
     'From any parts list and a spec to the drawers that hold it: every part gets a place, every drawer a floor thick enough, the whole a form (carried kit or bench), material, cost of sheet and '
     'the drawers opened for one build. Hard limits refuse, with reasons; the rest is ranked. A model: nothing built yet.'),
    ('kit-storage-keep', 'kit_storage_keep:keep', _KEEP_PARAMS,
     'kit-storage-search under a title, its answer kept as rows: one KitStorageDesign and a KitStoragePlace for every place a part has. The page Kit Storage reads them.'),
]

SEED_KIT_ANALYSES = [dict(name=n, domain='maker_kits', callable_ref='maker_kits.custom.' + fn, description=d,
                          params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc kit',
                          _converge=('callable_ref', 'description', 'params_json'))
                     for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('maker-kit-', 'maker-kit-run-', 1) if analysis_name.startswith('maker-kit-') else analysis_name.replace('kit-', 'kit-run-', 1)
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



def _parts_list(name, licence):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'parts_lists', name.replace('-', '_').replace('.', '_') + '_parts.json')) as f:
        d = json.load(f)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'parts_lists', name.replace('-', '_').replace('.', '_') + '_shapes.json')) as f:
        shapes = json.load(f)
    return dict(shapes_json=json.dumps(shapes, separators=(',', ':')), name=d['name'], display_name=d['product']['name'], parts_json=_j(d['parts']), product_json=_j(d['product']), order_json=json.dumps(d['order']), order_basis=d['order_basis'],
                left_out_json=json.dumps(d['left_out']), turning_json=json.dumps(d.get('turning') or {}), source=d['source'], licence=licence, is_prior=True, provenance_id='kst-1', notes='sizes measured in the CAD; weights worked out from the material of each part (custom.part_weight); figures only for bought units nobody opens, see weight_from and mass_basis',
                _converge=('display_name', 'parts_json', 'product_json', 'order_json', 'order_basis', 'left_out_json', 'shapes_json', 'turning_json', 'source', 'licence', 'notes'))


#: kst-1: what kit-storage-search reads
SEED_KIT_PARTS_LISTS = [_parts_list('voron-0.2', 'GPL-3.0'), _parts_list('openarm-own-b7', 'CERN-OHL-S-2.0'), _parts_list('openarm-own-a', 'CERN-OHL-S-2.0'), _parts_list('printed-six-drawer-shelf', 'own design'), _parts_list('milo-v2.0', 'GPL-3.0'), _parts_list('voron-2.4-350', 'GPL-3.0'), _parts_list('bill-bootstrap-mill', 'CERN-OHL-S-2.0')]
SEED_KIT_STORAGE_KNOBS = [dict(name='knobs:' + KST, knobs_json=_j(STORAGE_KNOBS), basis_json=_j(KNOB_BASIS), is_prior=True, provenance_id='kst-1', notes=''),
                          dict(name='poses:arm-openarm-a-rods', knobs_json=_j(ARM_POSE_KNOBS), basis_json=_j(ARM_POSE_BASIS), is_prior=True, provenance_id='gan-1', notes='the shape of our four-joint arm for arm_poses, and how finely it is sampled',
                               _converge=('knobs_json', 'basis_json', 'notes'))]
SEED_KIT_SOLUTIONS = [dict(_solution(n, p, d), _converge=('definition', 'contract_json')) for n, fn, p, d in _A]


def _pairs():
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from maker_kits.maker_kits_basis import (KitArmCarriage, KitBenchArm, KitGripOption, KitHandler, KitPartsList, KitSharedFeature, KitSheetMaterial, KitStorageDesign, KitStorageKnobs, KitStoragePlace, KitTrayLoad, KitTrayPlace, MakerKit,
                                             MakerKitContainerPart, MakerKitLine)
    from maker_kits.maker_kits_page import SEED_KITS_PAGE_DISPLAYS
    from maker_kits.maker_kits_storage_seed import ROWS as STORAGE_ROWS
    return [('MakerKit', MakerKit, []), ('MakerKitLine', MakerKitLine, []),
            ('MakerKitContainerPart', MakerKitContainerPart, []),
            ('KitHandler', KitHandler, SEED_KIT_HANDLERS), ('KitGripOption', KitGripOption, SEED_KIT_GRIP_OPTIONS),
            ('KitSharedFeature', KitSharedFeature, SEED_KIT_SHARED_FEATURES),
            ('KitPartsList', KitPartsList, SEED_KIT_PARTS_LISTS), ('KitStorageKnobs', KitStorageKnobs, SEED_KIT_STORAGE_KNOBS),
            *((n, c, [dict(r, is_prior=True, provenance_id='kst-3', _converge=tuple(x for x in r if x != 'name')) for r in STORAGE_ROWS[n]]) for n, c in (('KitSheetMaterial', KitSheetMaterial), ('KitBenchArm', KitBenchArm), ('KitArmCarriage', KitArmCarriage), ('KitTrayPlace', KitTrayPlace))),
            ('KitStorageDesign', KitStorageDesign, []), ('KitStoragePlace', KitStoragePlace, []), ('KitTrayLoad', KitTrayLoad, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_KIT_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_KIT_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_KITS_PAGE_DISPLAYS)]


MAKER_KITS_SEED_PAIRS = _pairs()
