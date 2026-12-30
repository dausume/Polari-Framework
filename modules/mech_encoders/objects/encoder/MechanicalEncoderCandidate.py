"""
@module mech_encoders.objects.encoder.MechanicalEncoderCandidate

Row class MechanicalEncoderCandidate of the mech_encoders module, one class per file. Arc mdg. The class docstring is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalEncoderCandidate(treeObject):
    """ONE POSITION SENSING SET AS IT ANSWERS A NEED, in the same shape whether it was published or sized by the search:
    absolute range, how much sensor error the turn count survives, resolution at the output, angle lag at speed, the
    magnet's field at the sensor, and what is left out. Written by the mech-encoder analyses when given a name to save
    under; never seeded, never hand-edited. A value nobody can give is null and named in gaps_json."""

    @treeObjectInit
    def __init__(self, name='', encoder_ref='', space_ref='', status='unknown', sensing_json='{}', need_json='{}',
                 span_json='{}', decode_json='{}', resolution_json='{}', timing_json='{}', field_json='{}',
                 items_json='[]', gaps_json='[]', basis='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        #: MechanicalEncoderDefinition it answers for; '' = sized by a search.
        self.encoder_ref = encoder_ref
        #: MechanicalEncoderSpace the search looked in; '' = not from a search.
        self.space_ref = space_ref
        #: ok | not-met | unknown.
        self.status = status
        #: as MechanicalEncoderDefinition.sensing_json.
        self.sensing_json = sensing_json
        #: what was asked: {ratio, absolute_output_turns, output_resolution_deg, speed_rad_s, pole_pairs, ...}.
        self.need_json = need_json
        #: {motor_turns, output_turns, basis}.
        self.span_json = span_json
        #: {step_deg, allowed_error_deg, error_deg, margin, basis}.
        self.decode_json = decode_json
        #: {counts_per_turn, motor_step_deg, output_step_deg, basis}.
        self.resolution_json = resolution_json
        #: {lag_deg, electrical_lag_deg, turn_per_sample_deg, basis}.
        self.timing_json = timing_json
        #: {field_per_remanence, field_t, runout_error_deg, stray_error_deg, basis}.
        self.field_json = field_json
        #: [{item, unit, have, need, status}] one line per need.
        self.items_json = items_json
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
