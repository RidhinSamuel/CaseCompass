#!/bin/bash
S=/tmp/r3run
cd $S/sc
export PDF_DIR=$S JWT_SECRET_KEY=${JWT_SECRET_KEY:?set a random JWT_SECRET_KEY} DB=case_r3 PYBIN=/home/user/wt-D8/backend/.venv/bin/python
R=redis://localhost:16393/6
# 2 API-start series per group; each uses its own port and address block
BLOCK0=10 ./run_series.sh pile 18701 $R $S/res_pile.jsonl scen_pile3.txt 2
BLOCK0=30 ./run_series.sh big 18702 $R $S/res_big.jsonl scen_big_all.txt 2
BLOCK0=60 ./run_series.sh ips 18703 $R $S/res_ips.jsonl scen_ips3.txt 3
BLOCK0=80 ./run_series.sh mp 18704 $R $S/res_mp.jsonl scen_mp.txt 2
echo ALLDONE > $S/res_done.txt
