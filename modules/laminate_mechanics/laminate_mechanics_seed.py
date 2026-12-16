"""
@module laminate_mechanics.laminate_mechanics_seed

Seed rows of laminate_mechanics (arc lmc): one worked example (a 3 mm yellow-birch [0/90/0] laminate, its plate and a
bending case) as reference rows, and the read-only analyses with their solutions.

The example ply is clear yellow birch at 12 % MC from the USDA FPL Wood Handbook FPL-GTR-282 (2021) ch. 5 (public
domain), the same values the core material birch-yellow holds: E1 = E_L = 1.10 x the Table 5-3a bending MOE 13 900
MPa (footnote c), E2 = E_T = 0.050 E_L, G12 = G_LT = 0.068 E_L (Table 5-1), v12 = mu_LT 0.451 (Table 5-2).
Allowables from Table 5-3a (12 % MC): compression parallel 56.3 MPa (c1), tension perpendicular 6.3 MPa (t2), shear
parallel 13.0 MPa (s). Not held: tension parallel (not in the table) and compression perpendicular (the table gives a
proportional-limit stress, not a strength): 0, so their margins are unknown.
"""
import json

from polariNoCode import graph_builder as gb

from laminate_mechanics.objects.laminate._shared import PROV

WHB = 'USDA FPL Wood Handbook FPL-GTR-282 (2021) ch. 5'


def _j(x):
    return json.dumps(x, sort_keys=True)


EL = 1.10 * 13900.0
SEED_LAM_MATERIALS_ORTHO = [
    dict(name='lam-mat:birch-yellow-veneer-1mm', e1=EL, e2=0.050 * EL, v12=0.451, g12=0.068 * EL, thickness=1.0,
         t1=0.0, c1=56.3, t2=6.3, c2=0.0, s=13.0, source_material_ref='birch-yellow', source_plane='L-T',
         basis_json=_j(dict(e1='derived: 1.10 x Table 5-3a bending MOE (footnote c)', e2='derived: Table 5-1 E_T/E_L',
                            g12='derived: Table 5-1 G_LT/E_L', v12='cited: Table 5-2 mu_LT',
                            c1='cited: Table 5-3a compression parallel to grain', t2='cited: Table 5-3a tension '
                            'perpendicular to grain', s='cited: Table 5-3a shear parallel to grain',
                            t1='not held: no tension-parallel column', c2='not held: proportional limit only',
                            source=WHB)),
         is_prior=True, provenance_id=PROV,
         notes='clear wood at 12 % MC; real veneer (lathe checks, grain angle, moisture) differs'),
]
SEED_LAM_MATERIALS_ISO = []
SEED_LAM_PROPERTIES = [
    dict(name='lam:birch-0-90-0-3mm', stacking_json=_j([0, 90, 0]),
         plies_json=_j(['lam-mat:birch-yellow-veneer-1mm'] * 3), source_layup_ref='', is_prior=True,
         provenance_id=PROV, notes='worked example: three 1 mm birch veneers, cross-laminated'),
]
SEED_LAM_PLATES = [
    dict(name='lam-plate:birch-0-90-0-300-pinned', property_ref='lam:birch-0-90-0-3mm', a=300.0, b=300.0,
         constraints_json=_j('PINNED'), Nxx=-1.0, Nyy=0.0, Nxy=0.0, m=10, n=10, is_prior=True, provenance_id=PROV,
         notes='unit compression along x: the factor is the critical Nxx in N/mm'),
]
SEED_LAM_CASES = [
    dict(name='lam-case:birch-0-90-0-bend-10', property_ref='lam:birch-0-90-0-3mm', Mxx=10.0, is_prior=True,
         provenance_id=PROV, notes='bending 10 N mm/mm about y (a 3 mm strip): tension-parallel margin is unknown'),
]

_A = (
    ('lmc-laminate-property', 'laminate_property', {'laminate': 'LaminateProperty name'},
     'A laminate\'s A / B / D matrices, symmetry, lamination parameters and effective moduli (composipy).'),
    ('lmc-plate-buckling', 'plate_buckling', {'plate': 'LaminatePlateStructure name'},
     'Linear buckling load factors of a laminate plate (composipy), with a convergence check in the shape-function '
     'counts; > 1 holds the applied loads (no knock-down applied).'),
    ('lmc-strength-case', 'strength_case', {'case': 'LaminateStrengthCase name'},
     'Mid-plane strains, ply stresses and maximum-stress margins for one load case (composipy); margins of '
     'allowables not held are unknown.'),
)
SEED_LMC_ANALYSES = [dict(name=n, domain='laminate_mechanics',
                          callable_ref='laminate_mechanics.custom.composipy_bridge:' + fn, description=d,
                          params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc lmc')
                     for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('lmc-', 'lmc-run-', 1)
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


SEED_LMC_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def tables():
    return {'LaminateOrthotropicMaterial': SEED_LAM_MATERIALS_ORTHO, 'LaminateIsotropicMaterial': SEED_LAM_MATERIALS_ISO,
            'LaminateProperty': SEED_LAM_PROPERTIES, 'LaminatePlateStructure': SEED_LAM_PLATES,
            'LaminateStrengthCase': SEED_LAM_CASES}


# the analysis / solution rows are code-owned: their callable, params and graph converge on a node that already holds
# them (`_converge`, as the motors seeds), so a changed check reaches every node (review 2026-12-15)
def _pairs():
    import laminate_mechanics.laminate_mechanics_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return ([(c, getattr(b, c), rows) for c, rows in tables().items()]
            + [('AnalysisDefinition', AnalysisDefinition,
             [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_LMC_ANALYSES]),
               ('SolutionDefinition', SolutionDefinition,
             [dict(r, _converge=('definition', 'contract_json')) for r in SEED_LMC_SOLUTIONS])])


LAMINATE_MECHANICS_SEED_PAIRS = _pairs()
