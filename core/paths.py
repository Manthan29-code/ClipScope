from pathlib import Path
import config


def safe(rel: str, *, must_exist: bool = True) -> Path:
    """Turn a user/AI supplied path into a path that is surely inside ROOT."""
    p = (config.ROOT / rel).resolve()          # resolves .. and symlinks
    if not p.is_relative_to(config.ROOT):
        raise ValueError(f"Path is outside the workspace: {rel}")
    if must_exist and not p.exists():
        raise ValueError(f"Not found: {rel}")
    return p


def new_file(rel: str, overwrite: bool = False) -> Path:
    """Output path: inside ROOT; never overwrites a non-empty file unless overwrite=True."""
    p = safe(rel, must_exist=False)
    if p.exists():
        if overwrite or p.stat().st_size == 0:
            p.unlink()
        else:
            raise ValueError(f"File already exists, choose another name: {rel}")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def rel(p: Path) -> str:
    return p.relative_to(config.ROOT).as_posix()
