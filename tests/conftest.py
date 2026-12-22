import json
import subprocess
import pytest
import config


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    """Every test gets a temp workspace with a 10s test video and a 2s tone."""
    monkeypatch.setattr(config, "ROOT", tmp_path.resolve())
    for name, src in [("raw.mp4", "testsrc2=s=1280x720:r=25:d=10"), ("tone.mp3", "sine=f=440:d=2")]:
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", src, str(tmp_path / name)], check=True)
    (tmp_path / "tone.words.json").write_text(json.dumps([{"word": "hello", "start": 0.1, "end": 0.9}]))
