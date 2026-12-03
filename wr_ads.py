"""Validate publisher ad units and isolate the Native Banner frame."""
import html
import os
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.datastructures import Headers, URL

PROVIDERS = {"adsense", "adsterra"}
COMMUNITY_PAGES = {"ringtones", "wallpapers"}
NATIVE_FRAME_HOST = "reelkit-1oi4.vercel.app"
NATIVE_FRAME_ORIGIN = "https://" + NATIVE_FRAME_HOST
NATIVE_FRAME_PATH = "/api/ads/native"
DESKTOP_FRAME_PATH = "/api/ads/desktop"
DESKTOP_KEY = "a3d63024358c4eeaeb904fbd58e87754"
SITE_HOST = "www.waverise.in"
SITE_HOSTS = {SITE_HOST, "waverise.in"}
NATIVE_PATH = re.compile(r"/(?:21/([a-f0-9]{32})|([a-f0-9]{32})/invoke\.js)", re.I | re.ASCII)
HOSTNAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", re.I | re.ASCII)

# Public publisher embed for the first WaveRise production rollout.
WAVERISE_NATIVE = (
    '<script async fetchpriority="high" data-cfasync="false" '
    'src="https://bellnewyork.org/21/636807062e0bc113153ca37c8f703912"></script>\n'
    '<div id="container-636807062e0bc113153ca37c8f703912"></div>'
)
WAVERISE_DIRECT = "https://ardance.org/4/b817f6e19252efafbf398fc58b67ec03"


def publisher_url(value):
    url = urlsplit(value)
    host = url.hostname or ""
    if (url.scheme == "https" and url.netloc.lower() == host and not url.query and not url.fragment
            and HOSTNAME.fullmatch(host) and len(host) <= 253
            and host.rsplit(".", 1)[1] not in {"local", "localhost", "internal", "test", "invalid", "onion", "home", "lan"}):
        return url
    return None


def direct_ad(value):
    if not isinstance(value, str) or not value or len(value) > 300:
        return ""
    try:
        url = publisher_url(value)
        if url and re.fullmatch(r"/4/[a-f0-9]{32}", url.path, re.I | re.ASCII):
            return f"https://{url.hostname}{url.path}"
    except ValueError:
        pass
    return ""


class NativeEmbed(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = {}
        self.open = None

    def handle_starttag(self, tag, attrs):
        if tag not in {"script", "div"} or self.open or tag in self.tags or len(dict(attrs)) != len(attrs):
            raise ValueError("Unexpected HTML in Native Banner code")
        self.tags[tag] = dict(attrs)
        self.open = tag

    def handle_endtag(self, tag):
        if tag != self.open:
            raise ValueError("Mismatched Native Banner tags")
        self.open = None

    def handle_data(self, data):
        if data.strip():
            raise ValueError("Unexpected text in Native Banner code")

    def handle_decl(self, decl):
        raise ValueError("Unexpected declaration in Native Banner code")

    def handle_pi(self, data):
        raise ValueError("Unexpected processing instruction in Native Banner code")


def native_embed(code):
    """Read the standard async script and its matching container from GET CODE."""
    if not isinstance(code, str) or not 0 < len(code) <= 4000:
        return None
    parser = NativeEmbed()
    try:
        parser.feed(code)
        parser.close()
        if parser.open or parser.rawdata or parser.tags.keys() != {"script", "div"}:
            return None
        script, div = parser.tags["script"], parser.tags["div"]
        if script.keys() - {"src", "async", "data-cfasync", "fetchpriority", "type"} or div.keys() != {"id"}:
            return None
        if script.get("type", "text/javascript") != "text/javascript":
            return None
        original = script.get("src") or ""
        url = publisher_url("https:" + original if original.startswith("//") else original)
        path = NATIVE_PATH.fullmatch(url.path) if url else None
        if not path:
            return None
        container = div.get("id")
        if container != "container-" + (path.group(1) or path.group(2)):
            return None
        return f"https://{url.hostname}{url.path}", container
    except ValueError:
        return None


def native_frame_origin(request):
    if os.getenv("VERCEL_ENV") == "production" and request.url.hostname in SITE_HOSTS:
        return NATIVE_FRAME_ORIGIN
    return ""


def is_native_frame_host(host):
    return os.getenv("VERCEL_ENV") == "production" and host == NATIVE_FRAME_HOST


class NativeFrameHost:
    """Keep application endpoints off the origin that executes publisher code."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and is_native_frame_host(URL(scope=scope).hostname):
            method = scope["method"]
            if scope["path"] not in {NATIVE_FRAME_PATH, DESKTOP_FRAME_PATH} or method != "GET":
                headers = {"Cache-Control": "no-store"}
                destination = Headers(scope=scope).get("sec-fetch-dest")
                if method in {"GET", "HEAD"} and destination in {None, "document"}:
                    url = URL(scope=scope).replace(scheme="https", netloc=SITE_HOST)
                    response = RedirectResponse(str(url), headers=headers)
                else:
                    response = Response(status_code=404, headers=headers)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


def native_frame(embed, isolated=False):
    source, container = map(lambda v: html.escape(v, quote=True), embed)
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Advertisement</title>
<style>html,body{{margin:0;padding:0;width:100%;overflow-x:hidden}}#{container}{{width:100%;max-width:100%}}</style></head>
<body><div id="{container}"></div>
<script>
const slot = document.getElementById('{container}');
const reportSize = () => parent.postMessage({{type:'waverise-native-ad', height:Math.ceil(slot.getBoundingClientRect().height)}}, '*');
new ResizeObserver(reportSize).observe(slot);
addEventListener('load', reportSize);
</script>
<script async fetchpriority="high" data-cfasync="false" src="{source}"></script></body></html>'''
    ancestors = "https://www.waverise.in https://waverise.in" if isolated else "'self'"
    sandbox = "allow-scripts allow-popups allow-popups-to-escape-sandbox"
    if isolated:
        sandbox += " allow-same-origin"
    return HTMLResponse(page, headers={
        "Cache-Control": "no-store",
        "X-Robots-Tag": "noindex, nofollow",
        "Referrer-Policy": "strict-origin",
        "Content-Security-Policy": "default-src https:; script-src https: 'unsafe-inline'; style-src https: 'unsafe-inline'; "
        "img-src https: data:; font-src https: data:; worker-src 'none'; object-src 'none'; base-uri 'none'; "
        f"form-action 'none'; frame-ancestors {ancestors}; sandbox {sandbox}",
    })


def desktop_enabled(ads):
    return (ads["enabled"] and ads["provider"] == "adsterra"
            and "home" in ads["pages"] and "hub" in ads["placements"])


def desktop_frame():
    """Load the fixed publisher unit only inside an opaque, no-popup frame."""
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Advertisement</title><style>html,body{{margin:0;overflow:hidden}}</style></head>
<body><script>window.atOptions={{key:"{DESKTOP_KEY}",format:"iframe",height:90,width:728,params:{{}}}};</script>
<script data-cfasync="false" src="https://bellnewyork.org/22/{DESKTOP_KEY}"></script>
</body></html>"""
    return HTMLResponse(page, headers={
        "Cache-Control": "no-store",
        "X-Robots-Tag": "noindex, nofollow",
        "Referrer-Policy": "strict-origin",
        "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline' https://bellnewyork.org; "
        "style-src 'unsafe-inline'; frame-src https:; img-src https: data:; form-action 'none'; "
        "base-uri 'none'; frame-ancestors https://www.waverise.in https://waverise.in; sandbox allow-scripts",
    })
