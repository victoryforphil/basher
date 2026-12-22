# Basher

A headless FPV quad simulator for writing controllers and training Gymnasium policies.
The Rust library advances one quad at 240 Hz. Request an onboard camera frame when
you need pixels; state-only episodes don't run the renderer.

## Open the flight studio

```sh
cargo build --release --locked
python -m venv .venv
source .venv/bin/activate
pip install -r python/requirements.txt
python python/studio.py
```

![Two simulated flights in the studio, gate cruise on the left and altitude hold on the right](docs/studio.png)

Press **Run** to compare the gate cruise and altitude PID on separate simulator
processes. Pause, step one action, change playback speed, or reset both runs.
Each panel can load its own course and controller. **Edit course** pauses playback
and opens that panel's current course file. **Inspect** snapshots the
current trace for plotting and scrubbing; **Export CSV** saves it. Studio and
the course editor need Tk and a desktop; training and video capture do not.

## Examples and analysis

```sh
python python/altitude_hold.py --speed 2
python python/train_altitude.py --seed 42
python python/gate_flight.py --trace flight.csv
python python/trace_inspector.py flight.csv
python python/trace_inspector.py --summary flight.csv
python python/benchmark.py --episodes 5
```

The altitude example climbs from 1 m to 2 m. `--speed 2` plays ten simulated seconds in
five wall-clock seconds if the host keeps up. Omit the flag to run unpaced.
Both modes use the same integration step.

`train_altitude.py` learns two feedback gains by random search using the existing
NumPy/Gym dependencies. Each candidate flies the same four training cases for
up to four simulated seconds, starting above and below 2 m in vertical wind.
Selection prefers fewer contacts, then lower mean absolute altitude error.
After contact, the score counts the terminal error for the remaining time.
The script then compares the chosen policy and a constant-hover baseline on
12 fresh cases drawn independently from the same distribution. This evaluates
vertical control with ground-truth state; it does not train a vision policy.

To inspect the learned policy's held-out flight with the largest altitude error:

```sh
python python/train_altitude.py --seed 42 --worst-trace worst.csv
python python/trace_inspector.py worst.csv
```

Choose `z` to see how closely the altitude approaches 2 m, or `wind_z + vz (m/s)` to
compare vertical wind and vehicle velocity. The reported case number is one-based;
ties go to the first case.

On a headless training host, `python python/trace_inspector.py --summary a.csv b.csv`
prints one JSON result per file in argument order. This mode needs neither Tk nor a display.

The benchmark replays the same gate flight with state-only, 160×96 RGB, and
320×180 RGB observations. It times the public Gym `step()` call, including
frame transfer, and checks that every mode produces the same flight state,
reward, and termination. Startup, reset, policy inference, and verification
are outside the timed interval.
Add `--camera` for a second pass that measures Rust rendering inside each frame
request and reports the remaining round-trip time through the Python payload read.

The gate example uses ground-truth state feedback to fly the straight course.
To inspect your own controller, wrap the base environment in `RecordFlight`
(`from record_flight import RecordFlight`). Run your policy as usual, then call
`env.trace.save("my-run.csv")` before resetting. The wrapper records telemetry
for both vector-of-state and RGB observations, without retaining frames.
To record the actual onboard frames as a standard video:

```sh
python python/gate_flight.py --rgb --trace flight.csv | ffmpeg -f rawvideo \
  -pixel_format rgb24 -video_size 320x180 -framerate 30 -i - -pix_fmt yuv420p flight.mp4
```

## Use the environment

Run with `PYTHONPATH=python` from the repo root:

```python
from basher_env import BasherEnv

with BasherEnv(vision=True, repeat=8, limit=7200) as env:
    obs, info = env.reset(options={"wind": [0, 1, 0]})
    while True:
        obs, reward, terminated, truncated, info = env.step(env.action_space.sample())
        rgb = obs["rgb"]  # H × W × 3, uint8; OpenCV expects BGR: rgb[:, :, ::-1]
        if terminated or truncated:
            break
```

- **Action:** four thrust fractions in `[0,1]`, ordered front-left, front-right,
  rear-right, rear-left. Level hover is about `0.436` on all four motors.
- **Observation:** position (world m), velocity (world m/s), body-to-world
  quaternion (xyzw), body angular velocity (rad/s), goal position (world m).
  Body axes are +X forward, +Y left, +Z up. With vision enabled
  you get `{"state", "rgb"}`. `env.render()` also returns RGB on demand.
- **Clock:** `repeat=8` holds each action for up to eight ticks (30 Hz control).
  Steps stop early at contact or goal. `info["ticks"] / 240` is elapsed sim time.
- **Reward:** reduction in distance to goal in metres, plus 10 on goal or minus
  10 on collision. Timeout truncates the episode; goal or collision terminates it.
