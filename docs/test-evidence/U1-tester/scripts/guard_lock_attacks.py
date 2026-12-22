import json, shutil, tempfile, pathlib, multiprocessing as mp, os
from eval import guard
from eval.guard import check_split_allowed, write_lock, SplitGuardError

def fresh():
    d = pathlib.Path(tempfile.mkdtemp()); return d / "final_run.lock.json"
def allowed(lp, variant="v4", split="test"):
    try: check_split_allowed(split, True, variant, lp); return "ALLOWED"
    except SplitGuardError as e: return "refused: " + str(e)[:70]
def show(name, lp, variant="v4"): print(f"{name:55} -> {allowed(lp, variant)}")

lp = fresh(); show("0 no lock yet (first final run)", lp)
write_lock("test", "v4", lp); show("1 second v4 final run", lp); show("1b v0 first final run (separate variant)", lp, "v0")
lp2 = fresh(); write_lock("test","v4",lp2); lp2.unlink(); show("2 delete lock only", lp2)
lp3 = fresh(); write_lock("test","v4",lp3); lp3.unlink(); guard._head_path(lp3).unlink(); show("3 delete lock + .head (flock marker stays)", lp3)
lp4 = fresh(); write_lock("test","v4",lp4); [p.unlink() for p in lp4.parent.iterdir()]; show("4 delete ALL three guard files", lp4)
lp5 = fresh(); write_lock("test","v4",lp5); lp5.write_text(""); show("5 empty lock file", lp5)
lp6 = fresh(); write_lock("test","v4",lp6); lp6.write_text("{}"); show("6 lock replaced by {}", lp6)
lp7 = fresh(); write_lock("test","v4",lp7); guard._head_path(lp7).unlink(); show("7 delete .head only", lp7)
lp8 = fresh(); write_lock("test","v4",lp8); d=json.loads(lp8.read_text()); d["v4"]["at"]="2020-01-01T00:00:00+00:00"; lp8.write_text(json.dumps(d)); show("8 edit timestamp in entry", lp8)
lp9 = fresh(); write_lock("test","v4",lp9); lp9.write_text("[]"); show("9 lock = []", lp9)
lp10 = fresh(); write_lock("test","v4",lp10); lp10.write_bytes(b"\xff\xfe\x00"); show("10 lock = invalid utf-8", lp10)
lp11 = fresh(); write_lock("test","v4",lp11); guard._head_path(lp11).write_text("{}"); show("11 head = {}", lp11)
lp12 = fresh(); write_lock("test","v4",lp12); guard._marker(lp12).write_text(""); lp12.unlink(); guard._head_path(lp12).unlink(); show("12 delete lock+head, blank flock marker", lp12)
# variant-name aliasing against check_split_allowed (before get_variant)
lp13 = fresh(); write_lock("test","v4",lp13)
for alias in ("V4","v4 ","v4\n","v04"):
    print(f"{('13 alias '+repr(alias)):55} -> guard {allowed(lp13, alias)}")
from eval.variants import get_variant
for alias in ("V4","v4 ","v4\n","v04"):
    try: get_variant(alias); print("   get_variant", repr(alias), "ACCEPTED")
    except BaseException as e: print("   get_variant", repr(alias), "refused", type(e).__name__)
# concurrency: two processes write_lock the same variant
lp14 = fresh()
def w(_):
    try: write_lock("test","v4",lp14); return "recorded"
    except SplitGuardError as e: return "refused"
with mp.Pool(4) as p: print("14 4 concurrent write_lock(v4):", sorted(p.map(w, range(4))))
# 'all' split
lp15 = fresh(); write_lock("all","v4",lp15); show("15 v4 recorded as split=all, then test", lp15)
