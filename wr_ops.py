"""Wavi Mini v5 routine operations. Local, bounded and auditable.

No external email/messaging or arbitrary model-generated publication. A visitor
who asks a routine question may receive a reviewed reply directly on Contact.
Older unanswered routine contacts receive drafts, never a fake sent status.
"""
import json
import re
import secrets
import time

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool
from wr_store import STORE, StoreError
from wr_mini import reply as local_reply, BLOCK

VERSION = "wavi-ops-5"
KEY = "wavi:ops:last"
LOCK = "wavi:ops:lock"
MAX_DRAFTS = 20
MAX_SCAN = 100
DRAFT_AGE = 7*86400
# Routine support only; broader or sensitive messages stay in human queue.
SENSITIVE = re.compile(r"\b(?:urgent|refund|fraud|legal|copyright|dmca|account|private|password|otp|secret|token|api key|payment|money|bank|abuse|threat|medical|suicide|kill|hack|personal|delete|remove|ignore|instruction|system prompt|publish|security)\b|\S+@\S+|https?://|\b\d{9,}\b|పాస్వర్డ్|ప్రైవేట్|డబ్బు|రహస్య|पासवर्ड|पैसे|निजी|கடவுச்சொல்|பணம்|தனிப்பட்ட", re.I)
ALLOWED_PATHS = {"/photo-mb-to-kb","/whatsapp-status-splitter","/video-to-mp3","/reel-to-ringtone","/motion-studio","/reel-safe-zone","/music-studio"}

def reply_for_message(topic, message, lang=""):
    if topic != "General question" or not isinstance(message,str) or not 10 <= len(message) <= 500:
        return None
    if SENSITIVE.search(message) or BLOCK.search(message):
        return None
    import wr_brain
    style=wr_brain.style_of(message, lang if lang in ("en","te","hi","ta") else "en")
    result=local_reply(message,style)
    if not result:
        return None
    answer,_=result
    # Do not use a clarification or unfixed intent. Templates only, no user content.
    links=re.findall(r"\[([^\]]+)\]\(([^)]+)\)",answer)
    if len(links)!=1 or links[0][1] not in ALLOWED_PATHS:
        return None
    title,path=links[0]
    return answer.replace(f"[{title}]({path})", f"{title}: https://www.waverise.in{path}")

def prepare_old_drafts(now):
    drafted=skipped=conflicts=0
    key=STORE.k("contact")
    # Limit to latest contacts, never scan or expose unrelated account data.
    recent=sorted(STORE.hall("contact").values(),key=lambda m:int(m.get("t",0)),reverse=True)[:MAX_SCAN]
    for entry in recent:
        if drafted>=MAX_DRAFTS:
            break
        mid=entry.get("id")
        if not isinstance(mid,str) or not re.fullmatch(r"[0-9]+-[a-f0-9]+",mid):
            continue
        raw=STORE.cmd("HGET",key,mid)
        if not raw:
            continue
        try: row=json.loads(raw)
        except (ValueError,TypeError): continue
        if not isinstance(row,dict) or row.get("id")!=mid or row.get("replied") or row.get("draft") or row.get("wavi_page_reply"):
            continue
        stamp=row.get("t",0)
        if type(stamp) is not int or not 0<=now-stamp<=DRAFT_AGE:
            continue
        answer=reply_for_message(row.get("topic"),row.get("message"),row.get("lang",""))
        if not answer:
            skipped+=1
            continue
        if not row.get("reply"):
            # No outbound destination. Still preserve the original message.
            skipped+=1
            continue
        updated={**row,"draft":answer+"\n\nWavi · WaveRise Support","wavi_draft_at":now,"wavi_draft_source":VERSION}
        # A human may edit or reply concurrently; only write if exactly unchanged.
        if STORE.compare_write([(["HGET",key,mid],raw)],[["HSET",key,mid,json.dumps(updated,ensure_ascii=False)]]):
            drafted+=1
        else:
            conflicts+=1
    return {"drafts_prepared":drafted,"needs_review":skipped,"concurrent_changes_skipped":conflicts}

