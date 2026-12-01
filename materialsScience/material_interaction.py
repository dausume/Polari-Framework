"""
@cross-cutting
@module materialsScience.material_interaction

mat-11 (MATERIALS_UNIFICATION_PLAN): the RELATIONAL sub-object of the one material model. Dustin, 2026-11-29: physics
inputs (friction, contact behaviour ...) come from the material model with its credibility grading, not from knobs;
"self-interactions of a material against itself should be inherent material properties", and "relational material
interactions of different kinds of physics can be something we record and materials can use those relational objects
to derive more detailed interaction physics over time".

  a material against ITSELF   an ordinary MaterialPropertyValue of that material (frictionStaticSelf ...), not this row
  two materials               one MaterialInteraction per pair, kind of physics, property, conditions and contact state

  MaterialsScienceMaterial a --+
                               +-- MaterialInteraction '<a>~<b>#<kind>:<property>[@<cond a>|<cond b>][[<state>]]'
  MaterialsScienceMaterial b --+

The pair is unordered: material_a_ref <= material_b_ref (core names, sorted), and condition_a / condition_b follow
their material. Kinds and their properties: material_vocabulary.INTERACTION_KINDS (open vocabulary; only friction
holds data so far). Read through material_view.interaction(), never directly.
"""

from objectTreeDecorators import treeObject, treeObjectInit


class MaterialInteraction(treeObject):
    """One interaction value between two core materials for one kind of physics, with its basis and source."""

    @treeObjectInit
    def __init__(
        self,
        # '<a>~<b>#<kind>:<property>', + '@<condition a>|<condition b>' when either is set, + '[<state>]' when set.
        name: str = '',
        # MaterialsScienceMaterial.name of each side; stored sorted (material_a_ref <= material_b_ref).
        material_a_ref: str = '',
        material_b_ref: str = '',
        # material_vocabulary.INTERACTION_KINDS key: friction | restitution | adhesion | thermal-contact | galvanic | ...
        kind: str = '',
        # A property of that kind (friction: mu_static | mu_kinetic).
        property: str = '',
        # Section condition of each side's material ('' = general / unstated; 'printed-XY', 'T6', 'anodised-black' ...).
        condition_a: str = '',
        condition_b: str = '',
        # Contact state: '' as the source states it (normally dry) | dry | lubricated | rolling (INTERACTION_STATES).
        state: str = '',
        # value | range | text | not-applicable   (range uses low / high; text uses text_value)
        value_kind: str = 'value',
        value: float = 0.0,
        low: float = 0.0,
        high: float = 0.0,
        text_value: str = '',
        unit: str = '',
        # Test conditions of THIS value: {"standard": "ASTM D1894", "normal_load_n": 10, "speed_mm_s": 2.5}.
        conditions_json: str = '{}',
        # cited | measured | derived | knob | undetermined   (graded by material_coverage rules: TRUSTED = cited, measured)
        basis: str = 'cited',
        is_prior: bool = False,
        source: str = '',
        # When derived: {"rule": "<named, cited rule>", "source": "...", "inputs": [{material, property, basis}]}.
        derivation_json: str = '{}',
        # Which module contributed it (mech, magnetics, casting ...).
        contributed_by: str = '',
        provenance_id: str = '',
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.material_a_ref = material_a_ref
        self.material_b_ref = material_b_ref
        self.kind = kind
        self.property = property
        self.condition_a = condition_a
        self.condition_b = condition_b
        self.state = state
        self.value_kind = value_kind
        self.value = value
        self.low = low
        self.high = high
        self.text_value = text_value
        self.unit = unit
        self.conditions_json = conditions_json
        self.basis = basis
        self.is_prior = is_prior
        self.source = source
        self.derivation_json = derivation_json
        self.contributed_by = contributed_by
        self.provenance_id = provenance_id
        self.notes = notes
