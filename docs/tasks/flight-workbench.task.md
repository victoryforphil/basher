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
- [x] Shade only the nearest visible surface. On the gate flight, mean Rust render time fell from 0.850 to 0.684 ms at 160×96 and from 3.104 to 2.615 ms at 320×180. Before/after SHA-256 of all 131 raw 320×180 frames matched (`eff475a922556a4f100723ba319ba0a83e37bf8f5d73d7b1da142e519f757598`).
- [x] Let arbitrary Gym policies use the same `RecordFlight` wrapper as the studio; check partial final steps and vision observations.
- [x] Fit the editor viewport to the spawn, goal and all obstacle bounds. A desktop test opens a course spanning x = 100…164 m, checks that markers and walls are visible, drags a new wall to the expected world coordinates, then erases it through the canvas.
- [x] Fixed the viewport regression reported by CI: with a 24 px desktop font, the fitted spawn label extended 29 px past the canvas edge. Keep labels inside using their rendered bounds; the desktop regression still checks the original marker and wall coordinates.
- [x] Save As stages validated JSON next to the destination and replaces it only after writing succeeds. Injected a partial write and disk-full error through the editor: previous bytes and path survived, no draft remained, and retry loaded the expected JSON.
- [x] Closing an editor or Studio asks before discarding changes since the last successful save. Desktop tests cover cancel, discard, save-on-close, cancelling Save As, undo back to clean, and stepping Studio after cancelling shutdown.
- [x] Ran the README's image-only Gym rollout through termination and reloaded its telemetry CSV. `TransformObservation` outside `RecordFlight` exposes just an H×W×3 `uint8` box while the recorder retains state and actions. Tested both reset and terminal observations at a non-default resolution.
- [x] State-only environments now skip the RGB observation-space allocation. With `size=(1920, 1080)` and seven constructions per version, median peak Python-traced allocation fell from 29.67 to 0.06 MiB. Reset and step returned 16-element states; explicit render still delivered 6,220,800 RGB bytes.
- [x] Verified collective steps from hover to thrust fractions 0.2 and 0.8 with 25 ms and 100 ms rotor lag and zero drag. Over the first 60 ticks, Gym vertical velocity stayed within 0.000001 m/s of the reference that sums squared analytic rotor speeds at tick endpoints. The same four cases now run in the Rust integration suite.
- [x] At 25 ms lag, after 0.25 s the old endpoint rule overestimated upward velocity by 0.01666 m/s at demand 0.8 and underestimated it by 0.01070 m/s at demand 0.2. Switched to mean thrust over each tick. In eight Gym runs (1, 25, 100, 1000 ms lag; rising/falling steps), the largest velocity error against continuous impulse was 0.0000014 m/s. The gate flight still finished at 4.33 s.
- [x] Added an optional sinusoidal gust to the episode base wind. Over a full 0.4 s gust cycle, Gym state samples were identical across resets and action repeats 1 and 8. Zero amplitude matched the baseline; the model editor accepted adding and clearing the gust.
- [x] Recorded the exact wind vector passed to dynamics, including the last tick of a shortened action repeat. For a 10-tick run at repeat 8, verified samples from tick starts 0, 7 and 9, reopened the CSV and scrubbed `wind_y` in the inspector. Legacy CSVs keep their original channels on load and re-export.
- [x] Added wind/vehicle velocity overlays for matching world axes. A desktop test reopened a gust CSV, selected the lateral overlay, and verified a common m/s scale, tick-proportional spacing (0, 8, 10), and both values at the scrubbed sample.
- [x] The summary CLI loads Tk only for interactive plots. Ran the CLI on two recorded CSVs in a subprocess with no display and an unavailable Tk module; both JSON lines matched the flight summary in input order.
- [x] Ran `python python/train_altitude.py --seed 42` twice: random search over 24 gain pairs on four training cases gave identical results. On 12 held-out cases, four-second altitude MAE fell from 0.797 m (constant hover, one contact) to 0.093 m (learned feedback, no contacts). Seed 7 gave 0.769 vs 0.099 m. No additional training dependency.
- [x] `train_altitude.py --worst-trace worst.csv` saves the learned policy's highest-MAE held-out flight. With seed 42, case 11 produced 121 samples; reloading the CSV and weighting altitude errors by elapsed ticks reproduced 0.132415 m MAE. Aggregate scores matched a run without recording.
- [x] Added `spawn_rpy_deg` to scenes, Gym reset and the Model editor. A 30° roll with 90° yaw produced the expected quaternion, changed the reset frame and tilted collective thrust toward world +X. Invalid vector length was rejected, and default reset restored the original state and pixels.
- [x] Plan view shows the projected nose at spawn. The desktop regression checked the default +X heading, +90° yaw toward canvas top, reversed projection beyond vertical pitch, omission at vertical, and redraw after undo.
- [x] The editor previews a dashed, snapped wall footprint during a drag. Verified with canvas events that a zero-height drag has no preview, a reverse drag matches the final wall's coordinates, and the scene and undo stack change only on placement.
- [x] **Edit course** now lives on each Studio panel. Loaded separate files, opened the right editor while running, saved wind `[0, 3, 0]`, and reloaded the right flight. Left file bytes, flight instance and tick count were unchanged.
- [x] Reproduced a failed policy switch with a course missing required fields. Studio now restores the selector from the active flight. The desktop test also rejects a non-object course, advances the original run to tick 16, repairs the file and switches successfully to the requested policy at tick 0.
- [x] Trace exports now use the same staged replacement as course saves. Invoked Studio's **Export CSV**, injected a disk-full error after the header was written, and verified that the previous export survived byte-for-byte, the panel reported the error, and no draft remained. Retrying after another step exported ticks 0, 8 and 16.
- [x] Trace loading now reports the path, source line, and offending field for invalid numbers and incomplete rows. Through `--summary`, verified that a bad `vz` and a missing trailing `outcome` on line 3 each produce a nonzero exit and no JSON or traceback. Valid legacy traces still load and re-export.
- [x] The trace reader rejects repeated or decreasing ticks and timestamps, with a file, line and field diagnostic. `--summary` accepted a real timeout at ticks 0, 8, 10 and rejected a final timestamp changed to 0.01 s on line 4. No fixed action interval is required.
- [x] Verified depth ordering through Gym reset frames. With a half-width wall at x=3 m, both sampled rays still saw the goal at x=2 m. Moving the goal to x=5 m changed only the covered ray to the wall reference; the exposed ray matched the unobstructed goal. The regression compares against same-scene controls rather than fixed RGB values.
- [x] Documented focal lengths, pixel-center coordinates, and the Basher-to-OpenCV axis convention. With a 160 × 96 Gym reset frame and 60° horizontal FOV, the off-axis goal appeared at column 53, row 31 as projected. Moving the goal behind the camera changed only that pixel.
- [x] Studio reads and validates the selected course before opening an editor. Exercised **Edit course** during playback with a missing file, truncated JSON, and a course missing required fields. Each error named the path, left no editor window, and allowed the paused flight to advance another eight ticks. Restoring the file let the same button open it.
- [x] **Edit course** now raises the existing editor for the selected path before reading the file again. Opened a course from the left panel, changed its wind, hid the window, then invoked the right panel's button through a symlink to that course. The same window regained focus, and Undo restored the saved wind.
- [ ] **Save as…** can still write over a different course that is open in another Studio editor. Detect that destination before writing, keep both editors' changes, and allow retry with an unused name.
