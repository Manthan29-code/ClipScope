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


def _normalize_scene_bounds(scene: dict) -> None:
    if scene.get("start") is None:
        scene["start"] = 0.0
    if scene.get("end") is None and scene.get("video"):
        vp = paths.safe(str(scene["video"]), must_exist=False)
        if vp.exists():
            try:
                scene["end"] = round(ffmpeg.probe(vp)["duration"], 3)
            except Exception:
                pass
    if isinstance(scene.get("overlay"), str):
        scene["overlay"] = {"path": scene["overlay"]}


def _validate_scene_dict(scene_id: str, changes: dict) -> None:
    if not (_NAME_RE.match(scene_id) and set(changes) <= KEYS):
        raise ValueError(f"scene_id must be alphanumeric/_/-; allowed keys: {sorted(KEYS)}")


def update_scene(scene_id: str = "", changes: dict | None = None,
                 delete: bool = False, clear: bool = False,
                 scenes: dict[str, dict] | None = None) -> dict:
    """Add/update one or more scenes, delete one (delete=True), or clear timeline.json (clear=True).

    Pass `scenes={scene_id: changes, ...}` to upsert multiple scenes atomically (optionally with `clear=True`),
    or pass `scene_id` + `changes` for a single scene.
    - `overlay` (dict or str, optional): {"path": "assets/png/hud.png", "start", "end"} for full-frame PNG, OR {"title", "subtitle", "badge", "start", "end"} for lower-third banner.
    `start` defaults to 0.0 and `end` defaults to the full video duration when omitted.
    """
    with _TL_LOCK:
        if scenes is not None:
            for sid, ch in scenes.items():
                _validate_scene_dict(sid, ch or {})
            data = {"scenes": {}} if clear else _load()
            for sid, ch in scenes.items():
                scene = data["scenes"].setdefault(sid, {})
                scene.update(ch or {})
                _normalize_scene_bounds(scene)
            _save(data)
            return {"scenes": data["scenes"]}
        if clear:
            return clear_timeline()
        if delete:
            if not scene_id:
                raise ValueError("scene_id is required when delete=True")
            return delete_scene(scene_id)
        changes = changes or {}
        _validate_scene_dict(scene_id, changes)
        data = _load()
        scene = data["scenes"].setdefault(scene_id, {})
        scene.update(changes)
        _normalize_scene_bounds(scene)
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


def build_with_tts(name: str, scenes: list[dict], work: str, bgm_path: str | None,
                   burn: bool, sync_to_tts: bool = False) -> dict:
    jobs.set_current_stage("tts")
    voices = asyncio.run(_voice_all(scenes, work))
    return build(name, scenes, voices, work, bgm_path, burn, sync_to_tts=sync_to_tts)


def _rate_multiplier(rate: str | None) -> float:
    if not rate:
        return 1.0
    m = re.match(r"^\s*([+-]?\d+(?:\.\d+)?)\s*%\s*$", str(rate))
    return max(0.25, 1.0 + float(m.group(1)) / 100.0) if m else 1.0


def _preflight_validate(items: list[tuple[str, dict]]) -> dict:
    errors, warnings, scene_reports = [], [], []
    total_clip_dur, total_speech_dur = 0.0, 0.0
    for sid, s in items:
        text = str(s.get("text", "")).strip()
        if not text:
            errors.append(f"{sid}: empty text")
        try:
            vid_path = paths.safe(str(s.get("video", "")))
            clip_dur = ffmpeg.probe(vid_path)["duration"]
        except (ValueError, RuntimeError, OSError) as e:
            errors.append(f"{sid}: {e}")
            continue

        s_start = float(s["start"]) if s.get("start") is not None else 0.0
        s_end = float(s["end"]) if s.get("end") is not None else clip_dur
        if not (0.0 <= s_start < s_end <= clip_dur + 0.05):
            errors.append(f"{sid}: start/end ({s_start}..{s_end}) out of bounds for clip duration {clip_dur:.2f}s")
            continue

        trimmed_dur = s_end - s_start
        if z := s.get("zoom"):
            if not all(k in z for k in ("x", "y", "factor")):
                errors.append(f"{sid}: zoom requires x, y, factor")
            else:
                if float(z["factor"]) < 1.0:
                    errors.append(f"{sid}: zoom factor ({z['factor']}) must be >= 1.0")
                z_start = float(z.get("start", 0.0))
                z_end = float(z.get("end", trimmed_dur))
                if not (0.0 <= z_start < z_end <= trimmed_dur + 0.05):
                    errors.append(f"{sid}: zoom ({z_start}..{z_end}) exceeds trimmed scene length {trimmed_dur:.2f}s")

        if ov := s.get("overlay"):
            if isinstance(ov, str):
                ov = {"path": ov}
            if not isinstance(ov, dict):
                errors.append(f"{sid}: overlay must be a dict or image path string")
            else:
                if ov.get("path"):
                    try:
                        paths.safe(str(ov["path"]))
                    except ValueError as e:
                        errors.append(f"{sid}: overlay {e}")
                elif not str(ov.get("title", "")).strip():
                    errors.append(f"{sid}: overlay requires either 'path' (PNG) or non-empty 'title'")
                ov_start = float(ov.get("start", 0.0))
                ov_end = float(ov.get("end", trimmed_dur))
                if not (0.0 <= ov_start < ov_end <= trimmed_dur + 0.05):
                    errors.append(f"{sid}: overlay ({ov_start}..{ov_end}) exceeds trimmed scene length {trimmed_dur:.2f}s")

        words = len(text.split())
        is_hindi = bool(re.search(r"[\u0900-\u097F]", text)) or str(s.get("voice", "")).startswith("hi-")
        base_sec = max(words / 2.0, len(text) / 11.5) if is_hindi else (words / 2.5)
        est_speech = base_sec / _rate_multiplier(s.get("rate"))
        if est_speech > trimmed_dur:
            warnings.append(
                f"{sid}: estimated speech ({est_speech:.1f}s) exceeds clip ({trimmed_dur:.1f}s)"
            )
        total_clip_dur += trimmed_dur
        total_speech_dur += est_speech
        scene_reports.append({
            "scene_id": sid,
            "video": s.get("video"),
            "start": round(s_start, 3),
            "end": round(s_end, 3),
            "clip_duration_sec": round(trimmed_dur, 2),
            "estimated_speech_sec": round(est_speech, 2),
        })

    projected = sum(max(r["clip_duration_sec"], r["estimated_speech_sec"]) for r in scene_reports)
    if len(scene_reports) > 1:
        projected = max(0.0, projected - (len(scene_reports) - 1) * TRANS)
    return {
        "valid": len(errors) == 0,
        "total_clip_duration_sec": round(total_clip_dur, 2),
        "estimated_speech_duration_sec": round(total_speech_dur, 2),
        "projected_final_duration_sec": round(projected, 2),
        "scenes": scene_reports,
        "errors": errors,
        "warnings": warnings,
    }


