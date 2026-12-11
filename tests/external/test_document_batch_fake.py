"""``document_batch`` on a fake document: references, per-step checks and deleted objects.

The batch, the mutation bracket and the TNP audit run as shipped; ``batch_fake`` replaces only
what reads FreeCAD. Each case is a sequence a real FreeCAD recompute can produce.
"""

import batch_fake
import pytest

from freecad_buddy.usecases import batch, shim, step_mode, tnp_guard, transaction, unverified

_REAL_RECORD_RESULT = unverified.record_result

SCHEMAS = {
    "sketch_set_datum": batch_fake.schema("sketch", "value"),
    "feature_pad": batch_fake.schema("name"),
    "sketch_add_geometry": batch_fake.schema("sketch"),
    "feature_fillet": batch_fake.schema("name"),
    "feature_set_parameters": batch_fake.schema("name", "edges"),
    "feature_sweep": batch_fake.schema("name"),
    "feature_part_boolean": batch_fake.schema("name", "operation", "base", "tools"),
    "document_object_delete": batch_fake.schema("objects"),
}
FILLET_BASE = ("Fillet", "Base", "Pad0")
DATUM = {"tool": "sketch_set_datum", "params": {"sketch": "Sk", "value": 5}}
PAD = {"tool": "feature_pad", "params": {"name": "Pad2"}}
SWEEP = {"tool": "feature_sweep", "params": {"name": "S"}}


@pytest.fixture(autouse=True)
def _fake_freecad(monkeypatch):
    batch_fake.install(monkeypatch)


def _set_datum(document, _params):
    document.datum_moved = True
    return ["Sk"]


def _pad(document, params):
    document.addObject("PartDesign::Pad", params["name"])
    return [params["name"]]


def _drop_the_third_edge(document):
    """FreeCAD rewrites ``Fillet.Base`` at the recompute once the datum moved."""
    if document.datum_moved:
        document.refs[FILLET_BASE] = ["Edge1", "Edge2"]


def _filleted_document():
    document = batch_fake.Doc(["Pad0", "Fillet", "Sk"])
    document.refs[FILLET_BASE] = ["Edge1", "Edge2", "Edge3"]
    document.datum_moved = False
    document.on_recompute.append(_drop_the_third_edge)
    return document


REFERENCE_STEPS = {
    "sketch_set_datum": batch_fake.step_tool("sketch_set_datum", _set_datum, state_name="Sk"),
    "feature_pad": batch_fake.step_tool("feature_pad", _pad),
}


def _run(document, table, schemas, steps, recompute=True):
    registry = batch_fake.Registry(document)
    return batch.document_batch(registry, table, schemas, doc="h", steps=steps, recompute=recompute)


def _audit(envelope):
    return envelope["structured_content"]["mutation"]["post_verify"]["tnp_audit"]


def test_Should_flag_the_dropped_reference_When_a_single_edit_lets_a_recompute_drop_it():
    # Arrange
    document = _filleted_document()
    op = lambda doc: _set_datum(doc, {})  # noqa: E731

    # Act
    _, envelope = transaction.run_mutation(document, "h", "set datum", op, fp_before=batch_fake.FP)

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert _audit(envelope)["status"] == "FLAGGED"


def test_Should_flag_the_dropped_reference_When_a_geometry_step_makes_the_batch_recompute_between():
    # Arrange
    document = _filleted_document()

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM, PAD])

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert _audit(envelope)["status"] == "FLAGGED"
    assert envelope["structured_content"]["failed_step"] == 0
    assert "suspect_steps" not in envelope["detail"].get("data", {})


def test_Should_flag_the_dropped_reference_When_a_deferred_batch_recomputes_between_steps():
    # Arrange
    document = _filleted_document()

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM, PAD], recompute=False)

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert "Fillet.Base DROPPED" in envelope["text"]
    assert envelope["structured_content"]["failed_step"] == 0
    assert envelope["detail"]["data"]["suspect_steps"] == [0, 0]


