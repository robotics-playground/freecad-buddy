"""In-FreeCAD tests for ``feature_parameters_define`` (stdlib unittest).

Run via ``FreeCADCmd tests/run_tests.py``. Expected values are the ones the caller wrote, read
back from the live VarSet, and analytic prism volumes; never read from the tool under test.
"""

import os
import shutil
import tempfile
from unittest import mock

import FreeCAD as App

from freecad_buddy.adapters.rpc_dispatch import MethodRegistry, RpcMethod
from freecad_buddy.hosts.tool_catalog import preview_op_table
from freecad_buddy.usecases import confirm, features, preview, shim, transaction
from freecad_buddy.usecases import fingerprint as fingerprint_module
from infc.rollback_plant import abort_restores_nothing
from infc.test_feature_tools import _FeatureFixture, _snapshot_leftovers, deg, mm
from infc.undo_mode_stand_in import UndoModeDocument

UNIT_SYMBOL_CODE = "parameters.unit_symbol_name"


def length(name, value, **extra):
    return {"name": name, "type": "length", "value": mm(value), **extra}


class _ParametersFixture(_FeatureFixture):
    def define(self, parameters, varset="Params", **extra):
        return features.feature_parameters_define(
            self.registry, doc=self.handle, varset=varset, parameters=parameters, **extra
        )

    def dispatch(self, parameters, varset="Params"):
        """Call the tool through the dispatcher, as a client does, and return its envelope."""
        methods = MethodRegistry()
        methods.register(
            RpcMethod(
                name="feature_parameters_define",
                handler=lambda **p: features.feature_parameters_define(self.registry, **p),
                mutating=True,
            )
        )
        return methods.dispatch(
            "feature_parameters_define",
            {"doc": self.handle, "varset": varset, "parameters": parameters},
        )

    def varset(self, name="Params"):
        return self.document().getObject(name)

    def snapshots_minted_by(self, call):
        """Return ``(result, number of snapshot paths the mutation bracket asked for)``."""
        real = transaction.temp_snapshot_path
        minted = []

        def counting(doc):
            minted.append(doc)
            return real(doc)

        transaction.temp_snapshot_path = counting
        try:
            result = call()
        finally:
            transaction.temp_snapshot_path = real
        return result, len(minted)


