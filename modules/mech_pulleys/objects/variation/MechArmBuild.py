"""
@module mech_pulleys.objects.variation.MechArmBuild

Row class MechArmBuild of the mech_pulleys module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmBuild(treeObject):
    """ONE ARM OF THE SUITE: a skeleton with one set of joint drives, for some purpose. Dustin 2026-12-30: "Having many
    different arms for specific purposes and to adapt per situation is perfectly acceptable to me and expected behavior. A
    suite of 'fully open source arms' that we can test composing with orchestrators to make it compatible with as many
    different assembly and/or sub-assembly processes as possible, is what we want". So builds are never narrowed to one:
    a new pairing of arm and drives is a new row, and what each can and cannot do is worked out, not decided.

    How open it is, is kept part by part: a build is fully open only when every part is."""

    @treeObjectInit
    def __init__(self, name='', display_name='', purpose='', arm_ref='', drives_ref='', drives_kind='', fixed_joints_json='{}',
                 stated_json='{}', swaps_json='[]', open_parts_json='[]',
                 basis='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: what this build is for, in words
        self.purpose = purpose
        #: the MechArmDefinition
        self.arm_ref = arm_ref
        #: plan_ref of its MechArmJointDrive rows; empty = its source states no joint torques
        self.drives_ref = drives_ref
        #: 'as-published' (the maker's drives) | 'own' (planned from our motors)
        self.drives_kind = drives_kind
        #: {joint: angle, rad}: joints this build holds rigid with a plain part in place of a drive
        self.fixed_joints_json = fixed_joints_json
        #: what the maker states of the whole arm: {payload_kg (the lower figure of a range), payload_for_s (empty = no time
        #: named), reach_m, basis}; the smaller of this and the worked-out load counts
        self.stated_json = stated_json
        #: what this build has in place of the maker's pieces, weights only: [{what, link, at_m (link frame), mass_kg}], less than nothing for a piece taken out. The drives of its own rows are not in it
        self.swaps_json = swaps_json
        #: [{part, what, open: yes | no | unknown, licence, basis}]
        self.open_parts_json = open_parts_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
