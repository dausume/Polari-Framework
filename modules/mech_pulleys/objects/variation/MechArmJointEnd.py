"""
@module mech_pulleys.objects.variation.MechArmJointEnd

Row class MechArmJointEnd of the mech_pulleys module, one class per file. Arc oaf (OpenArm with our own drives). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechArmJointEnd(treeObject):
    """THE OUTPUT END OF ONE DRIVE UNIT AS IT IS TO BE MADE: which drive, the gears of its last stage whose planets it carries, and what hangs beyond it. mech-joint-end turns it into pieces with their solids, checks and
    the weight of the whole unit."""

    @treeObjectInit
    def __init__(self, name='', drive_ref='', stage_json='{}', stage_basis='', hung_kg=None, hung_at_mm=None, hung_basis='', turn_thread_mm=None, is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: MechArmJointDrive
        self.drive_ref = drive_ref
        #: JSON {sun_teeth, planet_teeth, planets, module_mm, face_width_mm} of the last stage
        self.stage_json = stage_json
        self.stage_basis = stage_basis
        #: weight beyond the joint, kg, and how far along its axis from the front bearing it hangs
        self.hung_kg = hung_kg
        self.hung_at_mm = hung_at_mm
        self.hung_basis = hung_basis
        #: screws in the flange where the bracket is ours and not the maker's; None = the maker's thread (MechArmJointFace)
        self.turn_thread_mm = turn_thread_mm
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