- **Reset:** restores the scene's spawn pose, zero velocities and hover motor speeds.
  By default the quad is level and points along world +X. To start tilted, use
  `env.reset(options={"spawn_rpy_deg": [30, 0, 90]})` or enter the roll, pitch,
  and yaw in the editor's **Model…** dialog. Angles use right-hand rotations;
  yaw +90° turns the nose toward world +Y. The FPV camera follows the body.
  Override scene fields via `options`; the base simulation uses no randomness.
  `BasherEnv(wind_jitter=1.0)` adds an independent uniform ±1 m/s offset per
  world axis on reset. `reset(seed=...)` reproduces the wind, reported in `info`.
  If the simulator rejects a scene, the current flight and its seeded wind sequence are preserved.
  Each environment has its own child process and can be used by a vectorized trainer.

For a repeatable crosswind disturbance, use
`env.reset(options={"gust": {"amplitude": [0, 4, 0], "period_s": 2}})`.
This adds a sinusoidal world-Y wind to the episode's base wind: +4 m/s at
0.5 s and −4 m/s at 1.5 s. The phase restarts at reset and follows physics
time, including during accelerated playback. In the course editor, set both
gust fields under **Model…**, or clear both to disable it.
`info["wind"]` is the initial world wind on reset and the wind used in the last
physics tick on step (m/s, including gust and jitter). **Inspect** exposes the
same samples as `wind_x`, `wind_y`, and `wind_z`. With action repeats, a CSV row
records the last tick's wind, not the average over the action. Older CSVs open
with their original channels.

In the inspector's channel selector, choose **wind_y + vy (m/s)** to compare
lateral wind and vehicle velocity on one scale. Scrub to read both at the same
simulation time. The same comparison is available for X and Z in wind traces.
To inspect a gate approach, choose **x + goal_x (m)**. The solid line shows the
quad's position and the dashed line shows the course goal on the same metre scale.
Y and Z have matching overlays, including in older CSVs without wind channels.

### Project a landmark into the FPV image

For a `W` × `H` frame, use the scene's `camera.horizontal_fov_deg` (default 90°).
The pinhole camera has square pixels, zero skew, and no lens distortion. In
OpenCV's pixel convention, `(0, 0)` is the center of the top-left pixel:

```text
fx = fy = W / (2 * tan(horizontal_fov_deg * pi / 360))
cx = (W - 1) / 2
cy = (H - 1) / 2
```

Express the landmark relative to the quad's position in the **mounted camera
axes** `(forward, left, up)`. These match the body axes at zero mount tilt;
positive `camera.tilt_deg` raises the optical axis without changing the intrinsics.
OpenCV camera coordinates `(right, down, depth)` are `(-left, -up, forward)`.
For positive depth, the pixel column is `u = cx - fx * left / forward` and
the row is `v = cy - fy * up / forward`. Index a Gym RGB frame as `image[v, u]`
after rounding to the nearest pixel and checking bounds.

For example, at 160 × 96 and 60° horizontal FOV, `fx = fy ≈ 138.56` pixels.
A landmark 120 m forward, 23 m left and 14.25 m up projects to column 53, row 31
after rounding.

### Give a policy only the camera image

Put `RecordFlight` **inside** Gymnasium's `TransformObservation`. The recorder
sees the simulator state for analysis; the outer environment's observation
space is the camera's `uint8` box. Both `reset()` and `step()` return the RGB
array directly, without a state vector or a second render request.

```python
from operator import itemgetter

from gymnasium.wrappers import TransformObservation
from basher_env import BasherEnv
from record_flight import RecordFlight

recorded = RecordFlight(BasherEnv(vision=True, size=(160, 96)))
with TransformObservation(recorded, itemgetter("rgb"), recorded.observation_space["rgb"]) as env:
    image, info = env.reset(seed=42)  # shape: (96, 160, 3)
    while True:
        action = env.action_space.sample()  # replace with policy(image)
        image, reward, terminated, truncated, info = env.step(action)
        if terminated or truncated:
            break
    recorded.trace.save("vision-flight.csv")
```

## Edit a course

`python python/scene_editor.py scenes/course.json` opens a top-down editor
(requires Tk and a desktop). Drag to preview a wall's footprint, snapped to
0.1 m, and release to place it. Click to place the
spawn or goal at the selected height. The spawn arrow shows the quad's nose
direction in plan view (+X right, +Y up); a vertical nose has no heading arrow.
The view fits the markers and walls on
open; **Fit course** recentres and rescales it after edits. Save as JSON, then pass the file to
`BasherEnv(scene="my-course.json")`. Coordinates and obstacle min/max bounds
are in metres; wind is a world velocity in m/s. **Model…** edits airframe mass,
inertia, thrust, drag, rotor lag, wind, and camera FOV/tilt. The editor validates
changes with the Rust simulator. In Studio, reset to reload a saved course.

## Rust and verification

Native controllers use `Sim::new`, `Sim::step`, and `Sim::state` directly.
See [simulator design](docs/designs/simulator.md) for the model, protocol, and limits.

```sh
cargo test
python -m unittest discover -s python
```
