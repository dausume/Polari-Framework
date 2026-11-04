# CX-035 pinned motion/solver source audit

FreeCAD `4fd3bf320d9566a27e60069fc8387448aaa3a094`, matching the installed 1.1.4
binary's reported commit. Its OndselSolver gitlink points to
`30e9b64e8bf881d438d4b88834f9ba3674865418`. SOURCE.json gives immutable source
URLs, hashes and licence locations. This audit is source evidence, not a GUI
observation or an independently rebuilt binary.

## Limits are deliberately omitted during prescribed motion

FreeCAD `src/Mod/Assembly/App/AssemblyObject.cpp`, lines 1366–1421: the limit
construction branch is guarded by `motions.empty()`. Its comment explicitly
states that simulation limits are omitted to avoid clashes. `generateSimulation`
loads the motions before building joints (187–217). Therefore enabling
LengthMax does not make it a hard stop in this prescribed-motion path. The
previous measured z=300 on a 0–250 joint is consistent with this design; it is
not explained by a missing enable flag or invalid references.

`updateForFrame` (235–251) updates the solver frame, part placements, and joint
drawing. `setNewPlacements` (477–505) writes placements, not a distance readout.
This supports the observed unchanged joint.Distance; that property is not a
trajectory sample. Polari should compare the actual part placement.

## Recognized names are not all usable motion functions

Ondsel `SymbolicParser.cpp`, lines 333–389, recognizes numeric literals, pi and
these intrinsic names: abs, asin/arcsin, arctan, cos, sin, spline, integral,
rampstep, piecewise, functions, transitions. Arithmetic parsing includes
parentheses, +, −, *, / and ^. `time` is the motion variable used by the measured
relay. This list describes parser branches, not a promise that every function
or argument form is implemented or usable for kinematics.

There is no exp, min, max, sqrt or tan branch at this revision. Their tested
forms produce zero frames. The GUI editor's exponential example therefore
advertises unsupported syntax at this source revision.

ArcTan and ArcSine implement value evaluation and copying but no derivative
(`ArcTan.h/.cpp`, `ArcSine.h/.cpp`). Their inherited
`FunctionX::differentiateWRTx` throws an unimplemented-operation exception
(`FunctionX.cpp`, 71–84). Constant folding avoids differentiation of these
functions, so arctan(0) and asin(0) generate frames whereas arctan(time),
asin(time/10), and arcsin(time/10) do not. This is supported by the 18 fresh-
assembly runtime cases in COMPARE, not inferred solely from function names.

Ondsel `ASMTAssembly.cpp`, 1442–1451, catches `SimulationStoppingError` with an
empty handler. FreeCAD `generateSimulation` then returns 0 if no exception
escapes. This explains the measured native return 0 with zero frames, including
on a repeated call. The relay must continue rejecting an empty frame sequence;
return code 0 alone is insufficient. No upstream report has been sent.

## Remaining-DOF report is not wired to a solver result here

FreeCAD `AssemblyObject.cpp` initializes `lastDoF` in the constructor and assigns
`numberOfComponents()*6` before solve (103, 112, 142). There is no post-solve
assignment. The field is private and its header exposes a read-only getter
(`AssemblyObject.h`, 218–220, 260–277). The Python interface declaration and
implementation expose no getter for it. Ondsel's FreeCAD callback hooks in
`ExternalSystem.cpp` are commented out.

The GUI reads this getter to form its under/fully-constrained message
(`ViewProviderAssembly.cpp`, 1684–1753). `TaskAssemblyMessages.cpp`, 76–99,
explicitly says the application is not yet reporting solver status and leaves
the selection commands commented out. Consequently, a displayed DOF message
from this path is not evidence of a solved geometric rank. `solve()` returning
0 is also not a count; it only means this solve path completed.

B/C's required **FreeCAD solver remaining-DOF** evidence for 0/0/1 cannot be
claimed from this reporting implementation. The fixture references correctly
retain null for it. Polari's count and joint mobility, numerical perturbation
experiments, or an independent rank calculation would be different evidence,
not substitutes for the handoff's stated solver-report gate. A revised gate or
upstream implementation is a decision for Dustin, not silently assumed here.

## Reproduction

```sh
CX035_GRAMMAR_OUT=/tmp/motion-grammar \
  ~/opt/freecad/bin/freecadcmd -u /tmp/grammar-user.cfg -s /tmp/grammar-system.cfg \
  modules/mech/custom/freecad/motion_grammar_probe.py
```

Use fresh configuration paths. Each formula uses a new assembly, runs 0–0.4 s
at 0.1 s, records generated frames and the final placement, then records a second
native generation return code/frame count. No model is saved for these transient
formula probes. Source findings do not close the outstanding desktop checks.
