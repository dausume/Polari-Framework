# Native MathShapes counterpart GUI checks

The pad probe opens the original constrained MathShapes sketch model, removes
its existing final pad, invokes native PartDesign_Pad on that sketch, enters
5 mm in the task-panel length widget through Qt keyboard events, and clicks OK.
It then reconnects the accepted Pad length to the existing Spreadsheet expression
and preserves the Polari row/anchor metadata. The original sketch/cylinder were
not redrawn interactively. The resulting added volume is 2000 mm³, matching the
Polari sample and original headless pad result.

The thread probe creates a native FSScrewTap through the pinned Fasteners command,
sets M5/40 mm/modeled thread properties, builds the minor bore, and uses native
Part_Cut. Properties/bore parameters are assigned programmatically. The result
matches the prior workbench groove, including directly measured mid-section
minor/major diameters and axial pitch intervals. The original field comparison
still diverges: MathShapes uses a rectangular radial band, whereas the workbench
uses sloped flanks and a rounded tip. Sampling error remains separately recorded.

Set CX035_MATHSHAPES_GUI_OUT to this directory and run mathshapes_gui_probe.py via
a GUI macro with its real __file__. Use a fresh user config and private Xvfb
display. Run the same script with FreeCADCmd and another fresh config afterward:
headless mode opens the GUI saves, touches shape-bearing objects, recomputes
native features/proxies, and exports again. Run mathshapes_gui_compare.py with
framework Python to verify provenance and compare actual results.

Screenshots, including the native Pad task control, remain external and hashed.
The probe allows the Qt view transition to finish before capturing the viewport.
Both models are valid single solids; STEP reimport volumes are checked to 0.1%
(the previous workbench round-trip tolerance, distinct from the 2% field gate).
Raw and timestamp-only normalized STEP equalities are reported independently;
geometric agreement must not be read as exact STEP serialization acceptance.

Final results: both regenerated models match the original measured volumes within
1e-7 mm³; the pad delta matches Polari's 2000 mm³ within 1e-8. Thread diameter and
pitch observations match the original workbench probe. Raw STEP pairs differ for
both; timestamp-normalized thread matches, while the pad retains tiny Cartesian
point differences. These coordinate values are not rounded away in artifacts.
A final headless attempt terminated with signal 143 before completing; the process
was confirmed absent and a fresh-config retry completed, with current script/file
hashes verified. No result from that incomplete attempt is used as final evidence.
