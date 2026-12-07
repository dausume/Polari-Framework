"""
@module shelving.objects.shelving.ShelvingDesign

Row class ShelvingDesign of the shelving module, one class per file (Dustin 2026-11-29: "make a module for shelving
specifically that stores that data"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingDesign(treeObject):
    """ONE CUBBY OR SHELF UNIT AS DESIGNED, at one input revision. name = '<design>@r<revision>' (revision = sha256[:12]
    of the generator, its full parameters and the generated summary). The same inputs rewrite the same row; changed
    inputs (e.g. floor_thickness_mm=4) make a new row beside it; nothing is deleted. assembly_ref names the mech
    MechAssembly the generator wrote (mech-parametric-assembly)."""

    @treeObjectInit
    def __init__(self, name='', design='', revision='', sequence=0, kind='', generator='', parameters_json='{}',
                 corner='', outer_size_json='[]', assembly_ref='', part_count=-1, printed_count=-1, bought_count=-1,
                 printed_mass_g=-1.0, printed_volume_cm3=-1.0, summary='', created_at='', is_prior=True,
                 provenance_id='', notes='', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: the design id the caller gave (every revision shares it)
        self.design = design
        #: sha256[:12] of the inputs and the generated summary
        self.revision = revision
        #: 1 for the first revision of this design written, 2 for the next ...
        self.sequence = sequence
        #: cubby | shelf-unit
        self.kind = kind
        #: the mech-parametric-assembly generator name
        self.generator = generator
        #: JSON: the generator's full parameters as stored on the MechAssembly row
        self.parameters_json = parameters_json
        #: three-way | bracket
        self.corner = corner
        #: JSON [W, D, H] mm
        self.outer_size_json = outer_size_json
        #: MechAssembly name
        self.assembly_ref = assembly_ref
        #: part instances
        self.part_count = part_count
        #: printed instances
        self.printed_count = printed_count
        #: bought instances
        self.bought_count = bought_count
        #: known printed mass (solid volume x core density; -1 = not known)
        self.printed_mass_g = printed_mass_g
        #: printed solid volume (from mech-bom-cost; -1 = not recorded)
        self.printed_volume_cm3 = printed_volume_cm3
        #: one line, plain words
        self.summary = summary
        #: ISO time the row was first written
        self.created_at = created_at
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
