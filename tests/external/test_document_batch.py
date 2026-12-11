"""``document_batch`` without FreeCAD: step validation, created names, budget and catalog wiring."""

import pytest

from freecad_buddy.hosts import tool_catalog
from freecad_buddy.usecases import batch, unverified
from freecad_buddy.usecases.documents import ValidationError

OP_TABLE = tool_catalog.step_op_table()
SCHEMAS = tool_catalog._step_schemas()


class _Document:
    def __init__(self, names):
        self._names = set(names)

    def getObject(self, name):  # noqa: N802 - FreeCAD's spelling
        return object() if name in self._names else None


def _box(name):
    return {"tool": "feature_part_primitive", "params": {"kind": "box", "name": name}}


def _spec(tool):
    return next(spec for spec in tool_catalog.tool_specs() if spec.name == tool)


def test_Should_use_the_geometry_table_as_the_step_vocabulary_When_the_catalog_is_built():
    # Arrange
    declared = set(unverified.READS_GEOMETRY)

    # Act
    steps = batch.step_tools()

    # Assert
    assert steps == declared
    assert set(OP_TABLE) == declared
    assert set(batch.CREATED_NAMES) == declared


def test_Should_list_the_batch_in_the_preview_table_When_the_table_is_built():
    # Arrange / Act
    table = tool_catalog.preview_op_table()

    # Assert
    assert batch.TOOL in table
    assert set(table) - {batch.TOOL} == set(OP_TABLE)


def test_Should_be_a_mutating_tool_When_the_catalog_lists_document_batch():
    # Arrange / Act
    spec = _spec(batch.TOOL)

    # Assert
    assert spec.mutating is True
    assert spec.input_schema["required"] == ["doc", "steps"]


def test_Should_sum_the_step_budgets_When_the_batch_has_four_steps():
    # Arrange
    steps = [_box(f"B{index}") for index in range(4)]
    expected = sum(_spec("feature_part_primitive").run_budget_s({}) for _ in steps)

    # Act
    budget = _spec(batch.TOOL).run_budget_s({"steps": steps})

    # Assert
    assert budget == expected == 480.0


def test_Should_price_an_unknown_step_at_the_default_When_the_budget_is_derived():
    # Arrange
    steps = [_box("A"), {"tool": "nope", "params": {}}, "junk"]

    # Act
    budget = _spec(batch.TOOL).run_budget_s({"steps": steps})

    # Assert
    assert budget == 360.0


@pytest.mark.parametrize(
    "step",
    [
        {"tool": "script_exec", "params": {}},
        {"tool": "document_batch", "params": {}},
        {"tool": "feature_freeze", "params": {}},
        {"tool": 3, "params": {}},
        {"tool": "feature_pad"},
        {"tool": "feature_pad", "params": []},
        {"tool": "feature_part_primitive", "params": {"kind": "box", "name": "A", "recompute": 1}},
        {"tool": "feature_part_primitive", "params": {"kind": "box", "name": "A", "doc": "d"}},
        {"tool": "feature_part_primitive", "params": {"kind": "box", "name": "A", "x": 1}},
        {"tool": "feature_part_primitive", "params": {"kind": "box"}},
        "not a dict",
    ],
)
def test_Should_refuse_the_step_When_it_is_not_a_valid_step(step):
    # Arrange
    steps = [_box("Ok"), step]

    # Act
    refusal = batch.validate_steps(steps, OP_TABLE, SCHEMAS)

    # Assert
    assert refusal["status"] == "INVALID_INPUT"
    assert refusal["detail"]["code"] == batch.INVALID_STEP_CODE
    assert refusal["detail"]["data"] == {"started": False, "step": 1}


@pytest.mark.parametrize("steps", [[], None, "x", {}])
def test_Should_raise_When_steps_is_not_a_non_empty_list(steps):
    # Arrange
    act = lambda: batch.validate_steps(steps, OP_TABLE, SCHEMAS)  # noqa: E731

    # Act / Assert
    with pytest.raises(ValidationError):
        act()


def test_Should_pass_When_every_step_is_valid():
    # Arrange
    steps = [_box("A"), _box("B")]

    # Act
    refusal = batch.validate_steps(steps, OP_TABLE, SCHEMAS)

    # Assert
    assert refusal is None


def test_Should_name_the_derived_tools_object_When_a_cut_has_several_tools():
    # Arrange
    cut = {
        "tool": "feature_part_boolean",
        "params": {"operation": "cut", "base": "A", "tools": ["B", "C"], "name": "Cutter"},
    }
    single = {"tool": "feature_part_boolean", "params": {**cut["params"], "tools": ["B"]}}

    # Act
    several = batch.CREATED_NAMES["feature_part_boolean"](cut["params"])
    alone = batch.CREATED_NAMES["feature_part_boolean"](single["params"])

    # Assert
    assert several == ["Cutter", "Cutter_tools"]
    assert alone == ["Cutter"]


def test_Should_find_the_collision_When_a_name_repeats_or_exists():
    # Arrange
    repeated = [_box("A"), _box("B"), _box("A")]
    existing = [_box("A"), _box("Taken")]
    clean = [_box("A"), _box("B")]

    # Act
    repeat = batch.find_name_collision(repeated, _Document([]))
    taken = batch.find_name_collision(existing, _Document(["Taken"]))
    none = batch.find_name_collision(clean, _Document([]))

    # Assert
    assert repeat["detail"]["data"] == {"started": False, "step": 2}
    assert repeat["detail"]["code"] == batch.NAME_COLLISION_CODE
    assert taken["detail"]["data"] == {"started": False, "step": 1}
    assert none is None


