BROWSER VISUALIZATION CONTRACT

The source CAD/native-solid model and Polari physical material definitions are
authoritative for precision and physics. Display LODs are disposable derived
assets linked by source instance IDs and source hashes. Never use display meshes
for collision clearance, FEM meshing, contact or material-property qualification.

Low default: 80,000 triangles, 100 draw calls, 8 MiB asset download, 32 MiB declared
geometry buffers, 600,000 rendered pixels, device-pixel-ratio cap 1, 30 FPS cap.
Balanced opt-in: 250,000 triangles, 200 draw calls, 16 MiB download, 64 MiB buffers,
1 million rendered pixels and DPR cap 1.25. These are conservative design budgets,
NOT hardware guarantees. Geometry-buffer accounting is not a measurement of total
GPU memory; driver overhead, framebuffers, programs and other tabs still matter.

browser_budget.mjs: admission, resolution cap, frame governor and fallback state.
budgeted_glb.mjs: bounded streaming download plus GLB inspection before parser/GPU
upload; rejects external resources, textures and expensive transmission/volume.
preview_session.mjs: adapter for a browser renderer; idle/hidden views stop, active
animation caps at 30 FPS; CPU cost/frame cadence and actual draw/triangle counts
can trigger fallback. Context loss pauses with no automatic reload loop.

Integrate attachPreview with the app's existing renderer and request invalidation
on camera/material changes. Its onFallback callback must show the supplied still
preview or unload and admit a smaller LOD. Dispose old geometry/materials before
loading another stage; do not retain all 38 stages in GPU memory. Wire disposal to
route/component unmount. loadBudgetedGlb receives the application's GLB parser.
No browser frontend is present in this mech backend checkout; these adapters are
not claimed to be deployed into a running web application or benchmarked on phones.

The overview GLB is static and batched by material. Its extras list all source
instance IDs represented in each batch; precise part selection requires the
per-part detail layer. Staged Blender animations use the separate per-part LOD
assets so assembly identity/motion remains intact. Asset geometry is approximate;
purchased component convex envelopes replace internal microgeometry where needed.
Glass is inexpensive alpha transparency in interactive preview; full optical
transmission/refraction remains an explicit offline-quality rendering mode.

Three.js renderer APIs: https://threejs.org/docs/pages/WebGLRenderer
WebGL resource guidance: https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices

VALIDATION DOMAINS
Display LODs have no clearance, contact, fit or interference acceptance requirement.
Approximation can close small gaps or introduce overlaps without invalidating the
visualization. Only visible appearance and rendering cost decide display quality.
Physical checks run on full-fidelity simulation geometry and retain their own
results; neither display acceptance nor display rejection changes those results.
Fidelity reports label validation_domain=visual_appearance and clearance_validation=
not_applicable. Surface deviation in mm measures shape approximation, not clearance
or manufacturing tolerance. Hole checks measure appearance, not fastener fit.

BALANCED FEATURE FIDELITY
The balanced display restores selected skirts, printed toolhead parts, hotend and
bed surfaces directly from source meshes. build_balanced_lod.py increases triangle
allocation until sampled bidirectional surface deviation, projected silhouette
and visible-hole checks pass. Current display thresholds: sampled maximum 0.35 mm,
silhouette intersection-over-union >=0.98, equal enclosed-hole counts, <=8% of source
hole pixels occluded. These are display thresholds, not manufacturing tolerances.
Checks use deterministic vertex/face samples and one 192x192 projection along the
smallest source bounding-box axis. They do not prove an exact Hausdorff bound,
all-angle silhouette equivalence, or preservation of every tiny/hidden feature.

A projected-error helper converts mm error to pixels at a specified view span.
Zooming in increases pixel error and may require focused detail. The 33 tested
visible parts are recorded individually; untested parts retain the low LOD.
The low LOD fails these stricter visual checks on 22 of those parts. A fidelity-
required browser view should choose a passing asset within its resource budget,
or use the balanced still preview. display_quality.mjs makes this choice explicit;
it never silently treats a cheap but distorted mesh as fidelity-qualified.

Desktop assembly builds prefer balanced when present; explicit low and source
levels remain selectable with POLARI_VISUALIZATION_LOD. Browser budgets remain
separate, and real-device performance testing is still required.

POLARI MODES AND PAGE (2026-11-22)
Native page: /display/mech-rendering, registered by mech_visualization_page.py.
All actions call Python AnalysisDefinition engines through generated
SolutionDefinition graphs and the existing /executeSolutionStepped route. There
is no parallel JavaScript planner or custom API. The page is a module seed;
updating/seeding the running Mech installation is required to expose it there.

