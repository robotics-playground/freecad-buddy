"""FreeCAD-free tests for the stale-shape warning builder and its text and verdict plumbing."""

from __future__ import annotations

from pathlib import Path

from freecad_buddy.adapters import export_oracle, export_verdict
from freecad_buddy.contracts import with_stale_text
from freecad_buddy.usecases import exports, stale

SUITE = Path(__file__).resolve().parents[2] / "benchmarks" / "g0" / "export-fault-injection"
BOX_VOLUME = 6000.0
BAND = exports.mesh_volume_band(0.1, 2200.0)


def _stl(case: str) -> str:
    return str(SUITE / case / "export.stl")


def _facts(path: str) -> dict:
    return {
        "self_read": {"facets": 0, "vertices": 0, "bbox": [10.0, 20.0, 30.0]},
        "recorded": {"facets": 0, "vertices": 0},
        "path": path,
        "volume_band": BAND,
        "tess": {"linear": 0.1, "angular": 0.5},
    }


class _Object:
    def __init__(self, name, dependencies=(), status="Valid"):
        self.Name = name
        self.OutList = list(dependencies)
        self._status = status

    def getStatusString(self):
        return self._status


class _Registry:
    def __init__(self, members):
        self._members = members

    def unverified(self, _handle, _document=None):
        return sorted(self._members)

    def unverified_in(self, document):
        return sorted(self._foreign.get(id(document), []))

    _foreign: dict = {}


class _BracketRegistry(_Registry):
    reports_stale = False


def _warnings(registry, objects, closure=True):
    return stale.stale_warnings(registry, "h", object(), objects, closure)


def test_Should_name_the_unverified_dependency_When_it_is_in_the_out_list():
    # Arrange
    sketch = _Object("Sketch")
    pad = _Object("Pad", [sketch])

    # Act
    target = _warnings(_Registry({"Sketch"}), [pad])

    # Assert
    assert [(w["id"], w["detail"]["objects"], w["passed"]) for w in target] == [
        ("stale.unverified", ["Sketch"], False)
    ]


def test_Should_return_both_ids_When_an_object_is_unverified_and_frozen():
    # Arrange
    frozen = _Object("Box", status="Freezed")

    # Act
    target = _warnings(_Registry({"Box"}), [frozen])

    # Assert
    assert [w["id"] for w in target] == ["stale.unverified", "stale.frozen"]


def test_Should_return_nothing_When_the_unverified_object_is_out_of_scope():
    # Arrange
    scope = _Object("Pad", [_Object("Sketch")])

    # Act
    target = _warnings(_Registry({"Other"}), [scope])

    # Assert
    assert target == []


def test_Should_skip_the_dependencies_When_closure_is_off():
    # Arrange
    pad = _Object("Pad", [_Object("Sketch")])

    # Act
    target = _warnings(_Registry({"Sketch"}), [pad], closure=False)

    # Assert
    assert target == []


def test_Should_leave_the_envelope_alone_When_the_registry_is_a_bracket_check():
    # Arrange
    envelope = {"structured_content": {"checks": []}, "text": "ok"}
    objects = [_Object("Box", status="Freezed")]

    # Act
    target = stale.attach_stale_warnings(envelope, _BracketRegistry(set()), "h", object(), objects)

    # Assert
    assert target == {"structured_content": {"checks": []}, "text": "ok"}


def test_Should_append_warnings_and_name_the_objects_When_the_result_is_stale():
    # Arrange
    envelope = {"status": "OK", "structured_content": {"checks": []}, "text": "ok"}

    # Act
    target = stale.attach_stale_warnings(
        envelope, _Registry({"Box"}), "h", object(), [_Object("Box")]
    )

    # Assert
    assert target["status"] == "OK"
    assert [w["id"] for w in target["structured_content"]["warnings"]] == ["stale.unverified"]
    assert target["text"].endswith("out of date: Box (unverified).")


def test_Should_not_touch_a_refusal_When_the_structured_result_is_empty():
    # Arrange
    envelope = {"status": "INVALID_INPUT", "structured_content": {}, "text": "no"}

    # Act
    target = stale.attach_stale_warnings(
        envelope, _Registry({"Box"}), "h", object(), [_Object("Box")]
    )

    # Assert
    assert target == {"status": "INVALID_INPUT", "structured_content": {}, "text": "no"}


def test_Should_return_the_text_unchanged_When_there_are_no_warnings():
    # Arrange
    text = "done"

    # Act
    target = with_stale_text(text, [])

    # Assert
    assert target == text


