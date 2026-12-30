"""
@module engineered_items.objects.item.EngineeredItemTest

Row class EngineeredItemTest of the engineered_items module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItemTest(treeObject):
    """A TEST OF ONE METRIC OF ONE PRODUCT, planned or done: does it MEASURE a value nobody knows, or CHECK that a limit is kept; on what (the whole thing, a
    joint, a sample of its material); how, with what, and what has to come first."""

    @treeObjectInit
    def __init__(self, name='', display_name='', metric_ref='', purpose='', done_on='', speaks_for='', procedure='',
                 pieces=None, takes='', needs_json='[]', breaks_it='', danger='', replaces='', row_ref='',
                 status='idea', waits_for='', order=0, is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: EngineeredItemMetric; it names the product
        self.metric_ref = metric_ref
        #: measure (find the value) | threshold (is the limit kept)
        self.purpose = purpose
        #: whole | sub-assembly | joint | part | sample (of its material, printed or cut the same way)
        self.done_on = done_on
        #: how a test on less than the whole speaks for the product
        self.speaks_for = speaks_for
        #: what to do, step by step, in plain words
        self.procedure = procedure
        #: how many
        self.pieces = pieces
        #: how long
        self.takes = takes
        #: tools and weights
        self.needs_json = needs_json
        #: yes | no
        self.breaks_it = breaks_it
        #: what can go wrong for a person
        self.danger = danger
        #: the assumption or borrowed figure it does away with
        self.replaces = replaces
        #: a row its result should go to, class / name
        self.row_ref = row_ref
        #: idea | planned | waiting | ready | running | done | dropped
        self.status = status
        #: what must have happened first
        self.waits_for = waits_for
        self.order = order
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
