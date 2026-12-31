"""
@module printing_suite.objects.printing.PrintPartTime

PrintPartTime — how long one part takes on one printer model, alone and in company.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PrintPartTime(treeObject):
    """What it is: a plate of n of this part takes `wait_s + n * each_s`. `wait_s` is what a small part waits for its own thin layers to cool; on a
    shared plate that wait is filled with the other parts, which is why packing small parts saves time and packing large ones does not.
    Related concepts: `GcodeArtifact.estimated_seconds` (where it comes from), `PrintOutcome.actual_seconds` (what replaces it).
    How it is derived: from slicing the part alone and in a group; `slices_json` holds those slices.
    """

    @treeObjectInit
    def __init__(self, name: str = '', part: str = '', model: str = '', wait_s: float = 0.0, each_s: float = 0.0, grams: float = 0.0, size_mm_json: str = '[]',
                 slices_json: str = '[]', basis: str = '', is_prior: bool = True, notes: str = ''):
        self.name = name
        self.part = part
        self.model = model
        self.wait_s = wait_s
        self.each_s = each_s
        self.grams = grams
        self.size_mm_json = size_mm_json
        self.slices_json = slices_json
        self.basis = basis
        self.is_prior = is_prior
        self.notes = notes
