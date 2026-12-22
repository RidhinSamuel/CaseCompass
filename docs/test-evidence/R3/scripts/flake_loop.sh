#!/bin/bash
LABEL=$1; export REDIS_URL=$2; N=$3; OUT=$4
cd /home/user/wt-retestR3/backend
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/case_r3_test JWT_SECRET_KEY=ci-secret RUN_FUNCTIONAL_TESTS=1 GEMINI_API_KEY=dummy-key RABBITMQ_URL=amqp://guest:guest@localhost:5672/
PY=/home/user/wt-D8/backend/.venv/bin/python
pass=0; fail=0
for i in $(seq $N); do
  o=$($PY -m pytest tests/security/test_rate_limits.py::test_global_llm_cap_holds_under_parallel_burst_across_users -x -q -p no:cacheprovider 2>&1)
  if echo "$o" | grep -q " passed"; then pass=$((pass+1)); else fail=$((fail+1)); echo "--- $LABEL run $i FAILED"; echo "$o" | grep -E "^E |assert" | head -6; fi
done >> $OUT
echo "$LABEL redis=${REDIS_URL} runs=$N pass=$pass fail=$fail" | tee -a $OUT
