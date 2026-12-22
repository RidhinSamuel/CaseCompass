import httpx, uuid, json
B="http://127.0.0.1:18454/api"; PW="Passw0rd!long1"
tok=httpx.post(B+"/auth/login",data={"username":"d7@example.com","password":PW}).json()["access_token"]; h={"Authorization":"Bearer "+tok}
CASES=[
 ("keep","The lease starts on 5 April 2021 and runs three years [1]."),
 ("keep","The deposit is Rs 45,000 and rent Rs 12,500; together a total of Rs 57,500 [1]."),
 ("keep","Interest is 18 percent per annum [1]."),
 ("keep","The award of Rs 3 lakh and costs of Rs 25,000 were made on 14 November 2022 [1]."),
 ("keep","The lease started on 05.04.2021 [1]."),
 ("keep","Notice is thirty days [1]."),
 ("replace","The lease starts on 6 April 2021 [1]."),
 ("replace","The deposit is Rs 54,000 [1]."),
 ("replace","An additional Rs 57,500 is payable [1]."),
 ("replace","The award was made on 14 November 2021 [1]."),
 ("replace","Interest is 1.8% [1]."),
 ("replace","The total payable is Rs 99,000 [1]."),
 ("replace","The lease starts on 5 April 2021 [9]."),
]
for exp,a in CASES:
    open("/tmp/claude-0/s/060320095342/scratchpad/r2/answer.txt","w").write(a)
    r=httpx.post(B+"/search",json={"query":f"What are the lease terms? {uuid.uuid4().hex[:6]}","case_id":"D7"},headers=h,timeout=60)
    ans=r.json().get("answer","")[:90] if r.status_code==200 else r.text[:80]
    got="keep" if r.status_code==200 and r.json().get("answer")==a else "replace"
    print(("OK  " if got==exp else "BAD ")+exp.ljust(8),got.ljust(8),a[:70],"=>",ans if got!="keep" else "")
