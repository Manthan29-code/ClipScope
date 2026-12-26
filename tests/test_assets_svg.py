from unittest.mock import patch
import pytest
import config
from tools import assets, inspect, timeline


def test_fetch_svg_sanitizes_and_records():
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><script>alert(1)</script><circle cx="32" cy="32" r="20" fill="#6366f1"/></svg>'

    class FakeResp:
        def read(self, _n=-1):
            return svg_bytes
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]), \
         patch("urllib.request.urlopen", return_value=FakeResp()):
        res = assets.fetch_asset("https://example.com/icon.svg", "indigo_circle.svg", description="Indigo circle icon")

    assert res["path"] == "assets/svg/indigo_circle.svg"
    saved = (config.ROOT / "assets" / "svg" / "indigo_circle.svg").read_text(encoding="utf-8")
    assert "<script" not in saved.lower()
    assert "#6366f1" in saved
    assert any(m["path"] == "assets/svg/indigo_circle.svg" for m in inspect.list_media("assets"))

    state = timeline.get_project_state()
    assert state["assets_index"]["assets/svg/indigo_circle.svg"]["description"] == "Indigo circle icon"


def test_save_edit_and_rename_svg():
    res = assets.save_svg('<svg width="100" height="100"><rect fill="#000000" width="100" height="100"/></svg>',
                          "box.svg", description="Black box")
    assert res["path"] == "assets/svg/box.svg"

    edited = assets.edit_svg("assets/svg/box.svg", {"#000000": "#38bdf8"}, description="Cyan box")
    assert edited["path"] == "assets/svg/box.svg"
    assert "#38bdf8" in (config.ROOT / "assets" / "svg" / "box.svg").read_text(encoding="utf-8")

    renamed = assets.rename_asset("assets/svg/box.svg", "cyan_box.svg")
    assert renamed == {"old_path": "assets/svg/box.svg", "path": "assets/svg/cyan_box.svg"}
    assert not (config.ROOT / "assets" / "svg" / "box.svg").exists()
    assert (config.ROOT / "assets" / "svg" / "cyan_box.svg").exists()

    idx = assets.get_assets_index()
    assert "assets/svg/box.svg" not in idx
    assert idx["assets/svg/cyan_box.svg"]["description"] == "Cyan box"


def test_save_svg_rejects_non_svg():
    with pytest.raises(ValueError):
        assets.save_svg("<div>not svg</div>", "bad.svg")


def test_asset_subfolders():
    r1 = assets.save_svg('<svg width="10" height="10"></svg>', "logo.svg", subfolder="svg")
    assert r1["path"] == "assets/svg/logo.svg"
    r2 = assets.save_svg('<svg width="10" height="10"></svg>', "auto_icon.svg", subfolder="auto")
    assert r2["path"] == "assets/svg/auto_icon.svg"
    with pytest.raises(ValueError):
        assets.save_svg('<svg width="10" height="10"></svg>', "bad.svg", subfolder="../escape")


def test_view_frame_svg_and_concurrent_index():
    from concurrent.futures import ThreadPoolExecutor
    assets.save_svg('<svg width="100" height="100"><circle cx="50" cy="50" r="40" fill="#22d3ee"/></svg>', "prev.svg")
    img = inspect.view_frame("assets/svg/prev.svg")
    assert len(img) == 2 and img[1].type == "image" and img[1].data

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(assets._record_asset, f"assets/png/p{i}.png", "image", f"item {i}") for i in range(8)]
        for f in futs:
            f.result()
    assert len(assets._load_index_raw()) >= 8
