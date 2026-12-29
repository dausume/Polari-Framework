"""
@module mech_pulleys.objects.variation.MechArmSupplyRule

Row class MechArmSupplyRule of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-29: "We should
also be counting weight and power in electricity needed per attachment as well"). The class docstring is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmSupplyRule(treeObject):
    """ONE WAY OF COUNTING THE ELECTRICITY AN ARM NEEDS: what the drive units draw, what the attachment at its end
    draws, and the conductors that have to run along the arm to whatever sits on it (how they are sized, what they
    weigh), with the function that does the counting, its knobs and what it leaves out."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', model_ref='', parameters_json='{}', status='',
                 is_default=False, not_modelled_json='[]', basis='', is_prior=False, provenance_id='', notes='',
                 manager=None):
        self.name = name
        self.label = label
        self.description = description
        #: 'package.module:function' (arm row, arrangement entries, attachment, knobs) -> the count.
        self.model_ref = model_ref
        #: {knob: {default, meaning, basis}}.
        self.parameters_json = parameters_json
        #: 'built' | 'proposed'.
        self.status = status
        self.is_default = is_default
        self.not_modelled_json = not_modelled_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
