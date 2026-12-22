cd <repo>/backend
T="tests/unit/test_eval_metrics.py tests/unit/test_eval_dataset.py tests/unit/test_eval_guard.py tests/smoke/test_eval_smoke.py"
run() { # name file sedexpr
  cp $2 <scratch>/mut.bak
  sed -i "$3" $2
  if cmp -s $2 <scratch>/mut.bak; then echo "$1: MUTATION NOT APPLIED"; return; fi
  r=$(uv run pytest $T -q -p no:cacheprovider --no-cov 2>&1 | tail -1)
  cp <scratch>/mut.bak $2
  case "$r" in *failed*|*error*) echo "$1: KILLED ($r)";; *) echo "$1: SURVIVED ($r)";; esac
}
run M6_split_mod eval/common.py 's/% 1000/% 999/'
run M7_dev_share0.4 eval/common.py 's|^DEV_SHARE = 1 / 3|DEV_SHARE = 0.4|'
run M16_split_le eval/common.py 's/if h < DEV_SHARE/if h <= DEV_SHARE/'
run M16b eval/common.py 's/return "dev" if h < DEV_SHARE \* 1000/return "dev" if h <= DEV_SHARE * 1000/'
git status --short
