"""
@module motors.objects.motor_card.MotorForcePrincipleDefinition
Row class MotorForcePrincipleDefinition of the motors module: one class per file. The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorForcePrincipleDefinition(treeObject):
    """The TOP level of the motor categories: how the force arises (arc srf, Dustin 2026-12-21: "PM vs SRM vs PMa-SynRM
    vs ... and then axial vs radial as categories inside those"). `name` is a KIND_AXES['force_principle'] value; every
    MotorKindDefinition sits under one principle and splits by flux_path (radial / axial / transverse ...).

    The other fields hold the foundational design difference between principles (Dustin 2026-12-20): which parts
    exist, which physics models them, how they are driven, how they behave unpowered and how their key material is
    made. `priority` is now / later / reference for development order, with the reason."""

    @treeObjectInit
    def __init__(self, name='', display_name='', short_names='', magnet_needed='', parts='', physics_model='',
                 drive='', unpowered_behaviour='', make_route='', priority='', priority_reason='', description='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        from motors.objects.motor_card._shared import KIND_AXES, PRINCIPLE_PRIORITIES
        if name and name not in KIND_AXES['force_principle']:
            raise ValueError('force principle %r not in %s' % (name, KIND_AXES['force_principle']))
        if priority and priority not in PRINCIPLE_PRIORITIES:
            raise ValueError('priority %r not in %s' % (priority, PRINCIPLE_PRIORITIES))
        self.name = name
        self.display_name = display_name
        #: the usual names of the machines under this principle (SRM, SynRM, PMSM ...)
        self.short_names = short_names
        #: none / rotor magnet / small magnet / field magnet ...
        self.magnet_needed = magnet_needed
        self.parts = parts
        self.physics_model = physics_model
        self.drive = drive
        self.unpowered_behaviour = unpowered_behaviour
        #: how the principle's key material is made or sourced
        self.make_route = make_route
        self.priority = priority
        self.priority_reason = priority_reason
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
