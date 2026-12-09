"""
@module motors.objects.motor_card.MotorCatalogEntry
Row class MotorCatalogEntry of the motors module: one class per file (design §7). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorCatalogEntry(treeObject):
    """One commercially sold motor as its DATASHEET states it (arc mcd). A bought part, not a design: no ladder rung.
    Values are the datasheet's, in SI, with the original text kept; a value the datasheet does not state is -1 and
    is never estimated here. country_of_manufacture is only what the maker states (never inferred from an address).
    The capability card (MotorCapabilityCard) is derived from these rows."""

    @treeObjectInit
    def __init__(self, name='', display_name='', company='', company_hq='', country_of_manufacture='',
                 model='', series='', topology='two-phase-hybrid-stepper', motor_kind='hybrid-stepper', nema_frame='', mount_standard='', mount_frame='', body_length_mm=-1.0,
                 step_angle_deg=-1.0, phases=-1, connection='', rated_current_a=-1.0, phase_resistance_ohm=-1.0,
                 phase_inductance_mh=-1.0, holding_torque_nm=-1.0, holding_torque_text='', holding_condition='',
                 detent_torque_nm=-1.0, rotor_inertia_g_cm2=-1.0, mass_kg=-1.0, rated_voltage_v=-1.0,
                 insulation_class='', max_temp_rise_c=-1.0, ambient_range_c='', life_note='',
                 torque_speed_json='[]', torque_speed_conditions='', curve_current_a=-1.0, price_note='', datasheet_url='',
                 document_rev='', local_file='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.company = company
        self.company_hq = company_hq
        #: only as stated by the maker; '' = not stated
        self.country_of_manufacture = country_of_manufacture
        self.model = model
        self.series = series
        #: 'two-phase-hybrid-stepper' | 'can-stack-pm-stepper' | 'linear-stepper' | ...
        self.topology = topology
        #: the MotorKindDefinition name (how it makes its drive, in what format)
        self.motor_kind = motor_kind
        #: the frame number as the datasheet states it (kept for compatibility; mount_frame is the general form)
        self.nema_frame = nema_frame
        #: the CASING / MOUNT standard the motor's face follows, independent of what kind of motor it is (Dustin
        #: 2026-12-08: NEMA is a standard bracketing format, not a motor): 'NEMA ICS 16' | 'NEMA MG 1' |
        #: 'IEC 60072' | a de facto format ('DC can', 'RC outrunner', 'N20 gearmotor'); '' = not stated
        self.mount_standard = mount_standard
        #: the frame size within that standard, e.g. 'NEMA17' (matches mech MechPartFamily motor-frame-* size keys)
        self.mount_frame = mount_frame
        self.body_length_mm = body_length_mm
        self.step_angle_deg = step_angle_deg
        self.phases = phases
        #: the winding connection the electrical values are for (e.g. 'bipolar', 'bipolar series')
        self.connection = connection
        self.rated_current_a = rated_current_a
        self.phase_resistance_ohm = phase_resistance_ohm
        self.phase_inductance_mh = phase_inductance_mh
        self.holding_torque_nm = holding_torque_nm
        #: the datasheet's own text (e.g. '62.8 oz-in') and the condition it states ('not stated' if none)
        self.holding_torque_text = holding_torque_text
        self.holding_condition = holding_condition
        self.detent_torque_nm = detent_torque_nm
        self.rotor_inertia_g_cm2 = rotor_inertia_g_cm2
        self.mass_kg = mass_kg
        self.rated_voltage_v = rated_voltage_v
        self.insulation_class = insulation_class
        self.max_temp_rise_c = max_temp_rise_c
        self.ambient_range_c = ambient_range_c
        self.life_note = life_note
        #: [{speed_rps, torque_nm, basis: 'stated' | 'graph-read'}] (pull-out curve)
        self.torque_speed_json = torque_speed_json
        #: the drive the curve was measured with (supply V, current, microstepping, driver)
        self.torque_speed_conditions = torque_speed_conditions
        #: the phase current the curve was measured at, ONLY if the datasheet states it (-1 = not stated); it can
        #: differ from the rating (e.g. Anaheim 23Y206 rated 2.1 A, curve at 3.0 A)
        self.curve_current_a = curve_current_a
        self.price_note = price_note
        self.datasheet_url = datasheet_url
        self.document_rev = document_rev
        self.local_file = local_file
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
