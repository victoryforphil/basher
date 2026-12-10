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


def run(episodes):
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=5, help="timed replays per observation mode")
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("--episodes must be positive")
    run(args.episodes)
