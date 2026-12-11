import json,socket,subprocess,time
from rawp10 import disc,hello,readline
old=open("/tmp/tc11-09-oldtok").read(); d=disc(); new=d["token"]
print("old",old[:4],len(old),"new",new[:4],len(new),"differ",old!=new)
def conn(): return socket.create_connection(("127.0.0.1",d["port"]),timeout=5)
s=conn(); s.sendall(hello(old,d)); print("old token:",readline(s)); print("recv after:",s.recv(100)); s.close()
s=conn(); dd=dict(d); dd["contract_version"]="99"; s.sendall(hello(old,dd)); print("old+badver:",readline(s)); s.close()
subprocess.run("pkill -f 'hosts.main serve --mode rpc'",shell=True); time.sleep(2)
s=conn(); s.sendall(hello(new,d)); print("new token:",readline(s)); s.close()
import os; print("old pid file exists:",os.path.exists("/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/rpc-66621.json"))
