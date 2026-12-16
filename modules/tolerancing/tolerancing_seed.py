"""
@module tolerancing.tolerancing_seed

Seed rows of the tolerancing module (arc gdt): the free standards every rule is cited to, one small WORKED EXAMPLE
(a plate with a datum face, a datum bore and a dowel pin hole, the pin, their fit, a position frame at MMC and a
stack - named 'example:' and not a real part), and the read-only analyses with their run-solutions.
No process capability is seeded: with no measured or cited basis it would be a number from nowhere.
"""
import json

from polariNoCode import graph_builder as gb

from tolerancing.objects.tol._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


_BIS = 'https://law.resource.org/pub/in/bis/S01/'
_ACCESS = ('Indian Standard posted for public access by Public.Resource.Org (law.resource.org); read and cited, '
           'never copied into the repository')


def _src(key, designation, title, identical, superseded, file, sha, size):
    return dict(name='tolsrc:' + key, display_name=designation, designation=designation, title=title,
                identical_with=identical, superseded_by=superseded, url=_BIS + file, sha256=sha, bytes=size,
                fetched='2026-12-15', access_note=_ACCESS, is_prior=True, provenance_id=PROV, notes='')


SEED_SOURCES = [
    _src('is-919-1-1993', 'IS 919-1:1993', 'ISO systems of limits and fits, part 1: bases of tolerances, deviations '
         'and fits', 'ISO 286-1:1988', 'IS 919-1:2014 (= ISO 286-1:2010)', 'is.919.1.1993.pdf',
         '2a12d742462340ebe0aed71964a01824168121aa8c71cd12c84268061fa1f3f1', 2972560),
    _src('is-919-2-1993', 'IS 919-2:1993', 'ISO systems of limits and fits, part 2: tables of standard tolerance '
         'grades and limit deviations for holes and shafts', 'ISO 286-2:1988', '', 'is.919.2.1993.pdf',
         '32d9eb3dc62fcfcee75b6bd83cb84f16e356e0ed8463a47f5452495cae68de56', 4170689),
    _src('is-8000-1-1985', 'IS 8000-1:1985', 'Geometrical tolerancing: tolerancing of form, orientation, location and '
         'run-out', 'ISO 1101:1983', 'IS 8000-1:2019 (= ISO 1101:2017)', 'is.8000.1.1985.pdf',
         '81c6c619a72146f64f236658e556c6d5739473bcfd72054af6361cd80b0872cf', 2341755),
    _src('is-8000-2-1992', 'IS 8000-2:1992', 'Geometrical tolerancing: maximum material principles', 'ISO 2692:1988',
         '', 'is.8000.2.1992.pdf', '9cb7ba6374dce3e618f9e83e523d854e8bb149f81286a015c1d569915c5ab566', 2218324),
    _src('is-8000-3-1992', 'IS 8000-3:1992', 'Geometrical tolerancing: dimensioning and tolerancing of profiles',
         'ISO 1660:1987', 'IS 8000-3:2023 (= ISO 1660:2017)', 'is.8000.3.1992.pdf',
         'ce44305e55b08b27760d248498586f5929f5fe9c52638cffc92fae37a5da771a', 1159524),
    _src('is-8000-4-1976', 'IS 8000-4:1976', 'Geometrical tolerancing: practical examples of indications on drawings',
         '', '', 'is.8000.4.1976.pdf', '77fc2837fad821093c87ec17239c7b04addcfa5fbc38ebd6574863f5685d3efb', 1250647),
]

