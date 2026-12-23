#!/bin/bash
cd /var/tmp/r4
echo "start $(date +%T) load $(cat /proc/loadavg)" >> flake_summary.txt
./runflake.sh 0 100 a_nodelay_n100 >> flake_summary.txt
echo "after a $(date +%T) load $(cat /proc/loadavg)" >> flake_summary.txt
# CPU load: 4 busy loops of my own (stopped afterwards by pid)
BP=""; for i in 1 2 3 4; do python3 -c "while True: pass" & BP="$BP $!"; done
./runflake.sh 0 100 b_cpuload4_n100 >> flake_summary.txt
echo "after b $(date +%T) load $(cat /proc/loadavg)" >> flake_summary.txt
kill $BP
./runflake.sh 10 100 c_apidelay10ms_n100 >> flake_summary.txt
echo "after c $(date +%T) load $(cat /proc/loadavg)" >> flake_summary.txt
WAIT_BEFORE_GOTO=1 ./runflake.sh 30 50 d_apidelay30ms_waitbeforegoto_n50 >> flake_summary.txt
echo "end $(date +%T) load $(cat /proc/loadavg)" >> flake_summary.txt
