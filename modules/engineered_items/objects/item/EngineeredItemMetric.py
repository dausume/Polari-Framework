"""
@module engineered_items.objects.item.EngineeredItemMetric

Row class EngineeredItemMetric of the engineered_items module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class EngineeredItemMetric(treeObject):
    """SOMETHING ABOUT ONE PRODUCT THAT CAN BE TESTED: what is measured, in what unit, and, where the product must reach a value, that value and
    who says so. Dustin 2026-12-30: "structural and performance testing is something we should track in respect to specific product
    implementations ... what metric it is testing in respect to the product specifically and if it is testing for a specific measure or
    checking a threshold measure". A prediction stands beside it, never in place of a test."""

    @treeObjectInit
    def __init__(self, name='', display_name='', item_ref='', aspect='', means='', unit='', least=None, most=None,
                 limit_basis='', predicted=None, predicted_basis='', predicted_ref='', is_prior=True,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the EngineeredItem: one implementation of a product, not the idea of it
        self.item_ref = item_ref
        #: structural | endurance | fit | performance | safety
        self.aspect = aspect
        #: what it says about this product, in plain words
        self.means = means
        self.unit = unit
        #: it must be at least this; None = no such limit
        self.least = least
        #: it must be at most this; None = no such limit
        self.most = most
        #: where the limit comes from
        self.limit_basis = limit_basis
        #: what a model says
        self.predicted = predicted
        self.predicted_basis = predicted_basis
        #: the check that says so, by its own name
        self.predicted_ref = predicted_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
