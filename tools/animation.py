import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
import config
from core import ffmpeg, jobs, paths

BASE = Path(__file__).resolve().parents[1]
QUALITY = {"low": "-ql", "medium": "-qm", "high": "-qh"}


def _nums(d, limit):
    v = d.get("values")
    if not (isinstance(v, list) and 2 <= len(v) <= limit and all(type(x) is int and 0 <= x <= 999 for x in v)):
        raise ValueError(f"values: 2-{limit} whole numbers from 0 to 999")
    return v


def check_data(template: str, d: dict) -> dict:
    """Accept only the fields and sizes each template can draw."""
    if template == "BubbleSort":
        v = _nums(d, 10)
        if max(v) == 0:
            raise ValueError("values cannot all be 0")
        return {"values": v}
    if template == "BinaryTree":
        v = _nums(d, 12)
        depth, tree = 0, {}
        for x in v:                        # deeper than 4 levels goes off screen
            path = ""
            while path in tree:
                path += "l" if x < tree[path] else "r"
            tree[path] = x
            depth = max(depth, len(path))
        if depth > 3:
            raise ValueError("Tree is too deep; use a more balanced order, like 50, 30, 70")
        return {"values": v}
    if template == "GraphBFS":
        n, e = [str(x)[:4] for x in d.get("nodes", [])], d.get("edges", [])
        if not (2 <= len(n) <= 10 and len(set(n)) == len(n)):
            raise ValueError("nodes: 2-10 unique names")
        e = [[str(a)[:4], str(b)[:4]] for a, b in e]
        if not all(a in n and b in n and a != b for a, b in e):
            raise ValueError("each edge must join two different listed nodes")
        return {"nodes": n, "edges": e}
    if template == "Flowchart":
        s = [str(x)[:40] for x in d.get("steps", [])]
        if not (2 <= len(s) <= 7 and all(s)):
            raise ValueError("steps: 2-7 short texts")
        return {"steps": s}
    if template == "SystemDesign":
        nodes, cells = {}, set()
        for n in d.get("nodes", []):
            i, col, row, kind = str(n["id"]), n["col"], n["row"], n.get("type", "service")
            if col not in range(5) or row not in range(3) or (col, row) in cells or i in nodes:
                raise ValueError("each node needs a unique id and its own cell: col 0-4, row 0-2")
            if kind not in {"client", "service", "database", "cache", "queue"}:
                raise ValueError("type: client, service, database, cache or queue")
            cells.add((col, row))
            nodes[i] = {"id": i, "label": str(n.get("label", i))[:18] or i, "type": kind, "col": col, "row": row}
        flow = [{"label": str(s.get("label", ""))[:70] or "Request", "path": [str(x) for x in s["path"]]}
                for s in d.get("flow", [])]
        if not (nodes and 1 <= len(flow) <= 8):
            raise ValueError("give nodes and 1-8 flow steps")
        for s in flow:
            p = s["path"]
            if not (2 <= len(p) <= 6 and all(x in nodes for x in p) and all(a != b for a, b in zip(p, p[1:]))):
                raise ValueError("path: 2-6 listed node ids, no repeats next to each other")
        return {"title": str(d.get("title", "System Design"))[:50] or "System Design",
                "nodes": list(nodes.values()), "flow": flow}
    raise ValueError("template must be BubbleSort, BinaryTree, GraphBFS, Flowchart or SystemDesign")


