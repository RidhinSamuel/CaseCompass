#!/bin/bash
# usage: mut.sh file 'sed-expr' label
cd "$(git rev-parse --show-toplevel)"
f=$1; e=$2; label=$3
cp "$f" "${TMPDIR:-/tmp}/mut-orig.bak"
sed -i "$e" "$f"
if cmp -s "$f" "${TMPDIR:-/tmp}/mut-orig.bak"; then echo "$label: SED DID NOTHING"; exit; fi
cd backend
out=$(uv run pytest -q -p no:cacheprovider tests/unit/test_a3d_proxy_and_pdf_fairness.py::test_memory_budget_has_a_real_margin_and_names_the_supervisor tests/unit/test_a3_retest2.py::test_memory_budget_counts_every_process_in_the_backend_container tests/unit/test_a3_retest_fixes.py::test_default_pdf_budget_fits_the_backend_container_limit 2>&1 | tail -1)
cd ..
cp "${TMPDIR:-/tmp}/mut-orig.bak" "$f"
echo "$label: $out"
