import pytest
from core import paths
from tools import inspect


def test_guard():
    for bad in ["../x.mp4", "/etc/passwd"]:
        with pytest.raises(ValueError):
            paths.safe(bad, must_exist=False)


def test_inspect():
    assert round(inspect.get_media_info("raw.mp4")["duration"]) == 10
    sheet = inspect.contact_sheet("raw.mp4")
    assert sheet["frames"] > 0 and inspect.view_frame(sheet["path"]).data
    assert inspect.extract_frames("raw.mp4", 0, 3, 1, "frames")["frames"] == 3
    assert inspect.view_frame("frames/f_001.jpg").data
