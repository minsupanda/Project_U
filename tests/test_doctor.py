"""Exercise discovery and evidence rules without installing an engine."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import doctor


class InventoryTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def test_registered_versions_and_custom_paths(self):
        root = self.root / "Custom Engine"
        version = root / "Engine/Build/Build.version"
        version.parent.mkdir(parents=True)
        version.write_text(json.dumps({"MajorVersion": 5, "MinorVersion": 2, "PatchVersion": 1}))
        launcher = self.root / "LauncherInstalled.dat"
        launcher.write_text(json.dumps({"InstallationList": [
            {"AppName": "UE_5.2", "InstallLocation": str(root)},
            {"AppName": "AnotherProduct", "InstallLocation": str(self.root)}
        ]}))
        self.assertEqual(doctor.launcher_roots(launcher), [root])
        info = doctor.describe_engine(root, "Windows")
        self.assertEqual(info["version_from_build_file"], "5.2.1")
        self.assertIsNone(info["editor_file"])
        self.assertEqual(info["editor_launch"], "pending")

    def test_project_scan_skips_generated_files(self):
        for name in ["Demo.uproject", "Plugins/Foo/Foo.uplugin", "Saved/Copy.uproject", "Content/Level.umap"]:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        info = doctor.project_inventory(self.root)
        self.assertEqual(info["projects"], ["Demo.uproject"])
        self.assertEqual(info["plugins"], ["Plugins/Foo/Foo.uplugin"])
        self.assertEqual(info["file_counts"]["umap"], 1)

    def test_blender_exit_zero_requires_python_marker(self):
        exe = self.root / "blender"
        exe.touch()
        with patch.object(doctor, "run", return_value=(0, "Blender quit")):
            self.assertEqual(doctor.blender_probe(exe, "Linux")["status"], "failed")

    def test_missing_explicit_blender_does_not_fall_back(self):
        info = doctor.blender_probe(self.root / "missing", "Linux")
        self.assertEqual(info["status"], "not_found")

    def test_no_compile_result_if_driver_did_not_create_an_object(self):
        with patch.object(doctor, "run", return_value=(0, "")):
            info = doctor.compiler_probe("driver")
            msvc_info = doctor.compiler_probe("cl.exe")
        self.assertIn("Native Tools", msvc_info["next_check"])
        self.assertFalse(info["object_created"])
        self.assertEqual(info["status"], "failed")
        self.assertIsNone(info["link_exit"])
        self.assertIsNone(info["run_exit"])

    def test_no_project_root_rejected(self):
        with patch.object(sys, "argv", ["doctor", "--project-root", str(self.root / "missing")]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                doctor.main()
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
