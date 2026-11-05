# Native Gridfinity GUI generation and headless regeneration

The pinned workbench commands CreateSimpleStorageBin and CreateBaseplate generate
three requested bins (1×1×3, 2×2×6, 3×2×6) and two plates (2×2, 3×2) in the native
FreeCAD GUI on a private Xvfb display. Each command creates its native view proxy;
size properties are assigned programmatically. This is command execution, not
simulated keyboard editing or physical-display evidence.

Run gridfinity_gui_probe.py through a GUI macro with __file__ set to its actual
path. Set CX035_GRIDFINITY_GUI_OUT to this directory and use a fresh -u config.
Then run the same script using FreeCADCmd and a separate fresh config. Headless
mode opens the GUI saves, touches each object, recomputes its native application
proxy, and exports a separate .headless.step file. Run gridfinity_gui_compare.py
with framework Python to verify references, models, outputs and screenshots.
The pre-existing gridfinity_workbench.py remains the independent from-scratch
headless generator; its COMPARE.json is the numerical baseline, pinned by hash.

All five GUI-generated and headlessly regenerated solids match that baseline's
volumes, bounds and compared properties exactly. Each is one valid solid, with
no invalid objects. All GUI objects are visible ViewProviderGridfinity instances.
STEP reimports are valid and within 1e-5 mm³ of native volume. GUI and regenerated
headless STEP content matches after timestamp-only normalization, but raw bytes
differ for all five. No raw-byte acceptance is claimed or waived.

External screenshots and hashes are in GUI_REFERENCE.json; screenshots are not
stored in the repository. The 3×2 bin and 3×2 skeleton plate screenshots were
visually inspected. Headless regeneration does not restore a GUI view provider
because that runtime has no view; application proxy types are recorded separately.
Existing catalogue/workbench constant differences and lack of a lid generator
remain documented in ../gridfinity/COMPARE.json and are not erased by this test.
