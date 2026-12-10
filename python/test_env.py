import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np

from basher_env import BasherEnv
from flight_trace import FlightTrace
from gate_flight import fly
from record_flight import RecordFlight


class FlightLoopTest(unittest.TestCase):
    def test_recorder_preserves_vision_and_partial_final_step(self):
        with RecordFlight(BasherEnv(vision=True, repeat=8, limit=10)) as env:
            obs, info = env.reset()
            dt = info["dt"]
            action = [info["hover_fraction"]] * 4
            env.step(action)
            obs, _, terminated, truncated, _ = env.step(action)
            self.assertTrue(env.observation_space.contains(obs))
            self.assertTrue(truncated and not terminated)
            self.assertEqual([r["tick"] for r in env.trace.rows], [0, 8, 10])
            self.assertEqual(env.trace.rows[-1]["time_s"], dt * 10)

    def test_reference_flight_and_trace_agree(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "flight.csv"
            result = fly(trace=path)
            self.assertEqual(result["outcome"], "goal")
            self.assertEqual(FlightTrace.load(path).summary(), result)
            self.assertAlmostEqual(result["goal_error_m"], 0.35, places=5)
            self.assertGreater(result["path_m"], 5)

    def test_seeded_wind_and_camera_mount(self):
        with BasherEnv(wind_jitter=1.5, vision=True) as env:
            level, info = env.reset(seed=7)
            tilted, replay = env.reset(seed=7, options={"camera": {"tilt_deg": 22}})
            self.assertEqual(info["wind"], replay["wind"])
            self.assertFalse(np.array_equal(level["rgb"], tilted["rgb"]))
            _, changed = env.reset(seed=8)
            self.assertNotEqual(info["wind"], changed["wind"])

    def test_reset_after_goal_replays_state_and_pixels(self):
        env = BasherEnv(vision=True)
        self.addCleanup(env.close)
        first, _ = env.reset(options={"goal": [0, 0, 1.2]})
        _, reward, done, timeout, info = env.step(np.full(4, 0.44))
        self.assertEqual(info["outcome"], "goal")
        self.assertTrue(done and not timeout)
        self.assertGreater(reward, 9)
        again, info = env.reset(options={"goal": [0, 0, 1.2]})
        self.assertEqual(info["ticks"], 0)
        for key in first:
            np.testing.assert_array_equal(first[key], again[key])
