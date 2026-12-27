#!/usr/bin/env python3
"""
Kai 9000 — Operations & Site Manager: live reality auditor.

Rule 1 of the Kai operating contract: never claim something works from
memory. Every audit below measures the real thing:

  * Site routes on barmx.com are probed over HTTP with redirects disabled,
    so the real status code and the real Location header are recorded and
    compared against the published contract.
  * YouTube / automation pipelines are judged from their latest actual run
    in GitHub Actions, and failing runs are forensically scanned for the
    known signatures (Cloudflare 1010, missing OAuth scope, quota, 429).

Output: public/ops/last-audit.json (same origin as the Kai console, so the
console can render verified reality instead of assumptions).

Exit code: 0 when every check passes, 1 when any check drifts.
"""

from __future__ import annotations

import json
import os
import random
import string
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

SITE_BASE = "https://barmx.com"
REPORT_PATH = os.path.join("public", "ops", "last-audit.json")
GH_REPO = os.environ.get("GITHUB_REPOSITORY", "abdulrahmanalrefaiy/jigger")
GH_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

# A normal User-Agent matters: Cloudflare answers the default python-urllib
# agent with "403 error code: 1010" before the request reaches the origin.
UA = "Kai-Ops-Auditor/1.0 (+https://barmx.com)"

# --- Rule 1: the published site contract ---------------------------------
# status: exact HTTP status expected.
# redirect_host: where the Location header must point (host only).
ROUTE_CONTRACT = [
    {"path": "/", "expect_status": 200, "redirect_host": None,
     "label": "الصفحة الرئيسية"},
    {"path": "/store", "expect_status": 302, "redirect_host": "www.getly.store",
     "label": "متجر Getly — Zero Capital"},
    {"path": "/ringfoods", "expect_status": 302, "redirect_host": "www.ringfoods.com",
     "label": "Ring Foods"},
]

# Pipelines whose health the site + channels depend on.
PIPELINES = [
    ("barmx-jigger-reels.yml", "BarMX JIGGER — Auto Reels & YouTube Shorts"),
    ("gaming-longform.yml", "Refaiy Gaming — Long-Form Video"),
    ("athar-shorts.yml", "Athar — Arabic Shorts"),
    ("latte-art-shorts.yml", "BarMX Latte Art Shorts"),
    ("athar-daily-story.yml", "Athar — Daily Story"),
]

# Signatures that explain a failure without guesswork.
ERROR_SIGNATURES = [
    ("error code: 1010", "Cloudflare حجب الطلب (User-Agent مفقود)"),
    ("insufficientPermissions", "توكن YouTube ناقص صلاحية (OAuth scope)"),
    ("invalid_grant", "توكن OAuth منتهي أو مُلغى"),
    ("quotaExceeded", "تجاوز حصة YouTube API"),
    ("exceeded your current quota", "تجاوز حصة YouTube API"),
    ("HTTP 429", "تجاوز حد الطلبات (rate limit)"),
    ("json_validate_failed", "موديل Groq رجّع JSON فاضي"),
    ("All Groq models failed", "كل موديلات Groq فشلت"),
]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Return the 3xx itself instead of following it."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def probe(path: str) -> dict:
    url = SITE_BASE + path
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    try:
        with _OPENER.open(req, timeout=25) as resp:
            return {"status": resp.status, "location": resp.headers.get("Location") or ""}
    except urllib.error.HTTPError as err:
        # 3xx/4xx/5xx all land here because redirects are not followed.
        return {"status": err.code, "location": err.headers.get("Location") or ""}
    except Exception as err:  # network, DNS, TLS
        return {"status": 0, "location": "", "error": str(err)[:160]}


def host_of(location: str) -> str:
    if not location:
        return ""
    if location.startswith("http://") or location.startswith("https://"):
        return location.split("//", 1)[1].split("/", 1)[0]
    return location.split("/", 1)[0]


def audit_site() -> dict:
    rows = []
    for rule in ROUTE_CONTRACT:
        got = probe(rule["path"])
        actual_host = host_of(got["location"])
        status_ok = got["status"] == rule["expect_status"]
        host_ok = (rule["redirect_host"] is None) or (actual_host == rule["redirect_host"])
        rows.append({
            "path": rule["path"],
            "label": rule["label"],
            "expected_status": rule["expect_status"],
            "actual_status": got["status"],
            "expected_host": rule["redirect_host"],
            "actual_host": actual_host,
            "location": got["location"],
            "error": got.get("error", ""),
            "pass": bool(status_ok and host_ok),
        })

    # A random path must be a real 404, never an SPA 200 fallback.
    junk = "/kai-audit-" + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
    got = probe(junk)
    rows.append({
        "path": junk,
        "label": "رابط غير موجود (يجب 404 حقيقي)",
        "expected_status": 404,
        "actual_status": got["status"],
        "expected_host": None,
        "actual_host": host_of(got["location"]),
        "location": got["location"],
        "error": got.get("error", ""),
        "pass": got["status"] == 404,
    })

    return {
        "base": SITE_BASE,
        "routes": rows,
        "pass": all(r["pass"] for r in rows),
    }


