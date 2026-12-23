import shutil
from pathlib import Path
import pytest
import config
from tools import animation, glb, inspect

REAL_ASSETS = Path(__file__).resolve().parents[1] / "workspace" / "assets"


def _copy_real(name: str):
    src = REAL_ASSETS / name
    if not src.exists():
        pytest.skip(f"Missing real test asset: {src}")
    dest = config.ROOT / "assets" / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dest)


def test_inspect_car_glb():
    _copy_real("car.glb")
    info = glb.inspect_glb("assets/car.glb")
    assert "meshes" in info and len(info["meshes"]) > 0
    assert "nodes" in info


def test_glb_showcase_car_with_road(monkeypatch):
    _copy_real("car.glb")
    monkeypatch.setenv("REMOTION_GL", "swangle")
    out = config.ROOT / "car_road.mp4"
    res = animation.build_3d_scene(
        "GlbShowcase",
        {
            "model": "assets/car.glb",
            "title": "Car Driving",
            "rotation": False,
            "animateMeshes": {"wheel_*": {"axis": "x", "speed": 8}},
            "road": {"enabled": True, "speed": 6, "y": -0.6},
        },
        4,
        out,
    )
    assert res["path"] == "car_road.mp4"
    info = inspect.get_media_info("car_road.mp4")
    assert info["width"] == 1920 and info["height"] == 1080


def test_glb_showcase_human_animation(monkeypatch):
    _copy_real("human.glb")
    monkeypatch.setenv("REMOTION_GL", "swangle")
    out = config.ROOT / "human_anim.mp4"
    res = animation.build_3d_scene(
        "GlbShowcase",
        {
            "model": "assets/human.glb",
            "title": "Character Animation",
            "playAnimation": True,
        },
        4,
        out,
    )
    assert res["path"] == "human_anim.mp4"
    info = inspect.get_media_info("human_anim.mp4")
    assert info["width"] == 1920 and info["height"] == 1080
