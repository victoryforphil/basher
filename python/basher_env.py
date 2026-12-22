"""Gymnasium adapter for one local headless Basher process per environment."""
import json
from pathlib import Path
from basher_client import BasherClient

import gymnasium as gym
import numpy as np
from gymnasium import spaces

ROOT = Path(__file__).resolve().parents[1]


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
        super().reset(seed=seed)
        scene = {**self.scene, **(options or {})}
        if self.wind_jitter:
            offset = self.np_random.uniform(-self.wind_jitter, self.wind_jitter, 3)
            scene["wind"] = (np.asarray(scene.get("wind", [0, 0, 0])) + offset).tolist()
        reply = self.client.request("reset", scene=scene, limit=self.limit)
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
