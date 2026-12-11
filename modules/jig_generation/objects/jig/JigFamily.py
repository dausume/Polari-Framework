"""
@module jig_generation.objects.jig.JigFamily

Row class JigFamily of the jig_generation module (arc jgn).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JigFamily(treeObject):
    """What it is: ONE KIND OF JOB A JIG DOES: load nuts, hold nuts while fastening, fold a sheet line, close a
    seam, clinch, press a merge stack, place a unit, make or hold a thread. Its strategies are the alternative jigs
    for that job, tried in order."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', stage: str = '', purpose: str = '', default_material: str = '', consumer_module: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'jig-family:nut-load', ...
        self.display_name = display_name
        self.stage = stage  #: STAGES
        self.purpose = purpose
        self.default_material = default_material
        self.consumer_module = consumer_module  #: module whose operations use it: 'mech', 'material_origami', 'mech_screw'
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
