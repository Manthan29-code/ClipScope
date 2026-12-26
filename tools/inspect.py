import base64
import io
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from PIL import Image as Pil, ImageDraw
from mcp.types import ImageContent, TextContent
import config
from core import ffmpeg, paths

REMOTION = Path(__file__).resolve().parents[1] / "remotion"

MEDIA = {".mp4", ".mov", ".mkv", ".mp3", ".wav", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".glb", ".gltf"}


def list_media(directory: str = ".") -> list[dict]:
    """List media files inside a workspace folder."""
    base = paths.safe(directory, must_exist=False)
    if not base.exists():
        return []
    return [{"path": paths.rel(p), "mb": round(p.stat().st_size / 1e6, 2)}
            for p in sorted(base.rglob("*"))
            if p.suffix.lower() in MEDIA and p.resolve().is_relative_to(config.ROOT)][:100]


def get_media_info(file_path: str) -> dict:
    """Duration, resolution, fps and whether there is audio."""
    return ffmpeg.probe(paths.safe(file_path))


def _grab(src: Path, t: float, out: Path, width: int) -> None:
    ffmpeg.run(["-ss", t, "-i", src, "-frames:v", "1", "-vf", f"scale={width}:-2", out])


def extract_frames(video_path: str, start_sec: float, end_sec: float, fps: float, out_dir: str) -> dict:
    """Save numbered jpg frames from a time range."""
    src, out = paths.safe(video_path), paths.safe(out_dir, must_exist=False)
    if not (0 < fps <= 5 and 0 <= start_sec < end_sec and (end_sec - start_sec) * fps <= 200):
        raise ValueError("Use fps <= 5 and at most 200 frames")
    out.mkdir(parents=True, exist_ok=True)
    ffmpeg.run(["-ss", start_sec, "-t", end_sec - start_sec, "-i", src,
                "-vf", f"fps={fps}", out / "f_%03d.jpg"])
    return {"folder": paths.rel(out), "frames": len(list(out.glob("f_*.jpg")))}


def contact_sheet(video_path: str, start_sec: float = 0, end_sec: float | None = None) -> dict:
    """Save one 4x4 grid of timestamped frames to work/ and return its path (inspect with view_frame)."""
    src = paths.safe(video_path)
    end = end_sec or ffmpeg.probe(src)["duration"]
    step = (end - start_sec) / 16
    sheet = Pil.new("RGB", (1600, 900), "black")
    draw = ImageDraw.Draw(sheet)
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(16):
            t, f = start_sec + step * (i + 0.5), Path(tmp) / f"{i}.jpg"
            _grab(src, t, f, 400)
            if not f.exists():
                continue
            count += 1
            im = Pil.open(f)
            im.thumbnail((400, 225))
            x, y = (i % 4) * 400, (i // 4) * 225
            sheet.paste(im, (x, y))
            draw.rectangle([x, y, x + 62, y + 18], fill="black")
            draw.text((x + 4, y + 3), f"{t:.1f}s", fill="yellow")
    out = paths.safe(f"work/contact_{src.stem}.jpg", must_exist=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, "JPEG", quality=85)
    return {"path": paths.rel(out), "duration": round(end, 2), "frames": count}


def view_frame(image_path: str) -> list:
    """Show one image (png/jpg/webp/svg, resized to 1280px wide) to the model."""
    src = paths.safe(image_path)
    rel_p = paths.rel(src)
    if src.suffix.lower() == ".svg":
        svg_text = src.read_text(encoding="utf-8", errors="replace")
        html = (
            "<!doctype html><html><body style='margin:0;width:1280px;height:720px;"
            "background:#0f121c;display:flex;align-items:center;justify-content:center;'>"
            f"{svg_text}</body></html>"
        )
        node = shutil.which("node") or "node"
        with tempfile.TemporaryDirectory() as tmp:
            hp, pp = Path(tmp) / "v.html", Path(tmp) / "v.png"
            hp.write_text(html, encoding="utf-8")
            r = subprocess.run(
                [node, str(REMOTION / "render_html.js"), str(hp), str(pp), "1280", "720"],
                cwd=REMOTION, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
            )
            if r.returncode or not pp.exists():
                raise RuntimeError(r.stderr[-400:] or "Failed to preview SVG")
            raw = pp.read_bytes()
            return [
                TextContent(type="text", text=json.dumps({"path": rel_p, "width": 1280, "height": 720})),
                ImageContent(type="image", data=base64.b64encode(raw).decode("ascii"), mimeType="image/png"),
            ]
    im = Pil.open(src).convert("RGB")
    im.thumbnail((1280, 1280))
    w, h = im.size
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    raw = buf.getvalue()
    return [
        TextContent(type="text", text=json.dumps({"path": rel_p, "width": w, "height": h})),
        ImageContent(type="image", data=base64.b64encode(raw).decode("ascii"), mimeType="image/jpeg"),
    ]
