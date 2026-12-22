"""Tester D5 findings (T-D5-1 .. T-D5-6), now regression tests (the xfail markers were removed
when the defects were fixed)."""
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


def test_legacy_lock_still_works_after_one_chained_run(tmp_path):
    lock = tmp_path / "l.json"
    lock.write_text(json.dumps({"v4": {"split": "test", "at": "2026-12-01T00:00:00+00:00"}}))
    write_lock("test", "v0", lock)
    check_split_allowed("test", True, "v1", lock)  # must not raise: v1 has not been run


def test_deleting_only_the_head_file_does_not_disable_the_chain(tmp_path):
    lock = tmp_path / "l.json"
    write_lock("test", "v4", lock)
    _head_path(lock).unlink()
    lock.write_text("{}")  # also drop the v4 entry
    with pytest.raises(SplitGuardError):
        check_split_allowed("test", True, "v4", lock)


def test_second_write_lock_for_the_same_variant_is_refused(tmp_path):
    lock = tmp_path / "l.json"
    check_split_allowed("test", True, "v4", lock)  # run A starts
    check_split_allowed("test", True, "v4", lock)  # run B starts, still allowed
    write_lock("test", "v4", lock)                 # A finishes
    with pytest.raises(SplitGuardError):
        write_lock("test", "v4", lock)             # B must not be able to record a second run


def test_failed_head_write_does_not_leave_the_lock_inconsistent(tmp_path, monkeypatch):
    import eval.guard as guard

    lock = tmp_path / "l.json"
    write_lock("test", "v4", lock)
    real = guard.os.replace

    def flaky(src, dst):
        if str(dst).endswith(".head"):
            raise OSError("disk full")
        return real(src, dst)

    monkeypatch.setattr(guard.os, "replace", flaky)
    with pytest.raises(OSError):
        write_lock("test", "v0", lock)
    monkeypatch.setattr(guard.os, "replace", real)
    check_split_allowed("test", True, "v1", lock)  # recoverable: not reported as tampering
    with pytest.raises(SplitGuardError, match="already done"):
        check_split_allowed("test", True, "v0", lock)  # the recorded run still counts
    write_lock("test", "v1", lock)  # the next write repairs .head
    check_split_allowed("test", True, "v2", lock)


def _dataset_with(tmp_path, line: str):
    (tmp_path / "questions").mkdir()
    (tmp_path / "questions" / "z.jsonl").write_text(line + "\n")
    return tmp_path


def _row(qid_part: str) -> str:
    return (qid_part + ', "doc_id": "z", "question": "Q", "reference_answer": "A", '
            '"evidence": [], "type": "exact"}')


def test_duplicate_qid_key_cannot_smuggle_a_test_question_into_dev(tmp_path, monkeypatch):
    dev, tst = _qid("dev", "x"), _qid("test", "y")
    monkeypatch.setattr(common, "DATASET", _dataset_with(
        tmp_path, _row(f'{{"qid": "{dev}", "qid": "{tst}"')))
    with pytest.raises(ValueError, match="qid"):
        common.load_questions("dev")


def test_escaped_qid_is_filtered_by_its_decoded_value(tmp_path, monkeypatch):
    qid = next(f"é{i}" for i in range(5000)
               if common.split_of(f"é{i}") == "dev"
               and common.split_of(json.dumps(f"é{i}")[1:-1]) == "test")
    esc = json.dumps(qid, ensure_ascii=True)
    monkeypatch.setattr(common, "DATASET", _dataset_with(tmp_path, _row(f'{{"qid": {esc}')))
    assert [q.qid for q in common.load_questions("dev")] == [qid]
    assert common.load_questions("test") == []


@pytest.mark.parametrize("s", ["C:/users/bob/x", "c:\\USERS\\bob\\x", "/home/bob/.local/bin/x",
                               "/Users/bob", "file:///home/bob/repo/a.png"])
def test_user_path_pattern_flags_these(s):
    assert USER_PATH.search(s)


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


def test_head_deleted_and_lock_emptied_with_two_runs_is_refused(tmp_path):
    lock = tmp_path / "l.json"
    write_lock("test", "v4", lock)
    write_lock("test", "v0", lock)
    _head_path(lock).unlink()
    with pytest.raises(SplitGuardError, match=r"\.head"):
        check_split_allowed("test", True, "v1", lock)


def test_write_lock_refuses_a_missing_head_for_a_chained_lock(tmp_path):
    lock = tmp_path / "l.json"
    write_lock("test", "v4", lock)
    _head_path(lock).unlink()
    with pytest.raises(SplitGuardError):
        write_lock("test", "v0", lock)


def test_legacy_entries_are_rechained_on_first_write(tmp_path):
    lock = tmp_path / "l.json"
    lock.write_text(json.dumps({"v4": {"split": "test", "at": "2026-12-01T00:00:00+00:00"}}))
    write_lock("test", "v0", lock)
    data = json.loads(lock.read_text())
    assert all("chain" in e for e in data.values())
    data["v4"]["at"] = "2020-01-01T00:00:00+00:00"
    lock.write_text(json.dumps(data))
    with pytest.raises(SplitGuardError, match="does not match"):
        check_split_allowed("test", True, "v1", lock)


def test_concurrent_final_runs_record_exactly_one(tmp_path):
    import threading

    lock = tmp_path / "l.json"
    results = []

    def run():
        try:
            write_lock("test", "v4", lock)
            results.append("ok")
        except SplitGuardError:
            results.append("refused")

    ts = [threading.Thread(target=run) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == ["ok"] + ["refused"] * 7


def test_qid_missing_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "DATASET", _dataset_with(
        tmp_path, '{"\\u0071id": "a", "doc_id": "z", "question": "Q", "reference_answer": "A", '
                  '"evidence": [], "type": "exact"}'))
    with pytest.raises(ValueError, match="qid"):
        common.load_questions("dev")
