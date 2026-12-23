import json
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
import config

_pool = ThreadPoolExecutor(max_workers=1)     # one render at a time
_jobs: dict = {}
_lock = threading.Lock()
_local = threading.local()


def _store_path():
    return config.ROOT / "jobs.json"


def _load_all() -> dict:
    p = _store_path()
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_all(data: dict) -> None:
    p = _store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(".tmp_jobs.json")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def recover_stale() -> None:
    """Mark any leftover 'running' jobs from a previous process as failed."""
    with _lock:
        data = _load_all()
        changed = False
        now = round(time.time(), 2)
        for jid, rec in data.items():
            if rec.get("status") == "running" and jid not in _jobs:
                rec["status"] = "failed"
                rec["error"] = "interrupted by server restart"
                rec["updated_at"] = now
                changed = True
        if changed:
            _save_all(data)


def set_current_stage(stage: str) -> None:
    jid = getattr(_local, "job_id", None)
    if not jid:
        return
    with _lock:
        data = _load_all()
        if jid in data:
            data[jid]["stage"] = stage
            data[jid]["updated_at"] = round(time.time(), 2)
            _save_all(data)


def _run_job(job_id: str, fn, *args):
    _local.job_id = job_id
    try:
        res = fn(*args)
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"[-1000:]
        with _lock:
            data = _load_all()
            if job_id in data:
                data[job_id]["status"] = "failed"
                data[job_id]["error"] = err
                data[job_id]["updated_at"] = round(time.time(), 2)
                _save_all(data)
        raise
    finally:
        _local.job_id = None
    with _lock:
        data = _load_all()
        if job_id in data:
            data[job_id]["status"] = "done"
            data[job_id]["stage"] = "done"
            data[job_id]["result"] = res
            data[job_id]["updated_at"] = round(time.time(), 2)
            _save_all(data)
    return res


def start(fn, *args) -> str:
    job_id = uuid.uuid4().hex[:8]
    now = round(time.time(), 2)
    with _lock:
        data = _load_all()
        data[job_id] = {
            "job_id": job_id,
            "name": getattr(fn, "__name__", "job"),
            "status": "running",
            "stage": "queued",
            "started_at": now,
            "updated_at": now,
        }
        _save_all(data)
    _jobs[job_id] = _pool.submit(_run_job, job_id, fn, *args)
    return job_id


def status(job_id: str) -> dict:
    f = _jobs.get(job_id)
    if f is not None:
        if not f.done():
            rec = _load_all().get(job_id, {})
            return {"status": "running", "stage": rec.get("stage", "running")}
        if exc := f.exception():
            return {"status": "failed", "error": f"{type(exc).__name__}: {exc}"[-1000:]}
        return {"status": "done", "result": f.result()}
    rec = _load_all().get(job_id)
    if rec is None:
        return {"status": "unknown"}
    out = {"status": rec["status"], "stage": rec.get("stage")}
    if rec["status"] == "done":
        out["result"] = rec.get("result")
    elif rec["status"] == "failed":
        out["error"] = rec.get("error")
    return out


def recent(limit: int = 10) -> list[dict]:
    items = sorted(_load_all().values(), key=lambda r: r.get("started_at", 0), reverse=True)
    return items[:limit]


recover_stale()
