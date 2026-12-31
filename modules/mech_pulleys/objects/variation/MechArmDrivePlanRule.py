"""
@module mech_pulleys.objects.variation.MechArmDrivePlanRule

Row class MechArmDrivePlanRule of the mech_pulleys module, one class per file. Arc mpl (mpl-10). The class docstring
is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmDrivePlanRule(treeObject):
    """HOW A WHOLE ARM'S DRIVES ARE PICKED FOR A TASK: which motor, which supply, which motor counts are tried, how
    much each unit must hold beyond what is asked, where gears are looked for, and which drive request stands for
    each joint under each way of mounting. The analysis mech-arm-drive-plan works from the far end of the arm to
    its base with one of these rows, so a unit that rides on the arm is weighed before the joints that carry it."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', plan_ref='', parameters_json='{}', requests_json='{}',
                 status='', is_default=False, not_modelled_json='[]', basis='', is_prior=False, provenance_id='',
                 notes='', manager=None):
        self.name = name
        self.label = label
        self.description = description
        #: 'package.module:function' that makes the plan.
        self.plan_ref = plan_ref
        #: {knob: {default, meaning, basis}}.
        self.parameters_json = parameters_json
        #: {joint: {mounting: MechanicalDriveRequest name}}: the request that carries a joint's room, range and limits.
        self.requests_json = requests_json
        #: 'built' | 'proposed'.
        self.status = status
        self.is_default = is_default
        self.not_modelled_json = not_modelled_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
