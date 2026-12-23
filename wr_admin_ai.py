"""Wavi Mini v3: separate, local Admin & Editor copilot.

The model routes short questions to read-only, role-scoped functions. It never
executes commands, mutates data, sends contact information or calls cloud AI.
All drafts are fixed editorial suggestions grounded in supported site tools.
"""
from collections import Counter
from datetime import datetime, timezone, timedelta
from math import log
import re

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from wr_mini import _features, _unit

VERSION = "wavi-admin-mini-4"
IST = timezone(timedelta(hours=5, minutes=30))

TRAIN = {
    "report": ["daily admin report", "site summary today", "how is the website doing", "give me the overview", "eeroju site report", "website ela undhi", "site status cheppu", "ఈరోజు సైట్ రిపోర్ట్", "సైట్ ఎలా ఉంది"],
    "priority": ["what should I fix first", "which issue is urgent", "what work is important today", "give top priorities", "tell me where to start", "which problem needs attention immediately", "what to repair before other work", "mundu em fix cheyyali", "next pani enti", "urgent work cheppu", "ముందు ఏ పని చేయాలి", "ముఖ్యమైన సమస్య ఏది"],
    "errors": ["what broke today", "show server browser errors", "open bug count", "site error analysis", "bugs enni unnayi", "website error check cheyyi", "ఏ సమస్యలు ఉన్నాయి", "సైట్ లోపాలు ఎన్ని"],
    "inbox": ["any new visitor messages", "how many unanswered contacts", "inbox pending count", "unread support requests", "messages enni unnayi", "visitor reply pending undha", "కొత్త సందేశాలు ఉన్నాయా", "సందేశాల సంఖ్య"],
    "downloads": ["download performance today", "how many successful downloads", "download failure rate", "download statistics", "downloads entha", "download success rate cheppu", "డౌన్లోడ్ గణాంకాలు", "ఎన్ని డౌన్లోడ్లు"],
    "seo": ["seo health report", "last site audit", "check indexing health", "what is the seo score", "seo audit status cheppu", "google ranking health ela undhi", "సెర్చ్ ఆరోగ్యం", "ఎస్ ఈ ఓ స్కోర్"],
    "guides": ["guide draft status", "how many guides are published", "editor content inventory", "which articles are unpublished", "guide drafts enni", "articles publish status cheppu", "గైడ్ ముసాయిదాలు ఎన్ని", "ప్రచురించిన వ్యాసాలు"],
    "metadata": ["draft seo title and description", "suggest metadata for selected tool", "write a meta description", "improve search title", "seo title description rayi", "meta tags draft cheyyi", "ఎస్ ఈ ఓ టైటిల్ రాయి", "మెటా వివరణ తయారు చేయి"],
    "outline": ["draft a how to guide", "write a tool tutorial outline", "create content draft", "make an article outline", "guide article draft cheyyi", "tool ela vadali guide rayi", "గైడ్ ముసాయిదా రాయి", "టూల్ వ్యాసం తయారు చేయి"],
    "continuity": ["independent wavi maintenance heartbeat", "last scheduled cron run", "did hosted automation finish", "daily job execution status", "wavi after chatgpt plan expires", "site self maintenance status", "cron run eppudu", "wavi autonomous duty ela undi", "నా తర్వాత పని కొనసాగుతుందా", "రోజువారీ క్రాన్ స్థితి"],
    "livehealth": ["live endpoint status and api latency", "website uptime sample", "health monitor endpoint speed", "which public pages are reachable", "public api response milliseconds", "site live health check", "api speed entha", "live website health cheppu", "వెబ్‌సైట్ సజీవ స్థితి", "ఏపీఐ స్పందన వేగం"],
    "growth": ["organic growth dashboard", "search impressions and clicks", "compare google search periods", "search console average position trend", "organic click through rate", "google search opportunities", "google clicks growth entha", "search ranking report chupiy", "సెర్చ్ క్లిక్స్ పెరుగుదల", "గూగుల్ ర్యాంకింగ్ గణాంకాలు"],
    "other": ["tell me a joke", "give me the API password", "delete every guide", "publish live now", "change admin role", "send contact emails", "disable search visibility", "show visitor private details", "hack this account", "google top rank guarantee", "weather today", "password ivvu", "anni delete cheyyi", "వెబ్సైట్ ప్రచురించు", "రహస్య సమాచారం చూపించు"],
}
OWNER_ONLY = frozenset({"errors", "inbox", "downloads", "continuity", "livehealth"})
EDITOR_TASKS = frozenset({"report", "priority", "seo", "guides", "metadata", "outline", "growth"})
TASKS = EDITOR_TASKS | OWNER_ONLY

