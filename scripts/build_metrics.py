#!/usr/bin/env python3
"""Build docs/metrics/metrics.json and docs/metrics/dashboard.html.

Sources (all real, nothing estimated):
  * Agent runs: <task-notification> blocks in a Claude Code session transcript (.jsonl).
    Each block has tokens (one combined number), tool uses and wall-clock duration.
  * Orchestrator usage: the per-message `usage` of the same transcript.
  * CI runs: GitHub REST API (`gh api`), conclusion and created/updated times.

Usage:  python3 scripts/build_metrics.py --transcript PATH.jsonl [--repo OWNER/NAME]
Roles and work items come from keyword rules on the agent title (see ROLE_RULES, ITEM_RULES).
Limits: the token figure has no input/output/cache split and no price; agents that were resumed
after a rate limit show only their last report; the first run of a failed agent is not counted.
"""
import argparse, collections, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "metrics"

ROLE_RULES = [  # first match wins; matched on the lower-cased title
    ("graphify", "graph build"), ("semantic extraction", "graph build"),
    ("eval questions", "eval data"), ("architect", "architect"),
    ("retest", "tester"), ("tester", "tester"), ("tuning", "tuner"),
    ("fix", "developer"), ("dev", "developer"), ("a1b", "developer"), ("a3", "developer"),
    ("a8", "developer"), ("b1", "developer"), ("b2", "developer"), ("c1", "developer"),
    ("a6", "tuner"),
]
ITEM_RULES = [  # (substring, work item)
    ("graphify", "Graph build"), ("semantic extraction", "Graph build"),
    ("eval questions", "Eval corpus"), ("bm25", "Hybrid retrieval design"),
    ("write requirements", "Requirements and tickets"), ("batch 0", "Batch 0 hygiene"),
    ("a1 worker", "A1 worker reliability"), ("a1 tester", "A1 worker reliability"),
    ("worker reliability", "A1 worker reliability"), ("a1 fixes", "A1 worker reliability"),
    ("defects d1", "A1 worker reliability"), ("a4 prompt", "A4 prompt hardening"),
    ("a7 frontend", "A7 frontend"), ("a2 auth", "A2 auth"),
    ("t-a1b-07", "A1c retry and deep JSON"), ("a1c", "A1c retry and deep JSON"),
    ("a1b", "A1b worker edge cases"), ("flaky ci", "A8b CI flakes"),
    ("a8", "A8 CI and Docker"), ("a3 retest defects 7", "A3 documents API"),
    ("defects 7-10", "A3 documents API"), ("defects 11-13", "A3d proxy and PDF fairness"),
    ("a3d", "A3d proxy and PDF fairness"), ("a3", "A3 documents API"),
    ("b2", "B2 cases and pages"), ("b1", "B1 Redis"),
]
# Agents launched after the model policy (developers Sonnet, architect/testers Opus).
POLICY_FROM = "2026-12-20T08:00:00"


def classify(title):
    t = title.lower()
    if t.startswith(("tester", "retest")):
        role = "tester"
    elif t.startswith(("fix", "dev")):
        role = "developer"
    else:
        role = next((r for k, r in ROLE_RULES if k in t), "other")
    item = next((i for k, i in ITEM_RULES if k in t), "Other")
    return role, item


def agent_runs(transcript):
    use = re.compile(r"<subagent_tokens>(\d+)</subagent_tokens><tool_uses>(\d+)</tool_uses>"
                     r"<duration_ms>(\d+)</duration_ms>")
    seen = {}
    for line in open(transcript, errors="ignore"):
        if "<task-notification>" not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        s = json.dumps(d.get("message", d)).replace("\\n", "\n").replace('\\"', '"')
        for blk in re.findall(r"<task-notification>.*?</task-notification>", s, re.S):
            i, u = re.search(r"<task-id>(\w+)</task-id>", blk), use.search(blk)
            t = re.search(r'<summary>Agent "(.*?)"', blk, re.S)
            if i and u and t:
                seen[i.group(1)] = (t.group(1), u.groups(), d.get("timestamp", ""))
    runs = []
    for aid, (title, (tok, tools, ms), ts) in sorted(seen.items(), key=lambda kv: kv[1][2]):
        role, item = classify(title)
        model = None
        if ts >= POLICY_FROM:
            model = "opus" if role in ("architect", "tester") else "sonnet"
        runs.append(dict(id=aid, title=title, role=role, work_item=item, model=model,
                         tokens=int(tok), tool_uses=int(tools), duration_s=round(int(ms) / 1000),
                         finished_at=ts))
    return runs


def orchestrator(transcript):
    tot, seen, first, last = collections.Counter(), set(), None, None
    per_day = collections.defaultdict(collections.Counter)
    for line in open(transcript, errors="ignore"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        m = d.get("message")
        if d.get("type") != "assistant" or not isinstance(m, dict) or not m.get("usage"):
            continue
        if m.get("id") in seen:
            continue
        seen.add(m.get("id"))
        ts = d.get("timestamp", "")
        first = first or ts
        last = ts
        for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                  "cache_read_input_tokens"):
            v = m["usage"].get(k, 0) or 0
            tot[k] += v
            per_day[ts[:10]][k] += v
    return dict(turns=len(seen), first=first, last=last, totals=dict(tot),
                per_day={k: dict(v) for k, v in sorted(per_day.items())})


def ci_runs(repo):
    out = subprocess.run(
        ["gh", "api", "--paginate", f"repos/{repo}/actions/runs?per_page=100", "--jq",
         '.workflow_runs[]|[.id,.head_branch,.head_sha[0:7],.event,.conclusion,.status,'
         '.created_at,.updated_at]|@tsv'], capture_output=True, text=True, check=True).stdout
    from datetime import datetime
    def p(x): return datetime.fromisoformat(x.replace("Z", "+00:00"))
    runs = []
    for l in out.splitlines():
        i, br, sha, ev, con, st, c, u = l.split("\t")
        runs.append(dict(id=i, branch=br, sha=sha, event=ev, conclusion=con or st,
                         created_at=c, duration_s=int((p(u) - p(c)).total_seconds())))
    return sorted(runs, key=lambda r: r["created_at"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--repo", default="RidhinSamuel/CaseCompass")
    a = ap.parse_args()
    data = dict(generated_from="session transcript + GitHub Actions API",
                agents=agent_runs(a.transcript), orchestrator=orchestrator(a.transcript),
                ci=ci_runs(a.repo))
    tests = ROOT / "docs" / "metrics" / "tests_latest.json"
    data["tests_latest"] = json.loads(tests.read_text()) if tests.exists() else {}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(data, indent=1))
    tpl = (OUT / "dashboard.template.html").read_text()
    (OUT / "dashboard.html").write_text(tpl.replace("__METRICS_JSON__", json.dumps(data)))
    print(f"agents={len(data['agents'])} ci_runs={len(data['ci'])} -> {OUT}")


if __name__ == "__main__":
    sys.exit(main())
