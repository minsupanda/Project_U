"""End-to-end asset review of a disposable mesh using an installed Blender."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools.compare_asset_reviews import make_report


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "blender_review_fixture.py"
REVIEW = ROOT / "tools" / "blender_asset_review.py"


def find_blender():
    configured = os.environ.get("BLENDER_EXE") or shutil.which("blender")
    if configured:
        return configured
    if os.name == "nt":
        program_files = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        return next(iter(sorted(program_files.glob("Blender Foundation/Blender */blender.exe"),
                                reverse=True)), None)
    standard_mac = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    return standard_mac if standard_mac.is_file() else None


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class AssetReviewIntegration(unittest.TestCase):
    def test_defect_review_and_repair(self):
        blender = find_blender()
        if not blender:
            self.skipTest("Set BLENDER_EXE to run the Blender asset review")

        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch)

            def invoke(script, *args, success=True):
                completed = subprocess.run(
                    [str(blender), "--background", "--factory-startup", "--disable-autoexec",
                     "-t", "2", "--python-exit-code", "1", "--python", str(script), "--",
                     *map(str, args)], cwd=folder, capture_output=True, timeout=120,
                )
                log = (completed.stdout + completed.stderr).decode("utf-8", errors="replace")
                self.assertEqual(completed.returncode == 0, success, log)

            def inspect(stage, framed=False):
                source = folder / (stage + ".blend")
                output = folder / stage
                digest = sha256(source)
                args = ["--input", source, "--object", "QA_Mesh", "--output", output,
                        "--resolution", "128"]
                if framed:
                    args.extend(["--framing-from", folder / "reference" / "review.json"])
                invoke(REVIEW, *args)
                self.assertEqual(sha256(source), digest)
                report = json.loads((output / "review.json").read_text(encoding="utf-8"))
                self.assertEqual(set(report["views"]), {"front", "right", "top", "iso"})
                for filename in report["views"].values():
                    header = (output / filename).read_bytes()[:24]
                    self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
                    self.assertEqual(int.from_bytes(header[16:20], "big"), 128)
                    self.assertEqual(int.from_bytes(header[20:24], "big"), 128)
                self.assertEqual(report["mesh"]["triangles"], 12)
                self.assertEqual(report["mesh"]["polygons"], 12)
                self.assertEqual(report["mesh"]["pivot_world"], [1.25, -0.5, 0.75])
                return report

            invoke(FIXTURE, "prepare", folder)
            reference = inspect("reference")
            bad = inspect("before", framed=True)
            self.assertEqual(bad["mesh"]["dimensions_world"], [2.5, 1, 1.5])
            self.assertFalse(bad["mesh"]["uv_layers"])
            self.assertGreater(bad["mesh"]["normals"]["inconsistent_winding_edges"], 0)
            self.assertTrue({"MISSING_UV", "INCONSISTENT_WINDING"} <=
                            {f["code"] for f in bad["findings"]})
            invoke(FIXTURE, "repair", folder)
            corrected = inspect("after", framed=True)
            for clean in (reference, corrected):
                self.assertEqual(clean["mesh"]["dimensions_world"], [2, 1, 1.5])
                self.assertTrue(clean["mesh"]["uv_layers"])
                self.assertEqual(clean["mesh"]["normals"]["inconsistent_winding_edges"], 0)
            self.assertEqual(reference["framing"], bad["framing"])
            self.assertEqual(reference["framing"], corrected["framing"])
            sheet = folder / "comparison.html"
            manifests = [folder / stage / "review.json" for stage in ("reference", "before", "after")]
            make_report(*manifests, sheet)
            html = sheet.read_text(encoding="utf-8")
            self.assertEqual(html.count("data:image/png;base64,"), 12)
            self.assertIn("INCONSISTENT_WINDING", html)
            with self.assertRaises(FileExistsError):
                make_report(*manifests, sheet)

            invoke(FIXTURE, "measure", folder)
            pixels = json.loads((folder / "pixel-check.json").read_text(encoding="utf-8"))
            self.assertGreater(pixels["front"]["before"], 0.01, pixels)
            for view in pixels.values():
                self.assertGreater(view["reference_red_range"], 0.05, view)
                self.assertLess(view["after"], 0.005, view)

            # Invalid subject and existing output must not truncate a prior review.
            manifest = folder / "reference" / "review.json"
            original = sha256(manifest)
            invoke(REVIEW, "--input", folder / "reference.blend", "--object", "QA_Mesh",
                   "--output", folder / "reference", success=False)
            self.assertEqual(sha256(manifest), original)
            invoke(REVIEW, "--input", folder / "reference.blend", "--object", "MissingMesh",
                   "--output", folder / "invalid", success=False)
            self.assertFalse((folder / "invalid" / "review.json").exists())


if __name__ == "__main__":
    unittest.main()
