"""``feature_freeze`` / ``feature_unfreeze`` on fakes: the AD-38 matrix and the GUI-only surface.

The fake port models ``Std_ToggleFreeze``: it toggles the objects the selection holds, and a
``gated`` port selects nothing, which is how a task dialog's selection gate behaves on 26.3.
"""

from __future__ import annotations

import pytest

from freecad_buddy.adapters.marshal import InlineExecutor, Marshal
from freecad_buddy.contracts import GuiSessionPort
from freecad_buddy.hosts import tool_catalog
from freecad_buddy.hosts.rpc_proxy import build_proxy_registry
from freecad_buddy.usecases import freeze, unverified
from freecad_buddy.usecases.capabilities import Capabilities
from freecad_buddy.usecases.documents import DocumentRegistry, ValidationError
from freecad_buddy.usecases.exports import ExportRegistry

HANDLE = "fcb-doc:fake"
FREEZE_TOOLS = {"feature_freeze", "feature_unfreeze"}


class _FakeObject:
    def __init__(self, name: str, frozen: bool = False, error: str | None = None) -> None:
        self.Name = name
        self.frozen = frozen
        self.error = error
        self.State: list[str] = ["Invalid", "Error"] if error else []

    def getStatusString(self) -> str:  # noqa: N802 - FreeCAD's name
        if self.error:
            return self.error
        return "Freezed" if self.frozen else "Valid"


class _FakeDocument:
    def __init__(self, *objects: _FakeObject) -> None:
        self.Name = "D"
        self.Objects = list(objects)
        self.UndoNames: list[str] = []

    def getObject(self, name: str):  # noqa: N802 - FreeCAD's name
        return next((obj for obj in self.Objects if obj.Name == name), None)


class _FakePort:
    """Records each call; ``run_command`` toggles the selected objects as FreeCAD does.

    ``run_command`` also writes an undo entry, so a test that says no command ran can fail.
    ``refused`` names objects the selection gate keeps out; ``gated`` refuses every object.
    """

    def __init__(
        self,
        gated: bool = False,
        raises: bool = False,
        refused: tuple[str, ...] = (),
        restore_raises: bool = False,
        dialog_open: bool = False,
    ) -> None:
        self.calls: list[tuple] = []
        self._dialog_open = dialog_open
        self.selection = [("Other", "Human", "Face1")]
        self._gated = gated
        self._raises = raises
        self._refused = set(refused)
        self._restore_raises = restore_raises
        self._document = None
        self._selected: list[_FakeObject] = []

    def task_dialog_open(self):
        return self._dialog_open

    def capture(self, document):
        self.calls.append(("capture", document.Name))
        return list(self.selection)

    def restore(self, state, document, modified):
        self.calls.append(("restore", modified))
        if self._restore_raises:
            raise RuntimeError("main window gone")
        self.selection = list(state)

    def select_only(self, document, names):
        self.calls.append(("select_only", list(names)))
        accepted = [] if self._gated else [name for name in names if name not in self._refused]
        self.selection = [(document.Name, name, "") for name in accepted]
        self._document = document
        self._selected = [document.getObject(name) for name in accepted]

    def run_command(self, name):
        self.calls.append(("run_command", name))
        self._document.UndoNames.insert(0, "Toggle freeze")
        if self._raises:
            raise RuntimeError("command failed")
        for obj in self._selected:
            obj.frozen = not obj.frozen
            if not obj.frozen:
                obj.State = ["Touched"]


def _registry_with(*objects: _FakeObject) -> tuple[DocumentRegistry, _FakeDocument]:
    document = _FakeDocument(*objects)
    registry = DocumentRegistry()
    registry._by_handle[HANDLE] = document
    return registry, document


def _entries(envelope: dict) -> dict:
    return {entry["name"]: entry for entry in envelope["structured_content"]["objects"]}


def test_Should_freeze_the_object_and_restore_the_selection_When_it_is_unfrozen():
    # Arrange
    registry, _ = _registry_with(_FakeObject("A"))
    port = _FakePort()
    human_selection = list(port.selection)

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A"])

    # Assert
    assert envelope["status"] == "OK"
    assert envelope["structured_content"]["objects"] == [
        {"name": "A", "state": "frozen", "status": None, "toggled": True}
    ]
    assert envelope["structured_content"]["frozen"] == ["A"]
    assert port.calls == [
        ("capture", "D"),
        ("select_only", ["A"]),
        ("run_command", "Std_ToggleFreeze"),
        ("restore", False),
    ]
    assert port.selection == human_selection


