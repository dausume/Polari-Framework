"""
@module jig_generation.objects.jig.JigStrategy

Row class JigStrategy of the jig_generation module (arc jgn).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class JigStrategy(treeObject):
    """What it is: ONE WAY TO DO A JIG FAMILY'S JOB (one REGISTRY entry of mech.custom.assembly_jigs, or a new one):
    what it is, its datums, when it applies, its proof checklist, the physics it covers and does not cover, and its
    generator ('module:function'; '' = not built, a named gap). `order` is the try order inside its family.
    `registry_json` keeps the entry exactly as the code holds it, so the code can read the row back unchanged."""

    @treeObjectInit
    def __init__(self, name: str = '', strategy_id: str = '', family_ref: str = '', order: int = 0, stage: str = '', what: str = '', datums: str = '', applies: str = '', proof_json: str = '[]', physics_json: str = '{}', generator: str = '', build_status: str = 'not-built', default_enabled: bool = True, flex_contract_json: str = '{}', knob_set_ref: str = '', hand_route: str = '', machine_route: str = '', basis: str = '', registry_json: str = '{}', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'jig:beam-jig-go-no-go', ...
        self.strategy_id = strategy_id  #: the code's id
        self.family_ref = family_ref
        self.order = order
        self.stage = stage
        self.what = what
        self.datums = datums
        self.applies = applies
        self.proof_json = proof_json
        self.physics_json = physics_json
        self.generator = generator
        self.build_status = build_status  #: BUILD_STATUSES
        self.default_enabled = default_enabled
        self.flex_contract_json = flex_contract_json
        self.knob_set_ref = knob_set_ref
        self.hand_route = hand_route  #: how a person drives it
        self.machine_route = machine_route  #: how a machine drives it
        self.basis = basis  #: own design / which expired patent or open design it follows
        self.registry_json = registry_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
