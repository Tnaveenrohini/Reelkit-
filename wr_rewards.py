"""WaveRise community event points, moderation and private gift-card claims."""
import hashlib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

import wr_admin as A
from wr_store import STORE, StoreError

POINTS_REQUIRED, GIFT_VALUE, CHARITY_PERCENT = 1000, 100, 60
PUBLISH_POINTS, DOWNLOAD_POINTS, DOWNLOADS_PER_DAY = 50, 5, 10
EVENT_DAYS, CLAIM_DAYS, FIRST_BATCH = 30, 7, 5
COUPON_PURPOSE = "community-rewards"
IST = timezone(timedelta(hours=5, minutes=30))


def key(name):
    return STORE.k("rewards:" + name)


def community_key(name):
    return STORE.k("c:" + name)


def encode(value):
    return json.dumps(value, ensure_ascii=False)


def no_store(data):
    return JSONResponse(data, headers={"Cache-Control": "private, no-store"})


def new_event(capacity):
    now = int(time.time())
    return {"starts": now, "ends": now + EVENT_DAYS * 86400, "capacity": capacity}


def settings():
    return STORE.get_json("rewards:event") if STORE.ok else None


def bootstrap():
    event = settings()
    if event is None and os.getenv("VERCEL_ENV") == "production" and STORE.kind == "upstash":
        from wr_comm import ready

        if ready():
            event = new_event(FIRST_BATCH)
            if not STORE.cmd("SET", key("event"), encode(event), "NX"):
                event = settings()
    return event


def active(event):
    return bool(event and event["starts"] <= time.time() < event["ends"])


def claim_deadline(event):
    return event["ends"] + CLAIM_DAYS * 86400 if event else 0


def verified(uid):
    return bool(uid and STORE.cmd("GET", community_key(f"everified:{uid}")) == "1")


def upload_submission(uid, item_id, data, now):
    """Append the review index alongside ordinary publication when the event is live."""
    if not active(bootstrap()) or not verified(uid):
        return None, None
    fingerprint = hashlib.sha256(data).hexdigest()
    return fingerprint, ["ZADD", key("review"), now, item_id]


def snapshot(**reads):
    commands = list(reads.values())
    values = STORE.batch(commands)
    return dict(zip(reads, values)), list(zip(commands, values))


def retry():
    raise HTTPException(409, "The event just changed. Please try again.")


def review_publication(item_id, approve):
    item_key = community_key(f"item:{item_id}")
    for _ in range(6):
        row, checks = snapshot(event=["GET", key("event")], item=["GET", item_key],
                               approved=["HGET", key("approved"), item_id], skipped=["HGET", key("skipped"), item_id])
        if row["approved"] or row["skipped"]:
            return False
        if not approve:
            if STORE.compare_write(checks, [["HSET", key("skipped"), item_id, "1"], ["ZREM", key("review"), item_id]]):
                return False
            continue
        item = json.loads(row["item"]) if row["item"] else None
        if not row["event"] or not item or item["status"] != "live" or not item.get("reward_fingerprint"):
            raise HTTPException(409, "Only live event uploads can earn publication points.")
        uid, fingerprint = item["user_id"], item["reward_fingerprint"]
        state, verify = snapshot(owner=["GET", community_key(f"everified:{uid}")], fingerprint=["HGET", key("files"), fingerprint])
        if state["owner"] != "1":
            raise HTTPException(409, "The uploader needs to verify their account with Google.")
        if state["fingerprint"]:
            raise HTTPException(409, "This file already earned points on another upload.")
        writes = [["HSET", key("files"), fingerprint, item_id], ["HSET", key("approved"), item_id, fingerprint],
                  ["HINCRBY", key("balance"), uid, PUBLISH_POINTS], ["ZINCRBY", key("earned"), PUBLISH_POINTS, uid],
                  ["ZREM", key("review"), item_id]]
        if STORE.compare_write(checks + verify, writes):
            return True
    retry()


