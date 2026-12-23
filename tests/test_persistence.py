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
