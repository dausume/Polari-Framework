"""
@module mech_rails.objects.rail.MechRailReference

Row class MechRailReference of the mech_rails module (arc mrl-1), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechRailReference(treeObject):
    """What it is:
    ONE CITED REFERENCE ROW FOR LINEAR GUIDES: one size or profile of one standard family, one rule table, or one
    openly licensed generator. family and ident say what it is (e.g. family htd, ident 5M); table names the table it
    came from; data_json holds the full cited row exactly as researched (every dimension, rating and rule, None where
    the source states nothing - never guessed); evidence_json says per value whether it is V (maker / standard body
    page), I (third party), D (derived) or A (assumption); source names where it came from (keys resolve in the
    research note's source register). Checks read these rows; the code-owned ones follow the code (_converge)."""

    @treeObjectInit
    def __init__(self, name: str = '', family: str = '', ident: str = '', table: str = '', standard: str = '',
                 data_json: str = '{}', evidence_json: str = '""', source: str = '', note: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<module prefix>-<family>-<ident>'
        self.family = family
        self.ident = ident
        self.table = table
        self.standard = standard
        self.data_json = data_json
        self.evidence_json = evidence_json
        self.source = source
        self.note = note
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
