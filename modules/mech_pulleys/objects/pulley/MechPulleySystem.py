"""
@module mech_pulleys.objects.pulley.MechPulleySystem

Row class MechPulleySystem of the mech_pulleys module, one class per file. Arc mpl. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPulleySystem(treeObject):
    """ONE CORD DRIVE OF ONE JOINT OF AN ARM, laid out: a drum on the base, two cords that pull the joint opposite
    ways, and every idler, eyelet and pulley they pass with the link each is fixed to. With it, what checking it at
    every sampled pose of the arm found: valid or not and why, the tensioner travel it needs, the drum's turns and
    torque, the largest cord tension, and the load the cords put on the joints they pass."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', arm_ref='', driven_joint='', routing_ref='',
                 knobs_json='{}', cords_json='[]', limits_json='{}', tensioner_json='{}', sample_set_ref='',
                 status='', check_json='{}', drive_json='{}', is_prior=False, provenance_id='', notes='',
                 manager=None):
        #: 'mps-<arm>-<joint>' unless saved under another name.
        self.name = name
        self.display_name = display_name
        self.description = description
        self.arm_ref = arm_ref
        self.driven_joint = driven_joint
        #: the MechPulleyRouting that laid it out, and the knob values it was laid out with.
        self.routing_ref = routing_ref
        self.knobs_json = knobs_json
        #: [{name, pulls +1|-1, drum {link, center_m, axis, radius_mm, sense, fixed_rad}, elements [{kind idler|guide,
        #:   link, center_m, axis, radius_mm, sense, turns, at}], terminal {...}}]; positions in each link's own frame.
        self.cords_json = cords_json
        self.limits_json = limits_json
        self.tensioner_json = tensioner_json
        #: the MechArmSampleSet it was checked at.
        self.sample_set_ref = sample_set_ref
        #: 'valid' | 'not-valid' | 'unchecked'.
        self.status = status
        #: the check's answer (mech-pulley-check), without the per-pose rows.
        self.check_json = check_json
        #: {joint duty at the drum: torque, speed, turns; the MechanicalDriveUnitDefinition that turns the drum}.
        self.drive_json = drive_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
