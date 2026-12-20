import httpx, time, json, uuid, subprocess, redis
BASE="http://localhost:18091"; ORIGIN="http://localhost:5179"
PDF=__import__("os").path.join(__import__("os").path.dirname(__file__), "../../../samples/Meera_Raghavan_v_Coastline_Builders.pdf")
R = redis.Redis(port=6391, decode_responses=True)
def user(tag):
    c = httpx.Client(base_url=BASE, headers={"Origin": ORIGIN}, timeout=60)
    email=f"{tag}-{uuid.uuid4().hex[:6]}@example.com"
    assert c.post("/api/auth/register", json={"email":email,"password":"supersecret1"}).status_code==201
    r=c.post("/api/auth/login", data={"username":email,"password":"supersecret1"}); assert r.status_code==200, r.text
    c.email=email; c.uid=c.get("/api/auth/me").json()["id"]; return c
def upload(c, case=None, title="Judgment"):
    data={"title":title}
    if case: data["case_id"]=case
    r=c.post("/api/documents/upload", data=data, files={"file":("j.pdf",open(PDF,"rb"),"application/pdf")}); assert r.status_code==201, r.text
    return r.json()["id"]
def paste(c, text, case=None, title="Note"):
    body={"title":title,"raw_text":text}
    if case: body["case_id"]=case
    r=c.post("/api/documents", json=body); assert r.status_code==201, r.text; return r.json()["id"]
def wait_ready(c, n=120):
    for _ in range(n):
        d=c.get("/api/documents").json()
        if all(x["status"] in ("ready","failed") for x in d): return d
        time.sleep(0.5)
    raise SystemExit("not ready")
def search(c, q, case=None, top_k=5):
    body={"query":q,"top_k":top_k}
    if case: body["case_id"]=case
    t=time.perf_counter(); r=c.post("/api/search", json=body); ms=(time.perf_counter()-t)*1000
    j=r.json() if r.headers.get("content-type","").startswith("application/json") else {}
    return r.status_code, r.headers.get("x-cache"), j.get("cache"), ms, j
