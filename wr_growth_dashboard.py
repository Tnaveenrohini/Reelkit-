"""Private, read-only Search Console growth review using final Google web-search rows."""
from datetime import date, datetime, timedelta, timezone
from math import isfinite
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException

import wr_admin_ai

PERIODS = (7, 28, 90)
ROW_LIMIT = 100
GSC = "https://searchconsole.googleapis.com/webmasters/v3/sites/"
METRICS = ("clicks", "impressions", "ctr", "position")


def windows(days, today=None):
    """Inclusive equal-length, adjacent Pacific Time periods; allow for usual reporting delay."""
    if days not in PERIODS:
        raise HTTPException(400, "Choose a period of 7, 28 or 90 days.")
    if today is None:
        try:
            today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
        except ZoneInfoNotFoundError:
            # A conservative fallback when the host lacks IANA timezones.
            today = datetime.now(timezone(timedelta(hours=-8))).date()
    end = today - timedelta(days=3)
    start = end - timedelta(days=days - 1)
    prior_end = start - timedelta(days=1)
    prior_start = prior_end - timedelta(days=days - 1)
    return tuple((a.isoformat(), b.isoformat()) for a, b in ((start, end), (prior_start, prior_end)))


def _number(value, maximum=None):
    if type(value) not in (int, float) or not isfinite(value) or value < 0:
        return None
    return value if maximum is None or value <= maximum else None


def _metrics(row):
    values = {k: _number(row.get(k), 1 if k == "ctr" else None) for k in METRICS}
    if not values["impressions"]:
        # A zero impression total has no meaningful click-through rate or ranking.
        values.update(ctr=None, position=None)
    elif values["position"] == 0:
        values["position"] = None
    return values


def _total(rows):
    return _metrics(rows[0]) if rows and isinstance(rows[0], dict) else None


def _rows(rows, dimension):
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        keys = row.get("keys")
        if not isinstance(keys, list) or len(keys) != 1 or not isinstance(keys[0], str) or not keys[0]:
            continue
        if dimension == "date":
            try:
                if date.fromisoformat(keys[0]).isoformat() != keys[0]:
                    continue
            except ValueError:
                continue
        out.append({dimension: keys[0], **_metrics(row)})
    return out


def _candidate(row, dimension):
    impressions, ctr, position = (row.get(k) for k in ("impressions", "ctr", "position"))
    if impressions is None or position is None or ctr is None:
        return None
    if impressions >= 100 and position <= 20 and ctr < .02:
        reason = "Visible but few clicks"
        action = ("Check the search intent and actual content; draft a clearer, truthful title and description for review."
                  if dimension == "page" else
                  "Inspect the matching landing pages in Search Console; check whether their content answers this search.")
        tier = 0
    elif impressions >= 30 and 10 < position <= 20:
        reason = "Position 11–20"
        action = ("Review useful internal links and original examples; prepare a content improvement draft."
                  if dimension == "page" else
                  "Check the matching landing pages and useful missing answers before drafting an improvement.")
        tier = 1
    elif impressions >= 100 and 20 < position <= 40:
        reason = "Search interest, lower visibility"
        action = ("Check page usefulness and crawlability; draft improvements if the topic fits."
                  if dimension == "page" else
                  "Review search intent and whether an existing guide already answers it.")
        tier = 2
    else:
        return None
    return {"kind": dimension, "value": row[dimension], "reason": reason, "action": action,
            **{k: row.get(k) for k in METRICS}, "_tier": tier}


def opportunities(queries, pages):
    """Select capped ranked candidates separately; no implied query-page match or traffic forecast."""
    all_rows = []
    for rows, dimension in ((pages, "page"), (queries, "query")):
        candidates = [c for row in rows if (c := _candidate(row, dimension)) is not None]
        candidates.sort(key=lambda c: (c["_tier"], -c["impressions"], c["ctr"], c["value"]))
        all_rows.extend(candidates[:4])
    all_rows.sort(key=lambda c: (c["_tier"], -c["impressions"], c["kind"], c["value"]))
    return [{k: v for k, v in row.items() if k != "_tier"} for row in all_rows]


def summary(site, gapi, role, days=28, today=None):
    if role not in ("owner", "editor"):
        raise HTTPException(403, "Admin or Editor access required.")
    (start, end), (prior_start, prior_end) = windows(days, today)
    url = GSC + quote(site, safe="") + "/searchAnalytics/query"

    def query(a, b, dimension=None, limit=1):
        body = {"startDate": a, "endDate": b, "rowLimit": limit, "dataState": "final", "type": "web"}
        if dimension:
            body["dimensions"] = [dimension]
        result = gapi("POST", url, json=body)
        rows = result.get("rows", [])
        return rows if isinstance(rows, list) else []

    current = _total(query(start, end))
    previous = _total(query(prior_start, prior_end))
    daily = sorted(_rows(query(start, end, "date", days), "date"), key=lambda r: r["date"])
    queries = _rows(query(start, end, "query", ROW_LIMIT), "query")
    pages = _rows(query(start, end, "page", ROW_LIMIT), "page")
    # This is the existing local Wavi Editor guide report, not a new model or a write action.
    guides = wr_admin_ai.respond(role, task="guides").get("answer")
    return {
        "site": site, "days": days,
        "start": start, "end": end, "previous_start": prior_start, "previous_end": prior_end,
        "totals": current, "previous": previous, "series": daily,
        "queries": len(queries), "pages": len(pages), "row_limit": ROW_LIMIT,
        "opportunities": opportunities(queries, pages), "guide_report": guides,
        "checked_at": int(datetime.now(timezone.utc).timestamp()),
    }
