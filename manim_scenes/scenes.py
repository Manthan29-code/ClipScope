"""Fixed Manim templates. Data comes from a JSON file; no code from the model is run.
Uses Text only, so LaTeX is not needed."""
import json
import os
from pathlib import Path
from manim import *

DATA = json.loads(Path(os.environ["SCENE_DATA"]).read_text(encoding="utf-8"))


def _wait_target(scene: Scene) -> None:
    target = DATA.get("duration_sec")
    if target:
        rem = float(target) - float(scene.renderer.time)
        if rem > 0.05:
            scene.wait(rem)
            return
    scene.wait()


class BubbleSort(Scene):
    def construct(self):
        vals = DATA["values"]
        w, top = 11 / len(vals), max(vals)
        bars = []
        for i, v in enumerate(vals):
            r = Rectangle(width=w * 0.8, height=0.3 + 4 * v / top, fill_color=BLUE, fill_opacity=0.9)
            r.move_to([-5.5 + w * (i + 0.5), 0, 0]).align_to([0, -2.5, 0], DOWN)
            bars.append(VGroup(r, Text(str(v), font_size=24).next_to(r, DOWN, buff=0.15)))
        self.add(Text("Bubble Sort", font_size=40).to_edge(UP), *bars)
        for end in range(len(vals) - 1, 0, -1):
            for i in range(end):
                a, b = bars[i], bars[i + 1]
                self.play(a[0].animate.set_fill(YELLOW), b[0].animate.set_fill(YELLOW), run_time=0.15)
                if vals[i] > vals[i + 1]:
                    dx = RIGHT * w
                    self.play(a.animate.shift(dx), b.animate.shift(-dx), run_time=0.3)
                    vals[i], vals[i + 1] = vals[i + 1], vals[i]
                    bars[i], bars[i + 1] = b, a
                self.play(bars[i][0].animate.set_fill(BLUE), bars[i + 1][0].animate.set_fill(BLUE), run_time=0.1)
            self.play(bars[end][0].animate.set_fill(GREEN), run_time=0.15)
        self.play(bars[0][0].animate.set_fill(GREEN))
        _wait_target(self)


def node(label, pos):
    return VGroup(Circle(radius=0.4, color=BLUE, fill_color=BLACK, fill_opacity=1),
                  Text(str(label), font_size=24)).move_to(pos)


class BinaryTree(Scene):
    """Inserts values one by one into a binary search tree."""
    def construct(self):
        self.add(Text("Binary Search Tree", font_size=40).to_edge(UP))
        root = None
        for v in DATA["values"]:
            cur, x, y, step, parent, side = root, 0.0, 2.0, 3.2, None, None
            while cur:
                self.play(Indicate(cur["mob"]), run_time=0.4)
                side = "l" if v < cur["v"] else "r"
                parent, cur = cur, cur[side]
                x += -step if side == "l" else step
                y, step = y - 1.2, step / 2
            item = {"v": v, "l": None, "r": None, "mob": node(v, [x, y, 0])}
            if parent:
                parent[side] = item
                edge = Line(parent["mob"].get_center(), item["mob"].get_center(), buff=0.4)
                self.play(Create(edge), FadeIn(item["mob"]), run_time=0.5)
            else:
                root = item
                self.play(FadeIn(item["mob"]))
        _wait_target(self)


class GraphBFS(Scene):
    """Breadth-first search from the first node."""
    def construct(self):
        names, edges = DATA["nodes"], DATA["edges"]
        n = len(names)
        pos = {k: [3 * np.cos(PI / 2 - TAU * i / n), 2.6 * np.sin(PI / 2 - TAU * i / n) - 0.4, 0]
               for i, k in enumerate(names)}
        lines = {frozenset(e): Line(pos[e[0]], pos[e[1]], color=GREY) for e in edges}
        mobs = {k: node(k, pos[k]) for k in names}
        self.add(Text("Breadth-First Search", font_size=40).to_edge(UP))
        self.play(*map(Create, lines.values()), *map(FadeIn, mobs.values()))
        seen, queue = {names[0]}, [names[0]]
        self.play(mobs[names[0]][0].animate.set_fill(GREEN))
        while queue:
            u = queue.pop(0)
            for a, b in edges:
                v = b if a == u else a if b == u else None
                if v is None or v in seen:
                    continue
                seen.add(v)
                queue.append(v)
                self.play(lines[frozenset((a, b))].animate.set_color(YELLOW), run_time=0.4)
                self.play(mobs[v][0].animate.set_fill(GREEN), run_time=0.3)
        _wait_target(self)


class Flowchart(Scene):
    """Top-to-bottom steps, for processes and architecture."""
    def construct(self):
        boxes = VGroup()
        for s in DATA["steps"]:
            label = Text(s, font_size=26)
            boxes.add(VGroup(RoundedRectangle(width=max(4, label.width + 0.6), height=0.75,
                                              corner_radius=0.15, color=BLUE), label))
        boxes.arrange(DOWN, buff=0.55)
        if boxes.height > 7.2:
            boxes.scale(7.2 / boxes.height)
        self.play(FadeIn(boxes[0]))
        for a, b in zip(boxes, boxes[1:]):
            self.play(GrowArrow(Arrow(a.get_bottom(), b.get_top(), buff=0.05)), run_time=0.4)
            self.play(FadeIn(b, shift=DOWN * 0.2), run_time=0.5)
        _wait_target(self)


COLORS = {"client": BLUE, "service": PURPLE, "database": GREEN, "cache": ORANGE, "queue": YELLOW}


class SystemDesign(Scene):
    """Components on a grid, with requests travelling between them step by step."""
    def construct(self):
        boxes, links = {}, {}
        cols = [n["col"] for n in DATA["nodes"]]
        mid = (min(cols) + max(cols)) / 2          # centre the diagram
        for n in DATA["nodes"]:
            shape = RoundedRectangle(width=2.1, height=1.0, corner_radius=0.2,
                                     color=COLORS[n["type"]], fill_color=BLACK, fill_opacity=1)
            label = Text(n["label"], font_size=24)
            if label.width > 1.9:
                label.scale_to_fit_width(1.9)
            boxes[n["id"]] = VGroup(shape, label).move_to([2.8 * (n["col"] - mid), 1.1 - 1.7 * n["row"], 0])
        for step in DATA["flow"]:
            for a, b in zip(step["path"], step["path"][1:]):
                links.setdefault(frozenset((a, b)), Line(boxes[a].get_center(), boxes[b].get_center(),
                                                         color=GREY, stroke_width=3).set_z_index(-2))
        self.play(FadeIn(Text(DATA["title"], font_size=34).to_edge(UP, buff=0.3)))
        self.play(*map(Create, links.values()), *[FadeIn(b, scale=0.8) for b in boxes.values()])
        caption = None
        for i, step in enumerate(DATA["flow"], 1):
            new = Text(f"{i}. {step['label']}", font_size=24, color=YELLOW).to_edge(UP, buff=0.85)
            self.play(FadeIn(new), *([FadeOut(caption)] if caption else []), run_time=0.4)
            caption = new
            path = step["path"]
            packet = Dot(boxes[path[0]].get_center(), radius=0.14, color=RED).set_z_index(-1)
            self.add(packet)
            for b in path[1:]:
                self.play(packet.animate.move_to(boxes[b].get_center()), run_time=0.8)
                self.play(Indicate(boxes[b], color=WHITE), run_time=0.4)
            self.remove(packet)
            self.wait(0.6)
        _wait_target(self)
