"""R4: one line per run of a res_*.jsonl written by run_series.sh (victim 201 of attempts, codes, honest-file time to 201)."""
import json, re, sys
for f in sys.argv[1:]:
    print("##", f.split("/")[-1])
    for c in re.split(r'(?=\{"series")', "\n".join(l for l in open(f).read().splitlines() if not l.startswith("#"))):
        if '"series"' not in c: continue
        try: d = json.loads(c.strip())
        except Exception: continue
        r = d["result"]; v = r.get("victim")
        if isinstance(v, dict):
            print(f"{d['scenario']:8} run {d['run']}: victim 201 {v['201']}/{v['total']} codes {v['codes']} median201 {v['lat_201_median']} max {v['lat_all_max']}  attackers {r['attacker_codes']}")
        else:
            print(f"{d['scenario']:8} run {d['run']}: honest100 time to 201 {r.get('big_time_to_success_s')} s, tries {r.get('big_attempts')}  codes {[b[0] for b in r.get('big', [])]}")
