import os, tempfile, pathlib, json
from unittest import mock
from eval import guard
from eval.guard import check_split_allowed, write_lock, SplitGuardError
def tryit(label, fn):
    try: fn(); print(f"{label:62} ok")
    except SplitGuardError as e: print(f"{label:62} REFUSED: {str(e)[:70]}")
d = pathlib.Path(tempfile.mkdtemp()); lock = d / "final_run.lock.json"
# 1. first-ever write interrupted before .head
real = os.replace
def flaky(src, dst):
    if str(dst).endswith(".head"): raise OSError("disk full")
    return real(src, dst)
with mock.patch("eval.guard.os.replace", flaky):
    try: write_lock("test", "vA", lock)
    except OSError as e: print("first write: OSError", e)
print("files:", sorted(p.name for p in d.iterdir()))
tryit("check_split_allowed(vA again) after interrupted first write", lambda: check_split_allowed("test", True, "vA", lock))
tryit("check_split_allowed(vB)", lambda: check_split_allowed("test", True, "vB", lock))
tryit("write_lock vB repairs", lambda: write_lock("test", "vB", lock))
print("files:", sorted(p.name for p in d.iterdir()), json.loads((d/"final_run.lock.json.head").read_text()))
tryit("check vA (recorded) refused?", lambda: check_split_allowed("test", True, "vA", lock))
tryit("check vC allowed", lambda: check_split_allowed("test", True, "vC", lock))
# 2. delete .head only / head+flock after two entries
(d/"final_run.lock.json.head").unlink(); tryit("2 entries, .head deleted", lambda: check_split_allowed("test", True, "vC", lock))
# 3. one entry lock: delete head and flock
d2 = pathlib.Path(tempfile.mkdtemp()); l2 = d2/"final_run.lock.json"; write_lock("test","vA",l2)
(d2/"final_run.lock.json.head").unlink(); tryit("1 entry, .head deleted, flock kept", lambda: check_split_allowed("test", True, "vB", l2))
(d2/"final_run.lock.json.flock").unlink(); tryit("1 entry, .head AND .flock deleted", lambda: check_split_allowed("test", True, "vB", l2))
tryit("   ... and same variant again", lambda: check_split_allowed("test", True, "vA", l2))
# 4. interrupted first write, then someone runs the same variant again
d3 = pathlib.Path(tempfile.mkdtemp()); l3 = d3/"final_run.lock.json"
with mock.patch("eval.guard.os.replace", flaky):
    try: write_lock("test", "vA", l3)
    except OSError: pass
tryit("interrupted first write; second final run of vA", lambda: check_split_allowed("test", True, "vA", l3))
