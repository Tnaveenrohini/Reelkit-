"""WaveRise-owned music API. A GPU worker is optional and never contacted by the browser."""
import base64
import hashlib
import hmac
import json
import os
import re
import time
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Literal
from wr_limits import check_rate_limits, client_key
from wr_store import StoreError

router = APIRouter(prefix="/api/music", include_in_schema=False)
NO_STORE = {"Cache-Control": "no-store"}
STYLES = {
    "folk": "Indian folk, hand drums and bamboo flute",
    "telangana-dappu": "Upbeat Telangana village jathara folk, driving dappu groove, bamboo flute replies, native Telugu lead vocal",
    "melody": "soft acoustic melody with flute and strings",
    "mass": "energetic South Indian percussion and bass",
    "devotional": "gentle Indian devotional bells and drone",
    "indian-synth-folk": "modern Indian synth-folk, airy synth pads, bamboo flute replies, subtle tabla groove, steady 80 BPM feel",
}
MELODY_DIRECTIONS = {
    "soft": "Use a gentle, narrow-range vocal tune with a singable recurring hook and smooth phrase endings.",
    "rising": "Start the verse in a comfortable lower register. Let the pallavi (chorus) rise in pitch and energy, repeat one short memorable motif, then resolve softly.",
    "classical": "Use a lyrical Indian classical touch, with light ornamentation only after the important words, a stable melodic center, and natural rests between phrases.",
}
JOB = re.compile(r"[a-zA-Z0-9_-]{1,120}\Z")
MAX_AUDIO = 4_000_000


def config():
    base = os.getenv("WAVERISE_MUSIC_ENGINE_URL", "").strip().rstrip("/")
    key = os.getenv("WAVERISE_MUSIC_ENGINE_KEY", "").strip()
    secret = os.getenv("WAVERISE_MUSIC_JOB_SECRET", "").strip()
    try:
        u = urlsplit(base)
        if (u.scheme != "https" or not u.hostname or u.username or u.password or
                u.path or u.query or u.fragment or not key or len(secret) < 32):
            return None
    except ValueError:
        return None
    return base, key, secret.encode()


def get_config():
    c = config()
    if not c:
        raise HTTPException(503, "WaveRise AI music is not online yet.", headers=NO_STORE)
    return c


def budget(*limits):
    try:
        check_rate_limits(*limits, require_shared=True)
    except StoreError:
        raise HTTPException(503, "WaveRise AI music is temporarily unavailable.", headers=NO_STORE) from None


def sign(task, owner, secret):
    payload = base64.urlsafe_b64encode(f"{task}:{int(time.time()) + 900}:{owner}".encode()).decode().rstrip("=")
    return payload + "." + hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()


def verify(token, owner, secret):
    try:
        payload, sig = token.split(".", 1)
        good = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            raise ValueError()
        task, expiry, who = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)).decode().split(":")
        if int(expiry) < time.time() or who != owner or not JOB.fullmatch(task):
            raise ValueError()
        return task
    except (ValueError, UnicodeError):
        raise HTTPException(404, "Music job unavailable.", headers=NO_STORE) from None


class Song(BaseModel):
    mode: Literal["song", "instrumental"]
    style: Literal["folk", "melody", "mass", "devotional", "indian-synth-folk", "telangana-dappu"]
    language: Literal["te", "ta"]
    seconds: Literal[15, 30]
    melody_direction: Literal["auto", "soft", "rising", "classical"] = "auto"
    pronunciation_hint: str = Field(default="", max_length=180)
    idea: str = Field(default="", max_length=350)
    lyrics: str = Field(default="", max_length=1600)


class Job(BaseModel):
    token: str = Field(min_length=20, max_length=400)


async def engine(c, path, payload=None):
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=False) as client:
            r = await client.post(c[0] + path, json=payload, headers={"Authorization": "Bearer " + c[1]})
            if r.status_code == 429:
                raise HTTPException(429, "The music queue is full. Try again later.", headers=NO_STORE)
            r.raise_for_status()
            value = r.json()
            if not isinstance(value, dict) or value.get("code", 200) != 200:
                raise ValueError()
            return value
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "WaveRise music engine is unavailable.", headers=NO_STORE) from None


@router.get("/availability")
def availability():
    return JSONResponse({"enabled": config() is not None}, headers=NO_STORE)


