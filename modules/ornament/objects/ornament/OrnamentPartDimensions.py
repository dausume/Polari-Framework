"""
@module ornament.objects.ornament.OrnamentPartDimensions

Row class OrnamentPartDimensions of the ornament module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrnamentPartDimensions(treeObject):
    """WHICH FIGURES OF A GENERATOR'S PART GO ON ITS ENGRAVING, and where on the part they lie. The figures themselves are read from the
    generator and compared with its solid."""

    @treeObjectInit
    def __init__(self, name='', display_name='', analysis='', call_it='', dims_json='[]', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the generator: an AnalysisDefinition
        self.analysis = analysis
        #: how the part is called, from its figures' keys: '{d} x {L}'
        self.call_it = call_it
        #: [{sym, what, kind: along | across, at: low | high | widest, value: path into the answer, or inputs.x, or solid, text, main, flats, off_mm,
        #: inch}]: `what` is the name people read (Thread Length), sym only a key; inch: say it in inches first where it is a whole fraction of one
        self.dims_json = dims_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
