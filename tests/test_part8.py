import pytest
from tools import animation


def test_3d_rejects_bad_input():
    with pytest.raises(ValueError):
        animation.render_3d_showcase("PhoneRotate", "raw.mp4", 5, "a.mp4")   # not an image
    with pytest.raises(ValueError):
        animation.render_3d_showcase("PhoneRotate", "../x.png", 5, "a.mp4")  # outside workspace
