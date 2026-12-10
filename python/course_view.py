from dataclasses import dataclass
import math


@dataclass(frozen=True)
class CourseView:
    width: int
    height: int
    center_x: float
    center_y: float
    pixels_per_m: float

    @classmethod
    def fit(cls, scene, width, height):
        points = [scene["spawn"], scene["goal"]]
        for obstacle in scene.get("obstacles", []):
            points.extend((obstacle["min"], obstacle["max"]))
        xs, ys, _ = zip(*points)
        # Keep at least 40 px for the marker labels and some space to draw.
        span_x = max(1, max(xs) - min(xs))
        span_y = max(1, max(ys) - min(ys))
        scale = min(30, (width - 80) / span_x, (height - 80) / span_y)
        return cls(width, height, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, scale)

    def pixel(self, x, y):
        return (self.width / 2 + (x - self.center_x) * self.pixels_per_m,
                self.height / 2 - (y - self.center_y) * self.pixels_per_m)

    def world(self, px, py):
        return (self.center_x + (px - self.width / 2) / self.pixels_per_m,
                self.center_y - (py - self.height / 2) / self.pixels_per_m)

    @property
    def grid_m(self):
        return 2 ** max(0, math.ceil(math.log2(20 / self.pixels_per_m)))