def test_Should_run_no_command_When_the_object_is_already_frozen():
    # Arrange
    registry, _ = _registry_with(_FakeObject("A", frozen=True))
    port = _FakePort()

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A"])

    # Assert
    assert envelope["status"] == "OK"
    assert _entries(envelope)["A"] == {
        "name": "A",
        "state": "frozen",
        "status": None,
        "toggled": False,
    }
    assert port.calls == []


def test_Should_select_and_toggle_only_the_unfrozen_object_When_the_request_is_mixed():
    # Arrange
    registry, _ = _registry_with(_FakeObject("A", frozen=True), _FakeObject("B"))
    port = _FakePort()

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A", "B"])

    # Assert
    assert ("select_only", ["B"]) in port.calls
    assert [call for call in port.calls if call[0] == "run_command"] == [
        ("run_command", "Std_ToggleFreeze")
    ]
    assert _entries(envelope)["A"]["toggled"] is False
    assert _entries(envelope)["B"]["toggled"] is True
    assert envelope["structured_content"]["frozen"] == ["A", "B"]


def test_Should_report_the_error_and_toggle_the_others_When_one_object_is_in_error():
    # Arrange
    registry, _ = _registry_with(_FakeObject("A", error="Length too small"), _FakeObject("B"))
    port = _FakePort()

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A", "B"])

    # Assert
    assert envelope["status"] == "OK"
    assert _entries(envelope)["A"] == {
        "name": "A",
        "state": "error",
        "status": "Length too small",
        "toggled": False,
    }
    assert _entries(envelope)["B"]["toggled"] is True
    assert ("select_only", ["B"]) in port.calls


def test_Should_raise_naming_it_and_touch_nothing_When_a_name_is_unknown():
    # Arrange
    registry, document = _registry_with(_FakeObject("A"))
    port = _FakePort()
    human_selection = list(port.selection)

    # Act
    act = lambda: freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A", "Nope"])  # noqa: E731

    # Assert
    with pytest.raises(ValidationError, match="Nope"):
        act()
    assert port.calls == []
    assert port.selection == human_selection
    assert document.UndoNames == []
    assert document.getObject("A").frozen is False


def test_Should_leave_the_selection_and_the_undo_stack_When_the_only_object_is_in_error():
    # Arrange
    registry, document = _registry_with(_FakeObject("A", error="Length too small"))
    port = _FakePort()
    human_selection = list(port.selection)

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A"])

    # Assert
    assert envelope["status"] == "OK"
    assert port.calls == []
    assert port.selection == human_selection
    assert document.UndoNames == []


def test_Should_fail_with_not_applied_and_keep_the_state_When_the_selection_is_gated():
    # Arrange
    registry, document = _registry_with(_FakeObject("A"))
    port = _FakePort(gated=True)
    human_selection = list(port.selection)

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A"])

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert envelope["detail"]["code"] == "freeze.not_applied"
    assert envelope["detail"]["objects"] == ["A"]
    assert _entries(envelope)["A"]["state"] == "unfrozen"
    assert _entries(envelope)["A"]["toggled"] is False
    assert document.getObject("A").frozen is False
    assert port.selection == human_selection


def test_Should_fail_and_report_each_object_When_only_one_of_two_applies():
    # Arrange
    registry, document = _registry_with(_FakeObject("A"), _FakeObject("B"))
    port = _FakePort(refused=("B",))

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A", "B"])

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert envelope["detail"]["objects"] == ["B"]
    assert _entries(envelope)["A"]["toggled"] is True
    assert _entries(envelope)["A"]["state"] == "frozen"
    assert _entries(envelope)["B"]["toggled"] is False
    assert _entries(envelope)["B"]["state"] == "unfrozen"


