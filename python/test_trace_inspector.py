import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class HeadlessSummaryTest(unittest.TestCase):
    def test_trace_clock_advances_even_when_the_final_step_is_short(self):
        from basher_env import BasherEnv
        from flight_trace import FlightTrace
        from record_flight import RecordFlight

        with TemporaryDirectory() as tmp, RecordFlight(BasherEnv(repeat=8, limit=10)) as env:
            _, info = env.reset()
            for _ in range(2):
                env.step([info["hover_fraction"]] * 4)
            path = Path(tmp) / "clock.csv"
            env.trace.save(path)
            rows = FlightTrace.load(path).rows
            self.assertEqual([row["tick"] for row in rows], [0, 8, 10])
            for field in ("tick", "time_s"):
                for value in (rows[1][field], rows[0][field]):
                    with self.subTest(field=field, value=value):
                        env.trace.rows[-1] = {**rows[-1], field: value}
                        env.trace.save(path)
                        with self.assertRaisesRegex(ValueError, rf"clock\.csv:4: {field}:"):
                            FlightTrace.load(path)

    def test_summary_reports_damaged_field_and_source_line(self):
        from flight_trace import FlightTrace

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "damaged.csv"
            header = FlightTrace.fields
            valid = ["0"] * (len(header) - 1) + [""]
            invalid = valid.copy()
            invalid[header.index("vz")] = "unknown"
            for row, diagnostic in ((invalid, "vz: expected a number"),
                                    (valid[:-1], "missing field outcome")):
                with self.subTest(diagnostic=diagnostic):
                    path.write_text("\n".join(",".join(fields) for fields in (header, valid, row)) + "\n")
                    command = [sys.executable, str(Path(__file__).with_name("trace_inspector.py")),
                               "--summary", str(path)]
                    result = subprocess.run(command, capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(f"{path}:3: {diagnostic}", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)

    def test_summary_reads_multiple_traces_without_tk(self):
        from gate_flight import fly

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            # Make Tk unavailable even on developer machines with desktop support.
            (folder / "tkinter.py").write_text("raise ImportError('Tk not installed')\n")
            first, second = folder / "a.csv", folder / "b.csv"
            summary = fly(trace=first)
            second.write_bytes(first.read_bytes())
            command = [sys.executable, str(Path(__file__).with_name("trace_inspector.py")),
                       "--summary", str(first), str(second)]
            result = subprocess.run(command, check=True, capture_output=True, text=True,
                                    env={**os.environ, "DISPLAY": "", "PYTHONPATH": tmp})
            rows = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual(rows, [{"file": str(path), **summary} for path in (first, second)])


@unittest.skipUnless(os.environ.get("DISPLAY"), "requires a desktop or Xvfb")
class TraceInspectorTest(unittest.TestCase):
    def test_scrub_gate_approach_against_goal_in_legacy_csv(self):
        import tkinter as tk
        from tkinter import ttk
        from flight_trace import FlightTrace
        from gate_flight import fly
        from trace_inspector import TraceInspector

        with TemporaryDirectory() as tmp:
            current = Path(tmp) / "gate.csv"
            legacy = Path(tmp) / "legacy.csv"
            fly(trace=current)
            with legacy.open("w", newline="") as file:
                writer = csv.DictWriter(file, FlightTrace.legacy_fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(FlightTrace.load(current).rows)
            trace = FlightTrace.load(legacy)

        root = tk.Tk()
        self.addCleanup(root.destroy)
        view = TraceInspector(root, trace)
        root.update()
        box = next(child for child in root.winfo_children() if isinstance(child, ttk.Combobox))
        for axis in "xyz":
            self.assertIn(f"{axis} + goal_{axis} (m)", box["values"])
        box.set("x + goal_x (m)")
        box.event_generate("<<ComboboxSelected>>")
        view.index.set(len(trace.rows) - 1)
        root.update()
        last = trace.rows[-1]
        self.assertIn(f"x = {last['x']:.4f}     goal_x = {last['goal_x']:.4f}", view.value["text"])
        position, goal = [view.canvas.coords(item) for item in view.canvas.find_all()
                          if view.canvas.type(item) == "line" and "cursor" not in view.canvas.gettags(item)]
        self.assertEqual(position[::2], goal[::2])
        # The same fraction of the approach is covered in plot pixels and world metres.
        self.assertAlmostEqual((position[-1] - position[1]) / (goal[-1] - position[1]),
                               (last["x"] - trace.rows[0]["x"]) / (last["goal_x"] - trace.rows[0]["x"]))

    def test_overlay_uses_shared_scale_and_scrubs_the_saved_gust_trace(self):
        import tkinter as tk
        from tkinter import ttk
        from basher_env import BasherEnv
        from flight_trace import FlightTrace
        from record_flight import RecordFlight
        from trace_inspector import TraceInspector

        with TemporaryDirectory() as tmp, RecordFlight(BasherEnv(repeat=8, limit=10)) as env:
            _, info = env.reset(options={"gust": {"amplitude": [0, 4, 0], "period_s": 0.4}})
            for _ in range(2):
                env.step([info["hover_fraction"]] * 4)
            path = Path(tmp) / "gust.csv"
            env.trace.save(path)
            trace = FlightTrace.load(path)

        root = tk.Tk()
        self.addCleanup(root.destroy)
        view = TraceInspector(root, trace)
        root.update()
        box = next(child for child in root.winfo_children() if isinstance(child, ttk.Combobox))
        box.current(box["values"].index("wind_y + vy (m/s)"))
        box.event_generate("<<ComboboxSelected>>")
        view.index.set(1)
        root.update()
        row = trace.rows[1]
        for key in ("wind_y", "vy"):
            self.assertIn(f"{key} = {row[key]:.4f}", view.value.cget("text"))
        lines = [view.canvas.coords(item) for item in view.canvas.find_all()
                 if view.canvas.type(item) == "line" and "cursor" not in view.canvas.gettags(item)]
        wind, velocity = lines
        self.assertEqual(wind[::2], velocity[::2])
        self.assertAlmostEqual((wind[2] - wind[0]) / (wind[4] - wind[0]), 8 / 10)
        # Both start at zero; equal units must map to equal pixel distances.
        self.assertEqual(wind[1], velocity[1])
        self.assertAlmostEqual((velocity[1] - velocity[3]) / (wind[1] - wind[3]),
                               row["vy"] / row["wind_y"])
