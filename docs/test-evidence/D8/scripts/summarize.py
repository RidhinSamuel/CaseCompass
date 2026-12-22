"""Summarize result files: victim 201-rate (median, range over the runs), 201 count, latency."""
import json, re, statistics, sys
for path in sys.argv[1:]:
    rows = {}
    for line in open(path):
        m = re.match(r"\S+ run\d (\{.*\})", line)
        if m:
            d = json.loads(m.group(1)); rows.setdefault(d["scenario"], []).append(d)
        elif '"p50_s"' in line:
            print(path, "idle:", line.split(" ", 1)[1].strip())
    for sc, ds in rows.items():
        rates = [d["victim_201_rate"] for d in ds]
        lat = [d["victim_201_latency_s"]["median"] for d in ds if d["victim_201_latency_s"]]
        mx = [d["victim_all_latency_max_s"] for d in ds]
        print(f"{path.split('/')[-1]:22} {sc:55} 201/total per run {[(d['victim_201'], d['victim_total']) for d in ds]} "
              f"rate median {statistics.median(rates):.2f} range {min(rates):.2f}-{max(rates):.2f} "
              f"median 201 latency {statistics.median(lat) if lat else None} slowest answer {max(mx)}")
