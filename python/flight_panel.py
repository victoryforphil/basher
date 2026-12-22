from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from flight_session import FlightSession, POLICIES
from flight_trace import FlightTrace
from trace_inspector import TraceInspector


class FlightPanel(ttk.LabelFrame):
    def __init__(self, parent, scene, policy, edit_course):
        super().__init__(parent, text=policy, padding=8)
        self.path = Path(scene)
        self.flight = FlightSession(scene, policy)
        self.policy = tk.StringVar(value=policy)
        self.view = ttk.Label(self)
        self.view.pack()
        self.telemetry = ttk.Label(self, font="TkFixedFont")
        self.telemetry.pack(anchor="w", pady=8)
        select = ttk.Combobox(self, textvariable=self.policy, values=list(POLICIES), state="readonly")
        select.pack(fill="x")
        select.bind("<<ComboboxSelected>>", lambda _: self.reset())
        tools = ttk.Frame(self)
        tools.pack(pady=6)
        for name, fn in (("Course…", self.load), ("Edit course", lambda: edit_course(self.path)),
                         ("Inspect", self.inspect), ("Export CSV", self.save)):
            ttk.Button(tools, text=name, command=fn).pack(side="left")
        self.refresh()

    def reset(self, path=None):
        # Build first so an invalid edit doesn't discard the live run.
        try:
            next_run = FlightSession(path or self.path, self.policy.get())
        except (OSError, ValueError, RuntimeError) as error:
            self.policy.set(self.flight.policy_name)
            messagebox.showerror("Cannot load course", str(error), parent=self)
            return
        self.flight.env.close()
        self.flight = next_run
        self.path = Path(path or self.path)
        self.configure(text=f"{self.policy.get()} · {self.path.name}")
        self.refresh()

    def refresh(self):
        image = self.flight.env.render()
        height, width, _ = image.shape
        self.photo = tk.PhotoImage(data=f"P6\n{width} {height}\n255\n".encode() + image.tobytes(), format="PPM")
        self.view.configure(image=self.photo)
        r = self.flight.trace.rows[-1]
        self.telemetry.configure(text=(
            f"{r['time_s']:5.2f} s   {self.flight.outcome or 'active'}\n"
            f"XYZ m    {r['x']:6.2f} {r['y']:6.2f} {r['z']:6.2f}\n"
            f"FL FR RR RL  {r['fl']:.2f} {r['fr']:.2f} {r['rr']:.2f} {r['rl']:.2f}"))

    def load(self):
        path = filedialog.askopenfilename(filetypes=[("Course JSON", "*.json")])
        if path:
            self.reset(path)

    def inspect(self):
        snapshot = FlightTrace()
        snapshot.rows = self.flight.trace.rows.copy()
        TraceInspector(tk.Toplevel(self), snapshot)

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=self.policy.get()+".csv")
        if not path:
            return
        try:
            self.flight.trace.save(path)
        except (OSError, ValueError, RuntimeError) as error:
            messagebox.showerror("Cannot export trace", f"{path}\n{error}", parent=self)
