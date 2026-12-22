import json,re,sys
t=open(sys.argv[1]).read()
for c in re.split(r'(?=\{"series")',t):
    if '"series"' in c:
        try: d=json.loads(c.strip())
        except Exception: print('partial', c[:80]); continue
        r=d['result']; print(d['scenario'],d['run'],'time_to_201',r.get('big_time_to_success_s'),'attempts',r.get('big_attempts'),r.get('big'),r['attacker_codes'])
