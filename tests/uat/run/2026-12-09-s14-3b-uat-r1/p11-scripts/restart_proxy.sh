#!/bin/bash
U=/home/cua/.local/share/FreeCAD/v26-3
docker exec -d -u cua -e FREECAD_BUDDY_AUTO_APPROVE=1 -e FREECAD_BUDDY_SCRIPT_EXEC=${1:-1} -e FREECAD_BUDDY_UNATTENDED= -e FREECAD_BUDDY_SCRIPT_EXEC_UNATTENDED= -e FREECAD_BUDDY_AUDIT_LOG=$U/freecad-buddy/audit.jsonl -e FREECAD_BUDDY_WORKDIR=$U/freecad-buddy/workdir fcb-desktop $U/FreeCADBuddy/venv/bin/python -m freecad_buddy.hosts.main serve --mode rpc --transport http
