"""@module mech.objects.catalog.MechFeatureKind

One value MechFeature.kind may take, as a row (embedded review R-12, slice dma-1). Seeded from
catalog._shared.FEATURE_KINDS with the names unchanged, plus the reserved kinds that have no user yet."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFeatureKind(treeObject):
    """One value MechFeature.kind may take: the geometric nature of a foothold (thread, slot, bore, face ...).
    A reserved kind is named for later work and has no feature using it yet."""

    @treeObjectInit
    def __init__(self, name='', label='', reserved='no', meaning='', provenance_id='', manager=None):
        self.name = name  #: the kind exactly as MechFeature.kind writes it ('thread', 'mount_face')
        self.label = label  #: title
        self.reserved = reserved  #: 'yes' while no seeded feature uses it (named for later work)
        self.meaning = meaning  #: what a feature of this kind is, in plain words
        self.provenance_id = provenance_id  #: slice that seeded the row
