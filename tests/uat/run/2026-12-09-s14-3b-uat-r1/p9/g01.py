import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
h=openm("box-10-20-30"); show_all(); print("fit",fit(h)); shot("01","before"); print(h)
