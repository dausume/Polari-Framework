"""
@cross-cutting
@module materialsScience.materials_basis
@tags @xc:bindings

The MaterialsScienceMaterial BASIS — one identity per material, with
per-scale definitions as explicit, piecemeal-first rows.

The legacy module (modules/materials_science/) grew THREE
unlinked material roots: Material (property/resolution/purpose trees),
RawMaterial (the seeded formulation world) and ReferenceMaterial
(literature values). MaterialsScienceMaterial does not replace them —
it is the coherent anchor that BRIDGES them (loose-id links, the
module's own convention), so every existing row gains a shared identity
without a destructive rewrite.

Multi-scale is likewise made explicit instead of label-only:
MaterialScaleDefinition rows say, per material and per scale level
(0 experimental → 4 quantum), WHAT defines the material there, WHERE
that definition lives (class + ref), and — when derived — WHICH other
scale definition it came from and by what method. Not every material
can be defined at every scale; absence is honest data the gates in
scale_presence.py act on (same philosophy as the condensation space).

@consumers
  - polariServer.defClassList (auto-CRUDE + persistence)
  - materialsScience.materials_basis_seed (bridge rows for the wax world)
  - materialsScience.scale_presence (profiles + gates)
@see /OVERLAP_MAP.md
"""

from objectTreeDecorators import treeObject, treeObjectInit

#: scale_level semantics, matching the legacy resolutions/ taxonomy.
SCALE_LEVELS = {
    0: 'experimental',   # mm-m   — measured / rules-of-mixtures
    1: 'continuum',      # µm-mm  — FEM
    2: 'mesoscale',      # nm-µm  — CGMD / DPD
    3: 'atomistic',      # Å-nm   — MD
    4: 'quantum',        # Å      — DFT
}

DERIVATION_METHODS = (
    'measured', 'rules-of-mixtures', 'homogenized', 'coarse-grained',
    'dft-parameterized', 'literature',
)

#: Per-level detail for the level PAGES (msci-24) — the one home for
#: what each scale level MEANS, its length range, the methods that earn
#: a definition there, and what an honest definition at that level
#: carries. SCALE_LEVELS above stays the terse name map; this is the
#: page-facing elaboration of the same taxonomy.
SCALE_LEVEL_DETAILS = {
    0: {'name': 'experimental', 'lengthRange': 'mm–m',
        'methods': 'measured properties / rules-of-mixtures',
        'earnedBy': 'a measurement (with instrument + conditions) or a '
                    'literature value with provenance, stored as '
                    'parameters on the @L0 row',
        'engines': []},
    1: {'name': 'continuum', 'lengthRange': 'µm–mm',
        'methods': 'finite-element homogenization / continuum solves',
        'earnedBy': 'an executable FEM model (or EngineComputation) '
                    'whose result is stored on the @L1 row, with '
                    'lineage back to the L0 inputs it consumed',
        'engines': ['fem.effective-conductivity',
                    'fem.effective-permeability', 'fem.conduction',
                    'analytic.percolation-conductivity']},
    2: {'name': 'mesoscale', 'lengthRange': 'nm–µm',
        'methods': 'coarse-grained MD / dissipative particle dynamics',
        'earnedBy': 'an executable mesoscale model (rod-network '
                    'percolation MC or dipolar-chaining BD); '
                    'DPD/hydrodynamics remains the named gap',
        'engines': ['meso.rod-percolation',
                    'meso.dipolar-chaining']},
    3: {'name': 'atomistic', 'lengthRange': 'Å–nm',
        'methods': 'molecular dynamics / lattice dynamics',
        'earnedBy': 'an executable MD model (LJ melt or Kremer-Grest '
                    'bead-spring) or a lattice-dynamics computation '
                    'on a CrystalStructureDefinition (ssp-4 phonons/'
                    'elastic constants — classical pair potentials, '
                    'trends grade); force-field MD (TraPPE/GAFF) '
                    'remains the named gap',
        'engines': ['md.lj-melt', 'md.bead-spring-melt',
                    'ssp.phonon-dispersion', 'ssp.elastic-constants']},
    4: {'name': 'quantum', 'lengthRange': 'Å',
        'methods': 'density functional theory',
        'earnedBy': 'an executable DFT model (fragment or bulk) whose '
                    'result is stored on the @L4 row, with the '
                    'fragment-vs-real-material caveat stated',
        'engines': ['dft.molecular-energy', 'dft.bulk-structure',
                    'dft.total-energy']},
}


