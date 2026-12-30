"""
@module mech.objects.mech_gantry.MechAxisDriveTrain
Row class MechAxisDriveTrain of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechAxisDriveTrain(treeObject):
    """A MOTOR JOINED TO ONE GANTRY AXIS through an ordered chain of mechanical stages (arc mgt, Dustin 2026-12-08:
    "show gantry behaviour with a joined motor ... and with a drive in between to modulate torque").

      motor (a MotorCatalogEntry, its published pull-out curve)
        -> mech_stages_json: zero or more mechanical speed reducers, in order from the motor
           [{drive_ref: 'mech-drive:planetary', ratio: 16, efficiency: 0.78, basis: '...', source: '...'}]
           or [{drive_ref: 'mech-drive:planetary', gearbox_ref: 'gbx-yh-jm1'}]: a MechanicalGearboxDefinition row
           (module mech_gearbox), whose ratio, efficiency, tooth margin and inertia are then computed, not stated
        -> the gantry axis's own mechanical drive (belt / lead screw / ball screw), from the MechGantryDefinition
        -> the carriage: force (N = J per metre of travel) and speed (mm/s) at every curve point

    The load is stated here (moving mass, vertical or not, the acceleration wanted), so the same gantry can carry
    several trains (direct vs reduced) and they compare side by side. Checked by mech-axis-drivetrain-check."""

    @treeObjectInit
    def __init__(self, name='', display_name='', gantry_ref='', axis='', motor_class='MotorCatalogEntry',
                 motor_ref='', mech_stages_json='[]', moving_mass_kg=-1.0, vertical=False, target_accel_m_s2=0.0,
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the MechGantryDefinition and which of its axes this train drives
        self.gantry_ref = gantry_ref
        self.axis = axis
        #: the motor, by class and name (cross-module references are names)
        self.motor_class = motor_class
        self.motor_ref = motor_ref
        #: mechanical speed-reduction stages between the motor and the axis drive, motor side first
        self.mech_stages_json = mech_stages_json
        #: the mass the axis moves (kg), whether the axis lifts it against gravity, and the acceleration wanted
        self.moving_mass_kg = moving_mass_kg
        self.vertical = vertical
        self.target_accel_m_s2 = target_accel_m_s2
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
