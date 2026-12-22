import pytest
from tools import edit, voice


def test_mix_and_mux():
    voice.mix_audio_timeline(6, [{"path": "tone.mp3", "start": 1.0}], "m.wav", bgm_path="tone.mp3")
    edit.trim_and_speed_clip("raw.mp4", 0, 6, "a.mp4")
    out = edit.mux_final_video("a.mp4", "m.wav", "out/f.mp4")
    assert out["duration"] == pytest.approx(6, abs=0.1)
