"""
@module engineered_items.objects.item.EngineeredItemTestReading

Row class EngineeredItemTestReading of the engineered_items module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItemTestReading(treeObject):
    """ONE FIGURE READ FROM ONE PIECE in a test. Never edited: a wrong one is followed by another that names it in `corrects`. What a test says is worked out from its
    readings and the metric's limits each time it is asked, never typed."""

    @treeObjectInit
    def __init__(self, name='', test_ref='', built_unit='', piece='', value=None, stopped='', conditions_json='{}',
                 read_at='', read_by='', corrects='', evidence_json='[]', is_prior=True, provenance_id='',
                 notes='', manager=None):
        self.name = name
        #: EngineeredItemTest
        self.test_ref = test_ref
        #: which real example: a serial or words; filament, printer, day it was printed
        self.built_unit = built_unit
        #: which piece of the test
        self.piece = piece
        #: in the metric's unit
        self.value = value
        #: yes: it had not given way when the test was stopped at this value
        self.stopped = stopped
        #: temperature, humidity, load
        self.conditions_json = conditions_json
        #: date
        self.read_at = read_at
        self.read_by = read_by
        #: the reading this one replaces
        self.corrects = corrects
        #: pictures, files
        self.evidence_json = evidence_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