def record_download(uid, item_id, fingerprint, raw_item):
    item_key = community_key(f"item:{item_id}")
    seen = key(f"downloaded:{uid}")
    daily = key("daily:" + datetime.now(IST).date().isoformat())
    for _ in range(6):
        row, checks = snapshot(event=["GET", key("event")], item=["GET", item_key], file=["HGET", key("approved"), item_id],
                               counted=["HGET", seen, fingerprint], daily=["HGET", daily, uid],
                               member=["GET", community_key(f"everified:{uid}")])
        event = json.loads(row["event"]) if row["event"] else None
        if (not active(event) or row["item"] != raw_item or row["file"] != fingerprint or row["counted"]
                or int(row["daily"] or 0) >= DOWNLOADS_PER_DAY or row["member"] != "1"):
            return 0
        writes = [["HSET", seen, fingerprint, "1"], ["HINCRBY", daily, uid, 1], ["EXPIRE", daily, 2 * 86400],
                  ["HINCRBY", key("balance"), uid, DOWNLOAD_POINTS], ["ZINCRBY", key("earned"), DOWNLOAD_POINTS, uid]]
        if STORE.compare_write(checks, writes):
            return DOWNLOAD_POINTS
    return 0


def claim_public(row):
    if not row:
        return None
    result = {"status": row["status"], "created": row["created"]}
    if row["status"] == "fulfilled":
        result["code"] = A.decrypt(row["code"], COUPON_PURPOSE)
    return result


def claim_coupon(uid):
    for _ in range(6):
        row, checks = snapshot(event=["GET", key("event")], balance=["HGET", key("balance"), uid],
                               claim=["HGET", key("claims"), uid], used=["GET", key("used")],
                               member=["GET", community_key(f"everified:{uid}")])
        if row["member"] != "1":
            raise HTTPException(403, "Sign in with Google to claim an event reward.")
        existing = json.loads(row["claim"]) if row["claim"] else None
        if existing and existing["status"] in {"pending", "fulfilled"}:
            return claim_public(existing)
        event = json.loads(row["event"]) if row["event"] else None
        if time.time() >= claim_deadline(event):
            raise HTTPException(409, "Coupon claims are closed.")
        if int(row["balance"] or 0) < POINTS_REQUIRED:
            raise HTTPException(409, f"You need {POINTS_REQUIRED:,} available points to claim a coupon.")
        used = int(row["used"] or 0)
        if used >= event["capacity"]:
            raise HTTPException(409, "All coupons in this batch have been reserved.")
        claim = {"status": "pending", "created": int(time.time())}
        writes = [["SET", key("used"), used + 1], ["HINCRBY", key("balance"), uid, -POINTS_REQUIRED],
                  ["HSET", key("claims"), uid, encode(claim)], ["ZADD", key("claim_queue"), claim["created"], uid]]
        if STORE.compare_write(checks, writes):
            return claim_public(claim)
    retry()


def complete_claim(uid, approve, code):
    if approve and not re.fullmatch(r"[A-Za-z0-9-]{8,40}", code):
        raise HTTPException(400, "Enter a valid Amazon.in gift card code.")
    digest = hashlib.sha256(code.replace("-", "").upper().encode()).hexdigest() if approve else ""
    for _ in range(6):
        state, checks = snapshot(claim=["HGET", key("claims"), uid], used=["GET", key("used")],
                                 code=["HGET", key("codes"), digest], member=["GET", community_key(f"everified:{uid}")])
        row = json.loads(state["claim"]) if state["claim"] else None
        if not row or row["status"] != "pending":
            raise HTTPException(409, "This coupon request was already reviewed or is missing.")
        if approve and state["member"] != "1":
            raise HTTPException(409, "This participant no longer has a verified account.")
        if state["code"]:
            raise HTTPException(409, "This gift code has already been issued.")
        row["status"] = "fulfilled" if approve else "declined"
        writes = [["ZREM", key("claim_queue"), uid]]
        if approve:
            row["code"] = A.encrypt(code, COUPON_PURPOSE)
            writes.append(["HSET", key("codes"), digest, uid])
        else:
            writes += [["SET", key("used"), int(state["used"] or 1) - 1],
                       ["HINCRBY", key("balance"), uid, POINTS_REQUIRED]]
        writes.append(["HSET", key("claims"), uid, encode(row)])
        if STORE.compare_write(checks, writes):
            return
    retry()


