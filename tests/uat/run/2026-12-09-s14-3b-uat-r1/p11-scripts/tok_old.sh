docker exec -u cua fcb-desktop python3 -c "
import json;d=json.load(open('/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/rpc-66621.json'));open('/tmp/tc11-09-oldtok','w').write(d['token']);print('old masked',d['token'][:4],len(d['token']))"
