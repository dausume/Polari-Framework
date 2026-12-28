"""
@module mech_gearbox.objects.gearbox.MechanicalGearboxDefinition

Row class MechanicalGearboxDefinition of the mech_gearbox module, one class per file. Arc mdg. The class docstring is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalGearboxDefinition(treeObject):
    """ONE GEARBOX: reduction stages in series, input to output, that a drive unit or an axis drivetrain points at by
    name. Holds nothing about the motor or the encoder. A GearTrainDefinition is a graph of gears on fixed
    shafts; planets orbit, so planetary stages are held here."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', stages_json='[]', source_json='{}',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'gbx-<unit or design>', e.g. 'gbx-yh-jm1'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: [{kind 'planetary', sun_teeth, planet_teeth, ring_teeth, planets, module_mm, *_shift, face_width_mm,
        #: material, configuration, tooth_profiles, basis}] input to output. tooth_profiles holds MEASURED teeth
        #: ({sun, planet, ring: {tip_radius_mm, r_t_mm}}); without it the teeth are generated from the counts, module
        #: and shifts. A positive *_shift makes that member's tooth thicker at the pitch circle.
        self.stages_json = stages_json
        #: {repo, commit, licences, read}.
        self.source_json = source_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
