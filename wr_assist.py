"""Mini Wavi Admin Assistant (v6): bug watch, tools analyser, content writer and
trending tools finder for WaveRise admins.

Everything here is read-only for the public site. It prepares reports and drafts;
it never saves, publishes, posts, sends messages or changes settings. Bug fixes
keep using the existing reviewed paths (Wavi Repair Lab, Wavi Operations and the
Wavi Safe Repair workflow), where a live change still needs the owner's merge.

The trending finder reads a few public feeds from the server, keeps only the
titles and links, and caches them. Feed text is untrusted: it is shortened,
treated as plain text and never followed as an instruction.
"""
from datetime import datetime, timezone, timedelta
import html
import json
import os
import re
import time
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

import httpx
from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

VERSION = "mini-wavi-assistant-6"
IST = timezone(timedelta(hours=5, minutes=30))
TRENDS_KEY = "assist:trends"
TRENDS_TTL = 6 * 3600
MAX_FEED_BYTES = 1_500_000
UA = "WaveRise-Admin-Trends/1.0 (+https://www.waverise.in)"

# --------------------------------------------------------------------- roles
WRITER_ROLES = frozenset({"owner", "editor"})
TREND_ROLES = frozenset({"owner", "editor"})
OWNER_ONLY = frozenset({"owner"})


def _role(admin, request, roles, write=False):
    session = admin.require(request, write)
    if session["role"] not in roles:
        raise HTTPException(403, "This Mini Wavi part is only for the Owner." if roles == OWNER_ONLY else "Admin or Editor access required.")
    return session


# ----------------------------------------------------------------- bug watch
def bug_watch():
    """Counts only. No visitor text, stack traces or URLs leave this function."""
    from wr_store import STORE, StoreError
    import wr_bot
    out = {"available": STORE.ok, "open_24h": None, "open_7d": None, "by_source": {}, "ops_last": None, "ops_priority": ""}
    if not STORE.ok:
        return out
    now = int(time.time())
    try:
        rows = wr_bot.errors(200, now - 7 * 86400)
        real = [r for r in rows if r.get("source") in ("server", "browser", "check") and not r.get("fixed")]
        out["open_7d"] = len(real)
        out["open_24h"] = sum(r.get("last", 0) >= now - 86400 for r in real)
        for r in real:
            out["by_source"][r["source"]] = out["by_source"].get(r["source"], 0) + 1
    except StoreError:
        pass
    try:
        import wr_ops
        last = STORE.get_json(wr_ops.KEY)
        if isinstance(last, dict):
            out["ops_last"] = last.get("checked_at")
            out["ops_priority"] = str(last.get("priority") or "")[:400]
    except StoreError:
        pass
    return out


# ------------------------------------------------------------ tools analyser
DOWNLOADERS = {"video": "instagram", "photo": "instagram", "reels": "instagram", "carousel": "instagram",
               "facebook": "facebook", "x": "x", "threads": "threads"}


def _paths_for(key, tool):
    import wr_manage as mg
    paths = {tool["path"]}
    ep = mg.ENDPOINTS.get(key)
    if ep:
        paths |= {"/api/" + ep, "/" + ep}
    return paths


