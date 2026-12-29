import base64
import io
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from PIL import Image as Pil, ImageChops, ImageDraw
from mcp.types import ImageContent, TextContent
import config
from core import ffmpeg, paths

REMOTION = Path(__file__).resolve().parents[1] / "remotion"
_OCR_ENGINE = None


def _get_ocr():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _OCR_ENGINE = RapidOCR()
        except ImportError:
            _OCR_ENGINE = False
    return _OCR_ENGINE or None


def _ocr_image(img_path: Path, max_items: int = 25) -> list[dict]:
    ocr = _get_ocr()
    if ocr is None:
        return []
    result, _ = ocr(str(img_path))
    if not result:
        return []
    items = []
    for box, text, conf in result[:max_items]:
        if float(conf) < 0.45 or not str(text).strip():
            continue
        cx = int(round(sum(pt[0] for pt in box) / 4))
        cy = int(round(sum(pt[1] for pt in box) / 4))
        items.append({"text": str(text).strip(), "x": cx, "y": cy})
    return items


def _detect_scene_changes(src: Path, threshold: float = 0.25) -> list[float]:
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-i", str(src),
         "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"],
        capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120,
    )
    times = [round(float(m.group(1)), 1) for m in re.finditer(r"pts_time:([0-9.]+)", r.stderr)]
    return times[:30]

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
    if (end_sec - start_sec) * fps >= 1:
        ffmpeg.run(["-ss", start_sec, "-t", end_sec - start_sec, "-i", src,
                    "-vf", f"fps={fps}", out / "f_%03d.jpg"])
    frames = list(out.glob("f_*.jpg"))
    if not frames:
        ffmpeg.run(["-ss", start_sec, "-i", src, "-frames:v", "1", out / "f_001.jpg"])
        frames = list(out.glob("f_*.jpg"))
    return {"folder": paths.rel(out), "frames": len(frames)}


