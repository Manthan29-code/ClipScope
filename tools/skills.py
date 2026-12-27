import re
from pathlib import Path
import config
from core import paths

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Parse optional YAML frontmatter (name, description) without external deps."""
    lines = text.splitlines()
    if len(lines) >= 3 and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                meta: dict[str, str] = {}
                for ln in lines[1:i]:
                    if ":" in ln:
                        k, v = ln.split(":", 1)
                        meta[k.strip().lower()] = v.strip().strip("\"'")
                return meta, "\n".join(lines[i + 1:]).lstrip()
    return {}, text


def _skill_files(skill_dir: Path, sub: str) -> list[str]:
    folder = skill_dir / sub
    if not folder.is_dir():
        return []
    return [
        f"{sub}/{p.relative_to(folder).as_posix()}"
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.resolve().is_relative_to(skill_dir)
    ][:50]


def _list_skills() -> list[dict]:
    root = paths.safe("skills", must_exist=False)
    if not root.is_dir():
        return []
    out = []
    for d in sorted(root.iterdir()):
        if not d.is_dir() or not _NAME_RE.match(d.name):
            continue
        skill_md = d / "SKILL.md"
        if not skill_md.is_file():
            continue
        meta, body = _parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
        desc = meta.get("description") or next((ln.strip("# ").strip() for ln in body.splitlines() if ln.strip()), "")
        out.append({
            "folder": d.name,
            "name": meta.get("name", d.name),
            "description": desc[:200],
            "references": _skill_files(d, "references"),
            "scripts": _skill_files(d, "scripts"),
        })
    return out


def summary_line() -> str:
    items = _list_skills()
    if not items:
        return "Check get_skill() if skills are added under workspace/skills/."
    pairs = ", ".join(f"{s['folder']} ({s['description'][:60]})" for s in items[:10])
    return f"Available workspace skills: {pairs}. Call get_skill(name) before using one."


def get_skill(name: str = "", file: str = "") -> dict:
    """Discover or read skills stored inside WORKSPACE_ROOT/skills/ (SKILL.md, references/, scripts/).
    - Call with no arguments to list all available skills and their descriptions.
    - Pass `name` (folder name) to read SKILL.md and list its references/ and scripts/.
    - Pass `name` + `file` (e.g. 'references/guide.md' or 'scripts/helper.py') to read a supporting file."""
    if not name:
        return {"skills": _list_skills()}
    if not _NAME_RE.match(name):
        raise ValueError("Skill name must contain only letters, numbers, _ or -")
    skill_dir = paths.safe(f"skills/{name}")
    if not skill_dir.is_dir():
        raise ValueError(f"Skill not found: {name}")
    if not file:
        skill_md = paths.safe(f"skills/{name}/SKILL.md")
        text = skill_md.read_text(encoding="utf-8", errors="replace")
        meta, _ = _parse_frontmatter(text)
        return {
            "folder": name,
            "name": meta.get("name", name),
            "description": meta.get("description", ""),
            "content": text,
            "references": _skill_files(skill_dir, "references"),
            "scripts": _skill_files(skill_dir, "scripts"),
        }
    target = paths.safe(f"skills/{name}/{file}")
    if not target.is_relative_to(skill_dir) or not target.is_file():
        raise ValueError(f"File not found inside skill '{name}': {file}")
    return {
        "folder": name,
        "file": target.relative_to(skill_dir).as_posix(),
        "content": target.read_text(encoding="utf-8", errors="replace"),
    }