def analyse_tools():
    """One row per public tool, from recorded data only. Missing records stay unknown."""
    import wr_manage as mg
    import wr_brain
    import wr_bot
    from wr_store import STORE, StoreError
    now = int(time.time())
    try:
        cfg = mg.config().get("tools", {})
    except StoreError:
        cfg = {}
    errors, health, stats, guides = [], None, None, {}
    if STORE.ok:
        try:
            errors = [r for r in wr_bot.errors(200, now - 7 * 86400) if not r.get("fixed") and r.get("source") in ("server", "browser", "check")]
        except StoreError:
            errors = []
        try:
            health = STORE.get_json("health")
        except StoreError:
            health = None
        try:
            stats = mg.statistics(7)
        except (StoreError, TypeError, ValueError):
            stats = None
        try:
            guides = mg.guide_rows()
        except StoreError:
            guides = {}
    seo_pages = {}
    if isinstance(health, dict):
        for page in health.get("pages", []) or []:
            if isinstance(page, dict):
                path = urlparse(str(page.get("url", ""))).path or "/"
                issues = page.get("issues") or []
                seo_pages[path] = (sum(isinstance(i, dict) and i.get("level") == "error" for i in issues),
                                   sum(isinstance(i, dict) and i.get("level") == "warn" for i in issues))
    usage_op, usage_platform = {}, {}
    if isinstance(stats, dict):
        for row in stats.get("rows", []):
            op, plat = row.get("operation"), row.get("platform")
            for bucket, key in ((usage_op, op), (usage_platform, plat)):
                agg = bucket.setdefault(key, {"requests": 0, "failure": 0})
                agg["requests"] += int(row.get("requests", 0) or 0)
                agg["failure"] += int(row.get("failure", 0) or 0)
    guide_tools = {}
    for row in guides.values():
        doc = row.get("draft") or {}
        if row.get("published") and doc.get("tool"):
            guide_tools[doc["tool"]] = guide_tools.get(doc["tool"], 0) + 1
    rows = []
    for key, tool in mg.TOOLS.items():
        paths = _paths_for(key, tool)
        err = [r for r in errors if r.get("where") in paths]
        err_hits = sum(int(r.get("count", 0) or 0) for r in err)
        seo = seo_pages.get(tool["path"])
        info = wr_brain.GUIDE.get(key, {})
        steps, faqs = len(info.get("st", [])), len(info.get("q", []))
        ep = mg.ENDPOINTS.get(key)
        use = usage_op.get(ep) if ep else usage_platform.get(DOWNLOADERS.get(key)) if key in DOWNLOADERS else None
        enabled = cfg.get(key) is not False
        score, notes = 100, []
        if not enabled:
            notes.append("Switched off in Tool manager.")
        if err:
            score -= min(45, 15 * len(err))
            notes.append(f"{len(err)} open error group(s) this week ({err_hits} hits). Check Wavi Repair Lab.")
        if seo is None:
            if health:
                notes.append("Page not in the last SEO audit.")
                score -= 5
        else:
            score -= min(30, seo[0] * 10 + seo[1] * 3)
            if seo[0] or seo[1]:
                notes.append(f"SEO audit: {seo[0]} error(s), {seo[1]} warning(s).")
        if not steps:
            score -= 10
            notes.append("No written steps for Wavi help.")
        if not faqs:
            score -= 5
            notes.append("No FAQ yet. Content writer can draft one.")
        if not guide_tools.get(key):
            score -= 5
            notes.append("No published guide article.")
        if use and use["requests"] >= 10 and use["failure"] / max(use["requests"], 1) >= .3:
            score -= 15
            notes.append(f"High failure rate: {use['failure']} of {use['requests']} requests failed in 7 days.")
        rows.append({"id": key, "name": tool["name"], "path": tool["path"], "enabled": enabled,
                     "errors": len(err), "error_hits": err_hits,
                     "seo_errors": seo[0] if seo else None, "seo_warnings": seo[1] if seo else None,
                     "steps": steps, "faqs": faqs, "guides": guide_tools.get(key, 0),
                     "requests_7d": use["requests"] if use else None, "failures_7d": use["failure"] if use else None,
                     "score": max(0, score), "notes": notes or ["Looks fine in the recorded data."]})
    rows.sort(key=lambda r: (r["score"], r["name"]))
    checked = health.get("checked") if isinstance(health, dict) else None
    return {"available": STORE.ok, "rows": rows, "seo_checked": checked if type(checked) in (int, float) else None,
            "attention": sum(r["score"] < 80 for r in rows),
            "note": "Scores use only recorded errors, the last SEO audit, guides and download counts. They are not Google rankings or visitor counts."}


