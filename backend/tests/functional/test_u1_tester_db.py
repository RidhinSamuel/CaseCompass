"""Independent tester, batch U1, real Postgres: T-U1-3. A dev-split run with `--out` naming a
committed final-run file overwrites it."""
import contextlib
import json
import os

import pytest

from tests.functional.test_eval_smoke_db import DOCS, harness  # noqa: F401  (fixture)

pytestmark = [
    pytest.mark.functional,
    pytest.mark.skipif(os.getenv("RUN_FUNCTIONAL_TESTS") != "1",
                       reason="Set RUN_FUNCTIONAL_TESTS=1 with a live Postgres to run."),
]


@pytest.mark.xfail(strict=True, reason="T-U1-3: --out silently overwrites a final-run result file")
def test_dev_run_does_not_overwrite_a_final_run_result_file(harness, tmp_path):  # noqa: F811
    ingest, run = harness
    ingest.main(["--docs", DOCS])
    final_file = tmp_path / "v3.json"
    final_file.write_text(json.dumps({"variant": "v3", "split": "all", "marker": "final-run"}))
    with contextlib.suppress(SystemExit):  # refusing is the expected behaviour
        run.main(["--variant", "v3", "--split", "dev", "--docs", DOCS, "--out", "v3.json"])
    assert json.loads(final_file.read_text()).get("marker") == "final-run"
