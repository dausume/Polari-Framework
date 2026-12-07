# Mech reference tools (econ, 2026-11)

Scripts used to fetch, convert, measure and prove mechanical reference models. They run on the host; the FreeCAD ones
run under `~/opt/freecad/bin/freecadcmd`. They write to `~/mech-app/incoming/`, which is NOT in git: third-party
models are kept local, and licences are recorded per model.

- `grabcad_fetch.py` / `grabcad_organize.py`: pin GrabCAD downloads by sha256 and convert STEP/STL to FCStd. An STL
  whose stem matches a STEP is written as `name-stl.FCStd`.
- `step_to_fcstd.py`, `feature_scan.py`, `shape_probe.py`, `section_outline.py`, `pairings.py`: FreeCAD-side
  measurement (volumes, sections, bores / pegs, pairings).
- `proofs/spool_*.py`: spool disc Bezier matrix rows and the volume proof (PARAMETRIC_CANDIDATES §D in the suite's
  AI-Notes/designs/mech-reference).