# ------------------------------------------------------------ content writer
KINDS = {"instagram": "Instagram / Reels caption", "whatsapp": "WhatsApp share message", "youtube": "YouTube Shorts title + description",
         "faq": "FAQ block", "blog": "Blog / guide draft", "notice": "Site announcement (short)"}
LANGS = {"en": "English", "te": "Telugu-English"}
CATEGORY_TAGS = [
    (re.compile(r"instagram|reel|carousel|caption", re.I), ["#InstagramTips", "#ReelsIndia", "#CreatorTools"]),
    (re.compile(r"whatsapp|status|sticker", re.I), ["#WhatsAppStatus", "#WhatsAppTips"]),
    (re.compile(r"pdf", re.I), ["#PDFTools", "#StudentLife"]),
    (re.compile(r"photo|image|kb|passport|signature|exam|upsc|ssc|neet|jee|ibps|appsc|tgpsc|rrb", re.I), ["#ExamForms", "#PhotoResize", "#GovtJobs"]),
    (re.compile(r"video|mp3|gif|clip|crop|compress|ringtone|frame", re.I), ["#VideoEditing", "#MobileEditing"]),
    (re.compile(r"facebook|twitter|threads|x \(", re.I), ["#SocialMediaTips"]),
]
HOOKS = {
    "en": ["Need {name} on your phone? It takes under a minute.", "Stop searching apps. {name} works right in your browser.",
           "Free, no login, no watermark: {name} on WaveRise."],
    "te": ["Phone lo {name} kavala? Oka nimisham lo ayipothundi.", "App install avasaram ledu. Browser lone {name} cheyyandi.",
           "Free ga, login lekunda: WaveRise lo {name}."],
}
CTA = {"en": "Try it free: waverise.in{path}", "te": "Free ga try cheyyandi: waverise.in{path}"}
STEPS_LEAD = {"en": "How it works:", "te": "Ela cheyyali:"}


def _tags(name):
    out = []
    for pattern, tags in CATEGORY_TAGS:
        if pattern.search(name):
            out += [t for t in tags if t not in out]
    return (out + ["#WaveRise", "#FreeTools", "#MadeInIndia"])[:8]