class DefineTest(_ParametersFixture):
    def test_Should_create_the_varset_and_every_typed_property_When_the_varset_is_missing(self):
        # Arrange
        parameters = [
            length("width", 12.5, group="Size", description="overall width"),
            {"name": "tilt", "type": "angle", "value": deg(30.0)},
            {"name": "ratio", "type": "float", "value": 0.25},
            {"name": "count", "type": "integer", "value": 4},
            {"name": "hollow", "type": "bool", "value": True},
            {"name": "note", "type": "string", "value": "rev A"},
        ]

        # Act
        envelope = self.define(parameters)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        content = envelope["structured_content"]
        self.assertEqual(content["varset"], "Params")
        self.assertEqual(content["added"], [p["name"] for p in parameters])
        self.assertEqual(content["updated"], [])
        varset = self.varset()
        self.assertEqual(varset.TypeId, "App::VarSet")
        self.assertEqual(varset.Label, "Params")
        self.assertEqual(varset.getTypeIdOfProperty("width"), "App::PropertyLength")
        self.assertEqual(varset.width.getValueAs("mm"), 12.5)
        self.assertEqual(varset.getGroupOfProperty("width"), "Size")
        self.assertEqual(varset.getDocumentationOfProperty("width"), "overall width")
        self.assertEqual(varset.getTypeIdOfProperty("tilt"), "App::PropertyAngle")
        self.assertEqual(varset.tilt.getValueAs("deg"), 30.0)
        self.assertEqual(varset.getGroupOfProperty("tilt"), "Parameters")
        self.assertEqual(varset.ratio, 0.25)
        self.assertEqual(varset.count, 4)
        self.assertIs(varset.hollow, True)
        self.assertEqual(varset.note, "rev A")

    def test_Should_update_the_value_and_keep_the_group_When_the_parameter_exists(self):
        # Arrange
        self.define([length("width", 12.0, group="Size")])

        # Act
        envelope = self.define([length("width", 20.0)])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        content = envelope["structured_content"]
        self.assertEqual((content["added"], content["updated"]), ([], ["width"]))
        self.assertEqual(self.varset().width.getValueAs("mm"), 20.0)
        self.assertEqual(self.varset().getGroupOfProperty("width"), "Size")

    def test_Should_report_added_and_updated_in_request_order_When_the_request_mixes_both(self):
        # Arrange
        self.define([length("width", 12.0)])

        # Act
        envelope = self.define([length("depth", 3.0), length("width", 14.0), length("a_b", 1.0)])

        # Assert
        content = envelope["structured_content"]
        self.assertEqual(content["added"], ["depth", "a_b"])
        self.assertEqual(content["updated"], ["width"])

    def test_Should_accept_names_that_only_start_with_a_unit_symbol_When_defining(self):
        # Arrange
        names = ["W2", "min2", "mm_value", "Pa1", "A1", "None1"]

        # Act
        envelope = self.define([{"name": n, "type": "float", "value": 1.0} for n in names])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["added"], names)

    def test_Should_let_an_expression_read_the_parameter_When_it_is_a_new_name(self):
        # Arrange
        self.define([length("width", 12.0)])
        box = self.document().addObject("Part::Box", "Box")

        # Act
        box.setExpression("Length", "Params.width")
        self.document().recompute()

        # Assert
        self.assertEqual(box.Length.getValueAs("mm"), 12.0)

    def test_Should_refuse_with_the_unit_symbol_code_When_a_name_is_a_lexer_unit_or_constant(self):
        # Arrange
        symbols = ["W", "T", "A", "V", "N", "C", "K", "J", "H", "F", "S", "m", "g", "s"]
        symbols += ["mm", "deg", "in", "e", "pi", "True", "cm", "rad"]

        for symbol in symbols:
            with self.subTest(symbol=symbol):
                # Act
                envelope, minted = self.snapshots_minted_by(
                    lambda: self.dispatch([{"name": symbol, "type": "float", "value": 1.0}])
                )

                # Assert
                self.assertEqual(envelope["status"], "INVALID_INPUT")
                self.assertEqual(envelope["detail"]["code"], UNIT_SYMBOL_CODE)
                self.assertIn(symbol, envelope["detail"]["message"])
                self.assertEqual(minted, 0)
                self.assertIsNone(self.varset())

    def test_Should_fail_to_parse_an_expression_When_a_listed_name_is_added_as_a_property(self):
        # Arrange
        # The list is checked against the real parser here, so a stale entry fails on a runner
        # that has no copy of the lexer source.
        document = self.document()
        holder = document.addObject("App::VarSet", "Holder")
        box = document.addObject("Part::Box", "Box")

        for name in sorted(features._EXPRESSION_RESERVED_NAMES):
            with self.subTest(name=name):
                holder.addProperty("App::PropertyFloat", name, "Parameters")

                # Act
                def act():
                    box.setExpression("Length", f"Holder.{name}")

                # Assert
                with self.assertRaises(Exception):
                    act()
                box.setExpression("Length", None)

    def test_Should_refuse_with_the_reserved_code_When_a_varset_or_expression_uses_the_name(
        self,
    ):
        # Arrange
        self.define([length("width", 1.0)])
        names = ["Label", "Label2", "Visibility", "ExpressionEngine"]
        names += ["_pla", "_self", "_shape", "__matrix", "TypeId", "Name", "getTypeIdOfProperty"]

        for name in names:
            with self.subTest(name=name):
                # Act
                envelope = self.dispatch([{"name": name, "type": "string", "value": "x"}])

                # Assert
                self.assertEqual(envelope["detail"]["code"], "parameters.reserved_name")
        self.assertEqual(self.varset().Label, "Params")

    def test_Should_refuse_with_the_type_conflict_code_When_an_existing_property_has_another_type(
        self,
    ):
        # Arrange
        self.define([{"name": "n", "type": "float", "value": 2.5}])

        # Act
        envelope, minted = self.snapshots_minted_by(
            lambda: self.dispatch(
                [length("fresh", 1.0), {"name": "n", "type": "integer", "value": 3}]
            )
        )

        # Assert
        self.assertEqual(envelope["status"], "INVALID_INPUT")
        self.assertEqual(envelope["detail"]["code"], "parameters.type_conflict")
        self.assertEqual(minted, 0)
        self.assertEqual(self.varset().n, 2.5)
        self.assertNotIn("fresh", self.varset().PropertiesList)

    def test_Should_refuse_with_the_not_a_varset_code_When_the_name_holds_another_object(self):
        # Arrange
        self.document().addObject("Part::Box", "Box")

        # Act
        envelope = self.dispatch([length("width", 1.0)], varset="Box")

        # Assert
        self.assertEqual(envelope["detail"]["code"], "parameters.not_a_varset")
        self.assertNotIn("width", self.document().getObject("Box").PropertiesList)

    def test_Should_refuse_with_the_duplicate_code_When_a_name_appears_twice(self):
        # Act
        envelope = self.dispatch([length("width", 1.0), length("width", 2.0)])

        # Assert
        self.assertEqual(envelope["detail"]["code"], "parameters.duplicate_name")
        self.assertIsNone(self.varset())

    def test_Should_refuse_with_the_bound_code_When_an_update_targets_a_bound_property(self):
        # Arrange
        self.define([length("width", 10.0), length("depth", 4.0)])
        self.varset().setExpression("width", "Params.depth * 2")
        self.document().recompute()

        # Act
        envelope, minted = self.snapshots_minted_by(lambda: self.dispatch([length("width", 99.0)]))

        # Assert
        self.assertEqual(envelope["detail"]["code"], "parameters.bound_by_expression")
        self.assertEqual(minted, 0)
        self.assertEqual(self.varset().width.getValueAs("mm"), 8.0)

    def test_Should_refuse_naming_the_property_When_an_update_targets_a_read_only_property(self):
        # Arrange
        self.define([length("width", 10.0)])
        self.varset().setPropertyStatus("width", "ReadOnly")

        # Act
        envelope = self.dispatch([length("width", 11.0)])

        # Assert
        self.assertEqual(envelope["status"], "INVALID_INPUT")
        self.assertIn("Params.width is read-only", envelope["detail"]["message"])

    def test_Should_refuse_naming_the_parameter_When_a_field_is_malformed(self):
        # Arrange
        cases = {
            "integer above the C long": {"name": "n", "type": "integer", "value": 2**31},
            "bool as integer": {"name": "n", "type": "integer", "value": True},
            "float as integer": {"name": "n", "type": "integer", "value": 2.0},
            "nan": {"name": "x", "type": "float", "value": float("nan")},
            "integer beyond double range": {"name": "x", "type": "float", "value": 10**400},
            "negative length": {"name": "x", "type": "length", "value": mm(-5.0)},
            "angle above 360": {"name": "x", "type": "angle", "value": deg(400.0)},
            "angle below -360": {"name": "x", "type": "angle", "value": deg(-360.5)},
            "length in cm": {"name": "x", "type": "length", "value": {"value": 1, "unit": "cm"}},
            "bare length": {"name": "x", "type": "length", "value": 1.0},
            "angle in mm": {"name": "x", "type": "angle", "value": mm(1.0)},
            "string as bool": {"name": "x", "type": "bool", "value": "true"},
            "number as string": {"name": "x", "type": "string", "value": 3},
            "leading digit": {"name": "1x", "type": "float", "value": 1.0},
            "trailing newline": {"name": "W\n", "type": "float", "value": 1.0},
            "unknown type": {"name": "x", "type": "vector", "value": 1.0},
            "empty group": {"name": "x", "type": "float", "value": 1.0, "group": ""},
        }

        for label, parameter in cases.items():
            with self.subTest(label):
                # Act
                envelope, minted = self.snapshots_minted_by(lambda: self.dispatch([parameter]))

                # Assert
                self.assertEqual(envelope["status"], "INVALID_INPUT")
                self.assertIn("parameters[0]", envelope["detail"]["message"])
                self.assertEqual(minted, 0)
                self.assertIsNone(self.varset())

    def test_Should_accept_the_limits_When_a_length_is_zero_and_an_angle_is_plus_or_minus_360(self):
        # Arrange
        parameters = [
            length("zero", 0.0),
            {"name": "full", "type": "angle", "value": deg(360.0)},
            {"name": "back", "type": "angle", "value": deg(-360.0)},
        ]

        # Act
        envelope = self.define(parameters)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(self.varset().full.getValueAs("deg"), 360.0)
        self.assertEqual(self.varset().back.getValueAs("deg"), -360.0)

    def test_Should_refuse_When_the_list_is_empty_too_long_or_not_a_list(self):
        for parameters in ([], [length(f"p{i}", 1.0) for i in range(101)], "width"):
            with self.subTest(type(parameters).__name__, size=len(parameters)):
                # Act
                envelope = self.dispatch(parameters)

                # Assert
                self.assertEqual(envelope["status"], "INVALID_INPUT")
                self.assertIsNone(self.varset())

    def test_Should_refuse_When_the_build_has_no_varset(self):
        # Arrange
        parameters = [length("width", 1.0)]

        # Act
        with mock.patch.object(shim, "varset_available", return_value=False):
            envelope = self.dispatch(parameters)

        # Assert
        self.assertEqual(envelope["status"], "INVALID_INPUT")
        self.assertIn("App::VarSet", envelope["detail"]["message"])

    def test_Should_refuse_When_the_builtin_property_probe_read_nothing(self):
        # Arrange
        parameters = [length("width", 1.0)]

        # Act
        with mock.patch.object(shim, "varset_builtin_properties", return_value=frozenset()):
            envelope = self.dispatch(parameters)

        # Assert
        self.assertEqual(envelope["status"], "INVALID_INPUT")
        self.assertIsNone(self.varset())


