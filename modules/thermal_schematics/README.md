# thermal_schematics (arc tsc)

Thermal schematics and the Thermal Bench. Plan: suite `AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md`; cited data:
suite `AI-Notes/plans/research_notes/thermal_schematics_data.md`.

- **Rows**:
  - `ThermalElementKind`: conduction, contact, resistance, convection, radiation, airflow, heat-source, heater.
  - `ThermalEnvironment`: an ambient range.
  - `ThermalSchematic` with its `ThermalNode` and `ThermalElement` rows.
  - `ThermalWindow`: a required temperature range, with a purpose, a state and a basis.
  - `ThermalRun`: one solve, kept.
- **Engine**: `materialsScience/engines/thermal_network.py`.
  - Steady state: a Picard loop, with thermostat active sets.
  - Transient: implicit Euler.
  - Fan and pump streams are directed links, reported in W and BTU/h.
- **Analyses**:
  - `tsc-solve`, `tsc-solve-all`: solve schematics.
  - `tsc-windows`: list the windows that apply to a schematic.
  - `tsc-from-press`: a mech_press heat path.
  - mech_faults `mfd-derive thermal=...` turns windows into fault candidates (rules `thermal-above`, `thermal-below`, `thermal-fit`).
- **Page**: `/display/thermal-bench`.
- **Honesty rules**:
  - A missing value leaves its element out, and every window of that case reads `unknown`. The partial grade is kept.
  - Unknown emissivities are bracketed over [0, 1], solving every corner. A window that grades the same at every corner is graded firmly.
  - Laws never extrapolate past their held range: the air table and the laminar range.
  - Derived windows (CTE fits, material service limits) are computed from the core material rows on each run.

Selftest: `cd modules && PYTHONPATH=..:. python3 thermal_schematics/thermal_schematics_selftest.py`.
