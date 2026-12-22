import json
import config
from tools import timeline


def test_timeline_zoom_and_overlay():
    for i in range(2):
        (config.ROOT / f"v{i}.mp3").write_bytes((config.ROOT / "tone.mp3").read_bytes())
        (config.ROOT / f"v{i}.words.json").write_text(json.dumps([{"word": "hi", "start": 0, "end": 1}]))
    scenes = [
        {"video": "raw.mp4", "start": 0, "end": 3,
         "zoom": {"start": 0.5, "end": 2.0, "x": 960, "y": 540, "factor": 1.8}},
        {"video": "raw.mp4", "start": 3, "end": 5,
         "overlay": {"title": "Step 2", "subtitle": "Zoomed & overlaid", "badge": "PRO", "start": 0.2, "end": 2.2}},
    ]
    voices = [{"path": f"v{i}.mp3", "duration": 2.0} for i in range(2)]
    out = timeline.build("demo10", scenes, voices, "work/demo10_abc123", None, True)
    assert abs(out["duration"] - 4.9) < 0.2
