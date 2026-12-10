import json, socket, time, sys
host, port, token = sys.argv[1], int(sys.argv[2]), sys.argv[3]
def hello(tok):
    s = socket.create_connection((host, port), timeout=5)
    t0 = time.monotonic()
    s.sendall((json.dumps({"jsonrpc":"2.0","id":1,"method":"rpc_hello","params":{"contract_version":"1","client":"uat-tc-10-03","token":tok}})+"\n").encode())
    buf = b""
    while b"\n" not in buf:
        c = s.recv(65536)
        if not c: break
        buf += c
    dt = time.monotonic() - t0
    frame = buf.split(b"\n")[0].decode()
    s.settimeout(5)
    try: nxt = s.recv(10)
    except Exception as e: nxt = repr(e)
    return dt, frame, nxt
print("B", hello(token))
print("C", hello("wrong-token"))
