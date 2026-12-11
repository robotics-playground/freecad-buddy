import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
tc,model=sys.argv[1],sys.argv[2]
h=openm(model); show_all(); print("fit",fit(h)); shot(tc,"before"); print("H",h, "docs", [d for d in sc(docs())["documents"]][:5])
