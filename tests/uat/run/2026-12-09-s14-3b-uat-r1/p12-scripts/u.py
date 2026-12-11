import sys,json,subprocess,re,time,os
CUA="/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-09-s14-3b-uat-r1/p12-scripts/cua.sh"
EV="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/"
def sh(c): return subprocess.run(c,shell=True,capture_output=True,text=True).stdout.strip()
def cua(tool,a):
    o=subprocess.run(["bash",CUA,tool,json.dumps(a)],capture_output=True,text=True).stdout
    try: return json.loads(o)
    except Exception: return {"raw":o}
def pid(): return int(sh("docker exec -u cua fcb-desktop pgrep -f '^/opt/freecad/usr/bin/freecad' | head -1"))
def wins(p=None):
    return cua("list_windows",{"pid":p or pid()}).get("windows",[])
def main_win(p=None):
    w=wins(p); m=[x for x in w if x["title"].startswith("FreeCAD") or x["width"]>1000]
    return (m or w)[0]
def snap(p=None,w=None,png=None):
    p=p or pid(); w=w or main_win(p)["window_id"]
    a={"pid":p,"window_id":w}
    if png: a["screenshot_out_file"]=EV+png
    else: a["include_screenshot"]=False
    return cua("get_window_state",a)
def find(rx,role=None,s=None,**kw):
    s=s or snap()
    r=[]
    for e in s.get("elements",[]):
        if re.search(rx,e.get("label","") or "") and (role is None or e.get("role")==role): r.append(e)
    return r,s
def show(e): return {k:e.get(k) for k in ("element_index","element_token","role","label","enabled","frame","selected","actions")}
def press(rx,role=None,**kw):
    r,s=find(rx,role)
    if not r: print("NOTFOUND",rx); return
    p=pid(); w=main_win(p)["window_id"]
    print(json.dumps(cua("click",{"pid":p,"window_id":w,"element_token":r[0]["element_token"]}))[:300])
def conv(e,s):
    # convert frame centre to screenshot px
    W=main_win()
    f=e["frame"]
    return ((f["x"]+f["w"]/2-W["x"])*s["screenshot_width"]/W["width"],(f["y"]+f["h"]/2-W["y"])*s["screenshot_height"]/W["height"])
def off(): cua("move_cursor",{"x":1590,"y":1010,"scope":"desktop"}); time.sleep(1)
def cap(name):
    off(); s=snap(png=name); 
    print({k:s.get(k) for k in ("screenshot_width","screenshot_height","screenshot_out_file","element_count","degraded")}); return s
if __name__=="__main__":
    c=sys.argv[1]
    if c=="find":
        r,_=find(sys.argv[2],sys.argv[3] if len(sys.argv)>3 else None)
        for e in r[:40]: print(json.dumps(show(e)))
    elif c=="press": press(sys.argv[2],sys.argv[3] if len(sys.argv)>3 else None)
    elif c=="cap": cap(sys.argv[2])
    elif c=="wins":
        for w in wins(): print(w["window_id"],w["title"],w["width"],w["height"],w["x"],w["y"])
    elif c=="tree":
        s=snap()
        for e in s["elements"]:
            if e["role"] in("tree item",) : print(json.dumps(show(e)))
def dlg(value):
    p=pid()
    for w in wins(p):
        if w["width"]<400:
            s=cua("get_window_state",{"pid":p,"window_id":w["window_id"],"include_screenshot":False})
            sp=[e for e in s["elements"] if e["role"]=="spin box"]
            ok=[e for e in s["elements"] if e["role"]=="push button" and e["label"]=="OK"]
            if sp and ok:
                cua("set_value",{"pid":p,"window_id":w["window_id"],"element_token":sp[0]["element_token"],"value":value})
                cua("click",{"pid":p,"window_id":w["window_id"],"element_token":ok[0]["element_token"]})
                return w["title"]
    return None
def fg(x,y,**kw):
    p=pid(); w=main_win(p)["window_id"]
    a={"pid":p,"window_id":w,"x":x,"y":y,"delivery_mode":"foreground"}; a.update(kw)
    return cua("click",a)
