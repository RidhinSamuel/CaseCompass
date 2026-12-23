"""Protects the held-out test split.

Tuning may only look at the `dev` split. Running on `test` (or `all`, which
includes it) needs the explicit `--final` flag, and each such run is recorded
in a lock file: a variant that already has an entry is refused a second time.
That is how "one final test-split run" (CC-115) is enforced by the tool and not
just by agreement. The lock is per variant so the final measurement can cover
both the tuned pipeline (`v4`) and the unchanged baseline (`v0`) once each.

The lock is a plain JSON file next to a small `.head` file (and a `.flock` file that
serialises writers and holds the word "recorded" after the first successful write). Each entry carries a
hash-chain link and `.head` holds the last link and the entry count, so a deleted
lock, an edited or removed entry and corrupt JSON all stop the run with a clear
message (T-A6-2). This is tamper-evident, not tamper-proof: someone who edits
both files consistently can still reset it. It protects against mistakes and
casual edits; commit both files after the final run so git shows any change.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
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


def _atomic_write(path: Path, text: str) -> None:
    """Write via a temp file and `os.replace`, so a reader or a crash never sees half a file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def _marker(lock_path: Path) -> Path:
    """`<lock>.flock`: the file the exclusive lock is taken on. After a successful write it
    also holds the word "recorded", which survives deleting `.head` and emptying the lock."""
    return lock_path.with_name(lock_path.name + ".flock")


def _recorded(lock_path: Path) -> bool:
    m = _marker(lock_path)
    return m.exists() and m.read_text().strip() == "recorded"


def _chain_of(data: dict) -> tuple[str, bool]:
    """(last link, ok): ok is False if any entry's link does not match its content."""
    prev = ""
    for variant, entry in data.items():
        if not isinstance(entry, dict) or entry.get("chain") != _link(prev, variant, entry):
            return prev, False
        prev = entry["chain"]
    return prev, True


def _locked(lock_path: Path) -> dict:
    """Read and verify the lock. Fails closed (SplitGuardError) on anything odd.

    * a missing lock is fine only if no `.head` file exists either; a `.head` file
      without a lock means the lock was deleted;
    * invalid JSON or a non-object is "corrupt";
    * a lock with chained entries but no `.head` file is refused (deleting only the
      head must not switch the check off, T-D5-2);
    * entries carry a hash-chain link; the chain and `.head` (last link plus entry
      count) must agree, so an edited, removed or reordered entry is caught;
    * a lock with exactly one valid chained entry, no `.head` and a marker that never got
      "recorded" is the interrupted FIRST write (T-R2-1): accepted, repaired by the next write;
    * `.head` exactly one entry behind a correctly chained lock is an interrupted
      write (the lock is replaced first, then the head): it is accepted and the next
      `write_lock` repairs it (T-D5-4);
    * a legacy lock (no entry has a chain, no `.head`) is honoured as before; the
      first `write_lock` re-chains its entries (T-D5-1).
    """
    head = _head_path(lock_path)
    if not lock_path.exists():
        if head.exists() or _recorded(lock_path):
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
    chained = any(isinstance(e, dict) and "chain" in e for e in data.values())
    if not head.exists():
        if chained and len(data) == 1 and not _recorded(lock_path) and _chain_of(data)[1]:
            # The very first write_lock replaced the lock but died before `.head` (T-R2-1):
            # the marker never got "recorded", the single entry's chain is valid. Accept it;
            # the next write_lock writes the head.
            return data
        if chained:
            raise SplitGuardError(
                f"{lock_path.name} has hash-chained entries but {head.name} is missing. "
                "Restore it from version control.")
        if not chained and _recorded(lock_path):
            raise SplitGuardError(
                f"{lock_path.name} has no chained entries and {head.name} is missing, but a run was "
                "recorded before: the guard files were tampered with. Restore them from "
                "version control.")
        return data  # legacy lock
    _verify_chain(lock_path, data, head)
    return data


def _verify_chain(lock_path: Path, data: dict, head: Path) -> None:
    try:
        expected = json.loads(head.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SplitGuardError(f"{head.name} is corrupt ({exc}).") from exc
    last, ok = _chain_of(data)
    if not ok:
        raise SplitGuardError(
            f"{lock_path.name} does not match {head.name}: an entry was edited or the "
            "lock was tampered with.")
    if expected == {"head": last, "count": len(data)}:
        return
    if data:
        behind_last, behind_ok = _chain_of(dict(list(data.items())[:-1]))
        if behind_ok and expected == {"head": behind_last, "count": len(data) - 1}:
            return  # interrupted write: lock is one entry ahead of the head (not tampering)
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
    """Record a final run. Refuses a variant that is already recorded.

    Check and write happen under an exclusive `flock` on `<lock>.flock`, so two
    overlapping final runs of one variant cannot both be recorded: the second one
    gets a SplitGuardError. Note what that cannot do: the check in
    `check_split_allowed` happens before the long run, so two overlapping runs can
    both start and both write results; only one is recorded. A crash after the
    results are written but before this call leaves no entry, so the variant could
    be run again; check `git status` for results files before a re-run.
    Legacy entries (no chain) are re-chained here, from their own recorded fields.
    The lock file is replaced first, then `.head`, each atomically.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(_marker(lock_path), "a+") as guard_file:
        fcntl.flock(guard_file, fcntl.LOCK_EX)
        data = _locked(lock_path)
        if variant in data:
            raise SplitGuardError(
                f"{lock_path.name}: the final test-split run of {variant} is already "
                "recorded. A second run is refused.")
        prev = ""
        for name, entry in list(data.items()):
            entry = dict(entry) if isinstance(entry, dict) else {}
            entry["chain"] = prev = _link(prev, name, entry)
            data[name] = entry
        entry = {"split": split, "at": datetime.now(UTC).isoformat(timespec="seconds")}
        entry["chain"] = _link(prev, variant, entry)
        data[variant] = entry
        _atomic_write(lock_path, json.dumps(data, indent=1) + "\n")
        _atomic_write(_head_path(lock_path),
                      json.dumps({"head": entry["chain"], "count": len(data)}) + "\n")
        guard_file.seek(0)
        guard_file.truncate()
        guard_file.write("recorded\n")
        guard_file.flush()
