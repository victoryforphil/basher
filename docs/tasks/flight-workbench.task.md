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

- [x] Exercise the desktop flow using the same integration test on a desktop and in CI under Xvfb.
- [x] Reproduced tunneling: a 37.5 cm tick crossed a 1 cm wall. Sweep the body to first contact (x = 2 cm in this case); tested a diagonal corner miss that an expanded box would incorrectly reject.
- [ ] Profile state-only vs RGB stepping with the same episode before optimizing or changing transport.
- [x] Let arbitrary Gym policies use the same `RecordFlight` wrapper as the studio; check partial final steps and vision observations.
