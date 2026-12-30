"""
@module mech_fasteners.objects.fastener.MechPrintStrategy

Row class MechPrintStrategy of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPrintStrategy(treeObject):
    """ONE WAY OF USING, OR GETTING ROUND, THE GRAIN OF A PRINT: how it is laid, its strands, its layers, its heat, with the gain
    somebody measured, what it costs, whether a plain printer can do it and whether a patent stands on it. A gain is that of
    its own test: it is not multiplied onto another plastic's strength."""

    @treeObjectInit
    def __init__(self, name='', display_name='', how='', acts_on='', gain_json='{}', costs='', plain_printer='',
                 patent='', advice='', source='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: what is done, in words
        self.how = how
        #: across layers | along strands | round holes | any
        self.acts_on = acts_on
        #: {from_mpa or from_n, to_mpa or to_n, change (0.2 = a fifth more), test}: as measured, on that paper's plastic and printer
        self.gain_json = gain_json
        #: time, plastic, looks, equipment
        self.costs = costs
        #: yes | with scripts | no: can an ordinary three-axis printer and a free slicer do it
        self.plain_printer = plain_printer
        #: empty = none found; else its number and state as its public page gives it (not legal advice)
        self.patent = patent
        #: use | try | avoid, and why
        self.advice = advice
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
