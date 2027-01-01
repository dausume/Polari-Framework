"""
@module waste_conversion.objects.waste.WasteCompositeSample

Row class WasteCompositeSample of the waste_conversion module.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class WasteCompositeSample(treeObject):
    """What it is: one measured sample of a carbon-filled material from a paper or patent.
    Related concepts: WasteComposite.sample_matrix finds the samples that belong to it.
    How it is measured or derived: read from the source named in source and place; None = not stated there. None of these
    samples held carbon from a carbon monoxide waste line."""

    @treeObjectInit
    def __init__(self, name: str = '', matrix: str = '', carbon: str = '', load_wt: float = None, load_phr: float = None,
                 resistivity_ohm_m: float = None, sheet_ohm_sq: float = None, electrical_note: str = '',
                 strength_mpa: float = None, strength_note: str = '', wear_note: str = '', source: str = '', place: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.matrix = matrix
        self.carbon = carbon
        self.load_wt = load_wt                      #: % by weight
        self.load_phr = load_phr                    #: parts per hundred parts of rubber
        self.resistivity_ohm_m = resistivity_ohm_m
        self.sheet_ohm_sq = sheet_ohm_sq
        self.electrical_note = electrical_note
        self.strength_mpa = strength_mpa
        self.strength_note = strength_note
        self.wear_note = wear_note
        self.source = source
        self.place = place
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