class RollbackTest(_ParametersFixture):
    def _failing_after_first_write(self):
        real = features._write_parameter
        writes = []

        def write_then_fail(target, spec):
            writes.append(spec["name"])
            result = real(target, spec)
            if len(writes) == 2:
                raise RuntimeError("planted failure after a write")
            return result

        return mock.patch.object(features, "_write_parameter", write_then_fail)

    def test_Should_remove_the_new_varset_and_prove_it_When_a_write_fails_after_the_first(self):
        # Arrange
        parameters = [length("width", 1.0), length("depth", 2.0)]

        # Act
        with self._failing_after_first_write():
            envelope = self.define(parameters)

        # Assert
        self.assertNotEqual(envelope["status"], "OK")
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["rollback_proven"], "rolled_back_verified")
        self.assertNotIn("added", envelope["structured_content"])
        self.assertIsNone(self.varset())
        self.assertEqual(_snapshot_leftovers(), [])

    def test_Should_restore_the_old_values_When_an_update_fails_after_the_first_write(self):
        # Arrange
        self.define([length("width", 10.0), length("depth", 4.0)])

        # Act
        with self._failing_after_first_write():
            envelope = self.define([length("width", 99.0), length("depth", 98.0)])

        # Assert
        self.assertNotEqual(envelope["status"], "OK")
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])
        self.assertEqual(self.varset().width.getValueAs("mm"), 10.0)
        self.assertEqual(self.varset().depth.getValueAs("mm"), 4.0)

    def test_Should_restore_from_the_snapshot_When_the_abort_leaves_the_varset_changed(self):
        # Arrange
        # The abort restores nothing. The shape fingerprint holds no shape here, so it still
        # compares equal; only the property read-back sees the leftover write.
        self.define([length("width", 10.0)])
        original = self.document()

        # Act
        with abort_restores_nothing(self.registry, self.handle):
            with self._failing_after_first_write():
                envelope = self.define([length("width", 99.0), length("depth", 98.0)])

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        restored = self.document()
        self.assertIsNot(restored, original)
        self.assertEqual(restored.getObject("Params").width.getValueAs("mm"), 10.0)
        self.assertNotIn("depth", restored.getObject("Params").PropertiesList)

    def test_Should_not_prove_the_rollback_When_the_snapshot_restore_leaves_the_varset_changed(
        self,
    ):
        # Arrange
        self.define([length("width", 10.0)])

        def restore_nothing(document, _snapshot_path):
            return document

        # Act
        with abort_restores_nothing(self.registry, self.handle):
            with mock.patch.object(transaction, "_restore_from_snapshot", restore_nothing):
                with self._failing_after_first_write():
                    envelope = self.define([length("width", 99.0), length("depth", 98.0)])

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED")
        self.assertFalse(envelope["structured_content"]["mutation"]["rolled_back"])


