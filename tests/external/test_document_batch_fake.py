"""``document_batch`` on a fake document: references, per-step checks and deleted objects.

The batch, the mutation bracket and the TNP audit run as shipped; ``batch_fake`` replaces only
what reads FreeCAD. Each case is a sequence a real FreeCAD recompute can produce.
"""

import batch_fake
import pytest

from freecad_buddy.usecases import batch, features, step_mode, tnp_guard, transaction

SCHEMAS = {
    "sketch_set_datum": batch_fake.schema("sketch", "value"),
    "feature_pad": batch_fake.schema("name"),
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


def test_Should_flag_the_dropped_reference_When_a_deferred_batch_recomputes_between_steps():
    # Arrange
    document = _filleted_document()

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM, PAD], recompute=False)

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert "Fillet.Base DROPPED" in envelope["text"]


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


REPEATS: list[bool] = []


@step_mode.repeatable
def _sweep_check(document, repeat=False):
    REPEATS.append(repeat)
    if getattr(document.getObject("S"), "degenerate", False):
        raise transaction.RecomputeFailure("sweep.degenerate", "S added no volume (0 mm^3)")


def _value_check(document):
    """Pins the value the step wrote, as ``feature_set_parameters`` does."""
    if getattr(document.getObject("S"), "degenerate", False):
        raise transaction.RecomputeFailure("value.overwritten", "S no longer reads the value")


def _sweep_document():
    document = batch_fake.Doc(["Sk"])
    document.datum_moved = False
    document.on_recompute.append(_rebuild_the_sweep)
    return document


SWEEP_STEPS = {
    "feature_sweep": batch_fake.step_tool("feature_sweep", _sweep, recompute_check=_sweep_check),
    "feature_pad": batch_fake.step_tool("feature_pad", _pad),
    "sketch_set_datum": batch_fake.step_tool("sketch_set_datum", _set_datum, state_name="Sk"),
}


PAD3 = {"tool": "feature_pad", "params": {"name": "Pad3"}}


@pytest.mark.parametrize(
    ("steps", "first_suspect"),
    [([SWEEP, DATUM], 0), ([SWEEP, PAD, DATUM], 1), ([SWEEP, PAD, PAD3, DATUM], 2)],
)
def test_Should_refuse_the_batch_When_a_later_step_makes_an_earlier_sweep_degenerate(
    steps, first_suspect
):
    # Arrange
    document = _sweep_document()

    # Act
    envelope = _run(document, SWEEP_STEPS, SCHEMAS, steps)

    # Assert
    assert envelope["status"] == "RECOMPUTE_ERROR"
    assert envelope["structured_content"]["failed_step"] == 0
    assert envelope["detail"]["code"] == "sweep.degenerate"
    assert envelope["detail"]["data"]["suspect_steps"] == [first_suspect, len(steps) - 1]
    assert envelope["structured_content"]["mutation"]["rolled_back"] is True


def test_Should_commit_and_run_the_repeat_cheaply_When_no_step_breaks_the_sweep():
    # Arrange
    document = _sweep_document()
    REPEATS.clear()

    # Act
    envelope = _run(document, SWEEP_STEPS, SCHEMAS, [SWEEP, PAD])

    # Assert
    assert envelope["status"] == "OK"
    assert REPEATS == [False, True]


def test_Should_run_a_check_that_pins_a_written_value_once_When_a_later_step_rewrites_it():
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


def test_Should_commit_When_a_deferred_batch_drops_a_reference_of_an_object_already_invalid():
    # Arrange
    document = _filleted_document()
    document.getObject("Fillet").valid = False

    # Act
    envelope = _run(document, REFERENCE_STEPS, SCHEMAS, [DATUM, PAD], recompute=False)

    # Assert
    assert envelope["status"] == "OK"


def _record(owner, prop, names, target="Pad0", mapped=None):
    entries = [
        {"mapped": mapped and mapped[i], "indexed": name, "missing": False, "witness": None}
        for i, name in enumerate(names)
    ]
    return {"owner": owner, "prop": prop, "target": target, "entries": entries}


def test_Should_keep_only_the_last_record_of_a_link_When_two_steps_write_it():
    # Arrange
    first = _record("Fillet", "Base", ["Edge1", "Edge2"])
    second = _record("Fillet", "Base", ["Edge1"])
    other = _record("Pad2", "Profile", [], target="Sk")

    # Act
    merged = tnp_guard.record_step_writes([first, other], [second], ["Fillet"], None)

    # Assert
    assert merged == [other, second]


def test_Should_drop_a_record_When_a_later_step_clears_it_on_a_touched_object():
    # Arrange
    binding = _record("X", "ExpressionEngine[Length]", ["Length"], target="Vars")
    kept = _record("Y", "Base", ["Edge1"])

    # Act
    written = tnp_guard.record_step_writes([binding, kept], [], ["X"], None)

    # Assert
    assert written == [kept]


def test_Should_keep_an_earlier_write_When_a_later_step_leaves_the_record_as_it_found_it():
    # Arrange
    earlier = _record("Fillet", "Base", ["Edge1", "Edge2"])
    baseline = [_record("Fillet", "Base", ["Edge1", "Edge2"])]
    reading = [_record("Fillet", "Base", ["Edge1", "Edge2"])]

    # Act
    written = tnp_guard.record_step_writes([earlier], reading, ["Fillet"], baseline)

    # Assert
    assert written == [earlier]


def test_Should_take_the_new_spelling_When_a_recompute_only_renumbered_a_written_record():
    # Arrange
    written = [_record("Sk", "ExternalGeometry", ["Edge3", "Edge7"], mapped=["m3", "m7"])]
    renumbered = [_record("Sk", "ExternalGeometry", ["Edge5", "Edge7"], mapped=["m3", "m7"])]
    dropped = [_record("Sk", "ExternalGeometry", ["Edge5"], mapped=["m3"])]

    # Act
    rebased = tnp_guard.rebase_renumbered(written, renumbered)
    kept = tnp_guard.rebase_renumbered(written, dropped)

    # Assert
    assert rebased == renumbered
    assert kept == written


def test_Should_mark_the_solid_and_boolean_result_checks_repeatable_When_they_are_built():
    # Arrange / Act
    solid = features._solid_result_check("S", False, "sweep.invalid_result", [])
    boolean = features._part_boolean_result_check("B", "cut", ["A", "T"])

    # Assert
    assert step_mode.is_repeatable(solid)
    assert step_mode.is_repeatable(boolean)
