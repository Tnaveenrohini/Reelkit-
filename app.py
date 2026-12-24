"""WaveRise backend: public Instagram and X (Twitter) posts, MP3, clips, ringtones, GIFs, smaller videos, stickers, Reels and captions. No login is used.
YouTube code stays in place but is switched off (SOON_SITES) until it works reliably from a cloud server. Threads is on (add it to SOON_SITES to switch it off)."""
import html as _html, json, math, os, re, shutil, subprocess, sys, tempfile, time, unicodedata, uuid
from dataclasses import dataclass
from statistics import median
from urllib.parse import quote
from urllib.parse import urlparse, parse_qs
from pathlib import Path

import httpx
import yt_dlp
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field, StrictBool
import wr_wavi
from wr_limits import PublicBodyLimits, check_rate_limits, client_key

IG_URL = re.compile(r"^https?://(www\.)?instagram\.com/(p|reel|reels|tv)/[A-Za-z0-9_-]+(?:/|[?#]|$)", re.I)
YT_ID = re.compile(r"^https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})", re.I)
TH_URL = re.compile(r"^https?://(?:www\.)?threads\.(?:net|com)/(?:(@[A-Za-z0-9._]{1,30})/post|t)/([A-Za-z0-9_-]{5,24})", re.I)
TH_SHARE = re.compile(r"^https?://(?:www\.)?threads\.(?:net|com)/share/([A-Za-z0-9_-]{4,40})", re.I)   # app "Copy link" short links
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
CDN = ("cdninstagram.com", "fbcdn.net")
SOON = {x.strip().lower() for x in os.getenv("SOON_SITES", "youtube").split(",") if x.strip()}  # sites shown as "coming soon"; set SOON_SITES to empty to switch them on
MAX_HD_SECONDS = 20 * 60  # longest video the free server will join into 720p/1080p
X_URL = re.compile(r"^https?://(www\.|mobile\.)?(x|twitter)\.com/(i/(web/)?|[A-Za-z0-9_]{1,15}/)status/\d+", re.I)
FB_URL = re.compile(r"^https?://(?:(?:www|m|web|mbasic|touch)\.)?facebook\.com/(?:watch/?\?|watch/live/?\?|reel/\d|share/(?:v|r|p)/|[^/?#]+/videos/|video\.php\?|story\.php\?|permalink\.php\?|[^/?#]+/posts/|groups/[^/]+/(?:posts|permalink)/)|^https?://fb\.watch/[\w-]+", re.I)
PLAN_SITES = ("youtube", "facebook")   # sites whose videos come as several qualities (ready-made or picture + sound joined on the fly)
BLOCKED = [x.strip().lower() for x in os.getenv("BLOCKED_LINKS", "").split(",") if x.strip()]  # link parts to refuse after a valid copyright notice
app = FastAPI(title="WaveRise")
PUBLIC = Path(__file__).parent / "public"
r_ = APIRouter()  # mounted at /api and at / so it works however Vercel passes the path


class Req(BaseModel):
    url: str


def site_of(url):
    return ("youtube" if YT_ID.match(url) else "threads" if TH_URL.match(url) else "x" if X_URL.match(url)
            else "facebook" if FB_URL.match(url) else "instagram")


_fb_resolved = {}


def _fb_clean(url):
    """Facebook links: keep the parts that name the video, follow share/fb.watch links to the real video address."""
    u = re.sub(r"^https?://(?:m|web|mbasic|touch)\.facebook\.com/", "https://www.facebook.com/", url, flags=re.I).replace("http://", "https://", 1)
    u = re.sub(r"^https://facebook\.com/", "https://www.facebook.com/", u, flags=re.I)
    m = re.search(r"facebook\.com/watch(?:/live)?/?\?(?:.*&)?v=(\d+)", u) or re.search(r"facebook\.com/video\.php\?(?:.*&)?v=(\d+)", u)
    if m:
        return f"https://www.facebook.com/watch/?v={m.group(1)}"
    if re.search(r"facebook\.com/(?:story|permalink)\.php\?", u):
        q = dict(x.split("=", 1) for x in u.split("?", 1)[1].split("#")[0].split("&") if "=" in x)
        return u.split("?")[0] + "?" + "&".join(f"{k}={q[k]}" for k in ("story_fbid", "id") if k in q)
    u = u.split("?")[0].split("#")[0]
    if re.match(r"^https://fb\.watch/|^https://www\.facebook\.com/share/", u, re.I):
        if u in _fb_resolved:
            return _fb_resolved[u]
        final = u
        try:
            r = httpx.get(u, headers={"User-Agent": UA, "Accept": "text/html", "Accept-Language": "en-US,en;q=0.9"}, timeout=12, follow_redirects=True)
            to = str(r.url)
            if "/login" in to:                       # Facebook sends logged-out visitors to log in, with the video in ?next=
                from urllib.parse import parse_qs, unquote
                nxt = (parse_qs(urlparse(to).query).get("next") or [""])[0]
                to = unquote(nxt) if nxt else ""
            if to and FB_URL.match(to) and not re.search(r"/share/|fb\.watch", to):
                final = _fb_clean(to)
            else:
                m = re.search(r'<link rel="canonical" href="([^"]+)"', r.text) or re.search(r'property="og:url" content="([^"]+)"', r.text)
                if m and FB_URL.match(_html.unescape(m.group(1))) and not re.search(r"/share/|fb\.watch", m.group(1)):
                    final = _fb_clean(_html.unescape(m.group(1)))
        except httpx.HTTPError as e:
            print("[waverise] facebook share link not followed:", e)
        if len(_fb_resolved) > 500:
            _fb_resolved.clear()
        _fb_resolved[u] = final
        return final
    return u


def clean(url):
    url = url.strip()
    # Mobile share text and copied links may omit https. Only normalise known
    # public URL shapes; never treat arbitrary text as a fetch destination.
    if re.match(r"^(?:(?:www|m|mobile|web|mbasic|touch)\.)?(?:instagram\.com|facebook\.com|fb\.watch|x\.com|twitter\.com|threads\.(?:net|com)|youtube\.com|youtu\.be)/", url, re.I):
        url = "https://" + url
    if any(c.isspace() for c in url) or len(url) > 4096:
        raise HTTPException(400, "Copy the link to one public post, then paste only that link.")
    if any(b in url.lower() for b in BLOCKED):
        raise HTTPException(451, "This link is not available for legal reasons.")
    for site, rx in (("youtube", YT_ID), ("threads", TH_URL)):
        if site in SOON and rx.match(url):
            raise HTTPException(503, f"{'YouTube' if site == 'youtube' else 'Threads'} downloads are coming soon to WaveRise.")
    m = YT_ID.match(url)
    if m:
        return "https://www.youtube.com/watch?v=" + m.group(1)   # one video only, playlist parts dropped
    if FB_URL.match(url):
        parsed = urlparse(url)
        path, params = parsed.path.rstrip("/"), parse_qs(parsed.query)
        if path in ("/watch", "/watch/live", "/video.php") and not re.fullmatch(r"\d+", (params.get("v") or [""])[0]):
            raise HTTPException(400, "Copy the Facebook video link with its video ID.")
        if path in ("/story.php", "/permalink.php") and not params.get("story_fbid"):
            raise HTTPException(400, "Copy the complete Facebook post link.")
        if re.search(r"/(?:share/[vrp]|videos|posts|permalink)$", path):
            raise HTTPException(400, "Copy the complete Facebook video or post link.")
        return _fb_clean(url)
    url = url.split("?")[0].split("#")[0]
    if TH_SHARE.match(url):
        url = _th_share(url)
    m = TH_URL.match(url)
    if m:
        return f"https://www.threads.com/{m.group(1)}/post/{m.group(2)}" if m.group(1) else f"https://www.threads.com/t/{m.group(2)}"
    if not (IG_URL.match(url) or X_URL.match(url)):
        raise HTTPException(400, "Paste a public Instagram, Facebook, X or Threads link.")
    return url


def explain(err, url):
    """Plain-language reason for visitors (no yt-dlp text)."""
    m = str(err).lower()
    site = {"youtube": "YouTube", "threads": "Threads", "x": "X", "facebook": "Facebook", "instagram": "Instagram"}[site_of(url)]
    if "only images" in m:
        return "YouTube only shared the thumbnail with this server, not the video. It does this when it limits cloud servers. Try again later."
    if "requested format is not available" in m:
        return "YouTube didn't offer a downloadable version of this video to this server. Try again later, or try another video."
    if "javascript runtime" in m or "n challenge" in m or "signature" in m and "solv" in m:
        return "YouTube changed how its videos are unlocked. The site owner needs to update yt-dlp and redeploy."
    if "po token" in m or ("http error 403" in m and site == "YouTube"):
        return "YouTube is blocking this server for now (it often does this to cloud servers). Try again later."
    if "not a bot" in m or "confirm you" in m and "bot" in m:
        return "YouTube is blocking this server for now (it often does this to cloud servers). Try again later."
    if "age" in m and ("confirm" in m or "restricted" in m) or "inappropriate for some users" in m:
        return "This video is age-restricted, which needs a YouTube login. WaveRise doesn't use logins."
    if "members-only" in m or "join this channel" in m:
        return "This is a members-only video, so it can't be downloaded."
    if "premiere" in m or "live event will begin" in m or "is live" in m:
        return "Live streams and premieres can't be downloaded until they have finished."
    if "no video could be found" in m or "no video" in m:
        return (f"This {site} post has no video or GIF WaveRise can use. "
                "Choose a public video or Reel you have permission to use.")
    if any(k in m for k in ("login", "log in", "authentication", "cookies", "empty media response", "accessible in your browser", "nsfw", "age-restricted", "sensitive")):
        if site == "Instagram":
            return ("Instagram did not provide playable media. Open the post in a private browser tab. "
                    "If it is public and you have permission, wait a few minutes and retry once. "
                    "Private, age-restricted or sensitive posts are not supported.")
        if site == "Facebook":
            return ("Facebook wants a login to show this video, which WaveRise doesn't use. That happens with private videos, videos shared only with friends, "
                    "private groups and age-restricted videos. Public Page videos and public Reels work. If it is public, try again in a few minutes.")
        return f"{site} is asking for a login for this link, which WaveRise doesn't use. Try a public post, or try again in a few minutes."
    if "429" in m or "too many" in m or "rate" in m:
        return f"{site} is limiting requests right now. Wait a few minutes and try again."
    if any(k in m for k in ("private", "protected", "not available", "unavailable", "404", "removed", "does not exist", "suspended", "deleted")):
        return "This post is private, deleted or no longer available."
    return "Could not read this post. Check that the copied link opens without login, contains supported media and is authorised for use. Try again once, or choose a file from your device."


YT_FORMAT = "18/b/bv*+ba/all"   # WaveRise picks the streams itself (see _yt_plans); this only has to never fail
YT_CLIENT_FALLBACKS = (None, ["tv_simply", "web_safari"], ["mweb", "android_vr"])


def _retryable(e):
    m = str(e).lower()
    return any(k in m for k in ("only images", "not a bot", "requested format", "player response", "403", "po token", "unable to extract", "signature", "n challenge", "javascript"))


