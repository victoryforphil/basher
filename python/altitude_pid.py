import numpy as np


class AltitudePID:
    def __init__(self, hover, dt):
        self.hover = hover
        self.dt = dt
        self.integral = 0.0

    def __call__(self, state):
        error = 2.0 - state[2]
        self.integral = np.clip(self.integral + error * self.dt, -1, 1)
        collective = self.hover + 0.14 * error + 0.025 * self.integral - 0.13 * state[5]
        return np.full(4, np.clip(collective, 0, 1))
