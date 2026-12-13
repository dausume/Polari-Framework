"""
@module motors.objects.motor_card.MotorModelEntry

Row class MotorModelEntry of the motors module: one class per file (design §7). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorModelEntry(treeObject):
    """One motor as a MODEL predicts it (arc axf, D-axf-6): the same card fields as MotorCatalogEntry, so drive
    sizing (mech_axis_specs mas-11) can read it, but never a datasheet. MotorCatalogEntry stays datasheet-only.
    status is 'model-not-measured' until a measured test row exists for the design; validity says what the model
    leaves out; checks_json holds the model's own self-checks (field cross-check, back-iron saturation, rotor pull).
    Written by the axf analyses from a MotorDesignDefinition (design_ref), never seeded. A value the model cannot
    give is -1."""

    @treeObjectInit
    def __init__(self, name='', display_name='', design_ref='', topology='', motor_kind='axial-flux-pm',
                 status='model-not-measured', model_ref='', body_length_mm=-1.0, outer_diameter_mm=-1.0,
                 step_angle_deg=-1.0, phases=-1, connection='', rated_current_a=-1.0, phase_resistance_ohm=-1.0,
                 phase_inductance_mh=-1.0, holding_torque_nm=-1.0, holding_condition='', detent_torque_nm=-1.0,
                 torque_constant_nm_a=-1.0, rotor_inertia_g_cm2=-1.0, mass_kg=-1.0, rated_voltage_v=-1.0,
                 max_temp_rise_c=-1.0, ambient_range_c='', torque_speed_json='[]', torque_speed_conditions='',
                 curve_current_a=-1.0, validity='', checks_json='{}', basis_json='{}', gaps_json='[]',
                 is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the MotorDesignDefinition this card was computed from
        self.design_ref = design_ref
        self.topology = topology
        self.motor_kind = motor_kind
        #: 'model-not-measured' | 'model-checked-against-test' (only when a measured row exists)
        self.status = status
        #: which model produced it, e.g. 'axf-pm-coreless-v1' (charge model + iron images)
        self.model_ref = model_ref
        self.body_length_mm = body_length_mm
        self.outer_diameter_mm = outer_diameter_mm
        #: stepper-convention angle so drive sizing derives pole pairs: 360 / (2 phases p)
        self.step_angle_deg = step_angle_deg
        self.phases = phases
        self.connection = connection
        #: thermal-limited per-phase current (DC, all phases on), A
        self.rated_current_a = rated_current_a
        #: per phase at 20 C
        self.phase_resistance_ohm = phase_resistance_ohm
        self.phase_inductance_mh = phase_inductance_mh
        #: stepper convention: sqrt(2) k I for two phases (k = per-phase torque constant)
        self.holding_torque_nm = holding_torque_nm
        self.holding_condition = holding_condition
        self.detent_torque_nm = detent_torque_nm
        #: per-phase torque constant k = p psi_1 (N m/A = V s/rad, peak)
        self.torque_constant_nm_a = torque_constant_nm_a
        self.rotor_inertia_g_cm2 = rotor_inertia_g_cm2
        self.mass_kg = mass_kg
        #: the drive bus voltage the curve was computed at
        self.rated_voltage_v = rated_voltage_v
        self.max_temp_rise_c = max_temp_rise_c
        self.ambient_range_c = ambient_range_c
        #: [{speed_rps, torque_nm}] at rated current, voltage-limited
        self.torque_speed_json = torque_speed_json
        self.torque_speed_conditions = torque_speed_conditions
        self.curve_current_a = curve_current_a
        self.validity = validity
        self.checks_json = checks_json
        self.basis_json = basis_json
        self.gaps_json = gaps_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
