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
