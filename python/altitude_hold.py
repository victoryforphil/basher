"""Climb from the course spawn to 2 m with a collective-thrust PID."""
import argparse
import time

from altitude_pid import AltitudePID

from basher_env import BasherEnv


def run(speed):
    env = BasherEnv(limit=2400)
    try:
        state, info = env.reset()
        dt = info["dt"]
        policy = AltitudePID(info["hover_fraction"], dt * env.repeat)
        start = time.monotonic()
        while True:
            state, _, done, timeout, info = env.step(policy(state))
            elapsed = info["ticks"] * dt
            if info["ticks"] % 240 == 0:
                print(f"{elapsed:4.0f} s   altitude {state[2]:.2f} m")
            if speed:
                time.sleep(max(0, start + elapsed / speed - time.monotonic()))
            if done or timeout:
                break
    finally:
        env.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--speed", type=float, default=0, help="wall-clock multiplier; 0 runs unpaced")
    args = parser.parse_args()
    if args.speed < 0:
        parser.error("--speed must be non-negative")
    run(args.speed)
