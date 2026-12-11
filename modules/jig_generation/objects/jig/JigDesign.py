"""
@module jig_generation.objects.jig.JigDesign

Row class JigDesign of the jig_generation module (arc jgn).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JigDesign(treeObject):
    """What it is: ONE GENERATED JIG DESIGN, named by the hash of its generator version, knobs and geometry spec, so
    identical uses share one design. Holds the MathShape spec (csg rows, or a cut of base minus tool) and the derived
    sizes. Written only by a generator run; a read-only analysis returns the same dict without storing it."""

    @treeObjectInit
    def __init__(self, name: str = '', strategy_ref: str = '', knob_set_ref: str = '', spec_json: str = '{}', design_json: str = '{}', material: str = '', source_refs_json: str = '[]', generator_version: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'jig:<sha12>'
        self.strategy_ref = strategy_ref
        self.knob_set_ref = knob_set_ref
        self.spec_json = spec_json
        self.design_json = design_json
        self.material = material
        self.source_refs_json = source_refs_json  #: the rows it was generated from
        self.generator_version = generator_version
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
