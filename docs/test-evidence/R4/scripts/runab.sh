#!/bin/bash
# R4 A/B: the R3 tester's 155,397-byte honest 100-page file at 8 and 16 flooding addresses, code before the T-R3-6 fix
# (58ab667, "old") against the code under test ("new"), three alternating rounds on the same box.
S=/var/tmp/r4; H=$(cd "$(dirname "$0")" && pwd)
export DB=case_r4 PYBIN=/home/user/wt-D13/backend/.venv/bin/python RABBITMQ_INGEST_QUEUE=cc.r4.ingest RABBITMQ_URL=amqp://guest:guest@localhost:15674/ GEMINI_API_KEY=dummy-not-a-real-key
export QUIET_BUSY=35 QUIET_WAIT=900 PDF_DIR=$S/pdf_r3
R=redis://localhost:16394/5
B=140
for round in 1 2 3; do
  for v in old new; do
    if [ $v = old ]; then export BACKEND_DIR=/home/user/wt-retestR4-old/backend; else export BACKEND_DIR=/home/user/wt-retestR4/backend; fi
    BLOCK0=$B $H/run_series.sh ab_$v 188$((20 + round)) $R $S/res_ab_$v.jsonl $H/scen_big2.txt 1
    B=$((B+3))
  done
done
echo DONE > $S/done_ab.txt
