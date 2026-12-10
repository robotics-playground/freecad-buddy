"""H1: a bridge call must never run nested inside a timed-out call (story 14.4b).

FreeCAD pumps Qt events inside ``FreeCAD.openDocument``. The snapshot restore of a rolled-back
mutation calls it, so a call posted to the main thread while that mutation runs is delivered
nested, and blocks forever on the registry lock the outer mutation holds.

The loop thread below plays the Qt main thread: a posted call runs only when the thread pumps
(``process_events``). The restore is wrapped to pump once the client has had both answers, which
is exactly where FreeCAD's own pump delivers the posted event. Every wait is bounded, so a freeze
fails the test and never hangs the suite.
"""

import json
import queue
import socket
import threading
import time
import unittest

import FreeCAD as App

from freecad_buddy.adapters.marshal import Marshal
from freecad_buddy.adapters.rpc_dispatch import MethodRegistry, RpcMethod
from freecad_buddy.adapters.rpc_listener import RpcListener
from freecad_buddy.usecases import transaction
from freecad_buddy.usecases.documents import DocumentRegistry
from infc.rollback_plant import abort_proof_mismatch

TOKEN = "reentry-token"
# Longest wait for any step. The healthy run finishes in about 1 s (container, FreeCAD 26.3); 20 s
# leaves 20x headroom for a loaded container while a freeze still fails the test in under 30 s.
FREEZE_LIMIT_S = 20.0


class _LoopExecutor:
    """``postEvent`` stand-in: ``submit`` queues, only the loop thread's pump delivers."""

    def __init__(self):
        self._events = queue.Queue()

    def submit(self, fn):
        self._events.put(fn)

    def process_events(self):
        while True:
            try:
                fn = self._events.get_nowait()
            except queue.Empty:
                return
            fn()

    def run_loop(self, stop):
        while not stop.is_set():
            self.process_events()
            time.sleep(0.01)


class _Client:
    def __init__(self, host, port):
        self._sock = socket.create_connection((host, port), timeout=FREEZE_LIMIT_S)
        self._buffer = b""
        self._id = 0
        self._send("rpc_hello", {"contract_version": "1", "token": TOKEN})
        self._receive()

    def _send(self, method, params):
        self._id += 1
        frame = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}
        self._sock.sendall((json.dumps(frame) + "\n").encode("utf-8"))

    def _receive(self):
        while b"\n" not in self._buffer:
            chunk = self._sock.recv(65536)
            if not chunk:
                raise ConnectionError("listener closed the connection")
            self._buffer += chunk
        line, _, self._buffer = self._buffer.partition(b"\n")
        return json.loads(line)

    def call(self, method, params):
        self._send(method, params)
        return self._receive()["result"]

    def close(self):
        self._sock.close()


def _add_then_fail(document):
    document.addObject("Part::Sphere", "SphReentry")
    raise RuntimeError("planted failure that rolls back through the snapshot restore")


class BridgeReentryTest(unittest.TestCase):
    def setUp(self):
        self.registry = DocumentRegistry()
        created = self.registry.document_create("reentry")
        self.handle = created["structured_content"]["doc"]
        _, self.document = self.registry.with_document(self.handle, lambda h, d: (h, d))
        box = self.document.addObject("Part::Box", "Box")
        box.Length, box.Width, box.Height = 10, 20, 30
        self.document.recompute()
        self.second_answered = threading.Event()
        self.nested_finished = threading.Event()

    def tearDown(self):
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)

    def _methods(self):
        def mutate(**_params):
            with abort_proof_mismatch():
                restored, envelope = self.registry.with_document(
                    self.handle,
                    lambda handle, document: transaction.run_mutation(
                        document, handle, "reentry", _add_then_fail
                    ),
                )
            self.registry.rebind(self.handle, restored)
            return envelope

        def listing(**_params):
            envelope = self.registry.document_list()
            self.nested_finished.set()
            return envelope

        methods = MethodRegistry()
        methods.register(
            RpcMethod(name="slow_mutation", handler=mutate, mutating=True, timeout_s=0.5)
        )
        methods.register(RpcMethod(name="document_list", handler=listing, timeout_s=0.5))
        return methods

    def test_Should_refuse_the_second_call_and_stay_responsive_When_a_restore_pumps_events(self):
        # Arrange
        executor = _LoopExecutor()
        listener = RpcListener(
            self._methods(), Marshal(executor), TOKEN, appdata_dir=None, discovery=False
        )
        host, port = listener.start_threaded()
        stop = threading.Event()
        loop = threading.Thread(target=executor.run_loop, args=(stop,), daemon=True)
        real_restore = transaction._restore_from_snapshot

        def pumping_restore(document, snapshot_path):
            self.second_answered.wait(FREEZE_LIMIT_S)
            executor.process_events()
            return real_restore(document, snapshot_path)

        replies = {}

        def client_script():
            client = _Client(host, port)
            try:
                replies["first"] = client.call("slow_mutation", {"doc": self.handle})
                replies["second"] = client.call("document_list", {})
                self.second_answered.set()
                deadline = time.monotonic() + FREEZE_LIMIT_S
                while time.monotonic() < deadline:
                    replies["third"] = client.call("document_list", {})
                    if replies["third"]["status"] == "OK":
                        break
                    time.sleep(0.2)
            finally:
                self.second_answered.set()
                client.close()

        client_thread = threading.Thread(target=client_script, daemon=True)
        transaction._restore_from_snapshot = pumping_restore

        # Act
        try:
            loop.start()
            client_thread.start()
            client_thread.join(FREEZE_LIMIT_S + 5)
        finally:
            transaction._restore_from_snapshot = real_restore
            stop.set()
            loop.join(5)
            listener.stop()

        # Assert
        self.assertFalse(client_thread.is_alive(), "the client never got its answers: freeze")
        self.assertFalse(
            loop.is_alive(), f"the main-thread stand-in is stuck: H1 freeze {replies!r}"
        )
        self.assertEqual(replies["first"]["status"], "TIMEOUT")
        self.assertEqual(replies["second"]["detail"]["code"], "bridge.busy")
        self.assertIs(replies["second"]["detail"]["data"]["started"], False)
        self.assertEqual(replies["third"]["status"], "OK")


class RealQtPumpTest(unittest.TestCase):
    """The real ``QtMainThreadExecutor`` under FreeCAD's PySide defers a nested call event."""

    def setUp(self):
        from PySide import QtCore

        from freecad_buddy.hosts.gui_addon import pump

        self.QtCore = QtCore
        self.pump = pump
        self.app = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])

    def test_Should_defer_a_posted_call_until_the_outer_call_returns_When_events_are_pumped(self):
        # Arrange
        target = self.pump.QtMainThreadExecutor()
        order = []

        def inner():
            order.append("inner")

        def outer():
            order.append("outer-start")
            target.submit(inner)
            self.QtCore.QCoreApplication.processEvents()
            order.append("outer-end")

        # Act
        target.submit(outer)
        self.QtCore.QCoreApplication.processEvents()
        self.QtCore.QCoreApplication.processEvents()

        # Assert
        self.assertEqual(order, ["outer-start", "outer-end", "inner"])


if __name__ == "__main__":
    unittest.main()
