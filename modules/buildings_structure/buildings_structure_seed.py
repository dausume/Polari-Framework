"""
@module buildings_structure.buildings_structure_seed

bld-6: what the structure engine must reproduce before it shows anything, and the analyses that run it.

The four proofs are loading figures of the American Wood Council's Design Aid No. 6. The figures print formulas, not
numbers: each proof stores the printed coefficient and the engine is run on inputs of ours (span 4000 mm, load 2 N/mm,
E 10000 MPa, I 2e7 mm4). The inputs are arbitrary and say nothing about any building.
"""
import json

from buildings.buildings_basis import BuildingSource
from buildings_structure.buildings_structure_basis import StructureMemberCase, StructureProof  # noqa: F401
from buildings_structure.objects.structure._shared import ENGINE, ENGINE_VERSION, PROV

DA6 = 'bsrc-awc-da6-2007'
SEED_STRUCTURE_SOURCES = [dict(
    name=DA6, display_name='Beam Design Formulas with Shear and Moment Diagrams (AWC Design Aid No. 6)',
    source_kind='design-aid', publisher='American Forest & Paper Association, American Wood Council',
    edition='Design Aid No. 6, copyright 2007 ("excerpted from the Western Woods Use Book, 4th edition")',
    url='https://awc.org/wp-content/uploads/2021/12/AWC-DA6-BeamFormulas-0710.pdf',
    file_sha1='be1c1cfda776ef63f25d3d0a6ffa07b8373101b8',
    licence_note='"Copyright (c) 2007 American Forest & Paper Association, Inc." Only formulas are cited; the file is not copied.',
    what_read='Figures 1, 15, 23 and 29, from the page images: the formulas are drawn, not in the text layer.',
    not_read='The other 28 figures.', is_prior=True, provenance_id=PROV,
    notes='"neither the American Forest & Paper Association nor its members assume any responsibility for any '
          'particular design prepared from this publication."')]

EXACT = 1e-9
ROUNDED = 0.5 / 185
_WHY = ('The source prints the divisor as the whole number 185, so any divisor from 184.5 to 185.5 agrees with what is '
        'printed. The tolerance is that half unit, 0.5/185.')


def _e(quantity, at, form, num, den, printed, tolerance=EXACT, why=''):
    return dict(quantity=quantity, at=at, form=form, num=num, den=den, printed=printed, tolerance=tolerance,
                tolerance_why=why or 'An exact fraction: only the arithmetic of the engine separates the two.')


