# controlspace

Control loops as no-code block diagrams, and the state object that commands a built loop.

- **`ControlDesign`** and **`ControlNode`**: a loop drawn as blocks (setpoint, measurement, sum, gain, PID, limits,
  filters, output). Nothing has a default: a design with no period, or a PID with a gain left out, is refused.
- **`ControlLoopState`**: the Polari object that carries a command down (setpoint, enable, a command number) and the
  report up (measurement, output, error, which command was last answered and how). It is the same object to a real
  board, to the twin and to simReal; its wire format is generated from the class by the standing gRPC automation.
- **`ControlPlant`** and **`ControlRun`**: a simple plant to try a design against (its numbers must state their
  source), and every trial kept, met or missed.
- **`custom/control_analyses`**: the doors: validate, step response, record a trial, compile; run by row name.
- **`ControlBinding`** and **`custom/control_binding`**: a loop on a board's pins: a potentiometer on an analogue
  pin, a PWM drive (or a replayed table and no drive, for tests). The generated C names no register: it uses the
  board template's hardware layer and requires its extra units of the HAL.
- **The firmware is a variant of the board module's UNO template**, `uno-control-loop` (seeded here, app
  `board/custom/firmware/uno/apps/control_loop.c`). The board's generator runs this module's compiler for the part
  that depends on the design and places it in the project:
  `pol board gen uno --variant uno-control-loop --knob control_design=D --knob control_binding=B --rows rows.json`
  (`--rows` on a machine with no server: `control_firmware.export_rows`), then `pol board build uno`.
- **`custom/control_sim`**: the reference evaluator, plants and step metrics.
- **`custom/control_state`**: the reference of what a board does with a command and in one control period.
- **`custom/control_device`**: the simulated device, speaking the same frame bytes as a real board, and the
  shuttle that runs one in simReal and one in the twin.
- **`custom/control_fixed`**: the fixed-point compiler: a design to an integer program and its C.
- **`custom/control_firmware`**: the generated firmware project for the ATmega328P around that C and the standing codec.
- **`custom/control_wire`**: the reference for a fixed-point board's float to count and back translation.

Every value is a float in its SI unit above the board. No rows are seeded: gains come from a bench or from tuning.

Plan and slices: `CONTROL_SPACE_PLAN.md`.

```
# from modules/
PYTHONPATH=.:.. python3 -m controlspace.controlspace_selftest
PYTHONPATH=.:.. python3 -m controlspace.controlspace_rows_selftest
```
