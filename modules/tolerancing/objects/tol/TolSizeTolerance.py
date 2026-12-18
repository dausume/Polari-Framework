"""
@module tolerancing.objects.tol.TolSizeTolerance

Row class TolSizeTolerance of the tolerancing module (arc gdt).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolSizeTolerance(treeObject):
    """What it is: ONE TOLERANCED SIZE of a feature, metric: a nominal in mm and either an ISO tolerance class (H7, g6, js6, K7) or
    explicit upper / lower deviations in micrometres. Neither given -> every check that needs it is unknown.
    limit 'min' (or 'max') = a one-sided size: only the lower (upper) deviation, and no greatest (least) size is set."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', feature_ref: str = '', kind: str = 'hole', nominal_mm: float = 0.0, tolerance_class: str = '', upper_dev_um: str = '', lower_dev_um: str = '', limit: str = '', source_ref: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.feature_ref = feature_ref  #: the feature this size belongs to (e.g. a MechFeature name)
        self.kind = kind  #: FEATURE_KINDS
        self.nominal_mm = nominal_mm
        self.tolerance_class = tolerance_class  #: 'H7' / 'g6'; '' = use the deviations
        self.upper_dev_um = upper_dev_um  #: number as text; '' = not given
        self.lower_dev_um = lower_dev_um  #: number as text; '' = not given
        self.limit = limit  #: '' = two-sided; 'min' = least size only; 'max' = greatest size only (gdt_rules.LIMITS)
        self.source_ref = source_ref  #: TolSource or a drawing / datasheet
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
