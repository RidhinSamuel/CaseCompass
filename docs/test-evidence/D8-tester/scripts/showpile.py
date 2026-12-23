import json,re,sys
for f in sys.argv[1:]:
    t=open(f).read()
    for c in re.split(r'(?=\{"series")',t):
        if '"series"' in c:
            try: d=json.loads(c.strip())
            except Exception: print(f,'partial'); continue
            r=d['result']; print(f.split('/')[-1],d['scenario'],d['run'],{k:r.get(k) for k in('victim','attacker_codes','health_max_s','login_max_s','list_max_s','list_median_s','list_codes','monitor_errors','server_threads_max','server_rss_mb_max','db_conns_max')})
