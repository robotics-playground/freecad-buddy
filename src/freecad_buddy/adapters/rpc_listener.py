"""In-FreeCAD RPC listener. Runs inside the FreeCAD process; stdlib only.

NDJSON JSON-RPC over a localhost TCP socket. The first frame on every connection must be
``rpc_hello`` (token via ``hmac.compare_digest``, ``contract_version`` checked); afterwards each
request is dispatched through **exactly one** ``marshal.call`` — the registry it dispatches holds
un-marshaled handlers, because a second marshal layer on the single Qt main thread would
deadlock. Requests run strictly sequentially per connection. A malformed frame never kills the
serving loop: it yields an ``INVALID_INPUT`` envelope where decodable, otherwise closes just that
connection.

One client session at a time (AD-26): an accept thread runs every handshake, so a second client
that authenticates while a session is active gets the busy refusal within 1 s instead of waiting in
the backlog. The serving loop runs the session's calls.
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import queue
import socket
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from freecad_buddy.adapters.marshal import Marshal, MarshalBusy, MarshalTimeout
from freecad_buddy.adapters.rpc_dispatch import (
    MethodRegistry,
    exec_digests,
    is_audited,
    wrote_own_audit,
)
from freecad_buddy.contracts import ResultEnvelope, mirror_text
from freecad_buddy.usecases import confirm, view_fit
from freecad_buddy.usecases.documents import ValidationError
from freecad_buddy.usecases.process import pid_alive
from freecad_buddy.contracts.rpc import (
    RPC_BUSY_MESSAGE,
    RPC_ERROR_NO_HANDSHAKE,
    RPC_ERROR_VERSION_MISMATCH,
    RPC_ERROR_WORKER_CRASHED,
)

logger = logging.getLogger("freecad_buddy.rpc_listener")

_MAX_FRAME_BYTES = 16 * 1024 * 1024
_DISCOVERY_FILE_LIMIT_BYTES = 64 * 1024
_SUPPORTED_VERSIONS = ["1"]
# The client's own hello budget (rpc_client._HELLO_TIMEOUT_S): a client that has not sent its
# hello by then has given up, and the accept thread must not wait longer on it.
_HELLO_TIMEOUT_S = 5.0
# How long an authenticated hello waits for the active session to end before the busy refusal.
# A client that reconnects right after it closes its session (a restarted proxy, the headless
# front's probe after an abandoned body returns) arrives before the serving loop has read the
# end of the old connection; without this wait it is refused. Measured on Windows: an idle process
# marks the session ended within 0.15 ms of the client's close (p99 of 300), but under pytest with
# no wait, about 1 run in 25 refused the reconnect. 0.2 s covers a loaded process and keeps the
# busy reply well under 1 s.
_BUSY_GRACE_S = 0.2


def _appdata_dir() -> Path:
    """FreeCAD user appdata dir, resolved lazily inside FreeCAD; stdlib fallback otherwise.

    Importing FreeCAD is deferred to call time so the module stays importable (and stdlib-clean)
    in the external test environment where FreeCAD is absent.
    """
    try:
        import FreeCAD  # noqa: F401 - probing availability

        return Path(FreeCAD.getUserAppDataDir())
    except Exception:  # noqa: BLE001 - no FreeCAD (external/tests): fall back to a stdlib path
        base = os.environ.get("APPDATA") or os.environ.get("XDG_DATA_HOME")
        if base:
            return Path(base)
        return Path.home() / ".local" / "share"


class _FrameReader:
    """Buffered NDJSON reader over a socket: yields UTF-8 lines, enforcing the 16 MiB cap."""

    def __init__(self, conn: socket.socket) -> None:
        self._conn = conn
        self._buf = bytearray()

    def read_line(self, deadline: float | None = None) -> str | None:
        """Return the next ``\\n``-terminated line decoded UTF-8, or ``None`` at EOF.

        Raises ``ValueError`` on an over-cap frame or non-UTF-8 bytes so the caller can reply
        ``INVALID_INPUT`` / close the connection without stopping the listener. Raises
        ``socket.timeout`` when ``deadline`` (a ``time.monotonic`` value) passes first.
        """
        while True:
            nl = self._buf.find(b"\n")
            if nl != -1:
                raw = bytes(self._buf[:nl])
                del self._buf[: nl + 1]
                return raw.decode("utf-8")
            if len(self._buf) > _MAX_FRAME_BYTES:
                raise ValueError("frame exceeds 16 MiB cap")
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise socket.timeout("deadline passed")
                self._conn.settimeout(remaining)
            chunk = self._conn.recv(65536)
            if not chunk:
                if self._buf:
                    raise ValueError("connection closed mid-frame")
                return None
            self._buf.extend(chunk)


def _envelope(status: str, message: str) -> ResultEnvelope:
    structured: dict = {}
    return {
        "schema": "fcb.result-envelope/1",
        "status": status,  # type: ignore[typeddict-item]
        "detail": {"code": status, "message": message, "data": {}},  # type: ignore[typeddict-item]
        "structured_content": structured,
        "text": mirror_text(structured),
    }


def _busy_envelope() -> ResultEnvelope:
    """A ``TIMEOUT`` for a call that never ran (AD-27): safe to send again, no suspect mark."""
    env = _envelope(
        "TIMEOUT",
        "An earlier call is still running in FreeCAD. This call was not started. "
        "Send it again after the earlier call ends.",
    )
    env["detail"]["code"] = "bridge.busy"  # type: ignore[index,typeddict-item]
    env["detail"]["data"]["started"] = False  # type: ignore[index]
    return env


def _invalid_input(message: str) -> ResultEnvelope:
    return _envelope("INVALID_INPUT", message)


class RpcListener:
    """NDJSON JSON-RPC listener that dispatches through a single main-thread marshal."""

    def __init__(
        self,
        registry: MethodRegistry,
        marshal: Marshal,
        token: str,
        host: str = "127.0.0.1",
        port: int = 0,
        contract_version: str = "1",
        freecad_version: str = "unknown",
        capabilities: dict | None = None,
        appdata_dir: str | Path | None = None,
        audit=None,
        discovery: bool = True,
    ) -> None:
        self._registry = registry
        self._marshal = marshal
        self._token = token
        self._host = host
        self._port = port
        self._contract_version = contract_version
        self._freecad_version = freecad_version
        self._capabilities = capabilities or {}
        self._appdata_dir = Path(appdata_dir) if appdata_dir is not None else None
        self._audit = audit
        # The headless worker hands its endpoint to its front directly; a discovery file would let
        # a GUI proxy on the same machine connect to it.
        self._discovery = discovery
        # The mutation gate and the camera fit write their own records through this sink; the
        # handlers the registry holds take no sink argument of their own.
        if audit is not None:
            confirm.set_approval_sink(audit)
            view_fit.set_audit_sink(audit)

        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        # Cleared by the accept thread once it has answered a session's hello; set by the serving
        # loop after that session ends.
        self._idle = threading.Event()
        self._idle.set()
        self._sessions: queue.Queue[tuple[socket.socket, _FrameReader] | None] = queue.Queue()
        self._suspect_docs: set[str] = set()
        self._suspect_no_doc = False
        self._discovery_path: Path | None = None

    # -- lifecycle ---------------------------------------------------------------------------

    def bind(self) -> tuple[str, int]:
        """Bind and listen, write the discovery file when enabled, and return the bound address."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self._host, self._port))
        sock.listen(socket.SOMAXCONN)
        self._sock = sock
        host, port = sock.getsockname()[:2]
        self._port = port
        if self._discovery:
            self._write_discovery(host, port)
        return host, port

    def start_threaded(self) -> tuple[str, int]:
        """Bind, write the discovery file when enabled, and run the serving loop on a thread."""
        host, port = self.bind()
        self._start_accept_thread()
        self._thread = threading.Thread(target=self._serve_loop, name="fcb-rpc", daemon=True)
        self._thread.start()
        return host, port

    def serve_forever_inline(self) -> tuple[str, int]:
        """Bind unless ``bind`` already ran, then run the serving loop on the calling thread."""
        if self._sock is None:
            self.bind()
        self._start_accept_thread()
        self._serve_loop()
        return self._host, self._port

    def stop(self) -> None:
        """Stop accepting, close the socket, and delete the discovery file when one was written.

        An idle serving loop returns at once; one that serves a session returns when that
        session's connection closes.
        """
        self._stop.set()
        self._sessions.put(None)
        sock = self._sock
        if sock is not None:
            # On Linux, close() alone does not wake an accept() blocked on another thread;
            # shutdown() does. Windows refuses shutdown() on a listening socket, and its close()
            # wakes the accept on its own.
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass
        self._delete_discovery()

    # -- discovery ---------------------------------------------------------------------------

    def _discovery_dir(self) -> Path:
        base = self._appdata_dir if self._appdata_dir is not None else _appdata_dir()
        return base / "freecad-buddy"

    def _write_discovery(self, host: str, port: int) -> None:
        record = {
            "schema": 1,
            "pid": os.getpid(),
            "host": host,
            "port": port,
            "token": self._token,
            "contract_version": self._contract_version,
            "freecad_version": self._freecad_version,
            "started": datetime.now(timezone.utc).isoformat(),
        }
        directory = self._discovery_dir()
        directory.mkdir(parents=True, exist_ok=True)
        self._sweep_orphan_discovery(directory)
        path = directory / f"rpc-{os.getpid()}.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        # On POSIX this sets owner-only mode. On Windows chmod sets only the read-only bit, which
        # 0o600 leaves clear, so the file keeps the ACL it inherits from its folder; the default
        # FreeCAD user appdata folder grants owner, SYSTEM and Administrators only. On both, the
        # loopback bind and the per-session token are the enforced posture.
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        self._discovery_path = path

    @staticmethod
    def _sweep_orphan_discovery(directory: Path) -> None:
        """Delete the ``rpc-<pid>.json`` files of processes that are gone.

        A file is deleted only when its JSON ``pid`` is an integer that ``pid_alive`` reports dead.
        ``pid_alive`` answers True on access denied and on a reused pid, so such files stay.
        An unreadable file or one with a non-integer ``pid`` also stays: deleting on doubt could
        remove the record of a live bridge.
        """
        try:
            paths = list(directory.glob("rpc-*.json"))
        except OSError:
            return
        for path in paths:
            try:
                RpcListener._sweep_one(path)
            except Exception as error:  # noqa: BLE001 - a bad file must never stop the bridge start
                logger.warning("discovery sweep kept %s after %s", path.name, type(error).__name__)

    @staticmethod
    def _sweep_one(path: Path) -> None:
        # A discovery file holds a few hundred bytes. A larger file, or one that is not a regular
        # file (a FIFO would block the read), is not ours to judge.
        if not path.is_file() or path.stat().st_size > _DISCOVERY_FILE_LIMIT_BYTES:
            return
        try:
            pid = json.loads(path.read_text(encoding="utf-8")).get("pid")
        except (OSError, ValueError, AttributeError):
            return
        if not isinstance(pid, int) or isinstance(pid, bool):
            return
        # On POSIX a pid beyond the platform's range makes pid_alive raise; the caller then
        # keeps the file.
        if pid == os.getpid() or pid_alive(pid):
            return
        try:
            path.unlink()
        except OSError:
            pass

    def _delete_discovery(self) -> None:
        path = self._discovery_path
        if path is None:
            return
        try:
            path.unlink()
        except OSError:
            pass
        self._discovery_path = None

    # -- accept / serve ----------------------------------------------------------------------

    def _start_accept_thread(self) -> None:
        threading.Thread(target=self._accept_loop, name="fcb-rpc-accept", daemon=True).start()

    def _accept_loop(self) -> None:
        sock = self._sock
        assert sock is not None
        while not self._stop.is_set():
            try:
                conn, _addr = sock.accept()
            except OSError:
                # Socket closed by stop(), or a transient accept error: end the loop cleanly.
                return
            reader = _FrameReader(conn)
            try:
                admitted = self._handshake(conn, reader)
            except Exception:  # noqa: BLE001 - one bad connection must not stop the listener
                logger.exception("handshake crashed")
                admitted = False
            if admitted and self._stop.is_set():
                # stop() has already queued the serving loop's end; nothing would serve this one.
                self._idle.set()
                admitted = False
            if admitted:
                conn.settimeout(None)
                self._sessions.put((conn, reader))
                continue
            try:
                conn.close()
            except OSError:
                pass

    def _serve_loop(self) -> None:
        while not self._stop.is_set():
            session = self._sessions.get()
            if session is None:
                return
            conn, reader = session
            try:
                self._serve_conn(conn, reader)
            except Exception:  # noqa: BLE001 - one bad connection must not stop the listener
                logger.exception("connection handler crashed")
            finally:
                try:
                    conn.close()
                except OSError:
                    pass
                self._idle.set()

    def _serve_conn(self, conn: socket.socket, reader: _FrameReader) -> None:
        while not self._stop.is_set():
            line = self._read_line(reader)
            if line is None:
                return
            try:
                env = self._handle_request(json.loads(line))
            except Exception:  # noqa: BLE001 - one bad frame never kills the loop
                logger.exception("malformed request")
                env = _invalid_input("malformed request")
            if not self._write_frame(conn, {"jsonrpc": "2.0", "id": _safe_id(line), "result": env}):
                return

    def _read_line(self, reader: _FrameReader, deadline: float | None = None) -> str | None:
        """Read one frame; ``None`` when the connection has ended, logged once by cause."""
        try:
            line = reader.read_line(deadline)
        except socket.timeout:
            logger.warning("no rpc_hello within %g s; closing", _HELLO_TIMEOUT_S)
            return None
        except ConnectionError as exc:
            # A client that exits without a clean shutdown resets its socket; that also ends a
            # session normally.
            logger.info("client reset the connection (%s)", exc)
            return None
        except (ValueError, OSError) as exc:
            # Over-cap, non-UTF-8 or cut mid-frame: close just this connection.
            logger.warning("frame read failed; closing connection: %s", exc)
            return None
        if line is None:
            logger.info("client closed the connection")
        return line

    # -- handshake ---------------------------------------------------------------------------

    def _handshake(self, conn: socket.socket, reader: _FrameReader) -> bool:
        """True when this connection authenticated and became the session."""
        line = self._read_line(reader, time.monotonic() + _HELLO_TIMEOUT_S)
        if line is None:
            return False
        try:
            req = json.loads(line)
        except ValueError:
            logger.warning("first frame was not valid JSON; closing")
            self._write_error(conn, None, RPC_ERROR_NO_HANDSHAKE, "handshake required")
            return False
        req_id = req.get("id") if isinstance(req, dict) else None
        if not isinstance(req, dict) or req.get("method") != "rpc_hello":
            logger.warning("first frame was not rpc_hello; closing")
            self._write_error(conn, req_id, RPC_ERROR_NO_HANDSHAKE, "handshake required")
            return False
        params = req.get("params")
        params = params if isinstance(params, dict) else {}
        # Authenticate before disclosing anything (including the supported-version list) to an
        # unauthenticated caller.
        token = params.get("token") or ""
        if not hmac.compare_digest(str(token), self._token):
            logger.warning("token mismatch; closing")
            self._write_error(conn, req_id, RPC_ERROR_WORKER_CRASHED, "auth failed")
            return False
        if params.get("contract_version") != self._contract_version:
            self._write_error(
                conn,
                req_id,
                RPC_ERROR_VERSION_MISMATCH,
                "contract version unsupported",
                data={"supported": list(_SUPPORTED_VERSIONS)},
            )
            return False
        # Checked after authentication, so an unauthenticated caller learns nothing about the
        # session.
        if not self._idle.wait(_BUSY_GRACE_S):
            logger.info("refused a second client: a session is active")
            self._write_error(conn, req_id, RPC_ERROR_WORKER_CRASHED, RPC_BUSY_MESSAGE)
            return False
        result = {
            "contract_version": self._contract_version,
            "freecad_version": self._freecad_version,
            "capabilities": dict(self._capabilities),
        }
        if not self._write_frame(conn, {"jsonrpc": "2.0", "id": req_id, "result": result}):
            return False
        self._idle.clear()
        return True

    # -- request handling --------------------------------------------------------------------

    def _handle_request(self, req: dict) -> ResultEnvelope:
        if not isinstance(req, dict):
            return _invalid_input("request must be a JSON object")
        name = req.get("method")
        params = req.get("params", {})
        if not isinstance(params, dict):
            return _invalid_input("params must be an object")

        method = self._registry.get(name) if isinstance(name, str) else None
        mutating = bool(method is not None and method.mutating)
        doc = params.get("doc")

        if doc is not None and not isinstance(doc, str):
            return _invalid_input("doc handle must be a string")

        if mutating and self._is_suspect(doc):
            return _invalid_input(
                "document-suspect: a prior call timed out on this document; "
                "run a query_* read to confirm state before mutating"
            )

        audited = method is not None and is_audited(method)
        event = method.audit_event if method is not None else "mutation"
        doc_str = doc if isinstance(doc, str) else None
        audit = self._audit if audited else None
        # A mutating call's pair is written after dispatch so a bracketed mutation, which wrote
        # its own joinable pair, gets no second one. script_exec (mutating, but its own bracket
        # writes no lines) and every non-mutating audited call (preview_dry_run) record their
        # `before` line ahead of execution, so the line survives a call that never returns.
        before_first = audit is not None and (not mutating or event == "exec")
        if before_first:
            self._audit_safe(audit.before, event, name, doc_str, params)

        try:
            timeout_s = method.run_budget_s(params) if method is not None else 30.0
            env = self._marshal.call(lambda: self._registry.dispatch(name, params), timeout_s)
        except ValidationError as exc:
            env = _invalid_input(str(exc))
        except MarshalBusy:
            env = _busy_envelope()
        except MarshalTimeout:
            env = self._timeout_envelope()
            if mutating:
                self._mark_suspect(doc)

        if audit is not None and not (mutating and wrote_own_audit(env)):
            if not before_first:
                self._audit_safe(audit.before, event, name, doc_str, params)
            digests = exec_digests(env) if event == "exec" else (None, None)
            self._audit_safe(audit.after, event, name, doc_str, params, env.get("status"), *digests)

        self._update_suspect(method, mutating, doc, env)
        return env

    def _timeout_envelope(self) -> ResultEnvelope:
        env = _envelope("TIMEOUT", "marshaled call timed out")
        env["detail"]["data"]["marshal_timeout"] = True  # type: ignore[index]
        env["detail"]["data"]["maybe_still_running"] = True  # type: ignore[index]
        return env

    def _update_suspect(self, method, mutating: bool, doc, env: ResultEnvelope) -> None:
        """Clear a document-suspect flag only on a non-mutating OK that re-read the same doc."""
        if method is None or mutating or env.get("status") != "OK":
            return
        if doc is None:
            self._suspect_no_doc = False
        elif isinstance(doc, str):
            self._suspect_docs.discard(doc)

    def _is_suspect(self, doc) -> bool:
        if doc is None:
            return self._suspect_no_doc
        return isinstance(doc, str) and doc in self._suspect_docs

    def _mark_suspect(self, doc) -> None:
        if doc is None:
            self._suspect_no_doc = True
        elif isinstance(doc, str):
            self._suspect_docs.add(doc)

    def _audit_safe(self, fn: Callable, *args) -> None:
        try:
            fn(*args)
        except Exception:  # noqa: BLE001 - audit failure must not break a served call
            logger.exception("audit write failed")

    # -- framing -----------------------------------------------------------------------------

    def _write_frame(self, conn: socket.socket, obj: dict) -> bool:
        """Send one frame; False when the client has gone, logged once."""
        data = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
        try:
            conn.sendall(data)
        except OSError as exc:
            logger.warning("could not send the reply; the client has gone: %s", exc)
            return False
        return True

    def _write_error(
        self, conn: socket.socket, req_id, code: int, message: str, data: dict | None = None
    ) -> None:
        error: dict = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        self._write_frame(conn, {"jsonrpc": "2.0", "id": req_id, "error": error})


def _safe_id(line: str):
    """Best-effort request id echo from a possibly-malformed line."""
    try:
        obj = json.loads(line)
        if isinstance(obj, dict):
            return obj.get("id")
    except ValueError:
        pass
    return None