class UndoAndPreviewTest(_ParametersFixture):
    def test_Should_remove_the_varset_When_the_creating_call_is_undone(self):
        # Arrange
        self.define([length("width", 12.0)])

        # Act
        undone = self.registry.document_undo(doc=self.handle)

        # Assert
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertIsNone(self.varset())

    def test_Should_restore_the_old_value_When_an_update_is_undone(self):
        # Arrange
        self.define([length("width", 12.0)])
        self.define([length("width", 20.0)])

        # Act
        self.registry.document_undo(doc=self.handle)

        # Assert
        self.assertEqual(self.varset().width.getValueAs("mm"), 12.0)

    def test_Should_be_reachable_through_the_preview_op_table_When_previewing(self):
        # Arrange
        table = preview_op_table()
        operation = {
            "tool": "feature_parameters_define",
            "args": {"varset": "Params", "parameters": [length("width", 3.0)]},
        }

        # Act
        envelope = preview.preview_dry_run(
            self.registry, table, None, doc=self.handle, operation=operation, render="off"
        )

        # Assert
        self.assertIn("feature_parameters_define", table)
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(self.varset())


class DrivenGeometryTest(_ParametersFixture):
    def test_Should_report_the_pad_as_changed_When_a_bound_parameter_changes_its_length(self):
        # Arrange
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)
        pad = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Block",
            length=mm(5.0),
        )
        self.assertEqual(pad["status"], "OK", pad.get("detail"))
        self.define([length("height", 5.0)])
        self.document().getObject("Block").setExpression("Length", "Params.height")
        self.document().recompute()

        # Act
        envelope = self.define([length("height", 9.0)])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        changed = [entry["name"] for entry in envelope["structured_content"]["mutation"]["changed"]]
        self.assertIn("Block", changed)
        self.assertAlmostEqual(self.document().getObject("Block").Shape.Volume, 8.0 * 16.0 * 9.0)

    def test_Should_restore_the_pad_When_a_bound_parameter_makes_it_fail(self):
        # Arrange
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)
        features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Block",
            length=mm(5.0),
        )
        self.define([length("height", 5.0)])
        self.document().getObject("Block").setExpression("Length", "Params.height")
        self.document().recompute()

        # Act
        envelope = self.define([length("height", 0.0)])

        # Assert
        self.assertNotEqual(envelope["status"], "OK")
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])
        self.assertEqual(self.varset().height.getValueAs("mm"), 5.0)
        self.assertAlmostEqual(self.document().getObject("Block").Shape.Volume, 8.0 * 16.0 * 5.0)
        self.assertEqual(App.listDocuments()[self.document().Name], self.document())


