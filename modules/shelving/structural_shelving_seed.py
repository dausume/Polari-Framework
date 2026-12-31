"""
@module shelving.structural_shelving_seed

Rows, analysis and page of the Structural Shelving case studies. The rows come from custom.case_studies, which computes every figure from the design modules.

@consumers shelving.shelving_seed (seed pairs), shelving.structural_shelving_selftest
"""
import json

from shelving.shelving_seed import _solution

_NAME, _DOC = 'shelving-strip-result', 'A strip measured on two supports: its stiffness in MPa, and how far it lies from the figure our searches use.'
_PARAMS = {'grams': 'weight hung in the middle, g', 'sag_mm': 'how far it sagged, mm', 'width_mm': 'measured width, mm', 'thickness_mm': 'measured thickness, mm', 'span_mm': 'between the supports, mm (300)',
           'sample': 'StructuralSample name, to compare with the figure in use'}
SEED_STRUCTURAL_SHELVING_ANALYSES = [dict(name=_NAME, domain='shelving', callable_ref='shelving.custom.case_studies:strip_result', description=_DOC, params_json=json.dumps(_PARAMS), enabled=True, is_prior=False,
                                          provenance_id='structural-shelving', notes='')]
SEED_STRUCTURAL_SHELVING_SOLUTIONS = [_solution(_NAME, _PARAMS, _DOC)]


#: what people enter: the boot must not write over it
_ENTERED = {'StructuralCaseStudy': ('state', 'measured_json', 'notes'), 'StructuralSample': ('state', 'measured_value', 'notes'), 'StructuralParameterRange': ('notes',), 'StructuralSourceStudy': ('notes',)}


def _follow(cname, rows):
    """computed fields follow the code at each boot, entered ones do not"""
    return [dict(r, _converge=tuple(k for k in r if k not in ('name', 'is_prior', 'provenance_id') + _ENTERED[cname])) for r in rows]


def structural_shelving_seed_pairs():
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from shelving.custom import case_studies as c
    from shelving.objects.shelving.StructuralCaseStudy import StructuralCaseStudy
    from shelving.objects.shelving.StructuralParameterRange import StructuralParameterRange
    from shelving.objects.shelving.StructuralSample import StructuralSample
    from shelving.objects.shelving.StructuralSourceStudy import StructuralSourceStudy
    from shelving.structural_shelving_page import SEED_STRUCTURAL_SHELVING_PAGE_DISPLAYS
    return [('AnalysisDefinition', AnalysisDefinition, SEED_STRUCTURAL_SHELVING_ANALYSES), ('SolutionDefinition', SolutionDefinition, SEED_STRUCTURAL_SHELVING_SOLUTIONS),
            ('StructuralCaseStudy', StructuralCaseStudy, _follow('StructuralCaseStudy', c.case_rows())), ('StructuralSample', StructuralSample, _follow('StructuralSample', c.sample_rows())), ('StructuralParameterRange', StructuralParameterRange, _follow('StructuralParameterRange', c.range_rows())),
            ('StructuralSourceStudy', StructuralSourceStudy, _follow('StructuralSourceStudy', c.source_rows())),
            ('DisplayDefinition', DisplayDefinition, SEED_STRUCTURAL_SHELVING_PAGE_DISPLAYS)]
