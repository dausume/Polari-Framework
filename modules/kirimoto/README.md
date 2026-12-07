# Kirimoto (`kirimoto`)

@module kirimoto

**Kind:** isle-app · **agent tier:** member · **requires:** islemesh

## Objects

`KirimotoAPI`, `SlicerInstance`, `SlicerProfile`

## Layout (the Standardized Polari App — see modules/README.md for what each entry means)

- **objects** — `objects/kirimoto/SlicerInstance.py`, `objects/kirimoto/SlicerProfile.py`
- **basis** — `kirimoto_basis.py`
- **api** — `kirimoto_api.py`
- **page** — `kirimoto_page.py`
- **custom** — `custom/build_image.py`, `custom/runner/` (the headless Kiri:Moto image), `custom/prusaslicer/` (the PrusaSlicer image)
- **selftests** — `kirimoto_selftest.py`

`polari-app.json` is the manifest the core reads; `objects/` holds one class per file; `custom/` holds code that fits no concept file.

## Pages

- `kirimoto.kirimoto_page:SEED_KIRIMOTO_PAGE_DISPLAYS`

## Selftest

```
pol modules selftest kirimoto        # in the running backend
PYTHONPATH=.:modules python3 -m kirimoto.kirimoto_selftest   # on the host, from polari-framework/
```

Conformance: `pol modules conform kirimoto`

## The slicers are rows

This module keeps the name of the first slicer, but it holds every slicer Polari knows, as data:

- a `SlicerInstance` row per slicer: `kirimoto` (MIT, the browser slicer, also run headless) and `prusaslicer` (AGPL-3.0, run only as a separate program in its own container; see `AI-Notes/evaluations/PRINTER_STACK_GATE.md`);
- a `SlicerProfile` row per printer a slicer serves, named `<printer>@<slicer>`. `device_json` is the printer in the slicer's own words: Kiri:Moto device settings (the start and end code live here), or for PrusaSlicer the names of the presets to use (`bundle`, `printer`, `print`, `filament`) out of the bundles the image carries. `process_json` overrides single settings by the slicer's own names.

A printer Polari does not drive (a makerspace Prusa) has a `SlicerProfile` and no `PrinterDefinition`: the sliced file is carried to it.

The code that commands the slicers is `printing_suite/custom/slicers.py`. The images:

| image | made by | what it is |
|---|---|---|
| `polari/kirimoto:<commit>` | `custom/Dockerfile` | Kiri:Moto at the pinned commit, the web app |
| `polari/kirimoto-runner:<commit>` | `custom/runner/Dockerfile` | the same plus a virtual display and `kiri_run.js`, which slices one model through Kiri:Moto's Engine API with nobody at a screen |
| `polari/prusaslicer:<version>` | `custom/prusaslicer/Dockerfile` | PrusaSlicer from Debian, with its factory preset bundles |

`custom/build_image.py` gives the build command of each. Building downloads from the internet; slicing never does (every slice runs with no network).
