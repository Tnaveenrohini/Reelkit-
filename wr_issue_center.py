"""Owner-only issue triage and verified Wavi workflow history.

No credentials, log bodies, workflow dispatch or rollback mutation leave this endpoint.
"""
from concurrent.futures import ThreadPoolExecutor
import httpx
from fastapi import HTTPException
from wr_store import STORE

REPO = "Tnaveenrohini/Reelkit-"
WEB = "https://github.com/" + REPO
API = "https://api.github.com/repos/" + REPO + "/actions"
# Confirmed public workflow records. Keep separate from live workflow status.
VERIFIED = (
    {"run_id": 51128318808, "title": "Firefox event target compatibility", "commit": "1a339dec0fb56efee8d38bb487506cb33ea02fff", "tests": "243 passed", "deployment": "Live asset verified", "day": "22 Dec 2026"},
    {"run_id": 51120476653, "title": "Admin reply confirmation", "commit": "a827b640d80c5c092bd2824a3d6dee277d22d7fc", "tests": "Regression checks passed", "deployment": "Live panel verified", "day": "22 Dec 2026"},
)

def category(row):
    import wr_repair
    plan = wr_repair.plan(row)
    label = plan["category"]
    if label == "External source limitation":
        bucket = "external"
    elif label == "Browser/client integration":
        bucket = "browser"
    elif row.get("source") == "visitor":
        bucket = "visitor"
    elif label == "Needs review":
        bucket = "unknown"
    else:
        bucket = "website"
    return {"bucket": bucket, "category": label, "instruction": plan["instruction"], "draftable": plan["draftable"]}

def _get(path):
    # Reuse the configured GitHub Actions read access, if already connected.
    # No new token, raw logs, visitor data or workflow mutation.
    import wr_dev_jobs
    token = wr_dev_jobs._config()
    if token:
        r = wr_dev_jobs.github("GET", path, token)
    else:
        r = httpx.get(API + path, timeout=9, follow_redirects=False, headers={"Accept":"application/vnd.github+json","User-Agent":"WaveRise-Repair-History"})
    if r.status_code != 200:
        raise ValueError("Workflow status unavailable")
    return r.json()

def _status(step):
    if not isinstance(step, dict):
        return "Unavailable"
    if step.get("status") != "completed":
        return "Running" if step.get("status") == "in_progress" else "Waiting"
    return {"success":"Passed","skipped":"Skipped","failure":"Failed","cancelled":"Cancelled","timed_out":"Timed out"}.get(step.get("conclusion"),"Unavailable")

def _run(row):
    rid = row.get("id")
    if type(rid) is not int or rid <= 0 or row.get("head_branch") != "main" or row.get("path","").split("@")[0] != ".github/workflows/wavi-safe-repair.yml":
        return None
    try:
        jobs = _get(f"/runs/{rid}/jobs?filter=latest&per_page=10").get("jobs",[])
        jobs = {j.get("name"):j for j in jobs if isinstance(j,dict) and j.get("run_id") == rid}
        test = _status(jobs.get("test-recipe"))
        publish = _status(jobs.get("publish-reviewed-recipe"))
    except (httpx.HTTPError,ValueError,TypeError,AttributeError):
        test = publish = "Unavailable"
    return {"id":rid,"date":str(row.get("created_at",""))[:10],"tests":test,"publication":"Committed" if publish=="Passed" else ("No patch published" if publish=="Skipped" else publish),"url":f"{WEB}/actions/runs/{rid}","deployment":"Check deployment separately"}

def history():
    saved = [{**r,"run_url":f"{WEB}/actions/runs/{r['run_id']}","commit_url":f"{WEB}/commit/{r['commit']}"} for r in VERIFIED]
    try:
        raw = _get("/workflows/wavi-safe-repair.yml/runs?branch=main&per_page=6").get("workflow_runs",[])
        if not isinstance(raw,list):
            raise ValueError("Workflow list unavailable")
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows = [r for r in pool.map(_run,[x for x in raw[:6] if isinstance(x,dict)]) if r]
        return {"available":True,"runs":rows,"verified":saved}
    except (httpx.HTTPError,ValueError,TypeError,AttributeError):
        return {"available":False,"runs":[],"verified":saved}

def install(app,A):
    from fastapi import Request
    @app.get("/api/admin/bot/repair/history",include_in_schema=False)
    def repair_history(request:Request):
        s=A.require(request)
        if s["role"]!="owner":
            raise HTTPException(403,"Only the owner can see Wavi repair history.")
        A.rate_limit("wavi-repair-history",12,60)
        return A.admin_json(history())
