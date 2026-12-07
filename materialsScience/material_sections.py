"""
@cross-cutting
@module materialsScience.material_sections

mat-1 (MATERIALS_UNIFICATION_PLAN, D-mat-1 / D-mat-2): the sub-objects of the ONE material model. Every module's
material data hangs off a MaterialsScienceMaterial (the core, keyed by its kebab name) through these rows. A module
loads only the sections it needs; the relation to the core is the same everywhere:

  MaterialsScienceMaterial  name
   |- MaterialConstituent      '<material>|<constituent>'          what a mixture/composite is made of
   |- MaterialSection          '<material>#<section>[@<condition>]' one sub-object: section + condition + model
       |- MaterialPropertyValue '<section row>:<property>[:<direction>]'  one value in canonical units, with its basis

Sections and property keys come from material_vocabulary (and the MaterialPropertyMeaning rows it seeds). Conditions
name the state a section describes: a temper ('T5'), a print orientation ('printed-XY'), a finish ('anodised-black'),
a humidity ('50%RH'), or, for section 'process', the process kind ('fdm-print', 'casting', 'extrusion',
'pultrusion', ...).

Every value carries its basis (derive-or-cite): cited | measured | derived | knob | undetermined, plus a source.
Derived values (rules of mixtures) are written by the engine and say so.
"""

from objectTreeDecorators import treeObject, treeObjectInit


