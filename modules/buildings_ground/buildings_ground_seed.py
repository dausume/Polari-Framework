"""
@module buildings_ground.buildings_ground_seed

bld-7: the manual the ground formulae are taken from, its worked examples as proofs, and the analyses that answer.

Every number in a proof is the manual's, in the manual's units (ksf, ft, kip/ft3, kips, degrees), from paragraph 4-5
"Examples". The examples say nothing about any building of ours: no soil of any site is held in this module.
"""
import json

from buildings.buildings_basis import BuildingSource
from buildings_ground.buildings_ground_basis import GroundProof  # noqa: F401
from buildings_ground.custom.em1905 import SOURCE
from buildings_ground.objects.ground._shared import PROV

SEED_GROUND_SOURCES = [dict(
    name=SOURCE, display_name='Bearing Capacity of Soils (EM 1110-1-1905)', source_kind='engineering-manual',
    publisher='Department of the Army, U.S. Army Corps of Engineers',
    edition='Engineer Manual 1110-1-1905, 30 October 1992',
    url='https://www.publications.usace.army.mil/Portals/76/Publications/EngineerManuals/EM_1110-1-1905.pdf',
    file_sha1='b27db4697ff7801c1c7c3012a3c36b9080bf8687',
    licence_note='"Approved for public release; distribution is unlimited." A work of the U.S. government. Formulae and '
                 'the numbers of its tables and examples are cited; the file is not copied.',
    what_read='Paragraph 1-2c and 1-2d (depth of failure, Equations 1-4, 1-6, 1-7), paragraph 4-2 with Tables 4-1 to '
              '4-6 (Terzaghi, Meyerhof, Hansen and Vesic models), and paragraph 4-5 examples a, b and c. Equations and '
              'Tables 4-3, 4-5 and 4-6 were read from the page images: they are drawn, not in the text layer.',
    not_read='Table 1-2 (factors of safety), Chapter 2 and 3 (soil exploration and strength), Equations 4-6 and 4-7 '
             '(eccentricity by a reduction factor), paragraphs 4-2f to 4-4 (layered soil, rock, presumptive values, '
             'in situ tests), Chapter 5 (deep foundations), the appendices. Settlement is in another manual, EM 1110-1-1904.',
    is_prior=True, provenance_id=PROV,
    notes='Saved by Dustin on 2026-12-19; the publisher\'s site refused automated download. One printed cell of Table 4-4 '
          '(Hansen N_gamma at 48 deg, 368.88) disagrees with the table\'s own formula (368.67). Example c computes the '
          'depth of the failure zone as 3.00 x 1.73 = 5.2 ft, the figure for 30 deg, although its soil is at 26 deg '
          '(Equation 1-4 gives 4.80 ft).')]

Q_TOL, PART_TOL = 0.01, 0.02
_WHY = ('The manual carries two or three figures through each step (an effective unit weight of 0.0795 is used as 0.08, '
        'a factor of 0.4924 as 0.49), so its printed answer is not the exact value of its own formulae. Declared: the '
        'answer within 1 percent and each printed intermediate number within 2 percent. The largest differences found '
        'are 0.6 percent and 1.6 percent.')
_B = dict(phi=30, c=0, B=3, W=6, D=2, gamma_D=0.120, gamma_H=0.130, Q=10, T=2, water_depth=3)
_C = dict(phi=26, c=0, B=3, W=5, D=2.26, gamma_D=0.120, gamma_H=0.130, Q=10, M_B=5, M_W=10, slope=15, tilt=5,
          water_depth=3.39)
_C_SLIP = ('The manual takes H = 3.00 x 1.73 = 5.2 ft, the figure for phi = 30 deg, at phi = 26 deg, where its Equation '
           '1-4 gives 4.80 ft; H is therefore not compared. Its effective unit weight, 0.081, becomes 0.0822 with the '
           'equation\'s H, inside the tolerance. D = 2.26 ft and a water depth of 3.39 ft are the manual\'s averages '
           'over the sloping ground and tilted base, taken as given.')


def _p(*pairs):
    return [dict(path=a, printed=b) for a, b in pairs]


