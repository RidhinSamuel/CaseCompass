import sys, time, subprocess, os, signal, threading, collections, json, concurrent.futures as cf, httpx
PORT=18452; PW="Passw0rd!long1"
def rc(*a): return subprocess.run(["redis-cli","-p","6452",*a],capture_output=True,text=True).stdout.strip()
def flush(): rc("flushall")
def login(email, pw=PW):
    try: return httpx.post(f"http://127.0.0.1:{PORT}/api/auth/login", data={"username":email,"password":pw}, timeout=60).status_code
    except Exception as e: return repr(e)[:30]
def burst(creds):
    with cf.ThreadPoolExecutor(len(creds)) as ex: return collections.Counter(ex.map(lambda c: login(*c), creds))
def inflight():
    return {k:(rc("type",k), rc("zcard",k) if rc("type",k)=="zset" else rc("get",k), rc("pttl",k)) for k in rc("--scan","--pattern","*inflight*").split()}
def register(n):
    for i in range(n):
        r=httpx.post(f"http://127.0.0.1:{PORT}/api/auth/register",json={"email":f"u{i}@example.com","password":PW,"full_name":f"U{i}"},timeout=30)
        if r.status_code not in (200,201,409): print("reg",i,r.status_code,r.text[:100])
if sys.argv[1]=="reg": flush(); register(60)
if sys.argv[1]=="spray":
    flush(); c=burst([(f"nobody{i}@example.com","wrongpass1") for i in range(150)]); print("150 wrong at 150 unknown:",dict(c)," next:",login("nobody999@example.com","wrongpass1"))
    print("inflight after:",inflight())
if sys.argv[1]=="correct":
    for n in (5,8,10,20):
        flush(); time.sleep(.3); print(n,dict(burst([(f"u{i}@example.com",) for i in range(n)])))
    flush(); print("20 same account", dict(burst([("u1@example.com",)]*20)))
if sys.argv[1]=="kill":
    out=subprocess.run(["pgrep","-f","port 18452 --workers"],capture_output=True,text=True).stdout.split()
    parent=int(out[0]); 
    def kids(): return [int(x) for x in subprocess.run(["pgrep","-P",str(parent)],capture_output=True,text=True).stdout.split()]
    flush(); print("parent",parent,"kids",kids())
    res={}
    t=threading.Thread(target=lambda: res.update(dict(burst([(f"u{i%60}@example.com",) for i in range(40)])))); t.start()
    time.sleep(0.5); print("inflight before kill",inflight())
    for k in kids():
        try: cmd=open(f"/proc/{k}/cmdline").read().replace("\0"," ")
        except: continue
        if "spawn_main" in cmd: os.kill(k,signal.SIGKILL); print("killed",k); break
    t.join(); print("burst result",res); print("after burst inflight",inflight())
    for i in range(8):
        st=login("u1@example.com"); print(f"t+{i*5}s login ->",st,inflight()); time.sleep(5)
    # second round kill
    for rnd in (2,3):
        res={}; t=threading.Thread(target=lambda: res.update(dict(burst([(f"u{i%60}@example.com",) for i in range(40)])))); t.start(); time.sleep(.5)
        for k in kids():
            try: cmd=open(f"/proc/{k}/cmdline").read().replace("\0"," ")
            except: continue
            if "spawn_main" in cmd: os.kill(k,signal.SIGKILL); print("round",rnd,"killed",k); break
        t.join(); print("round",rnd,res,inflight()); time.sleep(2)
    print("waiting 25s with logins every 5s"); 
    for i in range(6): print(login("u2@example.com"),inflight()); time.sleep(5)
    print("final burst of 8 correct logins:", dict(burst([(f"u{i}@example.com",) for i in range(8)])), "single:",login("u3@example.com"))
