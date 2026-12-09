import socket,subprocess,time,os,json
from rawp10 import *
d=disc(); U="/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/"
print("file:",os.path.basename(glob:=__import__('glob').glob(U+"rpc-*.json")[0]),"pid",d["pid"])
print("mode:",oct(os.stat(U+"rpc-%d.json"%d["pid"]).st_mode&0o777))
print("token masked:",d["token"][:4],len(d["token"]),"cv",d["contract_version"])
print("files:",len(__import__('glob').glob(U+"rpc-*.json")))
subprocess.run("pkill -f 'hosts.main serve --mode rpc'",shell=True); time.sleep(2)
s=socket.create_connection(("127.0.0.1",d["port"]),timeout=5); s.sendall(hello("wrong"+d["token"][5:],d))
r=readline(s); print("wrong token:",r); 
try: print("recv after:",s.recv(100))
except Exception as e: print("recv exc",e)
