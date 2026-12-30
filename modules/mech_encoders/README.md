# Mechanical encoders (`mech_encoders`)

Position sensing of a mechanical drive as rows, checked and sized natively (arc mdg, MECHANICAL_DRIVE_GENERATOR_PLAN.md).

**Kind:** polari-app · **requires:** nothing

## What it does

- **Check** (`custom/encoder.py`, analysis `mech-encoder-check`): a `MechanicalEncoderDefinition` against a need: absolute range through a reduction, how much sensor error the turn count of a vernier tooth pair survives, resolution and angle lag at the output, the field of a diametral disc magnet at the sensor, the wander of the reading when the sensor sits off the axis, and the turn a stray field causes.
- **Size** (analysis `mech-encoder-size`): every vernier tooth pair of a `MechanicalEncoderSpace` against an absolute range wanted at the output.

The ratio, speed, pole pairs and stray field arrive as numbers: this module knows nothing about a motor or a gearbox.

A sensor's own figures (counts, angle error, delay, field window) are only what the row's source states or what the caller gives. Bought sensor parts are named, and none of their datasheet figures is stored.

The magnet field is a closed form for a uniformly magnetised disc, checked against magpylib 5.1.1 (BSD-2-Clause); the selftest holds the reference values, so magpylib is not needed to run it.

Not modelled: temperature drift of the magnet, tilt, sensors that read something other than the in-plane field direction at one point, tooth-pair eccentricity, noise.

## Selftest

```
PYTHONPATH=.:modules:polariApiServer python3 modules/mech_encoders/mech_encoders_selftest.py
```

## Encoder generators

The kind of encoder is a row (`MechanicalEncoderGenerator`), named by the check and the sizing search as `generator` (`all` lists every built kind together):

- `meg-vernier-pair` (default): two single-turn sensors on a vernier tooth pair; the search lists every pair of a `MechanicalEncoderSpace`.
- `meg-motor-and-output`: one sensor on the motor shaft, one on the output. Absolute over one output turn; the turn count survives 180 / ratio degrees at the output against output sensor error + reduction backlash + motor sensor error / ratio.
- `meg-single-turn`: one sensor on the motor shaft: absolute within one motor turn.
- `meg-optical-disc`, `meg-inductive-pcb`: not built.

A new kind is a new row naming two functions: one giving the absolute range and the turn-count step, one listing what the kind can be for a need.