def write(tool_id, kind, lang="en", variant=0):
    import wr_manage as mg
    import wr_brain
    if tool_id not in mg.TOOLS:
        raise HTTPException(422, "Choose a WaveRise tool first.")
    if kind not in KINDS:
        raise HTTPException(422, "Choose what to write.")
    lang = lang if lang in LANGS else "en"
    tool = mg.TOOLS[tool_id]
    name, path = tool["name"], tool["path"]
    info = wr_brain.GUIDE.get(tool_id, {})
    steps, faqs = info.get("st", []), info.get("q", [])
    hook = HOOKS[lang][variant % len(HOOKS[lang])].format(name=name)
    cta = CTA[lang].format(path=path)
    short = [re.sub(r"\s+", " ", s).strip() for s in steps[:3]]
    if kind == "instagram":
        body = hook + "\n\n" + (STEPS_LEAD[lang] + "\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(short, 1)) + "\n\n" if short else "") + cta + "\n\n" + " ".join(_tags(name))
        title = f"{name}: Instagram caption"
    elif kind == "whatsapp":
        body = hook + "\n" + cta
        title = f"{name}: WhatsApp message"
    elif kind == "youtube":
        yt_title = (f"{name} in 30 seconds | Free on WaveRise" if lang == "en" else f"{name} 30 seconds lo | WaveRise Free")[:95]
        desc = hook + "\n\n" + ("\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)) + "\n\n" if steps else "") + cta + "\n\n" + " ".join(_tags(name)[:5]) + " #Shorts"
        body, title = yt_title + "\n\n" + desc, f"{name}: YouTube Shorts"
    elif kind == "faq":
        if not faqs:
            return {"ok": False, "answer": "This tool has no verified FAQ answers yet, so no FAQ was written. Add FAQ answers in Guide editor first."}
        body = "\n\n".join(f"Q: {q}\nA: {a}" for q, a in faqs)
        title = f"{name}: FAQ"
    elif kind == "blog":
        if not steps:
            return {"ok": False, "answer": "This tool has no verified written steps yet, so no guide draft was written."}
        intro = (f"{hook} This guide shows the exact steps, a few tips, and answers to common questions." if lang == "en"
                 else f"{hook} Ee guide lo steps, tips, common questions anni unnayi.")
        body = (f"Title: How to use {name} on your phone\n\n{intro}\n\n## Steps\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
                + ("\n\n## Questions\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faqs) if faqs else "")
                + f"\n\n## Try it\n{cta}\n\nBefore publishing: test the steps on a phone, add your own screenshots, and check facts that can change (limits, sizes, app rules).")
        title = f"{name}: guide draft"
    else:
        body = (f"New on WaveRise: {name}. Free, works on your phone." if lang == "en" else f"WaveRise lo kotha: {name}. Free, phone lo pani chesthundi.")[:160]
        title = f"{name}: announcement"
    return {"ok": True, "answer": "Draft ready. Nothing was saved, published or posted. Copy it, edit it, and post it yourself.",
            "draft": {"title": title, "body": body, "kind": kind, "lang": lang, "path": path}}


# ----------------------------------------------------------- trending finder
CATEGORIES = {
    "photo": r"\b(photo|image|picture|selfie|passport|background|upscal\w*|enhanc\w*|resiz\w*|jpe?g|png|webp|avatar|headshot)\b",
    "pdf": r"\b(pdf|document|scan\w*|ocr|invoice|resume)\b",
    "video": r"\b(video|reels?|shorts|clip|trim\w*|compress\w*|gif|subtitles?|captions?|thumbnail)\b",
    "audio": r"\b(audio|mp3|music|song|ringtone|voice|tts|podcast|transcri\w*)\b",
    "ai": r"\b(ai|gpt|llm|chatbot|gemini|claude|agent|copilot|generator)\b",
    "social": r"\b(instagram|whatsapp|facebook|youtube|threads|twitter|telegram|status|sticker|hashtags?|tiktok)\b",
    "exams": r"\b(exam|forms?|signature|ssc|upsc|neet|jee|ibps|rrb|appsc|tgpsc|admit card|hall ticket|results?)\b",
}
CAT_RE = {k: re.compile(v, re.I) for k, v in CATEGORIES.items()}
TOOLISH = re.compile(r"\b(tools?|converter|maker|generator|editor|app|online|free|extension|plugin|open[- ]source|builder|remover|downloader|resizer)\b", re.I)
SOURCES = [
    {"id": "google_trends_in", "name": "Google Trends India", "kind": "rss", "weight": 3,
     "url": "https://trends.google.com/trending/rss?geo=IN", "strict": True},
    {"id": "product_hunt", "name": "Product Hunt", "kind": "atom", "weight": 2, "url": "https://www.producthunt.com/feed"},
    {"id": "hacker_news", "name": "Hacker News (Show HN)", "kind": "hn", "weight": 1,
     "url": "https://hn.algolia.com/api/v1/search?tags=show_hn&hitsPerPage=60&numericFilters=created_at_i>{since}"},
    {"id": "reddit", "name": "Reddit r/InternetIsBeautiful", "kind": "reddit", "weight": 2,
     "url": "https://www.reddit.com/r/InternetIsBeautiful/top.json?t=week&limit=50"},
]


def _clean(text, n=140):
    text = html.unescape(re.sub(r"<[^>]*>", " ", str(text or "")))
    return re.sub(r"\s+", " ", text).strip()[:n]


def _safe_link(url):
    url = str(url or "").strip()
    try:
        p = urlparse(url)
    except ValueError:
        return ""
    return url[:400] if p.scheme in ("http", "https") and p.hostname else ""


def _xml(text):
    if re.search(r"<!DOCTYPE|<!ENTITY", text[:4000], re.I):
        raise ValueError("DTD not allowed")
    return ET.fromstring(text)


def parse(kind, text):
    """Returns (title, link, engagement) tuples. Feed text is data only."""
    items = []
    if kind in ("rss", "atom"):
        root = _xml(text)
        for el in root.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            if tag not in ("item", "entry"):
                continue
            title, link, traffic = "", "", 0
            for child in el:
                ctag = child.tag.rsplit("}", 1)[-1]
                if ctag == "title":
                    title = child.text or ""
                elif ctag == "link":
                    link = child.get("href") or child.text or link
                elif ctag == "approx_traffic":
                    traffic = int(re.sub(r"\D", "", child.text or "") or 0)
            items.append((_clean(title), _safe_link(link), traffic))
    elif kind == "hn":
        for hit in (json.loads(text).get("hits") or []):
            items.append((_clean(re.sub(r"^Show HN:\s*", "", str(hit.get("title") or ""), flags=re.I)),
                          _safe_link(hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"), int(hit.get("points") or 0)))
    elif kind == "reddit":
        for child in ((json.loads(text).get("data") or {}).get("children") or []):
            d = child.get("data") or {}
            if d.get("over_18"):
                continue
            items.append((_clean(d.get("title")), _safe_link(d.get("url_overridden_by_dest") or d.get("url")), int(d.get("score") or 0)))
    return [i for i in items if i[0]]


def _matching_tools(title):
    import wr_manage as mg
    words = set(re.findall(r"[a-z0-9]{3,}", title.lower())) - {"the", "and", "for", "with", "free", "online", "tool", "tools", "maker", "your", "app"}
    hits = []
    for key, tool in mg.TOOLS.items():
        tool_words = set(re.findall(r"[a-z0-9]{3,}", tool["name"].lower())) - {"the", "and", "for", "with", "maker", "converter", "free"}
        if words & tool_words:
            hits.append((len(words & tool_words), tool["name"], tool["path"]))
    hits.sort(key=lambda h: (-h[0], h[1]))
    return [{"name": n, "path": p} for _, n, p in hits[:2]]


def classify(source, title, link, engagement):
    cats = [k for k, rx in CAT_RE.items() if rx.search(title)]
    toolish = bool(TOOLISH.search(title))
    if source.get("strict") and not cats:
        return None
    if not cats and not toolish:
        return None
    tools = _matching_tools(title) if cats else []
    score = source["weight"] * 10 + len(cats) * 6 + (4 if toolish else 0) + min(30, engagement // 20 if source["kind"] != "rss" else engagement // 5000)
    idea = (f"WaveRise already has {tools[0]['name']}. Refresh its guide, SEO title or a Reel around this trend." if tools
            else f"Possible new {cats[0]} tool or guide idea." if cats else "General tool trend. Check if it fits WaveRise.")
    return {"title": title, "link": link, "source": source["name"], "categories": cats, "existing": tools, "idea": idea, "score": score}


def _client():
    return httpx.Client(timeout=8, follow_redirects=True, headers={"User-Agent": UA, "Accept": "application/json, application/rss+xml, application/xml;q=0.9, */*;q=0.5"})


def fetch_trends(client=None, now=None):
    now = int(now or time.time())
    cl = client or _client()
    items, status = [], []
    try:
        for src in SOURCES:
            url = src["url"].format(since=now - 7 * 86400)
            try:
                r = cl.get(url)
                if r.status_code != 200:
                    status.append({"source": src["name"], "ok": False, "detail": f"HTTP {r.status_code}"})
                    continue
                text = r.content[:MAX_FEED_BYTES].decode("utf-8", "replace")
                raw = parse(src["kind"], text)
                kept = [c for c in (classify(src, *item) for item in raw[:80]) if c]
                items += kept
                status.append({"source": src["name"], "ok": True, "detail": f"{len(raw)} read, {len(kept)} tool-related"})
            except (httpx.HTTPError, ValueError, ET.ParseError, TypeError, AttributeError) as e:
                status.append({"source": src["name"], "ok": False, "detail": type(e).__name__})
    finally:
        if client is None:
            cl.close()
    seen, unique = set(), []
    for it in sorted(items, key=lambda i: -i["score"]):
        key = re.sub(r"\W+", "", it["title"].lower())[:60]
        if key in seen:
            continue
        seen.add(key)
        unique.append(it)
    return {"checked": now, "items": unique[:40], "sources": status,
            "note": "Public feeds only. Titles come from other websites: check them before acting. Nothing was posted anywhere."}


def cached_trends():
    from wr_store import STORE, StoreError
    if not STORE.ok:
        return None
    try:
        row = STORE.get_json(TRENDS_KEY)
    except StoreError:
        return None
    return row if isinstance(row, dict) else None


def refresh_trends(client=None):
    from wr_store import STORE, StoreError
    result = fetch_trends(client)
    if STORE.ok:
        try:
            STORE.set_json(TRENDS_KEY, result)
        except StoreError:
            pass
    return result


def daily(client=None):
    """Called from the daily cron after Wavi Operations: refresh trends if stale.
    Only on the production deployment, so tests and previews make no outside requests."""
    if client is None and os.getenv("VERCEL_ENV") != "production":
        return None
    row = cached_trends()
    if row and time.time() - row.get("checked", 0) < TRENDS_TTL:
        return row
    return refresh_trends(client)


# ------------------------------------------------------------------- routes
class WriteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: str = Field(max_length=30)
    kind: str = Field(max_length=20)
    lang: str = Field(default="en", max_length=5)
    variant: int = Field(default=0, ge=0, le=50)


def install(app, admin):
    @app.get("/api/admin/assist", include_in_schema=False)
    def state(request: Request):
        session = _role(admin, request, WRITER_ROLES | TREND_ROLES)
        import wr_manage as mg
        role = session["role"]
        data = {"version": VERSION, "role": role,
                "can": {"watch": role == "owner", "analyser": role == "owner", "writer": role in WRITER_ROLES, "trends": role in TREND_ROLES},
                "tools": [{"id": k, "label": v["name"]} for k, v in mg.TOOLS.items()],
                "kinds": [{"id": k, "label": v} for k, v in KINDS.items()],
                "langs": [{"id": k, "label": v} for k, v in LANGS.items()]}
        if role == "owner":
            data["watch"] = bug_watch()
        return admin.admin_json(data)

    @app.get("/api/admin/assist/tools", include_in_schema=False)
    async def tools(request: Request):
        _role(admin, request, OWNER_ONLY)
        admin.rate_limit("assist-tools", 30, 60)
        return admin.admin_json(await run_in_threadpool(analyse_tools))

    @app.post("/api/admin/assist/write", include_in_schema=False)
    async def writer(data: WriteBody, request: Request):
        session = _role(admin, request, WRITER_ROLES, True)
        admin.rate_limit("assist-write:" + session["role"], 60, 60)
        return admin.admin_json(write(data.tool, data.kind, data.lang, data.variant))

    @app.get("/api/admin/assist/trends", include_in_schema=False)
    def trends(request: Request):
        _role(admin, request, TREND_ROLES)
        return admin.admin_json({"last": cached_trends()})

    @app.post("/api/admin/assist/trends", include_in_schema=False)
    async def trends_refresh(request: Request):
        session = _role(admin, request, TREND_ROLES, True)
        admin.rate_limit("assist-trends", 6, 3600)
        result = await run_in_threadpool(refresh_trends)
        admin.audit(request, session["email"], "mini_wavi_trends_refresh", {"items": len(result["items"])})
        return admin.admin_json(result)
