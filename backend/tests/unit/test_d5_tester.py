"""Tester D5 findings (T-D5-1 .. T-D5-6). Each is a strict xfail that turns red in CI once the
defect is fixed; then remove the marker and keep the test as a regression test."""
import json
import re
import subprocess

import pytest

import eval.common as common
from eval.guard import SplitGuardError, _head_path, check_split_allowed, write_lock
from tests.unit.test_d5_hygiene import ALLOWED, ROOT, USER_PATH

pytestmark = pytest.mark.unit


def _qid(split: str, prefix: str) -> str:
    return next(f"{prefix}{i}" for i in range(2000) if common.split_of(f"{prefix}{i}") == split)


@pytest.mark.xfail(strict=True, raises=SplitGuardError,
                   reason="T-D5-1: a legacy lock (no chain) is honoured once, then the first "
                          "write_lock adds .head and every later check refuses the legacy entry")
def test_legacy_lock_still_works_after_one_chained_run(tmp_path):
    lock = tmp_path / "l.json"
    lock.write_text(json.dumps({"v4": {"split": "test", "at": "2026-12-01T00:00:00+00:00"}}))
    write_lock("test", "v0", lock)
    check_split_allowed("test", True, "v1", lock)  # must not raise: v1 has not been run


@pytest.mark.xfail(strict=True, reason="T-D5-2: deleting only the .head file switches the guard "
                                       "to legacy mode, so a chained lock can then be edited freely")
def test_deleting_only_the_head_file_does_not_disable_the_chain(tmp_path):
    lock = tmp_path / "l.json"
    write_lock("test", "v4", lock)
    _head_path(lock).unlink()
    lock.write_text("{}")  # also drop the v4 entry
    with pytest.raises(SplitGuardError):
        check_split_allowed("test", True, "v4", lock)


@pytest.mark.xfail(strict=True, reason="T-D5-3: check happens before the run, write after it; two "
                                       "overlapping final runs of one variant both pass and the second "
                                       "write_lock silently overwrites the first entry")
def test_second_write_lock_for_the_same_variant_is_refused(tmp_path):
    lock = tmp_path / "l.json"
    check_split_allowed("test", True, "v4", lock)  # run A starts
    check_split_allowed("test", True, "v4", lock)  # run B starts, still allowed
    write_lock("test", "v4", lock)                 # A finishes
    with pytest.raises(SplitGuardError):
        write_lock("test", "v4", lock)             # B must not be able to record a second run


@pytest.mark.xfail(strict=True, raises=SplitGuardError,
                   reason="T-D5-4: write_lock writes the lock, then the head; a failure in between "
                          "leaves them inconsistent and every variant is refused")
def test_failed_head_write_does_not_leave_the_lock_inconsistent(tmp_path, monkeypatch):
    lock = tmp_path / "l.json"
    write_lock("test", "v4", lock)
    real = type(lock).write_text

    def flaky(self, *a, **k):
        if self.name.endswith(".head"):
            raise OSError("disk full")
        return real(self, *a, **k)

    monkeypatch.setattr(type(lock), "write_text", flaky)
    with pytest.raises(OSError):
        write_lock("test", "v0", lock)
    monkeypatch.setattr(type(lock), "write_text", real)
    check_split_allowed("test", True, "v1", lock)  # must not say the lock was tampered with


def _dataset_with(tmp_path, line: str):
    (tmp_path / "questions").mkdir()
    (tmp_path / "questions" / "z.jsonl").write_text(line + "\n")
    return tmp_path


def _row(qid_part: str) -> str:
    return (qid_part + ', "doc_id": "z", "question": "Q", "reference_answer": "A", '
            '"evidence": [], "type": "exact"}')


@pytest.mark.xfail(strict=True, reason="T-D5-5: the split filter uses the first raw qid match, the "
                                       "Question uses the last JSON key; a duplicate qid key returns a "
                                       "test-split question from load_questions('dev')")
def test_duplicate_qid_key_cannot_smuggle_a_test_question_into_dev(tmp_path, monkeypatch):
    dev, tst = _qid("dev", "x"), _qid("test", "y")
    monkeypatch.setattr(common, "DATASET", _dataset_with(
        tmp_path, _row(f'{{"qid": "{dev}", "qid": "{tst}"')))
    got = common.load_questions("dev")
    assert all(q.split == "dev" for q in got)


@pytest.mark.xfail(strict=True, reason="T-D5-5: a JSON-escaped qid is hashed in its escaped form, so a "
                                       "dev question is dropped from dev and shows up in test")
def test_escaped_qid_is_filtered_by_its_decoded_value(tmp_path, monkeypatch):
    qid = next(f"é{i}" for i in range(5000)
               if common.split_of(f"é{i}") == "dev"
               and common.split_of(json.dumps(f"é{i}")[1:-1]) == "test")
    esc = json.dumps(qid, ensure_ascii=True)
    monkeypatch.setattr(common, "DATASET", _dataset_with(tmp_path, _row(f'{{"qid": {esc}')))
    assert [q.qid for q in common.load_questions("dev")] == [qid]
    assert common.load_questions("test") == []


@pytest.mark.xfail(strict=True, reason="T-D5-6: the scan is case-sensitive and ignores /home/<name>/ "
                                       "and a /Users/<name> with no trailing slash")
@pytest.mark.parametrize("s", ["C:/users/bob/x", "c:\\USERS\\bob\\x", "/home/bob/.local/bin/x",
                               "/Users/bob", "file:///home/bob/repo/a.png"])
def test_user_path_pattern_flags_these(s):
    assert USER_PATH.search(s)


@pytest.mark.xfail(strict=True, reason="T-D5-6: tracked files still hold /home/<name>/ paths "
                                       "(docs/pdf-source/overview.html, docs/pdf-source/README.md)")
def test_no_tracked_file_has_a_linux_home_path():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                         capture_output=True).stdout.decode().split("\0")
    rx = re.compile(r"/home/(?!app/)[a-z][a-z0-9_-]*/")
    hits = []
    for rel in filter(None, out):
        if rel in ALLOWED or rel.startswith("docs/test-evidence/"):
            continue
        try:
            text = (ROOT / rel).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        if rel != "backend/tests/unit/test_d5_tester.py" and rx.search(text):
            hits.append(rel)
    assert hits == []
