import sys, json, socket, time, os
sys.path.insert(0, "/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p10-scripts")
from raw import *
d = disc(); pid = d["pid"]
def rss(): return int(os.popen("ps -o rss= -p %d" % pid).read())
def conn(): return socket.create_connection((d["host"], d["port"]), timeout=30)
wb = rss(); print("ws_before KiB", wb)
a = conn(); a.sendall(hello(d["token"], d)); readline(a)
try:
    a.sendall(b'{"x":"' + b"A" * (17 * 1024 * 1024))
except Exception as e: print("send exc", e)
time.sleep(2)
try: r = a.recv(10); print("A next recv", r)
except Exception as e: print("A recv exc", type(e).__name__)
wa = rss(); print("ws_after KiB", wa, "diff bytes", (wa - wb) * 1024, "limit 104857600")
b = conn(); b.sendall(hello(d["token"], d)); readline(b)
b.sendall(b"\xff\xfe\xfa not utf8 \x80\n"); time.sleep(1)
try: print("B next recv", b.recv(100))
except Exception as e: print("B recv exc", type(e).__name__)
c = conn(); c.sendall(hello(d["token"], d)); print("C cv", json.loads(readline(c))["result"]["contract_version"])
c.sendall((json.dumps({"jsonrpc":"2.0","id":2,"method":"document_list","params":{}})+"\n").encode()); print("C status", json.loads(readline(c))["result"]["status"])
r2 = {"jsonrpc":"2.0","id":3,"method":"script_exec","params":{"doc":"fcb-doc:PKhv6yiFnxYKMDk6NzpDTA","code":"result=1"}}
c.sendall((json.dumps(r2)+"\n").encode()); x = json.loads(readline(c, 30)); print("C mutation", x.get("result", x).get("status"), str(x.get("result", x).get("detail"))[:120])