@router.post("/jobs", status_code=202)
async def create(song: Song, request: Request):
    c = get_config()
    lyrics = song.lyrics.strip()
    if song.mode == "song" and not lyrics:
        raise HTTPException(422, "Add your own lyrics to create an AI song.", headers=NO_STORE)
    if song.style == "telangana-dappu" and (song.mode != "song" or song.language != "te"):
        raise HTTPException(422, "Telangana Dappu is for Telugu AI songs.", headers=NO_STORE)
    owner = client_key(request)
    budget(("music:start:global", 12, 3600), ("music:start:" + owner, 3, 3600))
    prompt = STYLES[song.style] + (", instrumental only, no vocals" if song.mode == "instrumental" else
                                   (", clear Telugu vocals" if song.language == "te" else ", clear Tamil vocals"))
    if song.idea.strip():
        prompt += ", " + song.idea.strip()
    if song.mode == "song" and song.melody_direction != "auto":
        prompt += " " + MELODY_DIRECTIONS[song.melody_direction]
        prompt += " Keep the original lyric order and make every word audible."
    if song.mode == "song" and song.language == "te":
        prompt += ". Sing clear native Telugu with distinct words, natural vowel lengths, and brief spaces between phrases."
        if song.style == "telangana-dappu":
            prompt += (
                " Keep the dappu fast but sing at a relaxed half-time pace. Use a close, dry solo lead"
                " above the drums, brief breaths at lyric line breaks, and flute replies only between lines."
                " Keep any group response on its own line, never over the lead. Do not add or repeat words."
            )
        hint = " ".join(song.pronunciation_hint.split())
        if hint:
            prompt += f" Pronunciation direction (not sung lyrics): {hint}"
    result = await engine(c, "/release_task", {
        "prompt": prompt, "lyrics": lyrics if song.mode == "song" else "[Instrumental]",
        "vocal_language": song.language, "audio_duration": song.seconds,
        "batch_size": 1, "audio_format": "mp3", "thinking": False, "use_random_seed": True,
    })
    data = result.get("data")
    task = data.get("task_id") if isinstance(data, dict) else None
    if not isinstance(task, str) or not JOB.fullmatch(task):
        raise HTTPException(502, "The music engine did not accept the job.", headers=NO_STORE)
    return JSONResponse({"token": sign(task, owner, c[2])}, status_code=202, headers=NO_STORE)


async def job_result(job, request, c):
    owner = client_key(request)
    task = verify(job.token, owner, c[2])
    budget(("music:read:" + owner, 35, 60))
    data = (await engine(c, "/query_result", {"task_id_list": [task]})).get("data")
    row = data[0] if isinstance(data, list) and data and isinstance(data[0], dict) else {}
    state = row.get("status")
    if state in (0, "0") or not row:
        return "pending", None
    if state not in (1, "1"):
        return "failed", None
    output = row.get("result")
    try:
        if isinstance(output, str):
            output = json.loads(output)
        first = output[0] if isinstance(output, list) and output else output
        f = first.get("file") if isinstance(first, dict) else None
        u = urlsplit(f) if isinstance(f, str) and len(f) < 1600 else None
        expected = urlsplit(c[0])
        if (not u or (u.scheme, u.netloc) not in (("", ""), (expected.scheme, expected.netloc))
                or u.path != "/v1/audio" or not u.query or u.fragment):
            return "failed", None
        return "ready", "/v1/audio?" + u.query
    except ValueError:
        return "failed", None


@router.post("/status")
async def status(job: Job, request: Request):
    state, _ = await job_result(job, request, get_config())
    return JSONResponse({"state": state}, headers=NO_STORE)


@router.post("/download")
async def download(job: Job, request: Request):
    c = get_config()
    state, path = await job_result(job, request, c)
    if state != "ready":
        raise HTTPException(409, "The music file is not ready.", headers=NO_STORE)
    data = bytearray()
    try:
        async with httpx.AsyncClient(timeout=16, follow_redirects=False) as client:
            async with client.stream("GET", c[0] + path, headers={"Authorization": "Bearer " + c[1]}) as r:
                r.raise_for_status()
                if r.headers.get("content-type", "").split(";", 1)[0] not in ("audio/mpeg", "audio/mp3", "application/octet-stream"):
                    raise ValueError()
                async for chunk in r.aiter_bytes():
                    if len(data) + len(chunk) > MAX_AUDIO:
                        raise ValueError()
                    data.extend(chunk)
        if len(data) < 1000 or not (data[:3] == b"ID3" or (data[0] == 255 and data[1] & 224 == 224)):
            raise ValueError()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "WaveRise could not retrieve the MP3.", headers=NO_STORE) from None
    return Response(bytes(data), media_type="audio/mpeg", headers=NO_STORE)
