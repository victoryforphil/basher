"""Measure end-to-end Gym step throughput on the reference gate flight."""
import argparse
from statistics import median
from time import perf_counter_ns

import numpy as np

from basher_env import BasherEnv
from gate_cruise import GateCruise


def reference_flight():
    tape = []
    with BasherEnv() as env:
        state, info = env.reset(seed=0)
        policy = GateCruise(info["hover_fraction"], info["dt"] * env.repeat)
        while True:
            action = policy(state)
            state, reward, done, timeout, info = env.step(action)
            tape.append((action, state, reward, done, timeout, info))
            if done or timeout:
                if info["outcome"] != "goal":
                    raise RuntimeError(f"reference flight ended with {info['outcome']}")
                return tape


def replay(env, tape):
    _, reset_info = env.reset(seed=0)
    elapsed_ns = 0
    for action, state, reward, done, timeout, info in tape:
        start = perf_counter_ns()
        obs, actual_reward, terminated, truncated, actual_info = env.step(action)
        elapsed_ns += perf_counter_ns() - start
        actual_state = obs["state"] if env.vision else obs
        if not np.array_equal(actual_state, state) or (
            actual_reward, terminated, truncated, actual_info
        ) != (reward, done, timeout, info):
            raise RuntimeError(f"flight diverged at tick {info['ticks']}")
    return elapsed_ns / 1e9, actual_info["ticks"] * reset_info["dt"]


def camera_breakdown(tape, episodes):
    print("\nMean per frame (ms); delivery includes request, header and payload read")
    print(f"{'size':<16} {'Rust render':>12} {'delivery':>12} {'round trip':>12}")
    with BasherEnv() as env:
        for width, height in ((160, 96), (320, 180)):
            total_ns = render_ns = 0
            for episode in range(episodes + 1):
                env.reset(seed=0)
                for action, *_ in tape:
                    env.step(action)
                    start = perf_counter_ns()
                    pixels, duration = env.client.profiled_frame(width, height)
                    elapsed = perf_counter_ns() - start
                    if episode > 0:
                        total_ns += elapsed
                        render_ns += duration
                    if len(pixels) != width * height * 3:
                        raise RuntimeError("unexpected frame size")
            scale = 1e6 * episodes * len(tape)
            delivery_ns = total_ns - render_ns
            print(f"{width}x{height:<12} {render_ns/scale:12.3f} {delivery_ns/scale:12.3f} {total_ns/scale:12.3f}")


def run(episodes, camera=False):
    tape = reference_flight()
    print(f"{len(tape)} actions per episode; median of {episodes} episodes after one warm-up")
    print(f"{'observation':<16} {'ms/step':>10} {'steps/s':>10} {'sim s/wall s':>14}")
    for label, vision, size in (("state", False, (160, 96)), ("RGB 160x96", True, (160, 96)),
                                ("RGB 320x180", True, (320, 180))):
        with BasherEnv(vision=vision, size=size) as env:
            replay(env, tape)
            samples = []
            for _ in range(episodes):
                wall_time, sim_time = replay(env, tape)
                samples.append(wall_time)
        wall_time = median(samples)
        rate = len(tape) / wall_time
        print(f"{label:<16} {1000/rate:10.3f} {rate:10.1f} {sim_time/wall_time:14.1f}")
    if camera:
        camera_breakdown(tape, episodes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=5, help="timed replays per observation mode")
    parser.add_argument("--camera", action="store_true", help="also split frame round trips into Rust rendering and delivery")
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("--episodes must be positive")
    run(args.episodes, args.camera)
