"""Inventory the machine that runs this command. Uses the Python 3 standard library."""
import argparse
import configparser
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def display(path):
    """Home-relative paths keep personal account names out of ordinary reports."""
    path = Path(path).absolute()
    try:
        return str(Path("~") / path.relative_to(Path.home()))
    except ValueError:
        return str(path)


def read_json(path):
    try:
        with path.open(encoding="utf-8-sig") as stream:
            value = json.load(stream)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def run(command, cwd=None, timeout=20, env=None):
    try:
        result = subprocess.run(
            [str(part) for part in command], cwd=cwd, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
            env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", **(env or {})),
        )
        return result.returncode, result.stdout.decode(errors="replace")
    except subprocess.TimeoutExpired:
        return -1, "timeout"
    except OSError as error:
        return -1, type(error).__name__


def first_file(paths):
    return next((Path(path).absolute() for path in paths if path and Path(path).is_file()), None)


def version_probe(name, args, cwd=None, exe=None):
    path = exe or shutil.which(name)
    if not path:
        return {"status": "not_found"}
    rc, output = run([path] + args, cwd)
    lines = output.strip().splitlines()
    return {"path": display(path), "status": "verified" if rc == 0 else "failed",
            "version_output": lines[0][:160] if lines and rc == 0 else None, "exit": rc}


def launcher_roots(path):
    entries = read_json(path).get("InstallationList", [])
    if not isinstance(entries, list):
        return []
    return [Path(item["InstallLocation"]) for item in entries
            if isinstance(item, dict) and str(item.get("AppName", "")).startswith("UE_")
            and isinstance(item.get("InstallLocation"), str) and item["InstallLocation"]]


def windows_registry_engines():
    import winreg
    roots = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Epic Games\Unreal Engine\Builds") as key:
            for index in range(winreg.QueryInfoKey(key)[1]):
                _, value, kind = winreg.EnumValue(key, index)
                if kind == winreg.REG_SZ and value:
                    roots.append(Path(value))
    except OSError:
        pass
    return roots


