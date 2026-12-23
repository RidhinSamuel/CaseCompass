"""Summarise results/*.jsonl (written by run_series.sh): one line per scenario with the victim's
`201` of attempts per run, the rate median and range, the median `201` latency and the slowest answer."""
import json, re, statistics, sys
from collections import defaultdict

for f in sys.argv[1:]:
    rows = defaultdict(list)
    for c in re.split(r'(?=\{"series")', open(f).read()):
        if '"series"' not in c:
            continue
        try:
            d = json.loads(c.strip())
        except Exception:
            continue
        rows[d["scenario"]].append(d["result"])
    print(f"## {f.split('/')[-1]}")
    print("| scenario | victim 201 of attempts per run | rate median (range) | median 201 latency s | slowest answer s |")
    print("|---|---|---|---|---|")
    for sc, runs in rows.items():
        for who in ("victim", "victim2"):
            vs = [r[who] for r in runs if isinstance(r.get(who), dict)]
            if not vs:
                continue
            rates = [v["rate"] for v in vs if v["rate"] is not None]
            meds = [v["lat_201_median"] for v in vs if v["lat_201_median"] is not None]
            mx = [v["lat_all_max"] for v in vs if v["lat_all_max"] is not None]
            name = sc if who == "victim" else sc + " (second user)"
            print(f"| {name} | {', '.join(str(v['201']) + '/' + str(v['total']) for v in vs)} | "
                  f"{statistics.median(rates):.2f} ({min(rates):.2f} to {max(rates):.2f}) | "
                  f"{statistics.median(meds):.2f} | {max(mx):.1f} |")
    print()
