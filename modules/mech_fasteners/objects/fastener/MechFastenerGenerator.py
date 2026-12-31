"""
@module mech_fasteners.objects.fastener.MechFastenerGenerator

Row class MechFastenerGenerator of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFastenerGenerator(treeObject):
    """HOW SCREWS AND BITS ARE DRAWN: the settings of the generator (how fine, how much gap, how the thread fades), each with what
    it means and why it has its value. A second row is a second way of drawing the same parts."""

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