#: The material CATEGORY vocabulary (msci-22) — the primary role a
#: material plays in composite-building; finer navigation lives in
#: free-form tags. A material with several roles picks its PRIMARY
#: category and tags the rest.
MATERIAL_CATEGORIES = {
    'matrix': 'Host/binder phases composites are built IN '
              '(waxes, geopolymer, sol-gel silica, epoxies)',
    'filler': 'Functional/reinforcement phases composites are built '
              'WITH (ferrite, CNT, grog, fibers)',
    'nanoparticle': 'Nanoscale filler particles (LASiS FeOx/SiOx/'
                    'CuOx/C)',
    'structural': 'Bulk structural/refractory materials used as-is '
                  '(alumina, silicon, sintered ceramics)',
    'composite': 'Named matrix+filler combinations with their own '
                 'identity (ferrite-ceramic, geopolymer-ferrite)',
    'elemental': 'Element/compound reference materials '
                 '(silicon as a substance)',
}


class MaterialsScienceMaterial(treeObject):
    """One material identity, bridging the three legacy roots."""

    @treeObjectInit
    def __init__(
        self,
        # Identity: kebab-case key, unique ('beeswax', 'wax-filament-mvp').
        name: str = '',
        display_name: str = '',
        description: str = '',
        # 'pure' | 'mixture' | 'composite' | 'reference'
        material_kind: str = 'pure',
        # Primary role per MATERIAL_CATEGORIES ('' = uncategorized —
        # an honest gap the browser surfaces, not an error).
        category: str = '',
        # Free-form navigation tags, JSON list of kebab-case strings
        # ('["magnetic", "refractory", "fossil-free"]').
        tags_json: str = '[]',
        # Bridges into the legacy roots (loose ids/names, '' = no link):
        # modules/.../material.py Material.id
        legacy_material_id: str = '',
        # modules/.../rawMaterials RawMaterial.name (seed rows key by name)
        raw_material_name: str = '',
        # modules/.../referenceMaterials ReferenceMaterial class name
        reference_material_name: str = '',
        # Elemental composition as ChemicalElementDefinition symbols,
        # e.g. '["C", "H", "O"]' — ties into the periodic-table space.
        element_symbols_json: str = '[]',
        # mat-1: other ids this material is known by (old snake_case mech
        # ids, opt-* magnetic ids, process-row names) - JSON list. The
        # material_view engine resolves any of them to this core row.
        aliases_json: str = '[]',
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.aliases_json = aliases_json
        self.display_name = display_name
        self.description = description
        self.material_kind = material_kind
        self.category = category
        self.tags_json = tags_json
        self.legacy_material_id = legacy_material_id
        self.raw_material_name = raw_material_name
        self.reference_material_name = reference_material_name
        self.element_symbols_json = element_symbols_json
        self.provenance_id = provenance_id
        self.notes = notes


class MaterialScaleDefinition(treeObject):
    """One material's definition AT one scale level — presence, home,
    and (when derived) lineage. Piecemeal-first: a material has only
    the rows it has honestly earned."""

    @treeObjectInit
    def __init__(
        self,
        # Unique key: '<material>@L<level>' by convention
        # ('beeswax@L0'); variants may suffix ('beeswax@L0-dsc').
        name: str = '',
        # MaterialsScienceMaterial.name this row belongs to.
        material_name: str = '',
        # 0-4 per SCALE_LEVELS.
        scale_level: int = 0,
        # Denormalized SCALE_LEVELS label (kept queryable/displayable).
        scale_category: str = 'experimental',
        # WHERE the actual definition lives: a class name + row ref —
        # e.g. ('RawMaterial', 'Beeswax'),
        # ('ConsistentFiniteElementMaterial', '<id>'),
        # ('SimulationDefinition', 'wax-condensation').
        definition_class: str = '',
        definition_ref: str = '',
        # 'defined' (usable) | 'partial' (exists, known-incomplete) |
        # 'planned' (declared intent only — gates treat as absent).
        status: str = 'defined',
        # Lineage when derived: another MaterialScaleDefinition.name +
        # one of DERIVATION_METHODS ('' = primary/underived).
        derived_from_name: str = '',
        derivation_method: str = '',
        # Level-specific parameters (JSON — force field, mesh size,
        # functional, mixture fractions…), inspectable at the object.
        parameters_json: str = '{}',
        # pspp-2: the MaterialState this definition describes
        # ('<material>#<state>'). '' = the canonical as-defined state —
        # which is every pre-pspp row, so legacy rows resolve through
        # canonical with no backfill (invariant I1; the one reader is
        # pspp.custom.state_resolution.scale_definitions_for_state).
        state_key: str = '',
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.material_name = material_name
        self.scale_level = scale_level
        self.scale_category = scale_category
        self.definition_class = definition_class
        self.definition_ref = definition_ref
        self.status = status
        self.derived_from_name = derived_from_name
        self.derivation_method = derivation_method
        self.parameters_json = parameters_json
        self.state_key = state_key
        self.provenance_id = provenance_id
        self.notes = notes
