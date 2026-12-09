---
title: 'Integration Design — MCP <-> FreeCAD Bridge'
status: final
date: '2026-11-24'
ad-refs: [AD-1, AD-2, AD-3, AD-4, AD-5, AD-11, AD-12, AD-17, AD-20, AD-24, AD-26, AD-27, AD-37, AD-38]
sources:
  - _bmad-output/planning-artifacts/research/technical-freecad-gui-freeze-mcp-performance-research-2026-12-09.md
  - _bmad-output/planning-artifacts/research/technical-mcp-embedding-freecad-gui-process-research-2026-07-20.md
  - _bmad-output/planning-artifacts/research/technical-offscreen-screenshot-freecadcmd-research-2026-07-20.md
  - _bmad-output/planning-artifacts/research/technical-freecad-version-matrix-research-2026-07-20.md
  - _bmad-output/planning-artifacts/research/technical-headless-freecad-ci-research-2026-07-20.md
---

# Integration Design: MCP <-> FreeCAD

How the external MCP server reaches FreeCAD in both run modes, per **AD-2** (topology + main-thread marshaling), **AD-3** (transport + auth), **AD-11** (version shim), **AD-12** (stdlib-only in-FreeCAD). Governing rule (research, high confidence): *I/O may live on any thread; every call that reads or mutates FreeCAD state executes on the Qt main thread under the GIL.*

## 1. Topology

| Mode | Processes | FreeCAD call path |
| --- | --- | --- |
| **GUI** | External MCP process + FreeCAD GUI process (addon-hosted RPC listener) | RPC → listener serving thread → marshal → Qt main thread |
| **Headless H1** (canonical, AD-2) | Front MCP process (stdio) + worker child process (same interpreter, `import FreeCAD` as module, conda env) | RPC → worker listener, inline dispatch on the worker main thread |
| **Headless H2** (fallback, not built) | H1 topology with `FreeCADCmd` as the worker interpreter | as H1 |

H1 is the GUI topology minus Qt: the front plays the proxy, the worker plays FreeCAD. The process boundary is what makes a call budget real — FreeCAD never releases the GIL during a C++ operation, so no thread inside the FreeCAD process can time it out (AD-2). H2 is the same topology for an interpreter that cannot `import FreeCAD` (AppImage, interpreter mismatch): the worker runs under `FreeCADCmd`. Same use-case implementations in all modes (AD-2).

Per **AD-12**, everything that runs inside the FreeCAD process — `contracts/rpc.py`, `adapters/rpc_listener.py`, `adapters/marshal.py`, `usecases/*`, `hosts/gui_addon/*`, `hosts/headless/worker.py` — imports **stdlib + FreeCAD API only** (Qt via FreeCAD's bundled PySide, confined to `hosts/` per AD-1). `mcp`, trimesh, etc. exist only in the external uv-managed process.

## 2. RPC Wire Contract (`contracts/rpc.py`, per AD-2)

Both sides import this module; neither invents framing. Stdlib-encodable throughout (`json`, `dataclasses`).

### 2.1 Framing

- **NDJSON over TCP, localhost**: one JSON-RPC 2.0 object per line, UTF-8, `\n`-terminated. `json.dumps` emits no raw newlines, so framing is unambiguous. Max frame 16 MiB (guards against runaway base64; render payloads use file paths / `resource_link` instead, AD-10 spirit).
- Requests are processed **strictly sequentially per server** (single in-flight call globally). This implements AD-20 single-writer serialization at the transport layer for Phase 0; per-document queues are a later optimization behind the same contract.
- **The call queue lives outside FreeCAD (AD-27).** The process that owns the `RpcClient` — the MCP proxy in GUI mode, the front process in headless mode — queues tool calls and sends FreeCAD one call at a time. Nothing inside FreeCAD can enforce a queue limit while a recompute holds the GIL (§3.3), so the queue limit, the busy refusal and progress reports belong to that process (§2.4).

### 2.2 Handshake (versioned, per AD-2; token, per AD-3)

First frame on every connection MUST be `rpc_hello`; anything else → error `-32002`, connection closed.

```json
// client → server
{"jsonrpc":"2.0","id":0,"method":"rpc_hello",
 "params":{"contract_version":"1","token":"<per-session token>"}}
// server → client
{"jsonrpc":"2.0","id":0,"result":{
  "contract_version":"1","server":"freecad-buddy-listener",
  "freecad_version":"26.3.0","python_version":"3.11.9",
  "capabilities":{"gui":true,"qt_loop":true,"render":"gui_constructed",
                   "element_map":true,"varset":true,"exec_enabled":false}}}
```

- Token: `secrets.token_urlsafe(32)`, generated once per listener start (session = host lifetime), compared with `hmac.compare_digest`. Mismatch → `-32000`, close. (AD-3)
- `contract_version` mismatch → `-32004` with server's supported versions in `error.data`; client refuses to proceed. Bump the version on any frame/field semantic change.
- `capabilities` drive tool registration on the MCP side: e.g. `render:"none"` → screenshot tools report unavailable rather than failing at call time; `element_map:false` → TNP audit returns `UNSUPPORTED` (AD-7 via AD-11 probe); `exec_enabled` reflects AD-4 registration (`script_exec` is unregistered when false); `gui:false` → `feature_freeze`/`feature_unfreeze` are unregistered (AD-38).

### 2.3 Requests, responses, errors

- **Method names mirror the use-case surface** (spine naming convention): `query_*`, `document_*`, `sketch_*`, `feature_*`, `export_*`, `preview_*`, `verify_*` (in-FreeCAD legs only, e.g. the AD-9 self-read), `script_exec` (gated), plus `rpc_hello`, `rpc_ping`, `rpc_capabilities`.
- `params` is the tool's parameter object; every document-touching method carries an explicit document handle (**AD-20** — no implicit `ActiveDocument`).
- **`result` is always a `ResultEnvelope`** (contracts-owned, AD-17 closed status set). Domain failures — recompute errors, invalid input, verify failures, marshal timeout — are envelopes, never JSON-RPC errors.
- **JSON-RPC `error` is protocol-layer only:**

| Code | Meaning |
| --- | --- |
| -32700 / -32600 / -32601 / -32602 | parse / invalid request / method not found / invalid params |
| -32000 | auth failed (bad/missing token), or `bridge busy: another client session is active` (AD-26, §3.2) |
| -32002 | handshake required (first frame not `rpc_hello`) |
| -32003 | server shutting down |
| -32004 | contract version unsupported |

### 2.4 Timeouts (single source: method registry)

| Budget | Default | Notes |
| --- | --- | --- |
| TCP connect | 2 s | client side |
| `rpc_hello` | 5 s | client read budget; the listener closes a connection that sends no hello within it (§3.2) |
| Queue limit, `RpcClient` owner | 60 s | time a call may wait in the queue before it is sent; `FREECAD_BUDDY_QUEUE_LIMIT_S`, GUI preference `QueueLimit` (§3.1) |
| Run budget, per call | method `timeout_s` (default 30 s; mutation/recompute methods 120 s; render 60 s); `script_exec`: the call's `timeout_s` (§2.5) | starts when the call is sent |
| Call (read) timeout, GUI proxy | the call's run budget + 5 s fixed margin | set per call, never a global constant |
| Call (read) timeout, H1 front | the call's run budget | the bound; the worker's inline marshal never times out |
| Marshal timeout, server | the call's run budget | per-`RpcMethod` override |

Marshal timeout returns an envelope `status:"TIMEOUT"` with `detail:{"marshal_timeout":true,"maybe_still_running":true}` — see §7.

**Queue limit and run limit are separate (AD-27).** The `RpcClient` owner (§2.1) holds each call in its queue while an earlier call is in flight. A call still in the queue at its queue limit is refused with envelope `TIMEOUT`, `detail.code` `bridge.busy` and `detail.data.started:false`. That call was never sent, so it causes no quarantine and no document-suspect mark, and the caller may send it again. Only a call that was sent and passed its run budget is quarantined. Because the read timeout follows the call's run budget, a `script_exec` with `timeout_s` 600 s is not cut at a fixed client limit. No new status member is added (AD-17).

**Progress while queued or running (AD-27).** When the client's `tools/call` carries a `progressToken`, the process that owns the queue (the MCP proxy, or the H1 front in headless mode) sends `notifications/progress` every 5 s while the call waits or runs. Each notification says `queued` or `running` and the elapsed seconds. The proxy is a separate process, so it can report while FreeCAD holds the GIL. Without a `progressToken` the proxy sends nothing.

**H1 bound and quarantine (AD-27).** In H1 the worker's marshal is inline and never times out; the bound is the front's read timeout, set per call to the call's run budget. After a timeout the front quarantines the session: every call is refused without dispatch, within 0.1 s (the probe's re-ask wait, below), with `TIMEOUT` and `detail.data.quarantined:true`. When the abandoned body has run its run budget again past the timeout (2× budget), refusals become `WORKER_CRASHED` with a message to restart the headless host. The quarantine lifts when the worker accepts a hello from the front's probe connection. The worker accepts a hello only after the old session's serving loop has returned, and that loop is single-threaded, so acceptance proves the body returned. A busy refusal (§3.2) means not yet. A busy answer is only as recent as the probe that got it, so on the next call the front opens a new probe and waits 0.1 s for its answer; an idle worker accepts a hello in well under 1 ms. The front never kills the worker on escalation, so no open document is lost.

