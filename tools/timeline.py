import asyncio
import json
import os
import re
import threading
import time
import uuid
from core import ffmpeg, jobs, paths
from tools import edit, voice, subtitles, graphics, assets

FILE, TRANS = "timeline.json", 0.5
KEYS = {"video", "start", "end", "text", "voice", "rate", "zoom", "overlay"}
_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_TL_LOCK = threading.Lock()


def _load() -> dict:
    p = paths.safe(FILE, must_exist=False)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"scenes": {}}


def _save(data: dict) -> None:
    p = paths.safe(FILE, must_exist=False)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".tmp_{uuid.uuid4().hex[:6]}_timeline.json")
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


def update_scene(scene_id: str = "", changes: dict | None = None,
                 delete: bool = False, clear: bool = False) -> dict:
    """Add/update a scene, delete one (delete=True), or clear all scenes (clear=True) in timeline.json.

    Allowed `changes` keys:
      - `video` (str, required): workspace-relative clip path (e.g. "work/intro.mp4")
      - `text` (str, required): narration text for TTS & subtitles
      - `start` (float, optional, default 0): trim start time in seconds
      - `end` (float, optional, default full clip duration): trim end time in seconds
      - `voice` (str, optional): edge-tts voice name
      - `rate` (str, optional): edge-tts speaking rate (e.g. "+10%")
      - `zoom` (dict, optional): {"x", "y", "factor", "start", "end"}
      - `overlay` (dict, optional): {"title", "subtitle", "badge", "start", "end"}
    """
    with _TL_LOCK:
        if clear:
            return clear_timeline()
        if delete:
            if not scene_id:
                raise ValueError("scene_id is required when delete=True")
            return delete_scene(scene_id)
        changes = changes or {}
        if not (_NAME_RE.match(scene_id) and set(changes) <= KEYS):
            raise ValueError(f"scene_id must be alphanumeric/_/-; allowed keys: {sorted(KEYS)}")
        data = _load()
        scene = data["scenes"].setdefault(scene_id, {})
        scene.update(changes)
        _save(data)
        return {scene_id: scene}


def delete_scene(scene_id: str) -> dict:
    """Remove a single scene from timeline.json."""
    data = _load()
    removed = data["scenes"].pop(scene_id, None)
    _save(data)
    return {"deleted": scene_id, "existed": removed is not None}


def clear_timeline() -> dict:
    """Remove all scenes from timeline.json so a new project starts clean."""
    _save({"scenes": {}})
    return {"status": "cleared", "scenes": {}}


async def _voice_all(scenes: list[dict], work: str) -> list[dict]:
    voices = []
    for i, s in enumerate(scenes):          # 1. audio first: it decides the lengths
        opts = {k: s[k] for k in ("voice", "rate") if k in s}
        voices.append(await voice.generate_tts(s["text"], f"{work}/v{i}.mp3", **opts))
    return voices


def build_with_tts(name: str, scenes: list[dict], work: str, bgm_path: str | None, burn: bool) -> dict:
    jobs.set_current_stage("tts")
    voices = asyncio.run(_voice_all(scenes, work))
    return build(name, scenes, voices, work, bgm_path, burn)


def render_timeline(name: str, bgm_path: str | None = None, burn: bool = True) -> dict:
    """Queue TTS + full video render in the background. Returns a job_id immediately."""
    items = sorted(_load()["scenes"].items())
    if not _NAME_RE.match(name) or len(items) < 1:
        raise ValueError("Give a valid name (letters, numbers, _ or -) and add scenes first")
    bad = []
    for sid, s in items:
        if not str(s.get("text", "")).strip():
            bad.append(f"{sid}: empty text")
            continue
        try:
            paths.safe(str(s.get("video", "")))
            s_start = float(s["start"]) if s.get("start") is not None else 0.0
            if s_start < 0:
                bad.append(f"{sid}: start must be >= 0")
            elif s.get("end") is not None and s_start >= float(s["end"]):
                bad.append(f"{sid}: start ({s_start}) must be < end ({s['end']})")
        except ValueError as e:
            bad.append(f"{sid}: {e}")
    if bad:
        raise ValueError("Invalid scenes in timeline.json: " + "; ".join(bad))
    scenes = [s for _, s in items]
    work = f"work/{name}_{uuid.uuid4().hex[:6]}"
    return {"job_id": jobs.start(build_with_tts, name, scenes, work, bgm_path, burn)}