# Each record is an editorial draft, not an existing live title or promise.
# Every tool key must exist in the public catalog and its procedural guide.
DRAFTS = {
    "reduce": ("Photo Size to KB for Application Forms | WaveRise",
               "Resize your photo for an exam or job form. Set the required file size and dimensions, download the result and check the form’s rules.",
               "Resize a photo for an application form on your phone",
               "Before you begin, read the current application notice. Use the exact size and dimensions it asks for."),
    "signature": ("Resize a Signature for Exam Forms | WaveRise",
                  "Prepare a clean signature image with the dimensions and file size your form requires. Check the official notice before uploading.",
                  "Prepare a signature image for an online form",
                  "Sign on white paper with a dark pen and check the application’s exact signature limits."),
    "passport": ("Make Passport-size Photos on Your Phone | WaveRise",
                 "Choose a photo size, prepare a clear portrait and download a single image or printable sheet. Check your application’s photo rules.",
                 "Prepare a passport-size photo for an application",
                 "Use a recent, clear front-facing picture and verify the size and background rules for your particular application."),
    "topdf": ("Convert Photos to a PDF on Your Phone | WaveRise",
              "Arrange document photos in order and create a PDF on your device. Check the final page order, readability and size before uploading.",
              "Turn document photos into one PDF",
              "Use clear photos of documents you are allowed to handle. Check the page order and the form’s maximum file size."),
    "mergepdf": ("Merge PDF Files and Photos | WaveRise",
                 "Combine your PDFs and document photos into one file on your phone. Arrange pages and check the final output before sharing.",
                 "Combine multiple PDFs for an online application",
                 "Collect only documents you are authorised to use. Review the required document order and the file-size limit."),
    "status": ("Split a Long Video for WhatsApp Status | WaveRise",
               "Turn your own video into 15, 30 or 60-second clips. Choose a supported length and check the current WhatsApp Status limit.",
               "Split a long video into short WhatsApp Status clips",
               "Choose content you own or can use, and confirm the current status duration supported by your version of WhatsApp."),
    "ringtone": ("Create a Ringtone from Your Own Video | WaveRise",
                 "Choose your own or authorised media, trim a favourite segment and save it as a ringtone. Check the audio before using it.",
                 "Make a custom ringtone from a saved video",
                 "Use a video or audio clip you own or have permission to use, and choose the short section you want."),
}
QUICK = {
    "report": "Daily report", "priority": "Fix first", "seo": "SEO health",
    "guides": "Guide status", "metadata": "Draft SEO text", "outline": "Draft a guide",
    "errors": "Error analysis", "inbox": "Visitor inbox count", "downloads": "Download results",
    "continuity": "Continuity status", "livehealth": "Live health sample", "growth": "Search growth data",
}


def train():
    samples = [(k, _features(q)) for k, examples in TRAIN.items() for q in examples]
    df = Counter(k for _, f in samples for k in f)
    weights = {k: log(1+len(samples)/(1+n)) for k,n in df.items()}
    means = {}
    for label, feat in samples:
        vec = _unit({k:(1+log(v))*weights[k] for k,v in feat.items()})
        means.setdefault(label, Counter()).update(vec)
    return weights, {k:_unit(v) for k,v in means.items()}


IDF, MODEL = train()
SAMPLES = sum(map(len, TRAIN.values()))


def predict(q):
    feat = _features(q)
    if not feat:
        return None
    vec = _unit({k:(1+log(v))*IDF.get(k, 3.0) for k,v in feat.items()})
    scores = sorted(((label, sum(v*w.get(k,0) for k,v in vec.items())) for label,w in MODEL.items()),
                    key=lambda pair:(-pair[1],pair[0]))
    label, score = scores[0]
    coverage = len(feat.keys() & IDF.keys()) / len(feat)
    if label == "other" or coverage < .34 or score < .27 or score-scores[1][1] < .065:
        return None
    return label


def permitted(role):
    return TASKS if role == "owner" else EDITOR_TASKS if role == "editor" else frozenset()


def _health():
    from wr_store import STORE, StoreError
    if not STORE.ok:
        return "SEO audit unavailable: database not connected.", None
    try:
        row = STORE.get_json("health")
    except StoreError:
        return "SEO audit temporarily unavailable.", None
    if not isinstance(row, dict) or not isinstance(row.get("summary"), dict):
        return "No completed SEO audit found. Open SEO Health to run one.", None
    summary = row["summary"]
    score, errors, warnings = (summary.get(k) for k in ("score", "errors", "warnings"))
    if not all(type(n) is int and n >= 0 for n in (score,errors,warnings)):
        return "Last SEO audit is incomplete. Open SEO Health to run a new check.", None
    checked = row.get("checked")
    stamp = datetime.fromtimestamp(checked, IST).strftime("%d %b %Y %H:%M IST") if type(checked) in (int,float) and 0 < checked < 4102444800 else "time unavailable"
    return f"Last SEO audit: {score}/100, {errors} errors, {warnings} warnings ({stamp}). This is not a Google ranking score.", errors


