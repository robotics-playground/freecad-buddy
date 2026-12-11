import u,sys,time
name=sys.argv[1]
p=u.pid(); w=u.main_win()["window_id"]
s=u.snap()
cb=[e for e in s["elements"] if e["role"]=="combo box" and e.get("label") in ("Part","Part Design","Sketcher")][0]
u.cua("click",{"pid":p,"window_id":w,"element_token":cb["element_token"]}); time.sleep(1.5)
s2=u.snap(png="tc-12-10-wb-tmp.png")
li=[e for e in s2["elements"] if e["role"]=="list item" and e.get("label")==name and e.get("frame") and e["frame"]["w"]==261]
e=li[0]; print(u.show(e)["frame"])
x,y=u.conv(e,s2); print(x,y)
print(u.cua("click",{"pid":p,"window_id":w,"x":x,"y":y,"delivery_mode":"foreground"}))
u.off(); time.sleep(2)
