"""Edit a Basher JSON course in plan view. X points right, Y points up."""
import argparse
from copy import deepcopy
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from basher_client import BasherClient
from course_view import CourseView
from scene_settings import SceneSettings


def write_course(path, scene):
    target = path.resolve()
    if target.exists() and (not target.is_file() or not os.access(target, os.W_OK)):
        raise PermissionError(f"Not a writable file: {target}")
    # Stage on the same filesystem so replacement is a single rename.
    with TemporaryDirectory(dir=target.parent, prefix=".basher-save-") as folder:
        draft = Path(folder) / "course.json"
        draft.write_text(json.dumps(scene, indent=2) + "\n", encoding="utf-8")
        if target.exists():
            draft.chmod(target.stat().st_mode & 0o777)
        draft.replace(target)


class SceneEditor:
    def __init__(self, root, path):
        self.root = root
        self.scene = json.loads(path.read_text())
        self.saved_scene = deepcopy(self.scene)
        self.path = path
        self.history = []
        self.mode = tk.StringVar(value="wall")
        self.height = tk.DoubleVar(value=2)
        self.start = None
        root.protocol("WM_DELETE_WINDOW", self.close)
        toolbar = ttk.Frame(root, padding=8)
        toolbar.pack(fill="x")
        for mode in ("wall", "spawn", "goal", "erase"):
            ttk.Radiobutton(toolbar, text=mode.title(), value=mode, variable=self.mode).pack(side="left")
        ttk.Label(toolbar, text="Height (m)").pack(side="left", padx=8)
        ttk.Spinbox(toolbar, from_=0.25, to=50, increment=0.25,
                    textvariable=self.height, width=5).pack(side="left")
        ttk.Button(toolbar, text="Save as…", command=self.save).pack(side="right")
        ttk.Button(toolbar, text="Model…", command=lambda: SceneSettings(root, self.scene, self.apply)).pack(side="right")
        ttk.Button(toolbar, text="Undo", command=self.undo).pack(side="right")
        ttk.Button(toolbar, text="Fit course", command=self.fit).pack(side="right")
        self.canvas = tk.Canvas(root, width=720, height=480, bg="#f7f8f7", highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.preview_wall)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.caption = ttk.Label(root, padding=8)
        self.caption.pack(anchor="w")
        self.fit()

    def fit(self):
        self.view = CourseView.fit(self.scene, int(self.canvas["width"]), int(self.canvas["height"]))
        self.caption.configure(text=f"Plan view  ·  {self.view.grid_m} m grid  ·  Drag a wall or click to place / erase")
        self.draw()

    def press(self, event):
        self.start = self.snapped(event)

    def snapped(self, event):
        x, y = self.view.world(event.x, event.y)
        return round(x, 1), round(y, 1)

    def preview_wall(self, event):
        self.canvas.delete("wall_preview")
        if self.mode.get() != "wall" or self.start is None:
            return
        x, y = self.snapped(event)
        x0, y0 = self.start
        if x != x0 and y != y0:
            self.canvas.create_rectangle(*self.view.pixel(x0, y0), *self.view.pixel(x, y),
                                         outline="#825638", dash=(5, 3), width=2, tags="wall_preview")

    def release(self, event):
        self.canvas.delete("wall_preview")
        start, self.start = self.start, None
        if start is None:
            return
        previous = deepcopy(self.scene)
        mode = self.mode.get()
        if mode == "erase":
            x, y = self.view.world(event.x, event.y)
            boxes = self.scene.get("obstacles", [])
            for box in reversed(boxes):
                low, high = box["min"], box["max"]
                if low[0] <= x <= high[0] and low[1] <= y <= high[1]:
                    boxes.remove(box)
                    break
        else:
            x, y = self.snapped(event)
            try:
                height = self.height.get()
                if not 0.25 <= height <= 50:
                    raise ValueError()
            except (ValueError, tk.TclError):
                messagebox.showerror("Height", "Enter a height between 0.25 and 50 m.")
                return
            if mode == "wall":
                x0, y0 = start
                if x != x0 and y != y0:
                    boxes = self.scene.setdefault("obstacles", [])
                    boxes.append({"min": [min(x, x0), min(y, y0), 0],
                                  "max": [max(x, x0), max(y, y0), height]})
            else:
                self.scene[mode] = [x, y, height]
        if previous != self.scene:
            self.history.append(previous)
        self.draw()

    def undo(self):
        if self.history:
            self.scene = self.history.pop()
            self.draw()

    @staticmethod
    def validate(scene):
        binary = Path(__file__).resolve().parents[1] / "target/release/basher"
        client = BasherClient(binary)
        try:
            client.request("reset", scene=scene, limit=1)
        finally:
            client.close()

    def apply(self, scene):
        self.validate(scene)
        self.history.append(self.scene)
        self.scene = scene
        self.draw()

    def draw(self):
        self.update_title()
        c = self.canvas
        c.delete("all")
        view = self.view
        left, top = view.world(0, 0)
        right, bottom = view.world(view.width, view.height)
        grid = view.grid_m
        for i in range(math.ceil(left / grid), math.floor(right / grid) + 1):
            x, _ = view.pixel(i * grid, top)
            c.create_line(x, 0, x, view.height, fill="#dde0df")
        for i in range(math.ceil(bottom / grid), math.floor(top / grid) + 1):
            _, y = view.pixel(left, i * grid)
            c.create_line(0, y, view.width, y, fill="#dde0df")
        for box in self.scene.get("obstacles", []):
            x, y, _ = box["min"]
            xx, yy, _ = box["max"]
            c.create_rectangle(*view.pixel(x, y), *view.pixel(xx, yy), fill="#a37962")
        for name, color in (("spawn", "#35688f"), ("goal", "#288264")):
            x, y, z = self.scene[name]
            px, py = view.pixel(x, y)
            label_y = py - 12
            if name == "spawn":
                _, pitch, yaw = self.scene.get("spawn_rpy_deg", (0, 0, 0))
                horizontal = math.cos(math.radians(pitch))
                if abs(horizontal) > 1e-6:
                    # Project the body +X axis into plan view. Canvas +Y points down.
                    length = math.copysign(22, horizontal)
                    angle = math.radians(yaw)
                    dx, dy = length * math.cos(angle), -length * math.sin(angle)
                    c.create_line(px, py, px+dx, py+dy, arrow=tk.LAST, width=2,
                                  fill=color, tags="spawn_heading")
                    if dy < -5:
                        label_y = py + 12
            c.create_oval(px-5, py-5, px+5, py+5, fill=color)
            label = c.create_text(px, label_y, text=f"{name} · {z:g} m", fill=color)
            left, top, right, bottom = c.bbox(label)
            dx = max(0, -left) + min(0, view.width - right)
            dy = max(0, -top) + min(0, view.height - bottom)
            c.move(label, dx, dy)

    def update_title(self):
        marker = " *" if self.scene != self.saved_scene else ""
        self.root.title(f"Basher · Course editor · {self.path.name}{marker}")

    def confirm_close(self):
        if self.scene == self.saved_scene:
            return True
        choice = messagebox.askyesnocancel("Unsaved course", f"Save changes to {self.path.name} before closing?",
                                          parent=self.root)
        if choice is None:
            return False
        return not choice or self.save()

    def close(self):
        if self.confirm_close():
            self.root.destroy()

    def save(self):
        filename = filedialog.asksaveasfilename(initialdir=self.path.parent, initialfile=self.path.name,
                                                defaultextension=".json", parent=self.root)
        if not filename:
            return False
        path = Path(filename)
        try:
            self.validate(self.scene)
            write_course(path, self.scene)
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror("Cannot save course", f"{path}\n{error}", parent=self.canvas)
            return False
        self.path = path
        self.saved_scene = deepcopy(self.scene)
        self.update_title()
        return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, nargs="?",
                        default=Path(__file__).resolve().parents[1] / "scenes/course.json")
    root = tk.Tk()
    SceneEditor(root, parser.parse_args().scene)
    root.mainloop()
