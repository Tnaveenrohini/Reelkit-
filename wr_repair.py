"""Mini Wavi repair triage: classify locally; use only a pre-reviewed auto recipe
or a sanitized, review-only developer handoff. No arbitrary model changes publish.
"""
from collections import Counter
from math import log
import re
import time
from pathlib import Path

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from wr_mini import _features, _unit
from wr_store import STORE, StoreError

VERSION = "wavi-repair-5"
TRAIN = {
    "admin_configuration": [
        "server admin HTTP 503", "admin not set up yet", "admin sign in unavailable",
        "missing admin environment variables", "admin preview setup missing", "admin service unavailable",
        "google sign in configuration problem"],
    "startup": [
        "uncaught referenceerror applyLang is not defined", "M is not defined",
        "main router not loaded", "unexpected token in waveRise startup",
        "missing main application script", "language script failed to initialize",
        "ReferenceError: applyLang", "creator router unavailable"],
    "browser_bridge": [
        "Uncaught Error Error invoking postMessage Java object is gone", "browser bridge disconnected",
        "permission denied to access property closest", "browser extension access denied",
        "native client message bridge removed", "reader view blocked access"],
    "visitor_input": [
        "paste a public Instagram Facebook X or Threads link", "invalid url",
        "couldn't cut clip start after video ends", "couldn't make ringtone no sound",
        "this post has no video or gif", "link is private", "invalid media input",
        "choose video before exporting", "wrong post link"],
    "upstream": [
        "Instagram didn't share post with WaveRise", "couldn't read this link",
        "external platform rate limit", "source post unavailable", "upstream connection failed",
        "Instagram temporarily holds back posts", "source content removed"],
    "web_bug": [
        "Uncaught TypeError cannot read properties of null", "ReferenceError variable not defined",
        "SyntaxError parsing script", "page javascript exception",
        "cannot access property of undefined", "button event handler threw", "client rendering error"],
    "unknown": [
        "unknown error", "unclassified failure", "service temporarily unavailable",
        "internal server error", "unexpected code", "database exception",
        "network request timeout", "authentication error", "security issue"],
}

# Regression curriculum: authored synthetic examples, never visitor records or raw
# production traces. Keep the routing policy separate from the learned weights.
MORE_TRAIN = {
    "admin_configuration": [
        "admin preview is missing OAuth setup", "session secret not configured",
        "owner login configuration incomplete", "admin environment configuration error",
        "Google OAuth callback not configured", "admin login service reports 503",
        "preview deployment admin credentials absent", "admin setup page instead of login"],
    "admin_workflow": [
        "reply draft marked sent before email is sent", "opening mail composer marks message replied",
        "WhatsApp draft open changes replied status", "cancel email draft but inbox shows replied",
        "reply status updated without actual delivery", "visitor draft falsely marked sent",
        "contact reply status not confirmed", "opening link marks message read and replied",
        "message composer cancelled yet replied flag set", "reply says sent when user backed out"],
    "startup": [
        "language selector applyLang undefined at load", "creator init cannot find M",
        "initial script bootstrap failed", "application entrypoint failed to initialize",
        "router initialization missing dependency", "startup script load race",
        "page init function not defined", "language bootstrap missing"],
    "browser_bridge": [
        "android webview native Java object was destroyed", "postMessage bridge target gone",
        "browser extension denied access to DOM property", "embedded native bridge detached",
        "Firefox access to closest denied", "window messaging bridge disconnected",
        "WebView host object removed", "reader mode injected script permission error"],
    "visitor_input": [
        "clip start offset exceeds source duration", "ringtone source contains no audio track",
        "missing video file before export", "malformed Instagram share URL",
        "unsupported link hostname", "download source is a profile instead of a post",
        "empty pasted link", "end time must exceed start time", "clip timing out of range",
        "select local file first", "పాటలో ఆడియో లేదు", "వీడియో లింక్ తప్పుగా ఉంది"],
    "upstream": [
        "Instagram withheld media for this public post", "Facebook post removed by creator",
        "remote platform returned rate limit", "source server did not return media",
        "remote media is private or deleted", "external service temporarily unavailable",
        "provider connection timed out", "upstream returned 429", "external media source refused request",
        "platform requires account to view post"],
    "web_bug": [
        "TypeError reading undefined object during button event", "TypeError when resetting preview",
        "ReferenceError missing local handler on click", "SyntaxError invalid JavaScript token",
        "Uncaught TypeError while drawing canvas", "TypeError cannot set properties of undefined",
        "JavaScript renderer exception", "client event listener throws TypeError"],
    "server_failure": [
        "server HTTP 500 response", "server API returned 502 bad gateway",
        "server runtime exception during HTTP request", "production API request timed out",
        "backend HTTP 504 gateway timeout", "application server returned 503",
        "server request failed with internal error", "health endpoint unavailable",
        "server upstream gateway error", "backend returned unexpected HTTP status"],
    "unknown": [
        "error occurred", "something went wrong", "cannot verify result", "connection lost",
        "no stack trace available", "unclassified warning", "uncertain log origin",
        "unexpected issue without reproduction"],
}
for _kind, _examples in MORE_TRAIN.items():
    TRAIN.setdefault(_kind, []).extend(_examples)


