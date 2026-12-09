"""
@module motors.objects.motor_card.MotorKindDefinition
Row class MotorKindDefinition of the motors module: one class per file (design §7). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorKindDefinition(treeObject):
    """One KIND of electric motor, placed on fixed axes (arc mcd; Dustin 2026-12-07: categorise motors by how they
    produce their base mechanical drive and in what format). Catalogue entries and capability cards name their kind;
    cards copy the axes so they can be grouped. The axes and their vocabularies are motor_card._shared.KIND_AXES:
      force_principle  how the force arises (reluctance, permanent-magnet, hybrid, Lorentz, induction, ...)
      flux_path        the direction flux crosses the working gap (radial / axial / claw-pole ...): NOT the output
      output_motion    rotary-continuous / rotary-stepping / linear-stroke / linear-continuous
      output_quantity  torque (card in J per rotation) or force (card in J per metre)
      commutation      how the windings are switched
      moving_element   inner rotor / disk rotor / plunger / coil ..."""

    @treeObjectInit
    def __init__(self, name='', display_name='', phases=-1, force_principle='', flux_path='', output_motion='',
                 output_quantity='', commutation='', moving_element='', description='', examples='', is_prior=True,
                 provenance_id='', notes='', manager=None):
        from motors.objects.motor_card._shared import KIND_AXES
        for axis, value in (('force_principle', force_principle), ('flux_path', flux_path),
                            ('output_motion', output_motion), ('output_quantity', output_quantity),
                            ('commutation', commutation), ('moving_element', moving_element)):
            if value and value not in KIND_AXES[axis]:
                raise ValueError('%s %r not in %s' % (axis, value, KIND_AXES[axis]))
        self.name = name
        self.display_name = display_name
        #: number of phases the drive switches
        self.phases = phases
        self.force_principle = force_principle
        self.flux_path = flux_path
        self.output_motion = output_motion
        self.output_quantity = output_quantity
        self.commutation = commutation
        self.moving_element = moving_element
        #: how it makes its force, in plain words
        self.description = description
        self.examples = examples
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
