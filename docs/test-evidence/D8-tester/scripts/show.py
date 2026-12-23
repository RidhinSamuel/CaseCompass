import json, sys, re
for f in sys.argv[1:]:
    txt = open(f).read()
    for chunk in re.split(r'(?=\{"series")', txt):
        if chunk.startswith("#") or not chunk.strip():
            if chunk.strip(): print(chunk.strip().splitlines()[0])
            continue
        try: d = json.loads(chunk.strip())
        except Exception: print("bad", chunk[:80]); continue
        r = d["result"]; v = r.get("victim")
        if isinstance(v, dict):
            print(d["scenario"], d["run"], f'{v["201"]}/{v["total"]}', v["codes"], "med", v["lat_201_median"], "max201", v["lat_201_max"], "maxall", v["lat_all_max"], "att", r["attacker_codes"], "rd", r["readers_after"])
        else:
            print(d["scenario"], d["run"], {k: r[k] for k in r if k not in ("label",)})
