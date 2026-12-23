import collections, httpx, uuid, subprocess, concurrent.futures as cf
for name, port, db in (("direct Redis",18352,4),):
    subprocess.run(["redis-cli","-p","6441","-n",str(db),"flushdb"],capture_output=True)
    tok = httpx.post(f"http://127.0.0.1:{port}/api/auth/login", data={"username":"lat@example.com","password":"Passw0rd!long1"}).json()["access_token"]
    h={"Authorization":f"Bearer {tok}"}; tag=uuid.uuid4().hex[:5]
    def go(i):
        r=httpx.post(f"http://127.0.0.1:{port}/api/search",json={"query":f"what about interest on refund variant {tag} {i}","case_id":"LAT"},headers=h,timeout=60)
        return (r.status_code, r.headers.get("x-cache"))
    with cf.ThreadPoolExecutor(10) as ex: codes=collections.Counter(ex.map(go, range(60)))
    print(name, dict(codes))
