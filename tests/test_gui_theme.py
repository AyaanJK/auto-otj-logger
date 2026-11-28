from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import otj_gui


class GuiThemePreferenceTests(unittest.TestCase):
    def test_missing_preference_defaults_to_light(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gui_theme.txt"

            self.assertEqual(otj_gui.read_theme_preference(path), "light")

    def test_dark_preference_persists_between_reads(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gui_theme.txt"

            otj_gui.write_theme_preference(path, "dark")

            self.assertEqual(otj_gui.read_theme_preference(path), "dark")

    def test_invalid_preference_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gui_theme.txt"
            path.write_text("blue\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "invalid theme preference"):
                otj_gui.read_theme_preference(path)


if __name__ == "__main__":
    unittest.main()
