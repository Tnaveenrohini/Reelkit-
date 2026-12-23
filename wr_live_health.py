"""Owner's bounded health observations, not an always-on uptime SLA.

Only fixed public WaveRise URLs are probed; no submitted URL, redirect,
visitor identifier, request content or response body is stored or returned.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
import secrets
import time

import httpx
from fastapi import HTTPException, Request

from wr_store import STORE, StoreError

ORIGIN = "https://www.waverise.in"
TARGETS = (
    ("home", "Homepage", "/"),
    ("api", "Public API health", "/api/health"),
    ("photo", "Photo MB to KB", "/photo-mb-to-kb"),
    ("motion", "Motion Studio", "/motion-studio"),
    ("ringtone", "Reel to ringtone", "/reel-to-ringtone"),
    ("status", "WhatsApp Status Splitter (Telugu)", "/te/whatsapp-status-splitter"),
)
HISTORY = "live-health:history"
LEASE = "live-health:lease"
KEEP = 240
WINDOW = 7 * 86400
ROUTINE_INTERVAL = 45 * 60
MANUAL_INTERVAL = 60
TIMEOUT = 3.0
OP_NAMES = {
    "info": "Media information", "download": "Media download", "mp3": "Video to MP3",
    "ringtone": "Ringtone", "clip": "Video clip", "gif": "GIF", "shrink": "Compression",
    "convert": "Video convert", "frame": "Video frame", "status": "Status split",
    "sticker": "Sticker", "crop": "Crop", "enhance-preview": "Enhance preview",
    "enhance": "Enhance", "bgremove": "Background remover",
}
SOURCES = ("server", "visitor", "browser", "ai", "check")
ISSUES = ("HTTP error", "API health invalid", "Timed out", "Connection failed")


def probe(target, client):
    key, _, path = target
    started = time.monotonic()
    status = None
    elapsed = None
    reason = ""
    ok = False
    try:
        with client.stream("GET", ORIGIN + path) as response:
            status = response.status_code
            # Time to HTTP response headers, not full-page rendering time.
            elapsed = round((time.monotonic() - started) * 1000)
            if not 200 <= status < 300:
                reason = "HTTP error"
            elif key == "api":
                body = bytearray()
                # The public health contract is tiny. Reject oversized or
                # slowly streamed bodies; do not save any of the content.
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 8192 or time.monotonic() - started > TIMEOUT * 3:
                        break
                else:
                    try:
                        parsed = json.loads(body)
                        ok = isinstance(parsed, dict) and parsed.get("ok") is True
                    except (ValueError, TypeError):
                        pass
                if not ok:
                    reason = "API health invalid"
            else:
                ok = True
    except httpx.TimeoutException:
        reason = "Timed out"
    except httpx.HTTPError:
        reason = "Connection failed"
    if elapsed is None:
        elapsed = round((time.monotonic() - started) * 1000)
    return {"id": key, "ok": ok, "status": status, "latency_ms": elapsed, "reason": reason}


def collect():
    # Independent short waits, no redirects, no cookie or .netrc inheritance.
    # Parallel requests to known read-only pages keep checks short and bounded.
    with httpx.Client(timeout=httpx.Timeout(TIMEOUT), follow_redirects=False, trust_env=False,
                      headers={"User-Agent": "WaveRise-Health-Monitor/1", "Cache-Control": "no-cache"},
                      limits=httpx.Limits(max_connections=len(TARGETS))) as client:
        with ThreadPoolExecutor(max_workers=len(TARGETS)) as pool:
            rows = list(pool.map(lambda target: probe(target, client), TARGETS))
    return {"checked_at": int(time.time()), "rows": rows}


def _count(value):
    return value if type(value) is int and value >= 0 else 0


def _sample(data):
    if not isinstance(data, dict) or type(data.get("checked_at")) is not int:
        return None
    if not isinstance(data.get("rows"), list):
        return None
    by_key = {r.get("id"): r for r in data["rows"] if isinstance(r, dict) and isinstance(r.get("id"), str)}
    rows = []
    for key, _, _ in TARGETS:
        row = by_key.get(key)
        if not row or type(row.get("ok")) is not bool:
            continue
        code = row.get("status")
        latency = row.get("latency_ms")
        reason = row.get("reason", "")
        rows.append({"id": key, "ok": row["ok"],
                     "status": code if type(code) is int and 100 <= code <= 599 else None,
                     "latency_ms": latency if type(latency) is int and 0 <= latency <= 60000 else None,
                     "reason": reason if isinstance(reason, str) and reason in ISSUES else ""})
    return {"checked_at": data["checked_at"], "rows": rows} if rows else None


def _history():
    if not STORE.ok:
        return []
    return sorted((s for row in STORE.lrange(HISTORY, KEEP) if (s := _sample(row))),
                  key=lambda row: row["checked_at"], reverse=True)


def _run(min_interval, now=None):
    now = int(time.time()) if now is None else now
    if not STORE.ok:
        raise HTTPException(503, "Health history database unavailable.")
    # Check again while holding a short lease so concurrent requests cannot
    # start duplicate batches. Do not replace a different run's lease.
    latest = [sample for row in STORE.lrange(HISTORY, 1) if (sample := _sample(row))]
    if latest and 0 <= now - latest[0]["checked_at"] < min_interval:
        return None
    token = secrets.token_hex(12)
    lease = STORE.k(LEASE)
    if not STORE.cmd("SET", lease, token, "NX", "EX", 90):
        return None
    try:
        latest = [sample for row in STORE.lrange(HISTORY, 1) if (sample := _sample(row))]
        if latest and 0 <= now - latest[0]["checked_at"] < min_interval:
            return None
        sample = _sample(collect())
        if not sample or len(sample["rows"]) != len(TARGETS):
            raise HTTPException(503, "The health check could not finish. Previous observations are unchanged.")
        STORE.push(HISTORY, sample, keep=KEEP)
        return sample
    finally:
        try:
            STORE.compare_write([(["GET", lease], token)], [["DEL", lease]])
        except StoreError:
            pass


def run_if_due():
    """Called by existing Wavi routine; no more than once every 45 minutes."""
    # Local-memory tests/development and Vercel previews must never cause
    # probes of the live production domain from a routine operation.
    if not STORE.ok or STORE.kind != "upstash" or os.getenv("VERCEL_ENV", "production") != "production":
        return None
    return _run(ROUTINE_INTERVAL)


def tool_metrics(now):
    # Existing operation counters are server-side aggregates only. They do not
    # cover every browser-local action. No raw error record or visitor URL.
    day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
    if not STORE.ok:
        return {"available": False, "day": day, "rows": []}
    try:
        import wr_manage
        data = wr_manage.statistics(1)
        groups = {}
        for row in data.get("rows", []):
            op = row.get("operation")
            if not isinstance(op, str):
                continue
            key = op if op in OP_NAMES else "other"
            agg = groups.setdefault(key, {"id": key, "name": OP_NAMES.get(key, "Other measured operations"),
                                           "requests": 0, "success": 0, "failures": 0, "total_ms": 0})
            for output, field in (("requests", "requests"), ("success", "success"),
                                  ("failures", "failure"), ("total_ms", "milliseconds")):
                agg[output] += _count(row.get(field))
        # Omit rows with no measured requests, never infer success from silence.
        rows = sorted((r for r in groups.values() if r["requests"] > 0),
                      key=lambda r: (-r["failures"], -r["requests"], r["id"]))
        for row in rows:
            row["average_ms"] = round(row.pop("total_ms") / row["requests"])
        return {"available": bool(data.get("available")), "day": day, "rows": rows}
    except (StoreError, KeyError, ValueError, TypeError, AttributeError):
        return {"available": False, "day": day, "rows": []}


def report_counts():
    if not STORE.ok:
        return {"available": False, "day": None}
    try:
        import wr_bot
        rows = wr_bot.day_counts(1)
        if not rows:
            return {"available": False, "day": None}
        row = rows[-1]
        # Only the expected aggregate fields are returned.
        return {"available": True, "day": row.get("day"),
                "counts": {key: _count(row.get(key)) for key in SOURCES}}
    except (StoreError, KeyError, ValueError, TypeError, AttributeError):
        return {"available": False, "day": None}


def wavi_summary():
    if not STORE.ok:
        return None
    try:
        saved = STORE.get_json("wavi:ops:last")
        if not isinstance(saved, dict) or type(saved.get("checked_at")) is not int:
            return None
        repair = saved.get("repair", {})
        if not isinstance(repair, dict) or type(repair.get("open_groups")) is not int or type(repair.get("eligible")) is not int:
            return None
        return {"checked_at": saved["checked_at"], "open_groups": _count(repair.get("open_groups")),
                "eligible": _count(repair.get("eligible"))}
    except StoreError:
        return None


def status(now=None):
    now = int(time.time()) if now is None else now
    try:
        history = _history()
        storage = STORE.ok
    except StoreError:
        history = []
        storage = False
    last = history[0] if history else None
    recent = [row for row in history if 0 <= now - row["checked_at"] <= WINDOW]
    checks = []
    for key, name, path in TARGETS:
        rows = [r for sample in recent for r in sample["rows"] if r["id"] == key]
        latest = next((r for r in (last or {}).get("rows", []) if r["id"] == key), None)
        passed = sum(r["ok"] for r in rows)
        checks.append({"id": key, "name": name, "path": path, "latest": latest,
                       "samples": len(rows), "passed": passed})
    return {"storage": storage, "checked_at": last["checked_at"] if last else None,
            "stale": bool(last and now - last["checked_at"] > ROUTINE_INTERVAL * 2),
            "window_days": 7, "samples": len(recent), "checks": checks,
            "history": [{"checked_at": row["checked_at"],
                         "passed": sum(r["ok"] for r in row["rows"]),
                         "checked": len(row["rows"])} for row in recent[:20]],
            "tool_metrics": tool_metrics(now), "reports": report_counts(), "wavi": wavi_summary()}


def install(app, A):
    def owner(request, write=False):
        s = A.require(request, write)
        if s["role"] != "owner":
            raise HTTPException(403, "Only the owner can see or run Live Health Monitor.")
        return s

    @app.get("/api/admin/live-health", include_in_schema=False)
    def live_health(request: Request):
        owner(request)
        return A.admin_json(status())

    @app.post("/api/admin/live-health/run", include_in_schema=False)
    def run_health(request: Request):
        session = owner(request, True)
        A.rate_limit("live-health-run", 12, 3600)
        try:
            sample = _run(MANUAL_INTERVAL)
        except StoreError:
            raise HTTPException(503, "Health history database unavailable.") from None
        if sample:
            A.audit(request, session["email"], "live_health_check", {"passed": sum(r["ok"] for r in sample["rows"]),
                                                                     "checked": len(sample["rows"])})
        return A.admin_json({**status(), "ran": bool(sample)})
