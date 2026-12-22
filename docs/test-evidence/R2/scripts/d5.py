import sys, json, os, tempfile, threading, multiprocessing as mp, shutil, traceback
sys.path.insert(0, "/home/user/wt-retestR2/backend")
from pathlib import Path
from eval import guard
from eval.guard import check_split_allowed, write_lock, SplitGuardError
def tmp(): 
    d=Path(tempfile.mkdtemp(dir="/tmp/claude-0/s/060320095342/scratchpad/r2/d5")); return d/"final_run.lock.json"
def attempt(f,*a):
    try: f(*a); return "ok"
    except SplitGuardError as e: return "REFUSED: "+str(e)[:110]
    except Exception as e: return "EXC "+repr(e)[:100]
def head(p): return guard._head_path(p)
R=[]
def rep(tag,res): print(f"{tag}: {res}"); R.append((tag,res))

# D5-1 legacy
p=tmp(); p.write_text(json.dumps({"v4":{"split":"test","at":"2026-01-01T00:00:00+00:00"}}))
rep("D5-1 legacy v0 check", attempt(check_split_allowed,"test",True,"v0",p))
rep("D5-1 legacy v4 check(must refuse)", attempt(check_split_allowed,"test",True,"v4",p))
rep("D5-1 write v0", attempt(write_lock,"test","v0",p))
rep("D5-1 then check v1", attempt(check_split_allowed,"test",True,"v1",p))
rep("D5-1 then check v4 (must refuse)", attempt(check_split_allowed,"test",True,"v4",p))
rep("D5-1 then check v0 (must refuse)", attempt(check_split_allowed,"test",True,"v0",p))
rep("D5-1 write v1 after", attempt(write_lock,"test","v1",p))
# legacy with 3 entries and one empty-dict entry, and non-dict entry
p=tmp(); p.write_text(json.dumps({"v4":{}, "v0":{"split":"test","at":"x"}}))
rep("D5-1 legacy with {} entry write v1", attempt(write_lock,"test","v1",p)); rep("   check v2", attempt(check_split_allowed,"test",True,"v2",p)); rep("   check v4 refused?", attempt(check_split_allowed,"test",True,"v4",p))
p=tmp(); p.write_text(json.dumps({"v4":"oops"}))
rep("D5-1 legacy non-dict entry: check v4", attempt(check_split_allowed,"test",True,"v4",p))
rep("D5-1 legacy non-dict entry: write v1", attempt(write_lock,"test","v1",p)); rep("   then check v4", attempt(check_split_allowed,"test",True,"v4",p))
# legacy lock edited between? partially chained: legacy then a tamper that removes chain keys from a chained lock, head kept
p=tmp(); write_lock("test","v4",p); write_lock("test","v0",p)
d=json.loads(p.read_text()); 
for e in d.values(): e.pop("chain")
p.write_text(json.dumps(d))
rep("D5-1x strip chain keys, head kept: check v1", attempt(check_split_allowed,"test",True,"v1",p))
rep("D5-1x strip chain keys, head kept: check v4", attempt(check_split_allowed,"test",True,"v4",p))
os.remove(head(p)); rep("D5-1x strip chain AND delete head (marker kept): check v4", attempt(check_split_allowed,"test",True,"v4",p))
os.remove(guard._marker(p)); rep("D5-1x strip chain, delete head+marker: check v4 (documented undetected)", attempt(check_split_allowed,"test",True,"v4",p))

# D5-2
p=tmp(); write_lock("test","v4",p); os.remove(head(p)); p.write_text("{}")
rep("D5-2 delete head+empty lock: check v4", attempt(check_split_allowed,"test",True,"v4",p))
p=tmp(); write_lock("test","v4",p); os.remove(head(p))
rep("D5-2 delete head only: check v4", attempt(check_split_allowed,"test",True,"v4",p)); rep("D5-2 delete head only: check v0", attempt(check_split_allowed,"test",True,"v0",p))
rep("D5-2 delete head only: write v0", attempt(write_lock,"test","v0",p))
p=tmp(); write_lock("test","v4",p); os.remove(head(p)); p.unlink()
rep("D5-2 delete head and lock (marker kept): check v4", attempt(check_split_allowed,"test",True,"v4",p))
p=tmp(); write_lock("test","v4",p); p.write_text(json.dumps({})); 
rep("D5-2 empty the lock only: check v4", attempt(check_split_allowed,"test",True,"v4",p))
p=tmp(); write_lock("test","v4",p); m=guard._marker(p); m.write_text("")  # blank the marker
os.remove(head(p)); p.write_text("{}")
rep("D5-2 delete head, empty lock, BLANK marker (needs 3 edits): check v4", attempt(check_split_allowed,"test",True,"v4",p))
# a fresh clone: lock + head committed, marker absent
p=tmp(); write_lock("test","v4",p); os.remove(guard._marker(p))
rep("D5-2 fresh clone (no marker) check v0", attempt(check_split_allowed,"test",True,"v0",p)); rep("   check v4", attempt(check_split_allowed,"test",True,"v4",p)); rep("   write v0", attempt(write_lock,"test","v0",p)); rep("   check v0 after", attempt(check_split_allowed,"test",True,"v0",p))
# fresh clone, lock committed but head gitignored? n/a

