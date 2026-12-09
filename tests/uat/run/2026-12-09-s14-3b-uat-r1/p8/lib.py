import sys, json, time, urllib.request
sys.path.insert(0, "/repo/tests/uat/runner")
from mcp_client import McpClient
import capture
RUN = "/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1"
EV = RUN + "/evidence"
rect = json.load(open(RUN + "/p8/rect.json"))
pid = json.load(urllib.request.urlopen("http://127.0.0.1:8765/healthz"))["freecad_pid"]
win = capture.main_window(pid)["window_id"]
M = McpClient().__enter__()

def call(tool, **a):
    r = M.call(tool, a)
    return r

def show(label, r, n=700):
    print("--", label, json.dumps(r, default=str)[:n])
    return r

def sc(r):
    return r.get("structured_content", r)

def apply(doc, tool, args, **kw):
    p = call("preview_dry_run", doc=doc, operation={"tool": tool, "args": args})
    tok = sc(p).get("preview_id")
    r = call(tool, doc=doc, **args, confirm={"preview_id": tok})
    return p, r, tok

def new_doc(label, pad=False, sketch=True):
    d = call("document_create", label=label)
    doc = sc(d)["doc"]
    apply(doc, "feature_body_create", {"name": "Body"})
    if sketch:
        apply(doc, "sketch_create", {"name": "Sketch", "body": "Body", "plane": "XY"})
        apply(doc, "sketch_add_geometry", {"sketch": "Sketch", **rect})
    if pad:
        apply(doc, "feature_pad", {"body": "Body", "profile": "Sketch", "name": "Pad", "length": {"value": 30, "unit": "mm"}})
    return doc

PAD30 = {"body": "Body", "profile": "Sketch", "name": "Pad", "length": {"value": 30, "unit": "mm"}}

def fit(doc):
    r = call("view_fit_viewport", doc=doc)
    time.sleep(2)
    return r.get("status")

def shot(tc, name):
    f = f"{EV}/tc-08-{tc}-{name}.png"
    capture.capture(pid, win, f)
    print("shot", f.split('/')[-1])

def tree(doc, depth=3):
    return call("query_tree_summary", doc=doc, depth=depth).get("text")

def tmp(doc):
    return sc(call("script_exec", doc=doc, code="import glob, os; from freecad_buddy.usecases.documents import temp_dir; result = glob.glob(os.path.join(temp_dir(), 'FCB_TMP_prev_*'))")).get("value_repr")

def close(doc):
    call("document_close", doc=doc)