# ---------- Instagram without login: the post page's own data, then the web app's public query ----------
IG_CODE = re.compile(r"instagram\.com/(?:p|reels?|tv)/([A-Za-z0-9_-]{5,})", re.I)
IG_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
IG_APP_ID = "936619743392459"
IG_DOC_ID = os.getenv("IG_DOC_ID", "27128499623469141")      # the logged-out web app's post query (updated July 2026); override without a code change
IG_MEDIA_HDR = {"User-Agent": IG_UA, "Referer": "https://www.instagram.com/"}
IG_NAV = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9",
          "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "none", "Sec-Fetch-User": "?1", "Upgrade-Insecure-Requests": "1"}


def _ig_walk(o, code, depth=0):
    """Find the media object for this shortcode anywhere in Instagram's JSON (new v1 shape or older GraphQL shape)."""
    if depth > 60:
        return None
    if isinstance(o, dict):
        c = o.get("code") or o.get("shortcode")
        if c == code and any(k in o for k in ("video_versions", "image_versions2", "carousel_media", "display_url", "video_url", "edge_sidecar_to_children")):
            return o
        for v in o.values():
            r = _ig_walk(v, code, depth + 1)
            if r is not None:
                return r
    elif isinstance(o, list):
        for v in o:
            r = _ig_walk(v, code, depth + 1)
            if r is not None:
                return r
    return None


def _ig_entry(m):
    if "video_versions" in m or "image_versions2" in m:          # v1 shape
        vids = m.get("video_versions") or []
        imgs = (m.get("image_versions2") or {}).get("candidates") or []
        img = max(imgs, key=lambda x: (x.get("width") or 0) * (x.get("height") or 0)) if imgs else {}
        e = {"thumbnail": img.get("url"), "width": img.get("width"), "height": img.get("height"), "http_headers": dict(IG_MEDIA_HDR)}
        if vids:
            v = max(vids, key=lambda x: (x.get("width") or 0) * (x.get("height") or 0))
            seen, fm = set(), []
            for x in sorted(vids, key=lambda x: (x.get("width") or 0) * (x.get("height") or 0)):
                k = (x.get("width"), x.get("height"))
                if x.get("url") and k not in seen:
                    seen.add(k); fm.append({"url": x["url"], "ext": "mp4", "width": x.get("width"), "height": x.get("height"), "protocol": "https", "http_headers": dict(IG_MEDIA_HDR)})
            e.update(url=v["url"], ext="mp4", width=v.get("width") or e["width"], height=v.get("height") or e["height"], duration=m.get("video_duration"), formats=fm)
        else:
            e["url"] = img.get("url")
        return e
    dims_ = m.get("dimensions") or {}
    e = {"thumbnail": m.get("display_url") or m.get("thumbnail_src"), "width": dims_.get("width"), "height": dims_.get("height"), "http_headers": dict(IG_MEDIA_HDR)}
    if m.get("is_video") and m.get("video_url"):
        e.update(url=m["video_url"], ext="mp4", duration=m.get("video_duration"),
                 formats=[{"url": m["video_url"], "ext": "mp4", "http_headers": dict(IG_MEDIA_HDR)}])
    else:
        e["url"] = e["thumbnail"]
    return e


def _ig_info(m):
    if m.get("carousel_media"):
        kids = m["carousel_media"]
    elif m.get("edge_sidecar_to_children"):
        kids = [x.get("node") or {} for x in m["edge_sidecar_to_children"].get("edges") or []]
    else:
        kids = [m]
    entries = [e for e in (_ig_entry(k) for k in kids) if e.get("url")]
    if not entries:
        return None
    cap = m.get("caption")
    cap = cap.get("text") if isinstance(cap, dict) else (cap if isinstance(cap, str) else "")
    if not cap:
        edges = (m.get("edge_media_to_caption") or {}).get("edges") or []
        cap = (edges[0].get("node") or {}).get("text", "") if edges else ""
    user = (m.get("user") or m.get("owner") or {}).get("username")
    ts = m.get("taken_at") or m.get("taken_at_timestamp")
    d = {"uploader": user, "channel": user, "description": cap or "", "title": None, "thumbnail": entries[0].get("thumbnail"),
         "like_count": m.get("like_count") or (m.get("edge_media_preview_like") or {}).get("count"), "comment_count": m.get("comment_count") or (m.get("edge_media_to_comment") or m.get("edge_media_preview_comment") or {}).get("count"),
         "view_count": m.get("play_count") or m.get("ig_play_count") or m.get("view_count") or m.get("video_play_count") or m.get("video_view_count"),
         "upload_date": time.strftime("%Y%m%d", time.gmtime(int(ts))) if ts else None, "entries": entries}
    if len(entries) == 1:
        d["duration"] = entries[0].get("duration")
    return d


def _ig_page_json(html):
    for s in re.finditer(r'<script type="application/json"[^>]*>(.*?)</script>', html or "", re.S):
        try:
            yield json.loads(s.group(1))
        except ValueError:
            continue


def _ig_embed(html, code):
    """Last resort: the public embed page. Video address and picture are written into its script data."""
    m = None
    for blob in re.findall(r'"gql_data"\s*:\s*(\{.*?\})\s*,\s*"', html or "", re.S) + re.findall(r'"contextJSON"\s*:\s*"((?:[^"\\]|\\.)*)"', html or ""):
        try:
            j = json.loads(blob) if blob.startswith("{") else json.loads(json.loads(f'"{blob}"'))
        except ValueError:
            continue
        m = _ig_walk(j, code)
        if m:
            return _ig_info(m)
    vu = re.search(r'"video_url"\s*:\s*"([^"]+)"', html or "")
    img = re.search(r'class="EmbeddedMediaImage"[^>]*src="([^"]+)"', html or "")
    user = re.search(r'class="UsernameText"[^>]*>([^<]+)<', html or "")
    if not (vu or img):
        return None
    un = lambda s: json.loads(f'"{s}"') if s else None
    pic = _html.unescape(img.group(1)) if img else None
    e = {"thumbnail": pic, "http_headers": dict(IG_MEDIA_HDR)}
    if vu:
        v = un(vu.group(1)); e.update(url=v, ext="mp4", formats=[{"url": v, "ext": "mp4", "http_headers": dict(IG_MEDIA_HDR)}])
    else:
        e["url"] = pic
    return {"uploader": user.group(1).strip() if user else None, "description": "", "title": None, "thumbnail": pic, "entries": [e]}


