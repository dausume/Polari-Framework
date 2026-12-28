"""
@module motors.objects.drive_unit.MechanicalGearboxDefinition

Row class MechanicalGearboxDefinition of the motors module, one class per file. Arc mdg (Dustin 2026-12-27: "independent
engines for the 3 and designing the interconnects to use those engines together"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalGearboxDefinition(treeObject):
    """ONE GEARBOX: reduction stages in series, input to output, that a drive unit points at by name. Holds what the
    gearbox engine needs and nothing about the motor or the encoder. A GearTrainDefinition is a graph of gears on fixed
    shafts; planets orbit, so planetary stages are held here."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', stages_json='[]', source_json='{}',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'gbx-<unit or design>', e.g. 'gbx-yh-jm1'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: [{kind 'planetary', sun_teeth, planet_teeth, ring_teeth, planets, module_mm, *_shift, face_width_mm,
        #: material, configuration, tooth_profiles, basis}] input to output.
        self.stages_json = stages_json
        #: {repo, commit, licences, read}.
        self.source_json = source_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