class Blob:
    """A picklable object a PropertyPythonObject can hold; its repr carries an address."""

    def __init__(self):
        self.value = 1


class UndoRecordTest(_ParametersFixture):
    def _user_box(self):
        document = self.document()
        document.openTransaction("user box")
        document.addObject("Part::Box", "UserBox")
        document.commitTransaction()

    def _note(self):
        return {"name": "note", "type": "string", "value": "rev A"}

    def test_Should_open_no_transaction_and_report_zero_undo_steps_When_every_value_is_current(
        self,
    ):
        # Arrange
        self.define([self._note()])
        self._user_box()
        undo_before = self.document().UndoCount

        # Act
        envelope, minted = self.snapshots_minted_by(lambda: self.define([self._note()]))

        # Assert
        content = envelope["structured_content"]
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(content["unchanged"], ["note"])
        self.assertEqual((content["added"], content["updated"]), ([], []))
        self.assertEqual(content["undo_steps"], 0)
        self.assertNotIn("mutation", content)
        self.assertEqual(minted, 0)
        self.assertEqual(self.document().UndoCount, undo_before)

    def test_Should_revert_the_earlier_step_When_undo_follows_a_call_that_changed_nothing(self):
        # Arrange
        self.define([self._note()])
        self._user_box()
        noop = self.define([self._note()])

        # Act
        undone = self.registry.document_undo(doc=self.handle)

        # Assert
        # undo_steps 0 is the signal: the undo reverts the step before the call, the user's box.
        self.assertEqual(noop["structured_content"]["undo_steps"], 0)
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertIsNone(self.document().getObject("UserBox"))

    def test_Should_record_one_step_and_list_the_unchanged_When_the_call_changes_only_some(self):
        # Arrange
        self.define([self._note()])
        self._user_box()

        # Act
        envelope = self.define([self._note(), length("w", 3.0)])
        undone = self.registry.document_undo(doc=self.handle)

        # Assert
        content = envelope["structured_content"]
        self.assertEqual((content["unchanged"], content["added"]), (["note"], ["w"]))
        self.assertEqual(content["undo_steps"], 1)
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertIsNotNone(self.document().getObject("UserBox"))
        self.assertNotIn("w", self.varset().PropertiesList)

    def test_Should_report_the_step_it_recorded_When_a_value_changes(self):
        # Arrange
        self.define([length("w", 3.0)])

        # Act
        envelope = self.define([length("w", 4.0)])

        # Assert
        content = envelope["structured_content"]
        self.assertEqual(content["updated"], ["w"])
        self.assertEqual((content["unchanged"], content["undo_steps"]), ([], 1))


class MetadataTest(_ParametersFixture):
    def test_Should_remove_only_the_new_property_When_a_call_added_one_to_an_existing_varset(
        self,
    ):
        # Arrange
        self.define([length("w", 3.0, group="Size", description="width")])

        # Act
        self.define([length("d", 4.0, group="Depth", description="depth")])
        undone = self.registry.document_undo(doc=self.handle)

        # Assert
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertNotIn("d", self.varset().PropertiesList)
        self.assertEqual(self.varset().getGroupOfProperty("w"), "Size")
        self.assertEqual(self.varset().getDocumentationOfProperty("w"), "width")

    def test_Should_remove_the_varset_with_its_metadata_When_the_creating_call_is_undone(self):
        # Arrange
        self.define([length("w", 3.0, group="Size", description="width")])

        # Act
        undone = self.registry.document_undo(doc=self.handle)

        # Assert
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertIsNone(self.varset())

    def test_Should_refuse_with_the_metadata_code_When_a_group_or_description_would_change(self):
        # Arrange
        self.define([length("w", 3.0, group="Size", description="width")])
        cases = {"group": {"group": "Other"}, "description": {"description": "other"}}

        for label, extra in cases.items():
            with self.subTest(label):
                # Act
                envelope, minted = self.snapshots_minted_by(
                    lambda: self.dispatch([length("w", 4.0, **extra)])
                )

                # Assert
                self.assertEqual(envelope["detail"]["code"], "parameters.metadata_immutable")
                self.assertEqual(minted, 0)
                self.assertEqual(self.varset().w.getValueAs("mm"), 3.0)

    def test_Should_accept_the_same_metadata_When_it_repeats_the_current_values(self):
        # Arrange
        self.define([length("w", 3.0, group="Size", description="width")])

        # Act
        envelope = self.define([length("w", 4.0, group="Size", description="width")])

        # Assert
        self.assertEqual(envelope["structured_content"]["updated"], ["w"])
        self.assertEqual(self.varset().getGroupOfProperty("w"), "Size")


