"""
@module motors.objects.drive_unit.MechanicalDriveUnitDefinition

Row class MechanicalDriveUnitDefinition of the motors module, one class per file. Arc mdu (Dustin 2026-12-27: "a pretty
good new open source reference engine for combining encoder, engine, and gearbox into one Mechanical Drive Unit"). The
class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalDriveUnitDefinition(treeObject):
    """ONE MECHANICAL DRIVE UNIT: a motor (MotorDesignDefinition), the reduction stages it drives and the encoders
    that read it, in one envelope, as a robot joint or any axis uses it. The motor is a reference by name so a unit can
    be re-evaluated with any variant motor in the same envelope (motors-drive-unit-card, motor_design=...). Robot arms
    and machines point at a unit by name; its control bus binding belongs to the control side, not here."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', motor_design_ref='', gearbox_ref='',
                 encoder_ref='', request_ref='', motor_count=1, motor_gang_cooling='', motor_gang_gap_mm=None, gear_stages_json='[]', encoder_json='{}', electronics_json='{}', envelope_json='{}', materials_json='[]',
                 measured_json='[]', source_json='{}', thermal_json='{}', is_reference_only=False, is_prior=True, provenance_id='',
                 notes='', manager=None):
        #: 'mdu-<maker>-<model>', e.g. 'mdu-yh-jm1'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: the MotorDesignDefinition the unit carries as built.
        self.motor_design_ref = motor_design_ref
        #: the MechanicalGearboxDefinition and MechanicalEncoderDefinition the unit carries. A unit without them may
        #: hold the same data inline in the two fields below, never both.
        self.gearbox_ref = gearbox_ref
        self.encoder_ref = encoder_ref
        #: the MechanicalDriveRequest the unit is checked against unless another is named.
        self.request_ref = request_ref
        #: how many identical motors of motor_design_ref share the input shaft (1 = one motor), and the
        #: MechanicalMotorGangCooling case they sit in ('' with one motor).
        self.motor_count = motor_count
        self.motor_gang_cooling = motor_gang_cooling
        #: air gap between neighbouring motors, mm (None = the cooling case's own).
        self.motor_gang_gap_mm = motor_gang_gap_mm
        #: [{kind 'planetary', sun_teeth, planet_teeth, ring_teeth, planets, module_mm, *_shift, face_width_mm,
        #:   material, configuration, basis}] input to output.
        self.gear_stages_json = gear_stages_json
        #: {sensors, vernier_teeth [motor-side, beside], vernier_module_mm, gear_material, basis}.
        self.encoder_json = encoder_json
        #: the driver as published: MCU, gate driver, power switches, bus, current loop, limits.
        self.electronics_json = electronics_json
        #: {diameter_mm, length_mm, mass_g, basis}.
        self.envelope_json = envelope_json
        #: [{part, material, stated_by_source, sourcing}] - every part's material and whether the source states it.
        self.materials_json = materials_json
        #: [{what, value, conditions, source, measured | estimate}] published test results, kept as the source words.
        self.measured_json = measured_json
        #: {repo, commit, licences {path: SPDX}, read}.
        self.source_json = source_json
        #: the heat path for motors-drive-unit-thermal: {case_d_mm, case_l_mm, limit_c, ambient_c, potting, liner,
        #:   liner_mm, bond, bond_mm, steel, tooth_width_frac, cooling [{name, fins?, air_m_s?}], assumed}.
        self.thermal_json = thermal_json
        #: True when a part relies on a material we only study (e.g. NdFeB): the unit is modelled and modulated, not
        #: built as published.
        self.is_reference_only = is_reference_only
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
