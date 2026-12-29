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
        schema_hint = (
            'Expected: {"title": "...", '
            '"nodes": [{"id": "app", "label": "App", "type": "client", "col": 0, "row": 1}], '
            '"flow": [{"path": ["app", "db"], "label": "Read"}]} '
            '(col 0-4, row 0-2; types: client, service, database, cache, queue)'
        )
        raw_nodes, raw_flow = d.get("nodes"), d.get("flow")
        if not isinstance(raw_nodes, list) or not raw_nodes or not isinstance(raw_flow, list) or not (1 <= len(raw_flow) <= 8):
            raise ValueError(f"SystemDesign requires non-empty nodes list and 1-8 flow steps. {schema_hint}")
        nodes, cells, errs = {}, set(), []
        for idx, n in enumerate(raw_nodes):
            if not isinstance(n, dict):
                errs.append(f"nodes[{idx}] must be an object")
                continue
            missing = [k for k in ("id", "col", "row") if k not in n]
            if missing:
                errs.append(f"nodes[{idx}] missing {missing}")
                continue
            i, col, row, kind = str(n["id"]), n["col"], n["row"], n.get("type", "service")
            if not i:
                errs.append(f"nodes[{idx}].id must be non-empty")
            elif i in nodes:
                errs.append(f"duplicate node id '{i}'")
            if col not in range(5) or row not in range(3):
                errs.append(f"nodes[{idx}] ('{i}') col={col}, row={row} out of range (col 0-4, row 0-2)")
            elif (col, row) in cells:
                errs.append(f"nodes[{idx}] ('{i}') overlaps cell ({col}, {row})")
            if kind not in {"client", "service", "database", "cache", "queue"}:
                errs.append(f"nodes[{idx}] ('{i}') invalid type '{kind}'")
            cells.add((col, row))
            nodes[i] = {"id": i, "label": str(n.get("label", i))[:18] or i, "type": kind, "col": col, "row": row}
        flow = []
        for idx, s in enumerate(raw_flow):
            if not isinstance(s, dict) or "path" not in s or not isinstance(s["path"], list):
                errs.append(f"flow[{idx}] must have 'path' list of node ids")
                continue
            p = [str(x) for x in s["path"]]
            if not (2 <= len(p) <= 6 and all(x in nodes for x in p) and all(a != b for a, b in zip(p, p[1:]))):
                errs.append(f"flow[{idx}].path {p} must have 2-6 valid node ids with no adjacent repeats")
            flow.append({"label": str(s.get("label", ""))[:70] or "Request", "path": p})
        if errs:
            raise ValueError(f"SystemDesign invalid: {'; '.join(errs)}. {schema_hint}")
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


def render_manim_animation(template: str, data: dict, out_mp4: str,
                           quality: str = "medium", duration_sec: float | None = None) -> dict:
    """Animate an algorithm, diagram or system design. Returns a job_id.
    BubbleSort {"values":[5,2,8]} | BinaryTree {"values":[50,30,70]} |
    GraphBFS {"nodes":["A","B"],"edges":[["A","B"]]} | Flowchart {"steps":["Upload","Process"]} |
    SystemDesign {"title":"Caching","nodes":[{"id":"app","type":"client","col":0,"row":1},
    {"id":"db","type":"database","col":2,"row":1}],"flow":[{"label":"Read","path":["app","db"]}]}
    (col 0-4, row 0-2; types client, service, database, cache, queue)"""
    data = check_data(template, data)
    if duration_sec is not None:
        if not 2 <= duration_sec <= 30:
            raise ValueError("duration_sec for Manim must be 2-30s")
        data["duration_sec"] = float(duration_sec)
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
    res = {"path": paths.rel(out), "duration": duration_sec}
    if template == "Custom3D":
        if fw := _check_custom3d_framing(props, duration_sec):
            res["framing_warnings"] = fw
    return res