class StringAndNameTest(_ParametersFixture):
    def test_Should_refuse_with_the_string_code_When_a_text_holds_an_unstorable_character(self):
        # Arrange
        characters = ["\x00", "\x01", "\x08", "\x0b", "\x1f", "\x7f", "\x80", "\x84", "\x9f"]
        characters += ["\ufdd0", "\ufffe", "\uffff", "\U0001fffe", "\U0010ffff", "\ud800"]

        for character in characters:
            for field in ("value", "group", "description"):
                with self.subTest(character=repr(character), field=field):
                    parameter = {"name": "note", "type": "string", "value": "ok"}
                    parameter[field] = "rev A" + character + "tail"

                    # Act
                    envelope = self.dispatch([parameter])

                    # Assert
                    self.assertEqual(envelope["detail"]["code"], "parameters.invalid_string")
                    self.assertIsNone(self.varset())

    def test_Should_keep_a_text_unchanged_When_it_is_saved_and_reopened(self):
        # Arrange
        text = 'a\tb\nc\ré Ø 12 µm 漢 \U0001f600 "q" <&>'
        self.define([{"name": "note", "type": "string", "value": text}])
        directory = tempfile.mkdtemp(prefix="fcb_str_")
        self.addCleanup(shutil.rmtree, directory, True)
        path = os.path.join(directory, "round.FCStd")
        self.document().saveCopy(path)

        # Act
        reopened = App.openDocument(path)

        # Assert
        self.assertEqual(reopened.getObject("Params").note, text)

    def test_Should_refuse_with_the_unit_symbol_code_When_the_varset_is_named_like_a_unit(self):
        for name in ("W", "mm", "e", "pi", "deg"):
            with self.subTest(name=name):
                # Act
                envelope = self.dispatch([length("width", 1.0)], varset=name)

                # Assert
                self.assertEqual(envelope["detail"]["code"], "parameters.unit_symbol_name")
                self.assertIn(name, envelope["detail"]["message"])
                self.assertIsNone(self.document().getObject(name))

    def test_Should_create_a_varset_whose_name_only_starts_with_a_unit_symbol_When_defining(self):
        # Act
        envelope = self.define([length("width", 1.0)], varset="W2")

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def test_Should_refuse_with_the_reserved_code_When_a_name_is_read_from_every_object(self):
        for name in ("Shape", "ElementMapVersion"):
            with self.subTest(name=name):
                # Act
                envelope = self.dispatch([{"name": name, "type": "string", "value": "x"}])

                # Assert
                self.assertEqual(envelope["detail"]["code"], "parameters.reserved_name")
        self.assertIsNone(self.varset())


class StateProbeScopeTest(_ParametersFixture):
    def test_Should_prove_a_snapshot_restore_When_the_varset_holds_a_python_object(self):
        # Arrange
        self.define([length("width", 10.0)])
        varset = self.varset()
        varset.addProperty("App::PropertyPythonObject", "blob", "Parameters")
        varset.blob = Blob()
        real = features._write_parameter
        writes = []

        def write_then_fail(target, spec):
            writes.append(spec["name"])
            result = real(target, spec)
            if len(writes) == 2:
                raise RuntimeError("planted failure after a write")
            return result

        # Act
        with abort_restores_nothing(self.registry, self.handle):
            with mock.patch.object(features, "_write_parameter", write_then_fail):
                envelope = self.dispatch([length("width", 99.0), length("depth", 98.0)])

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertEqual(self.varset().width.getValueAs("mm"), 10.0)

    def _unproven_message(self, probe):
        record = fingerprint_module.fingerprint(self.document())
        path = transaction.temp_snapshot_path(self.document())
        self.document().saveCopy(path)

        def act():
            with mock.patch.object(transaction, "massprops_equal", return_value=False):
                with mock.patch.object(transaction, "fingerprints_equal", return_value=False):
                    transaction._prove_rollback(self.document(), record, path, False, probe, None)

        with self.assertRaises(transaction.RollbackNotProven) as caught:
            act()
        return str(caught.exception)

    def test_Should_name_the_property_state_When_the_tool_has_a_state_probe(self):
        # Act
        message = self._unproven_message(lambda document: None)

        # Assert
        self.assertIn("pre-mutation property state", message)

    def test_Should_not_name_a_property_state_When_the_tool_has_no_state_probe(self):
        # Act
        message = self._unproven_message(None)

        # Assert
        self.assertNotIn("property state", message)


