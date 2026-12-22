"""Protects the held-out test split.

Tuning may only look at the `dev` split. Running on `test` (or `all`, which
includes it) needs the explicit `--final` flag, and each such run is recorded
in a lock file: a variant that already has an entry is refused a second time.
That is how "one final test-split run" (CC-115) is enforced by the tool and not
just by agreement. The lock is per variant so the final measurement can cover
both the tuned pipeline (`v4`) and the unchanged baseline (`v0`) once each.

The lock is a plain JSON file next to a small `.head` file. Each entry carries a
hash-chain link and `.head` holds the last link and the entry count, so a deleted
lock, an edited or removed entry and corrupt JSON all stop the run with a clear
message (T-A6-2). This is tamper-evident, not tamper-proof: someone who edits
both files consistently can still reset it. It protects against mistakes and
casual edits; commit both files after the final run so git shows any change.
"""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from eval.common import RESULTS

LOCK_PATH = RESULTS / "final_run.lock.json"


class SplitGuardError(SystemExit):
    """A run was refused (SystemExit, so the CLI prints the message and exits non-zero)."""


def _head_path(lock_path: Path) -> Path:
    return lock_path.with_name(lock_path.name + ".head")


def _link(prev: str, variant: str, entry: dict) -> str:
    payload = f"{prev}|{variant}|{entry.get('split')}|{entry.get('at')}"
    return hashlib.sha256(payload.encode()).hexdigest()


def _locked(lock_path: Path) -> dict:
    """Read and verify the lock. Fails closed (SplitGuardError) on anything odd.

    * a missing lock is fine only if no `.head` file exists either; a `.head` file
      without a lock means the lock was deleted;
    * invalid JSON or a non-object is "corrupt";
    * entries written by `write_lock` carry a hash-chain link; the chain and the
      `.head` file (last link plus entry count) must agree, so an edited, removed
      or reordered entry is caught. Legacy entries with no chain are accepted only
      while no `.head` file exists.
    """
    head = _head_path(lock_path)
    if not lock_path.exists():
        if head.exists():
            raise SplitGuardError(
                f"{lock_path.name} was deleted (its {head.name} file still exists). "
                "Restore it from version control; the final test-split run cannot be "
                "judged without it.")
        return {}
    try:
        data = json.loads(lock_path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SplitGuardError(
            f"{lock_path.name} is corrupt ({exc}). Refusing to continue: restore it from "
            "version control instead of deleting it.") from exc
    if not isinstance(data, dict):
        raise SplitGuardError(f"{lock_path.name} is corrupt: expected a JSON object.")
    if head.exists():
        _verify_chain(lock_path, data, head)
    return data


def _verify_chain(lock_path: Path, data: dict, head: Path) -> None:
    try:
        expected_head = json.loads(head.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SplitGuardError(f"{head.name} is corrupt ({exc}).") from exc
    prev = ""
    for variant, entry in data.items():
        if not isinstance(entry, dict) or "chain" not in entry \
                or entry["chain"] != _link(prev, variant, entry):
            raise SplitGuardError(
                f"{lock_path.name} does not match {head.name}: entry {variant!r} was "
                "edited or the lock was tampered with.")
        prev = entry["chain"]
    if expected_head != {"head": prev, "count": len(data)}:
        raise SplitGuardError(
            f"{lock_path.name} does not match {head.name}: an entry was removed or added.")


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
    data = _locked(lock_path)
    if variant in data:  # presence, not truthiness: `{"v4": {}}` is still a recorded run
        raise SplitGuardError(
            f"{lock_path.name}: the final test-split run of {variant} was already done "
            f"({data[variant]}). A second run is refused.")


def write_lock(split: str, variant: str, lock_path: Path = LOCK_PATH) -> None:
    data = _locked(lock_path)
    prev = list(data.values())[-1].get("chain", "") if data and isinstance(
        list(data.values())[-1], dict) else ""
    entry = {"split": split, "at": datetime.now(UTC).isoformat(timespec="seconds")}
    entry["chain"] = _link(prev, variant, entry)
    data[variant] = entry
    lock_path.write_text(json.dumps(data, indent=1) + "\n")
    _head_path(lock_path).write_text(
        json.dumps({"head": entry["chain"], "count": len(data)}) + "\n")
