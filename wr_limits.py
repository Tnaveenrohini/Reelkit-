"""Request limits for public tools and authentication."""
import hashlib
import ipaddress
import math
import os
import threading
import time

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect

from wr_store import RATE_LIMIT, STORE, StoreError


def _address(value):
    if "%" in value:
        return None
    try:
        ip = ipaddress.ip_address(value.strip())
    except ValueError:
        return None
    return (ip.ipv4_mapped or ip) if isinstance(ip, ipaddress.IPv6Address) else ip


def client_ip(request):
    peer = request.client.host if request.client else "?"
    if os.getenv("VERCEL") == "1":
        # Vercel overwrites these headers at its ingress. Elsewhere use the ASGI peer.
        for name in ("x-vercel-forwarded-for", "x-forwarded-for"):
            forwarded = _address(request.headers.get(name, ""))
            if forwarded is not None:
                return str(forwarded)
    return str(_address(peer) or peer)[:64]


def client_key(request):
    value = client_ip(request)
    address = _address(value)
    if isinstance(address, ipaddress.IPv6Address):
        value = str(ipaddress.IPv6Network((address, 64), strict=False))
    return hashlib.sha256(value.encode()).hexdigest()[:24]


_fallback_lock = threading.Lock()
_fallback = {}
_fallback_cleanup = 0
_FALLBACK_CAPACITY = 10000


def _local_retry(keys, rules, now):
    global _fallback_cleanup
    with _fallback_lock:
        if now >= _fallback_cleanup:
            for key, (_, expiry) in list(_fallback.items()):
                if expiry <= now:
                    del _fallback[key]
            _fallback_cleanup = now + 30
        counts = [_fallback.get(key, (0, 0))[0] for key in keys]
        retry = max((wait for (limit, wait), count in zip(rules, counts) if count >= limit), default=0)
        if retry:
            return retry
        if len(_fallback) + sum(key not in _fallback for key in keys) > _FALLBACK_CAPACITY:
            return math.ceil(_fallback_cleanup - now)
        for key, count, (_, wait) in zip(keys, counts, rules):
            _fallback[key] = (count + 1, now + wait + 5)
        return 0


def check_rate_limits(*limits, require_shared=False):
    """Reserve all budgets for one request, or return the longest wait if any is full."""
    if require_shared and STORE.kind != "upstash":
        raise StoreError("Shared rate limiter is required")
    now = time.time()
    keys, rules = [], []
    for bucket, limit, window in limits:
        slot = int(now // window)
        keys.append(STORE.k(f"rl:{bucket}:{slot}"))
        rules.append((limit, math.ceil((slot + 1) * window - now)))
    try:
        retry = int(STORE.cmd("EVAL", RATE_LIMIT, len(keys), *keys, *(arg for rule in rules for arg in rule)))
    except StoreError:
        if require_shared:
            raise
        retry = _local_retry(keys, rules, now)
    if retry:
        raise HTTPException(429, "Too many requests. Wait a moment and try again.",
                            headers={"Retry-After": str(retry), "Cache-Control": "no-store"})


def rate_limit(bucket, limit, window):
    check_rate_limits((bucket, limit, window))


class PublicBodyLimits:
    limits = {
        "/info": 16 * 1024,
        "/api/info": 16 * 1024,
        "/api/music/jobs": 12 * 1024,
        "/api/music/status": 1024,
        "/api/music/download": 1024,
        "/help": 64 * 1024,
        "/api/help": 64 * 1024,
        "/api/admin/bot/developer": 8 * 1024,
        "/api/batches": 256 * 1024,
        "/api/contact": 8000,
        "/api/err": 8 * 1024,
        "/api/c/login": 8 * 1024,
        "/api/c/signup": 8 * 1024,
    }

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        limit = self.limits.get(scope["path"].rstrip("/"))
        if limit is None:
            return await self.app(scope, receive, send)

        request = Request(scope, receive)
        reject = JSONResponse({"detail": "The request is too large."}, status_code=413,
                              headers={"Cache-Control": "no-store"})
        try:
            declared = int(request.headers.get("content-length", "0"))
        except ValueError:
            declared = 0
        if declared > limit:
            return await reject(scope, receive, send)

        body = bytearray()
        try:
            async for chunk in request.stream():
                if len(body) + len(chunk) > limit:
                    return await reject(scope, receive, send)
                body.extend(chunk)
        except ClientDisconnect:
            return

        pending = True

        async def read():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, read, send)