_P = (
    ('fig-1', 'Simple beam, uniformly distributed load', 'Figure 1', [1], ['pin', 'pin'],
     'Figure 1 Simple Beam - Uniformly Distributed Load',
     [_e('reaction', 0, 'w*l', 1, 2, 'R = V = wl/2'),
      _e('moment', 0.5, 'w*l^2', 1, 8, 'Mmax (at center) = wl^2/8'),
      _e('deflection', 0.5, 'w*l^4/(E*I)', 5, 384, 'Dmax (at center) = 5wl^4/384EI')]),
    ('fig-15', 'Beam fixed at one end, supported at the other, uniformly distributed load', 'Figure 15', [1], ['pin', 'fixed'],
     'Figure 15 Beam Fixed at One End, Supported at Other - Uniformly Distributed Load',
     [_e('reaction', 0, 'w*l', 3, 8, 'R1 = V1 = 3wl/8'),
      _e('reaction', 1, 'w*l', 5, 8, 'R2 = V2 = 5wl/8'),
      _e('moment', 1.0, 'w*l^2', 1, 8, 'Mmax = wl^2/8'),
      _e('moment', 0.375, 'w*l^2', 9, 128, 'M1 (at x = 3/8 l) = 9/128 wl^2'),
      _e('deflection', 0.25, 'w*l^4/(E*I)', 9, 2048, 'Dx = wx/48EI (l^3 - 3lx^2 + 2x^3), taken at x = l/4'),
      _e('deflection', 0.4215, 'w*l^4/(E*I)', 1, 185, 'Dmax (at x = l/16 (1 + sqrt 33) = .4215 l) = wl^4/185EI',
         ROUNDED, _WHY)]),
    ('fig-23', 'Beam fixed at both ends, uniformly distributed load', 'Figure 23', [1], ['fixed', 'fixed'],
     'Figure 23 Beam Fixed at Both Ends - Uniformly Distributed Load',
     [_e('reaction', 0, 'w*l', 1, 2, 'R = V = wl/2'),
      _e('moment', 0.0, 'w*l^2', 1, 12, 'Mmax (at ends) = wl^2/12'),
      _e('moment', 0.5, 'w*l^2', 1, 24, 'M1 (at center) = wl^2/24'),
      _e('deflection', 0.5, 'w*l^4/(E*I)', 1, 384, 'Dmax (at center) = wl^4/384EI')]),
    ('fig-29', 'Continuous beam, two equal spans, uniformly distributed load', 'Figure 29', [1, 1], ['pin', 'pin', 'pin'],
     'Figure 29 Continuous Beam - Two Equal Spans - Uniformly Distributed Load',
     [_e('reaction', 0, 'w*l', 3, 8, 'R1 = V1 = R3 = V3 = 3wl/8'),
      _e('reaction', 1, 'w*l', 10, 8, 'R2 = 10wl/8'),
      _e('moment', 1.0, 'w*l^2', 1, 8, 'M1 = wl^2/8'),
      _e('moment', 0.375, 'w*l^2', 9, 128, 'M2 (at 3l/8) = 9wl^2/128'),
      _e('deflection', 0.4215, 'w*l^4/(E*I)', 1, 185, 'Dmax (at 0.4215 l, approx. from R1 and R3) = wl^4/185EI',
         ROUNDED, _WHY)]),
)
SEED_STRUCTURE_PROOFS = [dict(
    name='sproof:awc-da6:' + k, display_name=t, source_ref=DA6, figure=fig, quote=q, spans_json=json.dumps(spans),
    supports_json=json.dumps(sup), span_mm=4000.0, load_N_per_mm=2.0, E_MPa=10000.0, I_mm4=2.0e7,
    expected_json=json.dumps(exp), is_prior=True, provenance_id=PROV,
    notes='Formulas read from the page image and written in plain letters (l for the script l, D for delta).')
    for k, t, fig, spans, sup, q, exp in _P]

_A = (
    ('bld-structure-engine-proofs', 'engine_proofs', {},
     'Runs the structure engine (%s %s) on every StructureProof and reports each published formula against what the '
     'engine gives. Member results are refused while any proof fails.' % (ENGINE, ENGINE_VERSION)),
    ('bld-structure-member-case', 'member_case', {'case': ''},
     'One StructureMemberCase: a simply supported member under a uniform load, run at each end of its material range '
     'and in each moisture state held. Refused unless the engine is present and passes its proofs. The verdict is '
     'unknown until a design span, a design load and design values for a grade are given.'),
)
SEED_STRUCTURE_ANALYSES = [dict(name=n, domain='buildings_structure',
                                callable_ref='buildings_structure.custom.pynite_bridge:' + fn, description=d,
                                params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                                notes='arc bld, slice bld-6') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    """The no-code solution that runs one analysis (as laminate_mechanics does): the way to ask over the API."""
    from polariNoCode import graph_builder as gb
    name = analysis_name.replace('bld-structure-', 'bld-structure-run-', 1)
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
                                         'inputs': [{'name': p, 'required': False, 'description': 'StructureMemberCase name'}
                                                    for p in params],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                         'executionRights': 'invoker'}),
            'category': ''}


SEED_STRUCTURE_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('BuildingSource', BuildingSource, SEED_STRUCTURE_SOURCES),
            ('StructureProof', StructureProof, SEED_STRUCTURE_PROOFS),
            ('AnalysisDefinition', AnalysisDefinition,
             [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_STRUCTURE_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition,
             [dict(r, _converge=('definition', 'contract_json')) for r in SEED_STRUCTURE_SOLUTIONS])]


BUILDINGS_STRUCTURE_SEED_PAIRS = _pairs()
