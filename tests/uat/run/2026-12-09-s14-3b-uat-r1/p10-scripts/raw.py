import json, os, socket, time, sys
U = "/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/"
def disc():
    pid = int(os.popen("pgrep -f '^/opt/freecad/usr/bin/freecad' | head -1").read().strip())
    return json.load(open(U + "rpc-%d.json" % pid))
def hello(token, d):
    return (json.dumps({"jsonrpc": "2.0", "id": 1, "method": "rpc_hello", "params": {"contract_version": d["contract_version"], "client": "uat", "token": token}}) + "\n").encode()
def readline(s, t=10):
    s.settimeout(t); b = b""
    while not b.endswith(b"\n"):
        c = s.recv(65536)
        if not c: return b or None
        b += c
    return b
