"""
@module mech_pulleys.objects.arm.MechArmSampleSet

Row class MechArmSampleSet of the mech_pulleys module, one class per file. Arc mpl. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmSampleSet(treeObject):
    """WHAT ONE SAMPLING OF ONE ARM FOUND: how many poses, with what load at the tip, and for each joint the largest
    torque weight puts on it either way and the pose where that happens. The poses themselves are not stored: the arm
    row and the sampling row regenerate them. A sample set made elsewhere (a physics simulation of the arm) is kept
    the same way with its origin named, and then does hold its poses, since nothing here can regenerate them."""

    @treeObjectInit
    def __init__(self, name='', arm_ref='', sampling_ref='', origin='', payload_kg=None, n_poses=0, joints_json='[]',
                 poses_json='[]', basis='', is_prior=False, provenance_id='', notes='', manager=None):
        #: '<arm>/<sampling>/<payload>'.
        self.name = name
        self.arm_ref = arm_ref
        self.sampling_ref = sampling_ref
        #: 'static' (made here from the arm row) | the name of whatever else made it.
        self.origin = origin
        self.payload_kg = payload_kg
        self.n_poses = n_poses
        #: [{joint, torque_min_nm, torque_max_nm, worst_abs_nm, worst_pose {joint: rad}, effort_nm, share_of_effort}].
        self.joints_json = joints_json
        #: [] when the poses are regenerated; [{q: {joint: rad}, torque_nm: {joint: N m}}] when they came from outside.
        self.poses_json = poses_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