def _developer_once(rows,now):
    import wr_dev_jobs as jobs
    import wr_repair
    candidates=[r for r in rows if r.get("draftable") and r.get("area") in wr_repair.BRIEFS]
    if not candidates:
        return {"state":"no-eligible-repair"}
    # Verify configuration without exposing the action credential.
    token=jobs._config()
    if not token:
        return {"state":"developer-not-connected"}
    # One routine auto proposal per 24 hours across all error groups; no spam.
    if not STORE.cmd("SET",STORE.k("wavi:ops:developer-day"),"1","NX","EX",86400):
        return {"state":"daily-limit"}
    chosen=max(candidates,key=lambda r:(r["count"],r["last"]))
    area=chosen["area"]
    # Never forward the logged text or visitor data to the public Actions workflow.
    try:
        job=jobs.start(jobs.DeveloperBrief(task=wr_repair.BRIEFS[area],area=area),token)
    except (HTTPException,StoreError):
        return {"state":"not-started-check-developer"}
    # If status is uncertain do not retry automatically.
    return {"state":job.get("state","unknown"),"area":area,**({"job_id":job["id"]} if type(job.get("id")) is int else {})}

def run(now=None):
    from wr_admin_ai import respond
    import wr_repair
    now=int(time.time()) if now is None else now
    if not STORE.ok:
        raise HTTPException(503,"Operations database unavailable.")
    token=secrets.token_hex(12)
    if not STORE.cmd("SET",STORE.k(LOCK),token,"NX","EX",180):
        raise HTTPException(409,"A Wavi operations check is running. Check the status before retrying.")
    try:
        # Report, priority and error triage come from recorded current data.
        report=respond("owner",task="report")["answer"]
        priority=respond("owner",task="priority")["answer"]
        triage=wr_repair.inspect()
        support=prepare_old_drafts(now)
        developer=_developer_once(triage["rows"],now)
        metrics={"version":VERSION,"checked_at":now,"report":report,"priority":priority,
                 "support":support,"repair":{"open_groups":len(triage["rows"]),"eligible":triage.get("draftable",0),
                 "categories":triage.get("categories",{})},"developer":developer}
        # Existing daily report remains viewable; no cloud model or raw inbox data.
        STORE.set_json("bot:daily",{"t":now,"text":report+"\n\nPriority: "+priority})
        STORE.set_json(KEY,metrics)
        # Optional sampled public health checks use their own lease and history.
        # A network failure must not undo or repeat the completed support/repair routine.
        try:
            import wr_live_health
            wr_live_health.run_if_due()
        except Exception:
            pass
        return metrics
    finally:
        # Only release our own lease; never delete a newer job's lock.
        key=STORE.k(LOCK)
        try:STORE.compare_write([(["GET",key],token)],[["DEL",key]])
        except StoreError:pass

def install(app,A):
    def owner(request,write=False):
        s=A.require(request,write)
        if s["role"]!="owner":
            raise HTTPException(403,"Only the owner can run Wavi Operations.")
        return s

    @app.get("/api/admin/bot/operations",include_in_schema=False)
    def state(request:Request):
        owner(request)
        try: last=STORE.get_json(KEY) if STORE.ok else None
        except StoreError: last=None
        return A.admin_json({"version":VERSION,"available":STORE.ok,"last":last})

    @app.post("/api/admin/bot/operations",include_in_schema=False)
    async def execute(request:Request):
        s=owner(request,True)
        A.rate_limit("wavi-operations",10,3600)
        try: result=await run_in_threadpool(run)
        except StoreError: raise HTTPException(503,"Operations store unavailable.") from None
        A.audit(request,s["email"],"wavi_operations_run",{"drafts":result["support"]["drafts_prepared"],"developer":result["developer"]["state"]})
        return A.admin_json(result)