def _run_qa_checks(src: Path, has_audio: bool) -> dict:
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-i", str(src),
           "-vf", "fps=2,scale=320:-2,blackdetect=d=1.5:pix_th=0.10"]
    if has_audio:
        cmd += ["-af", "volumedetect"]
    else:
        cmd += ["-an"]
    cmd += ["-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
    black_frames = [
        {"start": round(float(m.group(1)), 2), "end": round(float(m.group(2)), 2), "duration": round(float(m.group(3)), 2)}
        for m in re.finditer(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)", r.stderr)
    ]
    mean_m = re.search(r"mean_volume:\s*([-0-9.]+)\s*dB", r.stderr)
    max_m = re.search(r"max_volume:\s*([-0-9.]+)\s*dB", r.stderr)
    audio_mean_db = round(float(mean_m.group(1)), 1) if mean_m else None
    audio_max_db = round(float(max_m.group(1)), 1) if max_m else None
    return {
        "black_frames": black_frames,
        "audio_mean_db": audio_mean_db,
        "audio_max_db": audio_max_db,
        "has_clipping": bool(has_audio and audio_max_db is not None and audio_max_db >= -0.5),
    }


def contact_sheet(video_path: str, start_sec: float = 0, end_sec: float | None = None,
                  include_audio: bool = False, qa_check: bool = False) -> dict:
    """Save one 4x4 grid of timestamped frames to work/ and return media info, scene changes, OCR, and optional audio/QA."""
    src = paths.safe(video_path)
    info = ffmpeg.probe(src)
    end = end_sec if end_sec is not None else info["duration"]
    step = (end - start_sec) / 16
    sheet = Pil.new("RGB", (1600, 900), "black")
    draw = ImageDraw.Draw(sheet)
    count = 0
    timeline_ocr = []
    gray_frames = []
    edge_hits = {"left": 0, "right": 0, "top": 0, "bottom": 0}
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(16):
            t, f = start_sec + step * (i + 0.5), Path(tmp) / f"{i}.jpg"
            _grab(src, t, f, 400)
            if not f.exists():
                continue
            count += 1
            ocr_texts = [item["text"] for item in _ocr_image(f, max_items=8)]
            if ocr_texts:
                timeline_ocr.append({"t": round(t, 1), "text": ocr_texts})
            im = Pil.open(f)
            if qa_check:
                gray_frames.append(im.convert("L").resize((160, 90)))
                g = gray_frames[-1]
                px = g.tobytes()
                w, h = g.size
                bg_luma = sorted(px)[len(px) // 2]
                bw, bh = max(2, int(w * 0.02)), max(2, int(h * 0.02))
                def _hit(coords):
                    non_bg = sum(1 for x, y in coords if abs(px[y * w + x] - bg_luma) > 28)
                    return non_bg > max(3, int(len(coords) * 0.05))
                if _hit([(x, y) for y in range(h) for x in range(bw)]): edge_hits["left"] += 1
                if _hit([(x, y) for y in range(h) for x in range(w - bw, w)]): edge_hits["right"] += 1
                if _hit([(x, y) for y in range(bh) for x in range(w)]): edge_hits["top"] += 1
                if _hit([(x, y) for y in range(h - bh, h) for x in range(w) if x < w * 0.2 or x > w * 0.8]): edge_hits["bottom"] += 1
            im.thumbnail((400, 225))
            x, y = (i % 4) * 400, (i // 4) * 225
            sheet.paste(im, (x, y))
            draw.rectangle([x, y, x + 62, y + 18], fill="black")
            draw.text((x + 4, y + 3), f"{t:.1f}s", fill="yellow")
    out = paths.safe(f"work/contact_{src.stem}.jpg", must_exist=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, "JPEG", quality=85)
    result = {
        "path": paths.rel(out),
        "width": info["width"],
        "height": info["height"],
        "fps": info["fps"],
        "duration": info["duration"],
        "has_audio": info["has_audio"],
        "frames": count,
        "scene_changes_sec": _detect_scene_changes(src),
        "timeline_ocr": timeline_ocr,
    }
    if include_audio:
        from tools import audio_analysis
        a_res = audio_analysis.analyze_audio(video_path, transcribe=True)
        result["audio"] = {
            k: a_res[k]
            for k in ("speech_ratio", "silences", "language", "text", "segments")
            if k in a_res
        }
    if qa_check:
        qa = _run_qa_checks(src, info["has_audio"])
        if len(gray_frames) >= 2:
            diffs = []
            for a, b in zip(gray_frames, gray_frames[1:]):
                d_bytes = ImageChops.difference(a, b).tobytes()
                diffs.append((sum(d_bytes) / len(d_bytes)) / 255.0 * 100.0)
            motion_pct = round(sum(diffs) / len(diffs), 2)
        else:
            motion_pct = 0.0
        qa["motion_pct"] = motion_pct
        qa["is_static"] = motion_pct < 0.2
        clipped = [e for e, hits in edge_hits.items() if hits >= 2]
        qa["clipped_edges"] = clipped
        qa["all_visible"] = len(clipped) == 0
        result["qa"] = qa
    return result


def view_frame(image_path: str) -> list:
    """Show one image (png/jpg/webp/svg) to the model, including OCR text and (x, y) coordinates."""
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
            ocr_items = _ocr_image(pp, max_items=30)
            return [
                TextContent(type="text", text=json.dumps({"path": rel_p, "width": 1280, "height": 720, "ocr": ocr_items})),
                ImageContent(type="image", data=base64.b64encode(raw).decode("ascii"), mimeType="image/png"),
            ]
    ocr_items = _ocr_image(src, max_items=30)
    im = Pil.open(src).convert("RGB")
    orig_w, orig_h = im.size
    im.thumbnail((1280, 1280))
    w, h = im.size
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    raw = buf.getvalue()
    return [
        TextContent(type="text", text=json.dumps({
            "path": rel_p, "width": w, "height": h,
            "orig_width": orig_w, "orig_height": orig_h, "ocr": ocr_items,
        })),
        ImageContent(type="image", data=base64.b64encode(raw).decode("ascii"), mimeType="image/jpeg"),
    ]
