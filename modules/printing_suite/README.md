# Printing Suite (`printing_suite`)

@module printing_suite

**Kind:** suite-app · **agent tier:** member · **requires:** hardwareapps, islemesh, suiteapps

## Objects

`GcodeArtifact`, `MaterialLot`, `PrintJob`, `PrintOutcome`, `PrintProfile`, `PrintingSuiteAPI`, `ProductionRun`, `RunStepRecord`, `SliceJob`

## Layout (the Standardized Polari App — see modules/README.md for what each entry means)

- **objects** — `objects/printing/GcodeArtifact.py`, `objects/printing/MaterialLot.py`, `objects/printing/PrintJob.py`, `objects/printing/PrintOutcome.py`, `objects/printing/PrintProfile.py`, `objects/printing/ProductionRun.py`, `objects/printing/RunStepRecord.py`, `objects/printing/SliceJob.py`
- **basis** — `printing_suite_basis.py`
- **api** — `printing_suite_api.py`
- **page** — `printing_suite_page.py`
- **custom** — `custom/adapters.py`, `custom/pipeline.py`, `custom/material_ref.py`, `custom/gcode_reader.py`, `custom/slicers.py`
- **selftests** — `pipeline_selftest.py`, `printing_suite_selftest.py`, `material_ref_selftest.py`, `gcode_reader_selftest.py`, `slicers_selftest.py`

`polari-app.json` is the manifest the core reads; `objects/` holds one class per file; `custom/` holds code that fits no concept file.

## Pages

- `printing_suite.printing_suite_page:SEED_PRINTING_SUITE_PAGE_DISPLAYS`

## Selftest

```
pol modules selftest printing_suite        # in the running backend
PYTHONPATH=.:modules python3 -m printing_suite.pipeline_selftest   # on the host, from polari-framework/
```

Conformance: `pol modules conform printing_suite`

## Slicing, and reading the sliced file back

`custom/slicers.py` is the one door to the slicers: `slice_model(stl, print_profile, slicer_profile)` returns the G-code. The `PrintProfile` row's `slicer` field says which slicer; the `SlicerProfile` row named `<printer>@<slicer>` (module `kirimoto`) says how that slicer is set up for the printer. A `PrintProfile` number left at 0 means "what the slicer's own preset says".

Each slice is one throwaway container: no network, memory and CPU capped (`POLARI_SLICER_MEMORY`, `POLARI_SLICER_CPUS`, `POLARI_SLICER_LIMIT_S`), the model handed in and the file handed back over the container's input and output, so no folder is shared with it.

`custom/gcode_reader.py` turns the sliced file back into data (`read_gcode`): layers with their height, path, filament, travel and retractions; totals; the box the print fills; temperatures; the split by kind of line (walls, infill, ...); and every setting the slicer wrote into the file. The pipeline's slice step stores that beside the G-code as `<shape>.gcode.json`, for simulation and analysis.
