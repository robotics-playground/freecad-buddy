"""FreeCAD-free tests for the unverified-set contract (AD-5): wire fields, the reads-geometry
table, the ``recompute`` input and the set the registry owns. The behavioural tests run
in-FreeCAD in ``tests/infc/test_unverified_close.py``.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path
from typing import get_type_hints

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from freecad_buddy.contracts import MutationBlock, PostVerifyBlock  # noqa: E402
from freecad_buddy.hosts import tool_catalog  # noqa: E402
from freecad_buddy.usecases import shim, transaction, unverified  # noqa: E402
from freecad_buddy.usecases.documents import DocumentRegistry  # noqa: E402


def _typed_mutating_tools() -> set[str]:
    return {
        spec.name
        for spec in tool_catalog.tool_specs()
        if spec.mutating
        and (spec.name.startswith(("sketch_", "feature_")) or spec.name == "document_object_delete")
    }


class _FakeObject:
    def __init__(self, name: str, status: str = "Valid") -> None:
        self.Name = name
        self._status = status
        self.State: list[str] = []

    def getStatusString(self) -> str:  # noqa: N802 - FreeCAD's name
        return self._status


class _FakeDocument:
    def __init__(self, *objects: _FakeObject) -> None:
        self.Objects = list(objects)

    def getObject(self, name: str):  # noqa: N802 - FreeCAD's name
        return next((obj for obj in self.Objects if obj.Name == name), None)


def _registry_with(*objects: _FakeObject) -> tuple[DocumentRegistry, str, _FakeDocument]:
    document = _FakeDocument(*objects)
    registry = DocumentRegistry()
    registry._by_handle["h"] = document
    return registry, "h", document


def test_should_declare_reads_geometry_for_every_typed_mutating_tool_when_the_catalog_is_read():
    # Arrange
    typed = _typed_mutating_tools()

    # Act
    declared = set(unverified.READS_GEOMETRY)

    # Assert
    assert typed - declared == set(), "typed mutating tool without a reads-geometry declaration"
    assert declared - typed == set(), "declaration for a tool the catalog does not register"


def test_should_raise_when_a_tool_has_no_reads_geometry_declaration():
    # Arrange
    undeclared = "feature_not_declared"

    # Act
    act = lambda: unverified.reads_geometry(undeclared)  # noqa: E731

    # Assert
    with pytest.raises(KeyError):
        act()


def test_should_accept_a_boolean_recompute_defaulting_to_true_when_a_typed_tool_schema_is_read():
    # Arrange
    specs = {spec.name: spec for spec in tool_catalog.tool_specs()}

    # Act
    schemas = {
        name: specs[name].input_schema["properties"]["recompute"]
        for name in _typed_mutating_tools()
    }

    # Assert
    for name, schema in schemas.items():
        assert schema["type"] == "boolean", name
        assert schema["default"] is True, name


@pytest.mark.parametrize(
    ("tool", "recompute", "expected"),
    [
        ("feature_fillet", True, True),
        ("feature_fillet", False, True),
        ("feature_set_parameters", True, True),
        ("feature_set_parameters", False, False),
    ],
)
def test_should_close_the_set_when_the_call_recomputes_or_the_tool_reads_geometry(
    tool, recompute, expected
):
    # Arrange / Act
    actual = unverified.needs_close(tool, recompute)

    # Assert
    assert actual is expected


def test_should_mark_a_deferred_block_not_measured_when_no_check_ran():
    # Arrange / Act
    block = transaction._deferred_block()

    # Assert
    assert block["deferred"] is True
    assert block["passed"] is True
    assert block["recompute_clean"] is True
    assert block["is_valid"] == "not_measured"
    assert block["fully_constrained"] == "not_measured"
    assert block["tnp_audit"]["status"] == "UNSUPPORTED"
    assert block["tnp_audit"]["findings"] == []


def test_should_declare_the_additive_wire_fields_when_the_contract_types_are_read():
    # Arrange / Act
    post_verify = get_type_hints(PostVerifyBlock)
    mutation = get_type_hints(MutationBlock)

    # Assert
    assert "deferred" in post_verify
    assert {"unverified", "frozen"} <= set(mutation)
    assert mutation["schema"].__args__ == ("fcb.mutation/2",)


def test_should_keep_frozen_objects_out_of_the_set_when_marking_unverified():
    # Arrange
    registry, handle, _ = _registry_with(_FakeObject("Pad"), _FakeObject("Fused", status="Freezed"))

    # Act
    registry.mark_unverified(handle, ["Pad", "Fused", "Gone"])

    # Assert
    assert registry.unverified(handle) == ["Pad"]


def test_should_drop_a_deleted_object_when_the_set_is_read():
    # Arrange
    registry, handle, document = _registry_with(_FakeObject("Pad"), _FakeObject("Sketch"))
    registry.mark_unverified(handle, ["Pad", "Sketch"])
    document.Objects.remove(document.getObject("Pad"))

    # Act
    members = registry.unverified(handle)

    # Assert
    assert members == ["Sketch"]


def test_should_reseed_from_unfrozen_touched_objects_when_the_set_is_reseeded():
    # Arrange
    touched = _FakeObject("Pad")
    touched.State = ["Touched"]
    frozen_touched = _FakeObject("Fused", status="Freezed")
    frozen_touched.State = ["Touched"]
    registry, handle, _ = _registry_with(touched, frozen_touched, _FakeObject("Clean"))
    registry.mark_unverified(handle, ["Clean"])

    # Act
    registry.reseed_unverified(handle)

    # Assert
    assert registry.unverified(handle) == ["Pad"]


def test_should_report_frozen_only_when_the_status_string_reads_freezed():
    # Arrange
    frozen = _FakeObject("A", status="Freezed")
    in_error = _FakeObject("B", status="Cyclic dependency")

    # Act / Assert
    assert shim.is_frozen(frozen) is True
    assert shim.is_frozen(in_error) is False
    assert shim.frozen_objects(_FakeDocument(frozen, in_error)) == ["A"]


def _tool_functions() -> dict:
    from freecad_buddy.usecases import features, sketches

    functions = {}
    for module in (features, sketches):
        for name in unverified.READS_GEOMETRY:
            if hasattr(module, name):
                functions[name] = getattr(module, name)
    return functions


def test_should_find_a_use_case_function_for_every_declared_tool_when_the_table_is_read():
    # Arrange / Act
    functions = _tool_functions()

    # Assert
    assert set(functions) == set(unverified.READS_GEOMETRY)


def test_should_take_and_forward_recompute_when_a_typed_tool_function_is_read():
    # Arrange
    functions = _tool_functions()

    # Act
    missing = []
    for name, function in functions.items():
        parameters = inspect.signature(function).parameters
        source = inspect.getsource(function)
        declared = "recompute" in parameters and parameters["recompute"].default is True
        forwarded = source.count("recompute") >= 2
        if not (declared and forwarded):
            missing.append(name)

    # Assert
    assert missing == []


def test_should_drop_the_set_when_the_handle_is_released():
    # Arrange
    registry, handle, document = _registry_with(_FakeObject("Pad"))
    registry.mark_unverified(handle, ["Pad"])

    # Act
    registry._release(document)

    # Assert
    assert registry._unverified == {}
    assert registry.unverified(handle) == []


def test_should_replace_and_clear_members_when_the_set_is_edited():
    # Arrange
    registry, handle, _ = _registry_with(_FakeObject("A"), _FakeObject("B"), _FakeObject("C"))

    # Act
    registry.set_unverified(handle, ["A", "B"])
    registry.clear_unverified(handle, ["A"])

    # Assert
    assert registry.unverified(handle) == ["B"]