class NoChangeTest(_ParametersFixture):
    def _every_type(self):
        return [
            length("a_length", 3.5),
            {"name": "an_angle", "type": "angle", "value": deg(37.5)},
            {"name": "a_float", "type": "float", "value": 0.1},
            {"name": "an_integer", "type": "integer", "value": 7},
            {"name": "a_bool", "type": "bool", "value": True},
            {"name": "a_string", "type": "string", "value": "rev A"},
        ]

    def test_Should_report_every_type_unchanged_and_open_no_transaction_When_values_repeat(self):
        # Arrange
        parameters = self._every_type()
        self.define(parameters)
        undo_before = self.document().UndoCount

        for parameter in parameters:
            with self.subTest(type=parameter["type"]):
                # Act
                envelope, minted = self.snapshots_minted_by(lambda: self.define([parameter]))

                # Assert
                content = envelope["structured_content"]
                self.assertEqual(content["unchanged"], [parameter["name"]])
                self.assertEqual((content["updated"], content["undo_steps"]), ([], 0))
                self.assertEqual(minted, 0)
                self.assertEqual(self.document().UndoCount, undo_before)

    def test_Should_need_no_confirm_When_a_call_changes_nothing_under_the_strict_posture(self):
        # Arrange
        self.define([length("w", 3.0)])
        confirm.set_auto_approve(False)

        # Act
        envelope = self.dispatch([length("w", 3.0)])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["undo_steps"], 0)

    def test_Should_issue_no_apply_token_When_a_no_change_call_is_previewed(self):
        # Arrange
        self.define([length("w", 3.0)])
        operation = {
            "tool": "feature_parameters_define",
            "args": {"varset": "Params", "parameters": [length("w", 3.0)]},
        }

        # Act
        envelope = preview.preview_dry_run(
            self.registry,
            preview_op_table(),
            None,
            doc=self.handle,
            operation=operation,
            render="off",
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(envelope["structured_content"]["preview_id"])

    def test_Should_report_zero_undo_steps_When_the_document_stays_at_undo_mode_zero(self):
        # Arrange
        self.registry.rebind(self.handle, UndoModeDocument(self.document(), 0))

        # Act
        with mock.patch.object(shim, "enable_undo", return_value=False):
            envelope = self.define([length("w", 3.0)])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["undo_steps"], 0)

    def test_Should_refuse_When_an_existing_varset_is_named_like_a_unit(self):
        # Arrange
        self.document().addObject("App::VarSet", "mm")

        # Act
        envelope = self.dispatch([length("width", 1.0)], varset="mm")

        # Assert
        self.assertEqual(envelope["detail"]["code"], "parameters.unit_symbol_name")
        self.assertNotIn("width", self.document().getObject("mm").PropertiesList)


class MultiByteOffsetRollbackTest(_ParametersFixture):
    """A snapshot restore of a string FreeCAD 26.3 cannot reopen unchanged is never reported proven.

    A multi-byte character that straddles a byte offset near 44.5 KB of the saved XML reads back as
    "?" (container probe, 2026-12-09: ``"a" * p + U+3CD8 * 40000`` for ``p`` of 1, 2, 4 and 5),
    so the snapshot a rollback reopens can differ from the document it was taken from.
    """

    LONG_TEXT_CHARACTER = "\u3cd8"

    def _long_text(self, prefix):
        return "a" * prefix + self.LONG_TEXT_CHARACTER * 40000

    def _reopens_unchanged(self, text):
        directory = tempfile.mkdtemp(prefix="fcb_offset_")
        self.addCleanup(shutil.rmtree, directory, True)
        path = os.path.join(directory, "probe.FCStd")
        self.document().saveCopy(path)
        reopened = App.openDocument(path)
        try:
            return reopened.getObject("Params").text == text
        finally:
            App.closeDocument(reopened.Name)

    def test_Should_never_report_a_changed_string_as_restored_When_the_snapshot_reopens_it_changed(
        self,
    ):
        # Arrange
        reproduced = []
        outcomes = []
        for prefix in range(6):
            text = self._long_text(prefix)
            handle = self.registry.document_create(f"offset{prefix}")["structured_content"]["doc"]
            features.feature_parameters_define(
                self.registry,
                doc=handle,
                varset="Params",
                parameters=[{"name": "text", "type": "string", "value": text}],
            )
            self.handle = handle
            reproduced.append(not self._reopens_unchanged(text))
            real = features._write_parameter
            writes = []

            def write_then_fail(target, spec, real=real, writes=writes):
                writes.append(spec["name"])
                result = real(target, spec)
                if len(writes) == 2:
                    raise RuntimeError("planted failure after a write")
                return result

            # Act
            with abort_restores_nothing(self.registry, handle):
                with mock.patch.object(features, "_write_parameter", write_then_fail):
                    envelope = features.feature_parameters_define(
                        self.registry,
                        doc=handle,
                        varset="Params",
                        parameters=[length("width", 99.0), length("depth", 98.0)],
                    )
            block = envelope["structured_content"]["mutation"]
            kept = self.registry.with_document(
                handle, lambda _h, document: document.getObject("Params").text
            )
            outcomes.append((block["rolled_back"], kept == text))
            if not block["rolled_back"]:
                self.assertEqual(envelope["status"], "SPEC_FAILED")
                self.assertIn("could not be proven", block["post_verify"]["explanation"])

        # Assert
        self.assertTrue(any(reproduced), "the fixture must reproduce the corruption at some offset")
        self.assertTrue(
            any(not rolled_back for rolled_back, _ in outcomes),
            f"no offset made the proof refuse: {outcomes}",
        )
        for rolled_back, unchanged in outcomes:
            self.assertTrue(unchanged or not rolled_back, f"silent change: {outcomes}")


