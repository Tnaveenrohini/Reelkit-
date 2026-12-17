"""Private WaveRise worker. Run exactly one process per GPU."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
import asyncio
import hmac
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response

TTL = 900
MAX_AUDIO = 4_000_000
MAX_REQUEST = 20_000
MAX_JOBS = 32
MAX_ACTIVE = 2


def make_song(body, out):
    """Invoke ACE-Step in its pinned virtualenv; lyrics travel via stdin only."""
    env = {k: os.environ[k] for k in (
        "PATH", "HOME", "LANG", "CUDA_VISIBLE_DEVICES", "HF_HOME", "HF_HUB_CACHE",
        "XDG_CACHE_HOME", "LD_LIBRARY_PATH",
    ) if k in os.environ}
    env.update(MPLBACKEND="Agg", HF_HUB_DISABLE_TELEMETRY="1")
    subprocess.run(
        [sys.executable, str(Path(__file__).with_name("generate.py")), str(out)],
        input=json.dumps(body).encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env=env, timeout=300, check=True,
    )


@dataclass
class Job:
    started: float
    status: int = 0


def create_app(*, key=None, runner=make_song, now=time.monotonic):
    key = key if key is not None else os.environ.get("WAVERISE_MUSIC_ENGINE_KEY", "")
    if len(key) < 32 or not key.isascii() or any(c.isspace() for c in key):
        raise RuntimeError("Configure an ASCII WaveRise worker key of at least 32 characters.")
    if runner is make_song and (not shutil.which("ffmpeg") or not shutil.which("ffprobe")):
        raise RuntimeError("FFmpeg and ffprobe are required.")
    bearer = ("Bearer " + key).encode()
    jobs = {}
    lock = threading.Lock()
    pool = None
    folder = None

    def path(task):
        return Path(folder) / task / "song.mp3"

    def purge():
        for task, job in list(jobs.items()):
            if job.status != 0 and now() - job.started >= TTL:
                shutil.rmtree(path(task).parent, ignore_errors=True)
                jobs.pop(task, None)

    async def sweep():
        while True:
            await asyncio.sleep(15)
            with lock:
                purge()

    @asynccontextmanager
    async def lifespan(app):
        nonlocal pool, folder
        with tempfile.TemporaryDirectory(prefix="waverise-jobs-") as folder:
            pool = ThreadPoolExecutor(max_workers=1)
            sweep_task = asyncio.create_task(sweep())
            try:
                yield
            finally:
                sweep_task.cancel()
                await asyncio.gather(sweep_task, return_exceptions=True)
                await asyncio.to_thread(pool.shutdown, wait=True, cancel_futures=True)
                with lock:
                    jobs.clear()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    def auth(request):
        if not hmac.compare_digest(request.headers.get("authorization", "").encode(), bearer):
            raise HTTPException(401, "Unauthorized")

    async def read_body(request):
        auth(request)
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > MAX_REQUEST:
                raise HTTPException(413, "Request too large")
            raw.extend(chunk)
        try:
            payload = json.loads(raw)
        except (ValueError, RecursionError):
            raise HTTPException(400, "Invalid JSON") from None
        if not isinstance(payload, dict):
            raise HTTPException(400, "Invalid request")
        return payload

    def shape(data):
        fields = ("prompt", "lyrics", "vocal_language", "audio_duration",
                  "batch_size", "audio_format", "thinking", "use_random_seed")
        if set(data) != set(fields):
            raise HTTPException(422, "Invalid generation parameters")
        if (not isinstance(data["prompt"], str) or not 1 <= len(data["prompt"].strip()) <= 550
                or not isinstance(data["lyrics"], str) or not 1 <= len(data["lyrics"].strip()) <= 1600
                or data["vocal_language"] not in ("te", "ta")
                or type(data["audio_duration"]) is not int or data["audio_duration"] not in (15, 30)
                or type(data["batch_size"]) is not int or data["batch_size"] != 1
                or data["audio_format"] != "mp3" or data["thinking"] is not False
                or data["use_random_seed"] is not True):
            raise HTTPException(422, "Invalid generation parameters")
        return {k: data[k] for k in fields[:4]}

    def generate(task, body):
        mp3 = path(task)
        state = 2
        try:
            mp3.parent.mkdir(mode=0o700)
            runner(body, mp3)
            if not 1000 <= mp3.stat().st_size <= MAX_AUDIO:
                raise ValueError("Invalid output size")
            with mp3.open("rb") as fp:
                magic = fp.read(3)
            if not (magic == b"ID3" or (magic[0] == 255 and magic[1] & 224 == 224)):
                raise ValueError("Invalid output format")
            state = 1
        except Exception:
            shutil.rmtree(mp3.parent, ignore_errors=True)
        finally:
            with lock:
                jobs[task].status = state
                purge()

    @app.get("/health")
    async def health(request: Request):
        auth(request)
        return {"ready": pool is not None}

    @app.post("/release_task")
    async def start(request: Request):
        body = shape(await read_body(request))
        with lock:
            purge()
            if pool is None:
                raise HTTPException(503, "Worker offline")
            if len(jobs) >= MAX_JOBS or sum(j.status == 0 for j in jobs.values()) >= MAX_ACTIVE:
                raise HTTPException(429, "Queue full")
            task = uuid4().hex
            jobs[task] = Job(now())
            pool.submit(generate, task, body)
        return {"code": 200, "data": {"task_id": task}}

    @app.post("/query_result")
    async def result(request: Request):
        data = (await read_body(request)).get("task_id_list")
        if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], str):
            raise HTTPException(422, "One job ID required")
        task = data[0]
        with lock:
            purge()
            job = jobs.get(task)
            status = job.status if job else 2
        row = {"status": status}
        if status == 1:
            row["result"] = [{"file": "/v1/audio?id=" + task}]
        return {"code": 200, "data": [row]}

    @app.get("/v1/audio")
    async def audio(id: str, request: Request):
        auth(request)
        with lock:
            purge()
            job = jobs.get(id)
            if job is None or job.status != 1:
                raise HTTPException(404, "Audio unavailable")
            try:
                with path(id).open("rb") as file:
                    data = file.read(MAX_AUDIO + 1)
            except OSError:
                raise HTTPException(404, "Audio unavailable") from None
            if len(data) > MAX_AUDIO:
                raise HTTPException(404, "Audio unavailable")
        return Response(data, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})

    return app
