import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(os.environ.get("DISPLAY"), "requires a desktop or Xvfb")
class SceneEditorTest(unittest.TestCase):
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
