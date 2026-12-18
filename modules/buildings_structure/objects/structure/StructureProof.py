"""
@module buildings_structure.objects.structure.StructureProof

Row class StructureProof of the buildings_structure module (arc bld, slice bld-6).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StructureProof(treeObject):
    """What it is: ONE PUBLISHED BEAM CASE THE ENGINE MUST REPRODUCE before any of its results is shown: a loading
    figure from a published design aid, with each formula it prints.
    Related concepts: BuildingSource (`source_ref`) for the publication; custom/pynite_bridge.py runs every proof and
    refuses member results while any of them fails.
    How it is measured or derived: `spans_json` and `supports_json` describe the beam left to right, the load is uniform
    over every span. The inputs (`span_mm`, `load_N_per_mm`, `E_MPa`, `I_mm4`) are ours and arbitrary: the published
    thing is each formula's coefficient, in `expected_json` as {quantity, at, form, num, den, printed, tolerance,
    tolerance_why}. A tolerance is the engine's arithmetic (1e-9) unless the source prints a rounded coefficient, and
    then it is that rounding, stated."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 source_ref: str = '',
                 figure: str = '',
                 quote: str = '',
                 spans_json: str = '[1]',
                 supports_json: str = '[]',
                 span_mm: float = 0.0,
                 load_N_per_mm: float = 0.0,
                 E_MPa: float = 0.0,
                 I_mm4: float = 0.0,
                 expected_json: str = '[]',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.source_ref = source_ref
        self.figure = figure
        self.quote = quote
        self.spans_json = spans_json  #: span lengths as multiples of span_mm, left to right
        self.supports_json = supports_json  #: SUPPORTS, one per node (spans + 1)
        self.span_mm = span_mm
        self.load_N_per_mm = load_N_per_mm
        self.E_MPa = E_MPa
        self.I_mm4 = I_mm4
        self.expected_json = expected_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
