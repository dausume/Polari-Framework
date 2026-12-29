"""
@module mech_pulleys.objects.bay.MechDriveBayLayout

Row class MechDriveBayLayout of the mech_pulleys module, one class per file. Arc mpl (Dustin 2026-12-29: "More than one
box is fine so long as they can all rest on a single gantry assembly"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechDriveBayLayout(treeObject):
    """ONE RULE FOR PLACING THE DRIVE UNITS OF AN ARM ROUND ITS SHOULDER: which units rest on the gantry behind the
    arm and where, which ride on the arm, the function that places them and its knobs (clearances, gaps), and what
    it leaves out. Another arrangement is another row."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', layout_ref='', parameters_json='{}', status='',
                 is_default=False, not_modelled_json='[]', basis='', is_prior=True, provenance_id='', notes='',
                 manager=None):
        #: 'mdb-<rule>'.
        self.name = name
        self.label = label
        self.description = description
        #: 'package.module:function' (arm row, units, knobs) -> (placed boxes and checks, None) | (None, why).
        self.layout_ref = layout_ref
        #: {knob: {default, meaning, basis}}.
        self.parameters_json = parameters_json
        #: 'built' | 'named'.
        self.status = status
        self.is_default = is_default
        self.not_modelled_json = not_modelled_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