def render_timeline(name: str, bgm_path: str | None = None, burn: bool = True,
                    dry_run: bool = False, sync_to_tts: bool = False) -> dict:
    """Queue TTS + full video render in the background, or validate first with dry_run=True.
    Set sync_to_tts=True to freeze-pad short clips to match actual TTS duration without stretching video."""
    items = sorted(_load()["scenes"].items())
    if not _NAME_RE.match(name) or len(items) < 1:
        if dry_run:
            return {
                "valid": False, "total_clip_duration_sec": 0.0, "estimated_speech_duration_sec": 0.0,
                "projected_final_duration_sec": 0.0, "scenes": [],
                "errors": ["Give a valid name (letters, numbers, _ or -) and add scenes first"],
                "warnings": [],
            }
        raise ValueError("Give a valid name (letters, numbers, _ or -) and add scenes first")
    report = _preflight_validate(items)
    if dry_run:
        return report
    if not report["valid"]:
        raise ValueError("Invalid scenes in timeline.json: " + "; ".join(report["errors"]))
    scenes = [s for _, s in items]
    work = f"work/{name}_{uuid.uuid4().hex[:6]}"
    res = {"job_id": jobs.start(build_with_tts, name, scenes, work, bgm_path, burn, sync_to_tts)}
    if report["warnings"]:
        res["warnings"] = report["warnings"]
    return res


def build(name, scenes, voices, work, bgm_path, burn, sync_to_tts: bool = False) -> dict:
    clips, schedule, start = [], [], 0.0
    for i, (s, v) in enumerate(zip(scenes, voices)):
        jobs.set_current_stage(f"encode_c{i}")
        target = ffmpeg.on_frame(v["duration"] + TRANS + 0.2)   # pad > transition
        s_start = float(s["start"]) if s.get("start") is not None else 0.0
        s_end = float(s["end"]) if s.get("end") is not None else ffmpeg.probe(paths.safe(s["video"]))["duration"]
        kw = {"freeze_pad": True} if sync_to_tts else {}
        c = edit.trim_and_speed_clip(s["video"], s_start, s_end, f"{work}/c{i}.mp4",
                                     target_duration=target, **kw)
        clip_path, clip_dur = c["path"], c["duration"]
        if z := s.get("zoom"):
            z_start = max(0.0, z.get("start", 0.0))
            z_end = min(z.get("end", clip_dur), clip_dur)
            clip_path = edit.zoom_focus(clip_path, z_start, z_end, z["x"], z["y"], z["factor"],
                                        f"{work}/z{i}.mp4")["path"]
        if ov := s.get("overlay"):
            if isinstance(ov, str):
                ov = {"path": ov}
            png = ov["path"] if ov.get("path") else graphics.create_overlay_png(
                ov["title"], f"{work}/ov{i}.png", ov.get("subtitle", ""), ov.get("badge", "")
            )["path"]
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


def get_job_status(job_id: str = "", wait_sec: float = 0.0,
                   job_ids: list[str] | None = None) -> dict:
    """Check one (job_id) or many (job_ids) background renders. Set wait_sec (0-30s) to wait for completion."""
    wait_sec = max(0.0, min(30.0, float(wait_sec)))
    deadline = time.monotonic() + wait_sec
    if job_ids is not None:
        ids = [str(j) for j in job_ids if j]
        statuses = {j: jobs.status(j) for j in ids}
        while wait_sec > 0.0 and any(s.get("status") in ("queued", "running") for s in statuses.values()):
            rem = deadline - time.monotonic()
            if rem <= 0.0:
                break
            time.sleep(min(1.5, rem))
            statuses = {j: jobs.status(j) for j in ids}
        return statuses
    st = jobs.status(job_id)
    if wait_sec <= 0.0 or st.get("status") not in ("queued", "running"):
        return st
    while time.monotonic() < deadline:
        time.sleep(min(1.5, max(0.0, deadline - time.monotonic())))
        st = jobs.status(job_id)
        if st.get("status") not in ("queued", "running"):
            return st
    return st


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
