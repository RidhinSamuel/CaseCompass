"""Unit tests for the held-out test-split guard (CC-113 criterion 3)."""
import json

import pytest

from eval.guard import SplitGuardError, check_split_allowed, write_lock

pytestmark = pytest.mark.unit


def test_dev_runs_freely(tmp_path):
    check_split_allowed("dev", False, "v4", tmp_path / "lock.json")


@pytest.mark.parametrize("split", ["test", "all"])
def test_test_and_all_are_refused_without_final(split, tmp_path):
    with pytest.raises(SplitGuardError, match="--final"):
        check_split_allowed(split, False, "v4", tmp_path / "lock.json")


def test_final_does_not_apply_to_dev(tmp_path):
    with pytest.raises(SplitGuardError):
        check_split_allowed("dev", True, "v4", tmp_path / "lock.json")


def test_first_final_run_is_allowed_second_is_refused(tmp_path):
    lock = tmp_path / "lock.json"
    check_split_allowed("test", True, "v4", lock)
    write_lock("test", "v4", lock)
    with pytest.raises(SplitGuardError, match="already done"):
        check_split_allowed("test", True, "v4", lock)
    with pytest.raises(SplitGuardError, match="already done"):
        check_split_allowed("all", True, "v4", lock)


def test_each_variant_has_its_own_single_final_run(tmp_path):
    lock = tmp_path / "lock.json"
    write_lock("test", "v4", lock)
    check_split_allowed("test", True, "v0", lock)  # the unchanged baseline may still run once
    write_lock("test", "v0", lock)
    assert set(json.loads(lock.read_text())) == {"v0", "v4"}


def test_guard_error_is_a_system_exit():
    assert issubclass(SplitGuardError, SystemExit)


# --- T-A6-2: hardening of the lock file --------------------------------------------

def test_empty_entry_counts_as_a_recorded_run(tmp_path):
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({"v4": {}}))
    with pytest.raises(SplitGuardError, match="already done"):
        check_split_allowed("test", True, "v4", lock)


def test_corrupt_lock_fails_closed_with_a_clear_message(tmp_path):
    lock = tmp_path / "lock.json"
    lock.write_text("{not json")
    with pytest.raises(SplitGuardError, match="corrupt"):
        check_split_allowed("test", True, "v4", lock)
    with pytest.raises(SplitGuardError, match="corrupt"):
        write_lock("test", "v0", lock)


def test_lock_that_is_not_an_object_is_refused(tmp_path):
    lock = tmp_path / "lock.json"
    lock.write_text("[]")
    with pytest.raises(SplitGuardError, match="corrupt"):
        check_split_allowed("test", True, "v4", lock)


def test_deleted_lock_is_detected_through_the_head_file(tmp_path):
    lock = tmp_path / "lock.json"
    write_lock("test", "v4", lock)
    lock.unlink()
    with pytest.raises(SplitGuardError, match="deleted"):
        check_split_allowed("test", True, "v4", lock)


def test_edited_entry_breaks_the_hash_chain(tmp_path):
    lock = tmp_path / "lock.json"
    write_lock("test", "v4", lock)
    data = json.loads(lock.read_text())
    data["v4"]["at"] = "2020-01-01T00:00:00+00:00"
    lock.write_text(json.dumps(data))
    with pytest.raises(SplitGuardError, match="does not match"):
        check_split_allowed("test", True, "v0", lock)


def test_removed_entry_breaks_the_hash_chain(tmp_path):
    lock = tmp_path / "lock.json"
    write_lock("test", "v4", lock)
    write_lock("test", "v0", lock)
    data = json.loads(lock.read_text())
    del data["v4"]
    lock.write_text(json.dumps(data))
    with pytest.raises(SplitGuardError, match="does not match"):
        check_split_allowed("test", True, "v4", lock)


def test_untampered_chain_of_two_runs_verifies(tmp_path):
    lock = tmp_path / "lock.json"
    write_lock("test", "v4", lock)
    write_lock("all", "v0", lock)
    with pytest.raises(SplitGuardError, match="already done"):
        check_split_allowed("test", True, "v0", lock)


def test_legacy_lock_without_chain_is_still_honoured(tmp_path):
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({"v4": {"split": "test", "at": "2026-12-01T00:00:00+00:00"}}))
    with pytest.raises(SplitGuardError, match="already done"):
        check_split_allowed("test", True, "v4", lock)
    check_split_allowed("test", True, "v0", lock)
