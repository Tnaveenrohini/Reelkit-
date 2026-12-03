"""Validate publisher ad units and isolate the Native Banner frame."""
import html
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from fastapi.responses import HTMLResponse

PROVIDERS = {"adsense", "adsterra"}
COMMUNITY_PAGES = {"ringtones", "wallpapers"}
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


def native_frame(embed):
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
    return HTMLResponse(page, headers={
        "Cache-Control": "no-store",
        "X-Robots-Tag": "noindex, nofollow",
        "Referrer-Policy": "strict-origin",
        "Content-Security-Policy": "default-src https:; script-src https: 'unsafe-inline'; style-src https: 'unsafe-inline'; "
        "img-src https: data:; font-src https: data:; worker-src 'none'; object-src 'none'; base-uri 'none'; "
        "form-action 'none'; frame-ancestors 'self'; sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox",
    })