def build_manim(template: str, data: dict, out: Path, quality: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        pf = Path(tmp) / "data.json"
        pf.write_text(json.dumps(data), encoding="utf-8")
        r = subprocess.run([sys.executable, "-m", "manim", "render", QUALITY[quality], "--disable_caching",
                            "--media_dir", tmp, "-o", "clip", str(BASE / "manim_scenes" / "scenes.py"), template],
                           env={**os.environ, "SCENE_DATA": str(pf)}, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=900)
        if r.returncode:
            raise RuntimeError(r.stderr[-800:])
        raw = next(p for p in Path(tmp).rglob("clip.mp4"))
        ffmpeg.run(["-i", raw, "-f", "lavfi", "-i", f"anullsrc=r={config.RATE}:cl=stereo",
                    "-map", "0:v", "-map", "1:a", "-vf", f"fps={config.FPS},{ffmpeg.FIT}",
                    "-shortest", *ffmpeg.ENC, out])
    return {"path": paths.rel(out), "duration": ffmpeg.probe(out)["duration"]}


def render_manim_animation(template: str, data: dict, out_mp4: str, quality: str = "medium") -> dict:
    """Animate an algorithm, diagram or system design. Returns a job_id.
    BubbleSort {"values":[5,2,8]} | BinaryTree {"values":[50,30,70]} |
    GraphBFS {"nodes":["A","B"],"edges":[["A","B"]]} | Flowchart {"steps":["Upload","Process"]} |
    SystemDesign {"title":"Caching","nodes":[{"id":"app","type":"client","col":0,"row":1},
    {"id":"db","type":"database","col":2,"row":1}],"flow":[{"label":"Read","path":["app","db"]}]}
    (col 0-4, row 0-2; types client, service, database, cache, queue)"""
    data = check_data(template, data)
    if quality not in QUALITY:
        raise ValueError("quality must be low, medium or high")
    return {"job_id": jobs.start(build_manim, template, data, paths.new_file(out_mp4), quality)}


SHOWCASES = {"PhoneRotate", "FloatingScreen"}
REMOTION = BASE / "remotion"


def build_3d(template: str, image: Path, duration_sec: float, out: Path) -> dict:
    public = REMOTION / "public"
    public.mkdir(exist_ok=True)
    shot = public / f"shot_{uuid.uuid4().hex[:8]}{image.suffix.lower()}"
    raw = out.with_name(out.stem + "_raw.mp4")
    pf = out.with_suffix(".props.json")
    shutil.copy(image, shot)               # Remotion can only read from public/
    try:
        pf.write_text(json.dumps({"screenshot": shot.name, "durationSec": duration_sec}), encoding="utf-8")
        npx = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
        r = subprocess.run([npx, "remotion", "render", "src/index.ts", template,
                            str(raw), f"--props={pf}", f"--gl={os.getenv('REMOTION_GL', 'angle')}"],
                           cwd=REMOTION, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=1800)
        if r.returncode:
            raise RuntimeError(r.stderr[-800:])
        ffmpeg.run(["-i", raw, "-f", "lavfi", "-i", f"anullsrc=r={config.RATE}:cl=stereo",
                    "-map", "0:v", "-map", "1:a", "-vf", ffmpeg.FIT, "-t", duration_sec, *ffmpeg.ENC, out])
    finally:
        shot.unlink(missing_ok=True)
        raw.unlink(missing_ok=True)
    return {"path": paths.rel(out), "duration": duration_sec}


def render_3d_showcase(template: str, screenshot: str, duration_sec: float, out_mp4: str) -> dict:
    """3D video of a screenshot: PhoneRotate or FloatingScreen. Returns a job_id."""
    image = paths.safe(screenshot)
    if template not in SHOWCASES or not 2 <= duration_sec <= 10:
        raise ValueError(f"template must be one of {sorted(SHOWCASES)}, duration 2-10s")
    if image.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        raise ValueError("screenshot must be png or jpg")
    return {"job_id": jobs.start(build_3d, template, image, duration_sec, paths.new_file(out_mp4))}


SCENES_3D = {"GlbShowcase", "LaptopShowcase", "ServerRack3D", "FloatingCards3D", "Custom3D"}


def _stage_asset(rel_path: str, allowed_exts: set[str], staged: list[Path]) -> str:
    src = paths.safe(rel_path)
    if src.suffix.lower() not in allowed_exts:
        raise ValueError(f"Unsupported asset extension for {rel_path}; expected {sorted(allowed_exts)}")
    public = REMOTION / "public"
    public.mkdir(exist_ok=True)
    dest = public / f"asset_{uuid.uuid4().hex[:8]}{src.suffix.lower()}"
    shutil.copy(src, dest)
    staged.append(dest)
    return dest.name


def build_3d_scene(template: str, props: dict, duration_sec: float, out: Path) -> dict:
    staged: list[Path] = []
    raw = out.with_name(out.stem + "_raw.mp4")
    pf = out.with_suffix(".props.json")
    try:
        payload = {**props, "durationSec": duration_sec}
        if model := props.get("model"):
            payload["model"] = _stage_asset(model, {".glb", ".gltf"}, staged)
        if shot := props.get("screenshot"):
            payload["screenshot"] = _stage_asset(shot, {".png", ".jpg", ".jpeg", ".webp"}, staged)
        if shots := props.get("screenshots"):
            payload["screenshots"] = [_stage_asset(s, {".png", ".jpg", ".jpeg", ".webp"}, staged) for s in shots[:4]]
        if objs := props.get("objects"):
            new_objs = []
            for o in objs[:24]:
                item = {**o}
                if m := item.get("model"):
                    item["model"] = _stage_asset(m, {".glb", ".gltf"}, staged)
                if s := item.get("screenshot"):
                    item["screenshot"] = _stage_asset(s, {".png", ".jpg", ".jpeg", ".webp"}, staged)
                new_objs.append(item)
            payload["objects"] = new_objs
        pf.write_text(json.dumps(payload), encoding="utf-8")
        npx = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
        r = subprocess.run(
            [npx, "remotion", "render", "src/index.ts", template, str(raw),
             f"--props={pf}", f"--gl={os.getenv('REMOTION_GL', 'angle')}"],
            cwd=REMOTION, capture_output=True, text=True, encoding="utf-8",
            errors="replace", stdin=subprocess.DEVNULL, timeout=1800,
        )
        if r.returncode:
            raise RuntimeError(r.stderr[-800:])
        ffmpeg.run(["-i", raw, "-f", "lavfi", "-i", f"anullsrc=r={config.RATE}:cl=stereo",
                    "-map", "0:v", "-map", "1:a", "-vf", ffmpeg.FIT, "-t", duration_sec, *ffmpeg.ENC, out])
    finally:
        for p in staged:
            p.unlink(missing_ok=True)
        raw.unlink(missing_ok=True)
    return {"path": paths.rel(out), "duration": duration_sec}


def render_3d_scene(template: str, props: dict, duration_sec: float, out_mp4: str) -> dict:
    """Render a 3D Remotion scene (GlbShowcase, LaptopShowcase, ServerRack3D, FloatingCards3D, or prompt-driven Custom3D). Returns a job_id."""
    if template not in SCENES_3D or not 2 <= duration_sec <= 30:
        raise ValueError(f"template must be one of {sorted(SCENES_3D)}, duration 2-30s")
    if model := props.get("model"):
        paths.safe(model)
    if shot := props.get("screenshot"):
        paths.safe(shot)
    for s in props.get("screenshots", [])[:4]:
        paths.safe(s)
    for o in props.get("objects", [])[:24]:
        if m := o.get("model"):
            paths.safe(m)
        if s := o.get("screenshot"):
            paths.safe(s)
    return {"job_id": jobs.start(build_3d_scene, template, props, duration_sec, paths.new_file(out_mp4))}


def render_scene(engine: str, template: str, props: dict, out_mp4: str,
                 duration_sec: float = 4.0, quality: str = "medium") -> dict:
    """Unified scene renderer.
    - engine='remotion': 2D presets (Intro, Outro, FeatureCard, BulletList, StatCounter, SplitCompare, CodeBlock, CallToAction) or MotionScene (supports `blocks` and keyframed 2D `shapes`: polygon, rect, circle, line, text with `animate: [{t, x, y, rot, scale, opacity}]` on a 1920x1080 canvas).
    - engine='manim': BubbleSort, BinaryTree, GraphBFS, Flowchart, SystemDesign (returns job_id).
    - engine='3d': PhoneRotate, FloatingScreen, GlbShowcase, LaptopShowcase, ServerRack3D, FloatingCards3D, Custom3D (objects[] support `animate: [{t, position, rotation, scale, opacity}]` keyframes) (returns job_id)."""
    if engine == "remotion":
        from tools import graphics
        return graphics.render_motion_graphic(template, props, duration_sec, out_mp4)
    if engine == "manim":
        return render_manim_animation(template, props, out_mp4, quality=quality)
    if engine == "3d":
        if template in SHOWCASES:
            shot = props.get("screenshot", "")
            return render_3d_showcase(template, shot, duration_sec, out_mp4)
        return render_3d_scene(template, props, duration_sec, out_mp4)
    raise ValueError("engine must be 'remotion', 'manim', or '3d'")
