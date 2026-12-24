"""Owner-only read model for the Wavi Mission Control dashboard.

Reads recorded observations. It never runs a job, polls external services,
reveals secrets or claims a configured schedule has actually executed.
"""
import time
from fastapi import HTTPException, Request
from wr_store import STORE, StoreError
import wr_continuity as continuity
import wr_live_health as health
import wr_ops as ops

DEV_STATES = {"no-eligible-repair", "developer-not-connected", "daily-limit",
              "not-started-check-developer", "queued", "in_progress", "completed",
              "success", "failed", "requested", "waiting", "unknown"}

def count(v):
    return v if type(v) is int and v >= 0 else None

def snapshot(cron_configured, now=None):
    now = int(time.time()) if now is None else now
    c = continuity.status(cron_configured, now)
    out = {"observed_at": now, "storage": STORE.ok, "continuity": c,
           "operations": None, "health": None,
           "schedules": {"daily_maintenance": "0 3 * * *",
                         "public_health": "37 * * * *", "safe_repair": "43 * * * *"}}
    if not STORE.ok:
        return out
    try:
        raw = STORE.get_json(ops.KEY)
        stamp = raw.get("checked_at") if isinstance(raw, dict) else None
        if type(stamp) is int and 0 < stamp <= now:
            support = raw.get("support") if isinstance(raw.get("support"), dict) else {}
            repair = raw.get("repair") if isinstance(raw.get("repair"), dict) else {}
            dev = raw.get("developer") if isinstance(raw.get("developer"), dict) else {}
            state = dev.get("state")
            out["operations"] = {
                "checked_at": stamp, "stale": now - stamp > 36 * 3600,
                "drafts_prepared": count(support.get("drafts_prepared")),
                "needs_review": count(support.get("needs_review")),
                "open_groups": count(repair.get("open_groups")),
                "eligible": count(repair.get("eligible")),
                "developer_state": state if isinstance(state,str) and state in DEV_STATES else "unknown",
            }
        rows = health._history()
        if rows and 0 < rows[0]["checked_at"] <= now:
            latest = rows[0]
            out["health"] = {"checked_at": latest["checked_at"],
                             "available": sum(r["ok"] for r in latest["rows"]),
                             "checked": len(latest["rows"]),
                             "stale": now - latest["checked_at"] > health.ROUTINE_INTERVAL * 2}
    except StoreError:
        out["storage"] = False
    return out

def install(app, admin):
    @app.get("/api/admin/mission-control", include_in_schema=False)
    def mission(request: Request):
        if admin.require(request)["role"] != "owner":
            raise HTTPException(403, "Only the owner can view Mission Control.")
        return admin.admin_json(snapshot(bool(admin.cfg()["cron"])))