def discover_engines(explicit, system):
    roots = list(explicit)
    if os.getenv("UE_ROOT"):
        roots.append(Path(os.environ["UE_ROOT"]).expanduser())
    folders = [Path.home()]
    if system == "Windows":
        data = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
        roots += launcher_roots(data / "Epic/UnrealEngineLauncher/LauncherInstalled.dat")
        roots += windows_registry_engines()
        folders.append(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Epic Games")
    else:
        if system == "Darwin":
            folders += [Path("/Users/Shared/Epic Games"), Path("/Applications")]
            roots += launcher_roots(Path("/Users/Shared/Epic/UnrealEngineLauncher/LauncherInstalled.dat"))
            ini = Path.home() / "Library/Application Support/Epic/UnrealEngine/Install.ini"
        else:
            folders += [Path("/opt"), Path("/usr/local")]
            ini = Path.home() / ".config/Epic/UnrealEngine/Install.ini"
        settings = configparser.ConfigParser(interpolation=None)
        try:
            settings.read(ini, encoding="utf-8-sig")
            roots.extend(Path(path) for path in settings["Installations"].values() if path)
        except (OSError, KeyError, ValueError, configparser.Error):
            pass
    for folder in folders:
        for pattern in ("UE_*", "UnrealEngine*"):
            roots.extend(folder.glob(pattern))
    for name in ("UnrealEditor", "UnrealEditor-Cmd", "UE4Editor"):
        located = shutil.which(name)
        if located:
            binary = Path(located).resolve()
            roots.extend(parent.parent for parent in binary.parents if parent.name == "Engine")
    return list(dict.fromkeys(path.resolve() for path in roots))


def describe_engine(root, system):
    base = root / "Engine"
    version = read_json(base / "Build/Build.version")
    fields = [version.get(key) for key in ("MajorVersion", "MinorVersion", "PatchVersion")]
    engine_version = ".".join(map(str, fields)) if all(type(v) is int for v in fields) else None
    platform_dir = {"Windows": "Win64", "Darwin": "Mac"}.get(system, "Linux")
    binaries = base / "Binaries" / platform_dir
    def editor(name):
        if system == "Darwin":
            return first_file([binaries / (name + ".app") / "Contents/MacOS" / name, binaries / name])
        return first_file([binaries / (name + ".exe" if system == "Windows" else name)])
    names = ("UnrealEditor", "UE4Editor")
    gui = next((path for name in names if (path := editor(name))), None)
    cmd = next((path for name in names if (path := editor(name + "-Cmd"))), None)
    scripts = base / "Build/BatchFiles"
    if system == "Windows":
        build, uat = scripts / "Build.bat", scripts / "RunUAT.bat"
    else:
        build, uat = scripts / platform_dir / "Build.sh", scripts / "RunUAT.sh"
    return {"root": display(root), "status": "detected" if gui or cmd or engine_version else "unconfirmed",
            "version_from_build_file": engine_version, "editor_file": display(gui) if gui else None,
            "command_editor_file": display(cmd) if cmd else None, "build_script_file": build.is_file(),
            "automation_tool_script_file": uat.is_file(), "editor_launch": "pending"}


def blender_probe(explicit, system):
    candidates = [explicit] if explicit else [shutil.which("blender")]
    if not explicit and system == "Windows":
        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        candidates += sorted(program_files.glob("Blender Foundation/Blender */blender.exe"), reverse=True)
    elif not explicit and system == "Darwin":
        candidates += [Path("/Applications/Blender.app/Contents/MacOS/Blender")]
    exe = first_file(candidates)
    if not exe:
        return {"status": "not_found"}
    expr = "import bpy; print('PROJECT_U_BPY=' + bpy.app.version_string)"
    with tempfile.TemporaryDirectory() as temp:
        isolated = {name: str(Path(temp) / name.lower()) for name in
                    ("BLENDER_USER_CONFIG", "BLENDER_USER_SCRIPTS", "BLENDER_USER_DATAFILES", "BLENDER_USER_EXTENSIONS")}
        rc, output = run([exe, "--background", "--factory-startup", "--disable-autoexec",
                          "--python-exit-code", "7", "--python-expr", expr], temp, timeout=90, env=isolated)
    match = re.search(r"^PROJECT_U_BPY=([^\r\n]+)", output, re.MULTILINE)
    return {"status": "verified" if rc == 0 and match else "failed", "path": display(exe),
            "bpy_version": match.group(1) if match else None, "exit": rc}


def vs_tools():
    program_files = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    finder = first_file([shutil.which("vswhere"), program_files / "Microsoft Visual Studio/Installer/vswhere.exe"])
    if not finder:
        return None, None
    rc, location = run([finder, "-latest", "-products", "*", "-requires",
                        "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath",
                        "-utf8"])
    if rc or not location.strip():
        return None, None
    root = Path(location.strip())
    toolsets = sorted(root.glob("VC/Tools/MSVC/*/bin/Hostx64/x64/cl.exe"), reverse=True)
    return first_file(toolsets), first_file([root / "MSBuild/Current/Bin/MSBuild.exe"])


def windows_sdks():
    import winreg
    roots = [Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits/10"]
    for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows Kits\Installed Roots",
                                access=winreg.KEY_READ | view) as key:
                path, _ = winreg.QueryValueEx(key, "KitsRoot10")
                roots.append(Path(path))
        except OSError:
            continue
    kits = []
    for root in dict.fromkeys(roots):
        for header in sorted(root.glob("Include/*/um/Windows.h")):
            version = header.parents[1].name
            kits.append({"root": display(root), "version_from_directory": version,
                         "windows_header": True,
                         "x64_kernel32_library": (root / "Lib" / version / "um/x64/kernel32.lib").is_file(),
                         "x64_resource_compiler": (root / "bin" / version / "x64/rc.exe").is_file()})
    return kits


def compiler_probe(exe):
    exe = Path(exe).resolve()
    msvc = exe.name.lower() == "cl.exe"
    rc, info = run([exe, "/?" if msvc else "--version"])
    with tempfile.TemporaryDirectory() as temp:
        source, obj = Path(temp) / "probe.cpp", Path(temp) / "probe.obj"
        source.write_text("constexpr int answer() { return 42; }\n"
                          "static_assert(answer() == 42, \"probe\");\n"
                          "int main() { return answer() == 42 ? 0 : 1; }\n", encoding="ascii")
        args = ["/nologo", "/c", str(source), "/Fo" + str(obj)] if msvc else ["-c", source, "-o", obj]
        result, _ = run([exe] + args, temp)
        compiled = result == 0 and obj.is_file() and obj.stat().st_size > 0
        binary = Path(temp) / ("probe.exe" if os.name == "nt" else "probe")
        link_rc = launch_rc = None
        if compiled:
            args = ["/nologo", obj, "/Fe" + str(binary)] if msvc else [obj, "-o", binary]
            link_rc, _ = run([exe] + args, temp)
            if link_rc == 0 and binary.is_file():
                launch_rc, _ = run([binary], temp)
    lines = info.strip().splitlines()
    report = {"path": display(exe), "version_output": lines[0][:160] if rc == 0 and lines else None,
            "status": "verified" if launch_rc == 0 else ("partial" if compiled else "failed"),
            "compile_object_exit": result, "object_created": compiled,
            "link_exit": link_rc, "run_exit": launch_rc}
    if msvc and launch_rc != 0:
        report["next_check"] = ("Repeat in the x64 Native Tools Command Prompt for this Visual Studio "
                                "installation to test with its PATH, INCLUDE and LIB environment.")
    return report


def project_inventory(root):
    projects, plugins, counts = [], [], {"cpp": 0, "headers": 0, "uasset": 0, "umap": 0, "blend": 0}
    suffixes = {".cpp": "cpp", ".h": "headers", ".hpp": "headers",
                ".uasset": "uasset", ".umap": "umap", ".blend": "blend"}
    excluded = {"Binaries", "Intermediate", "Saved", "DerivedDataCache", "node_modules", "__pycache__"}
    errors = []
    def on_error(exc):
        errors.append(type(exc).__name__)
    for current, dirs, files in os.walk(root, onerror=on_error):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in excluded]
        for name in files:
            suffix = Path(name).suffix.lower()
            if suffix in {".uproject", ".uplugin"}:
                dest = projects if suffix == ".uproject" else plugins
                dest.append((Path(current) / name).relative_to(root).as_posix())
            elif suffix in suffixes:
                counts[suffixes[suffix]] += 1
    return {"root": display(root), "projects": sorted(projects), "plugins": sorted(plugins),
            "file_counts": counts, "unreadable_directories": len(errors)}


