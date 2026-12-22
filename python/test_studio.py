import os
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.environ.get("DISPLAY"), "requires a desktop or Xvfb")
class StudioTest(unittest.TestCase):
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
        ui.edit()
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
