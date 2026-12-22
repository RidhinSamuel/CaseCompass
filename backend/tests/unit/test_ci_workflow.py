"""CC-100: the CI workflow keeps the jobs the acceptance criteria require (guards against
someone deleting a job or the schedule)."""
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
CI = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
TRIGGERS = CI.get("on", CI.get(True))  # PyYAML reads the bare key `on` as True


def _steps_text(job: str) -> str:
    return "\n".join(str(s.get("run", "")) + str(s.get("uses", "")) for s in CI["jobs"][job]["steps"])


def test_runs_on_push_pull_request_and_weekly_schedule():
    assert "push" in TRIGGERS and "pull_request" in TRIGGERS
    crons = [s["cron"] for s in TRIGGERS["schedule"]]
    assert crons and all(len(c.split()) == 5 for c in crons)
    assert "workflow_dispatch" in TRIGGERS


def test_backend_fast_runs_on_python_311_and_313():
    job = CI["jobs"]["backend-fast"]
    assert job["strategy"]["matrix"]["python-version"] == ["3.11", "3.13"]
    assert job["strategy"]["fail-fast"] is False
    assert "matrix.python-version" in _steps_text("backend-fast")


def test_coverage_gate_and_audit_run_once_not_per_python_version():
    # The coverage threshold is measured on 3.11; 3.13 runs the same tests without it.
    text = _steps_text("backend-fast")
    assert "--cov-fail-under=89" in text
    for step in CI["jobs"]["backend-fast"]["steps"]:
        if "pip_audit_gate" in str(step.get("run", "")):
            assert "3.11" in str(step.get("if", "")) or "matrix" in str(step.get("if", ""))


def test_dependency_audit_covers_the_eval_extra():
    text = "\n".join(_steps_text(j) for j in CI["jobs"])
    assert "--extra eval" in text and "pip_audit_gate.py" in text and "ragas" in text


def test_alembic_upgrade_downgrade_roundtrip_is_checked():
    text = _steps_text("backend-functional")
    assert "alembic upgrade head" in text
    assert "alembic downgrade base" in text
    assert text.index("downgrade base") > text.index("upgrade head")
    assert text.count("alembic upgrade head") >= 2  # up, down, up again


def test_rabbitmq_job_runs_the_contract_test_against_a_real_broker():
    job = CI["jobs"]["rabbitmq-integration"]
    image = job["services"]["rabbitmq"]["image"]
    assert image.startswith("rabbitmq:")
    assert "RABBITMQ_TEST_URL" in str(job["env"])
    assert "tests/integration/test_rabbitmq_real.py" in _steps_text("rabbitmq-integration")


def test_scheduled_runs_do_not_publish_or_need_secrets():
    assert CI["permissions"] == {"contents": "read"}


def test_eval_smoke_job_runs_the_cli_on_three_dev_documents_only():
    """CC-100/CC-111: the eval harness smoke is a CI job and never reads the test split."""
    job = CI["jobs"]["eval-smoke"]
    text = _steps_text("eval-smoke")
    assert "-m eval.ingest" in text and "-m eval.run" in text
    assert "--split dev" in text and "--split test" not in text and "--split all" not in text
    assert "--final" not in text
    assert len(job["env"]["EVAL_DOCS"].split(",")) == 3
    assert "eval_smoke_check.py" in text
    assert "actions/cache" in text  # the embedding model is not downloaded on every run


def test_every_action_is_pinned_by_full_commit_sha():
    """T-A8-3: a moving tag (`@v4`) can be re-pointed; a 40-character SHA cannot."""
    import re

    uses = [s["uses"] for job in CI["jobs"].values() for s in job["steps"] if "uses" in s]
    assert uses
    bad = [u for u in uses if not re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u)]
    assert bad == []


def test_lint_step_covers_alembic_and_ci_helpers():
    """N6: the migrations and ci/ helpers are linted so they cannot rot."""
    text = _steps_text("backend-fast")
    assert "ruff check app tests eval alembic ../ci" in text
