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
