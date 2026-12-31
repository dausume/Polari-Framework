"""
@module shelving.objects.shelving.StructuralParameterRange

Row class StructuralParameterRange of the shelving module, one class per file (Structural Shelving case studies, Dustin 2026-12-30). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StructuralParameterRange(treeObject):
    """WHERE A SEARCH HAS TO LOOK, for one parameter of one material at one size: from the least that will do to the most our tools can work. set_by names what makes the lower end (sag, strength); a figure that is
    not held leaves the upper end empty, never a guess. Measured samples move these ends."""

    @treeObjectInit
    def __init__(self, name='', display_name='', material_ref='', direction='', parameter='', span_mm=None, low=None, high=None, unit='', set_by='', reachable='open',
                 basis='', search_text='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.material_ref = material_ref
        self.direction = direction
        #: e.g. floor thickness
        self.parameter = parameter
        #: the sampling size
        self.span_mm = span_mm
        self.low = low
        #: None = open
        self.high = high
        self.unit = unit
        #: what sets the lower end
        self.set_by = set_by
        #: yes | no | open: is there anything between the two ends
        self.reachable = reachable
        self.basis = basis
        self.search_text = search_text
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
