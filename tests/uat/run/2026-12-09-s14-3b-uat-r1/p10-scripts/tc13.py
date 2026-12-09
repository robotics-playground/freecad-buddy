import sys, json, socket, time
sys.path.insert(0, "/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p10-scripts")
from raw import *
d = disc()
def conn(): return socket.create_connection((d["host"], d["port"]), timeout=5)
a = conn(); a.sendall(hello(d["token"], d)); print("A hello", list(json.loads(readline(a))["result"]))
a.sendall(b'{"jsonrpc":"2.0","id":2,"method":"document_list","params":{'); a.close(); print("A closed mid-frame"); time.sleep(1)
c = conn(); c.sendall(hello(d["token"], d)); print("C hello cv", json.loads(readline(c))["result"]["contract_version"])
c.sendall((json.dumps({"jsonrpc":"2.0","id":2,"method":"document_list","params":{}})+"\n").encode()); print("C status", json.loads(readline(c))["result"]["status"])
