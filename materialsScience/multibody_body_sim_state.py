"""
@cross-cutting
@module materialsScience.multibody_body_sim_state
@tags @xc:bindings, @xc:render-3d

MultibodyBodySimState (mj-12, Dustin 2026-12-22) - one recorded frame of one body of a multibody run
(materialsScience.engines.mujoco_engine, the result's `recording`), the row Polari's 3D views replay: simSpace3D's
snapshot + scrubber (binding in materialsScience.multibody_views), the Blender job, any later route.

Values are the WORLD's, as MuJoCo has them: metres, Z-UP, unit quaternion (w >= 0). The view's frame is the binding's
business (frame 'z-up'), never the row's. Identity is (simulation_run_ref, body, step); rows are named
"<run>/<body>/<step>". `shape_ref` names what to draw (a simSpace mesh name; 'cube' scaled by the body's extent until
the body's own mesh loads), `extent_*_m` the body's box in its own frame (from the engine).

Meshes (mj-12 views): when the body's geoms are meshes, shape_ref is 'meshes' and display_json carries
{"meshes": [{url, scale, pos, quat}], "box": {center, size}}: each raw asset file (served by
/api/multibody/<model>/asset/<file>) placed in the body frame (engines.mujoco_engine.World.mesh_placements), and the
body's box as the stand-in until they load. scale_* is the binding's scale: the extent for the cube stand-in, 1 for
meshes (a mesh carries its own scale).

@consumers
  - polariServer.defClassList (auto-CRUDE + persistence)
  - materialsScience.multibody_views (persist_recording, the multibody-worlds scene binding)
"""

from objectTreeDecorators import treeObject, treeObjectInit


class MultibodyBodySimState(treeObject):
    """One recorded frame of one body (see module docstring)."""

    simulation_definition_name = 'multibody-world'

    @treeObjectInit
    def __init__(
        self,
        name: str = '',
        simulation_run_ref: str = '',
        model_ref: str = '',
        body: str = '',
        step: int = 0,
        time: float = 0.0,
        px: float = 0.0,
        py: float = 0.0,
        pz: float = 0.0,
        qw: float = 1.0,
        qx: float = 0.0,
        qy: float = 0.0,
        qz: float = 0.0,
        shape_ref: str = 'cube',
        extent_x_m: float = 0.0,
        extent_y_m: float = 0.0,
        extent_z_m: float = 0.0,
        scale_x: float = 1.0,
        scale_y: float = 1.0,
        scale_z: float = 1.0,
        display_json: str = '{}',
        manager=None,
    ):
        self.name = name
        self.simulation_run_ref = simulation_run_ref
        self.model_ref = model_ref
        self.body = body
        self.step = step
        self.time = time
        self.px = px
        self.py = py
        self.pz = pz
        self.qw = qw
        self.qx = qx
        self.qy = qy
        self.qz = qz
        self.shape_ref = shape_ref
        self.extent_x_m = extent_x_m
        self.extent_y_m = extent_y_m
        self.extent_z_m = extent_z_m
        self.scale_x = scale_x
        self.scale_y = scale_y
        self.scale_z = scale_z
        self.display_json = display_json
