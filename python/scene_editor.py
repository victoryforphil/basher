"""Edit a Basher JSON course in plan view. X points right, Y points up."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from basher_client import BasherClient
from scene_settings import SceneSettings


class SceneEditor:
    def __init__(self, root, path):
        self.scene = json.loads(path.read_text())
        self.path = path
        self.history = []
        self.mode = tk.StringVar(value="wall")
        self.height = tk.DoubleVar(value=2)
        self.start = None
        root.title("Basher · Course editor")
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
        self.canvas = tk.Canvas(root, width=720, height=480, bg="#f7f8f7", highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        ttk.Label(root, text="Plan view  ·  1 m grid  ·  Drag a wall or click to place / erase",
                  padding=8).pack(anchor="w")
        self.draw()

    def press(self, event):
        self.start = self.world(event)

    @staticmethod
    def world(event):
        return round((event.x - 240) / 30, 1), round((240 - event.y) / 30, 1)

    def release(self, event):
        previous = deepcopy(self.scene)
        x, y = self.world(event)
        mode = self.mode.get()
        boxes = self.scene.setdefault("obstacles", [])
        if mode == "erase":
            for box in reversed(boxes):
                low, high = box["min"], box["max"]
                if low[0] <= x <= high[0] and low[1] <= y <= high[1]:
                    boxes.remove(box)
                    break
        else:
            try:
                height = self.height.get()
                if not 0.25 <= height <= 50:
                    raise ValueError()
            except (ValueError, tk.TclError):
                messagebox.showerror("Height", "Enter a height between 0.25 and 50 m.")
                return
            if mode == "wall":
                x0, y0 = self.start
                if x != x0 and y != y0:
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
        c = self.canvas
        c.delete("all")
        for x in range(0, 721, 30):
            c.create_line(x, 0, x, 480, fill="#dde0df")
        for y in range(0, 481, 30):
            c.create_line(0, y, 720, y, fill="#dde0df")
        for box in self.scene.get("obstacles", []):
            x, y, _ = box["min"]
            xx, yy, _ = box["max"]
            c.create_rectangle(240+30*x, 240-30*y, 240+30*xx, 240-30*yy, fill="#a37962")
        for name, color in (("spawn", "#35688f"), ("goal", "#288264")):
            x, y, z = self.scene[name]
            px, py = 240+30*x, 240-30*y
            c.create_oval(px-5, py-5, px+5, py+5, fill=color)
            c.create_text(px, py-12, text=f"{name} · {z:g} m", fill=color)

    def save(self):
        try:
            self.validate(self.scene)
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot save course", str(error))
            return
        filename = filedialog.asksaveasfilename(initialdir=self.path.parent, initialfile=self.path.name,
                                                defaultextension=".json")
        if filename:
            self.path = Path(filename)
            self.path.write_text(json.dumps(self.scene, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, nargs="?",
                        default=Path(__file__).resolve().parents[1] / "scenes/course.json")
    root = tk.Tk()
    SceneEditor(root, parser.parse_args().scene)
    root.mainloop()
