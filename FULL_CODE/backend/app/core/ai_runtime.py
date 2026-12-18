"""Isolation for heavy optional AI work (speech recognition, OCR).

* Inference runs on its own single-worker thread pool, never on FastAPI's request thread
  pool, so emergency requests and normal API calls are not blocked by a long transcription.
* At most ``MAX_WAITING`` jobs may queue; beyond that the caller gets HTTP 503 and the UI
  falls back to manual entry instead of waiting.
* Optional dependencies are probed lazily; when absent the features report "unavailable"
  and every manual workflow keeps working.
"""
import asyncio
import glob
import importlib.util
import os
import site
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi import HTTPException, Request

MAX_WAITING = 3
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="opd-ai")
_slots = threading.BoundedSemaphore(MAX_WAITING + 1)
_dll_lock = threading.Lock()
_dll_ready = False


def register_cuda_dlls() -> None:
    """Make pip-installed NVIDIA runtime DLLs (cuBLAS, cuDNN) visible to CTranslate2 on Windows."""
    global _dll_ready
    with _dll_lock:
        if _dll_ready or os.name != "nt":
            _dll_ready = True
            return
        for base in [*site.getsitepackages(), site.getusersitepackages()]:
            for folder in glob.glob(os.path.join(base, "nvidia", "*", "bin")):
                try:
                    os.add_dll_directory(folder)
                except OSError:
                    continue
                os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")
        _dll_ready = True


def installed(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


async def run_ai(function, *args):
    if not _slots.acquire(blocking=False):
        raise HTTPException(503, "The AI assistant is busy. Continue with manual entry or try again shortly.")
    try:
        return await asyncio.get_running_loop().run_in_executor(_pool, function, *args)
    finally:
        _slots.release()


async def read_upload(request: Request, upload, limit: int) -> bytes:
    """Read an upload into memory with a hard size limit. Starlette may spool large uploads to a
    temporary file; it is closed (and therefore deleted) here in every case."""
    try:
        declared = int(request.headers.get("content-length") or 0)
        if declared > limit + 64 * 1024:
            raise HTTPException(413, f"The file is larger than the {limit // (1024 * 1024)} MB limit.")
        data = await upload.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"The file is larger than the {limit // (1024 * 1024)} MB limit.")
        if not data:
            raise HTTPException(422, "The uploaded file is empty.")
        return data
    finally:
        await upload.close()
