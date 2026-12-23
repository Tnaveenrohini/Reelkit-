"""Bounded, website-owned maintenance heartbeat. No ChatGPT connection required."""
import time
from datetime import datetime, timezone, timedelta
from wr_store import STORE, StoreError

KEY = "wavi:continuity:last"
STAGES = ("seo", "operations", "growth")
STATES = frozenset(("pending", "passed", "failed", "skipped", "partial"))
STALE = 36 * 3600
IST = timezone(timedelta(hours=5, minutes=30))

def begin(now=None):
    return {"started_at": int(time.time() if now is None else now),
            "finished_at": None, "stages": {k:"pending" for k in STAGES}}

def save(row):
    """Best-effort heartbeat; never store exception text, secrets or visitor records."""
    if STORE.ok:
        try:
            STORE.set_json(KEY, row)
        except StoreError:
            pass

def status(cron_configured, now=None):
    now = int(time.time() if now is None else now)
    result = {"configured": bool(cron_configured), "storage": STORE.ok, "last": None,
              "state":"not-configured" if not cron_configured else "not-observed"}
    if not STORE.ok:
        result["state"] = "storage-unavailable"
        return result
    try:
        row = STORE.get_json(KEY)
    except StoreError:
        result["state"] = "storage-unavailable"
        return result
    if not isinstance(row, dict): return result
    started, finished, stages = row.get("started_at"), row.get("finished_at"), row.get("stages")
    if type(started) is not int or not 0 < started <= now or not isinstance(stages,dict): return result
    valid_stages = {k: stages.get(k) if isinstance(stages.get(k),str) and stages.get(k) in STATES else "pending" for k in STAGES}
    valid_end = finished if type(finished) is int and started <= finished <= now else None
    result["last"] = {"started_at":started,"finished_at":valid_end,"stages":valid_stages}
    if not cron_configured: return result
    if now-started > STALE: result["state"] = "stale"
    elif not valid_end: result["state"] = "incomplete"
    elif all(v=="passed" for v in valid_stages.values()): result["state"]="completed"
    else: result["state"]="partial"
    return result

def summary(cron_configured):
    d = status(cron_configured)
    names = {"not-configured":"Cron secret not configured", "not-observed":"No recorded cron invocation since upgrade",
             "storage-unavailable":"Heartbeat storage unavailable", "stale":"Last recorded invocation is older than 36 hours",
             "incomplete":"Last invocation did not record completion", "completed":"Last recorded invocation completed all stages",
             "partial":"Last recorded invocation had failed or skipped stages"}
    s = names[d["state"]] + "."
    if d["last"]:
        row = d["last"]
        s += " Last started " + datetime.fromtimestamp(row["started_at"], IST).strftime("%d %b %Y %H:%M IST") + "."
        s += " Stage executions (not proof all health checks passed): " + ", ".join(k + " " + v for k,v in row["stages"].items()) + "."
    return (s + " WaveRise's configured daily cron is independent of ChatGPT; scheduled execution still depends on hosting. "
            "Public checks and exact safe repairs are separate GitHub workflows. "
            "New code, unverified errors and external replies still require review; this is not a replacement for a human developer.")