_C3D_TOP = {"bg", "title", "camera", "autoFit", "road", "objects", "packets"}
_C3D_CAM = {"from", "to"}
_C3D_ROAD = {"enabled", "speed", "y", "axis", "color", "dashColor"}
_C3D_PKT = {"from", "to", "color", "speed"}
_C3D_OBJ = {
    "type", "position", "rotation", "scale", "opacity", "color", "emissive",
    "metalness", "roughness", "spin", "move", "bob", "animate", "model",
    "screenshot", "text", "size",
}
_C3D_KF = {"t", "position", "rotation", "scale", "opacity", "easing"}


def _check_keys(d: dict, allowed: set[str], label: str, hint: str) -> None:
    bad = sorted(set(d) - allowed)
    if bad:
        raise ValueError(f"Custom3D unknown keys in {label}: {bad}. Allowed: {sorted(allowed)}. {hint}")


def _check_custom3d_framing(props: dict, duration_sec: float) -> list[str]:
    """Project Custom3D object bounding boxes into NDC at t=0, mid, end and flag clipped edges."""
    import math
    objs = props.get("objects") or []
    if not objs:
        return []
    cam = props.get("camera")
    auto_fit = props.get("autoFit")
    should_fit = (auto_fit is True) or (auto_fit is None and cam is None)
    def_from = list((cam or {}).get("from") or [0.0, 1.5, 7.5])
    def_to = list((cam or {}).get("to") or def_from)

    def _vec3(val, default=1.0):
        return list(val) if isinstance(val, (list, tuple)) else [float(val if val is not None else default)] * 3

    def _eval_obj(o: dict, t: float):
        pos = list(o.get("position") or [0.0, 0.0, 0.0])
        sc = _vec3(o.get("scale"), 1.0)
        op = float(o.get("opacity", 1.0))
        kfs = o.get("animate")
        if isinstance(kfs, list) and kfs:
            sk = sorted(kfs, key=lambda k: k["t"])
            for k in sk:
                if t >= k["t"]:
                    if "position" in k: pos = list(k["position"])
                    if "scale" in k: sc = _vec3(k["scale"], 1.0)
                    if "opacity" in k: op = float(k["opacity"])
        mv = o.get("move") or [0.0, 0.0, 0.0]
        pos = [pos[0] + mv[0] * t, pos[1] + mv[1] * t, pos[2] + mv[2] * t]
        if o.get("type") == "label":
            sz = float(o.get("size", 0.36))
            ext = [sz * 4 * sc[0], sz * 1 * sc[1], 0.1 * sc[2]]
        else:
            ext = [0.9 * sc[0], 0.9 * sc[1], 0.9 * sc[2]]
        return pos, ext, op

    tan_y = math.tan(math.radians(21.0))
    tan_x = tan_y * (16.0 / 9.0)
    if should_fit:
        xs, ys, zs = [], [], []
        for o in objs[:24]:
            for t in (0.0, duration_sec * 0.5, duration_sec):
                p, ext, _ = _eval_obj(o, t)
                xs.extend([p[0] - ext[0], p[0] + ext[0]])
                ys.extend([p[1] - ext[1], p[1] + ext[1]])
                zs.append(p[2] + ext[2])
        if xs:
            cx = def_from[0] if (cam and "from" in cam) else (min(xs) + max(xs)) / 2
            cy = def_from[1] if (cam and "from" in cam) else (min(ys) + max(ys)) / 2
            hw = max(abs(max(xs) - cx), abs(cx - min(xs)))
            hh = max(abs(max(ys) - cy), abs(cy - min(ys)))
            req_z = max(7.5, max(zs) + max(hw / (tan_x * 0.88), hh / (tan_y * 0.68)))
            def_from = [def_from[0], def_from[1], max(def_from[2], req_z)] if (cam and "from" in cam) else [cx, cy, req_z]
            def_to = [def_to[0], def_to[1], max(def_to[2], req_z)] if (cam and "to" in cam) else [cx, cy, req_z]

    warnings = []
    for idx, o in enumerate(objs[:24]):
        edges = set()
        for frac, t in ((0.0, 0.0), (0.5, duration_sec * 0.5), (1.0, duration_sec)):
            pos, ext, op = _eval_obj(o, t)
            if op <= 0.05:
                continue
            cx = def_from[0] + (def_to[0] - def_from[0]) * frac
            cy = def_from[1] + (def_to[1] - def_from[1]) * frac
            cz = def_from[2] + (def_to[2] - def_from[2]) * frac
            dz = cz - pos[2]
            if dz <= 0.2:
                edges.add("behind_camera")
                continue
            for sx in (-1, 1):
                for sy in (-1, 1):
                    ndc_x = ((pos[0] + sx * ext[0]) - cx) / (dz * tan_x)
                    ndc_y = ((pos[1] + sy * ext[1]) - cy) / (dz * tan_y)
                    if ndc_x < -0.95: edges.add("left")
                    if ndc_x > 0.95: edges.add("right")
                    if ndc_y < -0.70: edges.add("bottom")
                    if ndc_y > 0.78: edges.add("top")
        if edges:
            lbl = f" ('{o['text']}')" if o.get("text") else ""
            warnings.append(f"object[{idx}]{lbl} clipped on {', '.join(sorted(edges))} edge")
    return warnings