def git_probe(root):
    git = version_probe("git", ["--version"])
    lfs = version_probe("git", ["lfs", "version"], root)
    if git["status"] != "verified":
        return {"git": git, "lfs": lfs, "checkout": "unverified"}
    rc, top = run(["git", "rev-parse", "--show-toplevel"], root)
    in_repo = rc == 0 and bool(top.strip())
    head = branch = None
    if in_repo:
        rc, value = run(["git", "rev-parse", "--verify", "HEAD"], root)
        head = value.strip() if rc == 0 else None
        rc, value = run(["git", "symbolic-ref", "--short", "-q", "HEAD"], root)
        branch = value.strip() if rc == 0 else None
    return {"git": git, "lfs": lfs, "checkout": "detected" if in_repo else "not_found",
            "head": head, "branch": branch}


def inspect(root, explicit_engines, explicit_blender):
    system = platform.system()
    cl, msbuild = vs_tools() if system == "Windows" else (None, None)
    compiler_names = ["clang++", "g++", "c++"]
    if system == "Windows":
        compiler_names.insert(0, "cl")
    compiler_paths = [shutil.which(name) for name in compiler_names]
    if cl:
        compiler_paths.append(str(cl))
    compilers = list(dict.fromkeys(Path(path).resolve() for path in compiler_paths if path))
    engines = [describe_engine(path, system) for path in discover_engines(explicit_engines, system)]
    builds = {name: version_probe(name, ["--version"]) for name in ("cmake", "ninja", "dotnet")}
    if system == "Windows":
        builds["WindowsSDK"] = {"kits": windows_sdks(), "check": "installed files only"}
        builds["MSBuild"] = version_probe("msbuild", ["-version", "-nologo"], exe=msbuild)
    return {"schema": 1, "observed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "host": {"system": system, "release": platform.release(), "machine": platform.machine(),
                     "python": platform.python_version(), "interpreter": display(sys.executable)},
            "project": project_inventory(root), "version_control": git_probe(root), "build_tools": builds,
            "compilers": [compiler_probe(path) for path in compilers],
            "unreal": {"status": "detected" if any(e["status"] == "detected" for e in engines) else "not_found",
                       "candidates": engines, "scope": "overrides, platform registrations, common paths and PATH"},
            "blender": blender_probe(explicit_blender, system)}


def print_tree(value, prefix=""):
    if isinstance(value, dict):
        for name, item in value.items():
            if isinstance(item, (dict, list)) and item:
                print(prefix + name)
                print_tree(item, prefix + "  ")
            else:
                print(prefix + name + " = " + json.dumps(item, ensure_ascii=False))
    elif isinstance(value, list):
        for idx, item in enumerate(value, 1):
            print(prefix + str(idx))
            print_tree(item, prefix + "  ")
    else:
        print(prefix + str(value))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--engine-root", action="append", type=Path, default=[], help="Unreal installation root containing Engine/")
    parser.add_argument("--blender", type=Path, help="explicit Blender executable")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a readable tree")
    args = parser.parse_args()
    root = args.project_root.expanduser().resolve()
    if not root.is_dir():
        parser.error("project root must be an existing directory")
    result = inspect(root, [path.expanduser() for path in args.engine_root],
                     args.blender.expanduser() if args.blender else None)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=True))
    else:
        print_tree(result)


if __name__ == "__main__":
    main()
