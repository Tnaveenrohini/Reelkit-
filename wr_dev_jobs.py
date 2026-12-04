"""Owner-only handoff from WaveRise to its review-only GitHub Actions workflow."""
import os
import re
import time

import httpx
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

from wr_limits import check_rate_limits
from wr_store import STORE, StoreError

REPO = "Tnaveenrohini/Reelkit-"
WORKFLOW = "wavi-developer.yml"
ACTION_API = f"https://api.github.com/repos/{REPO}/actions"
ACTION_WEB = f"https://github.com/{REPO}/actions"
JOB_KEY = "wavi:dev:last"
JOB_TTL = 604_800
AREAS = {
    "creator-tools": ("batch", "creator tools", "bulk download", "multiple links"),
    "reel-preview": ("reel safe zone", "reel preview", "safe zone", "caption reset"),
    "guide-content": ("guides", "guide", "article", "tutorial", "గైడ్", "గైడ్లు"),
    "notice-style": ("notice", "banner colour", "banner color", "notice banner", "నోటీసు"),
    "telugu-chat": ("telugu chat", "wavi chat", "reply", "replies", "small talk", "చాట్"),
}
ALLOWED = frozenset(AREAS) | {"batch-tools"}
SENSITIVE = re.compile(
    r"(?:github_pat_|gh[pousr]_|sk-(?:proj-)?)[a-z0-9_-]{12,}|"
    r"-----BEGIN [^-\n]{1,48}PRIVATE KEY-----|"
    r"\b(?:password|api[_ -]?key|access[_ -]?token|secret|otp)\s*[:=]\s*\S+|"
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?<!\w)(?:\+91[- ]?)?\d{10}(?!\w)", re.I)


class DeveloperBrief(BaseModel):
    task: str = Field(min_length=12, max_length=1200)
    area: str = Field(default="auto", max_length=26)


def _config():
    token = os.getenv("WAVI_GITHUB_ACTIONS_TOKEN", "").strip()
    return token if token.startswith("github_pat_") and STORE.kind == "upstash" else ""


def area_for(task, requested):
    if requested in ALLOWED:
        return requested
    if requested == "auto":
        key = task.casefold()
        found = [area for area, hints in AREAS.items()
                 if any(re.search(r"(?<!\w)" + re.escape(hint) + r"(?!\w)", key) for hint in hints)]
        if len(found) == 1:
            return found[0]
    raise HTTPException(400, "Pick the most relevant Area so Wavi works on the right part of WaveRise.")


def github(method, path, token, payload=None):
    return httpx.request(method, ACTION_API + path, json=payload,
                         headers={"Authorization": f"Bearer {token}",
                                  "Accept": "application/vnd.github+json",
                                  "X-GitHub-Api-Version": "2026-03-10"},
                         timeout=9, follow_redirects=False)


STEPS = (
    ("prepare", "Fetch and verify the local coding model and runtime"),
    ("code", "Generate a review-only patch"),
    ("test", "Test the draft without credentials or network"),
    ("draft", "Attach the code proposal"),
)


def get_progress(run_id, token):
    """Read only the four known workflow steps; do not pull logs or task contents."""
    try:
        r = github("GET", f"/runs/{run_id}/jobs?filter=latest&per_page=10", token)
        if r.status_code != 200:
            return None
        jobs = r.json().get("jobs")
        draft = next((job for job in jobs if isinstance(job, dict)
                      and job.get("run_id") == run_id and job.get("name") == "draft"), None)
        if not draft or not isinstance(draft.get("steps"), list):
            return None
        steps = {step["name"]: step for step in draft["steps"] if isinstance(step, dict)
                 and isinstance(step.get("name"), str)}
        result = {}
        for phase, name in STEPS:
            step = steps.get(name)
            if step is None:
                continue
            if step.get("status") == "in_progress":
                result[phase] = "running"
            elif step.get("status") == "completed":
                conclusion = step.get("conclusion")
                result[phase] = {
                    "success": "passed", "failure": "failed", "skipped": "skipped",
                    "cancelled": "stopped", "timed_out": "failed", "action_required": "stopped",
                }.get(conclusion, "unavailable") if isinstance(conclusion, str) else "unavailable"
            elif step.get("status") in ("queued", "pending", "waiting", "requested"):
                result[phase] = "waiting"
        return result or None
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        return None


