---
title: Fixed-step quad simulation
tags: [physics, gym, vision]
status: active
---
# Fixed-step quad simulation

## Context

A PID loop and a vision policy need identical flight dynamics. A viewer's frame
rate and the time spent computing an action must not change the trajectory.

## Architecture

- `src/physics/`: motor lag, X-frame thrust mixing, rigid-body translation and
  rotation, quadratic body-axis drag relative to wind. Motor state persists
  between actions. The dynamics integrator knows nothing about rewards or goals.
- `src/world/`: spawn, goal, wind and axis-aligned solid boxes. Episode setup
  checks bounds and clearance. The editor writes this same model.
  An optional `gust` adds `amplitude * sin(2πt / period_s)` to base wind
  (including Gym reset jitter). Drag samples this wind at the start of each
  physics tick. The period must exceed two ticks; amplitude is in world m/s.
- `src/episode/`: owns one scene, vehicle state, motor bank and integer clock.
  Finds the earliest contact or goal crossing on each tick, with contact winning
  a tie. A timeout only applies if neither event was reached.
- `src/camera/`: reads a pose and scene and raycasts boxes, the goal marker and
  checkerboard ground. Rendering does not advance the clock.
- `src/main.rs`: a local stdio host for the library. `python/basher_client.py`
  owns its process and framing; `python/basher_env.py` owns Gym semantics.
- `python/flight_session.py` runs a reference policy through the public Gym adapter
  and appends observation/action pairs to `FlightTrace`. Both Studio panels and
  the gate example use this path. CSVs can be inspected without a simulator.

## Interfaces

The host accepts one JSON request per line and returns one JSON line. `reset`
needs `scene` and `limit` (ticks); `step` needs `action` and `repeat`. Both return
`state` and world `wind` (initial wind on reset; the last tick's applied wind on step).
Reset also returns `dt` and `hover_fraction`. Step returns `reward`, `outcome` and `ticks`. Errors have an `error`
string. `render` takes `width` and `height`; its `{"bytes": N}` header is followed
immediately by N raw RGB bytes, with no trailing newline. A render request with
`"profile": true` also returns `render_ns` in the header, measuring only the
`render_rgb` call. EOF closes the host.

## Trade-offs

A local process keeps native builds independent of the Python ABI and isolates
parallel environments. It copies each requested frame. The CPU camera has no
display or GPU dependency; its cost scales with pixels times box count.

## Current status

`spawn_rpy_deg` is optional `[roll, pitch, yaw]` in degrees, default `[0, 0, 0]`.
The initial body-to-world rotation is `Rz(yaw) Ry(pitch) Rx(roll)`; linear
velocity and body rates start at zero regardless of orientation.

Each episode models a single quad. A scene's optional `airframe` object sets mass,
diagonal inertia, per-rotor peak thrust, rotor time constant, and XYZ quadratic
drag coefficients. The command is a thrust fraction: motors lag in rotor speed
and thrust scales with squared speed. For each held command, the motor bank
advances rotor speed to the tick boundary and supplies mean thrust over the
interval to the force and torque integrator. This preserves the motor model's
continuous impulse during spin-up and spin-down. World angular momentum is carried through
each body rotation. The model uses fixed X-frame lever arms (±0.1 m).
Contact sweeps a 15 cm sphere along each tick's displacement against the ground
and solid boxes, including rounded edge and corner clearance. Terminal position
is clipped at the first event; velocity, attitude and elapsed time use whole ticks.
There is no post-impact bounce or sliding. The optional
`camera` sets `horizontal_fov_deg` (default 90) and `tilt_deg` (default 0, positive up). State observations are
ground truth. There is no sensor noise, vibration, or calibrated airframe yet.
