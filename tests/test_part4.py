from tools import edit, subtitles, graphics


def test_subtitles_overlay():
    subtitles.generate_subtitles([{"path": "tone.mp3", "start": 1.0}], "s.srt")
    edit.trim_and_speed_clip("raw.mp4", 0, 6, "a.mp4")
    subtitles.burn_subtitles("a.mp4", "s.srt", "sub.mp4")
    graphics.create_overlay_png("Step 1", "o.png", badge_text="NEW")
    assert graphics.apply_overlay("sub.mp4", "o.png", "ov.mp4", 1, 3)["path"] == "ov.mp4"
