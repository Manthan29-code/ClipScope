from unittest.mock import patch
import pytest
import config
from tools import animation, assets, glb, inspect


def test_fetch_glb_into_models_and_reference():
    with pytest.raises(ValueError):
        assets.fetch_asset("https://example.com/bad.glb", "bad.glb", folder="outside")

    class BadResp:
        def read(self, _n=-1):
            return b"NOT_A_GLB"
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    class GoodGlbResp:
        def read(self, _n=-1):
            return b"glTF\x02\x00\x00\x00\x0c\x00\x00\x00"
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]):
        with patch("urllib.request.urlopen", return_value=BadResp()):
            with pytest.raises(ValueError):
                assets.fetch_asset("https://example.com/a.glb", "a.glb", folder="reference")
        with patch("urllib.request.urlopen", return_value=GoodGlbResp()):
            res = assets.fetch_asset("https://example.com/a.glb", "server.glb", folder="reference")
    assert res["path"] == "reference/server.glb"
    assert (config.ROOT / "reference" / "server.glb").exists()


def test_custom_3d_render(monkeypatch):
    monkeypatch.setenv("REMOTION_GL", "swangle")
    out = config.ROOT / "custom3d.mp4"
    props = {
        "title": "Prompt 3D Scene",
        "bg": "#0b1020",
        "camera": {"from": [0, 1.4, 7.0], "to": [1.0, 1.6, 6.2]},
        "objects": [
            {"type": "box", "position": [-2, 0, 0], "color": "#6366f1", "spin": 0.6},
            {"type": "sphere", "position": [2, 0, 0], "color": "#22d3ee", "bob": 0.2},
            {"type": "label", "position": [0, 1.6, 0], "text": "API -> DB"},
        ],
        "packets": [{"from": [-1.4, 0, 0], "to": [1.4, 0, 0], "color": "#38bdf8"}],
    }
    res = animation.build_3d_scene("Custom3D", props, 3, out)
    assert res["path"] == "custom3d.mp4"
    info = inspect.get_media_info("custom3d.mp4")
    assert info["duration"] == pytest.approx(3.0, abs=0.25)


def test_glb_validation():
    with pytest.raises(ValueError):
        glb.inspect_glb("raw.mp4")
    with pytest.raises(ValueError):
        glb.edit_glb("raw.mp4", "out.glb")
