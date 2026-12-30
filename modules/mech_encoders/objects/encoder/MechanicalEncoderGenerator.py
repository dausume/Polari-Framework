"""
@module mech_encoders.objects.encoder.MechanicalEncoderGenerator

Row class MechanicalEncoderGenerator of the mech_encoders module, one class per file. Arc mdg (Dustin 2026-12-28:
"different encoder generators for different kinds of encoders"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalEncoderGenerator(treeObject):
    """ONE KIND OF POSITION SENSING AND HOW IT IS GENERATED: which function gives its absolute range and the error
    its turn count survives, which function lists what it can be for a need, what it takes, and what it cannot do.
    The check and the sizing search name a row of this class (generator), so another kind of encoder is another row,
    and a kind not built yet is a row that says so."""

    @treeObjectInit
    def __init__(self, name='', label='', encoder_kind='', arrangement='', relations_ref='', size_ref='',
                 parameters_json='{}', takes_json='[]', refuses='', status='not-built', is_default=False, source='',
                 gaps_json='[]', basis='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'meg-<what>'.
        self.name = name
        self.label = label
        #: magnetic-angle | optical | inductive | ... what is sensed.
        self.encoder_kind = encoder_kind
        #: how the sensors sit, in words.
        self.arrangement = arrangement
        #: 'package.module:function' (sensing, ratio) -> (span, decode): absolute range and turn-count step.
        self.relations_ref = relations_ref
        #: 'package.module:function' listing what this kind can be for a need, one row each.
        self.size_ref = size_ref
        #: {parameter: {default, meaning, basis}}.
        self.parameters_json = parameters_json
        #: the sensing figures it reads beyond the common ones.
        self.takes_json = takes_json
        self.refuses = refuses
        #: built | not-built.
        self.status = status
        #: the one used when none is named.
        self.is_default = is_default
        self.source = source
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