def test_Should_close_the_set_before_a_deferred_batch_only_When_a_step_reads_geometry():
    # Arrange
    pure = [_box("A")]
    reading = [_box("A"), {"tool": "feature_pad", "params": {}}]

    # Act / Assert
    assert batch.batch_closes_set(pure, True) is True
    assert batch.batch_closes_set(pure, False) is False
    assert batch.batch_closes_set(reading, False) is True


_CREATING_TOOLS = {
    "sketch_create",
    "feature_body_create",
    "feature_datum",
    "feature_pad",
    "feature_pocket",
    "feature_revolve",
    "feature_loft",
    "feature_sweep",
    "feature_hole",
    "feature_fillet",
    "feature_chamfer",
    "feature_pattern",
    "feature_mirror",
    "feature_part_primitive",
    "feature_part_boolean",
}


@pytest.mark.parametrize("tool", sorted(batch.CREATED_NAMES))
def test_Should_name_the_created_object_When_the_tool_creates_one(tool):
    # Arrange
    params = {"name": "N"}

    # Act
    names = batch.CREATED_NAMES[tool](params)

    # Assert
    assert names == (["N"] if tool in _CREATING_TOOLS else [])
    assert batch.CREATED_NAMES[tool]({}) == []
    assert batch.CREATED_NAMES[tool]({"name": ""}) == []


def test_Should_refuse_When_a_step_has_an_extra_key():
    # Arrange
    step = {**_box("A"), "label": "x"}

    # Act
    refusal = batch.validate_steps([step], OP_TABLE, SCHEMAS)

    # Assert
    assert refusal["detail"]["code"] == batch.INVALID_STEP_CODE


def test_Should_refuse_When_recompute_is_not_a_boolean():
    # Arrange
    act = lambda: batch.document_batch(  # noqa: E731
        None, OP_TABLE, SCHEMAS, doc="d", steps=[_box("A")], recompute="yes"
    )

    # Act / Assert
    with pytest.raises(ValidationError):
        act()


def test_Should_price_each_step_from_its_own_params_When_the_budget_is_derived():
    # Arrange
    priced = next(
        (
            spec
            for spec in tool_catalog.tool_specs()
            if spec.budget is not None and spec.name != batch.TOOL
        ),
        None,
    )
    steps = [_box("A")]
    if priced is not None and priced.name in batch.step_tools():
        steps.append({"tool": priced.name, "params": {}})

    # Act
    budget = _spec(batch.TOOL).run_budget_s({"steps": steps})

    # Assert
    expected = sum(_spec(step["tool"]).run_budget_s(step["params"]) for step in steps)
    assert budget == expected


def test_Should_not_raise_When_a_batch_preview_carries_malformed_steps():
    # Arrange
    malformed = [None, 7, "abc", {"k": 1}, [{"tool": ["x"]}], [5]]

    for steps in malformed:
        # Act
        closes = batch.batch_closes_set(steps, False)

        # Assert
        assert closes in (True, False)


def test_Should_advertise_and_enforce_the_step_limit_When_a_batch_has_too_many_steps():
    # Arrange
    schema = _spec(batch.TOOL).input_schema["properties"]["steps"]
    steps = [_box(f"B{index}") for index in range(batch.MAX_STEPS + 1)]
    act = lambda: batch.validate_steps(steps, OP_TABLE, SCHEMAS)  # noqa: E731

    # Act / Assert
    assert schema["maxItems"] == batch.MAX_STEPS == 50
    with pytest.raises(ValidationError, match="at most 50"):
        act()
    assert batch.validate_steps(steps[:50], OP_TABLE, SCHEMAS) is None


def test_Should_follow_the_batch_budget_When_a_batch_is_previewed():
    # Arrange
    steps = [_box(f"B{index}") for index in range(5)]
    operation = {"tool": "document_batch", "args": {"steps": steps}}
    single = {"tool": "feature_part_primitive", "args": _box("A")["params"]}

    # Act
    batch_budget = _spec("preview_dry_run").run_budget_s({"doc": "d", "operation": operation})
    single_budget = _spec("preview_dry_run").run_budget_s({"doc": "d", "operation": single})

    # Assert
    assert batch_budget == 60.0 + 5 * 120.0
    assert single_budget == 180.0


@pytest.mark.parametrize(
    "operation",
    [None, 7, {"tool": "document_batch"}, {"tool": "document_batch", "args": {"steps": 3}}],
)
def test_Should_not_raise_When_a_preview_operation_is_malformed(operation):
    # Arrange
    params = {"doc": "d", "operation": operation}

    # Act
    budget = _spec("preview_dry_run").run_budget_s(params)

    # Assert
    expected = 60.0 + 120.0 if isinstance(operation, dict) and operation else 180.0
    assert budget == expected


def test_Should_run_every_step_tool_through_the_step_seam_When_it_is_a_typed_tool():
    # Arrange
    import ast
    import inspect

    from freecad_buddy.usecases import features, sketches

    seams = {"_feature_mutation", "_sketch_mutation"}
    # Tools that read the document under the registry lock before their bracket; the batch gives
    # them `HeldRegistry` and an infc test runs each one in a batch.
    reads_before_bracket = {
        "feature_set_parameters",
        "feature_parameters_define",
        "feature_set_expression",
    }

    for tool in sorted(batch.step_tools()):
        module = sketches if tool.startswith("sketch_") else features

        # Act
        source = inspect.getsource(getattr(module, tool))
        names = {
            node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call)
        }
        helper_names = {name for name in names if name.startswith("_") and name.endswith("_tool")}

        # Assert
        assert "run_mutation" not in names, f"{tool} opens its own bracket"
        goes_through_seam = bool(seams & names) or bool(helper_names)
        assert goes_through_seam, f"{tool} does not reach the step seam"
        assert ("with_document" in names) == (tool in reads_before_bracket), (
            f"{tool} reads the document under the registry lock: add it to the batch lock test"
        )
