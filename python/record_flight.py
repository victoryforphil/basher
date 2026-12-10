"""Record a Basher Gym episode without changing its actions or observations."""
import gymnasium as gym

from flight_trace import FlightTrace


class RecordFlight(gym.Wrapper):
    """Read or save `trace` before resetting for the next episode."""

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self.dt = info["dt"]
        self.trace = FlightTrace()
        self.record(obs, info, [info["hover_fraction"]] * 4, 0.0)
        return obs, info

    def step(self, action):
        obs, reward, terminated, truncated, info = self.env.step(action)
        self.record(obs, info, action, reward)
        return obs, reward, terminated, truncated, info

    def record(self, obs, info, action, reward):
        state = obs["state"] if isinstance(obs, dict) else obs
        self.trace.append(self.dt, info, state, action, reward)
