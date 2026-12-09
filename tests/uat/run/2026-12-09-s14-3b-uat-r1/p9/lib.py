import sys, json, time, urllib.request
sys.path.insert(0, "/repo/tests/uat/runner")
from mcp_client import McpClient
import capture
RUN = "/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1"
EV = RUN + "/evidence"
GM = "/repo/benchmarks/g0/golden-models"
pid = json.load(urllib.request.urlopen("http://127.0.0.1:8765/healthz"))["freecad_pid"]
win = capture.main_window(pid)["window_id"]
M = McpClient().__enter__()
def call(tool, **a): return M.call(tool, a)
def sc(r): return r.get("structured_content", r)
def show(label, r, n=600):
    print("--", label, json.dumps(r, default=str)[:n]); return r
def show_all():
    capture.invoke_menu(pid, win, ("View", "Visibility", "Show All Objects")); time.sleep(1)
def gui_fit():
    st = capture.cua("get_window_state", {"pid": pid, "window_id": win, "include_screenshot": False})
    el = [e for e in st["elements"] if e.get("label") == "Fit All" and e.get("role") in ("push button","button","tool button","toggle button")] or [e for e in st["elements"] if e.get("label") == "Fit All"]
    r = capture.cua("click", {"pid": pid, "window_id": win, "element_token": el[0]["element_token"]})
    time.sleep(2); return "gui:" + str(r.get("route"))
def fit(doc, use_mcp=True):
    out = None
    if use_mcp:
        r = call("view_fit_viewport", doc=doc); out = r.get("status")
        if out != "OK": print("MCP fit", json.dumps(r)[:200])
    if out != "OK": out = (out or "") + "->" + gui_fit()
    time.sleep(2); return out
def shot(tc, name):
    f = f"{EV}/tc-09-{tc}-{name}.png"; capture.capture(pid, win, f); print("shot", f.split('/')[-1])
def openm(name):
    r = call("document_open", path=f"{GM}/{name}.FCStd"); show("open " + name, r, 200); return sc(r)["doc"]
def titles():
    return [w["title"] for w in capture.cua("list_windows", {"pid": pid})["windows"]]
def docs(): return call("document_list")
def after(tc, h, close_docs=(), sa=True):
    sa and show_all(); print("fit", fit(h)); shot(tc, "after"); print("titles", titles())
    for d in close_docs: show("close", call("document_close", doc=d), 150)
def r(label, x, n=260):
    print(f"## {label}: is_error={x.get('is_error')} status={x.get('status')} sc_present={'structured_content' in x} text={str(x.get('text'))[:n]!r} detail={json.dumps(x.get('detail'))[:n]}")
    return x
def begin(tc, model):
    h = openm(model); show_all(); print("fit", fit(h)); shot(tc, "before"); print("H", h); return h
