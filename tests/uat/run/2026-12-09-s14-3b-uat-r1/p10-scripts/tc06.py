import sys, json, socket
sys.path.insert(0, "/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p10-scripts")
from raw import *
d = disc()
def conn(): return socket.create_connection((d["host"], d["port"]), timeout=5)
def req(m, p, i=2): return (json.dumps({"jsonrpc": "2.0", "id": i, "method": m, "params": p}) + "\n").encode()
def call(s, m, p):
    s.settimeout(60); s.sendall(req(m, p)); return json.loads(readline(s, 60))["result"]
a = conn(); a.sendall(hello(d["token"], d)); readline(a)
r = call(a, "document_open", {"path": "/repo/benchmarks/g0/golden-models/cylinder-r5-h20.FCStd"}); print("A open", r["status"], r["structured_content"]["doc"]); h = r["structured_content"]["doc"]; a.close()
b = conn(); b.sendall(hello(d["token"], d)); readline(b)
r = call(b, "query_object", {"doc": h, "object": "Cylinder"}); print("B query_object", r["status"], r["schema"], str(r["structured_content"])[:100])
r = call(b, "document_list", {}); print("B list", r["status"], [x["doc"] for x in r["structured_content"]["documents"]])
r = call(b, "document_close", {"doc": h}); print("B close", r["status"])
r = call(b, "document_list", {}); print("B list2", r["status"], [x["doc"] for x in r["structured_content"]["documents"]])
