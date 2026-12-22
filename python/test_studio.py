import os
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.environ.get("DISPLAY"), "requires a desktop or Xvfb")
class StudioTest(unittest.TestCase):
    def test_inspect_reset_plots_single_and_paired_samples(self):
        import tkinter as tk
        from tkinter import ttk
        from basher_env import ROOT
        from studio import Studio

        root = tk.Tk()
        ui = Studio(root, ROOT / "scenes/course.json")
        self.addCleanup(ui.close)
        ui.single()
        ui.reset()
        panel = ui.panels[0]
        panel.inspect()
        root.update()
        window = next(w for w in panel.winfo_children() if isinstance(w, tk.Toplevel))
        canvas = next(w for w in window.winfo_children() if isinstance(w, tk.Canvas))
        box = next(w for w in window.winfo_children() if isinstance(w, ttk.Combobox))
        for channel, expected_y in (("z", [85]), ("x + goal_x (m)", [145, 25]),
                                    ("y + goal_y (m)", [85, 85])):
            with self.subTest(channel=channel):
                box.set(channel)
                box.event_generate("<<ComboboxSelected>>")
                root.update()
                dots = [canvas.coords(i) for i in canvas.find_all() if canvas.type(i) == "oval"]
                self.assertEqual([(left+right)/2 for left, _, right, _ in dots], [10] * len(expected_y))
                self.assertEqual([(top+bottom)/2 for _, top, _, bottom in dots], expected_y)
                if expected_y == [85, 85]:
                    self.assertLess(dots[0][0], dots[1][0])

    def test_save_as_refuses_another_open_course_and_allows_retry(self):
        import tkinter as tk
        from basher_env import ROOT
        from studio import Studio

        with TemporaryDirectory() as folder:
            left_path = Path(folder) / "left.json"
            right_path = Path(folder) / "right.json"
            original = (ROOT / "scenes/course.json").read_bytes()
            left_path.write_bytes(original)
            right_path.write_bytes(original)
            alias = Path(folder) / "alias.json"
            alias.symlink_to(right_path)
            ui = Studio(tk.Tk(), left_path)
            self.addCleanup(ui.close)
            ui.edit(left_path)
            ui.edit(right_path)
            left, right = ui.editors
            for editor in (left, right):
                self.addCleanup(editor.root.destroy)
            left.apply({**left.scene, "wind": [1, 0, 0]})
            right.apply({**right.scene, "wind": [0, 2, 0]})

            retry = Path(folder) / "copy.json"
            with patch("scene_editor.filedialog.asksaveasfilename", side_effect=[str(alias), str(retry)]):
                with patch("scene_editor.messagebox.showerror") as error:
                    self.assertFalse(left.save())
                    self.assertIn("open in another editor", error.call_args.args[1])
                self.assertEqual(left.path, left_path)
                self.assertEqual(right_path.read_bytes(), original)
                self.assertEqual(right.scene["wind"], [0, 2, 0])
                self.assertTrue(left.save())
            self.assertEqual(left.path, retry)
            self.assertEqual(json.loads(retry.read_text())["wind"], [1, 0, 0])
            self.assertEqual(left_path.read_bytes(), original)

    def test_both_panels_reuse_the_open_course_and_its_undo_history(self):
        import tkinter as tk
        from tkinter import ttk
        from basher_env import ROOT
        from studio import Studio

        with TemporaryDirectory() as folder:
            path = Path(folder) / "course.json"
            path.write_bytes((ROOT / "scenes/course.json").read_bytes())
            alias = path.with_name("alias.json")
            alias.symlink_to(path)
            root = tk.Tk()
            ui = Studio(root, path)
            self.addCleanup(ui.close)
            left, right = ui.panels
            right.reset(alias)

            def edit(panel):
                tools = next(w for w in panel.winfo_children() if isinstance(w, ttk.Frame))
                next(w for w in tools.winfo_children() if w["text"] == "Edit course").invoke()

            edit(left)
            editor, = ui.editors
            editor.apply({**editor.scene, "wind": [0, 3, 0]})
            self.addCleanup(editor.undo)
            editor.root.withdraw()
            root.update()
            root.focus_force()
            edit(right)
            root.update()
            self.assertEqual(ui.editors, [editor])
            self.assertTrue(editor.root.winfo_viewable())
            self.assertIs(root.focus_get(), editor.root)
            self.assertEqual(editor.scene["wind"], [0, 3, 0])
            editor.undo()
            self.assertEqual(editor.scene, editor.saved_scene)

    def test_edit_unreadable_course_keeps_the_paused_flight(self):
        import tkinter as tk
        from tkinter import ttk
        from basher_env import ROOT
        from studio import Studio

        with TemporaryDirectory() as folder:
            path = Path(folder) / "course.json"
            original = (ROOT / "scenes/course.json").read_bytes()
            path.write_bytes(original)
            root = tk.Tk()
            ui = Studio(root, path)
            self.addCleanup(ui.close)
            panel = ui.panels[0]
            tools = next(child for child in panel.winfo_children() if isinstance(child, ttk.Frame))
            edit = next(child for child in tools.winfo_children() if child["text"] == "Edit course")
            flight = panel.flight
            path.unlink()
            for damaged in (None, "{", "{}"):
                with self.subTest(damaged=damaged), patch("studio.messagebox.showerror") as error:
                    if damaged is not None:
                        path.write_text(damaged)
                    ui.toggle()
                    ticks = flight.info["ticks"]
                    edit.invoke()
                    error.assert_called_once()
                    self.assertIn(str(path), error.call_args.args[1])
                    self.assertFalse(ui.running)
                    self.assertIsNone(ui.timer)
                    self.assertFalse(ui.editors)
                    self.assertFalse(any(isinstance(w, tk.Toplevel) for w in root.winfo_children()))
                    ui.single()
                    self.assertEqual(flight.info["ticks"], ticks + 8)
            path.write_bytes(original)
            edit.invoke()
            editor, = ui.editors
            self.assertEqual(editor.scene, json.loads(original))

    def test_failed_csv_export_preserves_previous_trace_and_live_run(self):
        import tkinter as tk
        from tkinter import ttk
        from basher_env import ROOT
        from flight_trace import FlightTrace
        from studio import Studio

        ui = Studio(tk.Tk(), ROOT / "scenes/course.json")
        self.addCleanup(ui.close)
        panel = ui.panels[0]
        tools = next(child for child in panel.winfo_children() if isinstance(child, ttk.Frame))
        export = next(child for child in tools.winfo_children() if child["text"] == "Export CSV")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "gate.csv"
            with patch("flight_panel.filedialog.asksaveasfilename", return_value=str(path)):
                export.invoke()
                previous = path.read_bytes()
                ui.single()
                # The CSV header is already on the draft when the row write fails.
                with patch("csv.DictWriter.writerows", side_effect=OSError("disk full")), \
                        patch("flight_panel.messagebox.showerror") as error:
                    export.invoke()
                    self.assertIn("disk full", error.call_args.args[1])
                self.assertEqual(path.read_bytes(), previous)
                self.assertEqual(list(Path(folder).iterdir()), [path])
                ui.single()
                export.invoke()
            self.assertEqual([r["tick"] for r in FlightTrace.load(path).rows], [0, 8, 16])

    def test_failed_policy_switch_restores_active_selection_and_can_retry(self):
        import tkinter as tk
        from tkinter import ttk
        from basher_env import ROOT
        from studio import Studio

        with TemporaryDirectory() as folder:
            path = Path(folder) / "course.json"
            original = (ROOT / "scenes/course.json").read_bytes()
            path.write_bytes(original)
            ui = Studio(tk.Tk(), path)
            self.addCleanup(ui.close)
            panel = ui.panels[0]
            active = panel.flight
            select = next(child for child in panel.winfo_children() if isinstance(child, ttk.Combobox))
            ui.single()
            for invalid in ("{}", "[]"):
                with self.subTest(invalid=invalid), patch("flight_panel.messagebox.showerror") as error:
                    path.write_text(invalid)
                    select.set("Altitude PID")
                    select.event_generate("<<ComboboxSelected>>")
                    error.assert_called_once()
                    self.assertIs(panel.flight, active)
                    self.assertEqual(select.get(), "Gate cruise")
            ui.single()
            self.assertEqual(active.info["ticks"], 16)

            path.write_bytes(original)
            select.set("Altitude PID")
            select.event_generate("<<ComboboxSelected>>")
            self.assertEqual(select.get(), "Altitude PID")
            self.assertIsNot(panel.flight, active)
            self.assertEqual(panel.flight.info["ticks"], 0)

    def test_two_runs_advance_inspect_and_reset(self):
        import tkinter as tk
        from basher_env import ROOT
        from studio import Studio

        root = tk.Tk()
        ui = Studio(root, ROOT / "scenes/course.json")
        self.addCleanup(ui.close)
        ui.toggle()
        ui.single()
        root.update()
        self.assertIsNone(ui.timer)
        for panel in ui.panels:
            self.assertEqual(panel.flight.info["ticks"], 16)
            self.assertEqual(panel.photo.width(), 320)
        ui.panels[0].inspect()
        root.update()
        self.assertTrue(any(isinstance(child, tk.Toplevel) for child in ui.panels[0].winfo_children()))
        ui.reset()
        self.assertEqual([p.flight.info["ticks"] for p in ui.panels], [0, 0])
        ui.edit(ui.panels[0].path)
        editor, = ui.editors
        editor.apply({**editor.scene, "wind": [2, 0, 0]})
        with patch("scene_editor.messagebox.askyesnocancel", return_value=None):
            ui.close()
        self.assertTrue(editor.root.winfo_exists())
        ui.single()
        self.assertEqual(ui.panels[0].flight.info["ticks"], 8)
        with patch("scene_editor.messagebox.askyesnocancel", return_value=False):
            editor.close()
        self.assertFalse(ui.editors)

    def test_edit_right_course_keeps_left_flight_running_from_its_own_scene(self):
        import tkinter as tk
        from tkinter import ttk
        from basher_env import ROOT
        from studio import Studio

        with TemporaryDirectory() as folder:
            left_path = Path(folder) / "left.json"
            right_path = Path(folder) / "right.json"
            original = (ROOT / "scenes/course.json").read_bytes()
            left_path.write_bytes(original)
            right_path.write_bytes(original)
            ui = Studio(tk.Tk(), left_path)
            self.addCleanup(ui.close)
            left, right = ui.panels
            with patch("flight_panel.filedialog.askopenfilename", return_value=str(right_path)):
                right.load()
            ui.toggle()
            left_flight = left.flight
            ticks = left_flight.info["ticks"]
            tools = next(child for child in right.winfo_children() if isinstance(child, ttk.Frame))
            button = next(child for child in tools.winfo_children() if child["text"] == "Edit course")
            button.invoke()
            editor, = ui.editors
            self.assertFalse(ui.running)
            self.assertEqual(editor.path, right_path)
            editor.apply({**editor.scene, "wind": [0, 3, 0]})
            with patch("scene_editor.filedialog.asksaveasfilename", return_value=str(right_path)):
                self.assertTrue(editor.save())
            editor.close()
            self.assertEqual(json.loads(right_path.read_text())["wind"], [0, 3, 0])
            right.reset()
            self.assertEqual(right.flight.info["wind"], [0, 3, 0])
            self.assertEqual(left_path.read_bytes(), original)
            self.assertIs(left.flight, left_flight)
            self.assertEqual(left.flight.info["ticks"], ticks)