### 2.5 Method registry (`adapters/rpc_dispatch.py`)

```python
@dataclass(frozen=True)
class RpcMethod:
    name: str                                  # "feature_pad"
    handler: Callable[..., ResultEnvelope]     # usecase entry
    timeout_s: float = 30.0
    mutating: bool = False                     # also the source of the MCP readOnlyHint (AD-37)
    needs_main_thread: bool = True             # False only for pure listener-side ops (rpc_ping)

class MethodRegistry:
    def register(self, method: RpcMethod) -> None: ...
    def dispatch(self, name: str, params: dict) -> ResultEnvelope: ...
```

`dispatch` is the single error boundary: it maps use-case exceptions onto the AD-17 closed set (`INVALID_INPUT` for validation errors, `RECOMPUTE_ERROR` for FreeCAD/recompute failures, `TIMEOUT` for marshal expiry; anything unexpected → `RECOMPUTE_ERROR` with `detail.unexpected=true`; `script_exec` catches its script's exception inside the bracket and returns `INVALID_INPUT` with `detail.code` `exec.python_error` itself (AD-5), so `dispatch` never sees that exception; `script_exec` logs the traceback to stderr as `dispatch` does) and always attaches machine detail: exception class, message, truncated traceback. Tracebacks also go to stderr (AD-3 logging rule). `script_exec` is registered unless the operator turns it off — `FREECAD_BUDDY_SCRIPT_EXEC`, or in GUI mode the **Allow script_exec** preference with the variable unset — or the run is marked unattended without opt-in (AD-4), and every invocation is appended to the audit log (AD-17).

**Run budgets (AD-4).** Typed tools keep the catalog-fixed `timeout_s`. `script_exec` takes its run budget from its own `timeout_s` parameter: default 120 s, capped by the operator maximum `FREECAD_BUDDY_SCRIPT_EXEC_MAX_TIMEOUT` (default 600 s; also an operator preference, same precedence as the other operator settings). A value over the cap is `INVALID_INPUT`, never silently clamped. The validated value is the run budget for the marshal timeout and the read timeout (§2.4).

**Read-only annotation (AD-37).** The MCP server publishes every tool with the MCP annotation `readOnlyHint`, set to `not mutating` from the catalog spec in `hosts/tool_catalog.py`. There is no second hand-kept list. A client may then run read tools side by side; the `RpcClient` owner still sends FreeCAD one call at a time (§2.1). No answer is served from a cache outside FreeCAD: every read goes to FreeCAD.

### 2.6 Discovery (connection file)

The listener writes `<FreeCAD user app data>/freecad-buddy/rpc-<pid>.json` (mode `0600`):

```json
{"schema":1,"pid":12345,"host":"127.0.0.1","port":43717,
 "token":"...","freecad_version":"26.3.0","started":"2026-07-21T09:00:00Z"}
```

Port: `FREECAD_BUDDY_RPC_PORT` env if set, else ephemeral (`bind(0)`, actual port written to the file). Bind is `127.0.0.1` only; remote bind is explicit operator opt-in (AD-3). External server discovers by reading the newest file whose `pid` is alive (the GUI proxy then pins that record, §3.1); a listener deletes its own file on clean shutdown, deletes the files of dead pids when it binds (a file whose pid is unreadable, not an integer, or reported alive stays), and clients skip a file on liveness failure.

## 3. GUI Mode

### 3.1 Addon lifecycle (`hosts/gui_addon/InitGui.py`)

Race documented in research §4.4 (community addon crash: bridge started before `FreeCAD.GuiUp`): start is **deferred and gated**.

```python
# InitGui.py — executed by FreeCAD at GUI startup
class FreeCADBuddyWorkbench(Gui.Workbench):
    MenuText = "FreeCAD Buddy"
    def Initialize(self):  # commands/panel registration only; no listener work here
        ...
Gui.addWorkbench(FreeCADBuddyWorkbench())

def _deferred_start():
    if not FreeCAD.GuiUp:
        QtCore.QTimer.singleShot(500, _deferred_start)   # re-poll until GUI is up
        return
    from freecad_buddy.hosts.gui_addon.bootstrap import start_bridge
    start_bridge()                                        # builds pump, marshal, registry, listener

QtCore.QTimer.singleShot(0, _deferred_start)
```

`InitGui.py` also registers `PreferencesPage` from `hosts/gui_addon/preferences.py` with `Gui.addPreferencePage`. Tool calls read its `RoundToDisplay` value on every call, so a change applies without a restart. The page also holds the operator settings, stored under `User parameter:BaseApp/Preferences/Mod/FreeCADBuddy`:

| Field | Key | Default | Variable that overrides it |
| --- | --- | --- | --- |
| Auto-approve mutations | `AutoApprove` | on | `FREECAD_BUDDY_AUTO_APPROVE` |
| Allow script_exec | `ScriptExec` | on | `FREECAD_BUDDY_SCRIPT_EXEC` |
| Start the MCP server with FreeCAD | `AutoStartMcp` | on | `FREECAD_BUDDY_NO_AUTO_MCP` (off writes `1`) |
| MCP command | `McpCommand` | empty | `FREECAD_BUDDY_MCP_CMD` |
| uv path | `UvPath` | empty (`uv` on `PATH`) | none |
| Audit log file | `AuditLogPath` | empty | `FREECAD_BUDDY_AUDIT_LOG` |
| Queue limit (seconds) | `QueueLimit` | 60 | `FREECAD_BUDDY_QUEUE_LIMIT_S` |
| `script_exec` maximum run budget (seconds) | `ScriptExecMaxTimeout` | 600 | `FREECAD_BUDDY_SCRIPT_EXEC_MAX_TIMEOUT` |

`start_bridge` reads them once, right after it configures logging. `usecases/operator_settings.resolve_env_overlay` applies the precedence: a variable that is set wins, else the preference, else the default. The result goes into `os.environ` before the temp sweep and the capability read, so every reader and the proxy child see one effective value. When nothing sets them, the audit log is `<FreeCAD user app data>/freecad-buddy/audit.jsonl` and the workdir `<FreeCAD user app data>/freecad-buddy/workdir`, so the GUI host never depends on its working directory. `addon.log` records the effective values in one `operator settings:` line. A change needs a FreeCAD restart.

`start_bridge()` (idempotent): create `QtMainThreadExecutor` (§3.3) on the main thread → build `MethodRegistry` from usecases → generate session token → start `RpcListener` accept thread → write connection file → **auto-spawn the external MCP HTTP proxy** (`freecad-buddy serve --mode rpc --transport http`, port 8765) as a child process so opening FreeCAD is the only step to reach the bridge over MCP. The proxy runs in an **external venv** interpreter (it imports `mcp`, forbidden in-FreeCAD per AD-12). The launch command resolves in this order, with no env vars needed:

1. `FREECAD_BUDDY_MCP_CMD` (or the **MCP command** preference) — a verbatim override.
2. The repo `.venv`/`venv` python, **auto-discovered from the addon's own install path** — walk from the package `__file__` to the repo root (a built copy finds the venv through the `repo-root.txt` marker written by `build_addon.py`) and run its serve module directly. This is the dev install.
3. `FREECAD_BUDDY_REPO`/`FREECAD_BUDDY_SRC` + `uv` — a legacy fallback.
4. The **managed venv** `<FreeCAD user app data>/FreeCADBuddy/venv`, when its `freecad-buddy-wheel.sha256` marker equals the SHA-256 of the wheel in `<addon>/wheels/`. This is the release install.
5. A release install with `uv` found (the **uv path** preference, else `PATH`) and no current managed venv: `hosts/gui_addon/managed_venv.provision` builds it on a daemon thread (`uv venv --clear --python >=3.11`, then `uv pip install` the bundled wheel; marker written last), then the thread spawns the proxy. A lock file `FreeCADBuddy/venv.lock` lets one FreeCAD instance provision while another skips; a lock older than 10 min is taken over. `uv` output goes to `freecad-buddy/provision.log`. The thread never touches Qt; `stop_bridge` sets its cancel event and joins it before it terminates the proxy. A changed wheel (an upgrade) fails the marker check and provisions again.
6. Else one log line says why; with a bundled wheel but no `uv`, it names the **uv path** preference.

A failed spawn or provisioning is logged and leaves the RPC listener up. Skipped when `FREECAD_BUDDY_NO_AUTO_MCP` is set (or the **Start the MCP server with FreeCAD** preference is off), or when `:8765` stays held (below). The addon never imports `mcp`; it only spawns the process (consistent with AD-2 — the addon starts the listener, the MCP protocol server is external). Shutdown hook (workbench deactivate / app quit): terminate the proxy child, stop listener, delete connection file.

**Proxy identity (AD-2, AD-24).** The proxy is bound to one FreeCAD:

- **Pin.** At start, the proxy's `RpcClient(pin=True)` pins the newest live discovery record. The addon writes that record before it spawns the proxy, so the pin is the spawning FreeCAD even when no tool is ever called. A proxy started before any FreeCAD pins on its first connect. A proxy run by hand (`serve --mode rpc --transport http`) works the same way: it pins its FreeCAD and exits with it. After the pin, the client reconnects only to a live record with the same `pid` and `token`. It never moves to a newer FreeCAD; when the pinned record is gone, calls return `WORKER_CRASHED`.
- **Watchdog.** A daemon thread checks the pinned `pid` once a second (`usecases/process.pid_alive`). When that FreeCAD is gone, the proxy logs one WARNING line to `mcp-proxy.log`, waits 1 s so that a call that failed with the FreeCAD can deliver its `WORKER_CRASHED` reply, and ends with `os._exit(0)`. It does not use a graceful uvicorn shutdown, because that waits for open MCP streams. The port is free within about 2 s of the kill. The pin uses the discovery record's `pid`, not the proxy's parent pid: on Windows the venv launcher starts a second python, so the parent is not FreeCAD.
- **`GET /healthz`** returns `200` with `{"service": "freecad-buddy-mcp-proxy", "freecad_pid": <pinned pid>, "session_id": <first 16 hex of SHA-256(token)>}`. Both values are `null` before a pin. The body never holds the token, a path, or an environment value. `contracts/rpc.MCP_PROXY_SERVICE` holds the service name for both sides.
- **Already-served check.** At start, when `:8765` accepts a TCP connect, the addon never reuses what it finds. On a daemon thread (`start_bridge` runs on the Qt main thread), it probes `/healthz` with stdlib `http.client` (1 s timeout):

| `:8765` holder | Addon behavior |
| --- | --- |
| Free | Spawn as normal |
| `/healthz` absent, no answer in 1 s, not `200`, or another `service` | Another program, or a proxy from an older build that the operator may be ending: wait up to 10 s for the port to free, then spawn; still held → ERROR `port 8765 is still held by another program …`; no spawn |
| freecad-buddy proxy, `freecad_pid` alive | ERROR naming that pid; no spawn |
| freecad-buddy proxy, `freecad_pid` `null` | Unpinned proxy; its watchdog never ends it. ERROR `held by an MCP proxy that serves no FreeCAD` at once; no wait, no spawn |
| freecad-buddy proxy, `freecad_pid` dead | Wait up to 10 s for the port to free (its watchdog ends it), then spawn; still held → ERROR `still held by an orphan MCP proxy … End that process by hand`; no spawn |

The addon reads the pid from `/healthz` only to log it and to test liveness. It never ends a process it did not spawn. The provisioning thread runs the same check before it spawns. `stop_bridge` sets the cancel event and joins the thread, so the 10 s wait ends at once on quit, and the thread checks the event again right before it spawns. The RPC listener is up in every row.

### 3.2 RPC listener (`adapters/rpc_listener.py`, stdlib only)

`socket` + `threading`; no Qt imports (AD-1/AD-12 — Qt lives in the host-provided executor).

```python
class RpcListener:
    def __init__(self, registry: MethodRegistry, marshal: Marshal,
                 token: str, host: str = "127.0.0.1", port: int = 0): ...
    def start_threaded(self) -> tuple[str, int]:
        """GUI mode: accept thread and serving loop, each on a daemon thread;
        returns (host, bound_port)."""
    def serve_forever_inline(self) -> tuple[str, int]:
        """Headless worker: accept thread on a daemon thread, serving loop on the calling (main)
        thread until stop(); returns (host, bound_port)."""
    def stop(self) -> None: ...
```

Two threads serve one client session at a time (AD-26):

- **Accept thread** (daemon, always at `accept()` between handshakes). It runs the handshake of every connection with a 5 s hello deadline, the client's `rpc_hello` budget (§2.4). A connection that sends no hello in time is closed and logged once at WARNING. The token check and the version check run first, so an unauthenticated caller learns nothing about the session. Then an authenticated hello while no session is active becomes the session: the accept thread answers it and hands the connection to the serving loop. An authenticated hello while a session is active waits up to 0.2 s for that session to end, then gets `-32000` with the message `bridge busy: another client session is active` and is closed. The wait admits a client that reconnects right after it closed its own session, before the serving loop has read the end of the old connection.
- **Serving loop** (the thread that blocks on the Qt marshal in GUI mode; the worker main thread in headless mode). It serves the session: read NDJSON frames → for each request, `marshal.call(lambda: registry.dispatch(name, params), timeout_s)` → write response frame. One request in flight at a time (§2.1). The session is active from its hello reply until its connection closes. There is no idle timeout for an authenticated session.

`stop()` closes the listening socket, which ends the accept thread, and wakes an idle serving loop. A serving loop with a session returns when that session's connection closes.

The external client (`adapters/rpc_client.py`) reports the busy refusal as `WORKER_CRASHED` whose message is the busy message, and does not retry.

### 3.3 Main-thread marshal (`adapters/marshal.py` + host pump)

Split so the queue/blocking logic stays stdlib (adapters) and Qt stays in `hosts/` (AD-1). Pattern mirrors FreeCAD's own `Mod/Web` server (`QTcpServer` + `postEvent` → `customEvent` on main thread) and `MainThreadSignalConfig::invoke` — we reuse the proven mechanism, not invent one.

```python
# adapters/marshal.py — stdlib only
class Executor(Protocol):
    def submit(self, fn: Callable[[], None]) -> None:
        """Schedule fn on the FreeCAD execution thread. Thread-safe."""

class InlineExecutor:
    def submit(self, fn): fn()          # headless: no Qt loop, already on main thread

class MarshalTimeout(Exception): ...

class Marshal:
    def __init__(self, executor: Executor): ...
    def call(self, fn: Callable[[], T], timeout_s: float) -> T:
        """Wrap fn to capture result/exception + set a threading.Event; executor.submit;
        wait(timeout_s). On timeout raise MarshalTimeout — fn MAY still execute later;
        the wrapper marks the session 'document-suspect' when it eventually runs."""
```

```python
# hosts/gui_addon/pump.py — Qt allowed here (AD-1)
_CALL = QtCore.QEvent.Type(QtCore.QEvent.registerEventType())

class _CallEvent(QtCore.QEvent):
    def __init__(self, fn): super().__init__(_CALL); self.fn = fn

class QtMainThreadExecutor(QtCore.QObject):     # constructed ON the main thread
    def submit(self, fn):                        # called from listener thread
        QtCore.QCoreApplication.postEvent(self, _CallEvent(fn))  # thread-safe
    def customEvent(self, ev):                   # runs on Qt main thread
        ev.fn()
```

**Blocking semantics & GIL.** The listener thread blocks on the event; the marshaled callable runs on the Qt main thread where the GIL is implicitly held for pure-Python use-case code (no explicit `PyGILState` needed on this path — that is a C++-side concern). Consequences, accepted and documented:

- While a call runs, the Qt event loop is blocked → the GUI freezes for the op's duration. Tools must stay atomic/short; long recomputes are an accepted freeze (research §3), surfaced to the user by the addon panel.
- Use cases must **never** call `QApplication.processEvents()` (re-entrancy: a second RPC frame could interleave mid-transaction, violating AD-5/AD-20).
- No thread inside FreeCAD can serve a call during a recompute. `Document::recompute` holds the GIL for the whole rebuild. Under the FreeCAD 26.3 async recompute the worker thread holds the GIL, and the main thread stalls in `PythonCommand::isActive` while it waits for the GIL (`src/Gui/Command.cpp`, research 2026-12-09 E6/E7). A listener thread, a pump, or a cache inside FreeCAD is therefore blocked for the same time. This is why the queue, the queue limit and progress reports live in the `RpcClient` owner (§2.1, §2.4).
- With a FreeCAD GUI app alive, a property write from a non-main thread blocks on the main thread (`src/Gui/Application.cpp:520` `setHooks`; `src/App/Application.cpp:838-843`). Any future path that starts a GUI app inside the headless worker must not run tool bodies on a worker thread. The headless render path starts no GUI app (§6).
- The 26.3 async-recompute worker threads change nothing else here: all tools default to main-thread execution; worker-side reads are out of scope until a `canRecomputeOnWorker()` capability probe justifies them.

### 3.4 GUI call path

```mermaid
sequenceDiagram
    participant C as MCP client
    participant F as MCP server (external proc)
    participant L as RPC listener (serving thread)
    participant Q as Qt main thread (FreeCAD GUI)
    C->>F: tools/call feature_pad (progressToken)
    Note over F: queue: one call sent at a time<br/>queue limit 60 s → TIMEOUT bridge.busy<br/>notifications/progress every 5 s
    F->>L: NDJSON {method:"feature_pad", params:{doc,...}}  (token session)
    L->>Q: marshal.call → postEvent(_CallEvent)
    activate Q
    Note over Q: customEvent → registry.dispatch<br/>usecase runs AD-5 transaction<br/>GIL held, GUI frozen for duration
    Q-->>L: result / exception → ResultEnvelope, Event.set()
    deactivate Q
    L-->>F: NDJSON {result: ResultEnvelope}
    F-->>C: structuredContent + text mirror
```

### 3.5 Error propagation

Three layers, strictly separated: (1) use-case/domain outcome → `ResultEnvelope` status + detail (AD-17), produced at the `dispatch` boundary on the main thread, serialized back verbatim; (2) marshal timeout → envelope `TIMEOUT` built listener-side; (3) transport/protocol → JSON-RPC error codes (§2.3). The external MCP server maps envelopes 1:1 into MCP tool results — it never re-interprets or upgrades a status.

## 4. Headless Mode

### 4.1 H1 — front process + FreeCAD worker (canonical, AD-2)

Two processes, one interpreter: the conda-env Python matching the FreeCAD leg (`freecad` conda package, pinned exactly to `freecad=26.3`, AD-11; verify `import FreeCAD` — the feedstock `PYTHONPATH`/`.pth` wrinkle is a Phase 0 spike item). Transport to the MCP client: stdio (AD-3), stderr-only logging in both processes.

- **Front** (`hosts/headless/entry.py`): serves MCP over stdio and never imports FreeCAD. It spawns the worker with `sys.executable`, generates the session token and hands it to the worker directly, not through the discovery file, which belongs to GUI mode. It is the worker's only client (AD-26). It owns the call queue and the queue limit (§2.1, §2.4), and it forwards each tool call over RPC with the call's run budget as its read timeout. It holds the quarantine and document-suspect state (§2.4), because only it observes a timeout. Mesh-verify oracle legs run here, as in the GUI proxy (AD-9).
- **Worker** (`hosts/headless/worker.py`, stdlib + FreeCAD only, AD-12, although `mcp` is installed in the same interpreter): builds the registry → `Marshal(InlineExecutor())` → `RpcListener(...).serve_forever_inline()` — a blocking single-threaded loop on its main thread, so inline dispatch *is* main-thread execution and the offscreen render rig keeps its `QGuiApplication` on that thread. Its listener gets no audit sink: the front writes the adapter audit pairs, including the audited `script_exec`-off denial, the non-string `doc` refusal and the document-suspect refusal. The worker writes only the records that the mutation bracket and the camera fit write themselves (`confirm.set_approval_sink`, `view_fit.set_audit_sink`). Both processes resolve the same audit file and append to it one call at a time, so each call's records stay in order. It writes no discovery file. Capability flags report `gui:false, qt_loop:false`.
- **Lifecycle:** when the front ends (stdin EOF), it waits at most 5 s for the worker to exit, then ends it, logs once at ERROR and exits with code 1. When the worker exits on its own, every next call returns `WORKER_CRASHED` and the front does not restart it.

### 4.2 H2 — `FreeCADCmd` worker (not built)

```
FreeCADCmd worker.py            # or: xvfb-run -a FreeCADCmd worker.py (render leg)
```

The H1 topology with `FreeCADCmd` as the worker interpreter, for an interpreter that cannot `import FreeCAD`. No Qt loop exists in `FreeCADCmd` (research §4.1), so `MainThreadSignalConfig::isMainThread()` is trivially true on the serve loop.

### 4.3 Capability flags (handshake `capabilities`, also `rpc_capabilities` method)

| Flag | Probe (never version strings — AD-11) |
| --- | --- |
| `gui` | `FreeCAD.GuiUp`; `false` leaves `feature_freeze`/`feature_unfreeze` unregistered (AD-38) |
| `qt_loop` | `QCoreApplication.instance() is not None` (probed by host, reported to listener) |
| `render` | detection ladder result §6: `"gui_constructed" \| "offscreen" \| "none"` |
| `element_map` | `shim.element_map_available()` |
| `varset` | `shim` VarSet probe (façade reports `varset` vs `spreadsheet` backend) |
| `exec_enabled` | `FREECAD_BUDDY_SCRIPT_EXEC` env; in GUI mode the **Allow script_exec** preference fills it when unset; off in a run marked `FREECAD_BUDDY_UNATTENDED=1` unless `FREECAD_BUDDY_SCRIPT_EXEC_UNATTENDED=1` (AD-4) |

## 5. Version Shim (`usecases/shim.py`, AD-11)

One module owns every version-sensitive call; capability probes cached per process (`functools.lru_cache`). Capability probes, never version-string comparisons, gate behavior.

**Supported version (AD-11).** FreeCAD 26.3.x only, in blocking CI and in the UAT container. CI pins `freecad=26.3` exactly on conda-forge: the dev build `2026.09.16` sorts above 26.3, so a loose spec installs it. The canary runs the next FreeCAD development line from the weekly GitHub AppImage builds and is allowed to fail. FreeCAD 1.1.x and older are unsupported. Fine-grained recompute (`BaseApp/Preferences/General/FineGrainedRecompute`, default true) is relied on.

All version findings for the supported FreeCAD 26.3.x build (the `Support`→`AttachmentSupport` rename PR #12714 predates it; VarSet limited exposure issue #12531) reduce to:

```python
def get_attachment(obj) -> list:
    """Read attachment refs; probes hasattr(obj, 'AttachmentSupport').
    Raises ShimUnsupported if it does not exist."""

def set_attachment(obj, refs: list, map_mode: str = "FlatFace") -> None: ...

@lru_cache(maxsize=1)
def element_map_available() -> bool:
    """True iff Part.TopoShape has getElementHistory AND a probe shape yields a
    non-empty ElementMap. Hard-gates the TNP audit (AD-7): False → UNSUPPORTED,
    never a clean verdict."""

def element_map_version(shape) -> str | None:
    """shape.ElementMapVersion if present; recorded in every report banner."""

def type_string(kind: str) -> str:
    """Closed table: 'pad' → 'PartDesign::Pad', 'sketch' → 'Sketcher::SketchObject',
    'varset' → 'App::VarSet', 'lcs' → 'App::LocalCoordinateSystem', ...
    KeyError = programming error, not a runtime probe."""

def driving_dimensions(doc, name: str) -> DrivingDims:
    """Façade over App::VarSet (preferred; probed by attempting addObject) with
    Spreadsheet fallback. DrivingDims: .set(name, value, unit) / .get(name) /
    .names() / .backend -> 'varset' | 'spreadsheet'."""

def is_frozen(obj) -> bool:
    """True iff obj.getStatusString() == "Freezed" (verified on 26.3). An object in error
    reports its error text first, so it reads False here and the bridge reports it as in
    error. The one frozen-object detector (AD-38)."""

def capability_banner() -> dict:
    """{'freecad_version', 'element_map', 'element_map_version', 'varset_backend', ...}
    — embedded in every ValidationReport banner (spine conventions)."""
```

**Freeze tools (AD-38, GUI host only).** `feature_freeze` and `feature_unfreeze` drive FreeCAD's own `Std_ToggleFreeze`, the only freeze path FreeCAD 26.3 exposes. They are registered only when the `gui` capability is true (§4.3). Each call runs on the Qt main thread through the marshal:

1. Use `shim.is_frozen` to find the named objects whose state differs from the request. When none differ, the call changes nothing (the tools are idempotent).
2. Save the human's selection, then set the selection to exactly those objects.
3. Run `Std_ToggleFreeze` once.
4. Restore the human's selection.

The selection and command calls need `FreeCADGui`, so per AD-1 that code lives in `hosts/gui_addon/`. `Std_ToggleFreeze` opens its own `Toggle freeze` transaction (`src/Gui/CommandFeat.cpp`). A freeze call is therefore its own audited step outside the AD-5 bracket: no snapshot, no post-verify, and never a batch step (AD-36). Freeze state is a status bit, not a property, so `abortTransaction` and `document_undo` do not revert it, and the fingerprint does not see it. Every mutation result lists the frozen objects of its document, and `verify_*` and `export_*` add a warning when a frozen object is in scope, because its shape can be out of date. `feature_unfreeze` triggers one rebuild of the object.

## 6. Screenshot / Render Integration

Render code runs where FreeCAD lives. The **capability probe** sits in `adapters/render_probe.py` (the AD-1 carve-out, whitelisted by exact path in `scripts/check_imports.py`); the two implementations live in `hosts/` behind a `RenderPort` protocol injected into the registry at host startup, keeping `usecases/` free of Gui imports.

**Detection ladder** (run once per process, result cached → `render` capability flag):

1. `FreeCAD.GuiUp` → **`gui_constructed`**: the constructed-scene renderer (below) runs on the main thread using the GUI process's existing GL context. Whole-viewport `saveImage` remains available as a `mode:"viewport"` variant (captures exactly what the user sees), but the constructed scene is the default — it honors view control without touching the user's viewport.
2. Else lazy `import FreeCADGui` succeeds → **immediately** call `FreeCADGui.setupWithoutGUI()` (mandatory ordering; issue #16407 class of crashes) → ensure `QtGui.QGuiApplication` exists (needed for the GL context) → attempt an 8×8 probe render of a `coin.SoSeparator`. Success → **`offscreen`** (same constructed-scene renderer).
3. Import failure, no GL context, or probe render failure → **`none`**: screenshot tools report unavailable; `preview_dry_run` omits its optional image (AD-10 structured diff remains the mandatory payload).

**Constructed-scene view control** (serves `query_screenshot.view` — mcp-tools-design §3.9). The scene is assembled per call, so include/exclude/transparency/focus never mutate document state, `Visibility` properties, or the live viewport:

- **Include/exclude:** only listed (or all-visible-minus-excluded) objects get a subgraph — hiding is simply not adding it. In GUI mode the subgraph is `subgraphFromObject(obj)`. In headless mode it is built from the shape (see the offscreen path below). The container and datum rule applies to both paths. The default (no `include`) set additionally excludes container and datum types — `PartDesign::Body`, `App::Origin`/`App::Line`/`App::Plane`/`App::Point` — whose view-provider subgraph faults in a headless renderer (an Access violation that also corrupts the Coin library for every later object, so it cannot be caught and recovered); the default renders the shape-bearing leaf features instead. An explicit `include` naming such an object overrides the skip.
- **Style overrides:** each styled object's subgraph is wrapped in its own `SoSeparator` with a prepended `coin.SoMaterial` (transparency 0–1, optional diffuse color); highlight = a distinct accent material on the resolved target's subgraph.
- **Focus framing:** resolve the focus selector to a sub-shape (same selector resolution as tool inputs), take its `BoundBox` grown by ~20 % margin, and aim the camera with `camera.pointAt`/orientation preset then `viewAll` against a proxy bbox cube — instead of `viewAll` on the whole scene root.
- **Camera presets:** iso/front/top/… map to fixed `SbRotation`s (iso = the `make_snapshot.py` axonometric quaternion); `custom` takes a quaternion.
- GUI mode runs this on the main thread via the marshal (Coin is GUI-thread-affine); headless runs it inline.

**Two scene sources, one renderer.** GUI mode (a live `Gui::Application`) takes each object's subgraph from `FreeCADGui.subgraphFromObject`. Headless mode builds the subgraph itself and never calls `subgraphFromObject`. Reason: on FreeCAD 26.3 a console `import FreeCADGui` is bootstrap-only (`src/Main/FreeCADGuiPy.cpp:70-76`), and `subgraphFromObject` exists only after `Gui::Application(true)` (`FreeCADGui.showMainWindow()`), which `setupWithoutGUI()` excludes (`src/Gui/ApplicationPy.cpp:293`). Starting a GUI app in the worker is not an option: it installs main-thread hooks, a property write from a non-main thread then blocks, and the `script_exec` thread executor deadlocks (see §3.3). Measured in the `fcb-desktop` container (26.3): the constructed scene renders a 200×200 box in 0.49 s, with no GUI app, no deadlock and no teardown crash.

**Offscreen path** (`adapters/render_probe.py` — the AD-1 Qt carve-out; adapted from FreeCAD's first-party `src/Tools/make_snapshot.py`). The headless scene source, sketched:

```python
def render_offscreen(doc, out_path: str, width: int = 1920, height: int = 1920,
                     orientation: str = "iso") -> RenderResult:
    # FreeCADGui.setupWithoutGUI() already done by probe; no Gui::Application exists
    root = coin.SoSeparator()
    root.addChild(camera); add_lighting(root, orientation)   # see "Lighting rig" below
    for obj in visible_objects(doc):                        # leaf shapes only — never a Body/datum
        root.addChild(scene_from_shape(obj.Shape))          # faces: tessellate -> SoIndexedFaceSet; edges/wires (sketches): SoIndexedLineSet
    camera.viewAll(root, coin.SbViewportRegion(width, height))
    off = FreeCADGui.SoQtOffscreenRenderer(width, height)    # NEVER raw pivy SoOffscreenRenderer (#13356)
    off.setNumPasses(configured_msaa_samples())              # anti-aliasing from FreeCAD's own pref
    off.render(root); off.writeToImage(out_path)             # QImage saver → PNG
```

**Lighting rig (AD-34 — every camera must render a visible face).** The invariant is two-sided: a face must render neither black nor white, but at a tone separable from the background. The rig is **one** `SoDirectionalLight` aimed **off** the pure view axis, plus a `SoEnvironment` ambient term:

```python
offset = coin.SbVec3f(0.55, 0.38, -1.0); offset.normalize()   # NOT (0, 0, -1)
light = coin.SoDirectionalLight()
light.direction.setValue(coin.SbRotation(*orientation).multVec(offset))
light.intensity.setValue(0.80)
env = coin.SoEnvironment(); env.ambientIntensity.setValue(0.70)
root.addChild(env); root.addChild(light)
```

- **Why off-axis:** aimed exactly along the view axis, an axis-aligned camera's visible face has a normal anti-parallel to the light, the diffuse term degenerates, and ambient alone saturates the near-white default material to pure white — a PNG carrying no shape information beyond its outline. FreeCAD's own viewport headlight is not exactly camera-parallel, which is why the live viewport shades these views correctly.
- **Exactly one light.** Measured under `SoQtOffscreenRenderer` (FreeCAD 1.1.1): a second `SoDirectionalLight` — any direction, intensity, or child order — returns every axis-aligned camera to pure white. An on-axis key plus an angled fill is therefore **not** a usable variant of this rig.
- **The offset has a cliff, not a falloff:** `(0.25, 0.18)` still renders `front` white; `(0.30, 0.20)` lights it. The shipped value sits well past that threshold.
- **Ambient and headlight intensity are set by the band ceiling, not by viewport match.** The ceiling comes from the brightest default material: FreeCAD's stock diffuse `(0.8, 0.8, 0.9)` (`App/Material.cpp`), which every fresh profile and CI renders with. An axis-aligned view takes most of its tone from the headlight and `iso` much less, so dimming the headlight to 0.80 pulls the brightest views down about twice as fast as `iso`. Measured on llvmpipe, FreeCAD 1.1.3: the brightest camera (`right`) reads 205.3 and `iso` reads `rgb(127,127,136)`. The MCP render is a constructed scene; its face shading is not required to match the live viewport.
- **Acceptance is two-sided** (`tests/infc/test_screenshot.py::CameraToneTest`), across all named cameras plus `custom`: mean interior tone differs from the background by **≥ 24/255 on at least one channel** *and* lies within **`[20, 235]` on every channel**, over **≥ 500 interior samples** (non-background pixels inside the middle 80 % of each axis). A one-sided "not black" test passes the white-face defect; a one-sided "not white" test re-admits the black-face defect.

**Anti-aliasing (config-driven, not hard-coded):** the offscreen render uses the same multisample count the user configured for the live 3D viewport, read from FreeCAD's own preference — group `User parameter:BaseApp/Preferences/View`, key `AntiAliasing` — and applied via `SoQtOffscreenRenderer.setNumPasses` (which sets the FBO and GL-context sample count, `Gui/SoFCOffscreenRenderer.cpp`). The stored value is the `Gui::AntiAliasing` **enum value, which is NOT sequential** — from `Gui/Multisample.h`: `None=0, MSAA1x=1, MSAA2x=2, MSAA4x=3, MSAA6x=5, MSAA8x=4` — so it maps to samples `{0:0, 1:1, 2:2, 3:4, 4:8, 5:6}`, never by array index. A build without `setNumPasses`, or an enum value of 0/1, falls back to a single sample. This mapping was confirmed against the FreeCAD source under `docs/references/FreeCAD`, not assumed — see the source-verify standard.

**Measurement scope.** The FreeCAD 1.1.1 measurements above stay valid as the rig rules (one light, off-axis offset, two-sided tone band). The pixel baselines and the tone numbers are re-measured on 26.3 in story 14.3b, because the headless scene is now built from tessellated shapes.

CI render leg: `xvfb-run -a -s "-screen 0 1024x768x24"` + `LIBGL_ALWAYS_SOFTWARE=1` + `MESA_LOADER_DRIVER_OVERRIDE=llvmpipe` (FreeCAD's own CI recipe); a separate CI job that blocks merges (spine environments). One `SoQtOffscreenRenderer` + one `QGuiApplication` reused per process (leaking-singleton note in `SoFCOffscreenRenderer.h`). `QT_QPA_PLATFORM=offscreen` is secondary, validated per-image — historically no usable GL context.

## 7. Failure Modes

| Failure | Detection | Behavior |
| --- | --- | --- |
| Listener down / not started | TCP connect refused, or connection file absent/stale (`pid` dead) | MCP tool returns envelope `WORKER_CRASHED` + detail `{"rpc":"unreachable"}`; client guidance: start/restart the addon. No auto-retry beyond one reconnect attempt. |
| Stale connection file | `pid` liveness check fails | Skip file; report as listener-down. Listener deletes own file on clean stop. |
| FreeCAD killed uncleanly (GUI) | proxy watchdog: pinned `pid` dead | Proxy logs once and exits within about 2 s, freeing `:8765`; it never adopts a newer FreeCAD (§3.1). |
| `:8765` held at addon start (GUI) | TCP connect succeeds; `/healthz` probe | Never reused. Live proxy of another FreeCAD, or an unpinned proxy → ERROR, no spawn; orphan proxy or a holder without `/healthz` → wait up to 10 s, then spawn or ERROR. Listener stays up (§3.1). |
| Auth token mismatch | `rpc_hello` compare fails | JSON-RPC `-32000`, connection closed, attempt logged to stderr. |
| Contract version mismatch | handshake check | `-32004` + supported list; external server refuses session, surfaces upgrade instruction. |
| FreeCAD busy (long recompute / modal dialog / prior call running) | `RpcClient` owner queue: the call waits while an earlier call is in flight (§2.4) | Call waits its turn, with `notifications/progress` (`queued`) every 5 s when the client sent a `progressToken`. At the queue limit (default 60 s) → `TIMEOUT`, `detail.code` `bridge.busy`, `detail.data.started:false`; never sent, so no quarantine and no document-suspect mark, and the caller may send it again. A sent call is bounded by its run budget. No preemption. |
| `script_exec` `timeout_s` over the operator maximum | `script_exec` input check against `FREECAD_BUDDY_SCRIPT_EXEC_MAX_TIMEOUT` (default 600 s) | `INVALID_INPUT`; the value is never clamped and the script does not run (§2.5). |
| Second client while a session is active (AD-26) | accept thread: authenticated `rpc_hello` while a session is active | After a 0.2 s wait for the session to end: `-32000` `bridge busy: another client session is active` in under 1 s, connection closed, session undisturbed. The client returns `WORKER_CRASHED` with that message and does not retry. A wrong token still gets `auth failed`. |
| Connection sends no `rpc_hello` | accept thread: 5 s hello deadline | Connection closed, logged once at WARNING. Other clients wait at most that deadline for their own handshake. |
| Worker process exits (H1) | front's RPC connection drops or the worker process has ended | Envelope `WORKER_CRASHED`; the front does not restart the worker; the operator restarts the headless host. |
| Call while a timed-out body runs (H1) | front holds an abandoned call | Refused without dispatch within 0.1 s (the probe's re-ask wait): `TIMEOUT`, `quarantined:true` (AD-27, §2.4). Lifts when the worker accepts a hello from the front's probe. |
| Abandoned body past 2× budget (H1) | front quarantine clock | Refusals become `WORKER_CRASHED` with a message to restart the headless host; the worker is not killed. |
| Marshal timeout (sent call) | `Event.wait(run budget)` expires | Envelope `TIMEOUT`, `maybe_still_running:true`; session marked **document-suspect** — next mutation on that document is refused until a `query_*` fingerprint check (AD-6) confirms state. Never blind-retry a mutation. |
| Use-case exception | dispatch boundary | Mapped to AD-17 closed set + traceback detail; AD-5 transaction protocol has already aborted + verified rollback before the envelope is built. |
| `GuiUp` never true / addon start race | `_deferred_start` re-poll loop | Listener simply never starts before GUI is up; poll continues (bounded: give up + stderr warning after 60 s). |
| Version probe fails (`element_map_available()` false) | shim probe at startup | Capability `element_map:false`; TNP audit reports `UNSUPPORTED`, never clean (AD-7/AD-11); mutation tools still function. |
| Render unavailable (no `FreeCADGui` import / no GL) | detection ladder §6 | Capability `render:"none"`; screenshot tool unregistered/unavailable-reporting; previews ship structured diff only (AD-10). |
| stdout pollution (stdio transport) | CI lint: no `print()` in server code | All logging stderr-only (AD-3). |

## 8. Open Items (Phase 0 spikes, aligned with spine Deferred table)

- Conda `FreeCADCmd` / `import FreeCAD` path edge (feedstock issue #21) — decides H1 vs H2 default on CI.
- VarSet runtime exposure on the 26.3 leg (issue #12531) — decides `driving_dimensions` default backend.
- `QT_QPA_PLATFORM=offscreen` GL viability per CI image vs Xvfb — ladder step 2 probe validates empirically.
- NDJSON-over-TCP vs `QLocalServer`/UDS benchmark (research §7, low priority) — contract shape is transport-agnostic; only the discovery file changes.
