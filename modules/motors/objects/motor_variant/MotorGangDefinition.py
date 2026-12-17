"""
@module motors.objects.motor_variant.MotorGangDefinition

Row class MotorGangDefinition of the motors module, one class per file (Dustin 2026-12-17: ganging identical motors
as a peer-production strategy needs its own specification). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorGangDefinition(treeObject):
    """A MOTOR GANG: several IDENTICAL motor units combined into one drive (engineering name: a tandem motor when
    the units sit in line on one shaft; a multi-stack machine for disc motors). The peer-production case: many
    makers each build the same small unit to one unit standard, and the units are combined. The row states what a
    gang IS - the unit, how many, how the torques are joined, how the rotors are clocked, how the units are driven
    and spaced, and what each unit must pass to be accepted - and says which of those the model accounts for.
    Modelled today (motors.custom.motor_gangs): unit count, lost cooling surface of touching units, driver current
    per unit. NOT modelled: shaft and bearings, clocking error, unit-to-unit variation, spacers."""

    @treeObjectInit
    def __init__(self, name='', display_name='', family_ref='', unit_design_json='{}', unit_count=1,
                 coupling='common-shaft', clocking='aligned', clocking_offset_deg=0.0, drive='driver-per-unit',
                 driver_i_max_a=3.0, bus_v=24.0, unit_spacing_mm=0.0, interface_json='{}', acceptance_json='[]',
                 status='specified', description='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mgang-<family>-<unit>-x<n>'.
        self.name = name
        self.display_name = display_name
        #: MotorFamilyDefinition name every unit belongs to.
        self.family_ref = family_ref
        #: The ONE unit design every maker builds (a campaign design dict, e.g. the SRM adapter's choices).
        self.unit_design_json = unit_design_json
        self.unit_count = unit_count
        #: _shared.GANG_COUPLINGS: how the unit torques are joined.
        self.coupling = coupling
        #: _shared.GANG_CLOCKINGS: aligned (phases fire together) | staggered (offset to smooth ripple).
        self.clocking = clocking
        #: Mechanical offset between neighbouring units when staggered, degrees (0 when aligned).
        self.clocking_offset_deg = clocking_offset_deg
        #: _shared.GANG_DRIVES: one driver per unit | phases in parallel on one driver | phases in series.
        self.drive = drive
        #: Driver current limit PER UNIT phase, A (a parallel drive needs unit_count x this).
        self.driver_i_max_a = driver_i_max_a
        self.bus_v = bus_v
        #: Axial gap between neighbouring units, mm. 0 = touching (the only case modelled).
        self.unit_spacing_mm = unit_spacing_mm
        #: The unit-to-unit interface every maker must hold: {shaft_d_mm, shaft_key, face_bolt_circle_mm, ...}.
        #: Empty values = not designed yet.
        self.interface_json = interface_json
        #: [{test, what, tolerance}]: what a built unit must pass before it joins a gang.
        self.acceptance_json = acceptance_json
        #: _shared.GANG_STATUS.
        self.status = status
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