@pytest.mark.parametrize("recompute", [True, False])
def test_Should_flag_the_dropped_reference_When_the_owner_was_created_by_an_earlier_step(
    recompute,
):
    # Arrange
    document = batch_fake.Doc(["Pad0", "Sk"])
    document.datum_moved = False
    created = ("Round", "Base", "Pad0")

    def make_round(doc, _params):
        doc.addObject("PartDesign::Fillet", "Round")
        doc.refs[created] = ["Edge1", "Edge2", "Edge3"]
        return ["Round"]

    def drop_an_edge(doc):
        if doc.datum_moved and created in doc.refs:
            doc.refs[created] = ["Edge1", "Edge2"]

    document.on_recompute.append(drop_an_edge)
    table = {
        **REFERENCE_STEPS,
        "feature_fillet": batch_fake.step_tool("feature_fillet", make_round),
    }
    schemas = {**SCHEMAS, "feature_fillet": batch_fake.schema("name")}
    fillet = {"tool": "feature_fillet", "params": {"name": "Round"}}

    # Act
    envelope = _run(document, table, schemas, [fillet, DATUM, PAD], recompute=recompute)

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert "Round.Base DROPPED" in envelope["text"]
    assert envelope["structured_content"]["mutation"]["post_verify"]["tnp_audit"]["status"] in (
        "FLAGGED",
    )


@pytest.mark.parametrize("recompute", [True, False])
def test_Should_flag_the_dropped_reference_When_a_later_step_touches_the_owner(recompute):
    # Arrange
    document = _filleted_document()

    def set_radius(doc, _params):
        return ["Fillet"]

    table = {
        **REFERENCE_STEPS,
        "feature_set_parameters": batch_fake.step_tool("feature_set_parameters", set_radius),
    }
    schemas = {**SCHEMAS, "feature_set_parameters": batch_fake.schema("name")}
    radius = {"tool": "feature_set_parameters", "params": {"name": "Fillet2"}}

    # Act
    envelope = _run(document, table, schemas, [DATUM, radius], recompute=recompute)

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert "Fillet.Base DROPPED" in envelope["text"]


def test_Should_commit_When_a_deferred_batch_recomputes_between_steps_and_no_reference_changes():
    # Arrange
    document = _filleted_document()
    document.on_recompute.clear()

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM, PAD], recompute=False)

    # Assert
    assert envelope["status"] == "OK"


def test_Should_accept_the_reference_a_step_wrote_When_a_later_step_makes_the_batch_recompute():
    # Arrange
    document = _filleted_document()
    document.on_recompute.clear()

    def narrow_the_fillet(doc, _params):
        doc.refs[FILLET_BASE] = ["Edge1", "Edge2"]
        return ["Fillet"]

    table = {
        **REFERENCE_STEPS,
        "feature_fillet": batch_fake.step_tool("feature_fillet", narrow_the_fillet),
    }
    schemas = {**SCHEMAS, "feature_fillet": batch_fake.schema("name")}
    steps = [{"tool": "feature_fillet", "params": {"name": "Fillet2"}}, PAD]

    # Act
    envelope = _run(document, table, schemas, steps)

    # Assert
    assert envelope["status"] == "OK"
    assert document.refs[FILLET_BASE] == ["Edge1", "Edge2"]


def _sweep(document, params):
    document.addObject("PartDesign::AdditivePipe", params["name"])
    return [params["name"]]


def _rebuild_the_sweep(document):
    """The profile datum drives the sweep: once it moved, the rebuilt sweep is degenerate."""
    sweep = document.getObject("S")
    if sweep is not None:
        sweep.degenerate = document.datum_moved


CHECKS: list[str] = []


@step_mode.result_check
def _sweep_check(document):
    CHECKS.append("sweep")
    if getattr(document.getObject("S"), "degenerate", False):
        raise transaction.RecomputeFailure("sweep.degenerate", "S added no volume (0 mm^3)")


def _value_check(document):
    """Pins the value the step wrote, as ``feature_set_parameters`` does."""
    if getattr(document.getObject("S"), "degenerate", False):
        raise transaction.RecomputeFailure("value.overwritten", "S no longer reads the value")


def _sweep_document(datum_moved=False):
    document = batch_fake.Doc(["Sk"])
    document.datum_moved = datum_moved
    document.on_recompute.append(_rebuild_the_sweep)
    return document


