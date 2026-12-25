import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from core import paths
from tools import assets

REMOTION = Path(__file__).resolve().parents[1] / "remotion"
_SAFE_GLB = re.compile(r"^[A-Za-z0-9._-]+\.glb$")


def inspect_glb(glb_path: str) -> dict:
    """Inspect a .glb 3D model's mesh names, material colors, and bounding box."""
    src = paths.safe(glb_path)
    if src.suffix.lower() not in {".glb", ".gltf"}:
        raise ValueError("File must be .glb or .gltf")
    node = shutil.which("node") or "node"
    r = subprocess.run(
        [node, str(REMOTION / "glb_tool.js"), "inspect", str(src)],
        cwd=REMOTION, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
    )
    if r.returncode:
        raise RuntimeError(r.stderr[-800:] or "glb inspect failed")
    return json.loads(r.stdout)


def edit_glb(glb_path: str, out_name: str, scale: float = 1.0, rotation: list[float] | None = None,
             center: bool = True, material_colors: dict[str, str] | None = None) -> dict:
    """Edit a .glb (scale, rotate in degrees, center, recolor materials) and save to workspace/models/<out_name>."""
    src = paths.safe(glb_path)
    if src.suffix.lower() not in {".glb", ".gltf"}:
        raise ValueError("Source must be .glb or .gltf")
    name = Path(out_name).name
    if name != out_name or not _SAFE_GLB.match(name):
        raise ValueError("out_name must be a safe .glb filename (e.g. 'server_blue.glb')")
    if material_colors:
        for hex_val in material_colors.values():
            if not re.match(r"^#[0-9a-fA-F]{6}$", str(hex_val)):
                raise ValueError(f"Invalid hex color: {hex_val}")

    out = paths.safe(f"models/{name}", must_exist=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".tmp_{out.name}")
    node = shutil.which("node") or "node"

    opts = {"scale": scale, "rotation": rotation or [0, 0, 0], "center": center, "materialColors": material_colors}
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(opts, tf)
        opts_path = Path(tf.name)
    try:
        r = subprocess.run(
            [node, str(REMOTION / "glb_tool.js"), "edit", str(src), str(tmp), str(opts_path)],
            cwd=REMOTION, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60,
        )
        if r.returncode:
            raise RuntimeError(r.stderr[-800:] or "glb edit failed")
        if not tmp.exists() or tmp.stat().st_size == 0:
            raise RuntimeError("glb edit produced empty file")
        os.replace(tmp, out)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    finally:
        opts_path.unlink(missing_ok=True)

    rel_p = paths.rel(out)
    assets._record_asset(rel_p, "glb", f"Edited from {glb_path}")
    return {"path": rel_p, "mb": round(out.stat().st_size / 1e6, 2)}


def glb_tool(action: str, glb_path: str, out_name: str = "", scale: float = 1.0,
             rotation: list[float] | None = None, center: bool = True,
             material_colors: dict[str, str] | None = None) -> dict:
    """Inspect ('inspect') or edit/recolor/scale/center ('edit') a .glb 3D model."""
    if action == "inspect":
        return inspect_glb(glb_path)
    if action == "edit":
        if not out_name:
            raise ValueError("out_name is required when action='edit'")
        return edit_glb(glb_path, out_name, scale=scale, rotation=rotation,
                        center=center, material_colors=material_colors)
    raise ValueError("action must be 'inspect' or 'edit'")
