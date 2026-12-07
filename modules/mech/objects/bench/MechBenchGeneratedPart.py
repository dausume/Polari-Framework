"""@module mech.objects.bench.MechBenchGeneratedPart

A Bench-generated catalog entry (printed fixtures, keyed inserts) kept so later sessions can resolve it; written once, never overwritten (INSERT OR IGNORE semantics)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBenchGeneratedPart(treeObject):
    """A Bench-generated catalog entry (printed fixtures, keyed inserts) kept so later sessions can resolve it; written once, never overwritten (INSERT OR IGNORE semantics)."""

    @treeObjectInit
    def __init__(self, name='', kind='', part_name='', definition_json='{}', manager=None):
        self.name = name  #: unique row key
        self.kind = kind  #: MechPartVariant | MechFeature
        self.part_name = part_name  #: catalog key of the generated entry
        self.definition_json = definition_json  #: the generated row exactly as the catalog holds it
