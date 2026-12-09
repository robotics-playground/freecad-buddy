import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
ids=json.load(open(RUN+"/p9/h09.txt")); H=ids["H"]
print("title start",titles())
for i in range(5):
    if "box-10-20-30" in " ".join(titles()): break
    st=capture.cua("get_window_state",{"pid":pid,"window_id":win,"include_screenshot":False})
    leaf=capture._menu_leaf(st["elements"],("Windows","Next"))
    x=capture.cua("click",{"pid":pid,"window_id":win,"element_token":leaf["element_token"]}); print("press",x.get("route"),x.get("effect")); time.sleep(1.5)
print("title end",titles())
print("fitr",call("view_fit_viewport",doc=H).get("status")); show_all(); print("fit",fit(H)); shot("09","after")
for d in (ids["L"],ids["S"],H): show("close",call("document_close",doc=d),100)
print(docs().get("text"))
