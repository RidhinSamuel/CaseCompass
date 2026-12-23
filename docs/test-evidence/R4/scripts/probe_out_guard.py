"""R4: T-R3-7(c) retest: the `--out` guard of eval.run, called directly (nothing is written). Run from backend/."""
import json, pathlib, shutil, tempfile
import eval.run as R
res = pathlib.Path(R.RESULTS)
print("committed results:", {p.name: (json.loads(p.read_text()).get("variant"), json.loads(p.read_text()).get("split")) for p in sorted(res.glob("v*.json")) if "_dev" not in p.name})
def t(label, name, split, variant):
    try:
        r = R.check_out_path(name, split, variant); print(f"{label:62} ALLOWED -> {r.name if r else None}")
    except SystemExit as e:
        print(f"{label:62} refused: {str(e)[:70]}")
t("v6 all  --out v4.json (the reported case)", "v4.json", "all", "v6")
t("v6 test --out v4.json", "v4.json", "test", "v6")
t("v4 dev  --out v4.json (other split)", "v4.json", "dev", "v4")
t("v4 test --out v4.json (same variant, same split: legit final)", "v4.json", "test", "v4")
t("v5 dev  --out v4_dev.json", "v4_dev.json", "dev", "v5")
t("v4 dev  --out v4_dev.json (same)", "v4_dev.json", "dev", "v4")
t("v4 dev  --out ../v4.json", "../v4.json", "dev", "v4")
t("v4 dev  --out /etc/passwd", "/etc/passwd", "dev", "v4")
t("v4 dev  --out .", ".", "dev", "v4")
t("v4 dev  --out ..", "..", "dev", "v4")
t("v4 dev  --out new.json", "new.json", "dev", "v4")
t("v6 dev  --out summary_dev.md (non-json file)", "summary_dev.md", "dev", "v6")
t("v6 dev  --out tuning_ledger.json (not a run result)", "tuning_ledger.json", "dev", "v6")
t("v6 dev  --out v4.json via different case V4.json", "V4.json", "dev", "v6")
# a result written by an older version has no `variant` key
d = pathlib.Path(tempfile.mkdtemp()); old = d / "old.json"; old.write_text(json.dumps({"split": "test"}))
R.RESULTS = d
t("variant-less old file {split: test}, v6 test --out old.json", "old.json", "test", "v6")
(d / "bad.json").write_text("not json"); t("corrupt file, v6 dev --out bad.json", "bad.json", "dev", "v6")
(d / "l.json").symlink_to(res / "v4.json"); t("symlink l.json -> committed v4.json, v6 test", "l.json", "test", "v6")
