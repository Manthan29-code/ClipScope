from starlette.testclient import TestClient
import config
import server


def test_ui_routes_and_safety():
    # Even without index.html/view in config.ROOT, fallback serves ClipScope/workspace/ UI
    client = TestClient(server.mcp.http_app())
    assert client.get("/").status_code == 200
    assert client.get("/view/css/base.css").status_code == 200

    (config.ROOT / "work").mkdir(parents=True, exist_ok=True)
    (config.ROOT / "work" / "tmp_clip.mp4").write_bytes(b"1234")
    (config.ROOT / "memory").mkdir(parents=True, exist_ok=True)
    (config.ROOT / "memory" / "note.md").write_text("read-only note", encoding="utf-8")

    ov = client.get("/api/overview")
    assert ov.status_code == 200
    data = ov.json()
    assert "timeline" in data and "jobs" in data and "memory" in data

    # Memory is read-only
    assert client.post("/api/delete", json={"path": "memory/note.md"}).status_code == 403

    # Single file delete works
    assert client.post("/api/delete", json={"path": "work/tmp_clip.mp4"}).status_code == 200
    assert not (config.ROOT / "work" / "tmp_clip.mp4").exists()

    # Double confirm required for clear_work
    assert client.post("/api/clear_work", json={"confirm1": True, "confirm2": "NOPE"}).status_code == 400
    (config.ROOT / "work" / "a.txt").write_text("x", encoding="utf-8")
    assert client.post("/api/clear_work", json={"confirm1": True, "confirm2": "DELETE"}).status_code == 200
    assert list((config.ROOT / "work").iterdir()) == []

    # Upload to skills preserves subfolder
    up = client.post(
        "/api/upload",
        data={"folder": "skills", "rel_paths": "my-skill/SKILL.md"},
        files={"files": ("SKILL.md", b"# My Skill", "text/markdown")},
    )
    assert up.status_code == 200
    assert (config.ROOT / "skills" / "my-skill" / "SKILL.md").read_text(encoding="utf-8") == "# My Skill"
