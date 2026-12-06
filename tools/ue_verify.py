"""Check Unreal inputs, then optionally build an editor target and/or run named automation tests."""

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", "Binaries", "DerivedDataCache", "Intermediate", "Saved", "node_modules"}
HOSTS = {
    "Windows": ("Win64", "Build.bat", "UnrealEditor-Cmd.exe"),
    "Linux": ("Linux", "Linux/Build.sh", "UnrealEditor-Cmd"),
    "Darwin": ("Mac", "Mac/Build.sh", "UnrealEditor.app/Contents/MacOS/UnrealEditor"),
}


def discover_project(root):
    matches = []
    for directory, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        matches.extend(Path(directory) / name for name in files if name.endswith(".uproject"))
    if len(matches) != 1:
        raise ValueError(f"found {len(matches)} project descriptors under {root}; supply --project PATH")
    return matches[0]


def read_object(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return data


def check_inputs(args, root=ROOT):
    project = (args.project or discover_project(root)).resolve()
    descriptor = read_object(project)
    if project.suffix.lower() != ".uproject" or type(descriptor.get("FileVersion")) is not int:
        raise ValueError(f"invalid Unreal project descriptor: {project}")
    if args.engine_root is None:
        raise ValueError("select the intended installation with --engine-root PATH (directory containing Engine/)")
    engine = args.engine_root.resolve() / "Engine"
    version = read_object(engine / "Build" / "Build.version")
    numbers = [version.get(key) for key in ("MajorVersion", "MinorVersion", "PatchVersion")]
    if not all(type(n) is int for n in numbers):
        raise ValueError("incomplete engine Build.version")
    association = descriptor.get("EngineAssociation", "")
    if isinstance(association, str) and re.fullmatch(r"\d+\.\d+(?:\.\d+)?", association):
        associated = [int(part) for part in association.split(".")]
        if associated != numbers[:len(associated)]:
            raise ValueError(f"project EngineAssociation {association} differs from the supplied engine")
    host = platform.system()
    if host not in HOSTS:
        raise ValueError(f"unsupported build host: {host}")
    target_platform, script, executable = HOSTS[host]
    build = engine / "Build" / "BatchFiles" / script
    binary_dir = engine / "Binaries" / target_platform
    if numbers[0] == 4:
        executable = executable.replace("UnrealEditor", "UE4Editor")
    editor = binary_dir / executable
    if host == "Linux" and not editor.is_file():
        editor = binary_dir / executable.rsplit("-Cmd", 1)[0]
    # Older installed engines can be inspected by doctor even if their editor
    # or automation report format needs a different runner.
    if args.build_target:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*Editor", args.build_target):
            raise ValueError("--build-target requires an explicit Editor target name")
        target_file = args.build_target + ".Target.cs"
        if not any((project.parent / "Source").rglob(target_file)):
            raise ValueError(f"project source has no {target_file}")
        if not build.is_file() or not os.access(build, os.X_OK):
            raise ValueError(f"missing or unexecutable engine build script: {build}")
    if args.suite:
        if not re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", args.suite):
            raise ValueError("--suite requires a dotted automation test name or suite, e.g. Project_U.Smoke")
    if args.suite or not args.build_target:
        if not editor.is_file() or not os.access(editor, os.X_OK):
            raise ValueError(f"missing or unexecutable editor: {editor}")
    return project, ".".join(map(str, numbers)), target_platform, build, editor


def report_results(report, suite):
    data = read_object(report)
    tests = data.get("tests")
    if not isinstance(tests, list) or not tests:
        raise ValueError("automation report has no test results")
    for key in ("failed", "notRun", "inProcess", "skipped"):
        if data.get(key, 0) != 0:
            raise ValueError(f"automation report has {key}={data[key]}")
    for result in tests:
        if not isinstance(result, dict):
            raise ValueError("malformed test result")
        name = result.get("fullTestPath")
        if not isinstance(name, str) or not (name == suite or name.startswith(suite + ".")):
            raise ValueError(f"unexpected test in suite report: {name!r}")
        if result.get("state") != "Success":
            raise ValueError(f"{name}: {result.get('state')!r}")
    return len(tests)


def run_logged(command, logfile, timeout):
    print(f"RUN {command[0]} (log {logfile})", flush=True)
    with logfile.open("wb") as stream:
        subprocess.run([str(arg) for arg in command], stdout=stream,
                       stderr=subprocess.STDOUT, check=True, timeout=timeout)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path)
    parser.add_argument("--engine-root", type=Path)
    parser.add_argument("--build-target", help="exact C++ Editor target to build for the current host")
    parser.add_argument("--suite", help="exact automation test path or suite prefix to execute")
    parser.add_argument("--timeout", type=int, default=3600, help="seconds to wait per command (default 3600)")
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        project, version, host, build, editor = check_inputs(args)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2
    print(f"Inputs: {project.name}, Unreal {version}, {host}")
    if not (args.build_target or args.suite):
        print("READY: editor path exists. Build and automation are pending explicit selection.")
        return 0
    try:
        parent = project.parent / "Saved" / "ProjectUVerification"
        parent.mkdir(parents=True, exist_ok=True)
        evidence = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
        print(f"Evidence: {evidence}", flush=True)
        if args.build_target:
            run_logged([build, args.build_target, host, "Development", f"-Project={project}",
                        "-WaitMutex"], evidence / "build.log", args.timeout)
            print("PASS: build command exited 0")
        if args.suite:
            export = evidence / "Automation"
            run_logged([editor, project, "-unattended", "-nosplash", "-nopause",
                        "-stdout", "-FullStdOutLogOutput",
                        f"-ExecCmds=Automation RunTests {args.suite}",
                        "-TestExit=Automation Test Queue Empty",
                        f"-ReportExportPath={export}"], evidence / "editor.log", args.timeout)
            count = report_results(export / "index.json", args.suite)
            print(f"PASS: {count} successful automation test(s) under {args.suite}")
    except (OSError, UnicodeError, ValueError, subprocess.SubprocessError) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
