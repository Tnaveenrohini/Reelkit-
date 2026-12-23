"""Public SEO for WaveRise: every page is rendered on the server with its own title, description, canonical URL,
Open Graph / Twitter tags and structured data. Admin edits (saved in the store) are applied here.
The site never depends on the store: if it is missing or down, the built-in SEO is used."""
import datetime as _dt, hashlib, html as _html, json, os, re, time
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from wr_store import STORE, StoreError
import wr_guides as WG
import wr_manage as MG
from wr_ads import (COMMUNITY_PAGES, DESKTOP_FRAME_PATH, NATIVE_FRAME_PATH, NativeFrameHost,
                    desktop_enabled, desktop_frame, direct_ad,
                    is_native_frame_host, native_embed, native_frame, native_frame_origin)
import wr_local as LC

ROOT = Path(__file__).parent
TEMPLATE_PATH = ROOT / "templates" / "index.html"
INFO_PAGES = ("about", "contact", "faq", "privacy", "terms", "dmca")
CACHE = {"Cache-Control": "public, max-age=0, s-maxage=30, must-revalidate"}
GA_RX = re.compile(r"^G-[A-Z0-9]{4,16}$")
VERIFY_RX = re.compile(r"^[A-Za-z0-9_\-]{10,120}$")
esc = lambda v: _html.escape(str(v), quote=True)


def _read_template():
    for p in (TEMPLATE_PATH, ROOT / "public" / "index.html"):     # public/ copy only for old local setups
        try:
            return p.read_text("utf-8")
        except OSError:
            continue
    print("[waverise] templates/index.html is missing from the deployment", flush=True)
    return ""


TEMPLATE = _read_template()
if not os.getenv("VERCEL"):   # Vercel Web Analytics only exists on Vercel; elsewhere its script would just 404
    TEMPLATE = TEMPLATE.replace('<script>window.va=window.va||function(){(window.vaq=window.vaq||[]).push(arguments)}</script><script defer src="/_vercel/insights/script.js"></script>', '')
# Big page scripts go out as separate files the browser keeps for a year (named by their content, so a change
# gets a new name). Only the copy sent to browsers changes; TEMPLATE stays the full source others read from.
ASSETS = {}


def _split_scripts(page):
    def cut(m):
        code = m.group(1)
        if len(code) < 20000:
            return m.group(0)
        name = "wr-" + hashlib.sha256(code.encode("utf-8")).hexdigest()[:12] + ".js"
        ASSETS[name] = code.encode("utf-8")
        return (f'<script src="/assets/{name}" '
                'onerror="document.documentElement.dataset.wrScriptFailed=1"></script>')
    page = re.sub(r"<script>(.*?)</script>", cut, page, flags=re.S)
    pre = "".join(f'<link rel="preload" as="script" href="/assets/{n}">' for n in ASSETS)
    return page.replace("</head>", pre + "</head>", 1) if pre else page


PAGE = _split_scripts(TEMPLATE)
try:
    SEO = json.loads(re.search(r'<script type="application/json" id="wr-seo">(.*?)</script>', TEMPLATE, re.S).group(1).replace("<\\/", "</"))
except Exception:
    SEO = {}
try:
    GUIDE = json.loads(re.search(r'<script type="application/json" id="wr-guide">(.*?)</script>', TEMPLATE, re.S).group(1).replace("<\\/", "</"))
except Exception:
    GUIDE = {}
DOWNLOADERS = ("video", "photo", "reels", "carousel", "facebook", "x")
ADS_PAGES = ("home", "reduce", "passport", "signature", "namedate", "topdf", "pdfkb", "mergepdf", "pdfjpg", "daily", "festival", "bgremove")   # never the pages that save from a link
ADS_VERIFICATION_CLIENT = "ca-pub-1656777927728387"  # public ID for site verification; does not activate ads
ADS_CLIENT_RX, ADS_SLOT_RX = re.compile(r"^ca-pub-\d{10,20}$"), re.compile(r"^\d{6,14}$")


def adsense():
    ads = MG.config()["ads"]
    if not ads["enabled"]: return "", ""
    c, sl = (ads["client"] or os.getenv("ADSENSE_CLIENT") or "").strip(), (ads["slot"] or os.getenv("ADSENSE_SLOT") or "").strip()
    return (c if ADS_CLIENT_RX.match(c) else ""), (sl if ADS_SLOT_RX.match(sl) else "")


try:
    _mt = os.path.getmtime(TEMPLATE_PATH)
    BUILT = time.strftime("%Y-%m-%d", time.gmtime(_mt)) if _mt > 1.6e9 else None
except OSError:
    BUILT = None


def faq_items():
    m = re.search(r'data-page="faq"[^>]*>(.*?)</article>', TEMPLATE, re.S)
    out = []
    for q, a in re.findall(r"<details><summary>(.*?)</summary>(.*?)</details>", m.group(1) if m else "", re.S):
        strip = lambda s: _html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
        out.append((strip(q), strip(a)))
    return out


# ---------------- settings and overrides (never break the public site) ----------------
DEFAULT_SETTINGS = {"visibility": True, "gsc_verification": "", "ga_id": "", "gsc_site": "", "ga_property": "", "robots_extra": "", "default_og": ""}


def _safe(loader, default):
    try:
        return loader()
    except StoreError as e:
        print("[waverise] store read failed, using defaults:", e, flush=True)
        return default
    except Exception as e:      # noqa: BLE001 - a broken value must never take the site down
        print("[waverise] store value unreadable:", e, flush=True)
        return default


def settings():
    if not STORE.ok:
        return dict(DEFAULT_SETTINGS)
    return {**DEFAULT_SETTINGS, **(_safe(lambda: STORE.cached("settings", lambda: STORE.get_json("settings", {}) or {}), {}) or {})}


def overrides(name):
    if not STORE.ok:
        return {}
    return _safe(lambda: STORE.cached(name, lambda: STORE.hall(name)), {})


def site_base(request: Request = None):
    env = (os.getenv("SITE_URL") or "").strip().rstrip("/")
    if env:
        return env
    if request is None:
        return ""
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0].strip()
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
    return f"{proto}://{host}" if host else ""


def path_of(key, lang=None):
    p = "/" if key == "home" or not SEO.get(key, {}).get("s") else "/" + SEO[key]["s"]
    return p if not lang else "/" + lang + ("" if p == "/" else p)


