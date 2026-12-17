"""
@module composition.objects.joining.JoinCriterion

Row class JoinCriterion of the composition module (arc join).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JoinCriterion(treeObject):
    """What it is: ONE THRESHOLD FROM ONE STANDARD, EDITION OR DESIGN RULE that a joint can be judged by. Several criteria
    on the same quantity live side by side (IS 9595 and a NASA specification both limit misalignment) and are judged
    separately, never blended. `rule_json` gives the limit: a list of terms, the smallest (combine min) or largest governs."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 source_ref: str = '',
                 clause: str = '',
                 process_refs_json: str = '[]',
                 check_kind: str = 'limit',
                 quantity: str = '',
                 sense: str = 'max',
                 rule_json: str = '{}',
                 unit: str = '',
                 applies_json: str = '{}',
                 pairs_json: str = '[]',
                 stage: str = '',
                 quote: str = '',
                 reading_note: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.source_ref = source_ref  #: JoinSource
        self.clause = clause
        self.process_refs_json = process_refs_json  #: JoinProcess names it applies to
        self.check_kind = check_kind  #: CHECK_KINDS: limit | pair-listed
        self.quantity = quantity  #: QUANTITIES: gap_mm, mismatch_mm, peaking_deg, carbon_equivalent, material_pair
        self.sense = sense  #: max | min
        self.rule_json = rule_json  #: {'terms': [{'const': 1.5} | {'frac': 0.2, 'of': 't_thin_mm'}], 'combine': 'min'}
        self.unit = unit
        self.applies_json = applies_json  #: {'joint_forms': [...], 'material_groups': [...], 't_mm': {'of','low','high','low_open','high_open'}}
        self.pairs_json = pairs_json  #: pair-listed: the listed material pairs
        self.stage = stage  #: before-welding | after-welding | design
        self.quote = quote  #: the words or table row as printed
        self.reading_note = reading_note  #: how it was read, misprints included
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