_P = (
    ('a-terzaghi', 'Wall footing on clay, Terzaghi', '4-5a(2)(a)', 'terzaghi',
     dict(phi=0, c=1.4, B=3, D=0, gamma_D=0.120, gamma_H=0.120), 8.0,
     'Table 4-1 indicates Nc = 5.7, Nq = 1.0 and N gamma = 0.00. [...] The Terzaghi method indicates an ultimate '
     'bearing capacity qu = 8 ksf.',
     _p(('N.N_c', 5.7), ('N.N_q', 1.0), ('N.N_gamma', 0.0)),
     'The unit weight is printed as "120 psf"; it does not enter (N gamma = 0 and D = 0). The manual also gives '
     '7.196 ksf "using program CBEAR" for the Meyerhof method, which is a program\'s output and is not a proof here.'),
    ('b-meyerhof', 'Rectangular footing with inclined load, Meyerhof', '4-5b(2)', 'meyerhof', _B, 5.25,
     'qu = 0.5 3.00 0.08 15.67 0.49 + 0.24 18.40 0.98 = 0.92 + 4.33 = 5.25 ksf',
     _p(('N.N_q', 18.40), ('N.N_gamma', 15.67), ('N.N_phi', 3.00), ('gamma_H_eff', 0.08), ('sigma_D', 0.24),
        ('zeta_parts.gamma.s', 1.15), ('zeta_parts.gamma.i', 0.384), ('zeta_parts.gamma.d', 1.115), ('zeta.gamma', 0.49),
        ('zeta_parts.q.i', 0.763), ('zeta.q', 0.98), ('terms.wedge', 0.92), ('terms.surcharge', 4.33)),
     'The manual rounds the resultant to 10.2 kips before taking the load angle (11.4 deg; 11.31 exactly), so its '
     'inclination factor is 0.384 where the formula gives 0.388.'),
    ('b-hansen', 'Rectangular footing with inclined load, Hansen', '4-5b(3)', 'hansen', _B, 4.69,
     'qu = 0.5 3.00 0.08 15.07 0.376 + 0.24 18.40 0.907 = 0.68 + 4.01 = 4.69 ksf',
     _p(('N.N_gamma', 15.07), ('zeta_parts.gamma.s', 0.80), ('zeta_parts.gamma.i', 0.47), ('zeta.gamma', 0.376),
        ('zeta_parts.q.s', 1.289), ('zeta_parts.q.i', 0.59), ('zeta_parts.q.d', 1.192), ('zeta.q', 0.907),
        ('terms.wedge', 0.68), ('terms.surcharge', 4.01)), ''),
    ('b-vesic', 'Rectangular footing with inclined load, Vesic', '4-5b(4)', 'vesic', _B, 5.86,
     'qu = 0.5 3.00 0.08 22.40 0.441 + 0.24 18.40 1.058 = 1.19 + 4.67 = 5.86 ksf',
     _p(('N.N_gamma', 22.40), ('zeta_parts.gamma.s', 0.80), ('m', 1.67), ('zeta_parts.gamma.i', 0.551),
        ('zeta.gamma', 0.441), ('zeta_parts.q.s', 1.289), ('zeta_parts.q.i', 0.689), ('zeta_parts.q.d', 1.192),
        ('zeta.q', 1.058), ('terms.wedge', 1.19), ('terms.surcharge', 4.67)),
     'The manual also gives 5.34 ksf from program CBEAR for this footing; a program\'s output, not a proof here.'),
    ('c-hansen', 'Rectangular footing with eccentricity, base tilt and ground slope, Hansen', '4-5c(4)', 'hansen', _C, 2.54,
     'qu = 0.5 2.00 0.081 7.942 0.318 + 0.27 11.85 0.730 = 0.205 + 2.335 = 2.54 ksf',
     _p(('N.N_q', 11.85), ('N.N_gamma', 7.94), ('B_eff', 2.0), ('W_eff', 3.0), ('gamma_H_eff', 0.081), ('sigma_D', 0.27),
        ('zeta_parts.gamma.s', 0.733), ('zeta_parts.gamma.beta', 0.487), ('zeta_parts.gamma.delta', 0.892),
        ('zeta.gamma', 0.318), ('zeta_parts.q.s', 1.325), ('zeta_parts.q.d', 1.232), ('zeta_parts.q.delta', 0.918),
        ('zeta.q', 0.730), ('terms.wedge', 0.205), ('terms.surcharge', 2.335)), _C_SLIP),
    ('c-vesic', 'Rectangular footing with eccentricity, base tilt and ground slope, Vesic', '4-5c(5)', 'vesic', _C, 2.94,
     'qu = 0.5 2.00 0.081 12.54 0.361 + 0.27 11.85 0.804 = 0.367 + 2.572 = 2.94 ksf',
     _p(('N.N_gamma', 12.54), ('zeta_parts.gamma.s', 0.733), ('zeta_parts.gamma.beta', 0.536),
        ('zeta_parts.gamma.delta', 0.919), ('zeta.gamma', 0.361), ('zeta_parts.q.s', 1.325), ('zeta_parts.q.d', 1.232),
        ('zeta.q', 0.804), ('terms.wedge', 0.367), ('terms.surcharge', 2.572)), _C_SLIP),
)
SEED_GROUND_PROOFS = [dict(
    name='gproof:em-1110-1-1905:' + k, display_name=t, source_ref=SOURCE, paragraph=par, quote=q, method=m,
    unit_system='ksf-ft-kip', inputs_json=json.dumps(inp), printed_q_u=qu, printed_parts_json=json.dumps(parts),
    tolerance=Q_TOL, parts_tolerance=PART_TOL, tolerance_why=_WHY, known_slips=slips, is_prior=True, provenance_id=PROV,
    notes='Inputs and printed numbers in ksf, ft, kip/ft3, kips and degrees, as the manual prints them.')
    for k, t, par, m, inp, qu, q, parts, slips in _P]

