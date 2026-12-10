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
- [x] Profiled `python/benchmark.py --episodes 5` on an i9-10850K with a release build. For the same 130-action gate flight, the median episode averaged 0.036 ms/step state-only, 0.894 ms at 160×96 RGB, and 3.252 ms at 320×180 RGB. All trajectories and rewards matched step for step.
- [x] Split render and delivery with `python python/benchmark.py --camera`. Over 650 timed frames per size on the same release build, Rust rendering averaged 0.850 ms at 160×96 and 3.104 ms at 320×180. The remaining request/header/payload round trip averaged 0.028 and 0.073 ms respectively. Rendering accounts for about 97–98% on this two-wall course.
- [ ] Try shading only the nearest visible surface instead of computing sky and ground colors for pixels later covered by a wall. Compare profiled render time and byte-for-byte gate footage before accepting the change.
- [x] Let arbitrary Gym policies use the same `RecordFlight` wrapper as the studio; check partial final steps and vision observations.
