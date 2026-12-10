"""In-FreeCAD test: the ``script_exec`` run budget comes from the call's ``timeout_s`` (AD-4).

The real registry runs behind a real ``RpcListener``; a recording marshal shows the budget the
listener waits for, and the call still completes under it.
"""

import os
import tempfile
import unittest

import FreeCAD as App

from freecad_buddy.adapters.marshal import Marshal, ThreadExecutor
from freecad_buddy.adapters.rpc_client import RpcClient
from freecad_buddy.adapters.rpc_listener import RpcListener
from freecad_buddy.hosts.tool_catalog import build_inline_handlers
from freecad_buddy.usecases import confirm
from freecad_buddy.usecases.capabilities import Capabilities
from freecad_buddy.usecases.documents import DocumentRegistry
from freecad_buddy.usecases.exports import ExportRegistry
from freecad_buddy.usecases.operator_settings import SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE

TOKEN = "budget-test-token"


class _RecordingMarshal(Marshal):
    def __init__(self, executor):
        super().__init__(executor)
        self.budgets = []

    def call(self, fn, timeout_s):
        self.budgets.append(timeout_s)
        return super().call(fn, timeout_s)


class ScriptExecBudgetTest(unittest.TestCase):
    def setUp(self):
        self._cap = os.environ.pop(SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE, None)
        self._posture = confirm.set_auto_approve(True)
        self.documents = DocumentRegistry()
        self.handle = self.documents.document_create("budget")["structured_content"]["doc"]
        registry = build_inline_handlers(
            self.documents, ExportRegistry(), Capabilities(script_exec=True), None
        )
        self.marshal = _RecordingMarshal(ThreadExecutor())
        self.appdata = tempfile.TemporaryDirectory()
        self.listener = RpcListener(
            registry, self.marshal, TOKEN, appdata_dir=self.appdata.name, freecad_version="test"
        )
        self.listener.start_threaded()
        self.client = RpcClient(appdata_dir=self.appdata.name, read_timeout_s=30.0)

    def tearDown(self):
        self.client.close()
        self.listener.stop()
        self.appdata.cleanup()
        confirm.set_auto_approve(self._posture)
        if self._cap is not None:
            os.environ[SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE] = self._cap
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)

    def test_Should_give_the_marshal_a_300_second_budget_and_complete_When_timeout_s_is_300(self):
        # Arrange
        params = {"doc": self.handle, "code": "result = 1 + 1", "timeout_s": 300}

        # Act
        envelope = self.client.call("script_exec", params)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(self.marshal.budgets, [300.0])

    def test_Should_give_the_marshal_a_120_second_budget_When_timeout_s_is_absent(self):
        # Arrange
        params = {"doc": self.handle, "code": "result = 1"}

        # Act
        envelope = self.client.call("script_exec", params)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(self.marshal.budgets, [120.0])

    def test_Should_refuse_and_not_run_When_timeout_s_is_over_the_cap_or_not_positive(self):
        # Arrange
        invalid = (601, 0, -1)
        statuses = []

        # Act
        for timeout_s in invalid:
            params = {"doc": self.handle, "code": "result = 1", "timeout_s": timeout_s}
            statuses.append(self.client.call("script_exec", params)["status"])

        # Assert
        self.assertEqual(statuses, ["INVALID_INPUT"] * len(invalid))
        self.assertEqual(self.marshal.budgets, [])
