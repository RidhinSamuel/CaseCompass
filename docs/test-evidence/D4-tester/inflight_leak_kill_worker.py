import time, subprocess, os, signal, threading, collections, httpx, concurrent.futures as cf
exec(open("login_spray.py").read().split('print("A')[0])
def rc(*a): return subprocess.run(["redis-cli","-p","6441",*a],capture_output=True,text=True).stdout.strip()
def inflight():
    return {k: (rc("get",k), rc("pttl",k)) for k in rc("--scan","--pattern","*inflight*").split()}
pass
parent = int(subprocess.run(["pgrep","-f","port 18350 --workers"],capture_output=True,text=True).stdout.split()[0])
kids=[int(x) for x in subprocess.run(["pgrep","-P",str(parent)],capture_output=True,text=True).stdout.split()]
# also multiprocessing children may include resource tracker; take the 2 workers: those with python uvicorn spawn
print("parent",parent,"kids",kids)
def fire():
    return burst([(f"u{i%60}@example.com",) for i in range(40)])
t=threading.Thread(target=lambda: print("burst result",dict(fire()))); t.start()
time.sleep(0.6)
print("inflight before kill", inflight())
for k in kids:
    cmd=open(f"/proc/{k}/cmdline").read().replace("\0"," ")
    if "spawn_main" in cmd: os.kill(k, signal.SIGKILL); print("killed",k); break
t.join()
print("after burst inflight", inflight())
for i in range(16):
    st=login("u1@example.com")
    print(f"t+{i*5}s login ->",st, inflight()); time.sleep(5) if i<15 else None
