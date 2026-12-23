#!/bin/bash
S=/tmp/r3run
cd $S/sc
export PDF_DIR=$S JWT_SECRET_KEY=${JWT_SECRET_KEY:?set a random JWT_SECRET_KEY} DB=case_r3 PYBIN=/home/user/wt-D8/backend/.venv/bin/python RABBITMQ_INGEST_QUEUE=cc.r3.ingest
R=redis://localhost:16393/7
BLOCK0=120 ./run_series.sh quietbig 18711 $R $S/res_qbig.jsonl scen_quiet_big.txt 3
BLOCK0=140 ./run_series.sh quietips 18712 $R $S/res_qips.jsonl scen_quiet_ips.txt 3
echo DONE > $S/res_qdone.txt
