# mech_protection (arc mpr)

Machine fault protection as rows. Dustin, 2026-12-11: "make shear pins something in that as well and possibly
account for other machine fault systems".

A guard caps what the member it protects sees. A sacrificial guard must also stop the machine once it has gone: a
sheared pin disconnects the drive and a crushed fuse shortens, but neither stops the motor.

**Rows**
- `MechFaultGuardKind`: the 14 seeded kinds:
  - shear pin;
  - crush fuse (folded, material_origami);
  - ball-detent torque limiter;
  - friction slip clutch;
  - breakaway mount;
  - relief valve;
  - burst disc;
  - electrical fuse;
  - circuit breaker;
  - motor current limit / stall detection;
  - thermal cutout;
  - limit switch;
  - hard stop;
  - controller watchdog.

  Each row gives what the kind trips on, how it resets, whether it cuts the energy by itself, the detections it may
  use, its sizing analysis, and the firmwarefaults Technique rows a firmware detection leans on (watchdog,
  timeout-fsm). Descriptions are functional only: no trip numbers.
- `MechFaultGuard`: one device fitted to a machine. It holds the kind, load path, fault, unit, trip band with its
  source, path factor (for example N per A), normal maximum and margin, the protected member and its capacity,
  fault energy and stroke (absorbers), detection, state, and the `OrigamiUnit` of a folded crush fuse.

**Read-only analyses** (solutions `mpr-run-*`)
- `mpr-guard-check`:
  - trip band with its source;
  - trip low ≥ margin × normal maximum;
  - trip high (× path factor) < capacity;
  - fault energy for absorbers;
  - detection;
  - state;
  - the fuse unit's folds, via material_origami when it is present.

  Detection rules:
  - A sacrificial guard that does not cut the energy needs a break-wire, contact, geometry lock or motion check;
    'inherent' and 'none' are refused.
  - A break-wire needs a coded resistance in the hardware enable loop.
  - A contact must be in the loop.
  - Motion-mismatch is firmware, so it is a needs-check: it leans on the watchdog and timeout techniques.
  - An auto-resetting guard with only inherent detection is a needs-check.
- `mpr-path-check`: every guard on one load path, in the path's unit:
  - trip bands must not overlap;
  - every trip is below the weakest member;
  - none trips in normal running;
  - a sacrificial guard below a resettable one is a needs-check, because every overload would cost a part.
- `mpr-shear-pin-size`: nominal F = n (π d²/4) τ_u and T = F r, or the diameter for a target torque.
  - τ_u is the core material's `shearStrength`, or a stated value with its source.
  - The result is nominal and always a needs-check: the batch scatter is not held, so a guard's trip band comes from
    breaking pins.

**Not covered**
- Batch scatter of pins and fuses (tests).
- Fatigue of a pin under loads below its trip.
- Slip-clutch heating.
- Wiring the enable loop (electrical / embedded arc).
- The fuse height go / no-go gauge (jig_generation).
