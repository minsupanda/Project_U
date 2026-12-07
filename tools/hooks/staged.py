"""Validate the pending Git index, including partially staged edits."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def git(*args, data=None):
    return subprocess.run(["git", *args], input=data, stdout=subprocess.PIPE, check=True).stdout


def check_lfs():
    changed = git("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMRT",
                  "--no-renames")
    attrs = git("check-attr", "--cached", "-z", "--stdin", "filter", data=changed)
    fields = attrs.split(b"\0")[:-1]
    for name, _, value in zip(fields[::3], fields[1::3], fields[2::3]):
        if value != b"lfs":
            continue
        path = os.fsdecode(name)
        ref = ":" + path
        if int(git("cat-file", "-s", ref)) <= 1024:
            valid = subprocess.run(["git", "lfs", "pointer", "--check", "--stdin"],
                                   input=git("cat-file", "blob", ref))
            if valid.returncode == 0:
                continue
        sys.exit(f"{path}: staged file needs a Git LFS pointer. Check the local LFS filter and re-stage the file.")


def main():
    check_lfs()
    # Restrict the snapshot to validator inputs; never check out large assets.
    paths = [":(top,glob)*.md", "Docs/GAME_DESIGN.md", ":(glob).codex/agents/*.toml", ":(glob).agents/skills/**/*",
             ":(glob)tools/**/*.py", ":(glob)tests/**/*.py"]
    with tempfile.TemporaryDirectory(prefix="project-u-index-") as folder:
        snapshot = Path(folder)
        for entry in git("ls-files", "--stage", "-z", "--", *paths).split(b"\0"):
            if not entry:
                continue
            meta, name = entry.split(b"\t", 1)
            mode, oid, stage = meta.split()
            path = os.fsdecode(name)
            destination = snapshot / path
            if path.startswith(".agents/skills/") and destination.name != "SKILL.md":
                # Preserve directories of partially staged skills without copying assets.
                destination.parent.mkdir(parents=True, exist_ok=True)
                continue
            if mode not in {b"100644", b"100755"} or stage != b"0":
                sys.exit(f"{path}: expected one regular file in the index")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(git("cat-file", "blob", oid.decode("ascii")))
        validator = snapshot / "tools" / "validate.py"
        if not validator.is_file():
            sys.exit("Stage tools/validate.py before committing project infrastructure.")
        return subprocess.call([sys.executable, "-I", str(validator), "--root", str(snapshot)])


if __name__ == "__main__":
    sys.exit(main())
