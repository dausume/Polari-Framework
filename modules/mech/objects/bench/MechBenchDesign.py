"""@module mech.objects.bench.MechBenchDesign

One Assembly Bench design, latest revision (the row form of bench_store's designs table). body_json is the design exactly as the Bench sent it; objects_json the mechanical rows it compiled to. Revision-checked saves: a save names the revision it started from and is refused when a newer one exists."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBenchDesign(treeObject):
    """One Assembly Bench design, latest revision (the row form of bench_store's designs table). body_json is the design exactly as the Bench sent it; objects_json the mechanical rows it compiled to. Revision-checked saves: a save names the revision it started from and is refused when a newer one exists."""

    @treeObjectInit
    def __init__(self, name='', display_name='', revision=0, body_json='{}', objects_json='{}', saved_at='', manager=None):
        self.name = name  #: unique row key
        self.display_name = display_name  #: the design's name on the Bench
        self.revision = revision  #: saved revision; 0 = never saved
        self.body_json = body_json  #: the design as the Bench sent it (parts, steps, ground)
        self.objects_json = objects_json  #: compiled mechanical rows by class
        self.saved_at = saved_at  #: ISO time of the last save
