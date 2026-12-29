import json
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import config
from core import ffmpeg, jobs, paths
from tools import subtitles as _subtitles


def _font(size: int):
    try:
        return ImageFont.truetype(config.FONT, size)
    except OSError:
        return ImageFont.load_default(size)


def create_overlay_png(title: str, out_png: str, subtitle: str = "", badge_text: str = "") -> dict:
    """Transparent 1920x1080 lower-third banner."""
    out = paths.new_file(out_png)
    im = Image.new("RGBA", (config.W, config.H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([80, 830, 1200, 1010], radius=24, fill=(15, 18, 28, 225))
    d.text((120, 855), title[:40], font=_font(56), fill="white")
    d.text((120, 940), subtitle[:65], font=_font(34), fill=(180, 190, 210))
    if badge_text:
        d.rounded_rectangle([80, 750, 340, 815], radius=16, fill=(79, 70, 229, 255))
        d.text((105, 762), badge_text[:14], font=_font(32), fill="white")
    im.save(out)
    return {"path": paths.rel(out)}


def apply_overlay(video_path: str, overlay_path: str, out_mp4: str,
                  start_sec: float = 0, end_sec: float = 9999) -> dict:
    """Apply a transparent PNG overlay (between start_sec and end_sec) or burn an .srt subtitle file."""
    src = paths.safe(overlay_path)
    if src.suffix.lower() == ".srt":
        return _subtitles.burn_subtitles(video_path, overlay_path, out_mp4)
    v, out = paths.safe(video_path), paths.new_file(out_mp4)
    ffmpeg.run(["-i", v, "-i", src, "-filter_complex",
                f"[0:v][1:v]overlay=0:0:enable='between(t,{start_sec},{end_sec})'[o]",
                "-map", "[o]", "-map", "0:a?", *ffmpeg.ENC, out])
    return {"path": paths.rel(out)}


REMOTION = Path(__file__).resolve().parents[1] / "remotion"
TEMPLATES = {"Intro", "Outro", "FeatureCard", "BulletList", "StatCounter",
             "SplitCompare", "CodeBlock", "CallToAction"}     # must match ids in Root.tsx
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _motion_props(template: str, props: dict, duration_sec: float) -> tuple[str, dict]:
    """Use preset template if found; otherwise fall back to general MotionScene JSON."""
    for key in ("bgColor", "accentColor"):
        if key in props and not _HEX.match(str(props[key])):
            raise ValueError(f"{key} must be a 6-digit hex color like #0f121c")
    if template in TEMPLATES:
        return template, {**props, "durationSec": duration_sec}
    blocks = props.get("blocks")
    if not blocks:
        if props.get("shapes") and not props.get("title") and not props.get("subtitle"):
            blocks = []
        else:
            blocks = [{"type": "heading", "text": str(props.get("title", template))}]
            if props.get("subtitle"):
                blocks.append({"type": "subtitle", "text": str(props["subtitle"])})
    return "MotionScene", {**props, "blocks": blocks, "durationSec": duration_sec}


def build_motion_graphic(comp_id: str, payload: dict, duration_sec: float, out: Path) -> dict:
    raw = out.with_name(out.stem + "_raw.mp4")
    pf = out.with_suffix(".props.json")
    staged: list[Path] = []
    try:
        if blocks := payload.get("blocks"):
            public = REMOTION / "public"
            public.mkdir(exist_ok=True)
            new_blocks = []
            for b in blocks:
                item = {**b}
                if item.get("type") == "image" and (src_rel := item.get("src")):
                    src = paths.safe(src_rel)
                    dest = public / f"mg_{uuid.uuid4().hex[:8]}{src.suffix.lower()}"
                    shutil.copy(src, dest)
                    staged.append(dest)
                    item["src"] = dest.name
                new_blocks.append(item)
            payload["blocks"] = new_blocks
        pf.write_text(json.dumps(payload), encoding="utf-8")
        npx = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
        r = subprocess.run([npx, "remotion", "render", "src/index.ts",
                            comp_id, str(raw), f"--props={pf}"], cwd=REMOTION,
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=900)
        if r.returncode:
            raise RuntimeError(r.stderr[-800:])
        # add a silent track and normalize, so it can be joined with other clips
        ffmpeg.run(["-i", raw, "-f", "lavfi", "-i", f"anullsrc=r={config.RATE}:cl=stereo",
                    "-map", "0:v", "-map", "1:a", "-vf", ffmpeg.FIT, "-t", duration_sec, *ffmpeg.ENC, out])
    finally:
        for p in staged:
            p.unlink(missing_ok=True)
        raw.unlink(missing_ok=True)
    return {"path": paths.rel(out), "duration": duration_sec}


def render_motion_graphic(template: str, props: dict, duration_sec: float, out_mp4: str,
                          overwrite: bool = False) -> dict:
    """Queue a Remotion preset or general MotionScene JSON render in the background. Returns a job_id."""
    if not 1 <= duration_sec <= 30:
        raise ValueError("duration_sec must be between 1 and 30")
    comp_id, payload = _motion_props(template, props, duration_sec)
    if blocks := payload.get("blocks"):
        for b in blocks:
            if b.get("type") == "image" and (src_rel := b.get("src")):
                paths.safe(src_rel)
    return {"job_id": jobs.start(build_motion_graphic, comp_id, payload, duration_sec,
                                 paths.new_file(out_mp4, overwrite=overwrite))}