def alternates(key, base):
    """hreflang list for a page that has language versions: [(hreflang, url)], English first."""
    langs = LC.langs_for(key) if not effective(key)["noindex"] else []
    if not langs:
        return []
    return [("en", base + path_of(key))] + [(l, base + path_of(key, l)) for l in langs] + [("x-default", base + path_of(key))]


def _i18n():
    m = re.search(r"const I18N=(\{.*?\});?\n", TEMPLATE or "")
    try:
        return json.loads(m.group(1)) if m else {}
    except ValueError:
        return {}


I18N = _i18n()


def translate_static(page, lang):
    """Language pages are sent already in that language (headings, buttons, menus), not translated later in the browser."""
    tr = I18N.get(lang) or {}
    return re.sub(r'(<[a-z0-9]+\b[^<>]*\bdata-i="([a-z0-9_]+)"[^<>]*>)([^<]*)(?=<)',
                  lambda m: m.group(1) + (esc(tr[m.group(2)]) if m.group(2) in tr and m.group(3).strip() else m.group(3)), page)


def strip_info_pages(page, key):
    """Every page carried the full About, FAQ, Privacy, Terms and DMCA text, hidden. Search engines read hidden text,
    so each tool looked like a copy of the same long page. Keep only the info page being shown; the browser loads
    the others from the server when someone opens them."""
    for k in INFO_PAGES:
        if k != key:
            page = re.sub(rf'<article class="page" data-page="{k}" hidden>.*?</article>', "", page, count=1, flags=re.S)
    return page


def effective(key):
    """The SEO actually used for a page: built-in values with admin overrides on top."""
    e, ov, st = SEO.get(key, {}), overrides("meta").get(key, {}), settings()
    return {"t": (ov.get("t") or e.get("t") or "WaveRise").strip(), "d": (ov.get("d") or e.get("d") or "").strip(),
            "og": (ov.get("og") or st.get("default_og") or "").strip(), "noindex": bool(ov.get("noindex")) or not st.get("visibility", True) or MG.config()["tools"].get(key) is False,
            "page_noindex": bool(ov.get("noindex"))}


