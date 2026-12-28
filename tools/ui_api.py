import json
import shutil
from pathlib import Path
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
import config
from core import ffmpeg, paths
from tools import skills, memory

_BASE = Path(__file__).resolve().parents[1]
_THREE = _BASE / "remotion" / "node_modules" / "three"
_DRACO = _BASE / "remotion" / "public" / "draco"
_MEDIA_FOLDERS = ("out", "work", "assets", "models", "raw", "reference", "skills")


def _read_json(name: str, default):
    p = paths.safe(name, must_exist=False)
    if not p.is_file():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _scan_folder(folder: str) -> list[dict]:
    base = paths.safe(folder, must_exist=False)
    if not base.is_dir():
        return []
    items = []
    for p in sorted(base.rglob("*")):
        if not p.is_file() or p.name.startswith(".tmp_"):
            continue
        st = p.stat()
        items.append({
            "name": p.name,
            "rel_path": paths.rel(p),
            "full_path": str(p.resolve()),
            "ext": p.suffix.lower().lstrip("."),
            "size_mb": round(st.st_size / 1e6, 3),
            "mtime": round(st.st_mtime, 1),
        })
    return items[:400]


def _memory_read_only() -> list[dict]:
    data = memory.manage_memory("list")
    idx = data.get("index", {})
    notes = []
    for rel in data.get("files", []):
        meta = idx.get(rel, {})
        try:
            content = memory.manage_memory("read", rel)["content"]
        except Exception:
            content = ""
        notes.append({
            "path": rel,
            "full_path": str((config.ROOT / "memory" / rel).resolve()),
            "summary": meta.get("summary", ""),
            "tags": meta.get("tags", []),
            "updated_at": meta.get("updated_at", 0),
            "content": content,
        })
    return notes


def _serve_under(root: Path, rel: str) -> Response:
    target = (root / rel).resolve()
    if not target.is_relative_to(root.resolve()) or not target.is_file():
        return JSONResponse({"error": "Not found"}, status_code=404)
    media_type = None
    if target.suffix == ".js":
        media_type = "application/javascript"
    elif target.suffix == ".css":
        media_type = "text/css"
    return FileResponse(target, media_type=media_type)


def register(mcp) -> None:
    @mcp.custom_route("/", methods=["GET"])
    async def ui_index(_req: Request):
        idx = config.ROOT / "index.html"
        if not idx.is_file():
            idx = _BASE / "workspace" / "index.html"
        if not idx.is_file():
            return JSONResponse({"error": "index.html not found"}, status_code=404)
        return FileResponse(idx, media_type="text/html")

    @mcp.custom_route("/view/{path:path}", methods=["GET"])
    async def ui_view_asset(req: Request):
        rel = req.path_params["path"]
        view_root = config.ROOT / "view"
        if not (view_root / rel).is_file():
            view_root = _BASE / "workspace" / "view"
        return _serve_under(view_root, rel)

    @mcp.custom_route("/vendor/three/{path:path}", methods=["GET"])
    async def ui_vendor_three(req: Request):
        return _serve_under(_THREE, req.path_params["path"])

    @mcp.custom_route("/vendor/draco/{path:path}", methods=["GET"])
    async def ui_vendor_draco(req: Request):
        return _serve_under(_DRACO, req.path_params["path"])

    @mcp.custom_route("/files/{path:path}", methods=["GET"])
    async def ui_workspace_file(req: Request):
        try:
            p = paths.safe(req.path_params["path"])
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=404)
        if not p.is_file():
            return JSONResponse({"error": "Not found"}, status_code=404)
        return FileResponse(p)

    @mcp.custom_route("/api/overview", methods=["GET"])
    async def api_overview(_req: Request):
        jobs_raw = _read_json("jobs.json", {})
        jobs_list = sorted(jobs_raw.values(), key=lambda j: j.get("started_at", 0), reverse=True)[:50]
        return JSONResponse({
            "workspace_root": str(config.ROOT),
            "timeline": _read_json("timeline.json", {"scenes": {}}),
            "jobs": jobs_list,
            "assets_index": _read_json("assets_index.json", {}),
            "folders": {f: _scan_folder(f) for f in _MEDIA_FOLDERS},
            "skills": skills.get_skill().get("skills", []),
            "memory": _memory_read_only(),
        })

    @mcp.custom_route("/api/media_meta", methods=["GET"])
    async def api_media_meta(req: Request):
        rel = req.query_params.get("path", "")
        try:
            p = paths.safe(rel)
            return JSONResponse({**ffmpeg.probe(p), "full_path": str(p)})
        except Exception as e:
            return JSONResponse({"error": str(e)}, status_code=400)

    @mcp.custom_route("/api/skill_doc", methods=["GET"])
    async def api_skill_doc(req: Request):
        name = req.query_params.get("name", "")
        file = req.query_params.get("file", "")
        try:
            return JSONResponse(skills.get_skill(name, file))
        except Exception as e:
            return JSONResponse({"error": str(e)}, status_code=400)

    @mcp.custom_route("/api/delete", methods=["POST"])
    async def api_delete(req: Request):
        body = await req.json()
        rel = str(body.get("path", ""))
        try:
            p = paths.safe(rel)
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        mem_root = (config.ROOT / "memory").resolve()
        if p.is_relative_to(mem_root):
            return JSONResponse({"error": "Memory files are read-only in UI"}, status_code=403)
        if p.is_file():
            p.unlink()
            return JSONResponse({"deleted": rel})
        return JSONResponse({"error": "Not a file"}, status_code=400)

    @mcp.custom_route("/api/clear_work", methods=["POST"])
    async def api_clear_work(req: Request):
        body = await req.json()
        if not (body.get("confirm1") is True and body.get("confirm2") == "DELETE"):
            return JSONResponse({"error": "Double confirmation required (confirm2='DELETE')"}, status_code=400)
        work = (config.ROOT / "work").resolve()
        count = 0
        if work.is_dir():
            for child in list(work.iterdir()):
                if child.is_dir():
                    shutil.rmtree(child)
                else:
                    child.unlink()
                count += 1
        return JSONResponse({"cleared": count})

    @mcp.custom_route("/api/upload", methods=["POST"])
    async def api_upload(req: Request):
        form = await req.form()
        folder = str(form.get("folder", ""))
        if folder not in ("raw", "reference", "skills"):
            return JSONResponse({"error": "Upload folder must be raw, reference, or skills"}, status_code=400)
        base = (config.ROOT / folder).resolve()
        base.mkdir(parents=True, exist_ok=True)
        files = form.getlist("files")
        rel_paths = form.getlist("rel_paths")
        saved = []
        for idx, up in enumerate(files):
            raw_rel = str(rel_paths[idx] if idx < len(rel_paths) else getattr(up, "filename", "upload.bin"))
            clean_rel = raw_rel.strip().lstrip("/\\").replace("\\", "/")
            if not clean_rel or ".." in clean_rel.split("/"):
                continue
            dest = (base / clean_rel).resolve()
            if not dest.is_relative_to(base):
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = await up.read()
            dest.write_bytes(data)
            saved.append(paths.rel(dest))
        return JSONResponse({"saved": saved, "count": len(saved)})
