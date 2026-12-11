import sys, time, json, socket
sys.path.insert(0, "/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p10-scripts")
from raw import *
d = disc(); print("pid", d["pid"], d["host"], d["port"])
t0 = time.time(); s = socket.create_connection((d["host"], d["port"]), timeout=5); print("B connect ok", round(time.time() - t0, 3))
t0 = time.time(); s.sendall(hello(d["token"], d)); r = readline(s); print("B first frame", round(time.time() - t0, 3), r)
try: print("B next recv", s.recv(10))
except Exception as e: print("B next recv exc", e)
c = socket.create_connection((d["host"], d["port"]), timeout=5); c.sendall(hello("wrong", d)); print("C first frame", readline(c))
