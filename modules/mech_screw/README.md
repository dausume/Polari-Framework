# mech_screw (arc msr)

Screw threads, lead and ball screws, nuts, and the checks a screw-driven axis needs.

- **Survey:** suite `AI-Notes/plans/SCREW_THREADS_AND_SCREW_DRIVES_SURVEY.md`.
- **Rulings:** D-msr-1..4, in §R of the survey.
- **Requires:** mech. Sliding-screw efficiency and back-drive are calculated by mech's `eq-mech-lead*` rows. They
  stay in mech until rename-with-alias (arc orm) can move them.

## Rows

- `MechThreadForm`: ISO metric, Unified, Acme, trapezoidal and ball gothic-arch. Each holds the factors from d and P
  to the pitch diameter, minor diameter and depth.
  - The trapezoidal factors are flagged unverified (D-msr-3).
- `MechThreadSize`: coarse ISO metric sizes M2–M16, Tr8x2 / x4 / x8, and SFU1610.
  - Lead = starts × pitch.
- `MechScrewShaft`: thread, material, length, root diameter and how it was made.
- `MechScrewNut`: plain, polymer, printed, spring split anti-backlash, or ball nut, with its return and preload
  mechanisms.
  - The own-design nuts (D-msr-4) are listed as `not-designed`.
- `MechScrewNutMechanism`: ball return paths, preload methods and the anti-backlash nut. Each cites its expired
  patent, back to the 1897 ball screws (US 601,451 Stevenson; US 610,044 Glenn).
- `MechScrewEndFixity`: β₁L for whirl and K for buckling, each with its own label.
- `MechScrewPartRating` (D-msr-2): C, C₀, PV limit, accuracy, backlash or friction for ONE exact part.
  - Values come from that part's own datasheet or certificate, or from our own measurement.
  - It never holds general tables.
- Equation rows `eq-screw-*`: pitch and minor diameter, whirl speed, buckling, nut bearing pressure, sliding speed,
  ball L10 hours and thermal growth.

## Read-only analyses

Each runs as a solution named `msr-run-*`.

- `msr-axis-check` checks:
  - whirl and buckling, against a margin of critical (0.8, a KNOB);
  - efficiency and back-drive;
  - nut PV, against the nut's own rating;
  - ball L10, from the nut's own C;
  - thermal growth.
- `msr-thread-geometry`.
- `msr-basis-register`.

Missing data gives `unknown`, never a pass.

## Next (msr-2)

- Thread-making routes as process rows, each with a hand and a machine variant (D-plw-12):
  - tap, die and change-gear single-point;
  - ELS single-point (Clough42 / NanoELS, MIT);
  - rolling, whirling and FDM-printed threads.
- Machine limits as ManufacturingCapability / ManufacturingLimit rows.
- The own-design nuts and the whirling ring, generated through `jig_generation`.
- Link the mech gantry rows to the shaft and nut rows here.
