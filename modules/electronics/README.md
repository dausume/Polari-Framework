# electronics — the Electronics bench, as one app, as data

One manifest that names the whole bench: the modules it is made of and the engine workers they run on. The app is the
manifest; its pieces are the modules it requires. This module adds no object, no door, no page and no compute of its
own (plan: `AI-Notes/plans/ELECTRONICS_APP_PLAN.md`, step ea-1).

## What the app is made of

| piece | module |
|---|---|
| Boards, pins, registers, memory, the bench and the workbench, the pin view | `board` |
| C functions as atoms, firmware solutions, Purposes, Missions, budget, scores | `cmod` |
| Oscilloscopes and meters, captures, measurements | `instruments` |
| Hardware no-code: solutions that span board, bridge and Polari; the simulated bench | `hwnocode` |
| Electronic devices and digital hardware under them | `electrodevice`, `hwdigital` |
| The link between a board and Polari | `grpcbridge` |
| PCB: schematic, layout, parts to buy, fabrication | `pcb` |
| Fault scenarios and proofs on the board twins | `firmwarefaults`, `mathproofs` |
| Scoring | `scoring` |
| What is plugged into this computer | `hwmap` |
| The light test, the first slice of the app | `uno_core_demo` |

The hardware map needs `hardwareapps` and `islemesh`; they come with it.

## Engines

Six workers, each a tile of the isle catalog that provides the engine of the same name, reached at
`https://<tile>.isle` over verified TLS:

| engine | tile | may run on |
|---|---|---|
| `board` | `board-engines` | any member |
| `scope` | `scope-engines` | any member |
| `formal` | `formal-engines` | any member |
| `esp` | `esp-engines` | any member |
| `pcb` | `pcb-engines` | any member |
| `bridge` | `bridge-engines` | the device with the USB boards |

## How it shows and installs

The `electronics` row of the Polari apps (`polariapps.apps_seed`, same name on purpose) carries the menu and the module
list. From that row the catalog (`GET /api/islemesh/catalog`, `GET /api/islemesh/catalog/electronics`) shows the app,
the one command that installs its launcher (`pol apps shell electronics`), and which of its modules no instance of the
isle carries yet, each with the verb that adds it (`isle polari module add <module> --to <instance>`), or, on an isle
with no instance, the one step that deploys a new instance with the whole list (`isle polari instance deploy --modules <list>`).

## Limits, said plainly

Listing this module on an instance loads nothing by itself: the instance must list the thirteen modules too. Module
health says so: the app is `online` only where the instance carries all thirteen, and otherwise `degraded` with the
missing modules named. The manifest says which engines the bench needs, not whether a worker is running; a tile without
a published release has no deploy step yet and says so.

## Selftest

```
pol modules selftest electronics
PYTHONPATH=.:modules python3 -m electronics.electronics_selftest   # on the host, from polari-framework/
```

Conformance: `pol modules conform electronics`
