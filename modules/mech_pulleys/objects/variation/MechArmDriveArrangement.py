"""
@module mech_pulleys.objects.variation.MechArmDriveArrangement

Row class MechArmDriveArrangement of the mech_pulleys module, one class per file. Arc mpl. The class docstring is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmDriveArrangement(treeObject):
    """ONE WAY OF DRIVING A WHOLE ARM: for every driven joint where its drive sits (on the base, in the joint, away
    by cord), how many equal units share it, and the unit itself (which box design, motors, size, mass); with what
    that comes to: the mass riding on the arm, the weight each joint carries beyond the bare arm, motors and
    distinct box designs counted. Arrangements of one arm are variants to compare, never to drop."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', arm_ref='', payload_kg=None, joints_json='[]',
                 loads_json='[]', totals_json='{}', supply_json='{}', carried_json='[]', sample_ref='', status='', is_prior=False, provenance_id='',
                 notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.description = description
        self.arm_ref = arm_ref
        self.payload_kg = payload_kg
        #: [{joint, mounting, units, box, motors, length_mm, across_mm, mass_kg, shaft_end_from_joint_mm}].
        self.joints_json = joints_json
        #: per joint: worst weight torque of the bare arm, with the units, and what the units add.
        self.loads_json = loads_json
        #: {motors, box_designs, riding_mass_kg, off_arm_mass_kg}.
        self.totals_json = totals_json
        #: the electricity the arm needs, as mech-arm-supply counted it.
        self.supply_json = supply_json
        #: what else rides on the arm (an attachment's masses): [{what, link, at_m, mass_kg}].
        self.carried_json = carried_json
        self.sample_ref = sample_ref
        #: 'loads-known' (the weights are worked out; the units still have to be solved against them).
        self.status = status
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