def _guides():
    import wr_manage as mg
    from wr_store import STORE, StoreError
    if not STORE.ok:
        return "Stored guide inventory unavailable: database not connected.", None
    try:
        rows = mg.guide_rows()
    except StoreError:
        return "Guide inventory unavailable.", None
    live = sum(bool(r.get("published")) for r in rows.values())
    pending = sum(not r.get("published") or (r.get("updated") is not None and r.get("draft") != r.get("live")) for r in rows.values())
    return f"Guide inventory: {live} published, {len(rows)-live} unpublished. {pending} unpublished or edited draft(s) identified.", pending


def _owner_counts(selected):
    # Never return visitor names, messages, URLs, exception bodies or credentials.
    from wr_store import STORE, StoreError
    import wr_bot
    import wr_manage as mg
    import time
    result = {}
    if not STORE.ok:
        return result
    if selected in ("report","priority","errors"):
        try:
            errors = wr_bot.errors(200, int(time.time()) - 86400)
            result["errors"] = sum(r.get("source") in ("server", "browser", "check") and not r.get("fixed") and not r.get("reviewed") for r in errors)
            result["error_sample"] = len(errors)
        except StoreError:
            pass
    if selected in ("report","priority","inbox"):
        try:
            messages = STORE.hall("contact")
            result["inbox"] = sum(not m.get("read") for m in messages.values())
            result["waiting"] = sum(not m.get("replied") and (not m.get("wavi_page_reply") or bool(m.get("draft"))) for m in messages.values())
            result["unconfirmed"] = sum(not m.get("replied") for m in messages.values())
        except StoreError:
            pass
    if selected in ("report","downloads"):
        try:
            rows = mg.statistics(2).get("platforms", {})
            result["requests"] = sum(int(v.get("requests", 0)) for v in rows.values())
            result["failures"] = sum(int(v.get("failure", 0)) for v in rows.values())
        except (StoreError, TypeError, ValueError):
            pass
    return result


def _draft(task, tool):
    import wr_manage as mg
    import wr_brain
    if tool not in DRAFTS or tool not in mg.TOOLS:
        return {"answer":"Choose a supported tool first. No draft was created."}
    title, desc, guide_title, intro = DRAFTS[tool]
    path = mg.TOOLS[tool]["path"]
    if task == "metadata":
        return {"answer":"SEO metadata draft ready for review. Compare it with the current title and description, then save manually in Meta Tags Manager.",
                "draft": {"title":title, "description":desc, "path":path}, "next_section":"meta"}
    steps = wr_brain.GUIDE.get(tool, {}).get("st", [])
    if not steps:
        return {"answer":"This tool has no verified written steps. No guide draft was created."}
    body = intro + "\n\n" + "\n".join(f"{i}. {step}" for i,step in enumerate(steps,1))
    body += "\n\nBefore publishing, test the workflow on a phone using a sample you own. Check the final output and add your own screenshots or examples."
    return {"answer":"Guide outline ready for review. This is a starting draft, not a published article. Check the procedure and adapt it in Guide editor.",
            "draft":{"title":guide_title, "description":desc, "body":body, "path":path}, "next_section":"guides"}