SWEEP_STEPS = {
    "feature_sweep": batch_fake.step_tool("feature_sweep", _sweep, recompute_check=_sweep_check),
    "feature_pad": batch_fake.step_tool("feature_pad", _pad),
    "sketch_set_datum": batch_fake.step_tool("sketch_set_datum", _set_datum, state_name="Sk"),
}


PAD3 = {"tool": "feature_pad", "params": {"name": "Pad3"}}


def test_Should_name_the_sweep_step_exactly_When_the_sweep_is_degenerate_as_built():
    # Arrange
    document = _sweep_document(datum_moved=True)

    # Act
    envelope = _run(document, SWEEP_STEPS, SCHEMAS, [PAD, SWEEP, PAD3])

    # Assert
    assert envelope["status"] == "RECOMPUTE_ERROR"
    assert envelope["structured_content"]["failed_step"] == 1
    assert envelope["detail"]["code"] == "sweep.degenerate"
    assert "suspect_steps" not in envelope["detail"].get("data", {})
    assert envelope["structured_content"]["mutation"]["rolled_back"] is True


@pytest.mark.parametrize(
    ("steps", "last"),
    [([SWEEP, DATUM], 1), ([SWEEP, PAD, DATUM], 2), ([SWEEP, PAD, PAD3, DATUM], 3)],
)
def test_Should_refuse_the_batch_When_a_later_step_degrades_an_earlier_sweep(steps, last):
    # Arrange
    document = _sweep_document()

    # Act
    envelope = _run(document, SWEEP_STEPS, SCHEMAS, steps)

    # Assert
    assert envelope["status"] == "RECOMPUTE_ERROR"
    assert envelope["structured_content"]["failed_step"] == 0
    assert envelope["detail"]["code"] == "sweep.degenerate"
    assert envelope["detail"]["data"]["suspect_steps"] == [0, last]
    assert envelope["structured_content"]["mutation"]["rolled_back"] is True


def test_Should_run_a_result_check_again_after_the_last_step_When_no_step_breaks_it():
    # Arrange
    document = _sweep_document()
    CHECKS.clear()

    # Act
    envelope = _run(document, SWEEP_STEPS, SCHEMAS, [SWEEP, PAD])

    # Assert
    assert envelope["status"] == "OK"
    assert CHECKS == ["sweep", "sweep"]


def test_Should_not_run_a_result_check_again_When_the_batch_does_not_recompute():
    # Arrange
    document = _sweep_document()
    CHECKS.clear()

    # Act
    envelope = _run(document, SWEEP_STEPS, SCHEMAS, [SWEEP, DATUM], recompute=False)

    # Assert
    assert envelope["status"] == "OK"
    assert CHECKS == []


def test_Should_pass_a_check_that_pins_a_written_value_When_a_later_step_rewrites_it():
    # Arrange
    document = _sweep_document()
    table = {
        **SWEEP_STEPS,
        "feature_sweep": batch_fake.step_tool(
            "feature_sweep", _sweep, recompute_check=_value_check
        ),
    }

    # Act
    envelope = _run(document, table, SCHEMAS, [SWEEP, PAD, DATUM])

    # Assert
    assert envelope["status"] == "OK"


def test_Should_skip_the_sweep_check_When_a_later_step_deleted_the_sweep():
    # Arrange
    document = _sweep_document()
    CHECKS.clear()
    deleted: set = set()

    def forget_the_sweep(_document):
        deleted.update(["S"])

    def delete(doc, params):
        for name in params["objects"]:
            doc.removeObject(name)
        return list(params["objects"])

    table = {
        **SWEEP_STEPS,
        "document_object_delete": batch_fake.step_tool(
            "document_object_delete",
            delete,
            precheck=forget_the_sweep,
            deleted=deleted,
            report=lambda _doc: {"deleted": ["S"]},
        ),
    }
    steps = [SWEEP, DATUM, {"tool": "document_object_delete", "params": {"objects": ["S"]}}]

    # Act
    envelope = _run(document, table, SCHEMAS, steps)

    # Assert
    assert envelope["status"] == "OK"
    assert CHECKS == ["sweep"]


