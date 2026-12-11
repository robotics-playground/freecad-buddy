from lib import *
import json
o=call("document_open",path="/repo/benchmarks/g0/golden-models/box-10-20-30.FCStd"); print(o["status"]); doc=sc(o)["doc"]
capture.invoke_menu(pid,win,("View","Visibility","Show All Objects")); time.sleep(1)
print(fit(doc)); shot("18","before")
