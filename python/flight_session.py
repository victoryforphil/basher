from altitude_pid import AltitudePID
from basher_env import BasherEnv, ROOT
from record_flight import RecordFlight
from gate_cruise import GateCruise

POLICIES = {"Gate cruise": GateCruise, "Altitude PID": AltitudePID}


class FlightSession:
    def __init__(self, scene=ROOT / "scenes/course.json", policy="Gate cruise"):
        self.env = RecordFlight(BasherEnv(scene=scene, size=(320, 180), limit=2400))
        try:
            self.reset(policy)
        except Exception:
            self.env.close()
            raise

    def reset(self, policy):
        self.state, self.info = self.env.reset()
        self.dt = self.info["dt"]
        hover = self.info["hover_fraction"]
        self.policy = POLICIES[policy](hover, self.dt * self.env.unwrapped.repeat)
        self.policy_name = policy
        self.outcome = None

    @property
    def trace(self):
        return self.env.trace

    def step(self):
        if self.outcome:
            return
        action = self.policy(self.state)
        self.state, _, _, _, self.info = self.env.step(action)
        self.outcome = self.info["outcome"]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.env.close()
