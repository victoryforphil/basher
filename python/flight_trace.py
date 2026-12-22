"""One row per observation. Actions and rewards describe the preceding step."""
import csv
from pathlib import Path

import numpy as np
from atomic_save import staged_path


class FlightTrace:
    legacy_fields = ("time_s", "tick", "x", "y", "z", "vx", "vy", "vz", "qx", "qy", "qz", "qw",
                     "wx", "wy", "wz", "goal_x", "goal_y", "goal_z", "fl", "fr", "rr", "rl",
                     "reward", "outcome")
    wind_fields = ("wind_x", "wind_y", "wind_z")
    fields = (*legacy_fields[:-1], *wind_fields, "outcome")

    def __init__(self):
        self.rows = []

    def append(self, dt, info, state, motors, reward):
        values = (dt * info["ticks"], info["ticks"], *map(float, state), *map(float, motors),
                  reward, info.get("outcome") or "")
        row = dict(zip(self.legacy_fields, values, strict=True))
        if self.fields != self.legacy_fields:
            row.update(zip(self.wind_fields, info["wind"], strict=True))
        self.rows.append(row)

    def save(self, path):
        with staged_path(path) as draft, draft.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=self.fields)
            writer.writeheader()
            writer.writerows(self.rows)

    @classmethod
    def load(cls, path):
        trace = cls()
        with Path(path).open(newline="") as file:
            reader = csv.DictReader(file)
            header = tuple(reader.fieldnames or ())
            if header not in (cls.fields, cls.legacy_fields):
                raise ValueError("expected a Basher flight CSV")
            trace.fields = header
            for row in reader:
                trace.rows.append({k: (v if k == "outcome" else float(v)) for k, v in row.items()})
        if not trace.rows:
            raise ValueError("trace contains no samples")
        return trace

    def summary(self):
        last = self.rows[-1]
        positions = np.array([[row[k] for k in ("x", "y", "z")] for row in self.rows])
        path = np.linalg.norm(np.diff(positions, axis=0), axis=1).sum()
        goal = [last[k] for k in ("goal_x", "goal_y", "goal_z")]
        return {"outcome": last["outcome"] or "in progress", "seconds": last["time_s"],
                "samples": len(self.rows), "path_m": float(path),
                "goal_error_m": float(np.linalg.norm(positions[-1] - goal)),
                "return": sum(row["reward"] for row in self.rows)}
