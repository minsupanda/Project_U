"""Fast checks for the Project_U operating files. Uses the Python standard library."""

import argparse
import ast
import re
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Older hosts can reuse an existing tomli installation.
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None

ROOT = Path(__file__).resolve().parents[1]
DESIGN_SOURCE = "Docs/GAME_DESIGN.md"
REQUIRED_ROLES = {
    "studio_maker", "studio_reviewer", "studio_level_designer",
    "studio_technical_artist", "studio_gameplay_engineer", "studio_presentation_artist",
}
REQUIRED_SKILLS = {
    "project-u-design", "project-u-unreal", "project-u-environment-art",
    "project-u-presentation", "project-u-qa",
}
DOCUMENTS = (
    "AGENTS.md", "GAME_DESIGN.md", "ART_BIBLE.md", "TECHNICAL_DESIGN.md",
    "QUALITY_STANDARDS.md", "ROADMAP.md", "TASKS.md", "DECISIONS.md",
    "DEVELOPMENT_LOG.md", DESIGN_SOURCE,
)


def markdown_body(text):
    return any(line.strip() and not line.lstrip().startswith("#") for line in text.splitlines())


def check_role(path, text):
    if tomllib is None:
        return ["role TOML validation requires Python 3.11+ or an available tomli module"]
    try:
        role = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        return [f"invalid role TOML: {exc}"]
    errors = []
    if role.get("name") != path.stem:
        errors.append("role name must match its filename")
    for key in ("description", "developer_instructions"):
        if not isinstance(role.get(key), str) or not role[key].strip():
            errors.append(f"role needs a nonempty {key}")
    instructions = role.get("developer_instructions")
    if isinstance(instructions, str) and DESIGN_SOURCE not in instructions:
        errors.append(f"role instructions must reference {DESIGN_SOURCE}")
    return errors


def check_skill(path, content):
    # The project uses top-level name/description fields. Accept ordinary
    # quoted strings and YAML block descriptions without importing PyYAML.
    lines = content.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return ["missing YAML front matter"]
    end = lines.index("---", 1)
    fields = {}
    errors = []
    for index in range(1, end):
        match = re.match(r"^(name|description):\s*(.*?)\s*$", lines[index])
        if not match:
            continue
        key, value = match.groups()
        if key in fields:
            errors.append("duplicate " + key)
        if value in ("|", ">", "|-", ">-", "|+", ">+"):
            continuation = []
            for line in lines[index + 1:end]:
                if line and not line[0].isspace():
                    break
                continuation.append(line.strip())
            value = " ".join(continuation).strip()
        elif len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        fields[key] = value.strip()
    name = fields.get("name", "")
    if name != path.parent.name or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
        errors.append("name must match the lowercase skill directory (1-64 characters)")
    description = fields.get("description", "")
    if not description or len(description) > 1024:
        errors.append("description must contain 1-1024 characters")
    if not markdown_body("\n".join(lines[end + 1:])):
        errors.append("missing workflow instructions")
    return errors


def validate(root):
    errors = []
    skill_dirs = sorted(p for p in (root / ".agents" / "skills").glob("*") if p.is_dir())
    if not skill_dirs:
        errors.append(".agents/skills: no project skills found")
    for name in sorted(REQUIRED_SKILLS - {directory.name for directory in skill_dirs}):
        errors.append(f".agents/skills/{name}: required project skill is missing")
    python_files = sorted(p for directory in ("tools", "tests")
                          for p in (root / directory).rglob("*.py"))
    documents = [root / filename for filename in DOCUMENTS]
    skills = [directory / "SKILL.md" for directory in skill_dirs]
    roles = sorted((root / ".codex/agents").glob("*.toml"))
    for name in sorted(REQUIRED_ROLES - {path.stem for path in roles}):
        errors.append(f".codex/agents/{name}.toml: required role is missing")
    source_readers = {root / "AGENTS.md", root / "GAME_DESIGN.md",
                      *(root / ".agents/skills" / name / "SKILL.md" for name in REQUIRED_SKILLS)}
    for path in documents + skills + python_files + roles:
        label = path.relative_to(root)
        try:
            content = path.read_text(encoding="utf-8-sig")
            if path in source_readers and DESIGN_SOURCE not in content:
                errors.append(f"{label}: reference the official design source {DESIGN_SOURCE}")
            if path.suffix == ".py":
                ast.parse(content, filename=str(label))
            elif path.suffix == ".toml":
                errors.extend(f"{label}: {error}" for error in check_role(path, content))
            elif path.name == "SKILL.md":
                errors.extend(f"{label}: {error}" for error in check_skill(path, content))
            elif not markdown_body(content):
                errors.append(f"{label}: document is empty or contains headings only")
        except (OSError, UnicodeError, SyntaxError) as exc:
            errors.append(f"{label}: {exc}")
    return errors, len(skills), len(python_files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="checkout to validate")
    args = parser.parse_args()
    errors, skills, sources = validate(args.root.resolve())
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    roles = len(list((args.root / ".codex/agents").glob("*.toml")))
    print(f"PASS: {len(DOCUMENTS)} documents, {skills} skills, {roles} roles, {sources} Python sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())