def _train():
    samples=[(label,_features(q)) for label,items in TRAIN.items() for q in items]
    df=Counter(k for _,f in samples for k in f)
    idf={k:log(1+len(samples)/(1+n)) for k,n in df.items()}
    groups={}
    for label,f in samples:
        v=_unit({k:(1+log(n))*idf[k] for k,n in f.items()})
        groups.setdefault(label,Counter()).update(v)
    return idf,{k:_unit(v) for k,v in groups.items()}

IDF, MODEL = _train()
SAMPLES=sum(map(len,TRAIN.values()))
FRESH=48*3600

def predict(q):
    feat=_features(q)
    if not feat:return "unknown"
    vec=_unit({k:(1+log(n))*IDF.get(k,3) for k,n in feat.items()})
    ranked=sorted(((label,sum(v*w.get(k,0) for k,v in vec.items())) for label,w in MODEL.items()),key=lambda p:(-p[1],p[0]))
    top,score=ranked[0]
    return top if score>=.28 and score-ranked[1][1]>=.055 else "unknown"

LABELS={
    "admin_configuration":("Admin configuration", "Check the exact deployment and login page. An HTTP 503 from a preview with missing configuration does not justify changing production login secrets."),
    "admin_workflow":("Possible admin reply-status defect", "Use synthetic inbox rows: open the email or WhatsApp composer, cancel, and check the message stays pending. A separate explicit confirmation after actual sending must update only that row. The reviewed reply-confirmation recipe can restore the exact known source automatically after tests. Other admin defects require review. Never send real visitor messages or alter login."),
    "server_failure":("Server/API failure", "Check the current health endpoint and exact affected route; reproduce with a safe sample. Inspect the deployment and sanitized server error before proposing a fix. Never change secrets or infer a fix from the status alone."),
    "startup":("Startup regression", "Recheck the exact public page and browser. Existing startup recovery was released in PR #97; only its reviewed creator guard can be restored automatically if the exact old code returns."),
    "browser_bridge":("Browser/client integration", "Reproduce in an ordinary supported browser. An external Java bridge or reader/extension error alone is not evidence of a WaveRise source bug."),
    "visitor_input":("Visitor input or media", "Check that the file or link is valid, public and authorised. Do not publish a code change just because a visitor request was rejected."),
    "upstream":("External source limitation", "Retry a permitted public test item later. Do not bypass platform restrictions or change download logic without a reproducible WaveRise defect."),
    "web_bug":("Possible website code defect", "Reproduce the current error on an authorised sample before creating a scoped patch. If the defect cannot be reproduced, leave code unchanged."),
    "unknown":("Needs review", "Insufficient evidence. Check recent deployment, site health and current reproduction before choosing an action."),
}
AREAS={"/reel-safe-zone":"reel-preview","/batch-downloads":"creator-tools"}
BRIEFS={
    "reel-preview":"Reproduce a client-side failure in the Reel Safe Zone UI using synthetic media. Inspect only the allowlisted Reel Safe Zone files. If a defect is reproducible propose a minimal patch and manual check; otherwise return no patch. Preserve accessibility and privacy.",
    "creator-tools":"Reproduce the batch downloads UI runtime error using synthetic input. Inspect only allowlisted creator files. If reproducible propose a minimal safe patch and manual check; otherwise return no patch. Preserve current controls, consent, and network limits.",
}

