import httpx,time,sys
port=sys.argv[1]; email=sys.argv[2]; case=sys.argv[3]; text=sys.argv[4]; title=sys.argv[5] if len(sys.argv)>5 else "Note"
B=f"http://127.0.0.1:{port}/api"; PW="Passw0rd!long1"
httpx.post(B+"/auth/register",json={"email":email,"password":PW,"full_name":"T"})
tok=httpx.post(B+"/auth/login",data={"username":email,"password":PW}).json()["access_token"]
h={"Authorization":"Bearer "+tok}
r=httpx.post(B+"/documents",json={"title":title,"case_id":case,"raw_text":text},headers=h); print(r.status_code,r.text[:150])
for i in range(40):
    d=httpx.get(B+"/documents",headers=h).json()
    if all(x["status"]=="ready" for x in d): print("ready",len(d)); break
    time.sleep(2)
