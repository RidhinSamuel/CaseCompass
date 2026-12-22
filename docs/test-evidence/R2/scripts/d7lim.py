import os, sys, time, threading, multiprocessing as mp, subprocess
os.environ["REDIS_URL"]="redis://localhost:6452/5"; os.environ.setdefault("JWT_SECRET_KEY","x"*40)
sys.path.insert(0,"/home/user/wt-retestR2/backend")
import redis
from app.core import rate_limit as rl
from app.core.redis_client import RedisGate
R=redis.Redis(port=6452,db=5)
def case_a():
    # T-D7-2: hit_all after breaker closes mid-window; real Redis
    R.flushdb()
    gate=RedisGate(); 
    minute=rl.SlidingWindowLimiter(5,60,name="m",gate=gate); day=rl.SlidingWindowLimiter(1000,86400,name="d",gate=gate)
    class Dead:
        def register_script(self,*a,**k): raise redis.ConnectionError("down")
    real=gate._build()
    gate.use_client(Dead()); 
    got=0
    for _ in range(3):
        got+= rl.hit_all([minute,day],"u") is None
    print("  while Redis skipped/dead: allowed",got, "(in process)")
    gate.use_client(real)
    for _ in range(10): got+= rl.hit_all([minute,day],"u") is None
    print("T-D7-2 hit_all real Redis: total allowed",got,"(limit 5)")
    # single limiter .hit
    R.flushdb(); gate2=RedisGate(); m2=rl.SlidingWindowLimiter(5,60,name="m2",gate=gate2); gate2.use_client(Dead()); g=sum(m2.hit("u") is None for _ in range(3)); gate2.use_client(gate2._build()); g+=sum(m2.hit("u") is None for _ in range(10)); print("T-D7-2 .hit real Redis: total allowed",g)
def worker(q, dur, limit):
    gate=RedisGate(); lim=rl.SlidingWindowLimiter(limit,60,name="o",gate=gate)
    n=0; t=time.time()
    while time.time()-t<dur:
        if lim.hit("u") is None: n+=1
        time.sleep(0.002)
    q.put(n)
def case_b(mode):
    R.flushdb(); q=mp.Queue(); ps=[mp.Process(target=worker,args=(q,9,40)) for _ in range(2)]
    [p.start() for p in ps]; time.sleep(1.5)
    if mode=="pause": R.execute_command("CLIENT","PAUSE",2500,"ALL")
    if mode=="flush": R.flushall()
    [p.join() for p in ps]; tot=[q.get() for _ in ps]; print(f"T-D7-8 mode={mode}: per process {tot} total {sum(tot)} (limit 40, 2 procs; old: pause 120)")
if __name__=="__main__":
    case_a(); case_b("none"); case_b("pause"); case_b("flush")