def test_Should_commit_When_a_cut_by_two_tools_is_deleted_by_a_later_step():
    # Arrange
    document = batch_fake.Doc(["A", "T1", "T2"])
    deleted: set = set()

    def cut(doc, params):
        doc.addObject("Part::MultiFuse", f"{params['name']}_tools")
        doc.addObject("Part::Cut", params["name"])
        return [params["name"], f"{params['name']}_tools"]

    def delete(doc, params):
        for name in params["objects"]:
            doc.removeObject(name)
        return list(params["objects"])

    table = {
        "feature_part_boolean": batch_fake.step_tool(
            "feature_part_boolean",
            cut,
            recompute_check=_check_the_cut,
            report=lambda _doc: {"result": "B"},
        ),
        "document_object_delete": batch_fake.step_tool(
            "document_object_delete",
            delete,
            precheck=lambda _doc: deleted.update(["B"]),
            deleted=deleted,
            report=lambda _doc: {"deleted": ["B"]},
        ),
    }
    steps = [
        {
            "tool": "feature_part_boolean",
            "params": {"name": "B", "operation": "cut", "base": "A", "tools": ["T1", "T2"]},
        },
        {"tool": "document_object_delete", "params": {"objects": ["B"]}},
    ]

    # Act
    envelope = _run(document, table, SCHEMAS, steps)

    # Assert
    assert envelope["status"] == "OK"
    assert document.getObject("B") is None


def _check_the_cut(document):
    document.getObject("B").State


@pytest.mark.parametrize("recompute", [True, False])
def test_Should_fail_the_batch_When_an_object_was_already_invalid_before_it(recompute):
    # Arrange
    # A single call fails on any invalid object at its recompute; a batch does the same.
    document = _filleted_document()
    document.on_recompute.clear()
    document.getObject("Fillet").valid = False

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM, PAD], recompute=recompute)

    # Assert
    assert envelope["status"] == "RECOMPUTE_ERROR"
    assert "Fillet" in envelope["text"]


def _external_geometry_document():
    """``Sk2`` projects three edges of ``Pad0``; a moved datum drops one at the next recompute."""
    document = batch_fake.Doc(["Sk0", "Pad0", "Sk2"])
    document.refs[("Sk2", "ExternalGeometry", "Pad0")] = ["Edge1", "Edge2", "Edge3"]
    document.datum_moved = False

    def drop_the_third_edge(doc):
        if doc.datum_moved:
            doc.refs[("Sk2", "ExternalGeometry", "Pad0")] = ["Edge1", "Edge2"]

    document.on_recompute.append(drop_the_third_edge)
    return document


def _add_geometry(_document, _params):
    return ["Sk2"]


SKETCH_STEPS = {
    **REFERENCE_STEPS,
    "sketch_add_geometry": batch_fake.step_tool(
        "sketch_add_geometry", _add_geometry, state_name="Sk2"
    ),
}
ADD_GEOMETRY = {"tool": "sketch_add_geometry", "params": {"sketch": "Sk2"}}


def test_Should_flag_the_dropped_reference_When_a_single_datum_edit_drops_an_external_edge():
    # Arrange
    document = _external_geometry_document()
    op = lambda doc: _set_datum(doc, {})  # noqa: E731

    # Act
    _, envelope = transaction.run_mutation(document, "h", "set datum", op, fp_before=batch_fake.FP)

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert _audit(envelope)["status"] == "FLAGGED"


@pytest.mark.parametrize("recompute", [True, False])
def test_Should_refuse_the_batch_When_a_sketch_step_follows_the_step_that_dropped_an_edge(
    recompute,
):
    # Arrange
    document = _external_geometry_document()

    # Act
    envelope = _run(
        document, SKETCH_STEPS, SCHEMAS, [DATUM, PAD, ADD_GEOMETRY], recompute=recompute
    )

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert "Sk2.ExternalGeometry DROPPED" in envelope["text"]
    assert envelope["structured_content"]["mutation"]["rolled_back"] is True
    assert envelope["structured_content"]["failed_step"] == 0
    suspects = envelope["detail"].get("data", {}).get("suspect_steps")
    assert suspects == (None if recompute else [0, 0])


