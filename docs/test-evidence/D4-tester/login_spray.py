import sys, json, time, collections, concurrent.futures as cf, subprocess, httpx
PORT=18350
def flush(): subprocess.run(["redis-cli","-p","6441","flushall"],capture_output=True)
def login(email, pw="Passw0rd!long1"):
    try:
        r = httpx.post(f"http://127.0.0.1:{PORT}/api/auth/login", data={"username":email,"password":pw}, timeout=60)
        return r.status_code
    except Exception as e:
        return repr(e)[:30]
def burst(creds):
    with cf.ThreadPoolExecutor(len(creds)) as ex:
        return collections.Counter(ex.map(lambda c: login(*c), creds))
print("A: 150 wrong guesses at 150 unknown emails")
flush()
c = burst([(f"nobody{i}@example.com","wrongpass1") for i in range(150)])
print(dict(c), "next guess:", login("nobody999@example.com","wrongpass1"))
print("B: N simultaneous CORRECT logins, distinct users, one IP, fresh counters")
for n in (3,5,7,8,9,10,15,20,30,50):
    flush(); time.sleep(0.3)
    c = burst([(f"u{i}@example.com",) for i in range(n)])
    print(n, dict(c))
print("C: 20 parallel correct logins of ONE account")
for n in (5,10,20):
    flush()
    c = burst([("u1@example.com",)]*n); print(n, dict(c))
print("D: after correct burst of 10, is sequential correct login ok?"); flush()
burst([(f"u{i}@example.com",) for i in range(10)]); print(login("u1@example.com"))
