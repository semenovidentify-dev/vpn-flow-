#!/usr/bin/env python3
"""Verify the exact source anchors and inert optional slot without touching source."""
import hashlib
import pathlib
import tempfile
import unittest
from prepare_youtube_settings import EXPECTED, materialize

BASE = pathlib.Path(__file__).resolve().parent.parent / "effective352" / "AndroidAppSettingsSheets.kt"


class OverlayTest(unittest.TestCase):
    def test_exact_snapshot_and_optional_slot(self):
        raw = BASE.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), EXPECTED)
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "new"
            materialize(BASE, out)
            patched = (out / BASE.name).read_text()
            self.assertEqual({p.name for p in out.iterdir()}, {
                BASE.name, "YoutubeExperimentUiState353.kt", "YoutubeExperimentSettingsCard353.kt",
            })
            self.assertEqual(patched.count("youtubeSettings: YoutubeExperimentSettingsBinding353? = null"), 1)
            self.assertEqual(patched.count("YoutubeExperimentSettingsCard353("), 2)
            self.assertIn("if (youtubeSettings != null)", patched)
            self.assertIn("youtubeSettings?.let { YoutubeExperimentSettingsCard353(it) }", patched)
            self.assertEqual(BASE.read_bytes(), raw)
            with self.assertRaises(ValueError):
                materialize(BASE, out)

    def test_reject_modified_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / BASE.name
            src.write_bytes(BASE.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "differs from audited"):
                materialize(src, pathlib.Path(tmp) / "out")
            self.assertFalse((pathlib.Path(tmp) / "out").exists())


if __name__ == "__main__":
    unittest.main()