def _delete_and_fillet_document():
    document = batch_fake.Doc(["Pad0", "F"])
    document.refs[("F", "Base", "Pad0")] = ["Edge1", "Edge2"]
    deleted: set = set()

    def delete(doc, params):
        for name in params["objects"]:
            doc.removeObject(name)
            doc.refs.pop((name, "Base", "Pad0"), None)
        return list(params["objects"])

    def fillet(doc, params):
        doc.addObject("PartDesign::Fillet", params["name"])
        doc.refs[(params["name"], "Base", "Pad0")] = ["Edge3", "Edge4"]
        return [params["name"]]

    table = {
        "document_object_delete": batch_fake.step_tool(
            "document_object_delete",
            delete,
            precheck=lambda _doc: deleted.update(["F"]),
            deleted=deleted,
            report=lambda _doc: {"deleted": ["F"]},
        ),
        "feature_fillet": batch_fake.step_tool("feature_fillet", fillet),
    }
    return document, table


@pytest.mark.parametrize("recompute", [True, False])
def test_Should_commit_When_a_step_creates_again_the_name_an_earlier_step_deleted(recompute):
    # Arrange
    document, table = _delete_and_fillet_document()
    steps = [
        {"tool": "document_object_delete", "params": {"objects": ["F"]}},
        {"tool": "feature_fillet", "params": {"name": "F"}},
    ]

    # Act
    envelope = _run(document, table, SCHEMAS, steps, recompute=recompute)

    # Assert
    assert envelope["status"] == "OK"
    assert document.refs[("F", "Base", "Pad0")] == ["Edge3", "Edge4"]


def test_Should_report_the_post_verify_of_each_step_When_the_batch_recomputes():
    # Arrange
    document = _filleted_document()
    document.on_recompute.clear()

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM, PAD])

    # Assert
    entries = envelope["structured_content"]["steps"]
    assert [entry["post_verify"]["passed"] for entry in entries] == [True, True]
    assert envelope["structured_content"]["mutation"]["post_verify"] == entries[-1]["post_verify"]
    assert document.recomputes == 2


def test_Should_report_no_post_verify_of_a_step_When_the_batch_does_not_recompute():
    # Arrange
    document = _filleted_document()
    document.on_recompute.clear()

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM], recompute=False)

    # Assert
    assert "post_verify" not in envelope["structured_content"]["steps"][0]


def _narrow_to(document, params):
    document.refs[FILLET_BASE] = list(params["edges"])
    return ["Fillet"]


@pytest.mark.parametrize("recompute", [True, False])
def test_Should_commit_When_a_later_step_rewrites_a_reference_an_earlier_step_wrote(recompute):
    # Arrange
    document = _filleted_document()
    document.on_recompute.clear()
    table = {
        **REFERENCE_STEPS,
        "feature_set_parameters": batch_fake.step_tool("feature_set_parameters", _narrow_to),
    }
    steps = [
        {
            "tool": "feature_set_parameters",
            "params": {"name": "Fillet", "edges": ["Edge1", "Edge2"]},
        },
        {"tool": "feature_set_parameters", "params": {"name": "Fillet", "edges": ["Edge1"]}},
    ]

    # Act
    envelope = _run(document, table, SCHEMAS, steps, recompute=recompute)

    # Assert
    assert envelope["status"] == "OK"
    assert document.refs[FILLET_BASE] == ["Edge1"]


def test_Should_not_run_a_result_check_When_a_deferred_batch_closes_before_a_geometry_step():
    # Arrange
    # The close of a chain of deferred calls runs the post-verify of the members only.
    document = _sweep_document(datum_moved=True)
    CHECKS.clear()

    # Act
    envelope = _run(document, SWEEP_STEPS, SCHEMAS, [SWEEP, PAD], recompute=False)

    # Assert
    assert envelope["status"] == "OK"
    assert CHECKS == []


