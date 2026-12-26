import json
import config
from core import jobs, paths
from tools import timeline


def test_jobs_persistence_and_recovery():
    (config.ROOT / "jobs.json").write_text(json.dumps({
        "old123": {"job_id": "old123", "name": "build", "status": "running", "stage": "encode_c0", "started_at": 1.0}
    }), encoding="utf-8")
    jobs.recover_stale()
    st = jobs.status("old123")
    assert st["status"] == "failed"
    assert "interrupted" in st["error"]


def test_zero_byte_cleanup():
    p = config.ROOT / "work" / "empty.mp4"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"")
    reused = paths.new_file("work/empty.mp4")
    assert reused == p.resolve()
    assert not p.exists()


def test_get_project_state():
    timeline.update_scene("s01", {"video": "raw.mp4", "start": 0, "end": 2, "text": "Hi"})
    (config.ROOT / "out").mkdir(exist_ok=True)
    (config.ROOT / "out" / "demo.mp4").write_bytes(b"1234")
    (config.ROOT / "work").mkdir(exist_ok=True)
    (config.ROOT / "work" / "zero.mp4").write_bytes(b"")

    state = timeline.get_project_state()
    assert "s01" in state["scenes"]
    assert [f["path"] for f in state["out_files"]] == ["out/demo.mp4"]
    assert state["work_files"] == []


def test_delete_clear_and_validate_timeline():
    import pytest
    timeline.update_scene("s01", {"video": "raw.mp4", "start": 0, "end": 2, "text": "Hello"})
    timeline.update_scene("s02", {"video": "missing.mp4", "start": 0, "end": 2, "text": ""})
    with pytest.raises(ValueError, match="s02"):
        timeline.render_timeline("bad_run")

    assert timeline.delete_scene("s02") == {"deleted": "s02", "existed": True}
    assert timeline.delete_scene("s02") == {"deleted": "s02", "existed": False}
    assert timeline.clear_timeline() == {"status": "cleared", "scenes": {}}


def test_build_defaults_start_and_end(monkeypatch):
    from core import ffmpeg
    from tools import edit, voice, subtitles

    (config.ROOT / "raw.mp4").write_bytes(b"fake")
    called = {}

    def fake_probe(p):
        return {"duration": 5.5, "width": 1920, "height": 1080, "fps": 30.0, "has_audio": False}

    def fake_trim(video, start, end, out, target_duration=None):
        called["args"] = (video, start, end)
        out_p = config.ROOT / out
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_bytes(b"fake")
        return {"path": out, "duration": 3.0}

    monkeypatch.setattr(ffmpeg, "probe", fake_probe)
    monkeypatch.setattr(edit, "trim_and_speed_clip", fake_trim)
    monkeypatch.setattr(voice, "mix_audio_timeline", lambda *a, **kw: {"path": "work/t/master.wav"})
    monkeypatch.setattr(subtitles, "generate_subtitles", lambda *a, **kw: {"path": "work/t/subs.srt"})
    monkeypatch.setattr(edit, "mux_final_video", lambda v, a, o: {"path": o, "duration": 3.0})

    res = timeline.build(
        "demo",
        [{"video": "raw.mp4", "text": "Hello"}],
        [{"path": "work/t/v0.mp3", "duration": 2.0}],
        "work/t_123456",
        None,
        False,
    )
    assert called["args"] == ("raw.mp4", 0.0, 5.5)
    assert res["path"] == "out/demo_123456.mp4"
