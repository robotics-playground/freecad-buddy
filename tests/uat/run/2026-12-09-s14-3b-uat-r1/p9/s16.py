import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import os
h=begin("16","box-10-20-30")
n0=len(sc(docs())["documents"])
for p in (RUN+"/evidence/tc-09-16-nope-missing.FCStd",RUN+"/evidence/tc-09-16-no_such_dir/x.FCStd","","/repo/AGENTS.md"):
    x=call("document_open",path=p); print("open",repr(p[-40:]),x.get("status"),(x.get("detail") or {}).get("message","")[:150],"doc" in (x.get("structured_content") or {}))
print("docs",n0,len(sc(docs())["documents"]))
after("16",h,[h],sa=True)