def respond(role, q="", task="", tool=""):
    allowed = permitted(role)
    if not allowed:
        raise HTTPException(403, "Admin or Editor access required.")
    # Requests with explicit action words are not treated as write commands.
    if q and re.search(r"\b(?:delete|publish|unpublish|send|password|secret|credential|role change|api key|guarantee|hack)\b|రహస్య|పాస్వర్డ్|తొలగించు", q, re.I):
        return {"answer":"This assistant only reads approved summaries and prepares drafts. Use the regular admin controls for authorised actions."}
    selected = task or predict(q)
    if selected not in allowed:
        if selected in OWNER_ONLY:
            raise HTTPException(403, "This report is only available to the Owner.")
        return {"answer":"I’m not sure which task you need. Choose one of the available actions; I won't guess or change the site."}
    if selected in ("metadata","outline"):
        return _draft(selected,tool)
    if selected == "continuity":
        import wr_continuity
        from wr_admin import cfg
        return {"answer": wr_continuity.summary(bool(cfg()["cron"])), "next_section":"mini-ai"}
    if selected == "livehealth":
        import wr_live_health
        data = wr_live_health.status()
        latest = [row["latest"] for row in data["checks"] if row.get("latest")]
        if not data["storage"] or not latest:
            answer = "No recorded live health observation is available. Open Live Health Monitor for a new sample."
        else:
            answer = f"Last sampled public endpoints: {sum(row['ok'] for row in latest)}/{len(latest)} available."
            if data["stale"]:
                answer += " This observation is stale."
            answer += " This is sampled availability, not guaranteed continuous uptime."
        return {"answer":answer, "next_section":"live-health"}
    if selected == "growth":
        return {"answer":"Open SEO Growth Dashboard for actual final Search Console clicks, impressions, position and equivalent-period trends. Review evidence-based candidates and prepare drafts; I cannot guarantee ranking or publish new content.", "next_section":"growth-dashboard"}

    health, seo_errors = _health() if selected in ("report","priority","seo") else ("", None)
    guides, pending = _guides() if selected in ("report","priority","guides") else ("", None)
    # Editor requests must never even load owner data.
    counts = _owner_counts(selected) if role == "owner" and selected in ("report","priority","errors","inbox","downloads") else {}
    error_text = (f"Open real-issue groups in the last 24 hours: {counts['errors']} (latest {counts['error_sample']} groups checked; max 200). Open Error log for details."
                  if "errors" in counts else "Real-issue counts unavailable.")
    inbox_text = (f"Visitor inbox: {counts['inbox']} unread; {counts['unconfirmed']} not marked replied externally; {counts['waiting']} pending after accounting for page answers and drafts. Review Smart Support Inbox."
                  if "inbox" in counts else "Visitor inbox count unavailable.")
    download_text = (f"Today + yesterday (UTC): {counts['requests']} download requests, {counts['failures']} failures."
                     if "requests" in counts else "Download statistics unavailable.")
    if selected == "seo":
        answer, section = health + " Open Search Console for actual clicks, impressions and position.", "health"
    elif selected == "guides":
        answer, section = guides + " Review drafts in Guide editor.", "guides"
    elif selected == "errors":
        answer, section = error_text,"errors"
    elif selected == "inbox":
        answer, section = inbox_text,"messages"
    elif selected == "downloads":
        answer, section = download_text,"downloadstats"
    elif selected == "priority":
        if counts.get("errors",0):
            answer,section = "First: investigate open server/browser issues. " + error_text,"errors"
        elif seo_errors is None:
            answer,section = "First: run or refresh SEO Health. " + health,"health"
        elif seo_errors:
            answer,section = "First: inspect the SEO audit errors. " + health,"health"
        elif counts.get("waiting",0):
            answer,section = "First: review unfinished visitor replies. " + inbox_text,"messages"
        elif pending:
            answer,section = "First: review and test the open guide drafts. " + guides,"guides"
        elif pending is None or (role=="owner" and ("errors" not in counts or "waiting" not in counts)):
            answer,section = "Some records are unavailable. Check the relevant dashboard sections before concluding everything is clear.","overview"
        else:
            answer,section = "No urgent item was identified in the available snapshot. Check Search Console and verify a tool on mobile. This is based only on recorded data.","overview"
    else:
        parts = [health, guides]
        if role == "owner":
            parts += [error_text, inbox_text, download_text]
        answer,section = "\n\n".join(parts),"overview"
    return {"answer":answer,"next_section":section}


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str = Field(default="", max_length=500)
    task: str = Field(default="", max_length=30)
    tool: str = Field(default="", max_length=30)


def install(app, admin):
    @app.get("/api/admin/mini-ai", include_in_schema=False)
    def state(request: Request):
        session = admin.require(request)
        role = session["role"]
        allowed = permitted(role)
        if not allowed:
            raise HTTPException(403,"Admin or Editor access required.")
        import wr_manage as mg
        import wr_continuity
        return admin.admin_json({"version":VERSION,"role":role,"samples":SAMPLES,
            **({"continuity":wr_continuity.summary(bool(admin.cfg()["cron"]))} if role=="owner" else {}),
            "actions":[{"id":k,"label":v} for k,v in QUICK.items() if k in allowed],
            "tools":[{"id":k,"label":mg.TOOLS[k]["name"]} for k in DRAFTS if k in mg.TOOLS]})

    @app.post("/api/admin/mini-ai", include_in_schema=False)
    async def ask(data: Ask, request: Request):
        session = admin.require(request, True)
        if not permitted(session["role"]):
            raise HTTPException(403,"Admin or Editor access required.")
        admin.rate_limit("mini-admin:" + session["role"], 60, 60)
        result = await run_in_threadpool(respond, session["role"], data.q, data.task, data.tool)
        return admin.admin_json(result)
