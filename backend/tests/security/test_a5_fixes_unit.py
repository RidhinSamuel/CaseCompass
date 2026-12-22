"""Fast, database-free tests for the A5 fixes (T-A5-1/-3 per-account login lock, T-A5-2/-6 file names)."""
import threading
import time

import pytest

from app.api.routes.documents import clean_filename
from app.core.keyed_lock import KeyedLock, LockTimeoutError

pytestmark = pytest.mark.security


@pytest.mark.parametrize("raw,expected", [
    ("report.pdf", "report.pdf"),
    ("../../etc/passwd.pdf", "passwd.pdf"),
    ("..\\..\\windows\\evil.pdf", "evil.pdf"),
    ("/abs/path/x.pdf", "x.pdf"),
    ("a\x00b.pdf", "ab.pdf"),
    ("line\nbreak\r\n.pdf", "linebreak.pdf"),
    ("ünïcödé-案件.pdf", "ünïcödé-案件.pdf"),
    ("", ""),
    (None, ""),
    ("dir/", ""),
])
def test_clean_filename(raw, expected):
    assert clean_filename(raw) == expected


def test_keyed_lock_runs_one_holder_per_key_and_lets_other_keys_through():
    lock = KeyedLock("t-unit")
    inside = []
    peak = {"same": 0, "now": 0}
    guard = threading.Lock()

    def same_key():
        with lock.hold("a", timeout=5):
            with guard:
                peak["now"] += 1
                peak["same"] = max(peak["same"], peak["now"])
            time.sleep(0.02)
            with guard:
                peak["now"] -= 1

    threads = [threading.Thread(target=same_key) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert peak["same"] == 1  # never two holders of one key
    with lock.hold("a"), lock.hold("b", timeout=0.5):  # another key is not blocked
        inside.append(True)
    assert inside and not lock._locks  # nothing left behind


def test_keyed_lock_times_out():
    lock = KeyedLock("t-unit-timeout")
    with lock.hold("k"), pytest.raises(LockTimeoutError), lock.hold("k", timeout=0.1):
        pass
    with lock.hold("k", timeout=0.1):  # free again
        pass


@pytest.mark.parametrize("raw,expected", [
    ("report\u00a0final.pdf", "report final.pdf"),       # NBSP becomes a space
    ("a\u202fb.pdf", "a b.pdf"),                         # narrow NBSP (macOS screenshots)
    (".pdf", ""), ("..pdf", ""), ("  .pdf", ""),         # no stem: refused
    ("tab\there.pdf", "tabhere.pdf"),
])
def test_clean_filename_unicode_spaces_and_empty_stem(raw, expected):
    assert clean_filename(raw) == expected


def test_clean_filename_keeps_pdf_ending_when_truncated():
    out = clean_filename("x" * 600 + ".pdf")
    assert len(out) == 512 and out.endswith(".pdf")