def people(ids):
    if not ids:
        return {}
    rows = STORE.cmd("MGET", *(community_key(f"user:{uid}") for uid in ids)) or []
    return {uid: json.loads(row) for uid, row in zip(ids, rows) if row}


def public_event(uid):
    event = bootstrap()
    if not event:
        return {"available": False}
    ids_and_scores = STORE.cmd("ZREVRANGE", key("earned"), 0, 9, "WITHSCORES") or []
    ids = [str(uid) for uid in ids_and_scores[::2]]
    profiles = people(ids)
    leaderboard = [{"username": profiles[uid]["username"], "points": int(float(score))}
                   for uid, score in zip(ids, ids_and_scores[1::2]) if uid in profiles]
    result = {"available": True, "active": active(event), "ends": event["ends"], "capacity": event["capacity"],
              "claim_deadline": claim_deadline(event), "claims_open": time.time() < claim_deadline(event),
              "remaining": max(0, event["capacity"] - int(STORE.cmd("GET", key("used")) or 0)),
              "points_required": POINTS_REQUIRED, "gift_value": GIFT_VALUE, "charity_percent": CHARITY_PERCENT,
              "publish_points": PUBLISH_POINTS, "download_points": DOWNLOAD_POINTS, "download_cap": DOWNLOADS_PER_DAY,
              "leaderboard": leaderboard, "member": None}
    if uid:
        balance, claim = STORE.batch([["HGET", key("balance"), uid], ["HGET", key("claims"), uid]])
        result["member"] = {"eligible": verified(uid), "balance": int(balance or 0),
                            "claim": claim_public(json.loads(claim)) if claim else None}
    return result


def read_media(item, comm):
    size = item["size"]
    if not 200 <= size <= comm.MAX_AUDIO:
        raise HTTPException(502, "The download could not be read.")
    url = item["url"]
    try:
        if not comm.hosted() and url.startswith("/api/c/devfile/"):
            root = comm.LOCAL_DIR.resolve()
            path = (root / url.removeprefix("/api/c/devfile/")).resolve()
            if not path.is_relative_to(root):
                raise HTTPException(502, "The download could not be read.")
            with path.open("rb") as stream:
                data = stream.read(size + 1)
        else:
            host = urlsplit(url)
            if host.scheme != "https" or not (host.hostname or "").endswith(".public.blob.vercel-storage.com"):
                raise HTTPException(502, "The download could not be read.")
            data = bytearray()
            with comm.HTTP.stream("GET", url, follow_redirects=False) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes(64 * 1024):
                    if len(data) + len(chunk) > size:
                        break
                    data.extend(chunk)
                else:
                    if len(data) == size:
                        return bytes(data)
            raise HTTPException(502, "The download could not be read.")
    except (httpx.HTTPError, OSError):
        raise HTTPException(502, "The download is temporarily unavailable. Please try again.") from None
    if len(data) != size:
        raise HTTPException(502, "The download could not be read.")
    return data


class Launch(BaseModel):
    coupon_count: int = Field(ge=1, le=1000)


class SubmissionReview(BaseModel):
    approve: bool


class ClaimReview(BaseModel):
    approve: bool
    code: str = Field(default="", max_length=40)


