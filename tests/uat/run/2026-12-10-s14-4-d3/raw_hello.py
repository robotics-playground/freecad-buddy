"""Send rpc_hello to the listener and time the answer. The proxy holds the session, so a live
accept thread answers with the busy refusal; no answer means no Python thread of FreeCAD runs."""
import glob, json, socket, sys, time
rec = json.load(open(sorted(glob.glob("/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/rpc-*.json"))[-1]))
limit = float(sys.argv[1]) if len(sys.argv) > 1 else 20
t = time.time()
s = socket.create_connection((rec["host"], rec["port"]), timeout=5)
s.sendall((json.dumps({"jsonrpc":"2.0","id":1,"method":"rpc_hello","params":{"contract_version":"1","client":"raw","token":rec["token"]}})+"\n").encode())
s.settimeout(limit)
try:
    print("answer after", round(time.time()-t,2), "s:", s.recv(4096)[:120])
except socket.timeout:
    print("NO ANSWER within", limit, "s")
