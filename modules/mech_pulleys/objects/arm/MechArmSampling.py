"""
@module mech_pulleys.objects.arm.MechArmSampling

Row class MechArmSampling of the mech_pulleys module, one class per file. Arc mpl. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmSampling(treeObject):
    """ONE WAY OF CHOOSING THE POSES an arm is sampled at: the function that lays out joint angles between each
    joint's limits, and its knobs. A sampling is deterministic: the same row and arm give the same poses, so samples
    are regenerated when asked for and only their summary is kept. Another way of sampling is another row."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', poses_ref='', parameters_json='{}', is_default=False,
                 basis='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mas-<how>' is taken by axis specs: these are 'mechsample-<how>'.
        self.name = name
        self.label = label
        self.description = description
        #: 'package.module:function' (joints, knobs) -> list of poses, each a list of joint angles in rad.
        self.poses_ref = poses_ref
        #: {knob: {default, meaning, basis}}.
        self.parameters_json = parameters_json
        self.is_default = is_default
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