def gh(path: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + GH_TOKEN,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": UA,
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def latest_run(workflow_file: str) -> dict | None:
    data = gh(f"/repos/{GH_REPO}/actions/workflows/{workflow_file}/runs?per_page=1")
    runs = data.get("workflow_runs") or []
    return runs[0] if runs else None


def _fetch_text(url: str) -> str:
    """Download plain text, following the 302 to storage without the token."""
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + GH_TOKEN, "User-Agent": UA})
    try:
        with _OPENER.open(req, timeout=60) as resp:
            signed = resp.headers.get("Location") or ""
    except urllib.error.HTTPError as err:
        signed = err.headers.get("Location") or ""
    target = signed or url
    dl = urllib.request.Request(target, headers={"User-Agent": UA})
    with urllib.request.urlopen(dl, timeout=90) as resp:
        return resp.read().decode("utf-8", errors="replace")


def scan_logs(run_id: int) -> list[dict]:
    """Scan the logs of the failed jobs of a run for signatures we know.

    The run-level endpoint returns a ZIP archive, so the text logs are read
    per job instead (that endpoint returns plain text).
    """
    if not GH_TOKEN:
        return []
    try:
        jobs = gh(f"/repos/{GH_REPO}/actions/runs/{run_id}/jobs").get("jobs") or []
    except Exception:
        return []

    failed = [j for j in jobs if str(j.get("conclusion")) == "failure"] or jobs
    blob = ""
    for job in failed:
        try:
            blob += _fetch_text(f"https://api.github.com/repos/{GH_REPO}/actions/jobs/{job['id']}/logs")
        except Exception:
            continue

    hits = []
    for needle, meaning in ERROR_SIGNATURES:
        if needle in blob:
            hits.append({"signature": needle, "meaning": meaning})
    return hits


def audit_pipelines() -> dict:
    rows = []
    for workflow_file, display in PIPELINES:
        try:
            run = latest_run(workflow_file)
        except Exception as err:
            rows.append({
                "workflow": workflow_file, "name": display,
                "conclusion": "unknown", "error": str(err)[:160],
                "pass": False, "signals": [],
            })
            continue
        if not run:
            rows.append({
                "workflow": workflow_file, "name": display,
                "conclusion": "no-runs", "pass": True, "signals": [],
            })
            continue
        conclusion = str(run.get("conclusion") or run.get("status") or "")
        signals = scan_logs(int(run["id"])) if conclusion == "failure" else []
        rows.append({
            "workflow": workflow_file,
            "name": display,
            "run_id": run.get("id"),
            "run_number": run.get("run_number"),
            "conclusion": conclusion,
            "created_at": run.get("created_at"),
            "url": run.get("html_url"),
            "signals": signals,
            "pass": conclusion == "success",
        })
    return {"pipelines": rows, "pass": all(r["pass"] for r in rows)}


def main() -> int:
    site = audit_site()
    pipelines = audit_pipelines()

    blockers = []
    for r in site["routes"]:
        if not r["pass"]:
            blockers.append(
                f"المسار {r['path']} رجّع {r['actual_status']} بدل {r['expected_status']}"
            )
    for p in pipelines["pipelines"]:
        if not p["pass"]:
            detail = ", ".join(s["meaning"] for s in p["signals"]) or p["conclusion"]
            blockers.append(f"{p['name']}: {detail}")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repo": GH_REPO,
        "site": site,
        "automation": pipelines,
        "verdict": "pass" if (site["pass"] and pipelines["pass"]) else "fail",
        "blockers": blockers,
    }

    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    print(f"verdict: {report['verdict']}")
    for r in site["routes"]:
        mark = "PASS" if r["pass"] else "FAIL"
        print(f"  [{mark}] {r['path']} -> {r['actual_status']} (expected {r['expected_status']})")
    for p in pipelines["pipelines"]:
        mark = "PASS" if p["pass"] else "FAIL"
        print(f"  [{mark}] {p['workflow']} -> {p['conclusion']}")
    for b in blockers:
        print("  blocker:", b)

    return 0 if report["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
