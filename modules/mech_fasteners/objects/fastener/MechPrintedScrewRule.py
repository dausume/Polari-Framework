"""
@module mech_fasteners.objects.fastener.MechPrintedScrewRule

Row class MechPrintedScrewRule of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPrintedScrewRule(treeObject):
    """HOW PRINTED SCREWS ARE JUDGED: margins, gap, notch factors, head and recess, how many years count as long, and the test pieces
    wanted, each with why. A second row is a second way of judging."""

    @treeObjectInit
    def __init__(self, name='', display_name='', parameters_json='{}', is_default=False, basis='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: {setting: {default, meaning, basis}}
        self.parameters_json = parameters_json
        self.is_default = is_default
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
