"""
@module motors.objects.drive_unit.MechanicalDriveUnitGenerator

Row class MechanicalDriveUnitGenerator of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: "a
complete model we can use to solve the shoulder-case first"; "Mechanical Drivers made from our own custom motors").
The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalDriveUnitGenerator(treeObject):
    """ONE WAY OF BUILDING A WHOLE DRIVE UNIT FOR A REQUEST out of the three engines: which motor arrangement (one or
    a gang), how the reduction is chosen and sized, which position sensing, which interconnects the finished unit has.
    The row names the function that does it and holds every choice as a knob with its meaning and basis
    (parameters_json), so a different way of building a unit is a new row, not a code branch."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', model_ref='', status='', parameters_json='{}',
                 interconnects_json='[]', gaps_json='[]', basis='', is_prior=True, provenance_id='', notes='',
                 manager=None):
        #: 'mdug-<what>'.
        self.name = name
        self.label = label
        self.description = description
        #: 'package.module:function' (manager, request row, knobs, inputs) -> the solved unit.
        self.model_ref = model_ref
        #: 'built' | 'named'.
        self.status = status
        #: {knob: {default, meaning, basis}}.
        self.parameters_json = parameters_json
        #: [{kind_ref, arrangement}] - the interconnects a unit built this way has, as MechanicalDriveInterconnect rows.
        self.interconnects_json = interconnects_json
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
