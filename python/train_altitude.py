"""Fit a two-gain altitude policy by seeded random search in BasherEnv."""
import argparse

import numpy as np

from basher_env import BasherEnv


TARGET_M = 2.0
HORIZON_TICKS = 960  # Four simulated seconds.


def scenarios(rng, pairs):
    """Equal numbers of starts below and above the setpoint, with vertical wind."""
    offsets = rng.uniform(0.5, 1.25, (pairs, 2))
    heights = TARGET_M + (offsets * [-1, 1]).ravel()
    return list(zip(heights, rng.uniform(-2, 2, len(heights))))


def episode_error(env, gains, start_m, wind_mps):
    state, info = env.reset(options={
        "spawn": [0, 0, start_m], "wind": [0, 0, wind_mps],
        # Keep the navigation goal outside the vertical flight path.
        "goal": [6, 0, TARGET_M], "obstacles": [],
    })
    hover = info["hover_fraction"]
    position_gain, damping_gain = gains
    weighted_error = 0.0
    previous_tick = 0
    while True:
        collective = hover + position_gain * (TARGET_M - state[2]) - damping_gain * state[5]
        action = [float(np.clip(collective, 0, 1))] * 4
        state, _, terminated, truncated, info = env.step(action)
        ticks = info["ticks"]
        error = abs(TARGET_M - float(state[2]))
        weighted_error += error * (ticks - previous_tick)
        previous_tick = ticks
        if terminated or truncated:
            # Hold the terminal error for any unflown portion of the evaluation window.
            weighted_error += error * (env.limit - ticks)
            return terminated, weighted_error / env.limit


def evaluate(env, gains, cases):
    results = [episode_error(env, gains, height, wind) for height, wind in cases]
    failures, errors = zip(*results)
    return sum(failures), np.mean(errors)


def run(seed, candidates):
    train_seed, search_seed, eval_seed = np.random.SeedSequence(seed).spawn(3)
    train_cases = scenarios(np.random.default_rng(train_seed), pairs=2)
    held_out = scenarios(np.random.default_rng(eval_seed), pairs=6)
    search = np.random.default_rng(search_seed)
    baseline = (0.0, 0.0)  # Constant hover thrust, no feedback.
    with BasherEnv(limit=HORIZON_TICKS) as env:
        gains = baseline
        best = evaluate(env, baseline, train_cases)
        for candidate in search.uniform(0, [0.6, 0.4], size=(candidates, 2)):
            score = evaluate(env, candidate, train_cases)
            if score < best:
                best, gains = score, candidate
        baseline_failures, baseline_error = evaluate(env, baseline, held_out)
        learned_failures, learned_error = evaluate(env, gains, held_out)

    print(f"Seed {seed}; {candidates} candidates on {len(train_cases)} training cases")
    print(f"Position gain {gains[0]:.4f}, damping gain {gains[1]:.4f}; training MAE {best[1]:.3f} m")
    print(f"Held-out altitude MAE ({len(held_out)} cases): "
          f"constant hover {baseline_error:.3f} m (contacts: {baseline_failures}), "
          f"learned {learned_error:.3f} m (contacts: {learned_failures})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--candidates", type=int, default=24)
    args = parser.parse_args()
    if args.seed < 0 or args.candidates < 1:
        parser.error("--seed must be nonnegative and --candidates must be positive")
    run(args.seed, args.candidates)
