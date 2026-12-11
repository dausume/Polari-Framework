"""
@module jig_generation.objects.jig.JigMountInterface

Row class JigMountInterface of the jig_generation module (arc jgn): workholding, grouped with the jigs.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JigMountInterface(treeObject):
    """What it is: ONE WAY A JIG FASTENS TO A SUPPORT: a clamp on a flat land at the support's edge (C- / F-clamp, its
    throat and jaw opening), a bolt pattern, bench dog holes, a T-track. The jig design carries matching lands or
    holes; the mounting check holds the jig's reaction (fold torque, press force) against the clamps' rated force -
    rated only from the clamp's own data (part-scoped), else unknown."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', kind: str = '', params_json: str = '{}', clamp_rating_N: float = 0.0, clamp_rating_source: str = '', basis: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'mount:clamp-edge', ...
        self.display_name = display_name
        self.kind = kind  #: MOUNT_KINDS
        self.params_json = params_json  #: stated knobs: land size, clamp count, throat, hole pattern
        self.clamp_rating_N = clamp_rating_N  #: 0 = not known
        self.clamp_rating_source = clamp_rating_source
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