def _validate_custom3d(props: dict) -> None:
    hint = (
        'Custom3D schema: {bg, title, camera:{from:[x,y,z],to:[x,y,z]}, '
        'road:{enabled,speed,y,axis,color,dashColor}, '
        'packets:[{from:[x,y,z],to:[x,y,z],color,speed}], '
        'objects:[{type:"box"|"sphere"|"cylinder"|"torus"|"cone"|"plane"|"glb"|"label", '
        'position:[x,y,z], rotation:[rx,ry,rz], scale, opacity, color, emissive, spin, move, bob, '
        'animate:[{t, position, rotation, scale, opacity, easing}], model, screenshot, text, size}]}'
    )
    _check_keys(props, _C3D_TOP, "props", hint)
    if (cam := props.get("camera")) is not None:
        if not isinstance(cam, dict):
            raise ValueError(f"Custom3D camera must be an object {{from, to}}. {hint}")
        _check_keys(cam, _C3D_CAM, "camera", hint)
    if (road := props.get("road")) is not None:
        if not isinstance(road, dict):
            raise ValueError(f"Custom3D road must be an object. {hint}")
        _check_keys(road, _C3D_ROAD, "road", hint)
    if (pkts := props.get("packets")) is not None:
        if not isinstance(pkts, list):
            raise ValueError(f"Custom3D packets must be a list. {hint}")
        for idx, p in enumerate(pkts):
            if not isinstance(p, dict) or "from" not in p or "to" not in p:
                raise ValueError(f"Custom3D packets[{idx}] must be {{from, to}}. {hint}")
            _check_keys(p, _C3D_PKT, f"packets[{idx}]", hint)
    if (objs := props.get("objects")) is not None:
        if not isinstance(objs, list):
            raise ValueError(f"Custom3D objects must be a list. {hint}")
        for idx, o in enumerate(objs[:24]):
            if not isinstance(o, dict) or "type" not in o:
                raise ValueError(f"Custom3D objects[{idx}] must be an object with 'type'. {hint}")
            _check_keys(o, _C3D_OBJ, f"objects[{idx}]", hint)
            if (anim := o.get("animate")) is not None:
                if not isinstance(anim, list):
                    raise ValueError(f"Custom3D objects[{idx}].animate must be a list of {{t, ...}} keyframes. {hint}")
                for ki, kf in enumerate(anim):
                    if not isinstance(kf, dict) or not isinstance(kf.get("t"), (int, float)):
                        raise ValueError(f"Custom3D objects[{idx}].animate[{ki}] must be a dict with numeric 't'. {hint}")
                    _check_keys(kf, _C3D_KF, f"objects[{idx}].animate[{ki}]", hint)


