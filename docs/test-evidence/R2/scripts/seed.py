import httpx, time
B="http://127.0.0.1:18454/api"; PW="Passw0rd!long1"
def user(email):
    httpx.post(B+"/auth/register",json={"email":email,"password":PW,"full_name":"Retest User"})
    return {"Authorization":"Bearer "+httpx.post(B+"/auth/login",data={"username":email,"password":PW}).json()["access_token"]}
h=user("ui@example.com")
long_case="LONG-"+"x"*95  # 100 chars
txt="Interest is charged at 18% per annum on arrears. The deposit is Rs 45,000. Notice period is 30 days. The tenant must pay rent monthly. "*4
docs=[("Lease",long_case,["t"*40]),("Lease two","CASE-A",["a","b","c","d","e","f","g","h","i","j"]),("T"*300,"CASE-B",["tag"]),("Plain note","CASE-C",[]),("<b>html</b>","<i>case</i>",["<img src=x>"])]
for i in range(12): docs.append((f"Doc {i}",f"CASE-{i:02d}",[]))
for t,c,tags in docs:
    r=httpx.post(B+"/documents",json={"title":t,"case_id":c,"raw_text":txt+t[:10],"tags":tags},headers=h); 
    if r.status_code!=201: print(r.status_code,r.text[:150])
for i in range(60):
    d=httpx.get(B+"/documents",headers=h).json()
    if all(x["status"]=="ready" for x in d): print("ready",len(d)); break
    time.sleep(2)
else: print([x["status"] for x in d])