class StringRangeTest(_ParametersFixture):
    def _round_trip(self, parameters):
        self.define(parameters)
        directory = tempfile.mkdtemp(prefix="fcb_range_")
        self.addCleanup(shutil.rmtree, directory, True)
        path = os.path.join(directory, "range.FCStd")
        self.document().saveCopy(path)
        return App.openDocument(path).getObject("Params")

    def test_Should_keep_every_accepted_code_point_When_the_document_is_saved_and_reopened(self):
        # Arrange
        # The code points go in blocks of 8192 characters, each in a document of its own. On
        # FreeCAD 26.3 a multi-byte character that straddles a byte offset near 44.5 KB of the
        # saved XML (and again near 93.6 KB) comes back as "?" (container probe, 2026-12-09:
        # "a" + 40000 x U+3CD8 keeps its text only when the character start is aligned to the
        # boundary), so one document holding all of them cannot keep them. A block stays under it.
        accepted = [chr(code) for code in range(1, 0x110000) if not features._unstorable(chr(code))]
        block = 8192
        blocks = [accepted[start : start + block] for start in range(0, len(accepted), block)]

        directory = tempfile.mkdtemp(prefix="fcb_range_")
        self.addCleanup(shutil.rmtree, directory, True)

        # Act
        kept = []
        for index, characters in enumerate(blocks):
            text = "".join(characters)
            handle = self.registry.document_create(f"range{index}")["structured_content"]["doc"]
            features.feature_parameters_define(
                self.registry,
                doc=handle,
                varset="Params",
                parameters=[{"name": "everything", "type": "string", "value": text}],
            )
            path = os.path.join(directory, f"range{index}.FCStd")
            self.registry.with_document(handle, lambda _h, document: document.saveCopy(path))
            reopened = App.openDocument(path)
            kept.append(reopened.getObject("Params").everything == text)
            App.closeDocument(reopened.Name)

        # Assert
        self.assertEqual(kept, [True] * len(blocks))

    def test_Should_read_a_refused_character_back_changed_When_it_is_stored_anyway(self):
        # Arrange
        # This pins the measurement behind the refusal: if FreeCAD starts keeping one of these,
        # the character no longer needs to be refused.
        samples = ["\x01", "\x7f", "\x80", "﷐", "￾", "\U0001ffff"]
        document = self.document()
        holder = document.addObject("App::VarSet", "Holder")
        for index, character in enumerate(samples):
            holder.addProperty("App::PropertyString", f"s{index}", "Parameters")
            setattr(holder, f"s{index}", "a" + character + "b")
        directory = tempfile.mkdtemp(prefix="fcb_changed_")
        self.addCleanup(shutil.rmtree, directory, True)
        path = os.path.join(directory, "changed.FCStd")

        # Act
        document.saveCopy(path)
        reopened = App.openDocument(path).getObject("Holder")

        # Assert
        for index, character in enumerate(samples):
            with self.subTest(character=repr(character)):
                self.assertNotEqual(getattr(reopened, f"s{index}"), "a" + character + "b")

    def test_Should_keep_group_and_description_When_they_hold_text_that_needs_escaping(self):
        # Arrange
        group = 'Size & "shape" <1>'
        description = "width Ø µm 漢 \U0001f600\n2nd line"

        # Act
        reopened = self._round_trip([length("w", 3.0, group=group, description=description)])

        # Assert
        self.assertEqual(reopened.getGroupOfProperty("w"), group)
        self.assertEqual(reopened.getDocumentationOfProperty("w"), description)

    def test_Should_name_the_code_point_and_index_When_a_string_is_refused(self):
        # Arrange
        parameter = {"name": "note", "type": "string", "value": "ab\x00cd"}

        # Act
        envelope = self.dispatch([parameter])

        # Assert
        self.assertEqual(envelope["detail"]["code"], "parameters.invalid_string")
        self.assertIn("U+0000 at index 2", envelope["detail"]["message"])
