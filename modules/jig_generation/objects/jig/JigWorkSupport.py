"""
@module jig_generation.objects.jig.JigWorkSupport

Row class JigWorkSupport of the jig_generation module (arc jgn): workholding, grouped with the jigs.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JigWorkSupport(treeObject):
    """What it is: ONE THING THAT HOLDS A JIG OR A PART UP DURING ASSEMBLY OR FOLDING: a bench (any flat table),
    a sawhorse, an assembly stand, a roller stand. Its top height and size, the mount interfaces it offers (clamp
    edge, bolt pattern, dog holes, T-track) and how it is made (bought, own design). A load rating counts only from
    that exact support's own data or our own test (a part-scoped value); with none the mounting check says unknown."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = '', top_height_mm: float = 0.0, top_size_json: str = '{}', mount_refs_json: str = '[]', load_rating_N: float = 0.0, load_rating_source: str = '', design_status: str = 'not-designed', basis: str = '', strategy_ref: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'support:bench-edge', ...
        self.display_name = display_name
        self.kind = kind  #: SUPPORT_KINDS
        self.top_height_mm = top_height_mm  #: 0 = not stated
        self.top_size_json = top_size_json  #: {"x_mm", "y_mm"}
        self.mount_refs_json = mount_refs_json  #: JigMountInterface names it offers
        self.load_rating_N = load_rating_N  #: 0 = not known
        self.load_rating_source = load_rating_source  #: part-scoped datasheet / own test
        self.design_status = design_status  #: 'bought' / 'own-design' / 'not-designed' / 'any'
        self.basis = basis
        self.strategy_ref = strategy_ref  #: JigStrategy that generates it, when one exists
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