def test_Should_start_each_step_from_the_references_the_previous_step_ended_in(monkeypatch):
    # Arrange
    document = _filleted_document()
    document.on_recompute.clear()
    found = []
    given = []

    def narrow(doc, params):
        found.append(batch_fake.fake_snapshot_references(doc))
        doc.refs[FILLET_BASE] = list(params["edges"])
        return ["Fillet"]

    real = transaction.recompute_and_verify

    def spy(doc, handle, touched, refs_before, *rest):
        given.append(refs_before)
        return real(doc, handle, touched, refs_before, *rest)

    monkeypatch.setattr(transaction, "recompute_and_verify", spy)
    table = {"feature_set_parameters": batch_fake.step_tool("feature_set_parameters", narrow)}
    steps = [
        {"tool": "feature_set_parameters", "params": {"name": "Fillet", "edges": edges}}
        for edges in (["Edge1", "Edge2"], ["Edge1"])
    ]

    # Act
    envelope = _run(document, table, SCHEMAS, steps)

    # Assert
    assert envelope["status"] == "OK"
    assert given == found
    assert given[0] != given[1]


def test_Should_read_the_references_twice_per_step_and_once_to_start_When_the_batch_recomputes(
    monkeypatch,
):
    # Arrange
    document = _filleted_document()
    document.on_recompute.clear()
    reads = []
    real = tnp_guard.snapshot_references

    def counting(doc, owners=None):
        reads.append(owners)
        return real(doc, owners)

    monkeypatch.setattr(tnp_guard, "snapshot_references", counting)

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM, PAD, PAD3])

    # Assert
    assert envelope["status"] == "OK"
    assert len(reads) == 1 + 2 * 3
    # The reading of what a step wrote covers only the objects it touched.
    assert [owners for owners in reads if owners is not None] == [{"Sk"}, {"Pad2"}, {"Pad3"}]


class _SetRegistry(batch_fake.Registry):
    """A registry that keeps the unverified set, as ``DocumentRegistry`` does."""

    def __init__(self, doc, members):
        super().__init__(doc)
        self.members = list(members)

    def unverified(self, _handle, _document=None):
        return list(self.members)

    def clear_unverified(self, _handle, names):
        self.members = [m for m in self.members if m not in names]

    def mark_unverified(self, _handle, names, _document=None):
        self.members += [n for n in names if n not in self.members]


class _Shape:
    def isNull(self):  # noqa: N802
        return False


def _old_member_document(monkeypatch):
    """``P`` is unverified and built from sketch ``S``; a moved datum of ``S`` breaks ``P``'s shape.

    FreeCAD still reports ``P`` valid (``isValid()``), so only ``verify_shape`` sees it.
    """
    document = batch_fake.Doc(["S", "P"])
    document.getObject("P").Shape = _Shape()
    document.datum_moved = False
    monkeypatch.setattr(shim, "frozen_objects", lambda _d: [])
    monkeypatch.setattr(shim, "is_frozen", lambda _o: False)

    def verify_shape(_registry, doc=None, object=None):  # noqa: A002
        if object == "P" and document.datum_moved:
            return {"status": "SPEC_FAILED", "detail": {"message": "P: shape check failed"}}
        return {"status": "OK", "detail": None, "structured_content": {}}

    monkeypatch.setattr(transaction.verify, "verify_shape", verify_shape)
    return document


OLD_MEMBER_STEPS = {
    "sketch_set_datum": batch_fake.step_tool("sketch_set_datum", _set_datum, state_name="S"),
    "feature_pad": batch_fake.step_tool("feature_pad", _pad),
}
SET_DATUM_S = {"tool": "sketch_set_datum", "params": {"sketch": "S", "value": 5}}


def test_Should_refuse_the_pad_When_a_chain_of_deferred_calls_degraded_an_old_member(monkeypatch):
    # Arrange
    monkeypatch.setattr(unverified, "record_result", _REAL_RECORD_RESULT)
    document = _old_member_document(monkeypatch)
    registry = _SetRegistry(document, ["P"])

    # Act
    OLD_MEMBER_STEPS["sketch_set_datum"](registry, doc="h", recompute=False, sketch="S", value=5)
    pad = OLD_MEMBER_STEPS["feature_pad"](registry, doc="h", recompute=False, name="X")

    # Assert
    assert pad["status"] != "OK"
    assert "P" in registry.members


