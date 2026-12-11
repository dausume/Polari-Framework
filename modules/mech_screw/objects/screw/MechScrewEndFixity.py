"""
@module mech_screw.objects.screw.MechScrewEndFixity

Row class MechScrewEndFixity of the mech_screw module (arc msr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechScrewEndFixity(treeObject):
    """What it is: ONE WAY A SCREW'S ENDS ARE HELD (fixed-free, pinned-pinned, fixed-pinned, fixed-fixed), with the
    first-mode factor beta1*L for whirl and the effective-length factor K for buckling, each with its own label."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', beta1L: float = 0.0, beta_label: str = 'V', K: float = 0.0, K_label: str = 'V', source: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'fixity:fixed-pinned'
        self.display_name = display_name
        self.beta1L = beta1L
        self.beta_label = beta_label
        self.K = K
        self.K_label = K_label
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
