import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid
from io import BytesIO
from pathlib import Path
from PIL import Image
from core import paths

REMOTION = Path(__file__).resolve().parents[1] / "remotion"
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
_MODEL_EXTS = {".glb", ".gltf"}
_SVG_EXTS = {".svg"}
_FOLDERS = {"assets", "reference", "models"}
_MAX_BYTES = 25 * 1024 * 1024
_SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_SUB = re.compile(r"^[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*$")
_SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)
_EXT_SUB = {".png": "png", ".svg": "svg", ".jpg": "jpg", ".jpeg": "jpg", ".webp": "webp", ".glb": "glb", ".gltf": "glb"}
_INDEX_LOCK = threading.Lock()


def _resolve_dest(folder: str, safe_name: str, subfolder: str = "") -> Path:
    if subfolder == "auto":
        sub = _EXT_SUB.get(Path(safe_name).suffix.lower(), "other")
    elif subfolder:
        if ".." in subfolder or not _SAFE_SUB.match(subfolder):
            raise ValueError("subfolder must use safe folder names like 'png', 'svg', or 'ui/cards'")
        sub = subfolder
    else:
        sub = ""
    rel_dir = f"{folder}/{sub}" if sub else folder
    out = paths.safe(f"{rel_dir}/{safe_name}", must_exist=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    return out


def _index_path() -> Path:
    return paths.safe("assets_index.json", must_exist=False)


def _load_index_raw() -> dict:
    p = _index_path()
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_index(data: dict) -> None:
    p = _index_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".tmp_{uuid.uuid4().hex[:6]}_assets_index.json")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for attempt in range(5):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if attempt == 4:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


def get_assets_index() -> dict:
    with _INDEX_LOCK:
        data = _load_index_raw()
        if not data:
            return {}
        changed = False
        synced = {}
        for rel_p, entry in data.items():
            fp = paths.safe(rel_p, must_exist=False)
            if fp.exists():
                synced[rel_p] = entry
                continue
            sub = _EXT_SUB.get(fp.suffix.lower())
            alt = paths.safe(f"assets/{sub}/{fp.name}", must_exist=False) if sub else None
            if alt and alt.exists():
                new_rel = paths.rel(alt)
                entry["path"] = new_rel
                synced[new_rel] = entry
            changed = True
        if changed:
            _save_index(synced)
        return synced


def _record_asset(rel_path: str, kind: str, description: str = "", source_url: str = "") -> None:
    with _INDEX_LOCK:
        data = _load_index_raw()
        entry = data.get(rel_path, {})
        entry.update({
            "path": rel_path,
            "type": kind,
            "updated_at": round(time.time(), 2),
        })
        if description:
            entry["description"] = description
        if source_url:
            entry["source_url"] = source_url
        data[rel_path] = entry
        _save_index(data)


def _safe_asset_name(filename: str, allowed_exts: set[str]) -> str:
    name = Path(filename).name
    if not name or name != filename or ".." in name or not _SAFE_NAME.match(name):
        raise ValueError("filename must be a safe basename (letters, numbers, ., _, -)")
    if Path(name).suffix.lower() not in allowed_exts:
        raise ValueError(f"filename extension must be one of {sorted(allowed_exts)}")
    return name


def _sanitize_svg(svg_text: str) -> str:
    if "<svg" not in svg_text.lower():
        raise ValueError("Content does not appear to be a valid <svg> document")
    return _SCRIPT_RE.sub("", svg_text)