def render_3d_scene(template: str, props: dict, duration_sec: float, out_mp4: str) -> dict:
    """Render a 3D Remotion scene (GlbShowcase, LaptopShowcase, ServerRack3D, FloatingCards3D, or prompt-driven Custom3D). Returns a job_id."""
    if template not in SCENES_3D or not 2 <= duration_sec <= 30:
        raise ValueError(f"template must be one of {sorted(SCENES_3D)}, duration 2-30s")
    if template == "Custom3D":
        _validate_custom3d(props)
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
    - engine='3d': PhoneRotate, FloatingScreen, GlbShowcase, LaptopShowcase, ServerRack3D, FloatingCards3D, or Custom3D.
      Custom3D exact props: {bg, title, camera:{from:[x,y,z], to:[x,y,z]}, road:{enabled, speed, y, axis, color, dashColor},
      packets:[{from:[x,y,z], to:[x,y,z], color, speed}], objects:[{type, position, rotation, scale, opacity, color, emissive,
      spin, move, bob, animate:[{t, position, rotation, scale, opacity, easing}], model, screenshot, text, size}]} (returns job_id)."""
    if engine == "remotion":
        from tools import graphics
        return graphics.render_motion_graphic(template, props, duration_sec, out_mp4)
    if engine == "manim":
        return render_manim_animation(template, props, out_mp4, quality=quality, duration_sec=duration_sec)
    if engine == "3d":
        if template in SHOWCASES:
            shot = props.get("screenshot", "")
            return render_3d_showcase(template, shot, duration_sec, out_mp4)
        return render_3d_scene(template, props, duration_sec, out_mp4)
    raise ValueError("engine must be 'remotion', 'manim', or '3d'")


_TEMPLATE_SCHEMAS: dict[tuple[str, str], dict] = {
    ("3d", "Custom3D"): {
        "required": [],
        "optional": ["bg", "title", "camera", "autoFit", "road", "objects", "packets"],
        "types": {
            "bg": "hex color string",
            "title": "string (top overlay)",
            "camera": "{from: [x,y,z], to: [x,y,z]} (safe zone at default z=7.5: x in [-4.2, 4.2], y in [-1.8, 2.2])",
            "autoFit": "bool (default true when camera is omitted; backs camera out so all objects stay inside safe area)",
            "road": "{enabled: bool, speed: number, y: number, axis: 'x'|'z', color: str, dashColor: str}",
            "packets": "[{from: [x,y,z], to: [x,y,z], color: str, speed: number}]",
            "objects": "[{type: 'box'|'sphere'|'cylinder'|'torus'|'cone'|'plane'|'glb'|'label', position: [x,y,z], rotation: [rx,ry,rz], scale: number|[x,y,z], opacity: number, color: str, emissive: str, metalness: number, roughness: number, spin: number|[rx,ry,rz], move: [vx,vy,vz], bob: number|{axis,amp,freq}, animate: [{t, position, rotation, scale, opacity, easing}], model: str, screenshot: str, text: str, size: number}]",
        },
        "example_props": {
            "bg": "#0b1020",
            "title": "3D Scene",
            "camera": {"from": [0, 1.5, 7], "to": [1.5, 1.5, 6]},
            "objects": [
                {"type": "torus", "color": "#38bdf8", "spin": [0, 0, 2], "animate": [{"t": 0, "position": [-2, 0, 0], "scale": 0.8}, {"t": 3, "position": [0, 0.5, 0], "scale": 1.2}]},
                {"type": "label", "text": "f1", "position": [0, 1.6, 0]},
            ],
            "packets": [{"from": [-2, 0, 0], "to": [2, 0, 0], "color": "#22d3ee", "speed": 1.0}],
        },
    },
    ("remotion", "MotionScene"): {
        "required": [],
        "optional": ["bgColor", "accentColor", "layout", "blocks", "shapes", "title", "subtitle"],
        "types": {
            "bgColor": "6-digit hex color (#0f121c)",
            "accentColor": "6-digit hex color (#6366f1)",
            "layout": "'center' | 'left'",
            "blocks": "[{type: 'badge'|'heading'|'subtitle'|'bullets'|'stat'|'code'|'cta'|'image'|'split', delaySec?: number, ...}] (image supports width, height, maxHeight, fullBleed)",
            "shapes": "[{type: 'polygon'|'rect'|'circle'|'line'|'text', fill?, stroke?, strokeWidth?, x?, y?, rot?, scale?, opacity?, animate?: [{t, x, y, rot, scale, opacity, easing}]}]",
        },
        "example_props": {
            "bgColor": "#0b0e17",
            "title": "Animated 2D Canvas",
            "shapes": [{"type": "polygon", "points": [[0, 0], [160, 0], [0, 120]], "fill": "#2dd4bf", "animate": [{"t": 0, "x": 300, "y": 400, "rot": 0}, {"t": 2, "x": 900, "y": 400, "rot": 90}]}],
        },
    },
    ("manim", "SystemDesign"): {
        "required": ["nodes", "flow"],
        "optional": ["title"],
        "types": {
            "title": "string (max 50 chars)",
            "nodes": "[{id: str, label: str, col: 0..4, row: 0..2, type?: 'client'|'service'|'database'|'cache'|'queue'}]",
            "flow": "[{path: [node_id, ...], label?: str}] (1-8 steps, 2-6 nodes per path)",
        },
        "example_props": {
            "title": "Cache-Aside",
            "nodes": [{"id": "app", "label": "API", "type": "client", "col": 0, "row": 1}, {"id": "db", "label": "DB", "type": "database", "col": 3, "row": 1}],
            "flow": [{"path": ["app", "db"], "label": "Query"}],
        },
    },
    ("manim", "Flowchart"): {
        "required": ["steps"],
        "optional": [],
        "types": {"steps": "list of 2-7 short strings (max 40 chars each)"},
        "example_props": {"steps": ["Pick Period T", "Compute Harmonics", "Sum Waves"]},
    },
    ("remotion", "Intro"): {
        "required": ["title"],
        "optional": ["subtitle", "accent"],
        "types": {"title": "string", "subtitle": "string", "accent": "hex color"},
        "example_props": {"title": "Fourier Series", "subtitle": "Building Waves from Circles"},
    },
    ("remotion", "Outro"): {
        "required": ["title"],
        "optional": ["subtitle", "cta"],
        "types": {"title": "string", "subtitle": "string", "cta": "string"},
        "example_props": {"title": "Thanks for Watching", "subtitle": "Subscribe for More"},
    },
    ("remotion", "CodeBlock"): {
        "required": ["code"],
        "optional": ["title", "language", "highlightLine"],
        "types": {"code": "multiline string", "title": "string", "language": "string", "highlightLine": "1-based int"},
        "example_props": {"title": "Square Wave Sum", "language": "python", "code": "for k in range(1, 30, 2):\n    y += np.sin(k * x) / k"},
    },
    ("remotion", "BulletList"): {
        "required": ["title", "items"],
        "optional": ["accent"],
        "types": {"title": "string", "items": "list of strings", "accent": "hex color"},
        "example_props": {"title": "Key Takeaways", "items": ["Pure sines", "Odd harmonics", "Any periodic wave"]},
    },
    ("remotion", "FeatureCard"): {"required": ["title", "description"], "optional": ["badge"], "types": {"title": "str", "description": "str", "badge": "str"}, "example_props": {"title": "Fast Sync", "description": "Auto voice alignment", "badge": "NEW"}},
    ("remotion", "StatCounter"): {"required": ["value", "label"], "optional": ["suffix"], "types": {"value": "number", "label": "str", "suffix": "str"}, "example_props": {"value": 98, "suffix": "%", "label": "Accuracy"}},
    ("remotion", "SplitCompare"): {"required": ["leftTitle", "leftItems", "rightTitle", "rightItems"], "optional": [], "types": {"leftTitle": "str", "leftItems": "list[str]", "rightTitle": "str", "rightItems": "list[str]"}, "example_props": {"leftTitle": "Before", "leftItems": ["Slow"], "rightTitle": "After", "rightItems": ["Fast"]}},
    ("remotion", "CallToAction"): {"required": ["title"], "optional": ["subtitle", "buttonText"], "types": {"title": "str", "subtitle": "str", "buttonText": "str"}, "example_props": {"title": "Try ClipScope", "subtitle": "Build videos from prompts"}},
    ("manim", "BubbleSort"): {"required": ["values"], "optional": [], "types": {"values": "2-10 ints (0..999)"}, "example_props": {"values": [5, 2, 8, 1, 6]}},
    ("manim", "BinaryTree"): {"required": ["values"], "optional": [], "types": {"values": "2-12 ints (0..999)"}, "example_props": {"values": [50, 30, 70, 20, 40]}},
    ("manim", "GraphBFS"): {"required": ["nodes", "edges"], "optional": [], "types": {"nodes": "2-10 short strings", "edges": "list of [a, b] pairs"}, "example_props": {"nodes": ["A", "B", "C"], "edges": [["A", "B"], ["B", "C"]]}},
    ("3d", "GlbShowcase"): {"required": ["model"], "optional": ["title", "bg", "rotation", "animateMeshes", "playAnimation", "explode", "road"], "types": {"model": "workspace .glb/.gltf path", "animateMeshes": "{pattern: {axis, speed}}", "playAnimation": "bool|str|int", "explode": "bool | {amount: number, startSec: number, endSec: number}"}, "example_props": {"model": "assets/glb/car.glb", "title": "3D Teardown", "rotation": True, "explode": {"amount": 1.2, "startSec": 0.5, "endSec": 2.5}}},
    ("3d", "LaptopShowcase"): {"required": ["screenshot"], "optional": ["title", "bg"], "types": {"screenshot": "workspace image path"}, "example_props": {"screenshot": "assets/png/dash.png", "title": "Dashboard"}},
    ("3d", "ServerRack3D"): {"required": [], "optional": ["nodes", "title", "bg"], "types": {"nodes": "int (1..8)", "title": "str", "bg": "hex color"}, "example_props": {"nodes": 4, "title": "API Cluster"}},
    ("3d", "FloatingCards3D"): {"required": ["screenshots"], "optional": ["title", "bg"], "types": {"screenshots": "list of 1-4 image paths"}, "example_props": {"screenshots": ["assets/png/c1.png", "assets/png/c2.png"], "title": "Stages"}},
    ("3d", "PhoneRotate"): {"required": ["screenshot"], "optional": [], "types": {"screenshot": "workspace image path"}, "example_props": {"screenshot": "assets/png/app.png"}},
    ("3d", "FloatingScreen"): {"required": ["screenshot"], "optional": [], "types": {"screenshot": "workspace image path"}, "example_props": {"screenshot": "assets/png/screen.png"}},
}


def describe_template(engine: str = "", template: str = "") -> dict:
    """List available render_scene engines/templates, or return exact prop schema + working example for one template."""
    from tools import graphics
    catalog = {
        "remotion": sorted(graphics.TEMPLATES | {"MotionScene"}),
        "manim": ["BubbleSort", "BinaryTree", "GraphBFS", "Flowchart", "SystemDesign"],
        "3d": sorted(SHOWCASES | SCENES_3D),
    }
    if not engine and not template:
        return {"engines": catalog}
    if engine and not template:
        if engine not in catalog:
            raise ValueError(f"engine must be one of {sorted(catalog)}")
        return {"engine": engine, "templates": catalog[engine]}
    if not engine and template:
        matches = [e for (e, t) in _TEMPLATE_SCHEMAS if t == template]
        if len(matches) == 1:
            engine = matches[0]
        else:
            raise ValueError(f"Specify engine ({sorted(catalog)}) for template '{template}'")
    key = (engine, template)
    if key not in _TEMPLATE_SCHEMAS:
        raise ValueError(f"Unknown template '{template}' for engine '{engine}'. Available: {catalog.get(engine, [])}")
    return {"engine": engine, "template": template, **_TEMPLATE_SCHEMAS[key]}
