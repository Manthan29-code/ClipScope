import ipaddress
import os
import re
import shutil
import socket
import subprocess
import tempfile
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path
from PIL import Image
from core import paths

REMOTION = Path(__file__).resolve().parents[1] / "remotion"
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
_MAX_BYTES = 25 * 1024 * 1024
_SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")


def _safe_asset_name(filename: str, allowed_exts: set[str]) -> str:
    name = Path(filename).name
    if not name or name != filename or ".." in name or not _SAFE_NAME.match(name):
        raise ValueError("filename must be a safe basename (letters, numbers, ., _, -)")
    if Path(name).suffix.lower() not in allowed_exts:
        raise ValueError(f"filename extension must be one of {sorted(allowed_exts)}")
    return name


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


def fetch_asset(url: str, filename: str) -> dict:
    """Download an image from an http/https URL into workspace/assets/<filename>."""
    _check_public_url(url)
    safe_name = _safe_asset_name(filename, _IMAGE_EXTS)
    out = paths.safe(f"assets/{safe_name}", must_exist=False)
    out.parent.mkdir(parents=True, exist_ok=True)

    req = urllib.request.Request(url, headers={"User-Agent": "ClipScope/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise ValueError("Downloaded file exceeds 25 MB limit")

    with Image.open(BytesIO(data)) as im:
        im.verify()
    with Image.open(BytesIO(data)) as im:
        w, h = im.size
        tmp = out.with_name(f".tmp_{out.name}")
        try:
            if out.suffix.lower() == ".png":
                im.save(tmp, format="PNG")
            elif out.suffix.lower() in {".jpg", ".jpeg"}:
                im.convert("RGB").save(tmp, format="JPEG", quality=92)
            else:
                im.save(tmp, format="WEBP", quality=92)
            os.replace(tmp, out)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise

    size_mb = out.stat().st_size / 1e6
    return {"path": paths.rel(out), "width": w, "height": h, "mb": round(size_mb, 2)}


def render_asset_png(html: str, filename: str, width: int = 1920, height: int = 1080) -> dict:
    """Render self-contained HTML/CSS/SVG into a PNG at workspace/assets/<filename>."""
    if not (256 <= width <= 3840 and 256 <= height <= 3840):
        raise ValueError("width and height must be between 256 and 3840")
    safe_name = _safe_asset_name(filename, {".png"})
    out = paths.safe(f"assets/{safe_name}", must_exist=False)
    out.parent.mkdir(parents=True, exist_ok=True)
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

    return {"path": paths.rel(out), "width": width, "height": height}
