"""
@module mech_fasteners.objects.fastener.MechScrewAdvice

Row class MechScrewAdvice of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechScrewAdvice(treeObject):
    """ONE PIECE OF ADVICE ON A SCREW'S GEOMETRY, and when it applies: conditions on what was worked out (how much the grain matters
    to a pull and to a push, how sideways the load is, how the piece is shaped), never on a material's name."""

    @treeObjectInit
    def __init__(self, name='', order=None, when_json='{}', geometry='', how='', because='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        #: smaller comes first
        self.order = order
        #: {measure: value | [least, most] (null = open)}; all must hold. Measures: grain_pull, grain_turn, side_share, shaping,
        #: kind, best_lean_deg, nut_can_turn, for_years, axis_from_vertical_deg, sizes_enough
        self.when_json = when_json
        #: the shape or way suggested, short
        self.geometry = geometry
        #: what to do
        self.how = how
        #: why, in terms of the measures
        self.because = because
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
