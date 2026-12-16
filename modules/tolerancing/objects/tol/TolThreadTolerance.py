"""
@module tolerancing.objects.tol.TolThreadTolerance

Row class TolThreadTolerance of the tolerancing module (arc gdt, gdt-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolThreadTolerance(treeObject):
    """What it is: ONE TOLERANCED ISO METRIC SCREW THREAD of a feature: its designation (M10x1.25-6g, M6-6H, or just
    M8 - no class written means medium 6H / 6g by IS 14962-1 clause 5.2), whether it is internal or external, and
    the length of engagement when known (it decides the S / N / L group). Limits are derived, never stored."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', feature_ref: str = '', kind: str = 'external', designation: str = '', engagement_mm: str = '', source_ref: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.feature_ref = feature_ref  #: the feature this thread belongs to (e.g. a MechFeature name)
        self.kind = kind  #: THREAD_KINDS: internal | external
        self.designation = designation  #: 'M10x1.25-6g'; pitch may be omitted for the coarse series
        self.engagement_mm = engagement_mm  #: number as text; '' = not known (group N assumed, as the standard says)
        self.source_ref = source_ref  #: TolSource or a drawing / datasheet
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
