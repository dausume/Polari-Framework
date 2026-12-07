"""
@module mech.objects.route.MechAssemblyRun

Row class MechAssemblyRun of the mech module, one class per file. MECH_FREECAD_INTERCHANGE_PLAN §3.4.1 (the name and
meaning: "binding to SimulationRun: assembly/method/config/input hashes, operation events, check results with
evidence, unresolved assumptions and failure reasons; dry-run validation is distinct from physical execution"),
ASSEMBLY_INSTRUCTIONS_PLAN §2c (the proof record of one step), EMBEDDED_PLAN_SET_REVIEW_R1 R-4 / asi-2. The class
docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechAssemblyRun(treeObject):
    """THE PROOF RECORD OF ONE ASSEMBLY STEP, kept by its INPUT HASH: the step's moved parts, the parts around its
    path (variants and poses relative to the moved part), the direction and travel, and the physics inputs. A re-run
    whose inputs hash the same finds this row and does not recompute; an identical step elsewhere in the assembly
    (the same join in the same local surroundings) reuses it and says so (`reused_by_json`). A changed part,
    parameter or material changes the hash, so the old record stays as it was and is simply not found (stale).

    It is a SIMULATED (dry-run) proof on the B-rep solids and Polari's engines, never a physical build
    (Dustin 2026-11-29: simulation validation replaces the physical build)."""

    @treeObjectInit
    def __init__(self, name='', assembly_ref='', operation_ref='', step_kind='', inputs_sha256='', level='',
                 grade='', checks_json='[]', physics_json='{}', simulated_json='{}', path_json='{}', gaps_json='[]',
                 motion_run_refs_json='[]', solution_ref='', reused_by_json='[]', seconds=0.0, engine_versions_json='{}',
                 simulation_run_ref='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: MechAssembly name of the step's assembly (the first one that made this record).
        self.assembly_ref = assembly_ref
        #: RoutingOperation / MechAssemblyOperation name of the step that made it.
        self.operation_ref = operation_ref
        #: base | base-unit | place | place-unit | fasten.
        self.step_kind = step_kind
        #: sha256 of the canonical inputs (the record's key).
        self.inputs_sha256 = inputs_sha256
        #: The outcome level reached (§3.2 / §3.4.1): final geometry fits | a path is clear | an order is feasible |
        #: loads meet criteria (or 'not reached: <why>').
        self.level = level
        #: valid | provisional | invalid (K-1: a provisional input gives a provisional step, never a silent pass).
        self.grade = grade
        #: JSON list of {name, verdict pass|fail|gap, value, limit, unit, note, source_analysis}.
        self.checks_json = checks_json
        #: JSON {insertion_force_n, torque_nm, clamp_n, turns, stable_after, support_margin_mm, ...}.
        self.physics_json = physics_json
        #: JSON: the per-step time history (motion script `simulated` block: t_s, s, forces, peaks, run_ref).
        self.simulated_json = simulated_json
        #: JSON: the proven path {direction, travel_mm, alternatives tried with their blocking parts}.
        self.path_json = path_json
        #: JSON list of named gaps (strings or {physics, handled_as, needs_engine_kind}).
        self.gaps_json = gaps_json
        #: JSON list of MechMotionRun names written for this step (insertion, tightening, lift runs).
        self.motion_run_refs_json = motion_run_refs_json
        #: The SolutionDefinition that wove this step's analyses (mech-run-step-<kind>).
        self.solution_ref = solution_ref
        #: JSON list of other step operations that reuse this record (same input hash).
        self.reused_by_json = reused_by_json
        #: Wall seconds the proof took when it was computed.
        self.seconds = seconds
        #: JSON {FreeCAD, motion_engine, fastening, ...} versions.
        self.engine_versions_json = engine_versions_json
        #: RESERVED: a core SimulationRun binding (§3.4.1); empty until the no-code stepping records are bound.
        self.simulation_run_ref = simulation_run_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
