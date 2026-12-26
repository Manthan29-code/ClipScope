import pytest
import server
from tools import animation, assets, audio_analysis, edit, glb, graphics, subtitles, timeline


def test_consolidated_tool_count():
    assert len(server.TOOLS) == 24


def test_apply_overlay_handles_srt_and_png():
    subtitles.generate_subtitles([{"path": "tone.mp3", "start": 0.5}], "s.srt")
    edit.trim_and_speed_clip("raw.mp4", 0, 4, "a.mp4")
    res = graphics.apply_overlay("a.mp4", "s.srt", "subbed.mp4")
    assert res["path"] == "subbed.mp4"


def test_update_scene_delete_and_clear():
    timeline.update_scene("s01", {"video": "raw.mp4", "start": 0, "end": 2, "text": "Hi"})
    assert timeline.update_scene("s01", delete=True) == {"deleted": "s01", "existed": True}
    timeline.update_scene("s02", {"video": "raw.mp4", "start": 0, "end": 2, "text": "Hi"})
    assert timeline.update_scene(clear=True) == {"status": "cleared", "scenes": {}}


def test_manage_asset_and_glb_tool_validation():
    res = assets.manage_asset("save_svg", "t.svg", content='<svg width="10" height="10"></svg>')
    assert res["path"] == "assets/svg/t.svg"
    with pytest.raises(ValueError):
        glb.glb_tool("bad", "raw.mp4")
    with pytest.raises(ValueError):
        animation.render_scene("unknown", "Intro", {}, "out.mp4")
    pace = audio_analysis.analyze_audio("raw.mp4", transcribe=False)
    assert pace["has_audio"] is False


def test_batch_update_scene_and_dry_run():
    res = timeline.update_scene(clear=True, scenes={
        "s01": {"video": "raw.mp4", "text": "Short test."},
        "s02": {"video": "raw.mp4", "start": 0, "end": 1, "text": " ".join(["word"] * 25)},
    })
    assert res["scenes"]["s01"]["start"] == 0.0
    assert res["scenes"]["s01"]["end"] > 0

    rep = timeline.render_timeline(name="test_dry", dry_run=True)
    assert rep["valid"] is True
    assert rep["errors"] == []
    assert any("s02" in w for w in rep["warnings"])
    assert rep["total_clip_duration_sec"] > 0
    assert rep["estimated_speech_duration_sec"] > 0

    timeline.update_scene("s01", {"zoom": {"x": 100, "y": 100, "factor": 1.5, "start": 0, "end": 999}})
    bad = timeline.render_timeline(name="test_dry", dry_run=True)
    assert bad["valid"] is False
    assert any("zoom" in e for e in bad["errors"])


def test_get_job_status_wait_sec(monkeypatch):
    from core import jobs
    calls = {"n": 0}

    def fake_status(job_id):
        calls["n"] += 1
        return {"job_id": job_id, "status": "done" if calls["n"] >= 2 else "running"}

    monkeypatch.setattr(jobs, "status", fake_status)
    monkeypatch.setattr(timeline.time, "sleep", lambda _: None)
    st = timeline.get_job_status("j1", wait_sec=5)
    assert st["status"] == "done"
    assert calls["n"] == 2


def test_contact_sheet_audio_and_qa():
    from tools import inspect
    res = inspect.contact_sheet("raw.mp4", include_audio=True, qa_check=True)
    for k in ("path", "width", "height", "fps", "duration", "has_audio", "frames", "scene_changes_sec", "timeline_ocr", "audio", "qa"):
        assert k in res
    assert res["qa"]["has_clipping"] is False
    assert isinstance(res["qa"]["black_frames"], list)
