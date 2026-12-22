import uuid
from concurrent.futures import ThreadPoolExecutor

_pool = ThreadPoolExecutor(max_workers=1)     # one render at a time
_jobs = {}


def start(fn, *args) -> str:
    job_id = uuid.uuid4().hex[:8]
    _jobs[job_id] = _pool.submit(fn, *args)
    return job_id


def status(job_id: str) -> dict:
    f = _jobs.get(job_id)
    if f is None:
        return {"status": "unknown"}
    if not f.done():
        return {"status": "running"}
    if exc := f.exception():
        return {"status": "failed", "error": f"{type(exc).__name__}: {exc}"[-1000:]}
    return {"status": "done", "result": f.result()}
