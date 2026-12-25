from io import BytesIO
from unittest.mock import patch
import pytest
from PIL import Image
import config
from tools import animation, assets, inspect


def test_fetch_asset_security_and_convert():
    for bad in ["file:///c:/windows/win.ini", "http://127.0.0.1/a.png", "http://localhost:8000/a.png"]:
        with pytest.raises(ValueError):
            assets.fetch_asset(bad, "a.png")
    with pytest.raises(ValueError):
        assets.fetch_asset("https://example.com/a.png", "../evil.png")

    buf = BytesIO()
    Image.new("RGB", (64, 48), (10, 20, 30)).save(buf, format="JPEG")
    jpg_bytes = buf.getvalue()

    class FakeResp:
        def read(self, _n=-1):
            return jpg_bytes
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]), \
         patch("urllib.request.urlopen", return_value=FakeResp()):
        res = assets.fetch_asset("https://example.com/pic.jpg", "sample.png")
    assert res["path"] == "assets/png/sample.png"
    assert res["width"] == 64 and res["height"] == 48
    with Image.open(config.ROOT / "assets" / "png" / "sample.png") as im:
        assert im.format == "PNG"


def test_render_asset_png():
    html = """<!doctype html>
    <html><body style="margin:0;width:1080px;height:1920px;background:#0f172a;color:#fff;
    display:flex;align-items:center;justify-content:center;font-family:sans-serif;font-size:64px;">
    ClipScope UI Mockup</body></html>"""
    res = assets.render_asset_png(html, "test_ui.png", width=1080, height=1920)
    assert res == {"path": "assets/png/test_ui.png", "width": 1080, "height": 1920}
    with Image.open(config.ROOT / "assets" / "png" / "test_ui.png") as im:
        assert im.size == (1080, 1920)


def test_render_3d_scene_server_rack(monkeypatch):
    monkeypatch.setenv("REMOTION_GL", "swangle")
    out = config.ROOT / "rack.mp4"
    res = animation.build_3d_scene("ServerRack3D", {"nodes": 3, "title": "API Cluster"}, 3, out)
    assert res["path"] == "rack.mp4"
    info = inspect.get_media_info("rack.mp4")
    assert info["duration"] == pytest.approx(3.0, abs=0.25)
    assert info["width"] == 1920 and info["height"] == 1080
