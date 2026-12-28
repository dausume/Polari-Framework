"""
@module motors.objects.drive_unit.MechanicalDriveRequest

Row class MechanicalDriveRequest of the motors module, one class per file. Arc mdg (Dustin 2026-12-27: "independent
engines for the 3 and designing the interconnects to use those engines together"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalDriveRequest(treeObject):
    """WHAT A MECHANICAL DRIVE IS ASKED FOR: the start of the generator, and what an existing unit is checked against.
    A value nobody states stays null and its check reports unknown."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', duty_json='[]', envelope_json='{}', supply_json='{}',
                 cooling='', position_json='{}', limits_json='{}', material_policy='reference-allowed',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mdr-<what>', e.g. 'mdr-yh-jm1-own-duty'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: [{point, output_torque_nm, output_speed_rad_s, seconds (null = continuous), basis}].
        self.duty_json = duty_json
        #: {diameter_mm, length_mm, mass_g, basis}.
        self.envelope_json = envelope_json
        #: {bus_v, basis}.
        self.supply_json = supply_json
        #: a cooling case name of the unit thermal_json; '' = its still-air finned case.
        self.cooling = cooling
        #: {absolute_output_turns, resolution_deg, basis}.
        self.position_json = position_json
        #: {min_bending_margin, basis}.
        self.limits_json = limits_json
        #: reference-allowed | abundant-only.
        self.material_policy = material_policy
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
