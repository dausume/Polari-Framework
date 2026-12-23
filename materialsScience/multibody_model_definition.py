"""
@module materialsScience.multibody_model_definition

MultibodyModelDefinition (mj-11, Dustin 2026-12-22) — one configured MULTIBODY world for the MuJoCo engine family
(materialsScience.engines.mujoco_engine), beside the FEM / DFT / MD / Meso definitions and run the same way
(model_execution: capability gate -> bindings -> ENGINE_REGISTRY -> the result persisted ON the row). Sectioned the
way the world is written:

    World -> Run -> Results

  world_json  {"template": "modules/mech/templates/mujoco/assembly_scene.xml",
               "context":  {... the keys the template needs ...},
               "assets":   {"<file name in the MJCF>": "<mesh path on disk>"}}
              The template is a jinja-script annotated MJCF (polariFiles.jinja_script), loaded when the world runs: a
              new kind of world is a new template file plus an EngineModelTemplate row. The context is DERIVED from
              Polari rows by the module that knows them (mech.custom.mjcf_scene.world_definition for an assembly's
              geometry at an assembly step) or written by hand; any value may be a component_binding binding.
  run_json    {"duration_s": ..., "record": ["<body>", ...]}

`physics_ref` names the EngineModelTemplate: multibody-mjcf-render (render only) or multibody-mujoco-world (render and
run). `derived_from_json` says where a derived world came from (assembly, revision, step, the deriving function), so a
world can be re-derived when its sources change.

@consumers
  - polariServer.defClassList (auto-CRUDE + persistence)
  - materialsScience.component_binding / model_execution
  - mech.custom.mjcf_scene.world_definition
"""

from objectTreeDecorators import treeObject, treeObjectInit


class MultibodyModelDefinition(treeObject):
    """One configured multibody world (see module docstring)."""

    @treeObjectInit
    def __init__(
        self,
        name: str = '',
        display_name: str = '',
        description: str = '',
        # The EngineModelTemplate this world instantiates (multibody-*).
        physics_ref: str = '',
        # {"template": ..., "context": {...}, "assets": {...}}
        world_json: str = '{}',
        # {"duration_s": ..., "record": [...]}
        run_json: str = '{}',
        # {"by": "<module.function>", "assembly": ..., "revision": ..., "step": ...}
        derived_from_json: str = '{}',
        last_result_json: str = '{}',
        last_executed_at: str = '',
        notes: str = '',
        enabled: bool = True,
        manager=None,
    ):
        self.name = name
        self.display_name = display_name
        self.description = description
        self.physics_ref = physics_ref
        self.world_json = world_json
        self.run_json = run_json
        self.derived_from_json = derived_from_json
        self.last_result_json = last_result_json
        self.last_executed_at = last_executed_at
        self.notes = notes
        self.enabled = enabled
