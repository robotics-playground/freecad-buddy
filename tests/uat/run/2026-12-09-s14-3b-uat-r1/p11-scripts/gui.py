import json,subprocess,sys,os,time
D=os.path.dirname(os.path.abspath(__file__))
C="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/"
def cua(tool,args):
    r=subprocess.run([D+"/cua.sh",tool,json.dumps(args)],capture_output=True,text=True)
    return r.stdout+r.stderr
def win():
    out=subprocess.run(["docker","exec","-u","cua","fcb-desktop","pgrep","-f","^/opt/freecad/usr/bin/freecad"],capture_output=True,text=True).stdout.split()[0]
    pid=int(out)
    w=json.loads(cua("list_windows",{"pid":pid}))["windows"]
    return pid,w[0]["window_id"],w[0]["title"]
def leaf(label):
    pid,wid,_=win()
    s=json.loads(cua("get_window_state",{"pid":pid,"window_id":wid,"include_screenshot":False}))
    els=s.get("structuredContent",s).get("elements") or s.get("elements")
    for e in els:
        if e.get("label")==label and "menu" in e.get("role",""):
            return cua("click",{"pid":pid,"element_token":e["element_token"]})
    return "no leaf "+label
def cap(name):
    pid,wid,t=win()
    cua("get_window_state",{"pid":pid,"window_id":wid,"include_accessibility_tree":False,"screenshot_out_file":C+name})
    return t
if __name__=="__main__":
    a=sys.argv[1]
    if a=="leaf": print(leaf(sys.argv[2]))
    elif a=="cap": print(cap(sys.argv[2]))
    elif a=="win": print(win())
