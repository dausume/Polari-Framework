"""
@module shelving.objects.shelving.ShelvingBinPlacement

Row class ShelvingBinPlacement of the shelving module, one class per file (Dustin 2026-11-29: "within those shelves
we would likely embed gridfinity subdividers for the specific parts"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingBinPlacement(treeObject):
    """ONE GRIDFINITY BIN PLACED ON ONE ShelvingGridLayout (mech-gridfinity-fill). name = '<layout row>:bin:<nn>' (the
    layout row carries the revision, so a changed input makes new placement rows beside the old ones). The part kinds
    and counts are INPUTS given by the caller."""

    @treeObjectInit
    def __init__(self, name='', layout_ref='', index=0, cells_x=-1, cells_y=-1, height_units=-1, dividers_json='[0, 0]',
                 cell_json='[]', footprint_cells_json='[]', turned=False, position_mm_json='[]', variant_ref='',
                 pocket_mm_json='[]', contents_json='[]', part_kind='', count=-1, per_pocket=-1, bin_mass_g=-1.0,
                 parts_mass_g=-1.0, how='', is_prior=True, provenance_id='', notes='', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: ShelvingGridLayout name
        self.layout_ref = layout_ref
        #: placement order on the layout
        self.index = index
        #: bin size in cells along x
        self.cells_x = cells_x
        #: bin size in cells along y
        self.cells_y = cells_y
        #: bin height units
        self.height_units = height_units
        #: JSON [dividers across x, dividers across y]
        self.dividers_json = dividers_json
        #: JSON [i, j]: the front-left grid cell the bin occupies first
        self.cell_json = cell_json
        #: JSON [w, d]: cells occupied along x and y (turned when the bin was rotated)
        self.footprint_cells_json = footprint_cells_json
        #: the bin was turned a quarter to fit
        self.turned = turned
        #: JSON [x, y] mm: the bin centre in the assembly frame
        self.position_mm_json = position_mm_json
        #: the generated MechPartVariant (gen-gridfinity-bin@...)
        self.variant_ref = variant_ref
        #: JSON [x, y, z] mm: one compartment's usable pocket box
        self.pocket_mm_json = pocket_mm_json
        #: JSON [{kind, count, per_pocket, compartment}] (all kinds in a shared bin)
        self.contents_json = contents_json
        #: the first (or only) part kind
        self.part_kind = part_kind
        #: how many of part_kind are in this bin
        self.count = count
        #: how many fit one pocket (mech-stowage-count)
        self.per_pocket = per_pocket
        #: the bin's own mass (closed-form volume x core density), g
        self.bin_mass_g = bin_mass_g
        #: the stored parts' mass (count x the input mass), g
        self.parts_mass_g = parts_mass_g
        #: how the count was made
        self.how = how
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
