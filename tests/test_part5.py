import json
import config
from tools import timeline


def test_timeline_build():
    for i in range(2):
        (config.ROOT / f"v{i}.mp3").write_bytes((config.ROOT / "tone.mp3").read_bytes())
        (config.ROOT / f"v{i}.words.json").write_text(json.dumps([{"word": "hi", "start": 0, "end": 1}]))
    scenes = [{"video": "raw.mp4", "start": 0, "end": 3}, {"video": "raw.mp4", "start": 3, "end": 5}]
    voices = [{"path": f"v{i}.mp3", "duration": 2.0} for i in range(2)]
    out = timeline.build("demo", scenes, voices, "work/demo_abc123", None, True)
    assert abs(out["duration"] - 4.9) < 0.2          # 2.7 + 2.7 - 0.5