def auto_schema(key, base, eff, lang=None):
    url = base + path_of(key, lang)
    site = {"@type": "WebSite", "@id": base + "/#website", "name": "WaveRise", "url": base + "/", "inLanguage": ["en", "hi", "ta", "te"]}
    org = {"@type": "Organization", "@id": base + "/#org", "name": "WaveRise", "url": base + "/", "logo": base + "/icon-512.png"}
    e = dict(SEO.get(key, {}))
    if lang:
        e.update({k: v for k, v in (LC.get(lang, key) or {}).items() if v})
    if key == "faq":
        items = faq_items()
        if items:
            return {"@context": "https://schema.org", "@type": "FAQPage", "url": url, "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}
    if key == "home":
        return {"@context": "https://schema.org", "@graph": [site, org, {"@type": "WebPage", "name": eff["t"], "url": url, "description": eff["d"], "inLanguage": lang or "en", "isPartOf": {"@id": base + "/#website"}}]}
    if e.get("h"):
        app = {"@type": "WebApplication", "name": e["h"], "url": url, "description": eff["d"], "applicationCategory": "MultimediaApplication",
               "operatingSystem": "Any", "isPartOf": {"@id": base + "/#website"}, "publisher": {"@id": base + "/#org"},
               "offers": {"@type": "Offer", "price": "0", "priceCurrency": "INR"}, "inLanguage": lang or "en"}
        crumbs = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "WaveRise", "item": base + ("/" + lang if lang else "/")},
            {"@type": "ListItem", "position": 2, "name": e["h"], "item": url}]}
        graph = [app, crumbs]
        g = GUIDE.get(key) or {}
        if g.get("q") and not lang:
            graph.append({"@type": "FAQPage", "url": url, "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in g["q"]]})
        return {"@context": "https://schema.org", "@graph": graph}
    return {"@context": "https://schema.org", "@type": "WebPage", "name": eff["t"], "url": url, "description": eff["d"], "isPartOf": {"@id": base + "/#website"}}


def schema_for(key, base, eff, lang=None):
    if lang:
        return auto_schema(key, base, eff, lang)
    sc = overrides("schema").get(key) or {}
    mode = sc.get("mode", "auto")
    if mode == "off":
        return None
    if mode == "custom" and sc.get("json"):
        try:
            return json.loads(sc["json"])
        except ValueError:
            pass
    return auto_schema(key, base, eff)


def comm_flag(page):
    """data-comm="1" switches on Ringtones & Wallpapers in the page when its backend is ready."""
    try:
        import wr_comm
        on = wr_comm.ready()
    except Exception:
        on = False
    return page.replace('<html lang="en"', '<html lang="en" data-comm="1"', 1) if on else page


def render(key, request: Request, lang=None):
    page = PAGE
    if not page or key not in SEO:
        return None, False
    base, e, eff, st = site_base(request), SEO[key], effective(key), settings()
    lc = LC.get(lang, key) if lang else None
    if lang and not lc:
        return None, False
    if lc:
        e = {**e, **lc}
        eff = {**eff, "t": lc["t"], "d": lc["d"]}
    url = base + path_of(key, lang)
    og = eff["og"] or base + "/og-image.jpg?v=12"
    t, d = esc(eff["t"]), esc(eff["d"])
    page = re.sub(r"<title>.*?</title>", lambda _: f"<title>{t}</title>", page, count=1, flags=re.S)
    page = re.sub(r'<meta name="description" content="[^"]*">', lambda _: f'<meta name="description" content="{d}">', page, count=1)
    page = re.sub(r'<link rel="canonical" href="[^"]*">', lambda _: f'<link rel="canonical" href="{esc(url)}">', page, count=1)
    page = re.sub(r'<meta property="og:title" content="[^"]*">', lambda _: f'<meta property="og:title" content="{t}">', page, count=1)
    page = re.sub(r'<meta property="og:description" content="[^"]*">', lambda _: f'<meta property="og:description" content="{d}">', page, count=1)
    page = re.sub(r'<meta property="og:url" content="[^"]*">', lambda _: f'<meta property="og:url" content="{esc(url)}">', page, count=1)
    page = page.replace('content="/og-image.jpg?v=12"', f'content="{esc(og)}"')
    if e.get("h"):
        page = page.replace('<h1 id="h"></h1><p id="p"></p>', f'<h1 id="h">{esc(e["h"])}</h1><p id="p">{esc(e["p"])}</p>', 1)
        ah = e["h"] if lc else "About " + ("WaveRise" if key == "home" else e["h"])
        page = page.replace('<h2 id="ah"></h2><p id="ap"></p>', f'<h2 id="ah">{esc(ah)}</h2><p id="ap">{esc(e["a"])}</p>', 1)
    alts = alternates(key, base)
    if alts:     # plain links to the other language versions, so search engines also find them by following links
        links = " · ".join(f'<a href="{esc(u[len(base):] or "/")}" hreflang="{l}" lang="{l}">{LC.NAMES[l]}</a>'
                           for l, u in alts if l not in ("x-default", lang or "en"))
        page = re.sub(r'(<section[^>]*id="about-tool"[^>]*>.*?</p>)', lambda m: m.group(1) + f'<p class="langalt" id="langalt">{links}</p>',
                      page, count=1, flags=re.S)
    page = strip_info_pages(page, key)
    if lc:
        page = translate_static(page, lang)
    page = body_for(page, key)
    soon = ",".join({"youtube": "yt"}.get(x, x) for x in (x.strip().lower() for x in os.getenv("SOON_SITES", "youtube").split(",")) if x)
    page = page.replace('<html lang="en"', f'<html lang="{lang or "en"}" data-soon="{esc(soon)}"', 1)
    if lc:
        boot = json.dumps({"l": lang, "k": key, **lc}, ensure_ascii=False).replace("</", "<\\/")
        page = page.replace("<head>", f"<head><script>window.WR_LANG={json.dumps(lang)};window.WR_LOC={boot}</script>", 1)
    page = comm_flag(page)
    page = first_paint(page, key)
    if key in INFO_PAGES:
        page = page.replace(f'<article class="page" data-page="{key}"', f'<article class="page" data-page="{key}" lang="en"', 1)
    ld = schema_for(key, base, eff, lang)
    ld_html = "" if ld is None else '<script type="application/ld+json" id="wr-ld">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    page = re.sub(r'<script type="application/ld\+json" id="wr-ld">.*?</script>', lambda _: ld_html, page, count=1, flags=re.S)
    # the page's own SEO table, so moving between tools in the browser shows the edited titles too
    meta_ov = overrides("meta")
    if meta_ov and not lc:
        table = {k: {**v, **{f: meta_ov[k][f] for f in ("t", "d") if meta_ov.get(k, {}).get(f)}} for k, v in SEO.items()}
        js = json.dumps(table, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        page = re.sub(r'(<script type="application/json" id="wr-seo">).*?(</script>)', lambda m: m.group(1) + js + m.group(2), page, count=1, flags=re.S)
    head = [f'<link rel="alternate" hreflang="{l}" href="{esc(u)}">' for l, u in alts]
    if lc:
        head.append('<meta property="og:locale" content="' + {"te": "te_IN", "hi": "hi_IN", "ta": "ta_IN"}[lang] + '">')
    head += [f'<meta name="twitter:title" content="{t}">', f'<meta name="twitter:description" content="{d}">',
            '<meta name="robots" content="' + ("noindex, nofollow" if eff["noindex"] else "index, follow, max-image-preview:large") + '">']
    v = (st.get("gsc_verification") or "").strip()
    if v and VERIFY_RX.match(v):
        head.append(f'<meta name="google-site-verification" content="{esc(v)}">')
    ga = (st.get("ga_id") or "").strip().upper()
    if GA_RX.match(ga):
        head.append(f'<script async src="https://www.googletagmanager.com/gtag/js?id={ga}"></script>'
                    f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag('js',new Date());gtag('config','{ga}',{{anonymize_ip:true}});</script>")
    ads_enabled = key not in COMMUNITY_PAGES and key in MG.config()["ads"]["pages"]
    page = page.replace("</head>", "\n".join(head + ads_head(ads_enabled)) + "\n</head>", 1)
    page = ads_body(page, request, key)
    return MG.inject(page), eff["noindex"]


_MODES = None


def _modes():
    """Tool key -> screen mode and the English header subtitles, read from the page script."""
    global _MODES
    if _MODES is None:
        src = TEMPLATE or ""
        m = re.search(r"const M=\{([^}]*)\}", src)
        modes = dict(re.findall(r"(\w+):'(\w+)'", m.group(1))) if m else {}
        i18n = re.search(r"^const I18N=(\{.*?\});$", src, re.M)
        try:
            en = json.loads(i18n.group(1)).get("en", {}) if i18n else {}
        except ValueError:
            en = {}
        _MODES = (modes, en)
    return _MODES


def first_paint(page, key):
    """Send each page already in its final look, so a refresh never flashes the old header or menu."""
    modes, en = _modes()
    cls, title, sub, hide_chat = [], "", "", False
    comm_on = 'data-comm="1"' in page
    if key == "home":
        cls = ["bnon", "hubpg"]
        page = page.replace('<section id="home2" class="h2" hidden', '<section id="home2" class="h2"', 1)
        page = page.replace('<div class="adanchor tool" data-ad="tool">', '<div class="adanchor tool" data-ad="tool" hidden>', 1)
    elif key == "chat":
        cls, title, hide_chat = ["bnon", "cpg", "tpg"], en.get("nav_chat", "Chat"), True
        page = page.replace('aria-labelledby="cph1" hidden>', 'aria-labelledby="cph1">', 1)
    elif key in ("ringtones", "wallpapers") and comm_on:
        cls, title, hide_chat = ["bnon", "cmg", "tpg"], en.get("t_comm", "Ringtones & Wallpapers"), True
        page = page.replace('id="community" class="comm" hidden', 'id="community" class="comm"', 1)
    elif key == "guides":
        cls, title, hide_chat = ["bnon", "tpg"], en.get("nav_guides", "Guides"), True
    elif key in ("about", "contact", "faq", "privacy", "terms", "dmca"):
        cls, hide_chat = ["bnon"], True
    elif key in modes:
        mode = modes[key]
        if mode in ("download", "fb", "x"):
            cls = ["dlpg"]
        else:
            cls, title = ["tpg"], SEO.get(key, {}).get("h") or ""
            sub = en.get({"kb": "kb_sub"}.get(mode, "bsub"), "")
    nav_a = page.find('<nav id="bnav"'); nav_b = page.find("</nav>", nav_a)
    if nav_a > 0 and nav_b > 0:                    # the phone menu: the same five items the script would leave
        bar = page[nav_a:nav_b]
        bar = re.sub(r'<a\b[^>]*\bdata-nocomm\b[^>]*>.*?</a>', "", bar, flags=re.S) if comm_on else re.sub(r'<a\b[^>]*\bdata-comm\b[^>]*>.*?</a>', "", bar, flags=re.S)
        page = page[:nav_a] + bar + page[nav_b:]
    if cls:
        page = page.replace('<html lang="en"', f'<html lang="en" class="{" ".join(cls)}"', 1)
    if title:
        page = page.replace('<b id="htt"></b><small id="hts"></small>', f'<b id="htt">{esc(title)}</b><small id="hts">{esc(sub)}</small>', 1)
    if hide_chat:                                   # pages without the tool box: hide every tool block, show the right article
        page = re.sub(r'<(div|section|aside)([^>]*\bclass="(?:[^"]*\s)?tool(?:\s[^"]*)?")((?:(?!\bhidden\b)[^>])*)>',
                      lambda m: f"<{m.group(1)}{m.group(2)}{m.group(3)} hidden>", page)
        if key in ("about", "contact", "faq", "privacy", "terms", "dmca"):
            page = page.replace(f'data-page="{key}" hidden', f'data-page="{key}"', 1)
    return _one_h1(page, None if hide_chat and key in ("ringtones", "wallpapers") else key)


H1_IDS = ("h", "h2t", "cph1")


def _one_h1(page, key):
    """Google should see one main heading. Keep the one this page shows; the page's other built-in headings become plain headings."""
    keep = {"home": "h2t", "chat": "cph1", None: None}.get(key, "h")   # None: the page's script draws its own heading
    if key in INFO_PAGES:      # the page's own title is its main heading
        keep = None
        page = re.sub(rf'(<article class="page" data-page="{key}"[^>]*>.*?)<h2([ >])(.*?)</h2>', r'\1<h1 class="pgh"\2\3</h1>', page, count=1, flags=re.S)
    if re.search(r'<h1(?![^>]*\bid="(?:h|h2t|cph1)")[\s>]', page):
        keep = None                                    # an article page brings its own main heading
    for hid in H1_IDS:
        if hid != keep:
            page = re.sub(rf'<h1 id="{hid}"([^>]*)>(.*?)</h1>', rf'<div id="{hid}"\1 role="heading" aria-level="2">\2</div>', page, count=1, flags=re.S)
    return page


def body_for(page, key):
    """The page body for one address: the tools hub on the home page, each tool's own guide on tool pages."""
    if key == "home":
        page = page.replace('<section id="hub" class="hub" hidden', '<section id="hub" class="hub"', 1)
        page = page.replace('<html lang="en"', '<html lang="en" data-view="home"', 1)
        page = page.replace('<section class="tool tguide" id="tguide">', '<section class="tool tguide" id="tguide" hidden>', 1)
    if key == "ringtone":
        page = page.replace('id="ringtone-android-guide" hidden', 'id="ringtone-android-guide"', 1)
    g = GUIDE.get(key)
    if g and key in SEO:
        name = lambda k: SEO.get(k, {}).get("h") or k
        page = page.replace('<h2 id="tgh"></h2><ol id="tgs"></ol>', f'<h2 id="tgh">How to use {esc(SEO[key]["h"])}</h2><ol id="tgs">' + "".join(f"<li>{esc(t)}</li>" for t in g["st"]) + "</ol>", 1)
        page = page.replace('<div id="tgq"></div>', '<div id="tgq">' + "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in g["q"]) + "</div>", 1)
        page = page.replace('<div id="tgr" class="tgr"></div>', '<div id="tgr" class="tgr">' + "".join(f'<a class="hchip" href="{esc(path_of(k))}">{esc(name(k))}</a>' for k in g["r"] if k in SEO) + "</div>", 1)
    elif key != "home":
        page = page.replace('<section class="tool tguide" id="tguide">', '<section class="tool tguide" id="tguide" hidden>', 1)
    if key not in DOWNLOADERS:
        page = page.replace('<section id="sharehelp" class="tool">', '<section id="sharehelp" class="tool" hidden>', 1)
    return page


def adsense_verification_client():
    # Google must be able to verify this site before ads are switched on.
    ads = MG.config()["ads"]
    c = (ads["client"] or os.getenv("ADSENSE_CLIENT") or "").strip()
    return c if ADS_CLIENT_RX.fullmatch(c) else ADS_VERIFICATION_CLIENT


def ads_head(on_this_page):
    c, _ = adsense()
    out = [f'<meta name="google-adsense-account" content="{esc(adsense_verification_client())}">']
    if c and on_this_page and MG.config()["ads"]["provider"] == "adsense":
        out.append(f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(c)}" crossorigin="anonymous"></script>')
    return out


def ads_body(page, request, key=""):
    ads = MG.config()["ads"]
    provider = ads["provider"]
    c, sl = adsense()
    native = provider == "adsterra" and bool(native_embed(ads["native_code"]))
    direct = direct_ad(ads["direct_url"])
    origin = native_frame_origin(request) if request else ""
    if key == "home" and origin and desktop_enabled(ads):
        label = {"te": "ప్రకటన", "hi": "विज्ञापन", "ta": "விளம்பரம்"}.get(
            (request.url.path.strip("/").split("/") or [""])[0], "Advertisement")
        slot = (f'<aside id="wr-desktop-ad" hidden data-src="{origin}{DESKTOP_FRAME_PATH}" '
                'style="width:min(728px,calc(100% - 32px));margin:28px auto;clear:both">'
                f'<small>{label}</small></aside><script defer src="/desktop-ad.js?v=1"></script>')
        page = page.replace("<footer>", slot + "<footer>", 1)
    if not ads["enabled"] or not (native or direct or (provider == "adsense" and c)):
        return page
    cfg = json.dumps({"provider": provider, "c": c if provider == "adsense" else "",
                      "s": sl if provider == "adsense" else "", "native": native, "direct": direct,
                      "native_origin": native_frame_origin(request) if native and request else "",
                      "pages": [key for key in ads["pages"] if key not in COMMUNITY_PAGES],
                      "placements": ads["placements"]})
    return page.replace('<script type="application/json" id="wr-ads">{}</script>', f'<script type="application/json" id="wr-ads">{cfg}</script>', 1)


def render_guide(slug, request: Request):
    """/guides and /guides/<slug>: the same page and header, with the article in place of the tool."""
    page = PAGE
    g = WG.get_guide(slug) if slug else None
    if not page or (slug and not g):
        return None
    base, st = site_base(request), settings()
    path = f"/guides/{slug}" if g else "/guides"
    title = f"{g.get('seo_title', g['title'])} – WaveRise Guides" if g else "Guides – Step-by-step help for forms, photos and WhatsApp | WaveRise"
    desc = g["desc"] if g else "Free step-by-step guides from WaveRise: photo sizes for exam forms, signatures, passport photos, WhatsApp Status, festival greetings and more."
    ov = overrides("meta").get("guide:" + (slug or "index"), {})
    title, desc = (ov.get("t") or title).strip(), (ov.get("d") or desc).strip()
    noindex = bool(ov.get("noindex")) or not st.get("visibility", True)
    url, t, d = base + path, esc(title), esc(desc)
    og = (ov.get("og") or st.get("default_og") or "").strip() or base + "/og-image.jpg?v=12"
    page = re.sub(r"<title>.*?</title>", lambda _: f"<title>{t}</title>", page, count=1, flags=re.S)
    page = re.sub(r'<meta name="description" content="[^"]*">', lambda _: f'<meta name="description" content="{d}">', page, count=1)
    page = re.sub(r'<link rel="canonical" href="[^"]*">', lambda _: f'<link rel="canonical" href="{esc(url)}">', page, count=1)
    page = re.sub(r'<meta property="og:title" content="[^"]*">', lambda _: f'<meta property="og:title" content="{t}">', page, count=1)
    page = re.sub(r'<meta property="og:description" content="[^"]*">', lambda _: f'<meta property="og:description" content="{d}">', page, count=1)
    page = re.sub(r'<meta property="og:url" content="[^"]*">', lambda _: f'<meta property="og:url" content="{esc(url)}">', page, count=1)
    page = page.replace('content="/og-image.jpg?v=12"', f'content="{esc(og)}"')
    ld = WG.article_ld(g, base) if g else {"@context": "https://schema.org", "@type": "CollectionPage", "name": "WaveRise Guides", "url": url, "description": desc,
                                           "hasPart": [{"@type": "Article", "headline": x["title"], "url": f"{base}/guides/{x['slug']}"} for x in WG.list_guides()]}
    page = re.sub(r'<script type="application/ld\+json" id="wr-ld">.*?</script>',
                  lambda _: '<script type="application/ld+json" id="wr-ld">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>", page, count=1, flags=re.S)
    page = page.replace('<html lang="en"', '<html lang="en" data-view="guide"', 1)
    page = comm_flag(page)
    page = first_paint(page, "guides")
    page = page.replace('<div id="pages">', '<div id="pages">' + (WG.article_html(g) if g else WG.index_html()), 1)
    page = _one_h1(page, "guides")
    page = page.replace('<section class="tool tguide" id="tguide">', '<section class="tool tguide" id="tguide" hidden>', 1)
    head = [f'<meta name="twitter:title" content="{t}">', f'<meta name="twitter:description" content="{d}">',
            '<meta name="robots" content="' + ("noindex, nofollow" if noindex else "index, follow, max-image-preview:large") + '">']
    v = (st.get("gsc_verification") or "").strip()
    if v and VERIFY_RX.match(v):
        head.append(f'<meta name="google-site-verification" content="{esc(v)}">')
    ga = (st.get("ga_id") or "").strip().upper()
    if GA_RX.match(ga):
        head.append(f'<script async src="https://www.googletagmanager.com/gtag/js?id={ga}"></script>'
                    f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag('js',new Date());gtag('config','{ga}',{{anonymize_ip:true}});</script>")
    page = page.replace("</head>", "\n".join(head + ads_head("guides" in MG.config()["ads"]["pages"])) + "\n</head>", 1)
    return MG.inject(ads_body(page, request)), noindex


LOCAL_CREATOR_TOOLS = {
    "/thumbnail-maker": ("thumbnail-maker.html", "YouTube Thumbnail & Reel Cover Maker | WaveRise",
                         "Create original thumbnails and vertical reel covers from your photos and text, then export PNG on your device."),
    "/pdf-splitter": ("pdf-splitter.html", "Split PDF & Organize Pages Online | WaveRise",
                      "Select, extract and reorder PDF pages on your device. Download a new PDF without uploading your document."),
}


def render_local_creator_tool(request, path):
    filename, title, desc = LOCAL_CREATOR_TOOLS[path]
    url = site_base(request) + path
    page = (ROOT / "templates" / filename).read_text(encoding="utf-8")
    values = {"TITLE": title, "DESCRIPTION": desc, "CANONICAL": url}
    page = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: esc(values[m[1]]) if m[1] in values else m[0], page)
    tags = []
    if 'property="og:image"' not in page:
        tags.append(f'<meta property="og:image" content="{esc(site_base(request) + "/og-image.jpg?v=12")}">')
    if 'name="twitter:card"' not in page:
        tags.append('<meta name="twitter:card" content="summary_large_image">')
    if 'type="application/ld+json"' not in page:
        structured = json.dumps({"@context": "https://schema.org", "@type": "WebApplication",
                                 "name": title.split(" | ")[0], "description": desc, "url": url,
                                 "applicationCategory": "UtilitiesApplication", "operatingSystem": "Web browser",
                                 "isAccessibleForFree": True}).replace("<", "\\u003c")
        tags.append(f'<script type="application/ld+json">{structured}</script>')
    page = page.replace("</head>", "\n".join(tags) + "\n</head>", 1)
    headers = {
        **CACHE,
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                   "img-src 'self' blob: data:; worker-src 'self' blob:; "
                                   "connect-src 'self'; media-src blob:; font-src 'self'; "
                                   "base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
    }
    if not settings().get("visibility", True):
        headers["X-Robots-Tag"] = "noindex, nofollow"
    return HTMLResponse(page, headers=headers)


REEL_PATH = "/reel-safe-zone"
REEL_TEXT = {
    "en": ("Reel Safe Zone Preview for Instagram | WaveRise",
           "Preview a 9:16 reel with adjustable safe margins and a movable caption. Try your own photo or video without uploading it."),
    "te": ("రీల్స్ సేఫ్ జోన్ ప్రివ్యూ | WaveRise",
           "మీ ఫొటో లేదా వీడియోను అప్‌లోడ్ చేయకుండా 9:16 రీల్‌లో క్యాప్షన్, సేఫ్ జోన్ మార్జిన్‌లను చెక్ చేయండి."),
}


def reel_alternates(base):
    return [("en", base + REEL_PATH), ("te", base + "/te" + REEL_PATH), ("x-default", base + REEL_PATH)]


def render_reel_preview(request, lang):
    base = site_base(request)
    urls = dict(reel_alternates(base))
    title, desc = REEL_TEXT[lang]
    values = {"LANG": lang, "TITLE": title, "DESCRIPTION": desc, "CANONICAL": urls[lang],
              "ALTERNATE_EN": urls["en"], "ALTERNATE_TE": urls["te"]}
    page = (ROOT / "templates" / "reel-safe-zone.html").read_text(encoding="utf-8")
    page = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: esc(values[m[1]]), page)
    st = settings()
    h = dict(CACHE)
    visible = st.get("visibility", True)
    if not visible:
        h["X-Robots-Tag"] = "noindex, nofollow"
    image = (st.get("default_og") or "").strip() or base + "/og-image.jpg?v=12"
    ld = {"@context": "https://schema.org", "@type": "WebApplication",
          "name": title.split(" | ")[0], "description": desc, "inLanguage": lang,
          "url": urls[lang], "applicationCategory": "MultimediaApplication",
          "operatingSystem": "Web browser", "isAccessibleForFree": True}
    structured = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    head = [f'<meta property="og:image" content="{esc(image)}">',
            '<meta name="twitter:card" content="summary_large_image">',
            '<meta name="robots" content="' + ("index, follow" if visible else "noindex, nofollow") + '">',
            f'<script type="application/ld+json">{structured}</script>']
    page = page.replace("</head>", "\n".join(head) + "\n</head>", 1)
    return HTMLResponse(MG.inject(page), headers=h)


def page_response(key, request: Request, lang=None):
    try:
        body, noindex = render(key, request, lang)
    except Exception as e:      # noqa: BLE001
        print("[waverise] page render failed:", key, e, flush=True)
        body, noindex = None, False
    if body is None:
        return HTMLResponse("<!doctype html><title>WaveRise</title><p>WaveRise is updating. Please reload in a minute.</p>", status_code=503,
                            headers={"Cache-Control": "no-store", "Retry-After": "60"})
    h = {"Cache-Control": "no-store"} if "_wr_retry" in request.query_params else dict(CACHE)
    if not noindex:
        try:
            indexnow_once(site_base(request))
        except Exception:       # noqa: BLE001
            pass
    if noindex:
        h["X-Robots-Tag"] = "noindex, nofollow"
    return HTMLResponse(body, headers=h)


# ---------------- IndexNow: tell Bing, Yandex and others about new pages right after a deploy ----------------
INDEXNOW_KEY = hashlib.sha256(("waverise-indexnow:" + (os.getenv("SESSION_SECRET") or "waverise")).encode()).hexdigest()[:32]


def _deploy_id():
    return os.getenv("VERCEL_DEPLOYMENT_ID") or os.getenv("VERCEL_GIT_COMMIT_SHA") or hashlib.sha1((PAGE or "").encode()).hexdigest()[:12]


def indexnow_once(base):
    """Once per deploy (across all server copies), send every sitemap address to IndexNow. Production only."""
    live = os.getenv("VERCEL_ENV") == "production" or (os.getenv("SITE_URL") and not os.getenv("VERCEL_ENV"))
    if not live or os.getenv("INDEXNOW", "1") == "0" or not base.startswith("https://"):
        return None
    try:
        if not STORE.cmd("SET", STORE.k("indexnow:" + _deploy_id()), str(int(time.time())), "NX", "EX", 120 * 86400):
            return None
    except Exception:       # noqa: BLE001 - no store, no ping; never break the page
        return None
    import urllib.request
    urls = [r[0] for r in sitemap_urls(base)][:10000]
    host = base.split("://", 1)[1].split("/", 1)[0]
    body = json.dumps({"host": host, "key": INDEXNOW_KEY, "keyLocation": f"{base}/{INDEXNOW_KEY}.txt", "urlList": urls}).encode()
    try:
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=4) as r:
            code = r.status
    except Exception as e:      # noqa: BLE001
        code = getattr(e, "code", None) or type(e).__name__
    try:
        STORE.cmd("SET", STORE.k("indexnow:last"), json.dumps({"at": int(time.time()), "urls": len(urls), "result": code}))
    except Exception:       # noqa: BLE001
        pass
    print(f"[waverise] IndexNow: sent {len(urls)} addresses, answer {code}", flush=True)
    return code


# ---------------- sitemap and robots.txt ----------------
SITEMAP_MAX = 45000


def sitemap_urls(base):
    lastmod = overrides("lastmod")
    out = []
    for k in SEO:
        if effective(k)["noindex"]:
            continue
        lm = lastmod.get(k) if isinstance(lastmod.get(k), str) else BUILT
        alts = alternates(k, base)
        out.append((base + path_of(k), lm, "1.0" if k == "home" else "0.3" if k in INFO_PAGES else "0.8", alts))
        if alts:
            out += [(base + path_of(k, l), lm, "0.9" if k == "home" else "0.7", alts) for l in LC.langs_for(k)]
    if settings().get("visibility", True):
        out.append((base + "/motion-studio", BUILT, "0.8", []))
        out.extend((base + path, BUILT, "0.8", []) for path in LOCAL_CREATOR_TOOLS)
        reel = reel_alternates(base)
        out.extend((url, BUILT, "0.8", reel) for lang, url in reel if lang != "x-default")
        out.append((base + "/guides", WG.UPDATED, "0.7", []))
        out += [(f"{base}/guides/{g['slug']}", g.get("_updated", WG.UPDATED), "0.7", []) for g in WG.list_guides()]
    return out


def _urlset(urls):
    def row(u, lm, p, alts=()):
        x = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{esc(a)}"/>' for l, a in alts)
        return f"  <url><loc>{esc(u)}</loc>" + (f"<lastmod>{lm}</lastmod>" if lm else "") + f"<priority>{p}</priority>{x}</url>\n"
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
            + "".join(row(*r) for r in urls) + "</urlset>\n")


def sitemap_xml(base, part=None):
    urls = sitemap_urls(base)
    if len(urls) <= SITEMAP_MAX:
        return _urlset(urls) if part is None else None
    chunks = [urls[i:i + SITEMAP_MAX] for i in range(0, len(urls), SITEMAP_MAX)]
    if part is None:     # sitemap index once the site grows past one file
        rows = "".join(f"  <sitemap><loc>{esc(base)}/sitemap-{i + 1}.xml</loc></sitemap>\n" for i in range(len(chunks)))
        return '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</sitemapindex>\n"
    return _urlset(chunks[part - 1]) if 1 <= part <= len(chunks) else None


ROBOTS_LINE = re.compile(r"^(User-agent|Allow|Disallow|Crawl-delay):\s*\S.{0,200}$", re.I)
ROBOTS_PROTECTED = ("Disallow: /api/", "Disallow: /admin")


def clean_robots_extra(text):
    lines, bad = [], []
    for ln in (text or "").splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        (lines if ROBOTS_LINE.match(ln) else bad).append(ln)
    return lines[:50], bad


def robots_txt(base):
    st = settings()
    if not st.get("visibility", True):
        return f"# Search engines are switched off for this site in the WaveRise admin.\nUser-agent: *\nDisallow: /\n"
    extra, _ = clean_robots_extra(st.get("robots_extra"))
    body = ["User-agent: *", "Allow: /", *ROBOTS_PROTECTED, *extra, "", f"Sitemap: {base}/sitemap.xml", ""]
    return "\n".join(body)


# ---------------- redirects and 404 monitoring ----------------
SCANNER = re.compile(r"(\.php|\.env|\.git|wp-|/cgi-bin|\.asp|xmlrpc|/vendor/|/\.well-known/(?!security))", re.I)


def norm_path(p):
    p = "/" + (p or "").strip().lstrip("/")
    return p.rstrip("/") if len(p) > 1 else p


# tools that were retired: send their old addresses (and Google's links) to the closest tool that's still here
RETIRED = {"/resize-video": "/compress-video-for-whatsapp", "/fancy-text": "/", "/photos-to-reel": "/instagram-carousel-downloader",
           "/smart-crop": "/passport-photo-maker", "/caption-writer": "/instagram-caption-copier", "/instagram-grid-maker": "/"}


def not_found(request: Request):
    path = request.url.path
    if request.method in ("GET", "HEAD") and norm_path(path) in RETIRED:
        return RedirectResponse(RETIRED[norm_path(path)], status_code=301)
    if request.method in ("GET", "HEAD"):
        rd = overrides("redirects").get(norm_path(path))
        if rd and rd.get("to"):
            if STORE.ok:
                try:
                    STORE.cmd("ZINCRBY", STORE.k("redirect_hits"), 1, norm_path(path))
                except StoreError:
                    pass
            return RedirectResponse(rd["to"], status_code=int(rd.get("code", 301)))
        if STORE.ok:
            try:
                if SCANNER.search(path):
                    STORE.cmd("INCR", STORE.k("404_scanners"))
                else:
                    key = path[:300]
                    STORE.cmd("ZINCRBY", STORE.k("404"), 1, key)
                    STORE.cmd("HSET", STORE.k("404meta"), key, json.dumps({"last": int(time.time()), "ref": (request.headers.get("referer") or "")[:300]}))
                    if (STORE.cmd("ZCARD", STORE.k("404")) or 0) > 600:
                        STORE.cmd("ZREMRANGEBYRANK", STORE.k("404"), 0, -501)
            except StoreError:
                pass
    body = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex"><title>Page not found – WaveRise</title><link rel="stylesheet" href="/glass.css?v=61"></head>'
            '<body style="background:#07122B;color:#F4F1EA;font-family:Sora,system-ui,sans-serif;display:grid;place-items:center;min-height:100vh;margin:0;padding:0 20px;text-align:center">'
            '<main><h1 style="font-size:28px;margin:0 0 8px">Page not found</h1><p style="color:#AEB8D0;margin:0 0 20px">This page doesn’t exist or has moved.</p>'
            '<a href="/" style="display:inline-block;padding:14px 22px;border-radius:14px;background:#F2C14E;color:#1A1405;font-weight:800;text-decoration:none">Open WaveRise</a></main></body></html>')
    return HTMLResponse(body, status_code=404, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


def install(app, taken_paths):
    """Register the public pages, sitemap, robots.txt and the 404/redirect handler on the FastAPI app."""
    from fastapi.exception_handlers import http_exception_handler
    from starlette.exceptions import HTTPException as StarletteHTTPException

    def page_route(key):
        def handler(request: Request):
            return page_response(key, request)
        return handler

    app.add_api_route("/", page_route("home"), methods=["GET", "HEAD"], include_in_schema=False)
    for k, e in SEO.items():
        if not e.get("s"):
            continue
        p = "/" + e["s"]
        if p in taken_paths:
            continue
        app.add_api_route(p, page_route(k), methods=["GET", "HEAD"], include_in_schema=False)
        app.add_api_route(p + "/", (lambda s: (lambda: RedirectResponse("/" + s, status_code=301)))(e["s"]), methods=["GET", "HEAD"], include_in_schema=False)

    def lang_route(key, lang):
        def handler(request: Request):
            return page_response(key, request, lang)
        return handler

    for lang in LC.LANGS:
        for k in LC.LOC[lang]:
            p = path_of(k, lang)
            if k not in SEO or p in taken_paths:
                continue
            app.add_api_route(p, lang_route(k, lang), methods=["GET", "HEAD"], include_in_schema=False)
            app.add_api_route(p + "/", (lambda q: (lambda: RedirectResponse(q, status_code=301)))(p), methods=["GET", "HEAD"], include_in_schema=False)

    for lang, path in (("en", REEL_PATH), ("te", "/te" + REEL_PATH)):
        def reel_route(locale):
            def handler(request: Request):
                return render_reel_preview(request, locale)
            return handler
        app.add_api_route(path, reel_route(lang), methods=["GET", "HEAD"], include_in_schema=False)
        app.add_api_route(path + "/", (lambda url: (lambda: RedirectResponse(url, status_code=301)))(path),
                          methods=["GET", "HEAD"], include_in_schema=False)

    def local_creator_route(path):
        def handler(request: Request):
            return render_local_creator_tool(request, path)
        return handler

    for path in LOCAL_CREATOR_TOOLS:
        app.add_api_route(path, local_creator_route(path), methods=["GET", "HEAD"], include_in_schema=False)
        app.add_api_route(path + "/", (lambda url: (lambda: RedirectResponse(url, status_code=301)))(path),
                          methods=["GET", "HEAD"], include_in_schema=False)

    @app.api_route("/music-studio", methods=["GET", "HEAD"], include_in_schema=False)
    def music_studio():
        page = (ROOT / "templates" / "music-studio.html").read_text(encoding="utf-8")
        return HTMLResponse(page, headers={
            "Cache-Control": "public, max-age=300",
            "X-Robots-Tag": "noindex",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
                                       "media-src blob:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'",
        })

    @app.api_route("/motion-studio", methods=["GET", "HEAD"], include_in_schema=False)
    def motion_studio(request: Request):
        page = (ROOT / "templates" / "motion-studio.html").read_text(encoding="utf-8")
        base = site_base(request)
        url = base + "/motion-studio"
        title = "Motion Studio: Browser Video Editor | WaveRise"
        desc = "Animate text, photos and clips with layers and keyframes. Export your short video right in the browser."
        structured = json.dumps({"@context": "https://schema.org", "@type": "WebApplication",
                                 "name": "WaveRise Motion Studio", "description": desc, "url": url,
                                 "applicationCategory": "MultimediaApplication",
                                 "operatingSystem": "Web browser", "isAccessibleForFree": True}).replace("<", "\\u003c")
        tags = [f'<link rel="canonical" href="{esc(url)}">',
                f'<meta property="og:title" content="{esc(title)}">',
                f'<meta property="og:description" content="{esc(desc)}">',
                f'<meta property="og:image" content="{esc(base + "/og-image.jpg?v=12")}">',
                f'<meta property="og:url" content="{esc(url)}">',
                '<meta name="twitter:card" content="summary_large_image">',
                f'<script type="application/ld+json">{structured}</script>']
        page = page.replace("</head>", "\n".join(tags) + "\n</head>", 1)
        headers = {
            "Cache-Control": "public, max-age=300",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                       "media-src blob:; img-src blob:; base-uri 'none'; frame-ancestors 'none'",
        }
        if not settings().get("visibility", True):
            headers["X-Robots-Tag"] = "noindex, nofollow"
        return HTMLResponse(page, headers=headers)

    def guide_page(slug, request):
        try:
            r = render_guide(slug, request)
        except Exception as e:      # noqa: BLE001
            print("[waverise] guide render failed:", slug, e, flush=True)
            r = None
        if r is None:
            return not_found(request)
        body, noindex = r
        h = dict(CACHE)
        if noindex:
            h["X-Robots-Tag"] = "noindex, nofollow"
        return HTMLResponse(body, headers=h)

    @app.api_route("/guides", methods=["GET", "HEAD"], include_in_schema=False)
    def guides_index(request: Request):
        return guide_page(None, request)

    @app.api_route("/guides/{slug}", methods=["GET", "HEAD"], include_in_schema=False)
    def guides_article(slug: str, request: Request):
        return guide_page(slug, request)

    @app.get(f"/{INDEXNOW_KEY}.txt", include_in_schema=False)
    def indexnow_key():
        return Response(INDEXNOW_KEY, media_type="text/plain", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/.well-known/assetlinks.json", include_in_schema=False)
    def android_asset_links():
        # WaveRise's sideload APK. A Play release would add its Play signing fingerprint.
        return JSONResponse([{
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app",
                "package_name": "in.waverise.android",
                "sha256_cert_fingerprints": [
                    "EC:98:0C:35:BB:AB:6C:1B:86:7F:60:9C:19:E4:DF:FF:48:08:0B:A3:0C:25:C1:00:1F:5B:3F:A7:DB:05:7D:0B",
                ],
            },
        }], headers={"Cache-Control": "public, max-age=300"})

    @app.api_route("/ads.txt", methods=["GET", "HEAD"], include_in_schema=False)
    def ads_txt():
        c = adsense_verification_client()
        return Response(f"google.com, {c[3:]}, DIRECT, f08c47fec0942fa0\n", media_type="text/plain", headers=CACHE)

    app.add_middleware(NativeFrameHost)

    @app.get(NATIVE_FRAME_PATH, include_in_schema=False)
    def adsterra_native(request: Request, page: str = "", placement: str = ""):
        ads = MG.config()["ads"]
        if (ads["enabled"] and ads["provider"] == "adsterra" and page not in COMMUNITY_PAGES
                and page in ads["pages"] and placement in ads["placements"]):
            embed = native_embed(ads["native_code"])
            if embed:
                return native_frame(embed, isolated=is_native_frame_host(request.url.hostname))
        return Response(status_code=404, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})

    @app.get(DESKTOP_FRAME_PATH, include_in_schema=False)
    def adsterra_desktop(request: Request):
        if is_native_frame_host(request.url.hostname) and desktop_enabled(MG.config()["ads"]):
            return desktop_frame()
        return Response(status_code=404, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})

    @app.get("/sitemap.xml", include_in_schema=False)
    def sitemap(request: Request):
        return Response(sitemap_xml(site_base(request)), media_type="application/xml", headers=CACHE)

    @app.get("/sitemap-{n}.xml", include_in_schema=False)
    def sitemap_part(n: int, request: Request):
        body = sitemap_xml(site_base(request), n)
        return Response(body, media_type="application/xml", headers=CACHE) if body else not_found(request)

    @app.get("/assets/{name}", include_in_schema=False)
    def asset(name: str):
        body = ASSETS.get(name)
        if body is None:
            return Response("Not found", status_code=404, media_type="text/plain", headers={"Cache-Control": "no-store"})
        return Response(body, media_type="text/javascript; charset=utf-8",
                        headers={"Cache-Control": "public, max-age=31536000, s-maxage=31536000, immutable"})

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return RedirectResponse("/favicon-32.png?v=12", status_code=301)

    @app.get("/robots.txt", include_in_schema=False)
    def robots(request: Request):
        return Response(robots_txt(site_base(request)), media_type="text/plain", headers=CACHE)

    @app.exception_handler(StarletteHTTPException)
    async def http_errors(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404 and exc.detail == "Not Found" and not request.url.path.startswith(("/api/", "/_vercel")):
            return not_found(request)
        return await http_exception_handler(request, exc)
