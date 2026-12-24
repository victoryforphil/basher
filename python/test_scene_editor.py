import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.environ.get("DISPLAY"), "requires a desktop or Xvfb")
class SceneEditorTest(unittest.TestCase):
    def test_model_json_error_names_field_and_preserves_draft(self):
        import tkinter as tk
        from tkinter import ttk
        from scene_editor import SceneEditor
        from scene_settings import SceneSettings

        root = tk.Tk()
        self.addCleanup(root.destroy)
        scene = {"spawn": [0, 0, 1], "goal": [2, 0, 1]}
        editor = SceneEditor(root, Path("course.json"), scene=scene)
        dialog = SceneSettings(root, editor.scene, editor.apply)
        entries = {label: entry for (_, _, label), entry in zip(dialog.fields, dialog.entries)}
        wind = entries["Wind XYZ (m/s)"]
        mass = entries["Mass (kg)"]
        wind.insert(0, "[0, 2, 0]")
        mass.insert(0, "0.")
        apply = next(w for w in dialog.window.winfo_children() if isinstance(w, ttk.Button))
        with patch("scene_settings.messagebox.showerror") as error:
            apply.invoke()
            self.assertIn("Mass (kg):", error.call_args.args[1])
        self.assertEqual((wind.get(), mass.get()), ("[0, 2, 0]", "0."))
        self.assertEqual(editor.history, [])
        self.assertNotIn("wind", editor.scene)
        mass.insert(tk.END, "8")
        apply.invoke()
        self.assertFalse(dialog.window.winfo_exists())
        self.assertEqual(editor.scene["airframe"]["mass_kg"], 0.8)
        self.assertEqual(editor.scene["wind"], [0, 2, 0])

    def test_wall_drag_previews_snapped_bounds_without_committing(self):
        import tkinter as tk
        from scene_editor import SceneEditor

        scene = {"spawn": [0, 0, 1], "goal": [2, 0, 1]}
        with TemporaryDirectory() as folder:
            path = Path(folder) / "course.json"
            path.write_text(json.dumps(scene))
            root = tk.Tk()
            self.addCleanup(root.destroy)
            editor = SceneEditor(root, path)
            root.update()
            canvas = editor.canvas
            canvas.event_generate("<ButtonPress-1>", x=391, y=271)
            canvas.event_generate("<B1-Motion>", x=300, y=271)
            self.assertFalse(canvas.find_withtag("wall_preview"))  # Zero height.
            canvas.event_generate("<B1-Motion>", x=299, y=178)
            preview = canvas.coords("wall_preview")
            self.assertEqual(preview, [300, 177, 390, 270])
            self.assertEqual(editor.scene, scene)
            self.assertFalse(editor.history)
            canvas.event_generate("<ButtonRelease-1>", x=299, y=178)
            self.assertFalse(canvas.find_withtag("wall_preview"))
            wall, = [i for i in canvas.find_all() if canvas.type(i) == "rectangle"]
            self.assertEqual(canvas.coords(wall), preview)
            editor.undo()
            self.assertEqual(editor.scene, scene)

    def test_spawn_heading_tracks_model_edits_and_undo(self):
        import tkinter as tk
        from scene_editor import SceneEditor

        root = tk.Tk()
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "course.json"
            scene = {"spawn": [1, 2, 1], "goal": [4, 2, 1]}
            path.write_text(json.dumps(scene))
            editor = SceneEditor(root, path)

            def direction():
                x, y, tip_x, tip_y = editor.canvas.coords("spawn_heading")
                self.assertEqual((x, y), editor.view.pixel(1, 2))
                return round(tip_x - x), round(tip_y - y)

            right, flat = direction()
            self.assertGreater(right, 0)
            self.assertEqual(flat, 0)
            editor.apply({**scene, "spawn_rpy_deg": [30, 10, 90]})
            self.assertEqual(direction(), (0, -right))
            editor.apply({**scene, "spawn_rpy_deg": [30, 120, 90]})
            self.assertEqual(direction(), (0, right))
            editor.apply({**scene, "spawn_rpy_deg": [0, 90, 0]})
            self.assertFalse(editor.canvas.find_withtag("spawn_heading"))
            editor.undo()
            self.assertEqual(direction(), (0, right))

    def test_dirty_close_and_undo_to_last_save(self):
        import tkinter as tk
        from scene_editor import SceneEditor

        root = tk.Tk()
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "course.json"
            scene = {"spawn": [0, 0, 1], "goal": [2, 0, 1]}
            path.write_text(json.dumps(scene))
            window = tk.Toplevel(root)
            editor = SceneEditor(window, path)
            close = window.protocol("WM_DELETE_WINDOW")
            editor.apply({**scene, "wind": [1, 0, 0]})
            self.assertTrue(window.title().endswith("*"))
            with patch("scene_editor.messagebox.askyesnocancel", return_value=None):
                window.tk.call(close)
            self.assertTrue(window.winfo_exists())

            with patch("scene_editor.messagebox.askyesnocancel", return_value=True):
                with patch("scene_editor.filedialog.asksaveasfilename", return_value=""):
                    window.tk.call(close)
                self.assertTrue(window.winfo_exists())
                with patch("scene_editor.filedialog.asksaveasfilename", return_value=str(path)):
                    window.tk.call(close)
            self.assertFalse(window.winfo_exists())
            self.assertEqual(json.loads(path.read_text())["wind"], [1, 0, 0])

            window = tk.Toplevel(root)
            editor = SceneEditor(window, path)
            editor.apply(scene)
            with patch("scene_editor.filedialog.asksaveasfilename", return_value=str(path)):
                self.assertTrue(editor.save())
            editor.apply({**scene, "wind": [2, 0, 0]})
            editor.undo()
            self.assertFalse(window.title().endswith("*"))
            with patch("scene_editor.messagebox.askyesnocancel") as prompt:
                editor.close()
                prompt.assert_not_called()
            self.assertFalse(window.winfo_exists())

    def test_save_as_preserves_destination_and_retries_after_write_failure(self):
        import tkinter as tk
        from scene_editor import SceneEditor

        scene = {"spawn": [0, 0, 1], "goal": [2, 0, 1]}
        with TemporaryDirectory() as folder:
            source = Path(folder) / "original.json"
            target = Path(folder) / "saved.json"
            source.write_text(json.dumps(scene))
            target.write_text("existing course\n")
            root = tk.Tk()
            self.addCleanup(root.destroy)
            editor = SceneEditor(root, source)

            def partial_write(path, *_args, **_kwargs):
                path.write_bytes(b"{")
                raise OSError("disk full")

            with patch("scene_editor.filedialog.asksaveasfilename", return_value=str(target)):
                with patch.object(Path, "write_text", partial_write), patch("scene_editor.messagebox.showerror") as error:
                    editor.save()
                self.assertIn("disk full", error.call_args.args[1])
                self.assertEqual(editor.path, source)
                self.assertEqual(target.read_bytes(), b"existing course\n")
                self.assertEqual(set(Path(folder).iterdir()), {source, target})
                editor.save()
            self.assertEqual(editor.path, target)
            self.assertEqual(json.loads(target.read_text()), scene)

    def test_fit_translated_course_and_edit_at_drawn_coordinates(self):
        import tkinter as tk
        from tkinter import font
        from scene_editor import SceneEditor

        scene = {"spawn": [100, -90, 1], "goal": [132, -90, 1],
                 "obstacles": [{"min": [161, -91, 0], "max": [164, -87, 3]}]}
        with TemporaryDirectory() as folder:
            path = Path(folder) / "translated.json"
            path.write_text(json.dumps(scene))
            root = tk.Tk()
            self.addCleanup(root.destroy)
            # A desktop font can be wider than the fit margin at the spawn.
            font.nametofont("TkDefaultFont", root=root).configure(size=-24)
            editor = SceneEditor(root, path)
            root.update()
            canvas = editor.canvas
            # The two markers and the distant wall all fit on opening.
            for item in canvas.find_all():
                if canvas.type(item) in ("oval", "rectangle", "text"):
                    left, top, right, bottom = canvas.bbox(item)
                    self.assertTrue(0 <= left < right <= canvas.winfo_width())
                    self.assertTrue(0 <= top < bottom <= canvas.winfo_height())

            canvas.event_generate("<ButtonPress-1>", x=240, y=170)
            canvas.event_generate("<ButtonRelease-1>", x=300, y=200)
            self.assertEqual(editor.scene["obstacles"][-1],
                             {"min": [120, -85, 0], "max": [126, -82, 2]})
            drawn = [i for i in canvas.find_all() if canvas.type(i) == "rectangle"]
            self.assertEqual(canvas.coords(drawn[-1]), [240, 170, 300, 200])
            editor.mode.set("erase")
            canvas.event_generate("<ButtonPress-1>", x=270, y=185)
            canvas.event_generate("<ButtonRelease-1>", x=270, y=185)
            self.assertEqual(editor.scene, scene)
