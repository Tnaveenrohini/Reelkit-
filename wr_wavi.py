"""Optional public Wavi AI: isolated from admin, disabled until explicitly configured."""
import os
import re

import httpx
from fastapi import HTTPException

from wr_limits import check_rate_limits
from wr_store import STORE, StoreError

ENDPOINT = "https://api.openai.com/v1/responses"


def settings():
    key = os.getenv("WAVI_OPENAI_API_KEY", "").strip()
    model = os.getenv("WAVI_OPENAI_MODEL", "").strip()
    if (os.getenv("WAVI_AI_ENABLED") == "1" and STORE.kind == "upstash"
            and key and re.fullmatch(r"[a-zA-Z0-9._-]{1,80}", model)):
        return key, model
    return None


def answer(q, history, instructions, visitor):
    config = settings()
    if not config:
        return None
    try:
        daily = min(500, max(1, int(os.getenv("WAVI_AI_DAILY_LIMIT", "100"))))
        check_rate_limits(("wavi-ai:" + visitor, 8, 3600), ("wavi-ai:all", daily, 86400),
                          require_shared=True)
    except (HTTPException, StoreError, ValueError):
        return None
    key, model = config
    turns = [{"role": "user" if m.get("me") else "assistant", "content": m["t"][:600]}
             for m in history[-4:] if isinstance(m, dict) and isinstance(m.get("t"), str) and m["t"].strip()]
    turns.append({"role": "user", "content": q[:500]})
    try:
        response = httpx.post(ENDPOINT, headers={"Authorization": f"Bearer {key}"},
                              json={"model": model, "instructions": instructions, "input": turns,
                                    "max_output_tokens": 420, "store": False},
                              timeout=8, follow_redirects=False)
        response.raise_for_status()
        data = response.json()
        output = data.get("output")
        if data.get("status") not in ("completed", "incomplete") or not isinstance(output, list):
            return None
        text = "\n".join(p["text"] for item in output if isinstance(item, dict) and item.get("type") == "message"
                         for p in (item.get("content") or []) if isinstance(p, dict)
                         and p.get("type") == "output_text" and isinstance(p.get("text"), str))
    except (httpx.HTTPError, ValueError, AttributeError, TypeError):
        return None
    # Only public paths documented in the website facts can become clickable.
    allowed = set(re.findall(r"/[a-z0-9-]+(?:/[a-z0-9-]+)*", instructions)) | {"/"}
    text = re.sub(r"\[([^\]\n]+)\]\(([^)\s]+)\)",
                  lambda m: m.group(0) if m.group(2) in allowed else m.group(1), text)
    return text.strip()[:1500] or None