_EX = dict(is_prior=True, provenance_id=PROV, notes='worked example, not a real part')
SEED_DATUMS = [
    dict(name='example:datum-A', display_name='A - the plate face', letter='A', part_ref='example:plate',
         feature_ref='example:plate-face', datum_kind='plane', **_EX),
    dict(name='example:datum-B', display_name='B - the 22 mm bore axis', letter='B', part_ref='example:plate',
         feature_ref='example:plate-bore', datum_kind='axis', **_EX),
]
SEED_SIZES = [
    dict(name='example:pin-hole', display_name='dowel hole 8 H7', feature_ref='example:plate-pin-hole', kind='hole',
         nominal_mm=8.0, tolerance_class='H7', source_ref='tolsrc:is-919-1-1993', **_EX),
    dict(name='example:pin', display_name='dowel pin 8 g6', feature_ref='example:pin', kind='shaft', nominal_mm=8.0,
         tolerance_class='g6', source_ref='tolsrc:is-919-1-1993', **_EX),
    dict(name='example:plate-thickness', display_name='plate thickness 6 +/-0.1', feature_ref='example:plate',
         kind='other', nominal_mm=6.0, upper_dev_um='100', lower_dev_um='-100', **_EX),
]
SEED_FRAMES = [
    dict(name='example:pin-hole-position', display_name='pin hole: position 0.05 dia at MMC to A, B',
         feature_ref='example:plate-pin-hole', characteristic='position', zone_mm='0.05', zone_shape='diameter',
         material_modifier='MMC', datum_refs_json=_j(['example:datum-A', 'example:datum-B']),
         size_ref='example:pin-hole', source_ref='tolsrc:is-8000-2-1992', **_EX),
    dict(name='example:plate-face-flatness', display_name='plate face: flatness 0.02', feature_ref='example:plate-face',
         characteristic='flatness', zone_mm='0.02', zone_shape='width', source_ref='tolsrc:is-8000-1-1985', **_EX),
]
SEED_FITS = [
    dict(name='example:pin-fit', display_name='dowel pin in its hole, 8 H7/g6', hole_ref='example:pin-hole',
         shaft_ref='example:pin', intent='clearance', **_EX),
]
SEED_STACKS = [
    dict(name='example:pin-protrusion', display_name='pin protrusion above the plate face',
         from_datum_ref='example:datum-A', method='worst-case',
         links_json=_j([{'ref': 'pin length 10 +/-0.05', 'sign': 1, 'nominal_mm': 10, 'plus_mm': 0.05, 'minus_mm': 0.05},
                        {'ref': 'plate thickness', 'sign': -1, 'size_ref': 'example:plate-thickness'}]),
         requirement_min_mm='3.8', requirement_max_mm='4.2', **_EX),
]

TABLES = {'TolSource': SEED_SOURCES, 'TolDatum': SEED_DATUMS, 'TolSizeTolerance': SEED_SIZES,
          'TolFeatureControl': SEED_FRAMES, 'TolFit': SEED_FITS, 'TolStack': SEED_STACKS, 'TolProcessCapability': []}

_A = (
    ('gdt-limits', 'tol_limits', {'nominal_mm': 'nominal size in mm', 'tolerance_class': "ISO class, e.g. 'H7', 'g6'"},
     'The two limits of an ISO tolerance class at a size, from the IS 919-1 tables (metric).'),
    ('gdt-fit-check', 'tol_fit_check', {'fit': 'TolFit name', 'hole_class': 'or: hole class', 'shaft_class':
                                        'and shaft class', 'nominal_mm': 'and the nominal size in mm',
                                        'intent': 'clearance / transition / interference'},
     'A fit: smallest and largest clearance, its kind, and the verdict against its intent and requirement.'),
    ('gdt-frame-check', 'tol_frame_check', {'frame': 'TolFeatureControl name'},
     'One feature control frame: well formed for its characteristic (IS 8000-1), datums resolve, virtual size at MMC / '
     'LMC (IS 8000-2).'),
    ('gdt-bonus', 'tol_bonus', {'frame': 'TolFeatureControl name', 'actual_mm': 'measured size of the feature'},
     'The geometrical zone allowed at a measured size: the bonus of the maximum material principle.'),
    ('gdt-stack-check', 'tol_stack_check', {'stack': 'TolStack name'},
     'A dimension chain from a datum: worst case and RSS against its requirement.'),
    ('gdt-sources', 'tol_sources', {}, 'The free standards every rule is cited to, with checksums.'),
    ('gdt-formula-crosscheck', 'tol_formula_crosscheck', {},
     'IS 919-1 Annex A formulae against its published tables: how many agree, and where they do not.'),
)
SEED_GDT_ANALYSES = [dict(name=n, domain='tolerancing', callable_ref='tolerancing.custom.tol_checks:' + fn,
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc gdt', _converge=('callable_ref', 'description', 'params_json'))
                     for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('gdt-', 'gdt-run-', 1)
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
            'category': '', '_converge': ('definition', 'contract_json')}


SEED_GDT_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    import tolerancing.tolerancing_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return ([(c, getattr(b, c), rows) for c, rows in TABLES.items() if rows]
            + [('AnalysisDefinition', AnalysisDefinition, SEED_GDT_ANALYSES),
               ('SolutionDefinition', SolutionDefinition, SEED_GDT_SOLUTIONS)])


TOLERANCING_SEED_PAIRS = _pairs()