class MaterialConstituent(treeObject):
    """One constituent of a mixture or composite, by name of another core material."""

    @treeObjectInit
    def __init__(
        self,
        # '<material>|<constituent>' (append '|<role>' when one material appears twice).
        name: str = '',
        # MaterialsScienceMaterial.name of the mixture / composite.
        material_name: str = '',
        # MaterialsScienceMaterial.name of the constituent.
        constituent_name: str = '',
        # matrix | fibre | filler | additive | coating | binder
        role: str = '',
        # Fractions, 0..1; -1 = not held. At least one of the two is expected.
        volume_fraction: float = -1.0,
        weight_fraction: float = -1.0,
        # Constituent form: 'continuous-fibre', 'short-fibre', 'particle', 'flake', 'powder', ...
        form: str = '',
        # For fibres: aspect ratio (-1 = not held) and orientation ('1' = along material axis 1, 'random-2d', ...).
        aspect_ratio: float = -1.0,
        orientation: str = '',
        basis: str = 'cited',
        source: str = '',
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.material_name = material_name
        self.constituent_name = constituent_name
        self.role = role
        self.volume_fraction = volume_fraction
        self.weight_fraction = weight_fraction
        self.form = form
        self.aspect_ratio = aspect_ratio
        self.orientation = orientation
        self.basis = basis
        self.source = source
        self.provenance_id = provenance_id
        self.notes = notes


class MaterialSection(treeObject):
    """One sub-object of a material: a section (elastic, thermal, appearance, process ...) in one condition."""

    @treeObjectInit
    def __init__(
        self,
        # '<material>#<section>' or '<material>#<section>@<condition>'.
        name: str = '',
        material_name: str = '',
        # material_vocabulary.SECTIONS key.
        section: str = '',
        # '' = the default state; else temper / orientation / finish / humidity / process kind.
        condition: str = '',
        # Constitutive or descriptive model: elastic 'isotropic' | 'orthotropic' | 'transversely-isotropic';
        # appearance 'pbr'; process '<process kind>'; '' when not applicable.
        model: str = '',
        # defined | partial | planned | not-applicable  (planned = declared intent only; readers treat as absent;
        # not-applicable = this section / condition deliberately does not exist for the material, reason in notes:
        # e.g. process@casting for a thermoset. Coverage reports physics that need it as 'excluded', not as a gap.)
        status: str = 'defined',
        # Material axes for directional values, e.g. '1 = pultrusion / extrusion direction'.
        axes_note: str = '',
        # Which module contributed it (mech, magnetics, casting, waxprint, materialsScience ...).
        contributed_by: str = '',
        source: str = '',
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.material_name = material_name
        self.section = section
        self.condition = condition
        self.model = model
        self.status = status
        self.axes_note = axes_note
        self.contributed_by = contributed_by
        self.source = source
        self.provenance_id = provenance_id
        self.notes = notes


class MaterialPropertyValue(treeObject):
    """One property value of a section, in the vocabulary's canonical unit, with its basis."""

    @treeObjectInit
    def __init__(
        self,
        # '<section row name>:<property>' or '<section row name>:<property>:<direction>'.
        name: str = '',
        section_name: str = '',
        material_name: str = '',
        section: str = '',
        # Canonical vocabulary key (camelCase).
        property: str = '',
        # value | range | text | not-applicable   (range uses low/high; text uses text_value: categories, JSON tables;
        # not-applicable = deliberately absent for this material, with the reason in notes - not a gap)
        kind: str = 'value',
        value: float = 0.0,
        low: float = 0.0,
        high: float = 0.0,
        text_value: str = '',
        # Canonical unit (repeated for readers that don't load the vocabulary).
        unit: str = '',
        # '' isotropic / scalar; '1' '2' '3' material axes; 'L' 'R' 'T' wood; '12' '13' '23' for pairs (nu, G).
        direction: str = '',
        # Test or state conditions of THIS value: {"temperature_c": 23, "rh_pct": 50, "standard": "ISO 178"}.
        conditions_json: str = '{}',
        # cited | measured | derived | knob | undetermined
        basis: str = 'cited',
        is_prior: bool = False,
        source: str = '',
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.section_name = section_name
        self.material_name = material_name
        self.section = section
        self.property = property
        self.kind = kind
        self.value = value
        self.low = low
        self.high = high
        self.text_value = text_value
        self.unit = unit
        self.direction = direction
        self.conditions_json = conditions_json
        self.basis = basis
        self.is_prior = is_prior
        self.source = source
        self.provenance_id = provenance_id
        self.notes = notes


class MaterialPhysicsRequirement(treeObject):
    """What one kind of simulation or check needs from a material (mat-9 coverage). Seeded from
    material_coverage.PHYSICS_REQUIREMENTS; editable rows."""

    @treeObjectInit
    def __init__(
        self,
        # Kebab key: 'linear-elastic', 'thermal-transient', 'casting', 'rendering-pbr', ...
        name: str = '',
        display_name: str = '',
        # The engines / programs that use it (free text: 'materialsScience.engines.fem_engine.solve_elasticity_2d').
        consumers: str = '',
        # JSON list of slots; each slot is a list of alternatives [property, direction, condition-kind], the first being
        # preferred. A slot is satisfied by any alternative; a non-preferred one makes the result provisional.
        slots_json: str = '[]',
        # JSON list of sections that must exist (e.g. ["process@casting"]); a not-applicable one EXCLUDES the material.
        required_sections_json: str = '[]',
        # JSON list of optional properties reported but never required.
        optional_json: str = '[]',
        description: str = '',
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.display_name = display_name
        self.consumers = consumers
        self.slots_json = slots_json
        self.required_sections_json = required_sections_json
        self.optional_json = optional_json
        self.description = description
        self.provenance_id = provenance_id
        self.notes = notes


class MaterialCoverage(treeObject):
    """One material graded against one physics requirement (or physics='*' = the whole vocabulary). Written by the
    coverage refresh; programs read it before trusting a material in a simulation."""

    @treeObjectInit
    def __init__(
        self,
        # '<material>@<physics>' ('<material>@*' for the vocabulary-wide gap row).
        name: str = '',
        material_name: str = '',
        physics: str = '',
        # '' = default state; else the condition graded (finish, temper, print orientation, dry/conditioned ...).
        condition: str = '',
        # valid | provisional | invalid | excluded   ('*' row: complete | partial)
        status: str = '',
        # Slots / properties not satisfied: [{property, section, message}].
        missing_json: str = '[]',
        # Satisfied only by derived / knob / prior values or a non-preferred alternative: [{property, why}].
        provisional_json: str = '[]',
        # Deliberately absent (not-applicable) properties or sections that caused exclusion: [{what, reason}].
        excluded_json: str = '[]',
        # '*' row: {section: [keys not accounted for]}; counts held / not-applicable / unaccounted.
        gaps_json: str = '{}',
        held_count: int = 0,
        not_applicable_count: int = 0,
        unaccounted_count: int = 0,
        evaluated_at: str = '',
        provenance_id: str = '',
        manager=None,
    ):
        self.name = name
        self.material_name = material_name
        self.physics = physics
        self.condition = condition
        self.status = status
        self.missing_json = missing_json
        self.provisional_json = provisional_json
        self.excluded_json = excluded_json
        self.gaps_json = gaps_json
        self.held_count = held_count
        self.not_applicable_count = not_applicable_count
        self.unaccounted_count = unaccounted_count
        self.evaluated_at = evaluated_at
        self.provenance_id = provenance_id
