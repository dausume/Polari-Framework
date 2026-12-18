"""
@module composition.objects.joining.JoinProcessFact

Row class JoinProcessFact of the composition module (arc join, join-4).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JoinProcessFact(treeObject):
    """What it is: ONE THING A SOURCE SAYS ABOUT A JOIN PROCESS THAT RANKING USES: whether its hidden flaw can be found
    without destroying the part, or whether a bad joint can be put right. The level is ours; the quote is the source's."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 process_refs_json: str = '[]',
                 aspect: str = '',
                 level: str = '',
                 statement: str = '',
                 failure_mode_ref: str = '',
                 applies_json: str = '{}',
                 source_ref: str = '',
                 clause: str = '',
                 quote: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.process_refs_json = process_refs_json  #: JoinProcess names
        self.aspect = aspect  #: FACT_ASPECTS
        self.level = level  #: FACT_LEVELS[aspect], best first
        self.statement = statement  #: what we take the quote to mean
        self.failure_mode_ref = failure_mode_ref  #: composition FailureModeDefinition, when the fact is about one flaw
        self.applies_json = applies_json  #: {joint_forms: [...]}; empty = every joint
        self.source_ref = source_ref  #: JoinSource
        self.clause = clause
        self.quote = quote
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