def get_last(token):
    job = STORE.get_json(JOB_KEY)
    if not isinstance(job, dict):
        return None
    i = job.get("id")
    if type(i) is int and i > 0:
        job = {**job, "url": f"{ACTION_WEB}/runs/{i}"}
        try:
            r = github("GET", f"/runs/{i}", token)
            if r.status_code != 200:
                return {**job, "state": "status-unavailable"}
            data = r.json()
            if (data.get("id") != i or data.get("head_branch") != "main"
                    or data.get("path", "").split("@")[0] != f".github/workflows/{WORKFLOW}"):
                return {**job, "state": "status-unavailable"}
            job["checked_at"] = int(time.time())
            status = data.get("status")
            if status == "completed":
                job["state"] = {
                    "success": "passed", "cancelled": "stopped", "skipped": "stopped",
                }.get(data.get("conclusion"), "failed")
            elif status == "in_progress":
                job["state"] = "running"
            else:
                job["state"] = "queued"
            if status in ("in_progress", "completed"):
                progress = get_progress(i, token)
                if progress:
                    job["progress"] = progress
            return job
        except (httpx.HTTPError, ValueError, TypeError, AttributeError):
            return {**job, "state": "status-unavailable"}
    return job if job.get("state") == "unknown" else None


def start(brief, token):
    task = brief.task.strip()
    if len(task) < 12:
        raise HTTPException(400, "Tell Wavi what should change in at least 12 characters.")
    if SENSITIVE.search(task):
        raise HTTPException(400, "Remove private details before sending this task to the public GitHub workflow.")
    area = area_for(task, brief.area)
    if not token:
        raise HTTPException(409, "Connect GitHub Actions before starting jobs from WaveRise.")
    now = int(time.time())
    if not STORE.cmd("SET", STORE.k("wavi:dev:submit-lock"), "1", "NX", "EX", 25):
        raise HTTPException(409, "A recent request is still being processed. Check the job status before sending again.")
    latest = get_last(token)
    if latest and latest.get("state") not in {"passed", "failed", "stopped"} and now - latest.get("at", now) < 1200:
        raise HTTPException(409, "A job is running or its status is unconfirmed. Check the workflow before starting another.")
    check_rate_limits(("wavi:dev:start", 5, 3600), require_shared=True)
    uncertain = {"state": "unknown", "area": area, "at": now, "url": f"{ACTION_WEB}/workflows/{WORKFLOW}"}
    # Write before the external call so a crash cannot cause an automatic duplicate run.
    STORE.set_json(JOB_KEY, uncertain, ex=1200)
    try:
        r = github("POST", f"/workflows/{WORKFLOW}/dispatches", token, {"ref": "main", "inputs": {"area": area, "task": task}})
    except httpx.HTTPError:
        return uncertain
    if r.status_code in {400, 401, 403, 404, 422, 429}:
        if latest:
            STORE.set_json(JOB_KEY, latest, ex=JOB_TTL)
        else:
            STORE.cmd("DEL", STORE.k(JOB_KEY))
        raise HTTPException(502, "GitHub did not accept the job. Check the connection, permissions and Actions settings.")
    if r.status_code != 200:
        return uncertain
    try:
        run_id = r.json().get("workflow_run_id")
    except (ValueError, AttributeError):
        return uncertain
    if type(run_id) is not int or run_id <= 0:
        return uncertain
    job = {"id": run_id, "state": "queued", "area": area, "at": now}
    try:
        STORE.set_json(JOB_KEY, job, ex=JOB_TTL)
    except StoreError:
        pass  # This response can still give the owner the confirmed public run link.
    return {**job, "url": f"{ACTION_WEB}/runs/{run_id}"}


def install(app, A):
    def authorize(request, write=False):
        session = A.require(request, write)
        if session["role"] != "owner":
            raise HTTPException(403, "Only the WaveRise owner can use Wavi Developer.")
        return session

    @app.get("/api/admin/bot/developer", include_in_schema=False)
    def status(request: Request):
        authorize(request)
        token = _config()
        try:
            job = get_last(token) if token else None
        except StoreError:
            raise HTTPException(503, "The job status store is temporarily unavailable.") from None
        return A.admin_json({"connected": bool(token), "job": job})

    @app.post("/api/admin/bot/developer", include_in_schema=False)
    def submit(brief: DeveloperBrief, request: Request):
        session = authorize(request, True)
        try:
            job = start(brief, _config())
        except StoreError:
            raise HTTPException(503, "Job status could not be saved. Check GitHub before sending another request.") from None
        A.audit(request, session["email"], "wavi_developer_request", {k: job[k] for k in ("id", "state", "area") if k in job})
        return A.admin_json({"job": job}, status=202)