def test_Should_name_the_frozen_and_the_refused_objects_When_only_one_of_two_applies():
    # Arrange
    registry, _document = _registry_with(_FakeObject("A"), _FakeObject("B"))
    port = _FakePort(refused=("B",))

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A", "B"])

    # Assert
    assert envelope["detail"]["toggled"] == ["A"]
    assert envelope["detail"]["objects"] == ["B"]
    assert "froze A" in envelope["text"]
    assert "left B not frozen" in envelope["text"]


def test_Should_keep_it_frozen_and_out_of_the_set_When_an_unfreeze_does_not_apply():
    # Arrange
    registry, document = _registry_with(_FakeObject("A", frozen=True))
    port = _FakePort(gated=True)

    # Act
    envelope = freeze.feature_unfreeze(registry, port, doc=HANDLE, objects=["A"])

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert envelope["detail"]["code"] == "freeze.not_applied"
    assert _entries(envelope)["A"]["state"] == "frozen"
    assert document.getObject("A").frozen is True
    assert envelope["structured_content"]["unverified"] == []
    assert registry.unverified(HANDLE) == []


def test_Should_report_the_applied_freeze_When_the_selection_restore_raises():
    # Arrange
    registry, document = _registry_with(_FakeObject("A"))
    port = _FakePort(restore_raises=True)

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A"])

    # Assert
    assert envelope["status"] == "OK"
    assert _entries(envelope)["A"]["toggled"] is True
    assert document.getObject("A").frozen is True


def test_Should_unfreeze_and_join_the_unverified_set_When_the_object_is_frozen():
    # Arrange
    registry, document = _registry_with(_FakeObject("A", frozen=True))
    port = _FakePort()

    # Act
    envelope = freeze.feature_unfreeze(registry, port, doc=HANDLE, objects=["A"])

    # Assert
    assert envelope["status"] == "OK"
    assert _entries(envelope)["A"] == {
        "name": "A",
        "state": "unfrozen",
        "status": None,
        "toggled": True,
    }
    assert envelope["structured_content"]["unverified"] == ["A"]
    assert envelope["structured_content"]["frozen"] == []
    assert "Touched" in document.getObject("A").State
    assert "document_recompute" in envelope["text"]


def test_Should_leave_the_set_unchanged_When_the_unfreeze_changes_nothing():
    # Arrange
    registry, _ = _registry_with(_FakeObject("A"))
    port = _FakePort()

    # Act
    envelope = freeze.feature_unfreeze(registry, port, doc=HANDLE, objects=["A"])

    # Assert
    assert envelope["structured_content"]["unverified"] == []
    assert port.calls == []


def test_Should_restore_the_selection_When_the_command_raises():
    # Arrange
    registry, _ = _registry_with(_FakeObject("A"))
    port = _FakePort(raises=True)
    human_selection = list(port.selection)

    # Act
    act = lambda: freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A"])  # noqa: E731

    # Assert
    with pytest.raises(RuntimeError):
        act()
    assert port.calls[-1] == ("restore", False)
    assert port.selection == human_selection


def test_Should_toggle_once_When_a_name_is_repeated():
    # Arrange
    registry, _ = _registry_with(_FakeObject("A"))
    port = _FakePort()

    # Act
    envelope = freeze.feature_freeze(registry, port, doc=HANDLE, objects=["A", "A"])

    # Assert
    assert ("select_only", ["A"]) in port.calls
    assert [entry["name"] for entry in envelope["structured_content"]["objects"]] == ["A"]


@pytest.mark.parametrize("objects", [[], None, [""], [3]])
def test_Should_raise_When_objects_is_not_a_list_of_names(objects):
    # Arrange
    registry, _ = _registry_with(_FakeObject("A"))
    port = _FakePort()

    # Act
    act = lambda: freeze.feature_freeze(registry, port, doc=HANDLE, objects=objects)  # noqa: E731

    # Assert
    with pytest.raises(ValidationError):
        act()
    assert port.calls == []


# ---- surface: GUI only, never a step or a preview --------------------------------------------


def _inline_registry(gui_session):
    return tool_catalog.build_inline_handlers(
        DocumentRegistry(),
        ExportRegistry(),
        Capabilities(script_exec=False),
        Marshal(InlineExecutor()),
        render_port=object(),
        gui_session=gui_session,
    )


