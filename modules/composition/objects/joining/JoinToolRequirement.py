"""
@module composition.objects.joining.JoinToolRequirement

Row class JoinToolRequirement of the composition module (arc join).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JoinToolRequirement(treeObject):
    """What it is: ONE THING A JOIN PROCESS NEEDS: a machine, a force, power, a consumable, an inspection or a record. A
    number only where a source prints one."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 process_ref: str = '',
                 kind: str = '',
                 need: str = '',
                 value: float = 0.0,
                 low: float = 0.0,
                 high: float = 0.0,
                 unit: str = '',
                 context: str = '',
                 provided_by_json: str = '[]',
                 source_ref: str = '',
                 quote: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.process_ref = process_ref
        self.kind = kind  #: TOOL_KINDS
        self.need = need
        self.value = value  #: 0 with unit empty = no number stated
        self.low = low
        self.high = high
        self.unit = unit
        self.context = context  #: what the number was printed for
        self.provided_by_json = provided_by_json  #: names of rows that can provide it (openmachines OpenDesignProject, EngineeredItem); data references
        self.source_ref = source_ref
        self.quote = quote
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
