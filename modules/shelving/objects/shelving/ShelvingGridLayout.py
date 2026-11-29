"""
@module shelving.objects.shelving.ShelvingGridLayout

Row class ShelvingGridLayout of the shelving module, one class per file (Dustin 2026-11-29: shelves are defined
reusably "and within those shelves we would likely embed gridfinity subdividers for the specific parts"). The class
docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingGridLayout(treeObject):
    """ONE GRIDFINITY GRID IN ONE SHELF SPACE OF ONE DESIGN REVISION (mech-gridfinity-layout, with the fill of
    mech-gridfinity-fill summarised). name = '<design row>:grid:<space>@r<revision>' (revision = sha256[:12] of the
    inputs and the result). Same inputs rewrite the row; changed inputs (another design revision, other parts, another
    capability) add a revision; nothing is deleted. One ShelvingBinPlacement row per bin placed points back here."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', revision='', space=0, mode='', floor_json='{}', cells_x=-1, cells_y=-1,
                 margins_json='{}', padding_json='[]', height_units=-1, height_detail_json='{}', lip=True,
                 capability='', print_verdict='', tiles_json='[]', baseplate_json='{}', baseplate_mass_g=-1.0,
                 bins_mass_g=-1.0, parts_mass_g=-1.0, total_mass_g=-1.0, floor_verdict='', floor_allowable_kg=-1.0,
                 floor_json_check='{}', parts_json='[]', stored_json='{}', did_not_fit_json='[]', skipped_json='[]',
                 cost_json='{}', print_hours=-1.0, fill_assembly_ref='', placement_refs_json='[]', gaps_json='[]',
                 knobs_json='[]', words='', is_prior=True, provenance_id='', notes='', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: ShelvingDesign name
        self.design_ref = design_ref
        #: sha256[:12] of the inputs and the result
        self.revision = revision
        #: shelf space index (0 for a cubby)
        self.space = space
        #: well | flat (the baseplate in the floor well, or on the clear box floor)
        self.mode = mode
        #: JSON: the floor used (size, support height, top, opening, supported, source)
        self.floor_json = floor_json
        #: cells along x (width)
        self.cells_x = cells_x
        #: cells along y (depth)
        self.cells_y = cells_y
        #: JSON {x: {leftover, margin_each_side, padding_each_side, gap_each_side}, y: {...}} mm
        self.margins_json = margins_json
        #: JSON [x-, x+, y-, y+] solid padding on the baseplate, mm
        self.padding_json = padding_json
        #: bin height units that fit (the smaller of the seated and entry checks)
        self.height_units = height_units
        #: JSON: both height checks and which governs
        self.height_detail_json = height_detail_json
        #: bins with the stacking lip
        self.lip = lip
        #: ManufacturingCapability the baseplate print was judged on
        self.capability = capability
        #: one piece | split | not evaluated | not printable ...
        self.print_verdict = print_verdict
        #: JSON: the tiles (cells, padding, variant, bbox, mass, feasibility verdict)
        self.tiles_json = tiles_json
        #: JSON: baseplate outline, height, volume, mass basis, position
        self.baseplate_json = baseplate_json
        #: baseplate mass (sum of the tiles), g
        self.baseplate_mass_g = baseplate_mass_g
        #: bins mass, g (-1 = no fill)
        self.bins_mass_g = bins_mass_g
        #: stored parts mass, g (-1 = no fill)
        self.parts_mass_g = parts_mass_g
        #: parts + bins + baseplate, g
        self.total_mass_g = total_mass_g
        #: pass | fail | not checked (the total against the floor allowable)
        self.floor_verdict = floor_verdict
        #: the floor's allowable uniform load for this plate, kg
        self.floor_allowable_kg = floor_allowable_kg
        #: JSON: the floor check per panel (mech-panel-load-check) and its gaps
        self.floor_json_check = floor_json_check
        #: JSON: the part kinds asked for (INPUTS: typical figures, not catalogue facts)
        self.parts_json = parts_json
        #: JSON {kind: {asked, stored}}
        self.stored_json = stored_json
        #: JSON: kinds (or bins) that did not fit, with why
        self.did_not_fit_json = did_not_fit_json
        #: JSON: kinds skipped (bulk without a packing fraction), with why
        self.skipped_json = skipped_json
        #: JSON: mech-bom-cost totals, grade, assembly, citations (or the gap)
        self.cost_json = cost_json
        #: print hours of the Gridfinity parts (separate account; -1 = not estimated)
        self.print_hours = print_hours
        #: the MechAssembly the fill wrote for pricing (gf-fill@...)
        self.fill_assembly_ref = fill_assembly_ref
        #: JSON list of ShelvingBinPlacement names
        self.placement_refs_json = placement_refs_json
        #: JSON list of named gaps
        self.gaps_json = gaps_json
        #: JSON list of the stated knobs used
        self.knobs_json = knobs_json
        #: one line
        self.words = words
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
