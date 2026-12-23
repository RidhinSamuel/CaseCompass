#!/bin/bash
# R4 driver: runall.sh   (needs JWT_SECRET_KEY). PDF dirs under /var/tmp/r4: pdf_dev (the developer's 115,321-byte honest100.pdf),
# pdf_r3 (the R3 tester's 155,397-byte file), pdf_mine (this tester's 167,140-byte file); all hold hostile.pdf one-page.pdf many400.pdf v1..v6.pdf.
S=/var/tmp/r4; H=$(cd "$(dirname "$0")" && pwd)
export DB=case_r4 PYBIN=/home/user/wt-D13/backend/.venv/bin/python RABBITMQ_INGEST_QUEUE=cc.r4.ingest RABBITMQ_URL=amqp://guest:guest@localhost:15674/ GEMINI_API_KEY=dummy-not-a-real-key
export QUIET_BUSY=35 QUIET_WAIT=900
R=redis://localhost:16394/5
echo "start $(date +%T) load $(cat /proc/loadavg)" >> $S/load.txt
PDF_DIR=$S/pdf_dev BLOCK0=10 $H/run_series.sh victim 18812 $R $S/res_victim.jsonl $H/scen_victim.txt 3
PDF_DIR=$S/pdf_dev BLOCK0=40 $H/run_series.sh big 18811 $R $S/res_big.jsonl $H/scen_big.txt 3
echo "after big $(date +%T) load $(cat /proc/loadavg)" >> $S/load.txt
PDF_DIR=$S/pdf_dev BLOCK0=70 $H/run_series.sh variants 18816 $R $S/res_variants.jsonl $H/scen_variants.txt 2
echo "after variants $(date +%T) load $(cat /proc/loadavg)" >> $S/load.txt
PDF_DIR=$S/pdf_dev BLOCK0=100 $H/run_series.sh bigv 18813 $R $S/res_bigv.jsonl $H/scen_bigv.txt 2
PDF_DIR=$S/pdf_r3 BLOCK0=110 $H/run_series.sh bigr3 18814 $R $S/res_bigr3.jsonl $H/scen_big2.txt 2
PDF_DIR=$S/pdf_mine BLOCK0=120 $H/run_series.sh bigmine 18815 $R $S/res_bigmine.jsonl $H/scen_big2.txt 2
echo "end $(date +%T) load $(cat /proc/loadavg)" >> $S/load.txt
echo DONE > $S/done.txt
