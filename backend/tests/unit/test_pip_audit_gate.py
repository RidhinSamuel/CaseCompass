"""The CI dependency-audit gate: waived findings pass, others and expired waivers fail."""
import datetime as dt
import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "pip_audit_gate", Path(__file__).parents[3] / "ci" / "pip_audit_gate.py"
)
gate = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gate)

pytestmark = pytest.mark.unit

TODAY = dt.date(2026, 12, 20)
AUDIT = {
    "dependencies": [
        {"name": "Pillow", "version": "12.3.0", "vulns": [{"id": "CVE-1", "fix_versions": ["13"]}]},
        {"name": "ok", "version": "1", "vulns": []},
    ]
}


def _waiver(expires: str, id_: str = "CVE-1") -> dict:
    return {"id": id_, "package": "pillow", "reason": "transitive", "expires": expires}


def test_unwaived_finding_fails():
    failures, _, _ = gate.evaluate(AUDIT, [], TODAY)
    assert failures == ["Pillow 12.3.0: CVE-1 (fix: 13)"]


def test_waived_finding_passes():
    failures, expired, _ = gate.evaluate(AUDIT, [_waiver("2027-01-01")], TODAY)
    assert failures == [] and expired == []


def test_expired_waiver_fails_again():
    failures, expired, _ = gate.evaluate(AUDIT, [_waiver("2026-12-19")], TODAY)
    assert len(failures) == 1 and expired == ["pillow:CVE-1"]


def test_waiver_for_other_id_does_not_cover_new_advisory():
    failures, _, stale = gate.evaluate(AUDIT, [_waiver("2027-01-01", "CVE-2")], TODAY)
    assert len(failures) == 1 and stale == ["pillow:CVE-2"]


def test_committed_waiver_file_is_complete_and_dated():
    waivers = gate.load_waivers()
    assert waivers
    for w in waivers:
        dt.date.fromisoformat(w["expires"])


def test_report_missing_the_app_dependencies_is_flagged():
    """T-A8-2: an empty report, or one of the wrong env, must not pass as 'no findings'."""
    assert gate.missing_required({"dependencies": []}) == ["fastapi", "onnxruntime"]
    skipped = {"dependencies": [{"name": "FastAPI", "skip_reason": "x"}, {"name": "onnxruntime"}]}
    assert gate.missing_required(skipped) == ["fastapi"]
    assert gate.missing_required({"dependencies": [{"name": "FastAPI"}, {"name": "onnxruntime"}]}) == []


def test_required_packages_can_be_overridden_for_the_eval_extra():
    audit = {"dependencies": [{"name": "fastapi", "version": "1", "vulns": []}]}
    assert gate.missing_required(audit, ("fastapi", "ragas")) == ["ragas"]
    assert gate.parse_required(["--require", "fastapi", "ragas"]) == ("fastapi", "ragas")
    assert gate.parse_required([]) == gate.REQUIRED


def test_eval_extra_finding_is_waived_with_reason_and_expiry():
    waivers = gate.load_waivers()
    dc = [w for w in waivers if w["package"].lower() == "diskcache"]
    assert dc, "T-A8-1: the diskcache finding from the eval extra needs a triaged waiver"
    for w in dc:
        assert w["reason"].strip() and dt.date.fromisoformat(w["expires"]) > dt.date(2026, 12, 22)
