#!/bin/bash
E="docker exec -u cua fcb-desktop"
echo "freecad pid: $($E pgrep -f '^/opt/freecad/usr/bin/freecad' | tr '\n' ' ')"
echo "8765: $($E sh -c 'ss -ltnp | grep ":8765"' | cut -c1-110)"
echo "dir: $($E ls /home/cua/.local/share/FreeCAD/v26-3/freecad-buddy | tr '\n' ' ')"
