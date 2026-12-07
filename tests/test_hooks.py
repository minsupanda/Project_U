"""Exercise the real Git entry point against an isolated repository and index."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class GitHookTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.run_command("git", "init", "-q")
        self.run_command("git", "config", "user.name", "Project_U hook test")
        self.run_command("git", "config", "user.email", "test@example.invalid")
        for path in ["tools/hooks/install.py", "tools/hooks/staged.py", "tools/validate.py",
                     ".gitattributes", ".codex/hooks.json"]:
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, destination)
        contract = runpy.run_path(str(ROOT / "tools/validate.py"))
        design_source = contract["DESIGN_SOURCE"]
        shutil.copytree(ROOT / ".codex/agents", self.root / ".codex/agents")
        for name in contract["DOCUMENTS"]:
            document = self.root / name
            document.parent.mkdir(parents=True, exist_ok=True)
            document.write_text(f"Fixture document. See {design_source}.\n")
        for name in contract["REQUIRED_SKILLS"]:
            skill = self.root / ".agents/skills" / name / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(f"---\nname: {name}\ndescription: test tool\n---\nRead {design_source}.\n")
        self.run_command("git", "add", ".")

    def run_command(self, *args, expected=0):
        result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def install(self, expected=0):
        return self.run_command(sys.executable, "tools/hooks/install.py", expected=expected)

    def commit(self, expected=0):
        return self.run_command("git", "commit", "-qm", "fixture", expected=expected)

    def test_partially_staged_and_new_skill(self):
        pre_push = self.root / ".git/hooks/pre-push"
        pre_push.write_bytes(b"existing pre-push fixture\n")
        self.install()
        self.install()
        self.assertEqual(pre_push.read_bytes(), b"existing pre-push fixture\n")
        self.commit()
        doc = self.root / "TASKS.md"
        doc.write_text("# Heading only\n")
        self.run_command("git", "add", "TASKS.md")
        doc.write_text("Working copy fixed.\n")
        self.assertIn("TASKS.md", self.commit(expected=1))
        self.run_command("git", "add", "TASKS.md")
        doc.write_text("# Unstaged problem\n")
        self.commit()
        orphan = self.root / ".agents/skills/orphan"
        orphan.mkdir()
        (orphan / "notes.md").write_text("Missing staged SKILL.md\n")
        self.run_command("git", "add", ".agents")
        self.assertIn("orphan", self.commit(expected=1))

    def test_index_cannot_drop_required_skill(self):
        self.install()
        self.commit()
        self.run_command("git", "rm", "--cached", ".agents/skills/project-u-qa/SKILL.md")
        self.assertIn("project-u-qa", self.commit(expected=1))

    def test_existing_hooks_and_custom_directory_preserved(self):
        existing = self.root / ".git/hooks/pre-commit"
        existing.write_bytes(b"previous local hook\n")
        self.install(expected=1)
        self.assertEqual(existing.read_bytes(), b"previous local hook\n")
        self.run_command("git", "config", "core.hooksPath", "custom-hooks")
        self.install(expected=1)
        self.assertFalse((self.root / "custom-hooks").exists())

    def test_index_preserves_design_source_and_role_handoff(self):
        self.install()
        self.commit()
        self.run_command("git", "rm", "--cached", "Docs/GAME_DESIGN.md")
        self.assertIn("GAME_DESIGN.md", self.commit(expected=1))
        self.run_command("git", "add", "Docs/GAME_DESIGN.md")
        role = self.root / ".codex/agents/studio_maker.toml"
        original = role.read_bytes()
        role.write_bytes(original.replace(b"Docs/GAME_DESIGN.md", b"old-design.md"))
        self.run_command("git", "add", ".codex/agents")
        role.write_bytes(original)
        self.assertIn("studio_maker.toml", self.commit(expected=1))

    def test_unfiltered_and_filtered_binary(self):
        # Git for Windows can resolve LFS from its exec path outside PATH.
        if subprocess.run(["git", "lfs", "version"], cwd=self.root, env=self.env,
                          capture_output=True).returncode:
            self.skipTest("Git LFS unavailable")
        self.install()
        asset = self.root / "Fixture.umap"
        asset.write_bytes(b"temporary LFS sample")
        self.run_command("git", "add", "Fixture.umap")
        self.assertIn("Git LFS pointer", self.commit(expected=1))
        self.run_command("git", "lfs", "install", "--local")
        self.run_command("git", "add", "--renormalize", "Fixture.umap")
        self.assertIn("oid sha256:", self.run_command("git", "show", ":Fixture.umap"))
        self.commit()

    def test_session_start_payload(self):
        hook = json.loads((self.root / ".codex/hooks.json").read_text(encoding="utf-8"))
        command = hook["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        self.assertEqual(command, "git status --short --branch")
        self.assertIn("AGENTS.md", self.run_command(*command.split()))


if __name__ == "__main__":
    unittest.main()