def install(app, comm):
    @app.get("/api/c/rewards", include_in_schema=False)
    def rewards(request: Request, summary: bool = False):
        if not comm.ready():
            return no_store({"available": False})
        A.rate_limit("reward-view:" + A.client_key(request), 120, 60)
        user = comm.current(request)
        uid = user["id"] if user else None
        if summary:
            event = bootstrap()
            return no_store({"available": bool(event), "active": active(event), "eligible": bool(event and verified(uid))})
        return no_store(public_event(uid))

    @app.post("/api/c/rewards/items/{item_id}/download", include_in_schema=False)
    def reward_download(item_id: int, request: Request):
        comm.need_ready()
        comm.same_site(request)
        user = comm.need_user(request)
        uid = user["id"]
        A.check_rate_limits(("reward-download:" + A.client_key(request), 45, 60),
                            ("reward-download-user:" + uid, 45, 60), ("reward-download:all", 400, 60))
        data, _ = snapshot(item=["GET", community_key(f"item:{item_id}")], fingerprint=["HGET", key("approved"), item_id])
        item = json.loads(data["item"]) if data["item"] else None
        if not item or item["status"] != "live":
            raise HTTPException(404, "This upload is no longer available.")
        if not data["fingerprint"] or not active(bootstrap()) or not verified(uid) or item["user_id"] == uid:
            raise HTTPException(409, "This download does not earn event points.")
        media = read_media(item, comm)
        try:
            points = record_download(uid, item_id, data["fingerprint"], data["item"])
        except StoreError:
            points = 0
        try:
            STORE.cmd("HINCRBY", community_key("cnt"), f"d:{item_id}", 1)
        except StoreError:
            pass
        return Response(media, media_type=item["mime"], headers={"Cache-Control": "private, no-store",
                        "Content-Disposition": "attachment", "X-WaveRise-Points": str(points)})

    @app.post("/api/c/rewards/claim", include_in_schema=False)
    def redeem(request: Request):
        comm.need_ready()
        comm.same_site(request)
        user = comm.need_user(request)
        A.rate_limit("reward-claim:" + user["id"], 10, 3600)
        return no_store({"claim": claim_coupon(user["id"])})

    @app.get("/api/admin/rewards", include_in_schema=False)
    def manage(request: Request):
        A.require(request)
        A.need_store()
        ids = STORE.cmd("ZRANGE", key("review"), 0, 59) or []
        rows = comm.get_items(ids)
        pending = [{"id": i, "title": row["title"] if row else "Removed upload", "kind": row["kind"] if row else "ringtone",
                    "live": bool(row and row["status"] == "live")} for i, row in zip(ids, rows)]
        queue = STORE.cmd("ZRANGE", key("claim_queue"), 0, 59) or []
        members = people(queue)
        return A.admin_json({"event": bootstrap(), "active": active(settings()), "used": int(STORE.cmd("GET", key("used")) or 0),
                             "pending": pending, "claims": [{"id": uid, "username": members.get(uid, {}).get("username", "Removed account")} for uid in queue],
                             "first_batch": FIRST_BATCH})

    @app.post("/api/admin/rewards/launch", include_in_schema=False)
    def launch(body: Launch, request: Request):
        session = A.require(request, True)
        comm.need_ready()
        if not STORE.cmd("SET", key("event"), encode(new_event(body.coupon_count)), "NX"):
            raise HTTPException(409, "This event has already started.")
        A.audit(request, session["email"], "rewards_launched", {"coupon_count": body.coupon_count})
        return A.admin_json({"ok": True})

    @app.post("/api/admin/rewards/close", include_in_schema=False)
    def close(request: Request):
        session = A.require(request, True)
        A.need_store()
        command = ["GET", key("event")]
        raw = STORE.cmd(*command)
        event = json.loads(raw) if raw else None
        if active(event):
            event["ends"] = int(time.time())
            if not STORE.compare_write([(command, raw)], [["SET", key("event"), encode(event)]]):
                retry()
            A.audit(request, session["email"], "rewards_closed")
        return A.admin_json({"ok": True})

    @app.post("/api/admin/rewards/uploads/{item_id}", include_in_schema=False)
    def review(item_id: int, body: SubmissionReview, request: Request):
        session = A.require(request, True)
        A.need_store()
        awarded = review_publication(item_id, body.approve)
        A.audit(request, session["email"], "rewards_upload_reviewed", {"item": item_id, "awarded": awarded})
        return A.admin_json({"awarded": awarded})

    @app.post("/api/admin/rewards/claims/{uid}", include_in_schema=False)
    def fulfill(uid: str, body: ClaimReview, request: Request):
        session = A.require(request, True)
        A.need_store()
        complete_claim(uid, body.approve, body.code.strip())
        A.audit(request, session["email"], "rewards_claim_reviewed", {"member": uid, "approved": body.approve})
        return A.admin_json({"ok": True})