def test_Should_refuse_the_batch_When_a_deferred_step_degrades_an_old_unverified_member(
    monkeypatch,
):
    # Arrange
    monkeypatch.setattr(unverified, "record_result", _REAL_RECORD_RESULT)
    document = _old_member_document(monkeypatch)
    registry = _SetRegistry(document, ["P"])

    # Act
    envelope = batch.document_batch(
        registry, OLD_MEMBER_STEPS, SCHEMAS, doc="h", steps=[SET_DATUM_S, PAD], recompute=False
    )

    # Assert
    assert envelope["status"] != "OK"
    assert envelope["structured_content"]["failed_step"] == 0
    assert document.getObject("X") is None


def test_Should_free_the_names_of_the_members_When_a_step_deletes_their_body():
    # Arrange
    document = batch_fake.Doc(["Body", "Pad", "Sketch"])
    document.getObject("Body").TypeId = "PartDesign::Body"
    document.getObject("Body").Group = [document.getObject("Pad"), document.getObject("Sketch")]
    for obj in document.Objects:
        obj.isDerivedFrom = lambda _type: False
        obj.InList = []
    steps = [
        {"tool": "document_object_delete", "params": {"objects": ["Body"]}},
        {"tool": "feature_part_primitive", "params": {"name": "Pad", "kind": "box"}},
    ]

    # Act
    refusal = batch.find_name_collision(steps, document)

    # Assert
    assert refusal is None


def test_Should_flag_a_reference_a_recompute_made_and_a_later_recompute_dropped(monkeypatch):
    # Arrange
    # The first recompute makes ``Sk2.ExternalGeometry`` appear (an attachment that resolves); the
    # second drops one of its edges. Step 1 must grade it against the document as step 0's
    # recompute left it. A baseline read before that recompute has no such reference, so the drop
    # would go unseen.
    document = batch_fake.Doc(["Sk0", "Pad0", "Sk2"])
    key = ("Sk2", "ExternalGeometry", "Pad0")
    state = {"recomputes": 0}

    def resolve_then_drop(doc):
        state["recomputes"] += 1
        doc.refs[key] = ["Edge1", "Edge2"] if state["recomputes"] == 1 else ["Edge1"]

    document.on_recompute.append(resolve_then_drop)
    document.datum_moved = False

    # Act
    envelope = _run(document, SKETCH_STEPS, SCHEMAS, [DATUM, PAD])

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert envelope["structured_content"]["failed_step"] == 1
    assert "Sk2.ExternalGeometry DROPPED" in envelope["text"]


def test_Should_refuse_the_batch_When_a_step_writes_a_reference_of_an_object_it_did_not_report():
    # Arrange
    document = _filleted_document()
    document.on_recompute.clear()

    def narrow_without_saying_so(doc, _params):
        doc.refs[FILLET_BASE] = ["Edge1", "Edge2"]
        return ["Sk"]

    table = {
        **REFERENCE_STEPS,
        "sketch_set_datum": batch_fake.step_tool(
            "sketch_set_datum", narrow_without_saying_so, state_name="Sk"
        ),
    }

    # Act
    envelope = _run(document, table, SCHEMAS, [DATUM, PAD])

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert "Fillet.Base DROPPED" in envelope["text"]


def test_Should_refuse_the_mutation_When_an_inner_recompute_drops_an_unreported_reference():
    # Arrange
    # A fillet or chamfer recomputes inside its op. FreeCAD rewrites ``Sk2.ExternalGeometry``
    # there;
    # the op reports only ``Fillet`` and ``Body``. The audit grades the unreported owner against
    # what it held before the op, as it does for a pad, which recomputes nowhere inside its op.
    document = batch_fake.Doc(["Pad", "Sk2", "Body"])
    key = ("Sk2", "ExternalGeometry", "Pad")
    document.refs[key] = ["Edge1", "Edge2"]

    def dress_up(doc):
        doc.addObject("PartDesign::Fillet", "Fillet")
        doc.refs[key] = ["Edge1"]
        doc.recompute()
        return ["Fillet", "Body"]

    # Act
    _, envelope = transaction.run_mutation(
        document, "h", "fillet", dress_up, fp_before=batch_fake.FP
    )

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert _audit(envelope)["status"] == "FLAGGED"
    assert "Sk2.ExternalGeometry DROPPED" in envelope["text"]