def _check_public_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("URL must use http or https with a valid hostname")
    host = parsed.hostname.lower()
    if host in {"localhost", "localhost.localdomain"}:
        raise ValueError("Localhost URLs are blocked")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        raise ValueError(f"Could not resolve host {host}: {e}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            raise ValueError(f"Blocked non-public IP address: {ip}")


def _split_sub_and_name(filename: str, subfolder: str, allowed_exts: set[str]) -> tuple[str, str]:
    p = Path(filename)
    if len(p.parts) == 2 and not subfolder or subfolder == "auto":
        if len(p.parts) == 2 and p.parts[0] not in {".", ".."}:
            subfolder = p.parts[0]
            filename = p.parts[1]
    safe_name = _safe_asset_name(filename, allowed_exts)
    return safe_name, subfolder


def fetch_asset(url: str, filename: str, folder: str = "assets", description: str = "",
                subfolder: str = "auto") -> dict:
    """Download an image (.png/.jpg/.webp/.svg) or .glb/.gltf model into workspace/<folder>/[subfolder/]<filename>.
    Defaults to subfolder='auto' (auto-sorts into png/, svg/, jpg/, webp/, glb/). Pass subfolder='' for root."""
    if folder not in _FOLDERS:
        raise ValueError(f"folder must be one of {sorted(_FOLDERS)}")
    _check_public_url(url)
    safe_name, sub = _split_sub_and_name(filename, subfolder, _IMAGE_EXTS | _MODEL_EXTS | _SVG_EXTS)
    out = _resolve_dest(folder, safe_name, sub)

    req = urllib.request.Request(url, headers={"User-Agent": "ClipScope/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise ValueError("Downloaded file exceeds 25 MB limit")

    ext = out.suffix.lower()
    tmp = out.with_name(f".tmp_{out.name}")
    if ext in _SVG_EXTS:
        clean = _sanitize_svg(data.decode("utf-8", errors="replace"))
        try:
            tmp.write_text(clean, encoding="utf-8")
            os.replace(tmp, out)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
        rel_p = paths.rel(out)
        _record_asset(rel_p, "svg", description, url)
        return {"path": rel_p, "mb": round(out.stat().st_size / 1e6, 2)}

    if ext in _MODEL_EXTS:
        if ext == ".glb" and not data.startswith(b"glTF"):
            raise ValueError("Downloaded file is not a valid binary .glb")
        try:
            tmp.write_bytes(data)
            os.replace(tmp, out)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
        rel_p = paths.rel(out)
        _record_asset(rel_p, "glb", description, url)
        return {"path": rel_p, "mb": round(out.stat().st_size / 1e6, 2)}

    with Image.open(BytesIO(data)) as im:
        im.verify()
    with Image.open(BytesIO(data)) as im:
        w, h = im.size
        try:
            if ext == ".png":
                im.save(tmp, format="PNG")
            elif ext in {".jpg", ".jpeg"}:
                im.convert("RGB").save(tmp, format="JPEG", quality=92)
            else:
                im.save(tmp, format="WEBP", quality=92)
            os.replace(tmp, out)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise

    rel_p = paths.rel(out)
    _record_asset(rel_p, "image", description, url)
    return {"path": rel_p, "width": w, "height": h, "mb": round(out.stat().st_size / 1e6, 2)}


def render_asset_png(html: str, filename: str, width: int = 1920, height: int = 1080,
                     description: str = "", subfolder: str = "auto") -> dict:
    """Render self-contained HTML/CSS/SVG into a PNG at workspace/assets/[subfolder/]<filename>."""
    if not (256 <= width <= 3840 and 256 <= height <= 3840):
        raise ValueError("width and height must be between 256 and 3840")
    safe_name, sub = _split_sub_and_name(filename, subfolder, {".png"})
    out = _resolve_dest("assets", safe_name, sub)
    tmp = out.with_name(f".tmp_{out.name}")
    node = shutil.which("node") or "node"

    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tf:
        tf.write(html)
        html_path = Path(tf.name)
    try:
        r = subprocess.run(
            [node, str(REMOTION / "render_html.js"), str(html_path), str(tmp), str(width), str(height)],
            cwd=REMOTION, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60,
        )
        if r.returncode:
            raise RuntimeError(r.stderr[-800:] or "HTML render failed")
        if not tmp.exists() or tmp.stat().st_size == 0:
            raise RuntimeError("HTML render produced empty PNG")
        os.replace(tmp, out)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    finally:
        html_path.unlink(missing_ok=True)

    rel_p = paths.rel(out)
    _record_asset(rel_p, "image", description)
    return {"path": rel_p, "width": width, "height": height}


def save_svg(svg: str, filename: str, description: str = "", subfolder: str = "auto") -> dict:
    """Create or overwrite a sanitized .svg file in workspace/assets/[subfolder/]<filename>."""
    safe_name, sub = _split_sub_and_name(filename, subfolder, _SVG_EXTS)
    clean = _sanitize_svg(svg)
    out = _resolve_dest("assets", safe_name, sub)
    tmp = out.with_name(f".tmp_{out.name}")
    try:
        tmp.write_text(clean, encoding="utf-8")
        os.replace(tmp, out)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    rel_p = paths.rel(out)
    _record_asset(rel_p, "svg", description)
    return {"path": rel_p, "mb": round(out.stat().st_size / 1e6, 2)}


def edit_svg(svg_path: str, replacements: dict[str, str], out_filename: str | None = None,
             description: str = "", subfolder: str = "auto") -> dict:
    """Edit an existing .svg by applying text/color/attribute replacements."""
    src = paths.safe(svg_path)
    if src.suffix.lower() != ".svg":
        raise ValueError("Source file must be .svg")
    text = src.read_text(encoding="utf-8")
    for old, new in replacements.items():
        text = text.replace(str(old), str(new))
    clean = _sanitize_svg(text)

    if out_filename:
        safe_name, sub = _split_sub_and_name(out_filename, subfolder, _SVG_EXTS)
        out = _resolve_dest("assets", safe_name, sub)
    else:
        out = src

    tmp = out.with_name(f".tmp_{out.name}")
    try:
        tmp.write_text(clean, encoding="utf-8")
        os.replace(tmp, out)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    rel_p = paths.rel(out)
    _record_asset(rel_p, "svg", description)
    return {"path": rel_p, "mb": round(out.stat().st_size / 1e6, 2)}


def rename_asset(old_path: str, new_filename: str) -> dict:
    """Rename a file inside its workspace folder and update assets_index.json."""
    src = paths.safe(old_path)
    safe_name = _safe_asset_name(new_filename, _IMAGE_EXTS | _MODEL_EXTS | _SVG_EXTS)
    dst = src.parent / safe_name
    if dst.exists() and dst != src:
        if dst.stat().st_size == 0:
            dst.unlink()
        else:
            raise ValueError(f"Destination already exists: {paths.rel(dst)}")
    old_rel = paths.rel(src)
    os.replace(src, dst)
    new_rel = paths.rel(dst)

    with _INDEX_LOCK:
        data = _load_index_raw()
        if old_rel in data:
            entry = data.pop(old_rel)
            entry["path"] = new_rel
            entry["updated_at"] = round(time.time(), 2)
            data[new_rel] = entry
            _save_index(data)
    return {"old_path": old_rel, "path": new_rel}


def manage_asset(action: str, target: str, content: str = "", replacements: dict[str, str] | None = None,
                 out_filename: str | None = None, width: int = 1920, height: int = 1080,
                 description: str = "", subfolder: str = "auto") -> dict:
    """Create, edit, or rename assets in workspace/assets/.
    - action='render_png': render HTML/CSS/SVG `content` to PNG `target` (e.g. 'dash.png').
    - action='save_svg': save sanitized SVG `content` to `target` (e.g. 'logo.svg').
    - action='edit_svg': apply `replacements` to existing SVG `target`.
    - action='rename': rename `target` path to `out_filename`."""
    if action == "render_png":
        return render_asset_png(content, target, width=width, height=height,
                                description=description, subfolder=subfolder)
    if action == "save_svg":
        return save_svg(content, target, description=description, subfolder=subfolder)
    if action == "edit_svg":
        return edit_svg(target, replacements or {}, out_filename=out_filename,
                        description=description, subfolder=subfolder)
    if action == "rename":
        if not out_filename:
            raise ValueError("out_filename is required when action='rename'")
        return rename_asset(target, out_filename)
    raise ValueError("action must be 'render_png', 'save_svg', 'edit_svg', or 'rename'")
