import pytest
import config
from tools import animation


def test_bad_data():
    for t, d in [("BubbleSort", {"values": [1]}), ("BinaryTree", {"values": [1, 2, 3, 4, 5]}),
                 ("GraphBFS", {"nodes": ["A", "B"], "edges": [["A", "Z"]]}), ("Other", {})]:
        with pytest.raises(ValueError):
            animation.check_data(t, d)


@pytest.mark.parametrize("template,data", [
    ("BubbleSort", {"values": [3, 1, 2]}),
    ("BinaryTree", {"values": [50, 30, 70]}),
    ("GraphBFS", {"nodes": ["A", "B", "C"], "edges": [["A", "B"], ["B", "C"]]}),
    ("Flowchart", {"steps": ["Upload", "Process", "Export"]}),
    ("SystemDesign", {"nodes": [{"id": "app", "col": 0, "row": 1}, {"id": "db", "col": 2, "row": 1}],
                      "flow": [{"label": "Read", "path": ["app", "db", "app"]}]}),
])
def test_render(template, data):
    out = config.ROOT / f"{template}.mp4"
    assert animation.build_manim(template, animation.check_data(template, data), out, "low")["duration"] > 1
