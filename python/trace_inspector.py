"""Inspect a flight trace, or compare several runs with --summary."""
import argparse
import json
from pathlib import Path

from flight_trace import FlightTrace


class TraceInspector:
    def __init__(self, window, trace):
        import tkinter as tk
        from tkinter import ttk

        self.trace = trace
        window.title("Basher · Trace inspector")
        summary = trace.summary()
        ttk.Label(window, padding=10, text=(
            f"{summary['outcome'].upper()}    {summary['seconds']:.2f} s    "
            f"path {summary['path_m']:.2f} m    goal error {summary['goal_error_m']:.2f} m    "
            f"return {summary['return']:.2f}")).pack()
        self.field = tk.StringVar(value="z")
        self.channels = {key: (key,) for key in trace.fields[2:-1]}
        for axis in "xyz":
            goal = f"goal_{axis}"
            self.channels[f"{axis} + {goal} (m)"] = (axis, goal)
            wind, velocity = f"wind_{axis}", f"v{axis}"
            if wind in trace.fields:
                self.channels[f"{wind} + {velocity} (m/s)"] = (wind, velocity)
        box = ttk.Combobox(window, textvariable=self.field, state="readonly",
                           values=tuple(self.channels))
        box.pack()
        box.bind("<<ComboboxSelected>>", lambda _: self.plot())
        self.canvas = tk.Canvas(window, width=600, height=170, bg="#18212b")
        self.canvas.pack(padx=10, pady=8)
        self.value = ttk.Label(window, padding=6)
        self.value.pack()
        self.index = tk.Scale(window, from_=0, to=len(trace.rows)-1, orient="horizontal",
                              length=600, command=lambda _: self.cursor())
        self.index.pack()
        self.plot()

    def x(self, row):
        return 10 + 580 * row["time_s"] / max(1e-9, self.trace.rows[-1]["time_s"])

    def plot(self):
        self.canvas.delete("all")
        keys = self.channels[self.field.get()]
        rows = self.trace.rows
        low = min(row[key] for row in rows for key in keys)
        high = max(row[key] for row in rows for key in keys)
        for index, (key, color) in enumerate(zip(keys, ("#73d9b3", "#8ab9ff"))):
            points = []
            for row in rows:
                y = 85 if high == low else 145 - 120 * (row[key]-low)/(high-low)
                points.extend((self.x(row), y))
            if len(rows) == 1:
                x, y = points
                # Leave a rim of the first channel visible when two samples coincide.
                radius = 5 if index == 0 else 3
                self.canvas.create_oval(x-radius, y-radius, x+radius, y+radius,
                                        fill=color, outline="", tags="sample")
            else:
                dash = (5, 3) if index == 1 and key.startswith("goal_") else ()
                self.canvas.create_line(*points, fill=color, width=2, dash=dash)
            self.canvas.create_text(8 + 85 * index, 8, anchor="nw", text=key, fill=color)
        self.canvas.create_text(592, 8, anchor="ne", text=f"{low:.3f} … {high:.3f}", fill="white")
        self.cursor()

    def cursor(self):
        row = self.trace.rows[self.index.get()]
        x = self.x(row)
        self.canvas.delete("cursor")
        self.canvas.create_line(x, 20, x, 155, fill="#eabe62", tags="cursor")
        self.canvas.tag_raise("sample")
        keys = self.channels[self.field.get()]
        readings = "     ".join(f"{key} = {row[key]:.4f}" for key in keys)
        self.value.configure(text=f"t = {row['time_s']:.3f} s     {readings}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=Path, nargs="+")
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    if args.summary:
        for path in args.traces:
            print(json.dumps({"file": str(path), **FlightTrace.load(path).summary()}))
        return

    import tkinter as tk

    root = tk.Tk()
    for index, path in enumerate(args.traces):
        window = tk.Toplevel(root) if index else root
        TraceInspector(window, FlightTrace.load(path))
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from None