def _ig_direct(url, notes):
    m = IG_CODE.search(url)
    if not m:
        return None
    code = m.group(1)
    with httpx.Client(timeout=15, follow_redirects=True, headers={"User-Agent": IG_UA, "Accept-Language": "en-US,en;q=0.9"}) as c:
        html = ""
        try:                                                       # 1) the post page embeds the post's data for logged-out visitors
            r = c.get(f"https://www.instagram.com/p/{code}/", headers=IG_NAV)
            final = str(r.url)
            if "accounts/login" in final or "/challenge" in final:
                notes.append("post page sent to login")
            elif r.status_code == 404:
                notes.append("post page 404"); raise HTTPException(422, "This post is private, deleted or no longer available.")
            elif r.status_code == 200:
                html = r.text
                for j in _ig_page_json(html):
                    found = _ig_walk(j, code)
                    if found and (d := _ig_info(found)):
                        notes.append("post page ok"); return d
                notes.append("post page had no post data")
            else:
                notes.append(f"post page {r.status_code}")
        except httpx.HTTPError as e:
            notes.append(f"post page unreachable ({type(e).__name__})")
        try:                                                       # 2) the query the logged-out web app makes
            lsd = re.search(r'"LSD",\[\],\{[^{}]*"token":"([^"]+)"', html)
            if not lsd or not c.cookies.get("csrftoken"):
                home = c.get("https://www.instagram.com/", headers=IG_NAV)
                lsd = lsd or re.search(r'"LSD",\[\],\{[^{}]*"token":"([^"]+)"', home.text)
            tok = lsd.group(1) if lsd else ""
            data = {"variables": json.dumps({"shortcode": code, "__relay_internal__pv__PolarisAIGMMediaWebLabelEnabledrelayprovider": False}, separators=(",", ":")),
                    "doc_id": IG_DOC_ID, "server_timestamps": "true"}
            if tok:
                data["lsd"] = tok
            h = {"x-ig-app-id": IG_APP_ID, "x-csrftoken": c.cookies.get("csrftoken") or "", "Referer": f"https://www.instagram.com/p/{code}/", "Origin": "https://www.instagram.com",
                 "Accept": "*/*", "Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest",
                 "Sec-Fetch-Site": "same-origin", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty"}
            if tok:
                h["x-fb-lsd"] = tok
            r = c.post("https://www.instagram.com/api/graphql", data=data, headers=h)
            if r.status_code == 200:
                try:
                    j = r.json()
                except ValueError:
                    j = None
                found = _ig_walk(j, code) if j else None
                if found and (d := _ig_info(found)):
                    notes.append("web query ok"); return d
                notes.append("web query had no post data")
            else:
                notes.append(f"web query {r.status_code}")
        except httpx.HTTPError as e:
            notes.append(f"web query unreachable ({type(e).__name__})")
        try:                                                       # 3) the public embed page
            r = c.get(f"https://www.instagram.com/p/{code}/embed/captioned/", headers=IG_NAV)
            if r.status_code == 200 and (d := _ig_embed(r.text, code)):
                notes.append("embed ok"); return d
            notes.append(f"embed {r.status_code}, no media")
        except httpx.HTTPError as e:
            notes.append(f"embed unreachable ({type(e).__name__})")
    return None


_info_cache = {}
INFO_TTL = 600     # seconds: one Instagram read serves the info screen and the download that follows


def fetch_info(url):
    hit = _info_cache.get(url)
    if hit and time.time() - hit[0] < INFO_TTL:
        return json.loads(hit[1])
    d = _fetch_info(url)
    if len(_info_cache) > 300:
        _info_cache.clear()
    try:
        _info_cache[url] = (time.time(), json.dumps(d, default=str))
    except (TypeError, ValueError):
        pass
    return d


def _fetch_info(url):
    site = site_of(url)
    if site == "threads":
        return _threads(url)
    ig_notes = []
    if site == "instagram":
        d = _ig_direct(url, ig_notes)
        print(f"[waverise] instagram direct for {url}: {'; '.join(ig_notes)}")
        if d:
            return d
    o = {"quiet": True, "no_warnings": True, "cachedir": False, "ignore_no_formats_error": True, "noplaylist": True,
         "format": YT_FORMAT if site == "youtube" else "b/bv*+ba/all" if site == "facebook" else "best[ext=mp4]/best"}
    if site == "youtube" and js_runtime():
        o["js_runtimes"] = js_runtime()
    d, last = None, None
    for clients in (YT_CLIENT_FALLBACKS if site == "youtube" else (None,)):
        opts = dict(o)
        if clients:
            opts["extractor_args"] = {"youtube": {"player_client": clients}}
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                d = y.extract_info(url, download=False)
            if site == "youtube" and not _yt_plans(d)[0]:
                raise yt_dlp.utils.DownloadError("Only images are available (YouTube shared no video or audio streams)")
            break
        except Exception as e:
            last = e
            print(f"[waverise] could not read {url} (clients {clients or 'default'}): {e}")  # full detail stays in the server log
            d = None
            if not (site == "youtube" and _retryable(e)):
                break
    if d is None:
        raise HTTPException(422, explain(last, url))
    if site in PLAN_SITES and (d.get("is_live") or d.get("live_status") in ("is_live", "is_upcoming")):
        raise HTTPException(422, "Live streams and premieres can't be downloaded until they have finished.")
    if site == "facebook":
        d = _fb_fix(d)
        if not _yt_plans(d)[0]:
            raise HTTPException(422, "This Facebook post has no video WaveRise can save. It saves public Facebook videos and Reels.")
    return d


def _fb_fix(d):
    """Facebook posts: use the first video of a post, and give Facebook's ready-made 'sd'/'hd' files a height when it is missing."""
    if d.get("entries"):
        vids = [e for e in d["entries"] if e and e.get("formats")]
        if vids:
            e = dict(vids[0]); e.setdefault("uploader", d.get("uploader")); e.setdefault("description", d.get("description")); d = e
    for f in d.get("formats") or []:
        fid = str(f.get("format_id", "")).lower()
        if fid in ("hd", "sd") and f.get("vcodec") is None and f.get("acodec") is None:
            f["vcodec"], f["acodec"] = "avc1", "mp4a"      # Facebook's ready-made files carry picture and sound
        if not f.get("height") and _hv(f):
            f["height"] = 720 if "hd" in fid else 360 if "sd" in fid else None
    t = str(d.get("title") or "")
    if not t or t.lower().startswith(("facebook", "video")) or t.isdigit():
        d["title"] = (d.get("description") or "").split("\n")[0][:80] or d.get("uploader") or "Facebook video"
    return d


def _proto(f):
    return str(f.get("protocol") or "https")


def _hv(f):
    return f.get("vcodec") not in (None, "none")


def _ha(f):
    return f.get("acodec") not in (None, "none")


def _yt_plans(d):
    """height -> how to deliver it: ("one", file) | ("join", video, audio) | ("hls", playlist). Plus the best audio stream."""
    fm = [f for f in (d.get("formats") or []) if f.get("url") and f.get("ext") != "mhtml" and "storyboard" not in str(f.get("format_note", "")).lower()
          and (_hv(f) or _ha(f))]
    http = [f for f in fm if _proto(f).startswith("http")]
    plans = {}
    for f in sorted((f for f in http if _hv(f) and _ha(f)), key=lambda f: (f.get("ext") == "mp4", f.get("tbr") or 0)):
        h = f.get("height") or 0
        if 0 < h <= 1080:
            plans[h] = ("one", f)                      # ready-made file with picture and sound
    auds = [f for f in http if _ha(f) and not _hv(f)]
    m4a = [f for f in auds if f.get("ext") in ("m4a", "mp4") or str(f.get("acodec", "")).startswith("mp4a")]
    a = max(m4a or auds, key=lambda f: f.get("abr") or f.get("tbr") or 0) if auds else None
    if m4a:
        best = {}
        for f in http:
            h = f.get("height") or 0
            if _hv(f) and not _ha(f) and str(f.get("vcodec", "")).startswith("avc1") and 0 < h <= 1080:
                if h not in best or (f.get("tbr") or 0) > (best[h].get("tbr") or 0):
                    best[h] = f
        top = max(m4a, key=lambda f: f.get("abr") or f.get("tbr") or 0)
        for h, f in best.items():
            plans.setdefault(h, ("join", f, top))      # separate picture + sound, joined on the fly
    for f in sorted((f for f in fm if "m3u8" in _proto(f) and _hv(f) and f.get("acodec") != "none"),
                    key=lambda f: (str(f.get("vcodec", "")).startswith("avc1"), -(f.get("tbr") or 0)), reverse=True):
        h = f.get("height") or 0
        if 0 < h <= 1080:
            plans.setdefault(h, ("hls", f))            # streaming playlist with sound
    return plans, a


def _yt_choices(plans):
    nice = [h for h in sorted(plans) if h in (360, 480, 720, 1080)]
    return nice or sorted(plans)[-3:]


def _yt_default(plans):
    one = sorted(h for h, p in plans.items() if p[0] == "one")
    pick = [h for h in one if h >= 360] or one or [h for h in sorted(plans) if h >= 360] or sorted(plans)
    return pick[0]


def _hd(f, d):
    return f.get("http_headers") or d.get("http_headers") or {}


def _attr(tag, name):
    m = re.search(name + r'\s*=\s*"([^"]*)"', tag) or re.search(name + r"\s*=\s*'([^']*)'", tag)
    return _html.unescape(m.group(1)) if m else ""


def _cdn(u):
    p = urlparse(u)
    return p.scheme == "https" and (p.hostname or "").endswith(CDN)


TH_HEADERS = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9",
              "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "none", "Upgrade-Insecure-Requests": "1"}
TH_MEDIA_HD = {"User-Agent": UA, "Referer": "https://www.threads.com/"}


_th_shared = {}


def _th_share(u):
    """threads.com/share/… links (what the Threads app copies) lead to a post: follow them to its /@user/post/CODE address."""
    if u in _th_shared:
        return _th_shared[u]
    st, page, final = _th_get(u)
    post = TH_URL.match(final)
    if not post:   # no redirect: the page itself names the post (canonical link, og:url or a link in its data)
        for cand in re.findall(r'https?:\\?/\\?/(?:www\.)?threads\.(?:net|com)\\?/(?:@[A-Za-z0-9._]{1,30}\\?/post|t)\\?/[A-Za-z0-9_-]{5,24}', page or ""):
            post = TH_URL.match(cand.replace("\\/", "/"))
            if post:
                break
    if not post:
        print("[waverise] threads share link not resolved:", u, "| status", st, "| final", final)
        raise HTTPException(422, "Couldn’t open this Threads share link. In Threads, open the post, tap ⋯ (or the share icon) → Copy link, and paste that link.")
    out = f"https://www.threads.com/{post.group(1)}/post/{post.group(2)}" if post.group(1) else f"https://www.threads.com/t/{post.group(2)}"
    _th_shared[u] = out
    return out


def _th_get(u):
    try:
        r = httpx.get(u, headers=TH_HEADERS, timeout=20, follow_redirects=True)
        return r.status_code, r.text, str(r.url)
    except httpx.HTTPError as e:
        return 0, "", str(e)[:60]


def _th_find(o, code, out):
    """Walk Threads' embedded page data for the post whose shortcode matches."""
    if isinstance(o, dict):
        if o.get("code") == code and any(k in o for k in ("image_versions2", "video_versions", "carousel_media")):
            out.append(o)
        for v in o.values():
            _th_find(v, code, out)
    elif isinstance(o, list):
        for v in o:
            _th_find(v, code, out)


def _th_from_post(post):
    entries = []
    for n in post.get("carousel_media") or [post]:
        vv = [v for v in (n.get("video_versions") or []) if _cdn(v.get("url", ""))]
        cand = [c for c in ((n.get("image_versions2") or {}).get("candidates") or []) if _cdn(c.get("url", ""))]
        img = max(cand, key=lambda c: c.get("width") or 0)["url"] if cand else None
        if vv:
            v = max(vv, key=lambda v: (v.get("width") or 0, -(v.get("type") or 0)))["url"]
            entries.append({"url": v, "formats": [{"url": v, "ext": "mp4"}], "thumbnail": img, "http_headers": TH_MEDIA_HD,
                            "width": n.get("original_width"), "height": n.get("original_height")})
        elif img:
            entries.append({"url": img, "thumbnail": img, "http_headers": TH_MEDIA_HD, "width": n.get("original_width"), "height": n.get("original_height")})
    cap = ((post.get("caption") or {}).get("text") or "") if isinstance(post.get("caption"), dict) else ""
    return entries, cap, (post.get("user") or {}).get("username")


def _th_from_embed(page):
    entries, seen, posters = [], set(), set()
    for tag in re.finditer(r"<video\b[^>]*>.*?</video>|<img\b[^>]*>", page, re.S | re.I):
        t = tag.group(0)
        if t[:6].lower() == "<video":
            src = _attr(t.split(">", 1)[0], "src") or next((_attr(x, "src") for x in re.findall(r"<source\b[^>]*>", t, re.I) if _attr(x, "src")), "")
            poster = _attr(t.split(">", 1)[0], "poster")
            if _cdn(src) and src not in seen:
                seen.add(src); posters.add(poster)
                entries.append({"url": src, "formats": [{"url": src, "ext": "mp4"}], "thumbnail": poster if _cdn(poster) else None, "http_headers": TH_MEDIA_HD})
            continue
        src, alt, cls = _attr(t, "src"), _attr(t, "alt").lower(), _attr(t, "class").lower()
        w, h = _attr(t, "width"), _attr(t, "height")
        small = any(x.isdigit() and int(x) <= 160 for x in (w, h))
        if not _cdn(src) or src in seen or src in posters or small or "profile" in alt or "avatar" in cls or "profile" in cls:
            continue
        seen.add(src)
        entries.append({"url": src, "thumbnail": src, "http_headers": TH_MEDIA_HD})
    cap = ""
    mm = re.search(r'class="[^"]*BodyText[^"]*"[^>]*>(.*?)</(?:span|div)>', page, re.S)
    if mm:
        cap = _html.unescape(re.sub(r"<[^>]+>", " ", mm.group(1)))
    return entries, cap


def _threads(url):
    """Public Threads post -> videos and photos. Profile pictures are never collected.
    1) the post data Threads embeds in its page, 2) the embed page, 3) the public preview tags."""
    m = TH_URL.match(url)
    user, code = (m.group(1) or "").lstrip("@"), m.group(2)
    notes, entries, cap = [], [], ""
    st, page, final = _th_get(url)
    if st == 429:
        raise HTTPException(422, "Threads is limiting requests right now. Wait a few minutes and try again.")
    if st == 404:
        raise HTTPException(422, "This post is private, deleted or no longer available.")
    blocks = re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', page, re.S)
    found = []
    for b in blocks:
        if code in b:
            try:
                _th_find(json.loads(b), code, found)
            except ValueError:
                pass
    if found:
        best = max(found, key=lambda o: len(json.dumps(o)))
        entries, cap, user2 = _th_from_post(best)
        user = user or user2 or ""
    login = "/login" in final or "accounts/login" in final
    notes.append(f"post page {st or final}" + (" (sent to login)" if login else f", {len(blocks)} data blocks, post {'found' if found else 'not found'}"))
    if not entries:
        st2, emb, _ = _th_get(url.rstrip("/") + "/embed")
        entries, cap2 = _th_from_embed(emb if st2 == 200 else "")
        cap = cap or cap2
        notes.append(f"embed {st2 or 'unreachable'}, {len(entries)} media")
    if not entries or not cap:
        meta = {k.lower(): _html.unescape(v) for k, v in re.findall(r'<meta[^>]+property="(og:[a-z:_]+)"[^>]+content="([^"]*)"', page)}
        cap = cap or meta.get("og:description", "")
        if not entries:
            v = meta.get("og:video:secure_url") or meta.get("og:video")
            if v and _cdn(v):
                entries.append({"url": v, "formats": [{"url": v, "ext": "mp4"}], "thumbnail": meta.get("og:image"), "http_headers": TH_MEDIA_HD})
            elif meta.get("og:image") and _cdn(meta["og:image"]):
                entries.append({"url": meta["og:image"], "thumbnail": meta["og:image"], "http_headers": TH_MEDIA_HD})
            notes.append("preview tags " + ("used" if entries else "none"))
    if not entries:
        print("[waverise] threads failed:", url, "|", "; ".join(notes))
        raise HTTPException(422, "Couldn't find a video or photo in this Threads post. It may be private, deleted or text only. Details: " + "; ".join(notes))
    return {"uploader": user or None, "description": re.sub(r"\s+", " ", cap).strip(), "thumbnail": entries[0].get("thumbnail"), "entries": entries}


def _native(e):
    """Ready-made MP4 files of one video, by short side (720 for 720 × 1280). Only real files the site offers."""
    out = {}
    for f in e.get("formats") or []:
        w, h = f.get("width") or 0, f.get("height") or 0
        if not (f.get("url") and w and h) or "m3u8" in _proto(f) or "dash" in _proto(f) or f.get("ext") not in ("mp4", None):
            continue
        if f.get("vcodec") == "none" or f.get("acodec") == "none":      # sound-only or picture-only parts are not whole videos
            continue
        k = min(w, h)
        if k not in out or (f.get("tbr") or 0) > (out[k].get("tbr") or 0):
            out[k] = f
    return out


def items_of(d):
    return list(d.get("entries") or [d])


def is_video(e):
    return bool(e.get("formats"))


def media(url, index=0, audio=False, info=False):
    d = fetch_info(url)
    r = _media(d, url, index, audio)
    return (*r, d) if info else r


def _media(d, url, index=0, audio=False):
    if site_of(url) in PLAN_SITES:
        plans, a = _yt_plans(d)
        if audio and a:
            return a["url"], _hd(a, d), True
        p = plans[_yt_default(plans)]
        return p[1]["url"], _hd(p[1], d), True     # "one"/"hls" include sound; for "join" the picture stream is used
    its = items_of(d)
    e = its[min(max(index, 0), len(its) - 1)]
    vid = is_video(e)
    src = e.get("url") or (e["formats"][-1]["url"] if vid else e.get("thumbnail"))
    if not src:
        raise HTTPException(404, "No downloadable file found for this item.")
    return src, e.get("http_headers") or {}, vid


def _words(t):
    """Split into words, keeping letters, digits and combining marks (Hindi/Tamil/Telugu vowel signs) together."""
    out, cur = [], ""
    for ch in unicodedata.normalize("NFC", str(t or "")):
        if unicodedata.category(ch)[0] in "LMN":
            cur += ch
        elif cur:
            out.append(cur); cur = ""
    return out + ([cur] if cur else [])


def nice_name(d, ext, tag="", index=None):
    """Readable file name from the account and the first words of the caption, e.g. nasa-sunrise-over-the-ocean.mp4"""
    who = (d.get("uploader") or d.get("channel") or "").strip().lstrip("@")
    text = d.get("title") if d.get("title") and not str(d.get("title")).lower().startswith(("video by", "post by")) else d.get("description") or ""
    text = re.sub(r"https?://\S+|[#@][\w.]+", " ", str(text))
    words = _words(text)[:5]
    base = "-".join(x for x in _words(who) + words if x)
    slug = base.lower()[:60].rstrip("-") or "waverise"
    for extra in ([f"{index + 1}"] if index else []) + ([tag] if tag else []):
        slug += "-" + extra
    return f"{slug}.{ext}"


def disposition(name, inline=False):
    stem, _, ext = name.rpartition(".")
    asc = re.sub(r"[^A-Za-z0-9._-]+", "-", unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode()).strip("-.") or "waverise"
    return f'{"inline" if inline else "attachment"}; filename="{asc}.{ext}"; filename*=UTF-8\'\'{quote(name)}'


CLEAN = ["-map_metadata", "-1", "-map_chapters", "-1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact"]
LOUD = "loudnorm=I=-14:TP=-1.5:LRA=11"


def jpeg_clean(b):
    """Remove hidden details (EXIF location/device/dates, XMP, comments) from a JPEG without re-compressing it."""
    if b[:2] != b"\xff\xd8":
        return b
    out, i = bytearray(b[:2]), 2
    while i + 4 <= len(b) and b[i] == 0xFF:
        m = b[i + 1]
        if m == 0xDA:                                   # image data starts: copy the rest as is
            out += b[i:]
            return bytes(out)
        ln = int.from_bytes(b[i + 2:i + 4], "big")
        if not (0xE1 <= m <= 0xEF or m == 0xFE):        # keep everything except APP1-APP15 and comments
            out += b[i:i + 2 + ln]
        i += 2 + ln
    return b


def stream(src, headers=None, filename=None, range_=None, cache_key=None):
    hd = dict(headers or {})
    if range_:
        hd["Range"] = range_
    c = httpx.Client(timeout=60, follow_redirects=True)
    try:
        r = c.send(c.build_request("GET", src, headers=hd), stream=True)
    except httpx.HTTPError as exc:
        c.close()
        if cache_key:
            _info_cache.pop(cache_key, None)
        raise HTTPException(504 if isinstance(exc, httpx.TimeoutException) else 502,
                            "The media server could not be reached. Retry to refresh the download link.")
    if r.status_code not in (200, 206) or r.headers.get("content-type", "").split(";")[0] in ("text/html", "application/json"):
        status = r.status_code
        r.close(); c.close()
        if cache_key:
            _info_cache.pop(cache_key, None)
        if status == 429:
            raise HTTPException(429, "The media server is limiting requests. Wait a few minutes and retry.")
        if status == 404:
            raise HTTPException(404, "The media file could not be found. Retry to refresh the download link.")
        raise HTTPException(502, "The media link expired or the platform refused access. Retry to refresh the download link.")

    def gen():
        try:
            yield from r.iter_bytes(65536)
        finally:
            r.close(); c.close()
    h = {"Content-Disposition": disposition(filename)} if filename else {}
    h["Accept-Ranges"] = "bytes"
    if r.status_code == 206 and r.headers.get("content-range"):
        h["Content-Range"] = r.headers["content-range"]
    if r.headers.get("content-length") and not r.headers.get("content-encoding"):
        h["Content-Length"] = r.headers["content-length"]
    return StreamingResponse(gen(), status_code=206 if r.status_code == 206 else 200,
                             media_type=r.headers.get("content-type", "application/octet-stream"), headers=h)


_JS = None


def js_runtime():
    """yt-dlp needs a JavaScript engine to unlock YouTube. Use the Deno that ships in requirements.txt."""
    global _JS
    if _JS is not None:
        return _JS
    _JS = {}
    os.environ.setdefault("DENO_DIR", "/tmp/deno-cache")
    os.environ.setdefault("DENO_NO_UPDATE_CHECK", "1")
    try:
        try:
            import deno
            src = deno.find_deno_bin()
        except Exception:
            src = shutil.which("deno")
        if src:
            if not os.access(src, os.X_OK):      # some hosts drop the "run" permission: use a copy in /tmp
                dst = "/tmp/deno"
                if not os.path.exists(dst):
                    shutil.copy(src, dst)
                    os.chmod(dst, 0o755)
                src = dst
            _JS = {"deno": {"path": src}}
        elif shutil.which("node"):
            _JS = {"node": {"path": shutil.which("node")}}
    except Exception as e:
        print("[waverise] no JavaScript engine for YouTube:", e)
    return _JS


def ffmpeg_path():
    """imageio-ffmpeg ships a static ffmpeg binary; copy it to /tmp so it is executable on Vercel."""
    if shutil.which("ffmpeg"):
        return shutil.which("ffmpeg")
    import imageio_ffmpeg
    dst = "/tmp/ffmpeg"
    if not os.access(dst, os.X_OK):
        fd, pending = tempfile.mkstemp(prefix="ffmpeg-", dir="/tmp")
        os.close(fd)
        try:
            shutil.copyfile(imageio_ffmpeg.get_ffmpeg_exe(), pending)
            os.chmod(pending, 0o755)
            os.replace(pending, dst)
        finally:
            Path(pending).unlink(missing_ok=True)
    return dst


# ---------- downloader + caption ----------
@r_.post("/info")
def info(b: Req, request: Request):
    requested = request.headers.get("x-waverise-tool", "")
    if requested in MG.TOOLS: MG.ensure_tool(requested)
    url = clean(b.url)
    d = fetch_info(url)
    its = items_of(d)
    caption = d.get("description") or (its[0].get("description") if its else "") or ""
    g = lambda k: d.get(k) if d.get(k) is not None else (its[0].get(k) if its else None)
    site = site_of(url)
    q = []
    if site in PLAN_SITES:
        q = _yt_choices(_yt_plans(d)[0])
    return {
        "site": site, "title": d.get("title") if site in PLAN_SITES else None, "qualities": q,
        "uploader": d.get("uploader") or d.get("channel"), "handle": g("uploader_id") if site == "x" else None,
        "thumb": d.get("thumbnail") or (its[0].get("thumbnail") if its else None),
        "caption": caption,
        "duration": d.get("duration") or (its[0].get("duration") if its else None),
        "hashtags": list(dict.fromkeys(re.findall(r"#\w+", caption))),
        "mentions": list(dict.fromkeys(re.findall(r"@[\w.]+", caption))),
        "date": g("upload_date"), "views": g("view_count"), "likes": g("like_count"), "comments": g("comment_count"), "reposts": g("repost_count"),
        "music": " - ".join(x for x in (g("track"), g("artist")) if x) or None,
        "items": [{"type": "video" if is_video(e) else "photo", "width": e.get("width"), "height": e.get("height"),
                   "duration": e.get("duration"), "size": e.get("filesize") or e.get("filesize_approx"),
                   "qs": sorted(_native(e)) if site not in PLAN_SITES and is_video(e) else []} for e in its],
    }


@r_.get("/mp3")
def mp3(url: str, index: int = 0, loud: int = 0):
    src, hdrs, vid, d = media(clean(url), index, audio=True, info=True)
    if not vid:
        raise HTTPException(400, "This item is a photo, so there is no audio to extract.")
    cmd = [ffmpeg_path(), "-hide_banner", "-loglevel", "error"]
    if hdrs:
        cmd += ["-headers", "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())]
    cmd += ["-i", src, "-vn", "-map", "0:a:0"] + (["-af", LOUD] if loud else []) + CLEAN + ["-c:a", "libmp3lame", "-b:a", "192k", "-id3v2_version", "0", "-f", "mp3", "pipe:1"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    first = p.stdout.read(65536)
    if not first:
        err = p.stderr.read().decode(errors="ignore")[-200:]
        p.wait()
        raise HTTPException(422, "Couldn't extract audio. This video may have no sound. " + err)

    def gen():
        try:
            yield first
            while True:
                chunk = p.stdout.read(65536)
                if not chunk:
                    break
                yield chunk
        finally:
            p.kill(); p.wait()
    return StreamingResponse(gen(), media_type="audio/mpeg",
                             headers={"Content-Disposition": disposition(nice_name(d, "mp3", "", index))})


def _clip_window(data, index, start, length, minimum):
    """Use known item duration rather than inventing a length; reject bad seeks."""
    if not math.isfinite(start) or not math.isfinite(length) or start < 0 or length <= 0:
        raise HTTPException(400, "Choose a valid start time and a positive length.")
    start, length = min(start, 21600.0), max(minimum, min(length, 30.0))
    its = items_of(data)
    item = its[min(max(index, 0), len(its) - 1)] if its else {}
    duration = item.get("duration")
    if duration is None and len(its) == 1:
        duration = data.get("duration")
    try:
        duration = float(duration)
    except (TypeError, ValueError):
        duration = 0
    if math.isfinite(duration) and duration > 0:
        if start >= duration:
            raise HTTPException(400, "Start time is outside this video. Choose an earlier start.")
        length = min(length, duration - start)
        if length < 0.05:
            raise HTTPException(400, "Not enough media remains. Choose an earlier start.")
    return start, length


def _clip_failure(stderr, audio):
    reason = stderr.decode(errors="replace").lower()
    if audio and ("matches no streams" in reason or "does not contain any stream" in reason):
        return "This video has no available audio track. Choose another video or use your own audio file."
    if any(x in reason for x in ("http error 401", "http error 403", "http error 429", "server returned 403", "server returned 429")):
        return "The source did not provide access to this media. Check it is public and authorised; wait and try again once."
    return ("Could not make the ringtone. Try an earlier start or a video with sound." if audio
            else "Could not cut the clip. Choose an earlier start or another video.")


@r_.get("/ringtone")
def ringtone(url: str, index: int = 0, start: float = 0, length: float = 30, fade: int = 1,
             fmt: str = "mp3", dl: int = 0):
    src, hdrs, vid, d = media(clean(url), index, audio=True, info=True)
    if not vid:
        raise HTTPException(400, "This item is a photo, so there is no audio to use.")
    start, length = _clip_window(d, index, start, length, 3.0)
    m4r = fmt == "m4r"
    ext = "m4r" if m4r else "mp3"
    out = f"/tmp/rt-{uuid.uuid4().hex}.{ext}"
    af = "afade=t=in:st=0:d=0.3" + (f",afade=t=out:st={max(length - 2, 0):.2f}:d=2" if fade else "")
    enc = (["-c:a", "aac", "-b:a", "192k", "-f", "ipod"] if m4r else ["-c:a", "libmp3lame", "-b:a", "192k", "-f", "mp3"])
    head = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y"]
    if hdrs:
        head += ["-headers", "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())]
    ss = ["-ss", f"{start:.2f}"]
    tail = ["-t", f"{length:.2f}", "-vn", "-map", "0:a:0", "-af", af] + enc + CLEAN + [out]
    try:
        # fast path: seek before opening; if the server can't seek, retry by reading from the start
        r = subprocess.run(head + ss + ["-i", src] + tail, capture_output=True, timeout=100)
        if r.returncode and start > 0 and not any(x in r.stderr.lower() for x in (b"matches no streams", b"403", b"401", b"429")):
            r = subprocess.run(head + ["-i", src] + ss + tail, capture_output=True, timeout=100)
    except subprocess.TimeoutExpired:
        Path(out).unlink(missing_ok=True)
        raise HTTPException(504, "Making the ringtone took too long. Try a shorter clip.")
    if r.returncode or not os.path.exists(out) or os.path.getsize(out) < 1024:
        if os.path.exists(out):
            os.remove(out)
        raise HTTPException(422, _clip_failure(r.stderr, True))
    return FileResponse(out, media_type="audio/mp4" if m4r else "audio/mpeg", filename=nice_name(d, ext, "ringtone"),
                        content_disposition_type="attachment" if dl else "inline",
                        background=BackgroundTask(os.remove, out))


@r_.get("/clip")
def clip(url: str, index: int = 0, start: float = 0, length: float = 15, dl: int = 0):
    src, hdrs, vid, d = media(clean(url), index, info=True)
    if not vid:
        raise HTTPException(400, "This item is a photo, so there is nothing to trim.")
    start, length = _clip_window(d, index, start, length, 2.0)
    out = f"/tmp/clip-{uuid.uuid4().hex}.mp4"
    head = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y"]
    if hdrs:
        head += ["-headers", "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())]
    ss = ["-ss", f"{start:.2f}"]
    tail = ["-t", f"{length:.2f}", "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"] + CLEAN + [out]
    try:
        r = subprocess.run(head + ss + ["-i", src] + tail, capture_output=True, timeout=130)
        if r.returncode and start > 0 and not any(x in r.stderr.lower() for x in (b"403", b"401", b"429")):
            r = subprocess.run(head + ["-i", src] + ss + tail, capture_output=True, timeout=130)
    except subprocess.TimeoutExpired:
        Path(out).unlink(missing_ok=True)
        raise HTTPException(504, "Cutting the clip took too long. Try a shorter clip.")
    if r.returncode or not os.path.exists(out) or os.path.getsize(out) < 1024:
        if os.path.exists(out):
            os.remove(out)
        raise HTTPException(422, _clip_failure(r.stderr, False))
    return FileResponse(out, media_type="video/mp4", filename=nice_name(d, "mp4", "clip"),
                        content_disposition_type="attachment" if dl else "inline",
                        background=BackgroundTask(os.remove, out))


@r_.get("/crop")
def crop(url: str, index: int = 0, x: float = 0, y: float = 0, w: float = 1, h: float = 1, start: float = 0, length: float = 60,
         dl: int = 0):
    """Crop a public video to the chosen box (fractions of the picture: x, y, w, h) and length, for Status, posts or DP."""
    src, hdrs, vid, d = media(clean(url), index, info=True)
    if not vid:
        raise HTTPException(400, "This item is a photo, so there is no video to crop.")
    w, h = max(0.05, min(w, 1.0)), max(0.05, min(h, 1.0))
    x, y = max(0.0, min(x, 1.0 - w)), max(0.0, min(y, 1.0 - h))
    start, length = max(0.0, min(start, 21600.0)), max(1.0, min(length, 60.0))
    vf = (f"crop=trunc(iw*{w:.4f}/2)*2:trunc(ih*{h:.4f}/2)*2:trunc(iw*{x:.4f}):trunc(ih*{y:.4f}),"
          "scale='if(gt(iw,ih),min(1920,iw),-2)':'if(gt(iw,ih),-2,min(1920,ih))',setsar=1")
    out = f"/tmp/crop-{uuid.uuid4().hex}.mp4"
    r = _ff(src, hdrs, start, ["-t", f"{length:.2f}", "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
                                "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"], out, timeout=150)
    return _send(r, out, "video/mp4", nice_name(d, "mp4", "cropped"), dl, "cropped video")


def _ff(src, hdrs, ss, args, out, timeout=140):
    if "-map_metadata" not in args:
        args = list(args) + CLEAN          # every file WaveRise makes is cleaned of hidden details
    head = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y"]
    if hdrs:
        head += ["-headers", "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())]
    sk = ["-ss", f"{ss:.2f}"] if ss else []
    try:
        r = subprocess.run(head + sk + ["-i", src] + args + [out], capture_output=True, timeout=timeout)
        if r.returncode and ss:  # server can't seek: read from the start instead
            r = subprocess.run(head + ["-i", src] + sk + args + [out], capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.path.exists(out):
            os.remove(out)
        raise HTTPException(504, "This took too long for the free server. Try a shorter clip.")
    return r


def _send(r, out, mime, name, dl, what):
    if r.returncode or not os.path.exists(out) or os.path.getsize(out) < 500:
        if os.path.exists(out):
            os.remove(out)
        raise HTTPException(422, f"Couldn't make the {what}. " + r.stderr.decode(errors="ignore")[-150:])
    return FileResponse(out, media_type=mime, filename=name, content_disposition_type="attachment" if dl else "inline",
                        background=BackgroundTask(os.remove, out))


@r_.get("/gif")
def gif(url: str, index: int = 0, start: float = 0, length: float = 4, width: int = 480, fmt: str = "gif", dl: int = 0):
    src, hdrs, vid, d = media(clean(url), index, info=True)
    if not vid:
        raise HTTPException(400, "This item is a photo, so there is nothing to animate.")
    start, length = max(0.0, min(start, 21600.0)), max(1.0, min(length, 6.0))
    width = width if width in (240, 320, 480) else 320
    webp = fmt == "webp"
    out = f"/tmp/g-{uuid.uuid4().hex}.{'webp' if webp else 'gif'}"
    if webp:
        args = ["-t", f"{length:.2f}", "-an", "-vf", f"fps=15,scale={width}:-2:flags=lanczos", "-c:v", "libwebp", "-loop", "0", "-q:v", "65"]
    else:
        args = ["-t", f"{length:.2f}", "-an", "-loop", "0", "-vf",
                f"fps=12,scale={width}:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"]
    r = _ff(src, hdrs, start, args, out)
    return _send(r, out, "image/webp" if webp else "image/gif", nice_name(d, "webp" if webp else "gif"), dl, "animation")


@r_.get("/shrink")
def shrink(url: str, index: int = 0, target: float = 16, dur: float = 30, dl: int = 0):
    src, hdrs, vid, d = media(clean(url), index, info=True)
    if not vid:
        raise HTTPException(400, "This item is a photo, so there is nothing to shrink.")
    if dur > 180:
        raise HTTPException(413, "This video is longer than 3 minutes. The free server can only shrink shorter videos.")
    target, dur = max(2.0, min(target, 64.0)), max(1.0, dur)
    out = f"/tmp/s-{uuid.uuid4().hex}.mp4"
    v = int(target * 8192 * 0.92 / dur) - 96  # video kbit/s that fits the size limit
    for _ in range(2):
        v = max(v, 150)
        args = ["-vf", "scale='min(720,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{v}k", "-maxrate", f"{int(v * 1.15)}k",
                "-bufsize", f"{v * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart"]
        r = _ff(src, hdrs, 0, args, out, 150)
        if r.returncode or not os.path.exists(out) or os.path.getsize(out) <= target * 1048576 * 1.03:
            break
        v = int(v * 0.8)  # still too big: try once more at a lower bitrate
    return _send(r, out, "video/mp4", nice_name(d, "mp4", "small"), dl, "smaller video")


CONVERT_MAX, ENHANCE_MAX = 180, 60   # seconds of video the free server converts / enhances


LOOKS = ("auto", "lowlight", "sharp")
ENHANCE_DURATION_ERROR = "Enhance works for videos up to 1 minute. Use the normal download for longer videos."
HDR_TO_SDR = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
              "tonemap=mobius:desat=0.4,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")


@dataclass(frozen=True)
class EnhanceSource:
    width: float
    height: float
    fps: float
    bitrate: int
    duration: float
    audio: bool
    hdr: bool


def _time_left(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise subprocess.TimeoutExpired("video enhancement", 0)
    return remaining


def _probe(src, timeout=15):
    """Read display dimensions, including a pixel aspect ratio or a rotation matrix."""
    cmd = [ffmpeg_path(), "-hide_banner", "-i", str(src)]
    log = subprocess.run(cmd, capture_output=True, timeout=timeout).stderr.decode(errors="replace")
    video = next((line for line in log.splitlines() if "Video:" in line and "attached pic" not in line), "")
    dims = re.search(r"\b(\d{2,5})x(\d{2,5})(?=[\s,\[])", video)
    if not dims:
        raise HTTPException(422, "Couldn't read the video dimensions. Try a different video.")
    w, h = map(float, dims.groups())
    sar = re.search(r"\bSAR (\d+):(\d+)", video)
    if sar and int(sar[1]) > 0 and int(sar[2]) > 0:
        w *= int(sar[1]) / int(sar[2])
    rotation = re.search(r"(?:display\s*matrix:\s*rotation of|\brotate\s*:)\s*([+-]?\d+(?:\.\d+)?)", log, re.I)
    if rotation and round(abs(float(rotation[1]))) % 180 == 90:
        w, h = h, w
    fps = re.search(r"([\d.]+) fps", video) or re.search(r"([\d.]+) tbr", video)
    bps = re.search(r"(\d+) kb/s", video)
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    seconds = int(duration[1]) * 3600 + int(duration[2]) * 60 + float(duration[3]) if duration else 0.0
    return EnhanceSource(w, h, (float(fps[1]) or 30.0) if fps else 30.0, int(bps[1]) * 1000 if bps else 0,
                         seconds, "Audio:" in log, any(transfer in video for transfer in ("smpte2084", "arib-std-b67")))


def _enh_stats(src, info, timeout):
    """Sample the opening seconds for the same colour adjustment in preview and export."""
    sample = min(info.duration or 8.0, 8.0)
    filters = [f"fps={6 / max(sample, 0.25):.3f}", "scale=320:-2"]
    if info.hdr:
        filters.append(HDR_TO_SDR)
    filters += ["format=yuv420p", "signalstats", "metadata=print:file=-"]
    cmd = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-threads", "2", "-filter_threads", "2",
           "-t", f"{sample:.3f}", "-i", str(src), "-map", "0:V:0", "-an", "-vf", ",".join(filters), "-f", "null", "-"]
    try:
        run = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {}
    report = run.stdout.decode(errors="replace") if run.returncode == 0 else ""
    values = {}
    for field in ("YAVG", "YLOW", "YHIGH", "SATAVG"):
        matches = re.findall(rf"lavfi\.signalstats\.{field}=([\d.]+)", report)
        if matches:
            values[field] = median(float(v) for v in matches)
    return values


def _enh_size(info, target):
    short, long = sorted((info.width, info.height))
    scale = min(target / short, round(target * 8 / 9) * 2 / long)
    return tuple(max(2, round(side * scale / 2) * 2) for side in (info.width, info.height))


def _enh_plan(st, info, target, look, lite=False):
    look = look if look in LOOKS else "auto"
    bpp = info.bitrate / max(1.0, info.width * info.height * info.fps) if info.bitrate else 0.08
    yavg, ymin, ymax, sat = st.get("YAVG", 110), st.get("YLOW", 16), st.get("YHIGH", 235), st.get("SATAVG", 45)
    vf, steps = [], []
    if lite and info.fps > 30.1:
        vf.append("fps=30")
        steps.append("Exported at 30 fps")
    if info.hdr:
        vf.append(HDR_TO_SDR)
        steps.append("Converted HDR for standard displays")
    else:
        vf.append("format=yuv420p")
    if bpp < 0.045 and not lite:
        vf.append("deblock=filter=weak:block=8")
        steps.append("Removed blocky compression")
    if bpp < 0.13 or yavg < 85 or look == "lowlight":
        noise = 2.6 if bpp < 0.045 else 1.55
        noise += 0.65 if yavg < 85 or look == "lowlight" else 0
        noise *= 0.75 if look == "sharp" or lite else 1
        vf.append(f"hqdn3d={noise:.2f}:{noise * 0.7:.2f}:{noise * 1.6:.2f}:{noise:.2f}")
        steps.append("Cleaned noise and grain")
    if bpp < 0.035 and not lite:
        vf.append("deband=1thr=0.012:2thr=0.012:3thr=0.012:range=12:blur=1")
        steps.append("Smoothed colour banding")
    gamma, bright, contrast, saturation = 1.0, 0.0, 1.0, 1.0
    if yavg < 85 or look == "lowlight":
        gamma = min(1.35, max(1.12 if look == "lowlight" else 1.0, 1 + (91 - yavg) / 180))
        bright = 0.006 if yavg < 55 else 0.0
        steps.append("Brightened dark parts")
    elif yavg > 185 and ymax > 224:
        gamma = 0.94
        steps.append("Calmed over-bright parts")
    span = ymax - ymin
    if 25 < span < 155 and ymin > 18 and ymax < 224:
        contrast = min(1.11, 1 + (165 - span) / 700)
        steps.append("More contrast")
    if 8 < sat < 38:
        saturation = 1.08
        steps.append("Richer, natural colours")
    if (gamma, bright, contrast, saturation) != (1.0, 0.0, 1.0, 1.0):
        vf.append(f"eq=gamma={gamma:.3f}:brightness={bright:.3f}:contrast={contrast:.3f}:saturation={saturation:.3f}")
    w, h = _enh_size(info, target)
    scaler = "bicubic" if lite else "lanczos+accurate_rnd"
    vf.extend((f"scale={w}:{h}:flags={scaler}", "setsar=1"))
    if w > info.width + 1 or h > info.height + 1:
        if min(w, h) == target:
            steps.append(f"Upscaled to {target}p")
        else:
            steps.append("Upscaled while preserving the frame shape")
    detail = {"auto": 0.33, "lowlight": 0.26, "sharp": 0.62}[look]
    if lite:
        vf.append(f"unsharp=5:5:{detail:.2f}")
    else:
        vf.append(f"cas=strength={detail:.2f}")
    steps.append("Smart sharpen for clear detail")
    return ",".join(vf), steps, (w, h)


def _fetch_local(inputs, d, out, limit, timeout, audio=True):
    """Remux a bounded source sample to MP4, preserving the display matrix."""
    cmd = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y"]
    for f in inputs:
        url = f["url"]
        if url.startswith(("http://", "https://")):
            cmd += ["-rw_timeout", "12000000"]
            hd = _hd(f, d)
            if hd:
                cmd += ["-headers", "".join(f"{k}: {x}\r\n" for k, x in hd.items())]
        cmd += ["-i", url]
    cmd += ["-map", "0:V:0"]
    if audio:
        cmd += ["-map", "1:a:0"] if len(inputs) == 2 else ["-map", "0:a:0?"]
    cmd += ["-t", f"{limit:.3f}", "-c", "copy", str(out)]
    return subprocess.run(cmd, capture_output=True, timeout=timeout)


def _conv_inputs(u, d, index):
    if site_of(u) in PLAN_SITES:
        plans, _ = _yt_plans(d)
        if not plans:
            raise HTTPException(422, "This post has no video to convert.")
        p = plans[max(plans)]
        return list(p[1:]), d.get("duration") or 0
    its = items_of(d); e = its[min(max(index, 0), len(its) - 1)]
    if not is_video(e):
        raise HTTPException(400, "This item is a photo, so there is no video to convert.")
    nat = _native(e)
    f = nat[max(nat)] if nat else {"url": e.get("url") or e["formats"][-1]["url"]}
    return [dict(f, http_headers=f.get("http_headers") or e.get("http_headers") or {})], e.get("duration") or d.get("duration") or 0


def _encode_options(target, lite, hdr):
    rate = {360: "2M", 480: "3M", 720: "5M", 1080: "8M"}[target]
    result = ["-c:v", "libx264", "-threads", "2", "-preset", "superfast" if lite else "veryfast",
              "-crf", "21" if lite else "19", "-maxrate", rate, "-bufsize", f"{2 * int(rate[:-1])}M",
              "-profile:v", "high", "-pix_fmt", "yuv420p"]
    if hdr:
        result += ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    return result


def enhance_file(src, out, target, look, deadline, duration_hint=0.0):
    """Adapt the filters and encoding speed to the time available at the requested size."""
    out = Path(out)
    info = _probe(src, timeout=min(12, _time_left(deadline)))
    duration = info.duration or float(duration_hint or ENHANCE_MAX)
    if duration > ENHANCE_MAX + 0.25:
        raise HTTPException(413, ENHANCE_DURATION_ERROR)
    st = _enh_stats(src, info, timeout=min(12, _time_left(deadline)))
    prefix = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y", "-threads", "2", "-filter_threads", "2", "-i", str(src)]
    full = _enh_plan(st, info, target, look)
    use_full = True
    if duration >= 8:
        started = time.monotonic()
        try:
            trial = subprocess.run(prefix + ["-t", "1.5", "-map", "0:V:0", "-an", "-vf", full[0]]
                                   + _encode_options(target, False, info.hdr) + ["-f", "null", "-"],
                                   capture_output=True, timeout=min(10, _time_left(deadline)))
            cost = time.monotonic() - started
            use_full = trial.returncode == 0 and (cost * duration + 8) < _time_left(deadline) * 0.74
        except subprocess.TimeoutExpired:
            use_full = False
    for lite in ([False, True] if use_full else [True]):
        filters, steps, size = _enh_plan(st, info, target, look, lite=True) if lite else full
        cmd = prefix + ["-map", "0:V:0", "-map", "0:a:0?", "-vf", filters] + _encode_options(target, lite, info.hdr)
        if info.audio:
            cmd += ["-af", "highpass=f=60,loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "128k", "-ar", "48000"]
            steps.append("Even, clearer sound")
        cmd += CLEAN + ["-movflags", "+faststart", str(out)]
        try:
            left = _time_left(deadline)
            result = subprocess.run(cmd, capture_output=True, timeout=left if lite else left * 0.82)
        except subprocess.TimeoutExpired:
            if lite:
                raise
            continue
        if not result.returncode and out.is_file() and out.stat().st_size >= 500:
            return steps, size
    raise HTTPException(422, "Couldn't finish the enhancement. Try another video or choose 720p.")


class EnhancedDownload(StreamingResponse):
    """Stream the ready MP4 without a buffered response length on the hosting gateway."""

    def __init__(self, path, name, dl, steps, size):
        self.path = path
        headers = {"Content-Disposition": disposition(name, inline=not dl), "Cache-Control": "no-store",
                   "X-WR-Steps": "|".join(steps), "X-WR-Size": f"{size[0]}x{size[1]}",
                   "X-WR-Bytes": str(path.stat().st_size),
                   "Access-Control-Expose-Headers": "X-WR-Steps, X-WR-Size, X-WR-Bytes, Content-Disposition"}
        super().__init__(self.chunks(), media_type="video/mp4", headers=headers)

    def chunks(self):
        with self.path.open("rb") as stream:
            while block := stream.read(256 * 1024):
                yield block

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.path.unlink(missing_ok=True)


@r_.get("/convert")
def convert(url: str, index: int = 0, h: int = 720, enhance: int = 0, dl: int = 1, look: str = "auto"):
    """Re-encode one video to a chosen size. Enhance studies the video first (brightness, contrast, colour, compression)
    and builds a chain for it: deblock, denoise, deband, auto tone, sharp upscale, contrast-adaptive sharpening and
    even sound. It makes the picture cleaner and crisper; it cannot invent detail the original never had."""
    if h not in (360, 480, 720, 1080):
        raise HTTPException(400, "Choose 360p, 480p, 720p or 1080p.")
    deadline = time.monotonic() + 250
    u = clean(url)
    d = fetch_info(u)
    inputs, dur = _conv_inputs(u, d, index)
    lim = ENHANCE_MAX if enhance else CONVERT_MAX
    if dur > lim + (0.25 if enhance else 0):
        raise HTTPException(413, ENHANCE_DURATION_ERROR if enhance else
                            "Converting works for videos up to 3 minutes. Use the normal download for longer videos.")
    out = f"/tmp/c-{uuid.uuid4().hex}.mp4"
    name = nice_name(d, "mp4", f"{h}p-enhanced" if enhance else f"{h}p", index if len(items_of(d)) > 1 else None)
    if enhance:
        destination = Path(out)
        handoff = False
        try:
            with tempfile.TemporaryDirectory(prefix="wr-enhance-") as work:
                src = Path(work) / "source.mp4"
                copy = _fetch_local(inputs, d, src, limit=ENHANCE_MAX + 1, timeout=min(40, _time_left(deadline)))
                if copy.returncode or not src.is_file():
                    _info_cache.pop(u, None)
                    raise HTTPException(422, "Couldn't read that video. Retry to refresh the source link.")
                steps, size = enhance_file(src, destination, h, look, deadline, dur)
            response = EnhancedDownload(destination, name, dl, steps, size)
            handoff = True
            return response
        except subprocess.TimeoutExpired:
            raise HTTPException(504, "Enhancement took too long. Try a shorter video or choose 720p.") from None
        finally:
            if not handoff:
                destination.unlink(missing_ok=True)
    cmd = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y"]
    for f in inputs:
        hd = _hd(f, d)
        if hd:
            cmd += ["-headers", "".join(f"{k}: {x}\r\n" for k, x in hd.items())]
        cmd += ["-i", f["url"]]
    cmd += ["-map", "0:v:0", "-map", "1:a:0"] if len(inputs) == 2 else ["-map", "0:v:0", "-map", "0:a:0?"]
    size = f"scale='if(gte(iw,ih),-2,{h})':'if(gte(iw,ih),{h},-2)':flags=lanczos"
    cmd += ["-vf", size, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"] + CLEAN + [out]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=170)
    except subprocess.TimeoutExpired:
        if os.path.exists(out):
            os.remove(out)
        raise HTTPException(504, "This took too long for the free server. Try a smaller size, or use the normal download.")
    return _send(r, out, "video/mp4", name, dl, "video")


def _video_only(vid):
    if not vid:
        raise HTTPException(400, "This item is a photo. Choose a video post.")


@r_.get("/enhance-preview")
def enhance_preview(url: str, index: int = 0, h: int = 1080, look: str = "auto"):
    """One frame, before and after Smart Enhance, so the visitor sees the difference before waiting for the video."""
    import base64
    deadline = time.monotonic() + 30
    h = h if h in (720, 1080) else 1080
    u = clean(url)
    d = fetch_info(u)
    inputs, dur = _conv_inputs(u, d, index)
    if dur > ENHANCE_MAX + 0.25:
        raise HTTPException(413, ENHANCE_DURATION_ERROR)
    try:
        with tempfile.TemporaryDirectory(prefix="wr-enhance-preview-") as work:
            src = Path(work) / "sample.mp4"
            copy = _fetch_local(inputs[:1], d, src, limit=8, timeout=min(16, _time_left(deadline)), audio=False)
            if copy.returncode or not src.is_file():
                _info_cache.pop(u, None)
                raise HTTPException(422, "Couldn't read that video. Retry to refresh the source link.")
            info = _probe(src, timeout=min(6, _time_left(deadline)))
            stats = _enh_stats(src, info, timeout=min(6, _time_left(deadline)))
            second = min(2.0, info.duration * 0.35)
            base = [ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y", "-threads", "2", "-filter_threads", "2",
                    "-ss", f"{second:.3f}", "-i", str(src), "-map", "0:V:0", "-frames:v", "1", "-q:v", "3"]
            before, after = Path(work) / "before.jpg", Path(work) / "after.jpg"
            for lite in (False, True):
                filters, steps, size = _enh_plan(stats, info, h, look, lite=lite)
                proportion = min(1, 960 / max(size))
                w, height = (max(2, int(side * proportion / 2) * 2) for side in size)
                resize = f"scale={w}:{height}:flags=bilinear,setsar=1"
                baseline = (HDR_TO_SDR + "," if info.hdr else "") + resize
                left = subprocess.run(base + ["-vf", baseline, str(before)], capture_output=True, timeout=_time_left(deadline))
                right = subprocess.run(base + ["-vf", filters + "," + resize, str(after)], capture_output=True, timeout=_time_left(deadline))
                if not (left.returncode or right.returncode) and before.is_file() and after.is_file():
                    def encode(p):
                        return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
                    return JSONResponse({"before": encode(before), "after": encode(after), "steps": steps, "size": size,
                                         "from": [round(info.width), round(info.height)]}, headers={"Cache-Control": "no-store"})
            raise HTTPException(422, "Couldn't make a preview of this video.")
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The preview took too long. You can still make the HD video.") from None


@r_.get("/frame")
def frame(url: str, index: int = 0, at: float = -1, dl: int = 0):
    """HD photo from a video: a clear, typical frame picked automatically (at=-1) or the moment you choose."""
    src, hdrs, vid, d = media(clean(url), index, info=True)
    _video_only(vid)
    out = f"/tmp/f-{uuid.uuid4().hex}.jpg"
    if at < 0:
        r = _ff(src, hdrs, 0, ["-t", "20", "-an", "-vf", "thumbnail=90", "-frames:v", "1", "-q:v", "2"] + CLEAN, out)
    else:
        r = _ff(src, hdrs, max(0.0, min(at, 21600.0)), ["-an", "-frames:v", "1", "-q:v", "2"] + CLEAN, out)
    return _send(r, out, "image/jpeg", nice_name(d, "jpg", "photo"), dl, "photo")


MAX_SPLIT_SECONDS = 10 * 60


@r_.get("/status")
def status_part(url: str, index: int = 0, part: int = 1, seg: int = 30, dl: int = 1):
    """One part of a video cut into Status/Story-sized pieces (each part is its own short request)."""
    src, hdrs, vid, d = media(clean(url), index, info=True)
    _video_only(vid)
    seg = seg if seg in (15, 30, 60) else 30
    its = items_of(d)
    dur = d.get("duration") or (its[min(index, len(its) - 1)].get("duration") if its else None) or 0
    if dur > MAX_SPLIT_SECONDS:
        raise HTTPException(413, f"Videos up to {MAX_SPLIT_SECONDS // 60} minutes can be split on this free server.")
    n = max(1, math.ceil(dur / seg)) if dur else 1
    part = max(1, min(part, n))
    out = f"/tmp/p-{uuid.uuid4().hex}.mp4"
    args = ["-t", str(seg), "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"] + CLEAN
    r = _ff(src, hdrs, (part - 1) * seg, args, out)
    return _send(r, out, "video/mp4", nice_name(d, "mp4", f"part-{part}-of-{n}"), dl, f"part {part}")


# ---------- WhatsApp sticker ----------
STICKER_VF = "scale=512:512:force_original_aspect_ratio=decrease:flags=lanczos,pad=512:512:(ow-iw)/2:(oh-ih)/2:color=0x00000000,format=rgba"


@r_.get("/sticker")
def sticker(url: str, index: int = 0, kind: str = "still", at: float = -1, start: float = 0, length: float = 3, dl: int = 0):
    """512x512 WebP sticker with a transparent background: still (under 100 KB) or animated (under 500 KB)."""
    src, hdrs, vid, d = media(clean(url), index, info=True)
    anim = kind == "animated"
    if anim and not vid:
        raise HTTPException(400, "Animated stickers need a video. For photos, choose Still.")
    out = f"/tmp/k-{uuid.uuid4().hex}.webp"
    limit = 500_000 if anim else 100_000
    tries = [(12, 50, 6.0), (10, 38, 5.0), (10, 26, 4.0), (8, 18, 3.0)] if anim else [(0, 80, 0), (0, 62, 0), (0, 45, 0), (0, 30, 0)]
    r = None
    for fps, qv, maxlen in tries:
        if anim:
            ln = max(1.0, min(length, maxlen))
            # compression level 2: level 6 takes minutes on the cloud ffmpeg build, level 2 under a second, still within WhatsApp's 500 KB
            args = ["-t", f"{ln:.2f}", "-an", "-vf", f"fps={fps}," + STICKER_VF, "-c:v", "libwebp_anim", "-loop", "0", "-q:v", str(qv), "-compression_level", "2"]
            r = _ff(src, hdrs, max(0.0, start), args, out)
        else:
            ss = 0 if (not vid or at < 0) else max(0.0, at)
            pick = ["-vf", ("thumbnail=60," if vid and at < 0 else "") + STICKER_VF] + (["-t", "15"] if vid and at < 0 else [])
            r = _ff(src, hdrs, ss, ["-an", "-frames:v", "1"] + pick + ["-c:v", "libwebp", "-q:v", str(qv), "-compression_level", "6"], out)
        if r.returncode or not os.path.exists(out):
            break
        if os.path.getsize(out) <= limit:
            break
    return _send(r, out, "image/webp", nice_name(d, "webp", "sticker"), dl, "sticker")


@r_.get("/download")
def download(request: Request, url: str, index: int = 0, inline: int = 0, q: int = 0, loud: int = 0, privacy: int = Query(0, alias="clean")):
    u = clean(url)
    if site_of(u) == "facebook": MG.ensure_tool("facebook")
    if site_of(u) == "x": MG.ensure_tool("x")
    if site_of(u) in PLAN_SITES:
        d = fetch_info(u)
        plans, _ = _yt_plans(d)
        dflt = _yt_default(plans)
        h = q if (q in plans and not inline) else dflt
        p = plans[h]
        if p[0] == "one":
            if not (loud or privacy) or inline:
                return stream(p[1]["url"], _hd(p[1], d), None if inline else nice_name(d, "mp4", f"{h}p"), request.headers.get("range"), cache_key=u)
            return _ff_stream(d, [p[1]], h, 0, loud, privacy, nice_name(d, "mp4", f"{h}p"))
        if h != dflt and (d.get("duration") or 0) > MAX_HD_SECONDS:
            raise HTTPException(413, f"HD downloads are limited to videos under {MAX_HD_SECONDS // 60} minutes on this free server. Choose {dflt}p instead.")
        return _ff_stream(d, list(p[1:]), h, inline, loud, privacy, nice_name(d, "mp4", f"{h}p"))
    src, hdrs, vid, d = media(u, index, info=True)
    MG.ensure_download(u, vid, len(items_of(d)))
    if q and vid and not inline:
        its = items_of(d); e = its[min(max(index, 0), len(its) - 1)]; f = _native(e).get(q)
        if f:
            src, hdrs = f["url"], f.get("http_headers") or hdrs
            if not (loud or privacy):
                return stream(src, hdrs, nice_name(d, "mp4", f"{q}p", index), request.headers.get("range"), cache_key=u)
            return _ff_stream(d, [{"url": src, "http_headers": hdrs}], q, 0, loud, privacy, nice_name(d, "mp4", f"{q}p", index))
    if inline:
        return stream(src, hdrs, None, request.headers.get("range"), cache_key=u)
    name = nice_name(d, "mp4" if vid else "jpg", "", index)
    if vid and (loud or privacy):
        return _ff_stream(d, [{"url": src, "http_headers": hdrs}], 0, 0, loud, privacy, name)
    if not vid and privacy:
        try:
            with httpx.Client(timeout=60, follow_redirects=True) as c:
                r = c.get(src, headers=hdrs)
        except httpx.HTTPError:
            raise HTTPException(502, "Couldn't fetch the photo. Try again.")
        if len(r.content) > 40 * 1048576:
            raise HTTPException(413, "This photo is too large to clean here.")
        return Response(jpeg_clean(r.content), media_type=r.headers.get("content-type", "image/jpeg"), headers={"Content-Disposition": disposition(name)})
    return stream(src, hdrs, name, request.headers.get("range"), cache_key=u)


def _ff_stream(d, inputs, q, inline=0, loud=0, privacy=0, name=None):
    """Stream one MP4 made from separate picture+sound, or from a streaming playlist, without temp files."""
    cmd = [ffmpeg_path(), "-hide_banner", "-loglevel", "error"]
    for f in inputs:
        hd = _hd(f, d)
        if hd:
            cmd += ["-headers", "".join(f"{k}: {x}\r\n" for k, x in hd.items())]
        cmd += ["-i", f["url"]]
    hls = len(inputs) == 1 and "m3u8" in (str(inputs[0].get("protocol", "")) + inputs[0]["url"])
    cmd += ["-map", "0:v:0", "-map", "1:a:0"] if len(inputs) == 2 else ["-map", "0:v:0", "-map", "0:a:0?"]
    cmd += ["-c:v", "copy"] + (["-af", LOUD, "-c:a", "aac", "-b:a", "160k"] if loud else ["-c:a", "copy"] + (["-bsf:a", "aac_adtstoasc"] if hls else []))
    cmd += (CLEAN if privacy else []) + ["-movflags", "frag_keyframe+empty_moov+default_base_moof", "-f", "mp4", "pipe:1"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    first = p.stdout.read(65536)
    if not first:
        err = p.stderr.read().decode(errors="ignore")[-200:]
        p.wait()
        print("[waverise] video stream failed:", err)
        raise HTTPException(422, "Couldn't prepare this video. Try another quality.")

    def gen():
        try:
            yield first
            while True:
                c = p.stdout.read(65536)
                if not c:
                    break
                yield c
        finally:
            p.kill(); p.wait()
    return StreamingResponse(gen(), media_type="video/mp4", headers={} if inline else {"Content-Disposition": disposition(name or nice_name(d, "mp4", f"{q}p" if q else ""))})


# ---------- Share → WaveRise (installed app). The service worker normally handles this on the phone; this is the fallback
# when it hasn't started yet: links go to the downloader, files go to Status Saver with a "share again" note. ----------
@app.post("/share-target", include_in_schema=False)
async def share_target(request: Request):
    from urllib.parse import urlencode
    from fastapi.responses import RedirectResponse
    try:
        form = await request.form()
    except Exception:
        return RedirectResponse("/whatsapp-status-saver?share_failed=1", status_code=303)
    if any(getattr(v, "filename", None) for _, v in form.multi_items()):
        return RedirectResponse("/whatsapp-status-saver?share_failed=1", status_code=303)
    q = {k: str(form.get(k))[:2000] for k in ("title", "text", "url") if form.get(k)}
    return RedirectResponse("/" + ("?" + urlencode(q) if q else ""), status_code=303)


# ---------- Public SEO pages, sitemap.xml, robots.txt, redirects, 404 log (wr_seo) and the private admin area (wr_admin) ----------
import wr_seo, wr_admin
import wr_manage as MG
SEO = wr_seo.SEO
wr_admin.install(app)
import wr_live_health
wr_live_health.install(app, wr_admin)
import wr_mission
wr_mission.install(app, wr_admin)
import wr_comm  # noqa: E402  Ringtones & Wallpapers (community uploads)
app.include_router(wr_comm.R)
wr_comm.Rewards.install(app, wr_comm)
import wr_bot  # noqa: E402  assistant + error notebook
wr_bot.install(app)
MG.install(app, wr_admin, sys.modules[__name__])
wr_seo.install(app, {getattr(r, "path", "") for r in r_.routes})


# ---------- WaveRise Help (support chat) ----------
class HelpReq(BaseModel):
    q: str
    lang: str = "en"
    hist: list = Field(default_factory=list)
    ai_consent: StrictBool = False
    ai_history: list = Field(default_factory=list, max_length=4)


HELP_FACTS = """You are "WaveRise Help", the support assistant of WaveRise (waverise.in), a free website made in India.
Answer only questions about WaveRise and how to use it. Be friendly, short (2-5 sentences or a few steps) and practical.
Never invent features, prices, apps or promises. If you are not sure, say so and suggest sending a message on the Contact page (/contact).
Write links only as markdown with these exact site paths: [text](/path). Do not write any other links.

WHAT WAVERISE DOES (free, no login, no account, never asks for an Instagram password):
- Save public posts from a link: Instagram Reels, videos, photos and carousels (/), Facebook public videos and Reels (/facebook-video-downloader), X / Twitter videos (/twitter-video-downloader).
- Threads public posts: videos and photos (/threads-video-downloader).
- YouTube is "coming soon": not available yet.
- NOT supported, on purpose, for privacy: Instagram Stories, Highlights, profile pictures, and anything from private accounts.
- After a link is read, the result card shows the account, views/likes/comments when the site shares them, hashtags (tap to copy), the qualities the site offers, smaller sizes made on the server, and "Enhance to HD 1080p" (cleans and sharpens; it cannot add detail the original never had; videos up to 1 minute; smaller sizes up to 3 minutes). Photos have "Enhance photo (2x HD)" made on the phone.
- Video & audio tools: Video to MP3 (/video-to-mp3), Reel to Ringtone (/reel-to-ringtone), Clip Trimmer (/video-trimmer), Make it small / video compressor for WhatsApp (/compress-video-for-whatsapp), GIF Maker (/gif-maker), HD Photo from Video: play, pause, capture a frame (/video-to-photo), WhatsApp Status Splitter: cut long videos into 15/30/60 s parts (/whatsapp-status-splitter), WhatsApp Status Saver (/whatsapp-status-saver), Caption & Hashtag Copier (/instagram-caption-copier).
- Forms & documents (made on the phone, nothing uploaded): Photo MB to KB for exam/job/government forms (/photo-mb-to-kb), Passport Photo (/passport-photo-maker), Signature Maker (/signature-resizer), Photo + Name & Date (/photo-with-name-and-date), Photos to PDF (/photos-to-pdf).
- Photos & greetings: Background Remover (/background-remover), Festival Frames (/festival-frames), Daily Status images (/daily-status-images), WhatsApp Sticker Maker (/whatsapp-sticker-maker).
- Languages: English, Hindi, Tamil, Telugu (the EN button at the top). Light/dark mode and "auto-detect a copied link" are in the tools menu (top-right button).
- Install: in Chrome tap the menu, then "Install app". After installing, Share a Reel from Instagram and choose WaveRise.
- Files go to the phone's Downloads (Android) or Files app (iPhone); "Send to WhatsApp" shares directly when the phone supports it.
- Common problems: the post is private or deleted; the link was copied wrong (use Share > Copy link); Instagram/Facebook is limiting requests (wait a few minutes and try again); very long videos may be too big for the free server.
- Only save content you own or have permission to use. Copyright: /dmca. Pages: /about, /contact, /faq, /privacy-policy, /terms.
- Human support: send a message on the Contact page (/contact); it reaches the WaveRise team inside the site. Do not tell people to email.
"""
HELP_LANG = {"en": "English", "hi": "Hindi", "ta": "Tamil", "te": "Telugu"}
HELP_MODELS = [m for m in [os.getenv("GEMINI_MODEL", "").strip(), "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"] if m]
HELP_PER_IP, HELP_WINDOW, HELP_PER_DAY = 40, 600, int(os.getenv("HELP_DAILY_LIMIT", "100000"))


@r_.get("/help")
def help_status():
    return JSONResponse({"ai": True, "cloud": bool(wr_wavi.settings())}, headers={"Cache-Control": "no-store"})


@r_.post("/help")
def help_ask(b: HelpReq, request: Request):
    q = re.sub(r"\s+", " ", str(b.q or "")).strip()[:500]
    if not q:
        return {"ai": True, "answer": None}
    visitor = client_key(request)
    try:
        check_rate_limits(("help:" + visitor, HELP_PER_IP, HELP_WINDOW), ("help-burst:" + visitor, 8, 10),
                          ("help:all", 300, 60), ("help-daily:all", HELP_PER_DAY, 86400))
    except HTTPException as exc:
        return JSONResponse({"ai": True, "answer": None, "busy": True}, status_code=exc.status_code, headers=exc.headers)
    try:
        if b.ai_consent:
            prompt = wr_bot.visitor_system(b.lang).replace(
                "Answer only questions about WaveRise and how to use it.",
                "Answer questions about WaveRise and how to use it.") + (
                "\nYou can also help with everyday conversation, learning and creative ideas, in the visitor's language. "
                "Keep WaveRise facts accurate. You do not browse, run code, or make site changes. "
                "Do not ask for or repeat sensitive personal information. For current news, say you cannot verify it."
            )
            reply = wr_wavi.answer(q, b.ai_history, prompt, visitor)
            if reply:
                return JSONResponse({"ai": True, "answer": reply, "go": [], "cloud": True},
                                    headers={"Cache-Control": "no-store"})
        answer, go = wr_bot.visitor_reply(q, b.hist, b.lang)
    except Exception as e:                    # never leave the visitor without a reply
        wr_bot.note("server", "/api/help", f"{type(e).__name__}: {e}", "", 500)
        return {"ai": True, "answer": None}
    return JSONResponse({"ai": True, "answer": answer, "go": [k for k in (go or []) if isinstance(k, str)][:3]},
                        headers={"Cache-Control": "no-store"})


@r_.get("/health")
def health():
    return {"ok": True, "version": 14, "coming_soon": sorted(SOON), "youtube_engine": next(iter(js_runtime()), None)}


import wr_music
app.include_router(wr_music.router)
app.include_router(r_, prefix="/api")
app.include_router(r_)
app.add_middleware(PublicBodyLimits)

if not os.getenv("VERCEL"):  # local testing only; on Vercel the public/ folder is served by the CDN
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=PUBLIC))
