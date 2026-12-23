"""Fail CI on pip-audit findings that are not waived in ci/pip_audit_waivers.json.

Usage (from backend/):  uv run --with pip-audit python ../ci/pip_audit_gate.py
  Eval extra:           uv run --extra eval --with pip-audit python ../ci/pip_audit_gate.py \\
                            --require fastapi onnxruntime ragas
`--require` replaces the default list of packages that must appear in the report.

Each waiver needs `id` (the advisory id pip-audit prints), `package`, `reason` and `expires`
(YYYY-MM-DD). A waiver whose date has passed is ignored, so the finding fails the build again
until someone fixes it or re-triages it. Waivers that no longer match any finding are listed
as stale (informational).
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

WAIVERS = Path(__file__).with_name("pip_audit_waivers.json")
# Direct dependencies that must appear (audited, not skipped) in the report. Guards against a
# vacuous pass when pip-audit audits the wrong environment (e.g. only its own tool env).
REQUIRED = ("fastapi", "onnxruntime")


def parse_required(argv: list[str]) -> tuple[str, ...]:
    """Packages that must be audited: the names after `--require`, or REQUIRED."""
    if "--require" in argv:
        return tuple(a.lower() for a in argv[argv.index("--require") + 1 :])
    return REQUIRED


def load_waivers(path: Path = WAIVERS) -> list[dict]:
    waivers = json.loads(path.read_text())["waivers"]
    for w in waivers:
        missing = {"id", "package", "reason", "expires"} - w.keys()
        if missing or not str(w["reason"]).strip():
            raise ValueError(f"waiver {w.get('id')!r} is missing {sorted(missing) or 'reason'}")
    return waivers


def evaluate(
    audit: dict, waivers: list[dict], today: dt.date
) -> tuple[list[str], list[str], list[str]]:
    """Return (failures, expired_waivers, stale_waivers) for a pip-audit JSON report."""
    active = {
        (w["package"].lower(), w["id"])
        for w in waivers
        if dt.date.fromisoformat(w["expires"]) >= today
    }
    expired = {
        (w["package"].lower(), w["id"])
        for w in waivers
        if dt.date.fromisoformat(w["expires"]) < today
    }
    seen: set[tuple[str, str]] = set()
    failures: list[str] = []
    for dep in audit.get("dependencies", []):
        name = dep["name"].lower()
        for vuln in dep.get("vulns", []):
            key = (name, vuln["id"])
            seen.add(key)
            if key not in active:
                fix = ", ".join(vuln.get("fix_versions") or []) or "none yet"
                failures.append(f"{dep['name']} {dep['version']}: {vuln['id']} (fix: {fix})")
    expired_hit = sorted(f"{p}:{i}" for p, i in expired & seen)
    stale = sorted(f"{p}:{i}" for p, i in (active | expired) - seen)
    return failures, expired_hit, stale


def missing_required(audit: dict, required: tuple[str, ...] = REQUIRED) -> list[str]:
    """Names in `required` that the report did not audit (absent, or skipped by pip-audit)."""
    audited = {
        d["name"].lower() for d in audit.get("dependencies", []) if "skip_reason" not in d
    }
    return [r for r in required if r not in audited]


def main(argv: list[str] | None = None) -> int:
    proc = subprocess.run(
        ["pip-audit", "--format", "json", "--progress-spinner", "off"],
        capture_output=True,
        text=True,
    )
    try:
        audit = json.loads(proc.stdout)
    except json.JSONDecodeError:
        print("pip-audit produced no JSON:", proc.stderr, file=sys.stderr)
        return 2
    missing = missing_required(audit, parse_required(sys.argv[1:] if argv is None else argv))
    if missing:
        print(f"pip-audit did not audit {missing}: wrong environment?", file=sys.stderr)
        return 2
    failures, expired, stale = evaluate(audit, load_waivers(), dt.date.today())
    if stale:
        print(f"note: {len(stale)} waiver(s) match no current finding (remove them): {stale}")
    if expired:
        print(f"expired waivers still needed: {expired}")
    for line in failures:
        print("UN-WAIVED:", line)
    print(f"pip-audit: {len(failures)} un-waived finding(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
