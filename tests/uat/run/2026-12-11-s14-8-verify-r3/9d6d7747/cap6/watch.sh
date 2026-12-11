#!/bin/sh
# Log any other freecadcmd in the container every 5 s while timing runs.
while true; do docker exec fcb-desktop sh -c 'ps -eo args | grep freecadcmd | grep -v grep' >> "$1" 2>/dev/null; sleep 5; done
