"""Regression tests for project checks and Unreal evidence handling. All fixtures are temporary."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import ue_verify, validate


class ValidationTests(unittest.TestCase):
    def test_role_toml_and_instruction_source(self):
        role = Path("studio_maker.toml")
        self.assertTrue(validate.check_role(role, 'name = [\n# Docs/GAME_DESIGN.md'))
        comment_only = ('name="studio_maker"\ndescription="maker"\n'
                        'developer_instructions="Read the design."\n# Docs/GAME_DESIGN.md')
        self.assertTrue(validate.check_role(role, comment_only))

    def test_missing_documents_and_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            errors, skills, _ = validate.validate(Path(tmp))
        self.assertEqual(skills, 0)
        self.assertTrue(any("AGENTS.md" in error for error in errors))
        self.assertTrue(any("no project skills" in error for error in errors))

    def test_front_matter_and_broken_python(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in validate.DOCUMENTS:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(f"# Heading\nRead {validate.DESIGN_SOURCE}.", encoding="utf-8")
            roles = root / ".codex/agents"
            roles.mkdir(parents=True)
            for name in validate.REQUIRED_ROLES:
                (roles / f"{name}.toml").write_text(
                    f'name = "{name}"\ndescription = "Fixture"\n'
                    f'developer_instructions = "Read {validate.DESIGN_SOURCE}."')
            path = root / ".agents/skills/review/SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("---\nname: review\ndescription: >-\n  Check a result.\n---\nRead the evidence.",
                            encoding="utf-8")
            for name in validate.REQUIRED_SKILLS:
                required = root / ".agents/skills" / name / "SKILL.md"
                required.parent.mkdir(parents=True)
                required.write_text(path.read_text().replace("name: review", "name: " + name)
                                    + f"\nRead {validate.DESIGN_SOURCE}.")
            self.assertEqual(validate.validate(root)[0], [])
            path.write_text("---\nname: typo\ndescription: ''\n---\n# Heading", encoding="utf-8")
            (root / "tools").mkdir()
            (root / "tools/check.py").write_text("def (", encoding="utf-8")
            errors = validate.validate(root)[0]
            for reason in ("name must match", "description must", "missing workflow", "check.py"):
                self.assertTrue(any(reason in e for e in errors), errors)


class UnrealEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.report = self.root / "index.json"
        self.suite = "Project_U.Smoke"

    def write_report(self, tests, **rest):
        self.report.write_text(json.dumps({"tests": tests, **rest}), encoding="utf-8")

    def test_only_successful_requested_tests_pass(self):
        item = {"fullTestPath": self.suite + ".Boot", "state": "Success"}
        self.write_report([item], failed=0)
        self.assertEqual(ue_verify.report_results(self.report, self.suite), 1)
        for results, extra in [
            ([], {}), ([item], {"failed": 1}), ([item], {"notRun": 2}),
            ([{"fullTestPath": self.suite, "state": "Skipped"}], {}),
            ([{"fullTestPath": "Different.Suite", "state": "Success"}], {}),
            ([{"fullTestPath": self.suite, "state": "Fail"}], {}),
        ]:
            with self.subTest(results=results, extra=extra):
                self.write_report(results, **extra)
                with self.assertRaises(ValueError):
                    ue_verify.report_results(self.report, self.suite)

    def test_discovery_ignores_generated_descriptor_and_rejects_ambiguity(self):
        (self.root / "Saved").mkdir()
        (self.root / "Saved/Old.uproject").touch()
        with self.assertRaisesRegex(ValueError, "found 0"):
            ue_verify.discover_project(self.root)
        first = self.root / "First.uproject"
        first.touch()
        self.assertEqual(ue_verify.discover_project(self.root), first)
        (self.root / "Other.uproject").touch()
        with self.assertRaisesRegex(ValueError, "found 2"):
            ue_verify.discover_project(self.root)

    def fixture_engine(self):
        project = self.root / "Fixture.uproject"
        project.write_text('{"FileVersion": 3,"EngineAssociation":"5.4"}', encoding="utf-8")
        engine = self.root / "Engine"
        (engine / "Build").mkdir(parents=True)
        (engine / "Build/Build.version").write_text(
            '{"MajorVersion":5,"MinorVersion":4,"PatchVersion":1}', encoding="utf-8")
        _, _, binary = ue_verify.HOSTS["Linux"]
        editor = engine / "Binaries/Linux" / binary
        editor.parent.mkdir(parents=True)
        editor.touch()
        editor.chmod(0o755)
        return project, editor

    def test_readiness_and_zero_exit_without_report(self):
        project, _ = self.fixture_engine()
        argv = ["--project", str(project), "--engine-root", str(self.root)]
        with patch("tools.ue_verify.platform.system", return_value="Linux"), \
             patch("tools.ue_verify.subprocess.run") as run, \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ue_verify.main(argv), 0)
            run.assert_not_called()
            self.assertFalse((self.root / "Saved").exists())
            # A previous successful run and a 0 exit from the editor are insufficient.
            old = self.root / "Saved/ProjectUVerification/run-old/Automation/index.json"
            old.parent.mkdir(parents=True)
            old.write_text('{"tests":[{"fullTestPath":"Project_U.Smoke","state":"Success"}]}')
            self.assertEqual(ue_verify.main(argv + ["--suite", self.suite]), 1)
            run.assert_called_once()
            self.assertEqual(ue_verify.main(argv + ["--suite", "All"]), 2)
            self.assertEqual(ue_verify.main(argv + ["--build-target", "FixtureEditor"]), 2)
            project.write_text('{"FileVersion": 3,"EngineAssociation":"5.6"}', encoding="utf-8")
            self.assertEqual(ue_verify.main(argv), 2)
            run.assert_called_once()


    @unittest.skipUnless(os.name == "posix", "fixture executables use POSIX shebangs")
    def test_build_and_editor_command_sequence(self):
        project, editor = self.fixture_engine()
        source = self.root / "Source/FixtureEditor.Target.cs"
        source.parent.mkdir()
        source.touch()
        build = self.root / "Engine/Build/BatchFiles/Linux/Build.sh"
        build.parent.mkdir(parents=True)
        build.write_text(
            "#!/usr/bin/env python3\nimport sys\n"
            "assert sys.argv[1:4] == ['FixtureEditor', 'Linux', 'Development']\n"
            "print('fixture build')\n", encoding="utf-8")
        build.chmod(0o755)
        editor.write_text(
            "#!/usr/bin/env python3\nimport json, pathlib, sys\n"
            "assert '-ExecCmds=Automation RunTests Project_U.Smoke' in sys.argv\n"
            "export = next(a.split('=', 1)[1] for a in sys.argv if a.startswith('-ReportExportPath='))\n"
            "folder = pathlib.Path(export)\nfolder.mkdir()\n"
            "result = {'tests': [{'fullTestPath': 'Project_U.Smoke.Boot', 'state': 'Success'}]}\n"
            "(folder / 'index.json').write_text(json.dumps(result))\n", encoding="utf-8")
        argv = ["--project", str(project), "--engine-root", str(self.root),
                "--build-target", "FixtureEditor", "--suite", self.suite]
        with patch("tools.ue_verify.platform.system", return_value="Linux"), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ue_verify.main(argv), 0)
            first, = list((self.root / "Saved/ProjectUVerification").iterdir())
            self.assertIn("fixture build", (first / "build.log").read_text())
            self.assertTrue((first / "editor.log").is_file())
            build.write_text("#!/usr/bin/env python3\nraise SystemExit(1)\n", encoding="utf-8")
            self.assertEqual(ue_verify.main(argv), 1)
            second, = [p for p in first.parent.iterdir() if p != first]
            self.assertFalse((second / "editor.log").exists())


if __name__ == "__main__":
    unittest.main()
