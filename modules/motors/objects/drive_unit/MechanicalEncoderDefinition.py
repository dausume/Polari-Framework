"""
@module motors.objects.drive_unit.MechanicalEncoderDefinition

Row class MechanicalEncoderDefinition of the motors module, one class per file. Arc mdg (Dustin 2026-12-27: "independent
engines for the 3 and designing the interconnects to use those engines together"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalEncoderDefinition(treeObject):
    """ONE POSITION SENSING SET of a drive unit: the angle sensors and the tooth pair that couples them. Holds what the
    encoder engine needs; the reduction it is read through comes over the gearbox-encoder interconnect."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', sensing_json='{}', source_json='{}',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'enc-<unit or design>', e.g. 'enc-yh-jm1'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: {sensors, vernier_teeth [motor-side, beside], vernier_module_mm, gear_material, magnet, basis}.
        self.sensing_json = sensing_json
        #: {repo, commit, licences, read}.
        self.source_json = source_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
