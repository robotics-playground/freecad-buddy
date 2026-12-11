from lib import *
doc=[d["doc"] for d in sc(call("document_list"))["documents"]][0]
print(fit(doc)); shot("18","after"); close(doc); print(call("document_list"))
