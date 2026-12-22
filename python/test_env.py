import unittest
from operator import itemgetter
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np
from gymnasium.wrappers import TransformObservation

from basher_env import BasherEnv
from flight_trace import FlightTrace
from gate_flight import fly
from record_flight import RecordFlight


class FlightLoopTest(unittest.TestCase):
    def test_off_axis_goal_matches_documented_pinhole_projection(self):
        with BasherEnv(vision=True, size=(160, 96)) as env:
            scene = {"spawn": [0, 0, 1], "camera": {"horizontal_fov_deg": 60}, "obstacles": []}
            background, _ = env.reset(options={**scene, "goal": [-120, 23, 15.25]})
            visible, _ = env.reset(options={**scene, "goal": [120, 23, 15.25]})
            # At this distance the goal covers only the pixel in the README example.
            changed = np.any(visible["rgb"] != background["rgb"], axis=2)
            np.testing.assert_array_equal(np.argwhere(changed), [[31, 53]])

    def test_fpv_wall_occludes_only_the_covered_part_of_a_distant_goal(self):
        # A half-wall at x=3 covers the +Y (image-left) side of the forward view.
        wall = {"min": [3, 0, 0], "max": [3.2, 2, 2]}
        with BasherEnv(vision=True, size=(65, 33)) as env:
            def pixels(goal_x, obstacles):
                obs, _ = env.reset(options={"spawn": [0, 0, 1], "goal": [goal_x, 0, 1],
                                            "obstacles": obstacles})
                # One ray on each side of the optical axis, both inside the goal silhouette.
                return obs["rgb"][16, [31, 33]]

            near_goal, far_goal = pixels(2, []), pixels(5, [])
            wall_only = pixels(-2, [wall])
            background = pixels(-2, [])
            self.assertFalse(np.array_equal(wall_only[0], background[0]))
            self.assertFalse(np.array_equal(far_goal[1], background[1]))
            self.assertFalse(np.array_equal(near_goal[0], wall_only[0]))
            self.assertFalse(np.array_equal(far_goal[0], wall_only[0]))
            np.testing.assert_array_equal(pixels(2, [wall]), near_goal)
            np.testing.assert_array_equal(pixels(5, [wall]), [wall_only[0], far_goal[1]])

    def test_spawn_attitude_rotates_camera_and_thrust_on_reset(self):
        with BasherEnv(vision=True, repeat=1) as env:
            level, info = env.reset()
            np.testing.assert_array_equal(level["state"][6:10], [0, 0, 0, 1])
            tilted, _ = env.reset(options={"spawn_rpy_deg": [30, 0, 90]})
            sin15, cos15 = np.sin(np.pi / 12), np.cos(np.pi / 12)
            expected = np.array([sin15, sin15, cos15, cos15]) / np.sqrt(2)
            np.testing.assert_allclose(tilted["state"][6:10], expected, atol=1e-6)
            self.assertFalse(np.array_equal(level["rgb"], tilted["rgb"]))
            step, *_ = env.step([info["hover_fraction"]] * 4)
            # A 30° roll tilts thrust left-to-right; yaw 90° turns that toward world +X.
            accel = 9.81 * np.array([0.5, 0, np.cos(np.pi / 6) - 1])
            np.testing.assert_allclose(step["state"][3:6], accel * info["dt"], atol=1e-6)
            with self.assertRaises(ValueError):
                env.reset(options={"spawn_rpy_deg": [30, 90]})
            restored, _ = env.reset()
            np.testing.assert_array_equal(restored["state"], level["state"])
            np.testing.assert_array_equal(restored["rgb"], level["rgb"])

    def test_gust_restarts_at_reset_and_is_independent_of_action_repeat(self):
        def rollout(env, gust):
            _, info = env.reset(options={"wind": [1, 0, 0], "gust": gust})
            states = []
            for _ in range(4):
                for _ in range(24 // env.repeat):
                    obs, *_ = env.step([info["hover_fraction"]] * 4)
                states.append(obs)
            return np.stack(states)

        gust = {"amplitude": [0, 4, 0], "period_s": 0.4}
        with BasherEnv(repeat=8) as grouped, BasherEnv(repeat=1) as single:
            sampled = rollout(grouped, gust)
            np.testing.assert_array_equal(sampled, rollout(single, gust))
            np.testing.assert_array_equal(sampled, rollout(grouped, gust))
            lateral_velocity = sampled[:, 4]
            self.assertGreater(lateral_velocity[1], lateral_velocity[0])  # Positive half-cycle
            self.assertLess(lateral_velocity[3], lateral_velocity[2])     # Negative half-cycle
            calm = rollout(grouped, None)
            np.testing.assert_array_equal(calm, rollout(grouped, {**gust, "amplitude": [0, 0, 0]}))
            with self.assertRaisesRegex(ValueError, "gust period"):
                grouped.reset(options={"gust": {**gust, "period_s": 0}})

    def test_image_only_observation_keeps_ground_truth_in_recorder(self):
        recorded = RecordFlight(BasherEnv(vision=True, size=(64, 40), limit=8))
        space = recorded.observation_space["rgb"]
        with TransformObservation(recorded, itemgetter("rgb"), space) as env:
            first, info = env.reset(seed=42)
            last, _, terminated, truncated, _ = env.step([0.7] * 4)
            self.assertEqual(env.observation_space.shape, (40, 64, 3))
            for image in (first, last):
                self.assertTrue(env.observation_space.contains(image))
                self.assertEqual(image.dtype, np.uint8)
            self.assertTrue(truncated and not terminated)
            start, end = recorded.trace.rows
            self.assertEqual(start["tick"], info["ticks"])
            self.assertEqual(end["tick"], 8)
            self.assertGreater(end["z"], start["z"])
            self.assertAlmostEqual(end["fl"], 0.7)

    def test_recorder_preserves_vision_and_partial_final_step(self):
        with RecordFlight(BasherEnv(vision=True, repeat=8, limit=10)) as env:
            obs, info = env.reset(options={"wind": [1, 2, 3],
                                          "gust": {"amplitude": [0, 4, 0], "period_s": 0.4}})
            dt = info["dt"]
            action = [info["hover_fraction"]] * 4
            env.step(action)
            obs, _, terminated, truncated, _ = env.step(action)
            self.assertTrue(env.observation_space.contains(obs))
            self.assertTrue(truncated and not terminated)
            self.assertEqual([r["tick"] for r in env.trace.rows], [0, 8, 10])
            self.assertEqual(env.trace.rows[-1]["time_s"], dt * 10)
            for row, sample_tick in zip(env.trace.rows, (0, 7, 9), strict=True):
                expected = [1, 2 + 4 * np.sin(2 * np.pi * sample_tick * dt / 0.4), 3]
                np.testing.assert_allclose([row[k] for k in FlightTrace.wind_fields], expected, atol=1e-6)

    def test_pre_wind_csv_retains_its_recorded_channels(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.csv"
            path.write_text("time_s,tick,x,y,z,vx,vy,vz,qx,qy,qz,qw,wx,wy,wz,goal_x,goal_y,goal_z,fl,fr,rr,rl,reward,outcome\n"
                            "0,0,0,0,1,0,0,0,0,0,0,1,0,0,0,2,0,1,0.4,0.4,0.4,0.4,0,\n")
            trace = FlightTrace.load(path)
            self.assertEqual(trace.summary()["goal_error_m"], 2)
            self.assertNotIn("wind_x", trace.fields)
            trace.save(path)
            self.assertEqual(FlightTrace.load(path).rows, trace.rows)

    def test_reference_flight_and_trace_agree(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "flight.csv"
            result = fly(trace=path)
            self.assertEqual(result["outcome"], "goal")
            self.assertEqual(FlightTrace.load(path).summary(), result)
            self.assertAlmostEqual(result["goal_error_m"], 0.35, places=5)
            self.assertGreater(result["path_m"], 5)

    def test_wind_validation_precedes_jitter(self):
        base = [2, -1, 0.5]
        for jitter in (0, 0.5):
            with BasherEnv(wind_jitter=jitter) as env:
                _, first = env.reset(seed=19, options={"wind": base})
                for invalid in (2, [2], [[2, 1, 0]], [True, 0, 1], [0, 0, np.nan]):
                    with self.subTest(jitter=jitter, wind=invalid), self.assertRaisesRegex(ValueError, "wind"):
                        env.reset(options={"wind": invalid})
                _, second = env.reset(options={"wind": base})
                rng = np.random.default_rng(19)
                for sample in (first, second):
                    expected = base + rng.uniform(-jitter, jitter, 3)
                    np.testing.assert_allclose(sample["wind"], expected)

    def test_rejected_scene_keeps_active_flight_and_next_wind(self):
        with BasherEnv(wind_jitter=0.5) as env, BasherEnv(wind_jitter=0.5) as control:
            for rejected_seed in (None, 71):
                with self.subTest(seed=rejected_seed):
                    _, info = env.reset(seed=19)
                    control.reset(seed=19)
                    hover = [info["hover_fraction"]] * 4
                    env.step(hover)
                    control.step(hover)
                    with self.assertRaisesRegex(ValueError, "spawn"):
                        env.reset(seed=rejected_seed, options={"spawn": [3.1, -2, 1], "goal": [9, 0, 1]})
                    state, *step_info = env.step(hover)
                    expected, *expected_info = control.step(hover)
                    np.testing.assert_array_equal(state, expected)
                    self.assertEqual(step_info, expected_info)
                    self.assertEqual(env.np_random_seed, control.np_random_seed)
                    _, retry = env.reset()
                    _, uninterrupted = control.reset()
                    self.assertEqual(retry["wind"], uninterrupted["wind"])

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
