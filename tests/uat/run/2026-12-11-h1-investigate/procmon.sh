#!/bin/bash
# usage inside container: procmon.sh <pid> <outfile> <period>
pid=$1; out=$2; period=${3:-5}
while kill -0 $pid 2>/dev/null; do
  echo "=== $(date -u +%H:%M:%SZ)" >> $out
  for t in /proc/$pid/task/*; do
    tid=${t##*/}
    st=$(cut -d' ' -f3,14,15 $t/stat 2>/dev/null)
    comm=$(cat $t/comm 2>/dev/null)
    wch=$(cat $t/wchan 2>/dev/null)
    echo "$tid [$comm] state,utime,stime=$st wchan=$wch" >> $out
  done
  sleep $period
done