def test_Should_conform_to_the_port_When_the_fake_port_is_checked():
    # Arrange
    port = _FakePort()

    # Act
    conforms = isinstance(port, GuiSessionPort)

    # Assert
    assert conforms


def test_Should_not_register_the_freeze_tools_When_the_host_has_no_gui_session():
    # Arrange
    gui_session = None

    # Act
    names = set(_inline_registry(gui_session).names())

    # Assert
    assert names & FREEZE_TOOLS == set()


def test_Should_register_mutating_tools_without_confirm_When_the_host_has_a_gui_session():
    # Arrange
    gui_session = _FakePort()

    # Act
    registry = _inline_registry(gui_session)

    # Assert
    for name in FREEZE_TOOLS:
        method = registry.get(name)
        assert method is not None
        assert method.mutating is True
        assert method.timeout_s == 120.0
        assert "confirm" not in method.input_schema["properties"]
        assert method.input_schema["required"] == ["doc", "objects"]


def test_Should_reach_the_use_case_with_the_gui_session_When_the_listener_dispatches():
    # Arrange
    document_registry = DocumentRegistry()
    document_registry._by_handle[HANDLE] = _FakeDocument(_FakeObject("A"))
    port = _FakePort()
    registry = tool_catalog.build_inline_handlers(
        document_registry,
        ExportRegistry(),
        Capabilities(script_exec=False),
        None,
        render_port=object(),
        gui_session=port,
    )

    # Act
    envelope = registry.dispatch("feature_freeze", {"doc": HANDLE, "objects": ["A"]})

    # Assert
    assert envelope["status"] == "OK"
    assert ("run_command", "Std_ToggleFreeze") in port.calls


class _UnusedClient:
    def call(self, *_args, **_kwargs):
        raise AssertionError("listing tools sends nothing")


@pytest.mark.parametrize("gui, listed", [(False, set()), (True, FREEZE_TOOLS)])
def test_Should_list_the_freeze_tools_only_on_the_gui_proxy_When_a_proxy_builds_its_tools(
    gui, listed
):
    # Arrange
    caps = Capabilities(script_exec=False)

    # Act
    registry = build_proxy_registry(
        _UnusedClient(), caps, read_margin_s=0.0, queue_limit_s=60.0, gui=gui
    )

    # Assert
    assert set(registry.names()) & FREEZE_TOOLS == listed


def test_Should_list_no_freeze_tool_When_the_headless_front_builds_its_tools():
    # Arrange
    caps = Capabilities(script_exec=False)

    # Act
    registry = build_proxy_registry(_UnusedClient(), caps, read_margin_s=0.0, queue_limit_s=60.0)

    # Assert
    assert set(registry.names()) & FREEZE_TOOLS == set()


def test_Should_keep_the_freeze_tools_out_of_the_step_and_preview_vocabularies_When_read():
    # Arrange
    vocabularies = (
        set(tool_catalog.step_op_table()),
        set(tool_catalog.preview_op_table()),
        set(unverified.READS_GEOMETRY),
        {spec.name for spec in tool_catalog.tool_specs()},
    )

    # Act
    overlaps = [vocabulary & FREEZE_TOOLS for vocabulary in vocabularies]

    # Assert
    assert overlaps == [set(), set(), set(), set()]


@pytest.mark.parametrize("use_case", [freeze.feature_freeze, freeze.feature_unfreeze])
def test_Should_refuse_and_touch_nothing_When_a_task_dialog_is_open(use_case):
    # Arrange
    registry, document = _registry_with(_FakeObject("A"), _FakeObject("B", frozen=True))
    port = _FakePort(dialog_open=True)
    human_selection = list(port.selection)

    # Act
    envelope = use_case(registry, port, doc=HANDLE, objects=["A", "B"])

    # Assert
    assert envelope["status"] == "INVALID_INPUT"
    assert envelope["detail"]["code"] == "freeze.task_dialog_open"
    assert envelope["detail"]["data"] == {"started": False}
    assert "finish or cancel" in envelope["text"]
    assert port.calls == []
    assert port.selection == human_selection
    assert document.UndoNames == []
    assert document.getObject("A").frozen is False
    assert document.getObject("B").frozen is True
