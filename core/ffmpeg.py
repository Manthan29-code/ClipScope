import json
import math
import os
import subprocess
from pathlib import Path
import config

ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
       "-r", str(config.FPS), "-c:a", "aac", "-b:a", "192k", "-ar", str(config.RATE), "-ac", "2"]


def run(args: list, cwd: Path | None = None, timeout: int = 600) -> None:
    """Run ffmpeg with an argument list (never a shell string) and atomic output."""
    out = args[-1] if args and isinstance(args[-1], Path) and "%" not in args[-1].name else None
    tmp = out.with_name(f".tmp_{out.name}") if out else None
    cmd_args = [*args[:-1], tmp] if tmp else args
    try:
        r = subprocess.run(
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *map(str, cmd_args)],
            cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout,
        )
        if r.returncode:
            raise RuntimeError(r.stderr[-800:])    # short error, not the full log
        if tmp is not None:
            if not tmp.exists() or tmp.stat().st_size == 0:
                raise RuntimeError(f"ffmpeg produced empty output: {out.name}")
            os.replace(tmp, out)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"ffmpeg timed out after {timeout}s") from exc
    except Exception:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        raise


def probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL)
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    return {"duration": float(d["format"].get("duration", 0)),
            "width": v and v["width"], "height": v and v["height"],
            "fps": v and v["r_frame_rate"],
            "has_audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def on_frame(seconds: float) -> float:
    """Round up to a whole video frame so audio and video stay aligned."""
    return math.ceil(seconds * config.FPS - 1e-6) / config.FPS


FIT = (f"scale={config.W}:{config.H}:force_original_aspect_ratio=decrease,"
       f"pad={config.W}:{config.H}:(ow-iw)/2:(oh-ih)/2,setsar=1")
