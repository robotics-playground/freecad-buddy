import sys, json, socket
sys.path.insert(0, "/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p10-scripts")
from raw import *
d = disc()
def conn(): return socket.create_connection((d["host"], d["port"]), timeout=5)
def req(m, i=2): return (json.dumps({"jsonrpc": "2.0", "id": i, "method": m, "params": {}}) + "\n").encode()
a = conn(); a.sendall(hello(d["token"], d)); r = json.loads(readline(a)); print("A hello keys", list(r.get("result", r)))
a.sendall(req("document_list")); print("A doc_list", readline(a)[:120]); a.close()
b = conn(); b.sendall(req("document_list")); print("B", readline(b)); print("B next recv", b.recv(10))
c = conn(); c.sendall(hello(d["token"], d)); r = json.loads(readline(c)); print("C hello", r["result"]["contract_version"])
c.sendall(req("document_list")); r = json.loads(readline(c)); print("C status", r["result"]["status"] if "result" in r else r)
