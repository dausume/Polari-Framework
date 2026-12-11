"""
@module material_origami.objects.origami.OrigamiFoldLine

Row class OrigamiFoldLine of the material_origami module (arc mor).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiFoldLine(treeObject):
    """What it is: ONE FOLD in one sheet: where it runs (polyline, mm, sheet frame), mountain or valley (FOLD
    assignment), the target angle, inside radius, the line pattern it is cut with and that pattern's parameters,
    its place in the fold order, and the route it is folded by (hand with a jig, or machine with a jig, D-plw-12).
    Maps 1:1 to a FOLD `edges_*` entry."""

    @treeObjectInit
    def __init__(self, name: str = '', sheet_ref: str = '', polyline_json: str = '[]', assignment: str = 'V',
                 fold_angle_deg: float = 90.0, inside_radius_mm: float = 0.0, line_pattern_ref: str = 'line-plain',
                 pattern_params_json: str = '{}', bridge_fraction: float = 1.0, fold_order: int = 0,
                 overbend_deg: float = 0.0, relief_json: str = '{}', route: str = 'hand', lever_m: float = 0.5,
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.sheet_ref = sheet_ref
        self.polyline_json = polyline_json      #: [[x, y], ...] mm; the fold width b is its length
        self.assignment = assignment            #: FOLD_ASSIGNMENTS
        self.fold_angle_deg = fold_angle_deg
        self.inside_radius_mm = inside_radius_mm
        self.line_pattern_ref = line_pattern_ref
        self.pattern_params_json = pattern_params_json  #: actual values in multiples of t: {'kerf_t': 0.3, ...}
        self.bridge_fraction = bridge_fraction  #: phi actually cut (1 = plain)
        self.fold_order = fold_order
        self.overbend_deg = overbend_deg        #: springback allowance
        self.relief_json = relief_json
        self.route = route                      #: ROUTES
        self.lever_m = lever_m                  #: hand route: lever length on the fold leaf
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