Object ownership (objects/visualization/, re-exported by mech_visualization_basis):
- RenderSourceModel: immutable reference/hash and complete source occurrence
  inventory. It references the full CAD/math model; no display level replaces it.
  Reference registration does not certify that the source physics is complete.
- RenderFidelityLevel: full, high (50%), medium (25%), balanced (10% with feature
  exceptions), low (2%) target policies. Actual asset statistics always win;
  existing balanced/low feature policies can depart from nominal ratios.
- RenderPartAsset: source-linked derived geometry and actual counters per part
  and level. RenderPartOverride chooses a level for one occurrence in a session.
- RenderSession: independent mode, detail, batching, timeline, pixel and sample
  settings; source model, simulation/input revision, renderer and material
  revisions. Pin revisions before claiming measured feasibility.
- RenderCamera: fixed position/target in metres and lens in mm, configured before
  recording. RenderControl exposes numeric fields through native page controls.
- RenderResourceBudget: available resources and tunable thresholds, not a guess
  that every average computer has a particular GPU or enough free memory.
- RenderBenchmark: at least 30 representative frames for an exact configuration
  and device. RenderAssessment persists feasibility, evidence and advice.
- RenderRecordingJob: immutable plan snapshot, progress and stored image refs.

MODES
realtime: Full solver fidelity remains unchanged. End-to-end p95 must fit the
frame budget with 20% headroom (26.67 ms at 30 FPS), and memory/resource budgets
must fit. Full solver latency is included; a cheap display cannot fix a slow
solver. Prescribed motion is explicitly identified and never called physics.
record: No realtime deadline. Estimate total time from measured per-camera frame
cost plus full-simulation advance cost per output step. Estimate image-sequence
disk from measured bytes/image times ALL camera frames. RAM/GPU limits still
apply; default time allowance -1 means unlimited, never unknown capacity.
playback: Select a completed recording. Only decode/display resources are tested;
no simulation geometry is loaded by this planner. Offline generation feasibility
and finished-media playback feasibility are independent assessments.

AGGREGATION
none: one display shape per occurrence.
rigid-material: batch only identical certified transform and visibility groups
with the same material. Uncertified or differently staged parts remain separate.
instances: share identical asset/material buffers; retain each occurrence's
transform/visibility. The renderer must implement this batching contract.
material-snapshot: whole-model material batching for ONE static frame only.
Aggregating display shapes never merges simulation bodies, drops source IDs or
reduces triangle counts by itself. Reported draw counts are batching-plan counts;
representative runtime measurements are required to validate actual performance.

ENGINE AND WORKERS
modes.py performs pure selection/assessment. engine.py registers source metadata,
creates sessions, changes controls/overrides, assesses, builds levels, measures,
prepares and executes recordings via Polari AnalysisCall. No worker means an
explicit unavailable result, never a fake benchmark or completed job.
A trusted worker host attaches manager.render_asset_driver, render_benchmark_driver
and render_recording_driver. No page parameter can import Python or run a command.
BlenderAssetWorker is the supplied local asset adapter: verify pinned source STL,
derive directly from source at the requested ratio, write outside the canonical
package and report real triangles/buffer sizes. It never simplifies a prior LOD.
Existing balanced feature-aware builds remain usable; the general ratio worker
is not a promise of identical visual quality to the feature-aware recipe.

The recording driver implements begin(plan), advance(time_s, frame),
render(state,camera,frame)->stored artifact reference, release(state), finish().
Advance must run the full simulation or explicit prescribed motion selected by
the session. A state exists only while its cameras capture it. Frames are written
before render returns; no frame images or geometry arrays are retained by the
engine. Timestamps and capture_fps preserve duration when frame_step > 1. A worker
must enforce its configured memory/disk limits and support runtime cancellation.
The current code supplies the engine contract, not a new full Voron physics solver
or a deployed recording/benchmark service. The existing browser governor remains
the display-runtime fallback mechanism. Finished video encoding/playback is a
media consumer of the image manifest, not a solver operation.

LOCAL VERIFICATION / IMPORT
PYTHONPATH=.:modules python3 -m mech.custom.visualization.selftest
PYTHONPATH=.:modules python3 -m mech.custom.visualization.package_import DELIVERY OUTPUT.json
The verified metadata payload can be passed to mech-render-register-source through
Polari's engine. Asset import checks source and derived file hashes. It does not
modify CAD, material definitions, physical clearances or simulation results.
