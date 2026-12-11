#!/bin/sh
# Host: restart container FreeCAD and wait until /healthz names the new pid.
old=$(curl -s -m 3 http://127.0.0.1:18765/healthz | sed -n 's/.*"freecad_pid":\([0-9]*\).*/\1/p')
docker exec -u cua fcb-desktop sh -c 'fcb-freecad stop >/dev/null 2>&1; fcb-freecad start >/dev/null 2>&1'
for i in $(seq 1 60); do
  new=$(curl -s -m 3 http://127.0.0.1:18765/healthz | sed -n 's/.*"freecad_pid":\([0-9]*\).*/\1/p')
  if [ -n "$new" ] && [ "$new" != "$old" ]; then echo "freecad pid $new"; exit 0; fi
  sleep 3
done
echo "no new FreeCAD"; exit 1
