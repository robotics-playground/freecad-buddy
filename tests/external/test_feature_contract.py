"""External (pytest) tests for the feature wire contract, catalog registration, and ring purity.

Everything here is stdlib-only and FreeCAD-free: the contract types, the generated schema, the
tool specs' hand-authored input schemas, and the guarantee that no ``feature_*`` name entered the
read-only assistant profile.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import jsonschema
import pytest

from freecad_buddy import contracts
from freecad_buddy.contracts import feature as feature_contract
from freecad_buddy.hosts.tool_catalog import READ_ONLY_PROFILE, tool_specs

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = (
    REPO_ROOT / "src" / "freecad_buddy" / "contracts" / "jsonschema" / "feature-state.schema.json"
)
FEATURES_SOURCE = REPO_ROOT / "src" / "freecad_buddy" / "usecases" / "features.py"

FEATURE_TOOLS = {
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
    "feature_datum",
    "feature_set_parameters",
    "feature_parameters_define",
    "feature_set_expression",
    "feature_body_create",
    "feature_part_primitive",
    "feature_part_boolean",
}


def _specs_by_name():
    return {spec.name: spec for spec in tool_specs()}


def _schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _full_state() -> dict:
    return {
        "schema": "fcb.feature-state/1",
        "feature": "TopPad",
        "readable": True,
        "body": "Body",
        "is_tip": True,
        "shape_summary": {
            "volume": 640.0,
            "area": 496.0,
            "bbox": [8.0, 16.0, 5.0],
            "solid_count": 1,
            "face_count": 6,
            "edge_count": 12,
            "vertex_count": 8,
            "is_valid": True,
        },
    }


# --------------------------------------------------------------------------- #
# contract types
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "name",
    ["FeatureState", "ShapeSummary", "PatternKind", "DatumKind", "ExtrudeType"],
)
def test_every_feature_type_is_exported_from_the_contracts_package(name):
    assert name in contracts.__all__
    assert getattr(contracts, name) is getattr(feature_contract, name)


def test_pattern_kind_matches_the_catalog_vocabulary():
    catalog = set(_specs_by_name()["feature_pattern"].input_schema["properties"]["kind"]["enum"])
    assert set(feature_contract.PatternKind.__args__) == catalog


def test_datum_kind_matches_the_catalog_vocabulary():
    catalog = set(_specs_by_name()["feature_datum"].input_schema["properties"]["kind"]["enum"])
    assert set(feature_contract.DatumKind.__args__) == catalog


def test_the_contracts_ring_imports_nothing_outside_the_standard_library():
    tree = ast.parse(
        (REPO_ROOT / "src" / "freecad_buddy" / "contracts" / "feature.py").read_text(
            encoding="utf-8"
        )
    )
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= {"__future__", "typing"}


# --------------------------------------------------------------------------- #
# generated schema
# --------------------------------------------------------------------------- #


def test_feature_state_schema_is_generated_and_identified():
    schema = _schema()
    assert schema["$id"] == "fcb.feature-state/1"
    assert schema["title"] == "FeatureState"


def test_feature_state_schema_requires_only_the_identity_of_the_block():
    # The grading fields are absent on the unreadable path, so a feature a rollback removed can
    # still report a block that validates.
    assert set(_schema()["required"]) == {"schema", "feature", "readable"}


def test_a_full_feature_state_validates_and_a_bare_object_does_not():
    validator = jsonschema.Draft202012Validator(_schema())
    good = _full_state()
    assert validator.is_valid(good)
    assert not validator.is_valid({})
    assert not validator.is_valid({**good, "schema": "fcb.feature-state/2"})
    assert not validator.is_valid({**good, "is_tip": "yes"})


def test_an_unreadable_feature_state_validates_against_its_own_schema():
    validator = jsonschema.Draft202012Validator(_schema())
    unreadable = {"schema": "fcb.feature-state/1", "feature": "Gone", "readable": False}
    assert validator.is_valid(unreadable)
    assert not validator.is_valid({"schema": "fcb.feature-state/1", "feature": "Gone"})


def test_a_shape_summary_missing_a_measurement_is_rejected():
    validator = jsonschema.Draft202012Validator(_schema())
    state = _full_state()
    for field in list(state["shape_summary"]):
        partial = dict(state)
        partial["shape_summary"] = {
            k: v for k, v in state["shape_summary"].items() if k != field
        }
        assert not validator.is_valid(partial), field


def test_the_shape_summary_required_set_is_the_whole_measurement_vocabulary():
    summary = _schema()["$defs"]["ShapeSummary"]
    assert set(summary["required"]) == set(summary["properties"])


def test_an_ungradeable_feature_reports_unreadable_rather_than_a_null_summary(monkeypatch):
    # `readable: True` promises the summary is present. A verify envelope the feature path could
    # not grade must yield `readable: False`, not a block whose `shape_summary` a consumer
    # dereferences into a KeyError.
    from freecad_buddy.usecases import features

    monkeypatch.setattr(
        features.verify,
        "read_shape",
        lambda document, object=None, checks=None: {  # noqa: A002 - the read_shape parameter name
            "schema": "fcb.result-envelope/1",
            "status": "SPEC_FAILED",
            "structured_content": {},
        },
    )

    state = features._feature_state(object(), "Gone")

    assert state["readable"] is False
    assert "shape_summary" not in state
    assert jsonschema.Draft202012Validator(_schema()).is_valid(state)


def test_the_capability_banner_carries_the_partdesign_probe():
    schema = json.loads(
        (
            REPO_ROOT
            / "src"
            / "freecad_buddy"
            / "contracts"
            / "jsonschema"
            / "capability-banner.schema.json"
        ).read_text(encoding="utf-8")
    )
    assert "partdesign_available" in schema["required"]
    assert schema["properties"]["partdesign_available"] == {"type": "boolean"}


# --------------------------------------------------------------------------- #
# catalog registration
# --------------------------------------------------------------------------- #


def test_every_feature_tool_is_registered_as_mutating():
    specs = _specs_by_name()
    assert FEATURE_TOOLS <= set(specs)
    for name in FEATURE_TOOLS:
        assert specs[name].mutating is True, name
        assert specs[name].audit_event == "mutation", name


def test_the_catalog_registers_exactly_the_expected_feature_tools():
    registered = {spec.name for spec in tool_specs() if spec.name.startswith("feature_")}
    assert registered == FEATURE_TOOLS


def test_every_feature_tool_requires_a_doc_handle_and_rejects_unknown_keys():
    specs = _specs_by_name()
    for name in FEATURE_TOOLS:
        schema = specs[name].input_schema
        assert schema["additionalProperties"] is False, name
        assert "doc" in schema["required"], name
        assert schema["properties"]["doc"]["type"] == "string", name


def test_every_feature_tool_accepts_an_optional_unenforced_confirm():
    specs = _specs_by_name()
    for name in FEATURE_TOOLS:
        schema = specs[name].input_schema
        assert "confirm" in schema["properties"], name
        assert "confirm" not in schema["required"], name


def test_every_creating_feature_tool_requires_an_intent_bearing_name():
    specs = _specs_by_name()
    for name in FEATURE_TOOLS - {
        "feature_set_parameters",
        "feature_parameters_define",
        "feature_set_expression",
    }:
        schema = specs[name].input_schema
        assert "name" in schema["required"], name


def test_every_feature_tool_has_a_non_empty_description():
    specs = _specs_by_name()
    for name in FEATURE_TOOLS:
        assert specs[name].description.strip(), name


def test_no_feature_tool_entered_the_read_only_profile():
    # The Phase-1 assistant profile's G1.6 guarantee is zero mutation tools.
    assert not (FEATURE_TOOLS & READ_ONLY_PROFILE)
    assert not any(name.startswith("feature_") for name in READ_ONLY_PROFILE)


def test_feature_body_create_takes_a_name_and_an_optional_base_feature():
    """The Body creator needs no body argument — it is what produces one."""
    schema = _specs_by_name()["feature_body_create"].input_schema

    assert set(schema["properties"]) == {
        "doc",
        "name",
        "base_feature",
        "recompute",
        "confirm",
    }
    assert schema["required"] == ["doc", "name"]
    assert schema["properties"]["base_feature"]["type"] == "string"
    assert "body" not in schema["properties"]


def test_the_dress_up_tools_take_a_selector_list_for_their_edges():
    specs = _specs_by_name()
    for name in ("feature_fillet", "feature_chamfer"):
        edges = specs[name].input_schema["properties"]["edges"]
        assert edges["type"] == "array"
        assert edges["minItems"] == 1
        assert edges["items"]["required"] == ["kind", "object"]
        assert "edges" in specs[name].input_schema["required"], name


def test_the_pattern_tool_documents_the_polar_step_so_an_agent_does_not_off_by_one_it():
    description = _specs_by_name()["feature_pattern"].description
    assert "angle/occurrences" in description
    assert "occurrences-1" in description


# --------------------------------------------------------------------------- #
# ring purity and version discipline
# --------------------------------------------------------------------------- #


def test_the_use_case_ring_authors_no_transaction_of_its_own():
    # Every mutation runs through run_mutation; a feature tool that opened its own transaction
    # would sit outside the rollback proof.
    source = FEATURES_SOURCE.read_text(encoding="utf-8")
    for banned in ("openTransaction", "commitTransaction", "abortTransaction"):
        assert banned not in source, banned


def test_the_use_case_ring_never_targets_the_active_document():
    assert "ActiveDocument" not in FEATURES_SOURCE.read_text(encoding="utf-8")


def test_symmetric_extrusion_goes_through_the_shim_rather_than_a_direct_write():
    # The shim owns the symmetric write, so the property it uses never leaks into the use-case
    # ring.
    source = FEATURES_SOURCE.read_text(encoding="utf-8")
    assert "shim.extrude_symmetric" in source
    assert "Midplane" not in source


def test_no_extrude_type_enum_is_indexed_numerically():
    # One enum position is a deprecation tombstone, so an index could select it. The retired
    # name may appear only as the value a refusal compares against, never as the tombstone.
    source = FEATURES_SOURCE.read_text(encoding="utf-8")
    assert "?TwoLengths" not in source
    assert "setEnums" not in source


def test_every_enumerated_assignment_is_checked_against_the_live_enumeration():
    source = FEATURES_SOURCE.read_text(encoding="utf-8")
    assert "shim.enum_values" in source
    for prop in ("Type", "DepthType", "ThreadType", "HoleCutType", "ChamferType", "Mode"):
        assert f'"{prop}"' in source, prop


def test_the_shim_exposes_the_partdesign_probe_and_its_accessors():
    from freecad_buddy.usecases import shim

    for name in ("partdesign_available", "extrude_symmetric", "enum_values"):
        assert callable(getattr(shim, name)), name


def test_the_partdesign_probe_is_warmed_with_the_other_capability_probes():
    source = (REPO_ROOT / "src" / "freecad_buddy" / "usecases" / "shim.py").read_text(
        encoding="utf-8"
    )
    warm = source.split("def warm_capability_probes")[1].split("def ")[0]
    assert "partdesign_available()" in warm


def test_a_field_freecad_fills_in_is_not_required_on_the_wire():
    """Measured on FreeCAD 1.1.1: each recomputes to a valid solid at its own default.

    Fillet Radius is 1.0 mm, Chamfer Size is 1.0 mm, and Occurrences is 2 for a linear pattern
    and 3 for a polar one. Requiring them would refuse a call the application accepts.
    """
    specs = _specs_by_name()
    for tool, field in (
        ("feature_fillet", "radius"),
        ("feature_chamfer", "size"),
        ("feature_pattern", "occurrences"),
    ):
        schema = specs[tool].input_schema
        assert field not in schema["required"], f"{tool}.{field} is required"
        # additionalProperties is False, so dropping the property as well as the requirement
        # would make the field unsendable rather than optional.
        assert field in schema["properties"], f"{tool}.{field} is no longer sendable"


def test_a_field_freecad_needs_stays_required_on_the_wire():
    """Without these the feature recomputes Invalid with no shape, so the wire demands them."""
    specs = _specs_by_name()
    for tool, field in (
        ("feature_revolve", "axis"),
        ("feature_loft", "sections"),
        ("feature_sweep", "spine"),
        ("feature_mirror", "mirror_plane"),
        ("feature_pad", "profile"),
        ("feature_pocket", "profile"),
        ("feature_fillet", "edges"),
        ("feature_chamfer", "edges"),
    ):
        assert field in specs[tool].input_schema["required"], f"{tool}.{field} is not required"


def test_feature_pattern_states_the_selector_its_kind_requires():
    """Both layers demand it, so the boundary must declare it.

    Measured on FreeCAD 1.1.1: LinearPattern.Direction and PolarPattern.Axis both default to
    None and the feature then recomputes Invalid with no shape, and `_resolve_direction` raises
    on None. Which one is needed depends on `kind`, which a flat `required` list cannot say.
    """
    schema = _specs_by_name()["feature_pattern"].input_schema
    branches = {
        rule["if"]["properties"]["kind"]["const"]: rule["then"]["required"]
        for rule in schema["allOf"]
    }

    assert branches["linear"] == ["direction"]
    assert branches["polar"] == ["axis"]
    # The unconditional list must not demand either, or one kind is refused outright.
    assert "direction" not in schema["required"]
    assert "axis" not in schema["required"]


def test_feature_patterns_conditional_schema_accepts_and_refuses_the_right_calls():
    """Validated with a real JSON Schema implementation, not by reading the keywords."""
    import jsonschema

    schema = _specs_by_name()["feature_pattern"].input_schema
    validator = jsonschema.Draft202012Validator(schema)
    base = {"doc": "fcb-doc:x", "body": "Body", "name": "Row"}
    # A selector carries its own `kind`, distinct from the pattern's.
    selector = {"kind": "mapped_name", "object": "Pad", "mapped_name": "Edge1"}

    assert validator.is_valid({**base, "kind": "linear", "direction": selector})
    assert validator.is_valid({**base, "kind": "polar", "axis": selector})
    assert not validator.is_valid({**base, "kind": "linear"}), "a linear pattern needs direction"
    assert not validator.is_valid({**base, "kind": "polar"}), "a polar pattern needs axis"


def test_Should_accept_a_sketch_name_or_a_selector_When_the_sweep_spine_is_validated():
    # Arrange
    schema = _specs_by_name()["feature_sweep"].input_schema
    target = jsonschema.Draft202012Validator(schema)
    base = {"doc": "fcb-doc:x", "body": "Body", "profile": "Ring", "name": "Rail"}
    selector = {"kind": "mapped_name", "object": "Path", "mapped_name": "Edge1"}

    # Act
    by_name = target.is_valid({**base, "spine": "Path"})
    by_selector = target.is_valid({**base, "spine": selector})
    by_whole_object = target.is_valid({**base, "spine": {"kind": "mapped_name", "object": "Path"}})
    by_number = target.is_valid({**base, "spine": 3})
    missing = target.is_valid(base)

    # Assert
    assert by_name and by_selector and by_whole_object
    assert not by_number
    assert not missing


def test_Should_offer_only_standard_and_frenet_When_the_sweep_mode_is_validated():
    # Arrange
    schema = _specs_by_name()["feature_sweep"].input_schema
    target = jsonschema.Draft202012Validator(schema)
    base = {"doc": "fcb-doc:x", "body": "Body", "profile": "Ring", "spine": "Path", "name": "Rail"}

    # Act
    accepted = [target.is_valid({**base, "mode": mode}) for mode in ("standard", "frenet")]
    refused = [target.is_valid({**base, "mode": mode}) for mode in ("fixed", "Standard", "")]

    # Assert
    assert accepted == [True, True]
    assert refused == [False, False, False]


def test_Should_require_the_fields_of_each_kind_When_the_part_primitive_schema_is_read():
    # Arrange
    schema = _specs_by_name()["feature_part_primitive"].input_schema

    # Act
    branches = {
        rule["if"]["properties"]["kind"]["const"]: rule["then"]["required"]
        for rule in schema["allOf"]
    }

    # Assert
    assert branches == {
        "box": ["length", "width", "height"],
        "cylinder": ["radius", "height"],
        "cone": ["radius1", "radius2", "height"],
        "sphere": ["radius"],
        "torus": ["radius1", "radius2"],
    }
    assert schema["required"] == ["doc", "kind", "name"]
    assert schema["additionalProperties"] is False


def test_Should_refuse_a_box_without_a_height_When_the_part_primitive_schema_validates():
    # Arrange
    schema = _specs_by_name()["feature_part_primitive"].input_schema
    box = {
        "doc": "d",
        "kind": "box",
        "name": "Block",
        "length": {"value": 1, "unit": "mm"},
        "width": {"value": 1, "unit": "mm"},
        "height": {"value": 1, "unit": "mm"},
        "placement": {"base": {"x": {"value": 1, "unit": "mm"}}},
    }
    without_height = {key: value for key, value in box.items() if key != "height"}

    # Act
    def act():
        jsonschema.validate(without_height, schema)

    # Assert
    jsonschema.validate(box, schema)
    with pytest.raises(jsonschema.ValidationError):
        act()


def test_Should_bound_the_tools_to_one_through_twenty_When_the_part_boolean_schema_validates():
    # Arrange
    schema = _specs_by_name()["feature_part_boolean"].input_schema
    call = {"doc": "d", "operation": "cut", "base": "A", "tools": ["B"], "name": "R"}
    too_few = {**call, "tools": []}
    too_many = {**call, "tools": [f"T{index}" for index in range(21)]}
    unknown_operation = {**call, "operation": "slice"}

    # Act
    def act(candidate):
        jsonschema.validate(candidate, schema)

    # Assert
    act(call)
    for candidate in (too_few, too_many, unknown_operation):
        with pytest.raises(jsonschema.ValidationError):
            act(candidate)
    assert schema["properties"]["refine"]["default"] is True


def test_Should_not_call_the_partdesign_gate_When_the_part_tools_are_read():
    # Arrange
    tree = ast.parse(FEATURES_SOURCE.read_text(encoding="utf-8"))
    names = {"feature_part_primitive", "feature_part_boolean"}

    # Act
    functions = [
        node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    called = {
        node.name: {
            child.func.id
            for child in ast.walk(node)
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Name)
        }
        for node in functions
    }

    # Assert
    assert set(called) == names
    for name, calls in called.items():
        assert "_require_partdesign" not in calls, name


def test_Should_reach_the_wire_as_a_code_When_a_part_tool_refuses_a_request():
    # Arrange
    from freecad_buddy.adapters.rpc_dispatch import _refusal_code
    from freecad_buddy.usecases import features

    refusal = features.PartToolRefusal("part_boolean.too_complex", "too many faces")

    # Act
    code = _refusal_code(refusal)

    # Assert
    assert code == "part_boolean.too_complex"
