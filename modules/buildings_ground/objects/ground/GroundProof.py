"""
@module buildings_ground.objects.ground.GroundProof

Row class GroundProof of the buildings_ground module (arc bld, slice bld-7).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class GroundProof(treeObject):
    """What it is: ONE PUBLISHED WORKED EXAMPLE THE GROUND FORMULAE MUST REPRODUCE before any of their results is shown:
    a footing, a soil, a method, and the ultimate bearing capacity the source prints for them.
    Related concepts: BuildingSource (`source_ref`) for the publication; custom/ground_checks.py runs every proof and
    refuses to answer while any of them fails.
    How it is measured or derived: `inputs_json` holds the example's inputs in the units the source prints
    (`unit_system`), named as custom/em1905.bearing names them. `printed_q_u` is the answer as printed.
    `printed_parts_json` holds the intermediate numbers the source prints on the way ({path, printed}), each compared
    too. The source carries two or three figures through each step, so a tolerance is a rounding tolerance and
    `tolerance_why` says so; `known_slips` names any step where the source's own arithmetic departs from its own
    formula, which is then not compared."""

    @treeObjectInit
    def __init__(self, name: str = '',
                 display_name: str = '',
                 source_ref: str = '',
                 paragraph: str = '',
                 quote: str = '',
                 method: str = '',
                 unit_system: str = 'ksf-ft-kip',
                 inputs_json: str = '{}',
                 printed_q_u: float = 0.0,
                 printed_parts_json: str = '[]',
                 tolerance: float = 0.0,
                 parts_tolerance: float = 0.0,
                 tolerance_why: str = '',
                 known_slips: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.source_ref = source_ref
        self.paragraph = paragraph
        self.quote = quote
        self.method = method  #: em1905.METHODS
        self.unit_system = unit_system  #: UNIT_SYSTEMS
        self.inputs_json = inputs_json
        self.printed_q_u = printed_q_u
        self.printed_parts_json = printed_parts_json
        self.tolerance = tolerance  #: relative, on q_u
        self.parts_tolerance = parts_tolerance  #: relative, on each printed part
        self.tolerance_why = tolerance_why
        self.known_slips = known_slips
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
