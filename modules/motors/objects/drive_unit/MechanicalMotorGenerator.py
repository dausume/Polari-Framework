"""
@module motors.objects.drive_unit.MechanicalMotorGenerator

Row class MechanicalMotorGenerator of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: "engine
generators for different kinds of engines with different parameters"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalMotorGenerator(treeObject):
    """ONE KIND OF MOTOR AND THE MODEL THAT ANSWERS FOR IT in the motor engine's one shape: the topology it covers, the
    function behind the engine, the parameters a design of this kind states, and the stator tooth generators it takes.
    The engine looks a design's topology up here, so another kind of motor is another row. A kind whose own model
    exists but does not yet answer in the engine's shape is a row that says not-joined and names that model."""

    @treeObjectInit
    def __init__(self, name='', label='', topology='', motor_kind='', model_ref='', own_model='', parameters_json='{}',
                 stator_tooth_generators_json='[]', details_json='[]', status='not-built', source='', gaps_json='[]',
                 basis='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mmg-<topology>'.
        self.name = name
        self.label = label
        #: MotorDesignDefinition.topology this row answers for.
        self.topology = topology
        #: permanent-magnet | switched-reluctance | hybrid: how torque is made.
        self.motor_kind = motor_kind
        #: 'package.module:function' open_motor(manager, row, conditions, patch, detail, winding) behind the engine.
        self.model_ref = model_ref
        #: the module that holds this kind's own model, whether or not it is joined to the engine.
        self.own_model = own_model
        #: {parameter of a design's params_json: what it is}.
        self.parameters_json = parameters_json
        #: MechanicalStatorToothGenerator rows a design of this kind may name.
        self.stator_tooth_generators_json = stator_tooth_generators_json
        #: levels of detail the model answers at: card, field.
        self.details_json = details_json
        #: built | not-joined | not-built.
        self.status = status
        self.source = source
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
