import pytest
import server
from tools import animation, assets, audio_analysis, edit, glb, graphics, subtitles, timeline


def test_consolidated_tool_count():
    assert len(server.TOOLS) == 27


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
    assert "motion_pct" in res["qa"] and isinstance(res["qa"]["is_static"], bool)
    assert isinstance(res["qa"]["clipped_edges"], list) and isinstance(res["qa"]["all_visible"], bool)


def test_motion_scene_keyframed_shapes():
    from core import ffmpeg, paths
    res = animation.render_scene(
        engine="remotion",
        template="MotionScene",
        props={
            "bgColor": "#0b0e17",
            "title": "Pythagoras, by rearrangement",
            "shapes": [
                {
                    "type": "polygon",
                    "points": [[0, 0], [180, 0], [0, 120]],
                    "fill": "#2dd4bf",
                    "animate": [
                        {"t": 0.0, "x": 300, "y": 400, "rot": 0, "opacity": 1},
                        {"t": 1.5, "x": 900, "y": 400, "rot": 90, "opacity": 1},
                    ],
                },
                {
                    "type": "text",
                    "text": "a²",
                    "fontSize": 64,
                    "fill": "#facc15",
                    "x": 960,
                    "y": 540,
                    "animate": [
                        {"t": 0.0, "opacity": 0},
                        {"t": 1.0, "opacity": 0},
                        {"t": 1.8, "opacity": 1},
                    ],
                },
            ],
        },
        duration_sec=2.0,
        out_mp4="work/shapes_test.mp4",
    )
    for _ in range(3):
        st = timeline.get_job_status(res["job_id"], wait_sec=30)
        if st["status"] not in ("queued", "running"):
            break
    assert st["status"] == "done", st
    info = ffmpeg.probe(paths.safe("work/shapes_test.mp4"))
    assert info["width"] == 1920 and info["height"] == 1080
    assert abs(info["duration"] - 2.0) < 0.2


def test_custom3d_keyframes():
    from core import ffmpeg, paths
    res = animation.render_scene(
        engine="3d",
        template="Custom3D",
        props={
            "bg": "#0b1020",
            "title": "3D Keyframes",
            "objects": [
                {
                    "type": "box",
                    "color": "#38bdf8",
                    "animate": [
                        {"t": 0.0, "position": [-2, 0, 0], "rotation": [0, 0, 0], "scale": 0.8},
                        {"t": 1.8, "position": [2, 0.5, 0], "rotation": [0, 1.57, 0], "scale": 1.2},
                    ],
                },
                {
                    "type": "label",
                    "text": "Target",
                    "position": [2, 1.8, 0],
                    "animate": [
                        {"t": 0.0, "opacity": 0},
                        {"t": 1.5, "opacity": 1},
                    ],
                },
            ],
        },
        duration_sec=2.0,
        out_mp4="work/custom3d_kf.mp4",
    )
    for _ in range(3):
        st = timeline.get_job_status(res["job_id"], wait_sec=30)
        if st["status"] not in ("queued", "running"):
            break
    assert st["status"] == "done", st
    info = ffmpeg.probe(paths.safe("work/custom3d_kf.mp4"))
    assert info["width"] == 1920 and info["height"] == 1080
    assert abs(info["duration"] - 2.0) < 0.2


def test_extract_frames_short_window_and_dry_run_speech_warning():
    from tools import inspect
    fr = inspect.extract_frames("raw.mp4", 0.4, 0.8, 1.0, "work/short_win")
    assert fr["frames"] >= 1

    timeline.update_scene(clear=True, scenes={
        "s01": {"video": "raw.mp4", "start": 0, "end": 1.5, "text": "one two three four five"},
    })
    rep = timeline.render_timeline("warn_test", dry_run=True)
    assert rep["valid"] is True
    assert any("s01" in w for w in rep["warnings"])


