import pytest
from tools import audio_analysis


def test_analyze_audio_pace():
    res_audio = audio_analysis.analyze_audio_pace("tone.mp3")
    assert res_audio["has_audio"] is True
    assert res_audio["duration"] == pytest.approx(2.0, abs=0.2)

    res_video = audio_analysis.analyze_audio_pace("raw.mp4")
    assert res_video["has_audio"] is False
    assert res_video["speech_ratio"] == 0.0


def test_transcribe_validation():
    with pytest.raises(ValueError):
        audio_analysis.transcribe_audio("tone.mp3", model_size="invalid")
    with pytest.raises(ValueError):
        audio_analysis.transcribe_audio("../outside.mp3")