def test_Should_carry_the_self_read_warnings_into_the_verdict_When_the_oracles_agree():
    # Arrange
    path = _stl("stl-clean-control")
    legs = [
        export_oracle.stl_oracle(path, BOX_VOLUME, BAND),
        export_oracle.StdlibStlOracle().check(path),
    ]
    warning = {
        "id": "stale.unverified",
        "passed": False,
        "detail": {"message": "Box is stale", "objects": ["Box"]},
    }
    facts = {**_facts(path), "warnings": [warning]}

    # Act
    target = export_verdict.assemble_export_verdict(legs, facts, banner={})

    # Assert
    assert target["status"] == "OK"
    assert target["structured_content"]["verdict"] == "OK"
    assert target["structured_content"]["warnings"] == [warning]
    assert "Box (unverified)" in target["text"]


def test_Should_add_no_warnings_key_When_the_self_read_carries_none():
    # Arrange
    path = _stl("stl-clean-control")
    legs = [export_oracle.stl_oracle(path, BOX_VOLUME, BAND)]

    # Act
    target = export_verdict.assemble_export_verdict(legs, _facts(path), banner={})

    # Assert
    assert "warnings" not in target["structured_content"]


def test_Should_list_the_warnings_in_name_order_When_several_objects_are_stale():
    # Arrange
    scope = [_Object("Zed"), _Object("Alpha"), _Object("Mid")]

    # Act
    target = _warnings(_Registry({"Zed", "Alpha"}), scope)

    # Assert
    assert [w["detail"]["objects"] for w in target] == [["Alpha"], ["Zed"]]


class _Document:
    def __init__(self, name):
        self.Name = name


def test_Should_warn_frozen_with_a_qualified_name_When_a_link_reaches_a_foreign_frozen_object():
    # Arrange
    document, other = _Document("Assembly"), _Document("Part")
    foreign = _Object("Box", status="Freezed")
    foreign.Document = other
    link = _Object("Link", [foreign])
    link.Document = document

    # Act
    target = stale.stale_warnings(_Registry(set()), "h", document, [link])

    # Assert
    assert [(w["id"], w["detail"]["objects"]) for w in target] == [("stale.frozen", ["Part#Box"])]


def test_Should_warn_unverified_When_the_other_document_is_tracked_and_holds_the_object():
    # Arrange
    document, other = _Document("Assembly"), _Document("Part")
    foreign = _Object("Box")
    foreign.Document = other
    link = _Object("Link", [foreign])
    link.Document = document
    registry = _Registry(set())
    registry._foreign = {id(other): ["Box"]}

    # Act
    target = stale.stale_warnings(registry, "h", document, [link])

    # Assert
    assert [(w["id"], w["detail"]["objects"]) for w in target] == [
        ("stale.unverified", ["Part#Box"])
    ]


def test_Should_not_confuse_a_foreign_object_with_a_local_one_When_both_share_a_name():
    # Arrange
    document, other = _Document("Assembly"), _Document("Part")
    foreign = _Object("Box")
    foreign.Document = other
    local = _Object("Box", [foreign])
    local.Document = document

    # Act
    target = stale.stale_warnings(_Registry({"Box"}), "h", document, [local])

    # Assert
    assert [w["detail"]["objects"] for w in target] == [["Box"]]


def test_Should_keep_the_acyclic_dependencies_When_the_measured_object_sits_on_a_cycle():
    # Arrange
    fusion, box = _Object("Fusion"), _Object("BoxB")
    fusion.OutList = [box]
    box.OutList = [fusion]

    # Act
    target = _warnings(_Registry({"BoxB"}), [fusion])

    # Assert
    assert [w["detail"]["objects"] for w in target] == [["BoxB"]]


def test_Should_keep_the_measurement_When_the_out_list_raises():
    # Arrange
    class Broken(_Object):
        @property
        def OutList(self):
            raise RuntimeError("graph unreadable")

        @OutList.setter
        def OutList(self, _value):
            pass

    # Act
    target = _warnings(_Registry({"Box"}), [Broken("Box")])

    # Assert
    assert [w["id"] for w in target] == ["stale.unverified"]


def test_Should_round_the_text_numbers_When_a_generated_text_carries_the_stale_sentence():
    # Arrange
    from freecad_buddy.adapters.mcp_server import _to_call_result
    from freecad_buddy.contracts import summary_text

    structured = {"length": 10.123456789}
    envelope = {
        "status": "OK",
        "structured_content": structured,
        "text": summary_text(structured),
        "display_decimals": 2,
    }
    stale.add_warnings(envelope, [stale._warning(stale.UNVERIFIED_ID, "Box")])

    # Act
    target = _to_call_result(envelope)

    # Assert
    assert target.structuredContent["structured_content"]["length"] == 10.12
    assert target.structuredContent["text"].splitlines()[0] == "length: 10.12"
    assert "Box (unverified)" in target.structuredContent["text"]


def test_Should_leave_the_text_alone_When_a_warning_is_not_a_stale_one():
    # Arrange
    other = {"id": "sketch.partially_redundant", "passed": False}

    # Act
    target = with_stale_text("ok", [other])

    # Assert
    assert target == "ok"
