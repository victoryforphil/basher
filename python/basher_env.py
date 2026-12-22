"""Gymnasium adapter for one local headless Basher process per environment."""
import json
from numbers import Real
from pathlib import Path
from basher_client import BasherClient

import gymnasium as gym
import numpy as np
from gymnasium import spaces

ROOT = Path(__file__).resolve().parents[1]


def _wind_vector(value):
    # Preserve component types until validation: NumPy otherwise promotes mixed booleans and numbers.
    components = np.asarray(value, dtype=object)
    if components.shape != (3,) or not all(isinstance(v, Real) and not isinstance(v, bool) for v in components):
        raise ValueError("wind must be an XYZ vector of three numbers")
    wind = components.astype(np.float64)
    if not np.isfinite(wind).all():
        raise ValueError("wind components must be finite")
    return wind


class BasherEnv(gym.Env):
    metadata = {"render_modes": ["rgb_array"]}

    def __init__(self, scene=ROOT / "scenes/course.json", *, binary=None,
                 vision=False, size=(160, 96), repeat=8, limit=7200, render_mode=None,
                 wind_jitter=0.0):
        super().__init__()
        if render_mode not in (None, "rgb_array"):
            raise ValueError("supported render mode: rgb_array")
        self.render_mode = render_mode
        self.scene = json.loads(Path(scene).read_text())
        if not isinstance(self.scene, dict):
            raise ValueError("course JSON must contain an object")
        self.width, self.height = size
        if not all(type(n) is int for n in size) or not (1 <= self.width <= 1920 and 1 <= self.height <= 1080):
            raise ValueError("frame size must be integers within 1x1 to 1920x1080")
        for name, n in (("repeat", repeat), ("limit", limit)):
            if type(n) is not int or not 1 <= n <= 2**32 - 1:
                raise ValueError(f"{name} must be a positive uint32")
        self.metadata = {**type(self).metadata, "render_fps": 240 / repeat}
        if not np.isfinite(wind_jitter) or wind_jitter < 0:
            raise ValueError("wind_jitter must be finite and nonnegative")
        self.wind_jitter = wind_jitter
        self.repeat = repeat
        self.limit = limit
        self.vision = vision
        self.action_space = spaces.Box(0, 1, (4,), np.float32)
        state = spaces.Box(-np.inf, np.inf, (16,), np.float32)
        if vision:
            image = spaces.Box(0, 255, (self.height, self.width, 3), np.uint8)
            self.observation_space = spaces.Dict({"state": state, "rgb": image})
        else:
            self.observation_space = state
        self.client = BasherClient(binary or ROOT / "target/release/basher")

    def _observe(self, s):
        vector = np.array(s["position"] + s["velocity"] + s["attitude"] +
                          s["body_rates"] + self.goal, dtype=np.float32)
        return {"state": vector, "rgb": self.render()} if self.vision else vector

    def reset(self, *, seed=None, options=None):
        scene = {**self.scene, **(options or {})}
        wind = _wind_vector(scene.get("wind", [0, 0, 0]))
        # Gym may replace the generator on reseed or advance the existing one for jitter.
        previous_rng, previous_seed = self._np_random, self._np_random_seed
        previous_state = None
        if self.wind_jitter and seed is None and previous_rng is not None:
            previous_state = previous_rng.bit_generator.state
        try:
            super().reset(seed=seed)
            if self.wind_jitter:
                wind += self.np_random.uniform(-self.wind_jitter, self.wind_jitter, 3)
            scene["wind"] = wind.tolist()
            reply = self.client.request("reset", scene=scene, limit=self.limit)
        except Exception:
            self._np_random, self._np_random_seed = previous_rng, previous_seed
            if previous_state is not None:
                previous_rng.bit_generator.state = previous_state
            raise
        self.goal = list(scene["goal"])
        return self._observe(reply["state"]), {"ticks": 0, "dt": reply["dt"],
                "hover_fraction": reply["hover_fraction"], "wind": reply["wind"]}

    def step(self, action):
        reply = self.client.request("step", action=np.asarray(action).tolist(), repeat=self.repeat)
        state = reply["state"]
        outcome = reply["outcome"]
        return (self._observe(state), reply["reward"], outcome in ("collision", "goal"),
                 outcome == "timeout", {"ticks": reply["ticks"], "outcome": outcome, "wind": reply["wind"]})

    def render(self):
        data = self.client.frame(self.width, self.height)
        return np.frombuffer(data, np.uint8).reshape(self.height, self.width, 3)

    def close(self):
        self.client.close()