PROOFS_ANALYSIS = 'bld-ground-proofs'
BEARING_ANALYSIS = 'bld-ground-bearing-capacity'
_A = (
    (PROOFS_ANALYSIS, 'proofs', {},
     'Runs the bearing capacity formulae of EM 1110-1-1905 on each of the manual\'s own worked examples (GroundProof) and '
     'on its factor table, and reports each printed number against the computed one. Nothing else is answered while any '
     'of them fails.'),
    (BEARING_ANALYSIS, 'bearing_capacity', {'inputs': ''},
     'The ultimate bearing capacity of one shallow footing by the Terzaghi, Meyerhof, Hansen and Vesic models as EM '
     '1110-1-1905 prints them (Equation 4-1). `inputs` is a JSON object in kPa, m, kN/m3, kN and degrees: phi_deg, '
     'cohesion_kPa, width_m, depth_m, unit_weight_above_kN_m3, unit_weight_below_kN_m3 are required; length_m, shape, '
     'vertical_load_kN, horizontal_load_kN, moment_B_kNm, moment_W_kNm, slope_deg, tilt_deg, water_depth_m, '
     'adhesion_kPa and method are optional. A missing soil value is asked for, never assumed. The answer is an '
     'ultimate capacity: no factor of safety, no settlement, no verdict on a foundation.'),
)
SEED_GROUND_ANALYSES = [dict(name=n, domain='buildings_ground',
                             callable_ref='buildings_ground.custom.ground_checks:' + fn, description=d,
                             params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                             notes='arc bld, slice bld-7') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    """The no-code solution that runs one analysis (as buildings_structure does): the way to ask over the API."""
    from polariNoCode import graph_builder as gb
    name = analysis_name.replace('bld-ground-', 'bld-ground-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({'description': description,
                                         'inputs': [{'name': p, 'required': True,
                                                     'description': 'a JSON object: the footing and the soil'}
                                                    for p in params],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                         'executionRights': 'invoker'}),
            'category': ''}


SEED_GROUND_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('BuildingSource', BuildingSource, SEED_GROUND_SOURCES),
            ('GroundProof', GroundProof, SEED_GROUND_PROOFS),
            ('AnalysisDefinition', AnalysisDefinition,
             [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_GROUND_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition,
             [dict(r, _converge=('definition', 'contract_json')) for r in SEED_GROUND_SOLUTIONS])]


BUILDINGS_GROUND_SEED_PAIRS = _pairs()
