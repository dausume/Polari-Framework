"""
@module printing_suite.objects.printing.PrintPartOutcome

PrintPartOutcome — how many of one part came out of one plate good.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PrintPartOutcome(treeObject):
    """What it is: one part on one printed plate: how many were tried, how many failed by themselves, how many were good but lost because another
    failure stopped the plate. `PrintOutcome` is about the whole job; failure rates per part, machine and model need this row.
    Related concepts: `PrintJob` (`print_job`), `FabMachine` (`machine`), `PrintOutcome`.
    How it is measured: counted by whoever takes the plate off. A row with `tried` 0 says nothing. `stopped_plate` is 'yes', 'no' or '' (not noted).
    """

    @treeObjectInit
    def __init__(self, name: str = '', print_job: str = '', machine: str = '', model: str = '', part: str = '', material: str = '', tried: int = 0,
                 failed: int = 0, lost_with_plate: int = 0, stopped_plate: str = '', failed_at_s: float = -1.0, cause: str = '', printed_at: str = '',
                 counted_by: str = '', notes: str = ''):
        self.name = name
        self.print_job = print_job
        self.machine = machine
        self.model = model
        self.part = part
        self.material = material
        self.tried = tried
        self.failed = failed
        self.lost_with_plate = lost_with_plate
        self.stopped_plate = stopped_plate
        self.failed_at_s = failed_at_s
        self.cause = cause
        self.printed_at = printed_at
        self.counted_by = counted_by
        self.notes = notes
