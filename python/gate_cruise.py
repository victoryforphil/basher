"""Ground-truth reference policy for the straight course."""
import numpy as np


class GateCruise:
    def __init__(self, hover, dt):
        self.hover = hover

    def __call__(self, state):
        target_pitch = np.clip(0.28 * (1.5 - state[3]), -0.22, 0.22)
        qx, qy, qz, qw = state[6:10]
        pitch = np.arcsin(np.clip(2 * (qw * qy - qz * qx), -1, 1))
        pitch_mix = 0.22 * (target_pitch - pitch) - 0.05 * state[11]
        collective = self.hover / max(0.3, np.cos(pitch)) + 0.15 * (1.5 - state[2]) - 0.14 * state[5]
        return np.clip([collective - pitch_mix] * 2 + [collective + pitch_mix] * 2, 0, 1)
