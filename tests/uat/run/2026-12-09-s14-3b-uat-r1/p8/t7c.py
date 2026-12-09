from lib import *
doc=new_doc("T0819x")
r=call("preview_dry_run",doc=doc,operation={"tool":"document_save","args":{}}); print(r["detail"]["message"]); close(doc)