def test_custom3d_and_system_design_validation():
    with pytest.raises(ValueError, match="keyframes"):
        animation.render_scene(
            engine="3d", template="Custom3D",
            props={"objects": [{"type": "box", "animate": {"rotZ": 1}}]},
            duration_sec=3.0, out_mp4="work/bad_3d.mp4",
        )
    with pytest.raises(ValueError, match="unknown keys.*pos"):
        animation.render_scene(
            engine="3d", template="Custom3D",
            props={"objects": [{"type": "box", "animate": [{"t": 0, "pos": [0, 0, 0]}]}]},
            duration_sec=3.0, out_mp4="work/bad_3d_key.mp4",
        )
    with pytest.raises(ValueError, match="unknown keys.*panX"):
        animation.render_scene(
            engine="3d", template="Custom3D",
            props={"camera": {"panX": 2}},
            duration_sec=3.0, out_mp4="work/bad_cam.mp4",
        )
    with pytest.raises(ValueError, match="SystemDesign invalid.*col.*Expected"):
        animation.render_scene(
            engine="manim", template="SystemDesign",
            props={"nodes": [{"id": "app"}], "flow": [{"label": "Read"}]},
            duration_sec=4.0, out_mp4="work/bad_sys.mp4",
        )


def test_manim_flowchart_honors_duration_sec():
    from core import ffmpeg, paths
    res = animation.render_scene(
        engine="manim", template="Flowchart",
        props={"steps": ["Step A", "Step B", "Step C"]},
        duration_sec=8.0, quality="low", out_mp4="work/flow_8s.mp4",
    )
    for _ in range(3):
        st = timeline.get_job_status(res["job_id"], wait_sec=30)
        if st["status"] not in ("queued", "running"):
            break
    assert st["status"] == "done", st
    info = ffmpeg.probe(paths.safe("work/flow_8s.mp4"))
    assert info["duration"] >= 7.5


def test_describe_template_batch_poll_and_projected_duration(monkeypatch):
    from core import jobs
    all_t = animation.describe_template()
    assert set(all_t["engines"]) == {"remotion", "manim", "3d"}
    c3d = animation.describe_template("3d", "Custom3D")
    assert "objects" in c3d["optional"] and "autoFit" in c3d["optional"] and "example_props" in c3d
    glb_doc = animation.describe_template("3d", "GlbShowcase")
    assert "explode" in glb_doc["optional"]

    wide_props = {"objects": [{"type": "label", "text": "1. Single Sine (1f)", "position": [-5.5, 0, 0]}]}
    assert animation._check_custom3d_framing(wide_props, 4.0) == []
    assert any("left" in w for w in animation._check_custom3d_framing({**wide_props, "autoFit": False}, 4.0))

    with pytest.raises(ValueError, match="unknown keys.*pos"):
        animation.render_scene(
            engine="3d", template="Custom3D",
            props={"objects": [{"type": "box", "pos": [1, 0, 0]}]},
            duration_sec=3.0, out_mp4="work/bad_pos.mp4",
        )

    calls = {"n": 0}
    def fake_status(jid):
        calls["n"] += 1
        return {"job_id": jid, "status": "done" if calls["n"] >= 3 else "running"}
    monkeypatch.setattr(jobs, "status", fake_status)
    monkeypatch.setattr(timeline.time, "sleep", lambda _: None)
    batch = timeline.get_job_status(job_ids=["j1", "j2"], wait_sec=5)
    assert set(batch) == {"j1", "j2"}
    assert batch["j1"]["status"] == "done" and batch["j2"]["status"] == "done"

    timeline.update_scene(clear=True, scenes={
        "s01": {"video": "raw.mp4", "start": 0, "end": 1.5, "text": "one two three four five"},
    })
    rep = timeline.render_timeline("proj_test", dry_run=True)
    assert "projected_final_duration_sec" in rep
    assert any("s01" in w for w in rep["warnings"])


def test_motion_scene_inline_svg_animation():
    from tools import inspect
    svg = (
        '<svg viewBox="0 0 800 400" xmlns="http://www.w3.org/2000/svg">'
        '<style>@keyframes slide { from { transform: translateX(0px); } to { transform: translateX(500px); } } '
        '.box { animation: slide 2s linear forwards; }</style>'
        '<rect width="800" height="400" fill="#0b0e17"/>'
        '<rect class="box" x="40" y="120" width="160" height="160" rx="20" fill="#38bdf8"/>'
        '</svg>'
    )
    saved = assets.manage_asset("save_svg", "anim_box.svg", content=svg)
    res = animation.render_scene(
        engine="remotion",
        template="MotionScene",
        props={"bgColor": "#0b0e17", "blocks": [{"type": "image", "src": saved["path"]}]},
        duration_sec=2.0,
        out_mp4="work/svg_anim.mp4",
    )
    for _ in range(3):
        st = timeline.get_job_status(res["job_id"], wait_sec=30)
        if st["status"] not in ("queued", "running"):
            break
    assert st["status"] == "done", st
    qa = inspect.contact_sheet("work/svg_anim.mp4", qa_check=True)["qa"]
    assert qa["is_static"] is False and qa["motion_pct"] > 0.2


