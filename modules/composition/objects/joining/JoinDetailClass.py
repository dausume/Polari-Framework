"""
@module composition.objects.joining.JoinDetailClass

Row class JoinDetailClass of the composition module (arc join, join-3).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JoinDetailClass(treeObject):
    """What it is: ONE FATIGUE CLASS OF ONE STANDARD: the weld details that belong to it, and the stress they may carry
    for how many cycles. The shape and finish of a weld set its class; stronger steel does not change it (IS 1024 5.4.1)."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 source_ref: str = '',
                 letter: str = '',
                 clause: str = '',
                 cycles_json: str = '[]',
                 table_json: str = '{}',
                 details_json: str = '[]',
                 corrections_json: str = '[]',
                 floor_class_ref: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.source_ref = source_ref  #: JoinSource
        self.letter = letter
        self.clause = clause  #: the table and its page
        self.cycles_json = cycles_json  #: the table's cycle columns
        self.table_json = table_json  #: {'tension': [[ratio, f per column (MPa)]], 'compression': [...]}; null = a printed dash
        self.details_json = details_json  #: [{key, clause, text, joint_forms, direction, process_refs, stress_at, also, needs}]
        self.corrections_json = corrections_json  #: printed values not used as printed: [{side, ratio, cycles, printed, used, why}]
        self.floor_class_ref = floor_class_ref  #: stresses at or below this class's last column are ignored (5.3.2 a)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
