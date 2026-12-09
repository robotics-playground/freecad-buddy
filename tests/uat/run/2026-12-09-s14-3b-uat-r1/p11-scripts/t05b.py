import socket,subprocess,time
from rawp10 import *
d=disc()
subprocess.run("pkill -f 'freecad_buddy.hosts.main serve --mode rpc'",shell=True); time.sleep(2)
print("proxy gone:",subprocess.run("pgrep -f 'hosts.main serve --mode rpc'",shell=True,capture_output=True,text=True).stdout.strip() or "none")
s=socket.create_connection(("127.0.0.1",d["port"]),timeout=5); s.sendall(hello(d["token"],d)); print("hello:",readline(s)); s.close()
