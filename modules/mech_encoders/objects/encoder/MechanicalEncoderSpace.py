"""
@module mech_encoders.objects.encoder.MechanicalEncoderSpace

Row class MechanicalEncoderSpace of the mech_encoders module, one class per file. Arc mdg. The class docstring is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalEncoderSpace(treeObject):
    """WHERE A SIZING SEARCH LOOKS for position sensing: the tooth counts a vernier pair may have and the rules the
    answers are listed by. Every range and rule states where it comes from in basis_json; one nobody published is
    marked KNOB."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', ranges_json='{}', rules_json='{}', basis_json='{}',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mes-<what>', e.g. 'mes-vernier-small'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: {motor_side_teeth [lo, hi], tooth_difference [..], modules_mm [..]}.
        self.ranges_json = ranges_json
        #: {decode_margin_min, list_max}.
        self.rules_json = rules_json
        #: {key of ranges_json or rules_json: where the value comes from}.
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
