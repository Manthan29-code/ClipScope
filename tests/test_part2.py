from tools import edit


def test_edit():
    a = edit.trim_and_speed_clip("raw.mp4", 0, 6, "a.mp4", speed=2)
    b = edit.trim_and_speed_clip("raw.mp4", 6, 8, "b.mp4", target_duration=4)
    assert a["duration"] == 3 and b["duration"] == 4
    j = edit.concat_with_transitions(["a.mp4", "b.mp4"], "j.mp4")
    assert abs(j["duration"] - 6.5) < 0.1            # 3 + 4 - 0.5
    assert edit.zoom_focus("j.mp4", 1, 4, 960, 540, 2, "z.mp4")["duration"] > 6
