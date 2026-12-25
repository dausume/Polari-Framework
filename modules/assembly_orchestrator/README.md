# assembly_orchestrator

A framework for designing assembly orchestrators: first what is feasible by regions, forces and tools, then the
composite AI that runs an assembly against a live twin.

- **`custom/ao_regions`**: level 0 of the feasibility ladder. Arms, gantries, hoists, lifts, fixtures and tools as
  reach regions and force bounds. It can only reject; every candidate names the replay that checks it.
- **`custom/ao_composite`**: the composite's parts, signals and events (`new_object`, `object_update`,
  `camera_moved`, `force_mismatch`). The twin is the observation; an event is what proves it wrong.
- **`custom/ao_cameras`**: cameras as real/sim pairs, fixed, on a working arm or on a camera arm.
- **`custom/ao_obsfield`**: the observational vector field and its stated equations.
- **`custom/ao_paired`**: objects with a sim side and a real side.
- **`custom/ao_simreal`**: a simulated space standing in for the real one, with purposeful faults and experiments.
- **`custom/ao_bridge`**: two MuJoCo worlds in one engine, stepped together (needs `mujoco`).

Pure code: no rows are registered yet. Plan and slices: `ASSEMBLY_ORCHESTRATOR_PLAN.md`.

```
# from modules/
PYTHONPATH=.:.. python3 -m assembly_orchestrator.assembly_orchestrator_selftest
```