def plan(row, now=None):
    now=int(time.time()) if now is None else now
    source=str(row.get("source",""))
    where=str(row.get("where","")).split(" (",1)[0].strip()
    msg=str(row.get("msg",""))[:500]
    # Known exact signals override uncertain classifier labels. Neither raw
    # message text nor stack traces ever enter a public workflow.
    kind=predict(msg)
    if source=="visitor":
        kind="upstream" if kind=="upstream" else "visitor_input"
    elif where.startswith("/admin") and ("503" in msg or row.get("status")==503):
        kind="admin_configuration"
    elif where.startswith("/admin") and re.search(r"(?:reply|replied|composer|draft|whatsapp|email)",msg,re.I) and re.search(r"(?:sent|replied|cancel|mark|confirm|delivery)",msg,re.I):
        kind="admin_workflow"
    elif re.search(r"java object is gone|permission denied to access property .?closest",msg,re.I):
        kind="browser_bridge"
    elif re.search(r"(?:applyLang|\bM\b) is not defined",msg,re.I):
        kind="startup"
    elif source=="server" and (row.get("status") in (500,502,503,504)
                               or re.search(r"\b(?:HTTP|status)\s*(?:500|502|503|504)\b|gateway timeout|internal server error",msg,re.I)):
        kind="server_failure"
    # Learned labels must never grant admin or server mutation privileges.
    # Only the existing bounded web-bug route can draft a code patch.
    label,instruction=LABELS[kind]
    age=now-int(row.get("last") or 0)
    fresh=0<=age<=FRESH
    fixed=bool(row.get("fixed"))
    reviewed=bool(row.get("reviewed"))
    # Script suggestions are allowed only in these pre-existing developer scopes.
    area=AREAS.get(where)
    draftable=(source=="browser" and kind=="web_bug" and fresh and not fixed and not reviewed
               and area in BRIEFS and bool(re.search(r"TypeError|ReferenceError|SyntaxError",msg,re.I)))
    if fixed:
        state="Already marked fixed"
    elif reviewed:
        state="Reviewed; new reports reopen this issue"
    elif kind in ("visitor_input","upstream"):
        state="No automatic source change"
    elif kind=="startup":
        state="Recheck known fix"
    elif kind=="admin_configuration":
        state="Configuration check only"
    elif kind=="admin_workflow":
        state="Verify reviewed recipe; synthetic reproduction only"
    elif kind=="server_failure":
        state="Server reproduction and health check required"
    elif not fresh:
        state="Historical; retest before changes"
    elif draftable:
        state="Eligible for review-only code proposal"
    else:
        state="Reproduction required"
    return {"id":str(row.get("id","")),"category":label,"state":state,
            "count":max(0,int(row.get("count") or 0)),"last":int(row.get("last") or 0),
            "instruction":instruction,"draftable":draftable,"area":area if draftable else None}

def inspect():
    import wr_bot
    if not STORE.ok:
        return {"available":False,"version":VERSION,"samples":SAMPLES,"rows":[],"safe_guard":"unknown"}
    rows=[plan(r) for r in wr_bot.errors(200) if not r.get("fixed") and not r.get("reviewed")]
    # The recipe checks only the deployed application's fixed, public source.
    try:
        source=(Path(__file__).resolve().parent/"public"/"creator.js").read_text(encoding="utf-8")
        guard="already-present" if "if (typeof M === 'undefined') return;" in source else "verify-source-with-workflow"
    except (OSError,ImportError):
        guard="unknown"
    return {"available":True,"version":VERSION,"samples":SAMPLES,"rows":rows,"safe_guard":guard,
            "draftable":sum(r["draftable"] for r in rows),
            "categories":dict(Counter(r["category"] for r in rows))}

class DraftRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    error_id:str=Field(min_length=1,max_length=20)
    confirm:StrictBool=False

def install(app,A):
    def owner(request,write=False):
        session=A.require(request,write)
        if session["role"]!="owner":
            raise HTTPException(403,"Only the owner can use Wavi Repair.")
        return session

    @app.get("/api/admin/bot/repair",include_in_schema=False)
    def diagnosis(request:Request):
        owner(request)
        A.rate_limit("wavi-repair-diagnosis",30,60)
        try:return A.admin_json(inspect())
        except StoreError:raise HTTPException(503,"Error log unavailable.") from None

    @app.post("/api/admin/bot/repair",include_in_schema=False)
    def draft(data:DraftRequest,request:Request):
        session=owner(request,True)
        if not data.confirm:
            raise HTTPException(400,"Confirm the review-only proposal.")
        import wr_bot, wr_dev_jobs
        row=next((r for r in wr_bot.errors(200) if r.get("id")==data.error_id),None)
        if not row:
            raise HTTPException(404,"Error group unavailable.")
        item=plan(row)
        if not item["draftable"]:
            raise HTTPException(409,"No fresh in-scope code defect eligible for a repair proposal.")
        try:
            job=wr_dev_jobs.start(wr_dev_jobs.DeveloperBrief(task=BRIEFS[item["area"]],area=item["area"]),wr_dev_jobs._config())
        except StoreError:raise HTTPException(503,"Cannot verify the repair job status.") from None
        A.audit(request,session["email"],"wavi_repair_draft",{"area":item["area"],"id":job.get("id")})
        return A.admin_json({"job":job},status=202)
