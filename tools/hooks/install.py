"""Install the Project_U staged validator without replacing repository hooks."""
import os
from pathlib import Path
import shlex
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[2]
    checkout = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=root, text=True
    ).strip()
    if Path(checkout).resolve() != root:
        sys.exit("Install from a Project_U checkout.")
    setting = subprocess.run(["git", "config", "--get", "core.hooksPath"],
                             cwd=root, capture_output=True)
    if setting.returncode != 1:
        sys.exit("Existing hooksPath or unreadable config. Keep it and call tools/hooks/staged.py from the active pre-commit hook.")
    location = subprocess.check_output(["git", "rev-parse", "--git-path", "hooks/pre-commit"],
                                       cwd=root, text=True).strip()
    target = root / location
    # Git for Windows runs shell hooks via sh. Forward slashes also work there.
    python = shlex.quote(Path(sys.executable).as_posix())
    content = ("#!/bin/sh\n# Project_U staged validation\n"
               "if git cat-file -e :tools/hooks/staged.py 2>/dev/null; then\n"
               f"    git show :tools/hooks/staged.py | {python} -I -\n    exit $?\n"
               "elif git cat-file -e HEAD:tools/hooks/staged.py 2>/dev/null; then\n"
               "    echo 'Project_U staged validator is missing from the index.' >&2\n"
               "    exit 1\nfi\n").encode()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("xb") as stream:
            stream.write(content)
    except FileExistsError:
        if target.is_symlink() or target.read_bytes() != content:
            sys.exit("Existing pre-commit preserved. Add a call to tools/hooks/staged.py through your hook manager.")
    os.chmod(target, target.stat().st_mode | 0o100)
    print("Project_U Git pre-commit ready")


if __name__ == "__main__":
    main()
