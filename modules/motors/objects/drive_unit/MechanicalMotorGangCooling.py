"""
@module motors.objects.drive_unit.MechanicalMotorGangCooling

Row class MechanicalMotorGangCooling of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: "we may want
to implement ganging of motors within a single Drive Unit"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalMotorGangCooling(treeObject):
    """HOW THE MOTORS OF A GANG SIT BESIDE EACH OTHER, as far as heat goes: one row per case the motor engine can
    answer (motors.custom.motor_engine.open_gang). A drive unit names one. The row says which places a unit
    can have in the gang, what the motor's own model is told at each, at which levels of detail, the gap between
    units (which gives the gang's length), and what the case leaves out. A new case is a new row."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', positions_json='[]', details_json='[]', gap_mm=None,
                 not_modelled_json='[]', basis='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mgc-<case>'.
        self.name = name
        self.label = label
        self.description = description
        #: [{position, count: 'all' | 'rest' | a number, patch}] - the kinds of place a unit can have in the gang (all
        #: alike; or two ends and the rest in the middle), and the design choices of the motor's own model that tell it
        #: about its neighbours there. In a patch '<n>' is the count and '<gap>' the gap in mm. One motor run per
        #: position: units in different places are cooled differently and so rated differently.
        self.positions_json = positions_json
        #: motor engine details this case is answered at ([] = any: no patch reaches the model).
        self.details_json = details_json
        #: air gap between neighbouring units, mm, when the unit states none. 0 = touching; None = not determined
        #: (so neither is the gang's length).
        self.gap_mm = gap_mm
        self.not_modelled_json = not_modelled_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
