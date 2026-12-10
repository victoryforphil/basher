"""Edit optional model overrides without dropping other scene properties."""
from copy import deepcopy
import json
import tkinter as tk
from tkinter import messagebox, ttk


class SceneSettings:
    fields = (
        ("wind", "", "Wind XYZ (m/s)"),
        ("airframe", "mass_kg", "Mass (kg)"),
        ("airframe", "motor_thrust_n", "Peak thrust per rotor (N)"),
        ("airframe", "rotor_lag_s", "Rotor time constant (s)"),
        ("airframe", "inertia", "Principal inertia XYZ (kg·m²)"),
        ("airframe", "drag", "Quadratic drag XYZ (kg/m)"),
        ("camera", "horizontal_fov_deg", "Horizontal FOV (°)"),
        ("camera", "tilt_deg", "Camera tilt up (°)"),
    )

    def __init__(self, parent, scene, apply):
        self.scene = scene
        self.apply = apply
        self.window = tk.Toplevel(parent)
        self.window.title("Airframe and environment")
        self.entries = []
        for row, (group, key, label) in enumerate(self.fields):
            ttk.Label(self.window, text=label, padding=5).grid(row=row, column=0, sticky="w")
            value = scene.get(group, {}).get(key) if key else scene.get(group)
            entry = ttk.Entry(self.window)
            if value is not None:
                entry.insert(0, json.dumps(value))
            entry.grid(row=row, column=1)
            self.entries.append(entry)
        ttk.Label(self.window, text="Blank = simulator default. Vectors use [x, y, z].").grid(row=row+1, columnspan=2)
        ttk.Button(self.window, text="Apply", command=self.commit).grid(row=row+2, columnspan=2)
        self.window.grab_set()

    def commit(self):
        scene = deepcopy(self.scene)
        try:
            for (group, key, _), entry in zip(self.fields, self.entries):
                obj = scene.setdefault(group, {}) if key else scene
                name = key or group
                if entry.get().strip():
                    obj[name] = json.loads(entry.get())
                else:
                    obj.pop(name, None)
            self.apply(scene)
        except (ValueError, OSError) as error:
            messagebox.showerror("Invalid settings", str(error), parent=self.window)
            return
        self.window.destroy()
