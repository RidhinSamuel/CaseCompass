"""Protects the held-out test split.

Tuning may only look at the `dev` split. Running on `test` (or `all`, which
includes it) needs the explicit `--final` flag, and each such run is recorded
in a lock file: a variant that already has an entry is refused a second time.
That is how "one final test-split run" (CC-115) is enforced by the tool and not
just by agreement. The lock is per variant so the final measurement can cover
both the tuned pipeline (`v4`) and the unchanged baseline (`v0`) once each.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from eval.common import RESULTS

LOCK_PATH = RESULTS / "final_run.lock.json"


class SplitGuardError(SystemExit):
    """A run was refused (SystemExit, so the CLI prints the message and exits non-zero)."""


def _locked(lock_path: Path) -> dict:
    return json.loads(lock_path.read_text()) if lock_path.exists() else {}


def check_split_allowed(split: str, final: bool, variant: str,
                        lock_path: Path = LOCK_PATH) -> None:
    """Refuse test/all runs unless `final`, and refuse a second final run of a variant."""
    if split == "dev":
        if final:
            raise SplitGuardError("--final only applies to --split test or all")
        return
    if not final:
        raise SplitGuardError(
            f"--split {split} reads the held-out test split. Tuning must use --split dev. "
            "The single final measurement needs the explicit --final flag.")
    done = _locked(lock_path).get(variant)
    if done:
        raise SplitGuardError(
            f"{lock_path.name}: the final test-split run of {variant} was already done "
            f"({done}). A second run is refused.")


def write_lock(split: str, variant: str, lock_path: Path = LOCK_PATH) -> None:
    data = _locked(lock_path)
    data[variant] = {"split": split, "at": datetime.now(UTC).isoformat(timespec="seconds")}
    lock_path.write_text(json.dumps(data, indent=1) + "\n")
