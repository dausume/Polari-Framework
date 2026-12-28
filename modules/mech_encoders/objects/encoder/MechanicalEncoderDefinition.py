"""
@module mech_encoders.objects.encoder.MechanicalEncoderDefinition

Row class MechanicalEncoderDefinition of the mech_encoders module, one class per file. Arc mdg (Dustin 2026-12-27: "independent
engines for the 3 and designing the interconnects to use those engines together"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalEncoderDefinition(treeObject):
    """ONE POSITION SENSING SET of a drive unit: the angle sensors and the tooth pair that couples them. Holds what the
    mech-encoder analyses need; the reduction it is read through comes over the gearbox-encoder interconnect. A sensor
    figure the source does not state is left out, never filled in."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', sensing_json='{}', source_json='{}',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'enc-<unit or design>', e.g. 'enc-yh-jm1'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: {sensors, vernier_teeth [motor-side, beside], vernier_module_mm, gear_material, magnet, magnet_d_mm,
        #: magnet_t_mm, air_gap_mm, remanence_t, counts_per_turn, sensor_error_deg, pair_backlash_deg, delay_s,
        #: sample_hz, max_speed_rad_s, field_min_t, field_max_t, basis}: only what a source states.
        self.sensing_json = sensing_json
        #: {repo, commit, licences, read}.
        self.source_json = source_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