# D5-3 concurrency
def thr(n, f):
    out=[]; lock=threading.Lock(); b=threading.Barrier(n)
    def w():
        b.wait(); r=attempt(f); 
        with lock: out.append(r)
    ts=[threading.Thread(target=w) for _ in range(n)]; [t.start() for t in ts]; [t.join() for t in ts]; return out
p=tmp(); out=thr(8,lambda: write_lock("test","v4",p)); rep("D5-3 8 threads write v4", {"ok":out.count("ok"),"refused":sum(o.startswith("REFUSED") for o in out)})
print("   lock entries:",list(json.loads(p.read_text())), "check chain:", attempt(check_split_allowed,"test",True,"v0",p))
def proc_w(path,v,q):
    q.put(attempt(write_lock,"test",v,Path(path)))
p=tmp(); q=mp.Queue(); ps=[mp.Process(target=proc_w,args=(str(p),"v4",q)) for _ in range(8)]; [x.start() for x in ps]; [x.join() for x in ps]
res=[q.get() for _ in ps]; rep("D5-3 8 PROCESSES write v4", {"ok":res.count("ok"),"refused":sum(o.startswith("REFUSED") for o in res)}); print("   entries:",list(json.loads(p.read_text())), attempt(check_split_allowed,"test",True,"v0",p))
p=tmp(); q=mp.Queue(); ps=[mp.Process(target=proc_w,args=(str(p),f"v{i}",q)) for i in range(8)]; [x.start() for x in ps]; [x.join() for x in ps]
res=[q.get() for _ in ps]; rep("D5-3 8 processes write 8 DIFFERENT variants", {"ok":res.count("ok"),"other":[r for r in res if r!='ok']}); print("   entries:",list(json.loads(p.read_text())), attempt(check_split_allowed,"test",True,"v99",p))
# check vs write interleave: both check pass, one run recorded
p=tmp(); rep("D5-3 check passes twice", (attempt(check_split_allowed,"test",True,"v4",p),attempt(check_split_allowed,"test",True,"v4",p)))
rep("   first write", attempt(write_lock,"test","v4",p)); rep("   second write", attempt(write_lock,"test","v4",p))

# D5-4 interrupted write
import unittest.mock as um
p=tmp(); write_lock("test","v4",p)
real=os.replace; calls={"n":0}
def flaky(a,b):
    calls["n"]+=1
    if str(b).endswith(".head"): raise OSError("disk full (injected)")
    return real(a,b)
with um.patch("eval.guard.os.replace",flaky):
    rep("D5-4 head write fails (existing head)", attempt(write_lock,"test","v0",p))
rep("   then check v1", attempt(check_split_allowed,"test",True,"v1",p)); rep("   then check v0 (recorded; must refuse as already done)", attempt(check_split_allowed,"test",True,"v0",p))
rep("   then write v1 repairs", attempt(write_lock,"test","v1",p)); rep("   after repair check v2", attempt(check_split_allowed,"test",True,"v2",p)); 
print("   head:", head(p).read_text().strip()[:80])
# FIRST-EVER write, head write fails
p=tmp()
with um.patch("eval.guard.os.replace",flaky):
    rep("D5-4b FIRST write, head fails", attempt(write_lock,"test","v4",p))
print("   files:",sorted(x.name for x in p.parent.iterdir()))
rep("   then check v0", attempt(check_split_allowed,"test",True,"v0",p)); rep("   then check v4", attempt(check_split_allowed,"test",True,"v4",p)); rep("   then write v0", attempt(write_lock,"test","v0",p))
# lock replace fails (first step)
p=tmp(); write_lock("test","v4",p)
def flaky2(a,b):
    if str(b).endswith(".lock.json"): raise OSError("injected lock fail")
    return real(a,b)
with um.patch("eval.guard.os.replace",flaky2):
    rep("D5-4c lock replace fails", attempt(write_lock,"test","v0",p))
rep("   then check v0 (should be allowed, nothing recorded)", attempt(check_split_allowed,"test",True,"v0",p))
# two entries behind: tamper
p=tmp(); write_lock("test","v4",p); write_lock("test","v0",p); write_lock("test","v1",p)
hd=head(p).read_text(); 
d=json.loads(p.read_text()); k=list(d); 
# head two behind
sub={x:d[x] for x in k[:1]}; last,_=guard._chain_of(sub); head(p).write_text(json.dumps({"head":last,"count":1})+"\n")
rep("D5-4d head TWO behind (tamper)", attempt(check_split_allowed,"test",True,"v9",p))
# one behind via tamper: remove nothing, attacker restores old head (count-1)
sub={x:d[x] for x in k[:2]}; last,_=guard._chain_of(sub); head(p).write_text(json.dumps({"head":last,"count":2})+"\n")
rep("D5-4e head one behind (old head replay) check v9", attempt(check_split_allowed,"test",True,"v9",p)); rep("   check v1 (recorded -> must refuse)", attempt(check_split_allowed,"test",True,"v1",p))
# attacker deletes LAST entry from lock and sets head to match previous (consistent edit of both) -> documented
