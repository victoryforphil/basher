"""Watch two independent Basher episodes on the same simulation clock."""
import argparse
import json
import time
import tkinter as tk
from tkinter import messagebox, ttk

from basher_env import ROOT
from flight_panel import FlightPanel
from scene_editor import SceneEditor


class Studio:
    def __init__(self, root, scene):
        self.root = root
        self.running = False
        self.timer = None
        self.editors = []
        root.title("Basher · Flight studio")
        bar = ttk.Frame(root, padding=8)
        bar.pack(fill="x")
        self.play = ttk.Button(bar, text="Run", command=self.toggle)
        self.play.pack(side="left")
        ttk.Button(bar, text="Step", command=self.single).pack(side="left")
        ttk.Button(bar, text="Reset", command=self.reset).pack(side="left")
        self.speed = tk.StringVar(value="1")
        ttk.Label(bar, text=" Speed × ").pack(side="left")
        ttk.Combobox(bar, state="readonly", values=("0.25", "1", "2", "4"), width=5,
                     textvariable=self.speed).pack(side="left")
        runs = ttk.Frame(root)
        runs.pack()
        self.panels = []
        for policy in ("Gate cruise", "Altitude PID"):
            panel = FlightPanel(runs, scene, policy, self.edit)
            panel.pack(side="left", padx=4, pady=4)
            self.panels.append(panel)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def editor_for(self, path):
        target = path.resolve()
        return next((editor for editor in self.editors if editor.path.resolve() == target), None)

    def edit(self, path):
        self.pause()
        try:
            editor = self.editor_for(path)
            if editor is not None:
                editor.root.deiconify()
                editor.root.lift()
                editor.root.focus_set()
                return
            scene = json.loads(path.read_text())
            SceneEditor.validate(scene)
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror("Cannot open course", f"{path}\n{error}", parent=self.root)
            return
        window = tk.Toplevel(self.root)
        editor = SceneEditor(window, path, scene=scene, editor_for=self.editor_for)
        self.editors.append(editor)

        def forget(event):
            if event.widget is window:
                self.editors.remove(editor)
        window.bind("<Destroy>", forget)

    def pause(self):
        self.running = False
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.play.configure(text="Run")

    def toggle(self):
        if self.running:
            self.pause()
        else:
            self.running = True
            self.play.configure(text="Pause")
            self.advance()

    def step(self):
        for panel in self.panels:
            if not panel.flight.outcome:
                panel.flight.step()
                panel.refresh()

    def advance(self):
        self.timer = None
        start = time.monotonic()
        self.step()
        if all(p.flight.outcome for p in self.panels):
            self.pause()
            return
        interval = 1 / (self.panels[0].flight.env.metadata["render_fps"] * float(self.speed.get()))
        self.timer = self.root.after(max(1, round(1000*(interval - time.monotonic() + start))), self.advance)

    def single(self):
        self.pause()
        self.step()

    def reset(self):
        self.pause()
        for panel in self.panels:
            panel.reset()

    def close(self):
        self.pause()
        if not all(editor.confirm_close() for editor in list(self.editors)):
            return
        for panel in self.panels:
            panel.flight.env.close()
        self.root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", default=ROOT / "scenes/course.json")
    args = parser.parse_args()
    root = tk.Tk()
    Studio(root, args.scene)
    root.mainloop()
