import pytest
from tools import graphics


def test_preset_and_fallback():
    comp, payload = graphics._motion_props("BulletList", {"title": "Hi", "items": ["A"]}, 4)
    assert comp == "BulletList"
    assert payload["durationSec"] == 4

    comp, payload = graphics._motion_props("CustomPromptScene", {"title": "Demo", "subtitle": "Sub"}, 5)
    assert comp == "MotionScene"
    assert payload["blocks"][0]["text"] == "Demo"

    comp, payload = graphics._motion_props("MotionScene", {"bgColor": "#112233", "blocks": [{"type": "badge", "text": "NEW"}]}, 3)
    assert comp == "MotionScene"
    assert payload["bgColor"] == "#112233"


def test_rejects_bad_color_or_duration():
    with pytest.raises(ValueError):
        graphics._motion_props("MotionScene", {"bgColor": "red"}, 3)
    with pytest.raises(ValueError):
        graphics.render_motion_graphic("Intro", {"title": "Hi"}, 20, "bad.mp4")
