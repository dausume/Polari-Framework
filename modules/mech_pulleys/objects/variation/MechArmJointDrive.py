"""
@module mech_pulleys.objects.variation.MechArmJointDrive

Row class MechArmJointDrive of the mech_pulleys module, one class per file. Arc mpl (mpl-10). The class docstring is
the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmJointDrive(treeObject):
    """ONE JOINT'S DRIVE AS A CONTROLLER AND A MOVEMENT PLANNER NEED IT: what turns the joint, through what
    reduction, what it holds standing still, turning and for a moment, how fast it goes, what it weighs and where,
    what it draws, what senses it and what its driver takes. Written by mech-arm-drive-plan, one row per driven
    joint of a planned arm; never hand-edited. The shape was agreed with the movement side (isle, 2026-12-30) so
    that firmware and the robot model bind a joint from one row. A value nothing here gives is null and its reason
    is in not_stated_json: never a zero standing in for unknown."""

    @treeObjectInit
    def __init__(self, name='', plan_ref='', arm_ref='', joint_ref='', mounting='', units=None, drive_unit_ref='',
                 motor_design_ref='', motors_per_unit=None, reduction_num=None, reduction_den=None, direction=None,
                 hold_torque_nm=None, rated_torque_nm=None, rated_speed_rad_s=None, peak_torque_nm=None,
                 peak_seconds=None, speed_limit_rad_s=None, reflected_inertia_kg_m2=None,
                 viscous_nm_s_per_rad=None, coulomb_nm=None, backlash_rad=None, stiffness_nm_per_rad=None,
                 command_json='{}', encoder_json='{}', supply_v=None, supply_w_continuous=None, supply_w_peak=None,
                 mass_kg=None, bare_mass_kg=None, com_m_json='null', box_json='{}', rest_rule_json='null', asked_json='{}',
                 not_stated_json='{}', status='', basis='', is_prior=False, provenance_id='', notes='',
                 manager=None):
        self.name = name
        #: what the plan was saved as: the rows of one planned arm share it.
        self.plan_ref = plan_ref
        self.arm_ref = arm_ref
        self.joint_ref = joint_ref
        #: 'on-base' | 'on-joint' | 'by-cord' (mva-joint-mounting) | 'on-link-by-rods': the unit rides further up the same link and turns the joint by two rods, one to one.
        self.mounting = mounting
        #: equal units on the joint; torques below are of ALL of them together at the joint.
        self.units = units
        #: MechanicalDriveUnit row when the unit was saved; '' = solved, not saved.
        self.drive_unit_ref = drive_unit_ref
        self.motor_design_ref = motor_design_ref
        self.motors_per_unit = motors_per_unit
        #: motor turns per JOINT turn as two whole numbers (gears, and the drum for a cord drive).
        self.reduction_num = reduction_num
        self.reduction_den = reduction_den
        #: +1 | -1, motor positive against joint positive.
        self.direction = direction
        #: at the joint, standing still, no time limit (worst rotor angle).
        self.hold_torque_nm = hold_torque_nm
        #: at the joint, turning at rated_speed_rad_s, without end.
        self.rated_torque_nm = rated_torque_nm
        self.rated_speed_rad_s = rated_speed_rad_s
        self.peak_torque_nm = peak_torque_nm
        self.peak_seconds = peak_seconds
        #: the fastest the joint turns while the drive still carries the task's hold torque without end.
        self.speed_limit_rad_s = speed_limit_rad_s
        #: rotors and gears seen at the joint, without the link.
        self.reflected_inertia_kg_m2 = reflected_inertia_kg_m2
        self.viscous_nm_s_per_rad = viscous_nm_s_per_rad
        self.coulomb_nm = coulomb_nm
        self.backlash_rad = backlash_rad
        self.stiffness_nm_per_rad = stiffness_nm_per_rad
        #: {command_kind, command_full_scale, output_nm_at_full_scale, inner_loop_hz}.
        self.command_json = command_json
        #: {part, variant, shaft, turns_num, turns_den, direction, zero, zero_survives_power_cut}.
        self.encoder_json = encoder_json
        self.supply_v = supply_v
        self.supply_w_continuous = supply_w_continuous
        self.supply_w_peak = supply_w_peak
        #: of one unit.
        #: the whole unit on a scale, without brake and cables; of that bare_mass_kg are magnetic parts, copper and gears, the rest plates, rods, shaft, bearings, joint end, boards
        self.mass_kg = mass_kg
        self.bare_mass_kg = bare_mass_kg
        #: mass centre of one unit [x, y, z] m in the joint's frame.
        self.com_m_json = com_m_json
        #: {length_mm, across_mm}: one unit.
        self.box_json = box_json
        #: a condition under which the unit must rest, as figures; null = none known.
        self.rest_rule_json = rest_rule_json
        #: the duty the unit was picked for [{point, output_torque_nm, output_speed_rad_s, seconds}] and its margins.
        self.asked_json = asked_json
        #: {field: why it is null}.
        self.not_stated_json = not_stated_json
        #: 'met' | 'not-met'.
        self.status = status
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
