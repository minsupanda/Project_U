"""Check evidence integrity independently of the installed Blender binary."""
import json
import tempfile
import unittest
from pathlib import Path

from tools import compare_asset_reviews as compare


class ReviewImageTests(unittest.TestCase):
    def test_external_reference_and_corrupt_inputs(self):
        sample = Path(__file__).resolve().parents[1] / "Docs/evidence/blender-probe.png"
        self.assertTrue(compare.picture(sample).startswith("data:image/png;base64,"))
        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / "bad-image"
            for data in (sample.read_bytes()[:33], sample.read_bytes()[:-12], b"\xff\xd8\xff"):
                with self.subTest(length=len(data)):
                    bad.write_bytes(data)
                    with self.assertRaises(ValueError):
                        compare.picture(bad)

    def test_report_rejects_invalid_world_frame(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "review.json"
            manifest.write_text(json.dumps({"schema_version": 1, "framing": {
                "center": [0, 0, 0], "resolution": 384, "ortho_scale": 0}}))
            with self.assertRaisesRegex(ValueError, "frame"):
                compare.read_capture(manifest)
