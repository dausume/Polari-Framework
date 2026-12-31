"""
@module mech_pulleys.objects.variation.MechArmJointRule

Row class MechArmJointRule of the mech_pulleys module, one class per file. Arc oaf (OpenArm with our own drives). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmJointRule(treeObject):
    """THE FIGURES A JOINT ANALYSIS GOES BY: margins, planning stresses, the sizes it tries. One row per analysis, named like it (mech-joint-seat, mech-rod-pair); change the row and the next answer follows.
    A call may state its own figures for once."""

    @treeObjectInit
    def __init__(self, name='', rule_json='{}', basis_json='{}', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: JSON {figure: value}
        self.rule_json = rule_json
        #: JSON {figure: where it comes from}; a figure without an entry was simply chosen
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
