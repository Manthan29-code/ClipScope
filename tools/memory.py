import json
import os
import shutil
import threading
import time
import uuid
from pathlib import Path
import config

_MEM_LOCK = threading.Lock()
_INDEX = "index.json"


def _root() -> Path:
    r = (config.ROOT / "memory").resolve()
    r.mkdir(parents=True, exist_ok=True)
    return r


def _safe_mem(rel: str, *, must_exist: bool = True, allow_root: bool = False) -> Path:
    root = _root()
    clean = (rel or "").strip().lstrip("/\\")
    if clean.startswith("memory/") or clean.startswith("memory\\"):
        clean = clean[7:]
    if not clean:
        if allow_root:
            return root
        raise ValueError("path is required")
    p = (root / clean).resolve()
    if not p.is_relative_to(root) or (p == root and not allow_root):
        raise ValueError(f"Path is outside memory folder: {rel}")
    if p.name == _INDEX and p.parent == root:
        raise ValueError("index.json is auto-managed; use action='list' to read it")
    if must_exist and not p.exists():
        raise ValueError(f"Not found in memory/: {clean}")
    return p


def _load_index() -> dict:
    p = _root() / _INDEX
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_index(data: dict) -> None:
    p = _root() / _INDEX
    tmp = p.with_name(f".tmp_{uuid.uuid4().hex[:6]}_{_INDEX}")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if attempt == 4:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05 * (attempt + 1))


def _all_files() -> list[str]:
    root = _root()
    return [
        p.relative_to(root).as_posix()
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.name != _INDEX and not p.name.startswith(".tmp_")
    ][:200]


def summary_line() -> str:
    idx = _load_index()
    if not idx:
        return "Persistent memory in workspace/memory/: call manage_memory(action='list') to check past mistakes and log new fixes with action='write'."
    items = ", ".join(f"{k} ({v.get('summary', '')[:50]})" for k, v in list(idx.items())[:8])
    return f"Persistent memory (workspace/memory/): {items}. Use manage_memory to read/write/update lessons."


def manage_memory(
    action: str = "list",
    path: str = "",
    content: str = "",
    new_path: str = "",
    summary: str = "",
    tags: list[str] | None = None,
) -> dict:
    """Manage persistent agent lessons/mistakes strictly inside WORKSPACE_ROOT/memory/.
    Maintains memory/index.json automatically so you can inspect summaries first and read only relevant files.
    Actions:
      - 'list': return memory/index.json entries and file list (progressive discovery).
      - 'read': read a file inside memory/.
      - 'write': create or overwrite a file (auto-creates subfolders) and update index.json.
      - 'append': append text to a file (creating it if missing) and update index.json.
      - 'delete': delete a file or folder inside memory/ and remove from index.json.
      - 'move': move/rename a file or folder inside memory/ to `new_path` and update index.json.
    """
    with _MEM_LOCK:
        root = _root()
        if action == "list":
            return {"index": _load_index(), "files": _all_files()}

        if action == "read":
            p = _safe_mem(path)
            if not p.is_file():
                raise ValueError(f"Not a file: {path}")
            return {"path": p.relative_to(root).as_posix(), "content": p.read_text(encoding="utf-8", errors="replace")}

        if action in ("write", "append"):
            p = _safe_mem(path, must_exist=False)
            p.parent.mkdir(parents=True, exist_ok=True)
            if action == "append" and p.exists():
                existing = p.read_text(encoding="utf-8", errors="replace")
                sep = "\n" if existing and not existing.endswith("\n") else ""
                p.write_text(existing + sep + content, encoding="utf-8")
            else:
                p.write_text(content, encoding="utf-8")
            rel = p.relative_to(root).as_posix()
            idx = _load_index()
            prev = idx.get(rel, {})
            auto_sum = next((ln.strip("# ").strip() for ln in content.splitlines() if ln.strip()), "")[:160]
            idx[rel] = {
                "summary": summary.strip()[:200] if summary.strip() else prev.get("summary") or auto_sum,
                "tags": [str(t) for t in tags] if tags is not None else prev.get("tags", []),
                "updated_at": round(time.time(), 2),
            }
            _save_index(idx)
            return {"status": action, "path": rel, "entry": idx[rel]}

        if action == "delete":
            p = _safe_mem(path)
            rel = p.relative_to(root).as_posix()
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            idx = _load_index()
            removed = [k for k in list(idx) if k == rel or k.startswith(rel + "/")]
            for k in removed:
                idx.pop(k, None)
            _save_index(idx)
            return {"status": "deleted", "path": rel, "removed_index_keys": removed}

        if action == "move":
            src = _safe_mem(path)
            dst = _safe_mem(new_path, must_exist=False)
            dst.parent.mkdir(parents=True, exist_ok=True)
            old_rel = src.relative_to(root).as_posix()
            new_rel = dst.relative_to(root).as_posix()
            shutil.move(str(src), str(dst))
            idx = _load_index()
            new_idx = {}
            for k, v in idx.items():
                if k == old_rel:
                    new_idx[new_rel] = v
                elif k.startswith(old_rel + "/"):
                    new_idx[new_rel + k[len(old_rel):]] = v
                else:
                    new_idx[k] = v
            _save_index(new_idx)
            return {"status": "moved", "from": old_rel, "to": new_rel}

        raise ValueError("action must be 'list', 'read', 'write', 'append', 'delete', or 'move'")
