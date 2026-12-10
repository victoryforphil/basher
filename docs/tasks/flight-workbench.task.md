---
title: Flight workbench iterations
created: 2026-12-09
status: active
---
# Flight workbench iterations

## Verified

- [x] Run two independent simulations in Studio; exercise run, pause, step, inspect, reset and shutdown on a desktop.
- [x] Fly the gate with ground-truth feedback, export RGB video and reload the CSV. Baseline: goal at 4.33 s, 5.75 m flown, 131 samples including reset.
- [x] Edit mass, validate against the Rust model and undo. Check that changing camera tilt changes RGB without changing initial pose.
- [x] Exercise vector environments with different time limits; one can reset while its neighbor finishes.

## Review queue

- [ ] Exercise the desktop flow in CI; right now the display-backed interactions are manually verified.
- [ ] Collision is sampled at tick endpoints. Reproduce thin-wall and rounded-corner cases before changing the contact rule.
- [ ] Profile state-only vs RGB stepping with the same episode before optimizing or changing transport.
- [ ] Let arbitrary Gym policies use the flight trace recorder directly, including scalar and vision observations.
