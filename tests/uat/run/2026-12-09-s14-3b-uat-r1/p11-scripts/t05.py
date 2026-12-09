import json,os,socket,subprocess,sys,time,glob
from rawp10 import *
d=disc(); port=d["port"]
def sh(c): 
    r=subprocess.run(c,shell=True,capture_output=True,text=True); return (r.stdout+r.stderr).strip(), r.returncode
print("ss:",sh(f"ss -ltnp | grep ':{port} ' | grep LISTEN"))
print("ss lines:",sh(f"ss -ltn | grep -c ':{port} '"))
print("host field:",d["host"])
lan=sys.argv[1]
t=time.time()
try:
    s=socket.create_connection((lan,port),timeout=5); print("LAN connect: CONNECTED (unexpected)"); s.close()
except Exception as e: print("LAN connect:",type(e).__name__,e, round(time.time()-t,2))
print("nc:",sh(f"nc -zv -w 3 {lan} {port}"))
# raw hello while proxy holds
s=socket.create_connection(("127.0.0.1",port),timeout=5); s.sendall(hello(d["token"],d)); print("hello with proxy:",readline(s)); s.close()
print("with proxy stopped? proxy pid:",sh("pgrep -f 'freecad_buddy.hosts.main serve --mode rpc'")[0])
