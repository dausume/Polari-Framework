"""
@module shelving.objects.shelving.StructuralSample

Row class StructuralSample of the shelving module, one class per file (Structural Shelving case studies, Dustin 2026-12-30). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StructuralSample(treeObject):
    """ONE TEST PIECE: size, direction in the material, what to do with it and what we expect to read. measured_value stays empty until it was read from a real piece; custom.case_studies.compare says how far it lies
    from the prediction. Two samples that differ only in direction show how anisotropic a material is."""

    @treeObjectInit
    def __init__(self, name='', display_name='', case_ref='', material_ref='', technique='', direction='', size_mm_json='null', how='', predicted_value=None,
                 pass_value=None, measured_value=None, unit='', gives='', state='planned', files_ref='', basis='', search_text='', is_prior=True, provenance_id='',
                 notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: StructuralCaseStudy name
        self.case_ref = case_ref
        self.material_ref = material_ref
        self.technique = technique
        #: along or across the grain, the layers, the rolling direction
        self.direction = direction
        #: JSON sizes, mm
        self.size_mm_json = size_mm_json
        #: what to do, in words
        self.how = how
        #: None = open
        self.predicted_value = predicted_value
        #: the least it must reach; None = it only informs
        self.pass_value = pass_value
        #: None = not measured
        self.measured_value = measured_value
        self.unit = unit
        #: the material figure or answer it yields
        self.gives = gives
        #: planned | sized | drawn | made | tested
        self.state = state
        self.files_ref = files_ref
        #: where the figures behind the prediction come from
        self.basis = basis
        self.search_text = search_text
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