def test_workspace_skills_discovery_and_sandbox():
    import config
    from tools import skills
    sdir = config.ROOT / "skills" / "math-proofs"
    (sdir / "references").mkdir(parents=True, exist_ok=True)
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "SKILL.md").write_text("---\nname: math-proofs\ndescription: Animate geometry proofs\n---\nUse MotionScene shapes.\n", encoding="utf-8")
    (sdir / "references" / "guide.md").write_text("Triangles guide", encoding="utf-8")
    (sdir / "scripts" / "calc.py").write_text("print(1)", encoding="utf-8")

    listing = skills.get_skill()["skills"]
    assert any(s["folder"] == "math-proofs" and "geometry" in s["description"] for s in listing)
    loaded = skills.get_skill("math-proofs")
    assert "Use MotionScene shapes." in loaded["content"]
    assert loaded["references"] == ["references/guide.md"]
    assert loaded["scripts"] == ["scripts/calc.py"]
    assert skills.get_skill("math-proofs", "references/guide.md")["content"] == "Triangles guide"
    assert "math-proofs" in skills.summary_line()

    with pytest.raises(ValueError):
        skills.get_skill("../outside")
    with pytest.raises(ValueError):
        skills.get_skill("math-proofs", "../../server.py")


def test_workspace_memory_crud_and_sandbox():
    from tools import memory
    w = memory.manage_memory("write", "3d/custom3d.md", content="Use position, not pos.", summary="Custom3D keyframe keys", tags=["3d"])
    assert w["path"] == "3d/custom3d.md"
    a = memory.manage_memory("append", "3d/custom3d.md", content="Use rotation, not rot.")
    assert "rotation" in memory.manage_memory("read", "3d/custom3d.md")["content"]

    listing = memory.manage_memory("list")
    assert "3d/custom3d.md" in listing["index"]
    assert listing["index"]["3d/custom3d.md"]["summary"] == "Custom3D keyframe keys"

    mv = memory.manage_memory("move", "3d/custom3d.md", new_path="lessons/custom3d_fix.md")
    assert mv == {"status": "moved", "from": "3d/custom3d.md", "to": "lessons/custom3d_fix.md"}
    assert "lessons/custom3d_fix.md" in memory.manage_memory("list")["index"]
    assert "lessons/custom3d_fix.md" in memory.summary_line()

    dl = memory.manage_memory("delete", "lessons")
    assert dl["status"] == "deleted"
    assert memory.manage_memory("list")["index"] == {}

    with pytest.raises(ValueError):
        memory.manage_memory("write", "../escape.txt", content="bad")
    with pytest.raises(ValueError):
        memory.manage_memory("read", "index.json")


def test_png_overlay_hindi_estimate_and_overwrite(monkeypatch):
    from PIL import Image
    import config
    from tools import graphics

    hud = config.ROOT / "work" / "hud.png"
    hud.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (1920, 1080), (0, 0, 0, 0)).save(hud)

    up = timeline.update_scene(clear=True, scenes={
        "s01": {"video": "raw.mp4", "text": "नमस्ते दुनिया यह एक परीक्षण है।", "voice": "hi-IN-MadhurNeural", "overlay": "work/hud.png"},
    })
    assert up["scenes"]["s01"]["overlay"] == {"path": "work/hud.png"}
    rep = timeline.render_timeline("hindi_hud", dry_run=True)
    assert rep["valid"] is True
    assert rep["estimated_speech_duration_sec"] >= 2.8

    # Overwrite=True allows reusing an existing path in work/
    (config.ROOT / "work" / "reuse.mp4").write_bytes(b"old")
    with pytest.raises(ValueError, match="already exists"):
        graphics.render_motion_graphic("Intro", {"title": "Hi"}, 18, "work/reuse.mp4")
    monkeypatch.setattr("core.jobs.start", lambda *a, **kw: "mock_jid")
    ok = graphics.render_motion_graphic("Intro", {"title": "Hi"}, 18, "work/reuse.mp4", overwrite=True)
    assert ok["job_id"] == "mock_jid"