def build(name, scenes, voices, work, bgm_path, burn) -> dict:
    clips, schedule, start = [], [], 0.0
    for i, (s, v) in enumerate(zip(scenes, voices)):
        jobs.set_current_stage(f"encode_c{i}")
        target = ffmpeg.on_frame(v["duration"] + TRANS + 0.2)   # pad > transition
        s_start = float(s["start"]) if s.get("start") is not None else 0.0
        s_end = float(s["end"]) if s.get("end") is not None else ffmpeg.probe(paths.safe(s["video"]))["duration"]
        c = edit.trim_and_speed_clip(s["video"], s_start, s_end, f"{work}/c{i}.mp4",
                                     target_duration=target)
        clip_path, clip_dur = c["path"], c["duration"]
        if z := s.get("zoom"):
            z_start = max(0.0, z.get("start", 0.0))
            z_end = min(z.get("end", clip_dur), clip_dur)
            clip_path = edit.zoom_focus(clip_path, z_start, z_end, z["x"], z["y"], z["factor"],
                                        f"{work}/z{i}.mp4")["path"]
        if ov := s.get("overlay"):
            png = graphics.create_overlay_png(ov["title"], f"{work}/ov{i}.png",
                                            ov.get("subtitle", ""), ov.get("badge", ""))["path"]
            clip_path = graphics.apply_overlay(clip_path, png, f"{work}/o{i}.mp4",
                                               ov.get("start", 0), ov.get("end", clip_dur))["path"]
        clips.append(clip_path)
        schedule.append({"path": v["path"], "start": start})
        start += clip_dur - TRANS                               # same overlap as xfade
    if len(clips) > 1:
        jobs.set_current_stage("concat")
        video = edit.concat_with_transitions(clips, f"{work}/joined.mp4", duration=TRANS)["path"]
    else:
        video = clips[0]
    total = ffmpeg.probe(paths.safe(video))["duration"]
    jobs.set_current_stage("mix_audio")
    audio = voice.mix_audio_timeline(total, schedule, f"{work}/master.wav", bgm_path)["path"]
    jobs.set_current_stage("subtitles")
    srt = subtitles.generate_subtitles(schedule, f"{work}/subs.srt")["path"]
    if burn:
        jobs.set_current_stage("burn_subtitles")
        video = subtitles.burn_subtitles(video, srt, f"{work}/subbed.mp4")["path"]
    jobs.set_current_stage("mux")
    final = edit.mux_final_video(video, audio, f"out/{name}_{work[-6:]}.mp4")
    return {**final, "subtitles": srt}


def get_job_status(job_id: str) -> dict:
    """Check a background render."""
    return jobs.status(job_id)


def _list_nonzero(folder: str) -> list[dict]:
    base = paths.safe(folder, must_exist=False)
    if not base.exists():
        return []
    return [
        {"path": paths.rel(p), "mb": round(p.stat().st_size / 1e6, 2)}
        for p in sorted(base.rglob("*"))
        if p.is_file() and p.stat().st_size > 0 and not p.name.startswith(".tmp_")
    ][:100]


def get_project_state() -> dict:
    """Return saved timeline.json scenes, recent background jobs, remembered assets, and valid work/out files."""
    return {
        "scenes": _load().get("scenes", {}),
        "jobs": jobs.recent(10),
        "assets_index": assets.get_assets_index(),
        "work_files": _list_nonzero("work"),
        "out_files": _list_nonzero("out"),
    }
