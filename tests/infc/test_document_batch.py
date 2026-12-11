"""In-FreeCAD tests for ``document_batch``: typed steps run as one AD-5 mutation (AD-36).

Run via ``FreeCADCmd tests/run_tests.py``. Covers one undo step for a batch, the whole-batch
rollback of a failing step with the step named, the refusals before the batch starts, the
recompute before a geometry-reading step, batch ``recompute: false``, the registry lock a step
must not take twice, and ``preview_dry_run`` of a batch.
"""

import threading
import unittest

from freecad_buddy.hosts import tool_catalog
from freecad_buddy.usecases import (
    batch,
    confirm,
    fingerprint,
    preview,
    transaction,
    unverified,
)
from freecad_buddy.usecases.documents import ValidationError
from infc.test_feature_tools import _FeatureFixture, mm, sub
from infc.test_sketch_tools import RECTANGLE_CONSTRAINTS, RECTANGLE_GEOMETRY

# Generous: a step that takes the registry lock a second time never returns.
_DEADLOCK_SECONDS = 120.0


def _box(name, at=None):
    params = {
        "kind": "box",
        "name": name,
        "length": mm(10),
        "width": mm(10),
        "height": mm(10),
    }
    if at is not None:
        params["placement"] = {"base": {"x": mm(at[0]), "y": mm(at[1]), "z": mm(at[2])}}
    return {"tool": "feature_part_primitive", "params": params}


def _chain(pad_length=10.0):
    """Body, a sketch on it, a rectangle in the sketch and a pad of that sketch."""
    return [
        {"tool": "feature_body_create", "params": {"name": "Body"}},
        {
            "tool": "sketch_create",
            "params": {"name": "Profile", "plane": "XY", "body": "Body"},
        },
        {
            "tool": "sketch_add_geometry",
            "params": {
                "sketch": "Profile",
                "geometry": RECTANGLE_GEOMETRY,
                "constraints": RECTANGLE_CONSTRAINTS,
            },
        },
        {
            "tool": "feature_pad",
            "params": {
                "body": "Body",
                "profile": "Profile",
                "name": "Pad",
                "length": mm(pad_length),
            },
        },
    ]


class _BatchFixture(_FeatureFixture):
    def run_batch(self, steps, **extra):
        return batch.document_batch(
            self.registry,
            tool_catalog.step_op_table(),
            tool_catalog._step_schemas(),
            doc=self.handle,
            steps=steps,
            **extra,
        )

    def undo_names(self):
        return list(self.document().UndoNames)

    def digest(self):
        return fingerprint.fingerprint(self.document(), fresh=True)["digest"]

    def members(self):
        return self.registry.with_document(self.handle, lambda h, _d: self.registry.unverified(h))

    def object_names(self):
        return sorted(obj.Name for obj in self.document().Objects)

    def assert_refused_before_start(self, envelope, code, step):
        detail = envelope["detail"]
        self.assertEqual(envelope["status"], "INVALID_INPUT", detail)
        self.assertEqual(detail["code"], code)
        self.assertEqual(detail["data"], {"started": False, "step": step})


class PassingBatchTest(_BatchFixture):
    def test_should_apply_four_steps_as_one_undo_step_when_the_batch_passes(self):
        # Arrange
        steps = _chain()
        undo_before = self.undo_names()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        content = envelope["structured_content"]
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(len(self.undo_names()) - len(undo_before), 1)
        self.assertTrue(self.undo_names()[0].startswith("buddy: document_batch"))
        self.assertEqual([entry["tool"] for entry in content["steps"]], [s["tool"] for s in steps])
        self.assertIsNone(content["failed_step"])
        self.assertAlmostEqual(self.document().getObject("Pad").Shape.Volume, 1280.0, places=3)

    def test_should_report_one_post_verify_and_the_final_states_when_the_batch_recomputes(self):
        # Arrange
        steps = _chain()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        content = envelope["structured_content"]
        block = content["mutation"]
        self.assertTrue(block["post_verify"]["passed"])
        self.assertNotIn("deferred", block["post_verify"])
        self.assertEqual(set(content["states"]), {"Body", "Profile", "Pad"})
        self.assertTrue(content["states"]["Pad"]["readable"])
        self.assertTrue(content["states"]["Profile"]["readable"])
        self.assertEqual(content["doc"], self.handle)

    def test_should_read_the_state_of_each_step_object_when_the_batch_recomputes(self):
        # Arrange
        steps = _chain()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        results = envelope["structured_content"]["steps"]
        self.assertTrue(results[0]["result"]["feature_state"]["readable"])
        self.assertTrue(results[1]["result"]["sketch_state"]["readable"])
        self.assertTrue(results[3]["result"]["feature_state"]["readable"])
        self.assertEqual(
            results[3]["result"]["feature_state"], envelope["structured_content"]["states"]["Pad"]
        )

    def test_should_keep_the_state_unreadable_when_the_batch_does_not_recompute(self):
        # Arrange
        steps = [{"tool": "feature_body_create", "params": {"name": "Body"}}]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        result = envelope["structured_content"]["steps"][0]["result"]
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertNotIn("states", envelope["structured_content"])
        self.assertFalse(result["feature_state"]["readable"])

    def test_should_return_each_step_result_without_a_mutation_block_when_the_batch_passes(self):
        # Arrange
        steps = _chain()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        results = envelope["structured_content"]["steps"]
        self.assertTrue(all("mutation" not in entry["result"] for entry in results))
        self.assertEqual(results[2]["result"]["geo_ids"], [0, 1, 2, 3])


class FailingBatchTest(_BatchFixture):
    def test_should_roll_back_the_whole_batch_and_name_the_step_when_a_middle_step_fails(self):
        # Arrange
        steps = _chain()
        steps[2]["params"]["geometry"] = [{"kind": "not_a_geometry"}]
        digest_before = self.digest()
        names_before = self.object_names()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertNotEqual(envelope["status"], "OK")
        self.assertEqual(envelope["structured_content"]["failed_step"], 2)
        self.assertIn("step 2 (sketch_add_geometry)", envelope["text"])
        self.assertNotIn("one of steps", envelope["text"])
        self.assertNotIn("undo_steps", envelope["structured_content"])
        self.assertTrue(block["rolled_back"])
        self.assertTrue(block["rollback_proven"])
        self.assertEqual(self.digest(), digest_before)
        self.assertEqual(self.object_names(), names_before)
        self.assertEqual(envelope["structured_content"]["steps"], [])
        self.assertEqual(block["touched"], ["Body", "Profile"])

    def test_should_name_the_step_when_a_precheck_of_a_later_step_refuses(self):
        # Arrange
        steps = _chain()
        steps[3]["params"]["profile"] = "NoSuchSketch"
        digest_before = self.digest()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "INVALID_INPUT", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["failed_step"], 3)
        self.assertEqual(self.digest(), digest_before)
        self.assertIsNone(self.document().getObject("Body"))

    def test_should_name_the_step_exactly_when_its_own_post_verify_fails(self):
        # Arrange
        steps = _chain(pad_length=10.0)
        # Dropping the constraints leaves the sketch loose: the post-verify of step 2 refuses it,
        # as it refuses the same edit made as a single call.
        steps[2]["params"]["constraints"] = []
        digest_before = self.digest()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertNotEqual(envelope["status"], "OK")
        self.assertEqual(envelope["structured_content"]["failed_step"], 2)
        self.assertNotIn("suspect_steps", envelope["detail"].get("data") or {})
        self.assertNotIn("one of steps", envelope["text"])
        self.assertEqual(self.digest(), digest_before)

    def test_should_roll_back_a_property_change_no_shape_carries_when_a_later_step_fails(self):
        # Arrange
        steps = [
            {
                "tool": "feature_parameters_define",
                "params": {
                    "varset": "Params",
                    "parameters": [{"name": "width", "type": "length", "value": mm(5)}],
                },
            },
            {"tool": "feature_pad", "params": {"body": "Missing", "profile": "X", "name": "P"}},
        ]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["structured_content"]["failed_step"], 1)
        self.assertTrue(envelope["structured_content"]["mutation"]["rollback_proven"])
        self.assertIsNone(self.document().getObject("Params"))


class RecomputeBlameTest(_BatchFixture):
    def break_box(self, name):
        """A step that leaves ``name`` failing its next recompute: a box of length 0."""
        return {
            "tool": "feature_set_parameters",
            "params": {"feature": name, "parameters": {"Length": mm(0)}},
        }

    def fuse(self):
        return {
            "tool": "feature_part_boolean",
            "params": {"operation": "fuse", "base": "A", "tools": ["B"], "name": "Fused"},
        }

    def test_should_blame_the_step_that_broke_an_object_when_the_next_step_reads_geometry(self):
        # Arrange
        steps = [_box("A"), _box("B"), self.break_box("A"), self.fuse()]
        digest_before = self.digest()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["failed_step"], 2)
        self.assertNotIn("suspect_steps", envelope["detail"].get("data") or {})
        self.assertNotIn("one of steps", envelope["text"])
        self.assertEqual(self.digest(), digest_before)
        self.assertIsNone(self.document().getObject("Fused"))

    def test_should_blame_the_step_that_broke_an_object_when_no_later_step_reads_geometry(self):
        # Arrange
        from freecad_buddy.usecases import sketches

        created = sketches.sketch_create(self.registry, doc=self.handle, name="Loose", plane="XY")
        self.assertEqual(created["status"], "OK", created.get("detail"))
        line = {"kind": "line_segment", "start": [0, 0], "end": [5, 0]}
        steps = [
            {"tool": "sketch_add_geometry", "params": {"sketch": "Loose", "geometry": [line]}},
            {
                "tool": "sketch_add_geometry",
                "params": {
                    "sketch": "Loose",
                    "geometry": [{**line, "start": [0, 5], "end": [5, 5]}],
                },
            },
        ]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertNotEqual(envelope["status"], "OK")
        self.assertEqual(envelope["structured_content"]["failed_step"], 0)
        self.assertNotIn("suspect_steps", envelope["detail"].get("data") or {})

    def test_should_blame_the_breaking_step_when_later_steps_would_have_passed(self):
        # Arrange
        steps = [
            _box("A"),
            _box("B"),
            self.fuse(),
            self.break_box("A"),
            {
                "tool": "feature_part_boolean",
                "params": {"operation": "cut", "base": "Fused", "tools": ["B"], "name": "Cut"},
            },
        ]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["structured_content"]["failed_step"], 3)
        self.assertNotIn("suspect_steps", envelope["detail"].get("data") or {})

    def test_should_blame_the_last_step_of_the_range_when_a_deferred_close_fails(self):
        # Arrange
        steps = [_box("A"), _box("B"), self.break_box("A"), self.fuse()]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["failed_step"], 2)
        self.assertEqual(envelope["detail"]["data"]["suspect_steps"], [2, 2])

    def test_should_name_the_range_since_the_previous_close_when_a_deferred_close_fails(self):
        # Arrange
        from freecad_buddy.usecases import sketches

        created = sketches.sketch_create(self.registry, doc=self.handle, name="Loose", plane="XY")
        self.assertEqual(created["status"], "OK", created.get("detail"))
        line = {"kind": "line_segment", "start": [0, 0], "end": [5, 0]}
        loose = {"tool": "sketch_add_geometry", "params": {"sketch": "Loose", "geometry": [line]}}
        steps = [loose, _box("A"), _box("B"), self.fuse()]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["structured_content"]["failed_step"], 2)
        self.assertEqual(envelope["detail"]["data"]["suspect_steps"], [0, 2])

    def test_should_blame_the_last_step_when_its_own_recompute_fails(self):
        # Arrange
        steps = [_box("A"), _box("B"), self.break_box("A")]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["failed_step"], 2)
        self.assertNotIn("suspect_steps", envelope["detail"].get("data") or {})

    def test_should_fail_a_deferred_batch_at_its_close_when_an_object_was_already_broken(self):
        # Arrange
        # A single call fails on any invalid object at its recompute; the close of a deferred
        # batch does the same.
        self.run_batch([_box("Old")])
        self.document().getObject("Old").Length = 0
        self.document().recompute()
        steps = [_box("A"), _box("B"), self.fuse_with("A", "B")]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["failed_step"], 1)
        self.assertIn("Old", envelope["text"])

    def test_should_leave_no_range_when_a_step_after_a_passed_close_fails(self):
        # Arrange
        bad = {"tool": "feature_pad", "params": {"body": "X", "profile": "Y", "name": "Z"}}
        steps = [_box("A"), _box("B"), self.fuse(), bad]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["structured_content"]["failed_step"], 3)
        self.assertNotIn("suspect_steps", envelope["detail"].get("data") or {})

    def test_should_close_a_deferred_batch_without_the_objects_a_later_step_deleted(self):
        # Arrange
        delete = {"tool": "document_object_delete", "params": {"objects": ["A"]}}
        relabel = {
            "tool": "feature_set_parameters",
            "params": {"feature": "B", "parameters": {"Label": "Second"}},
        }

        # Act
        envelope = self.run_batch([_box("A"), _box("B"), delete, relabel], recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(self.document().getObject("A"))

    def fuse_with(self, base, tool):
        return {
            "tool": "feature_part_boolean",
            "params": {"operation": "fuse", "base": base, "tools": [tool], "name": "F2"},
        }


class StepValueTest(_BatchFixture):
    def bind(self):
        define = {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "width", "type": "length", "value": mm(7)}],
            },
        }
        bind = {
            "tool": "feature_set_expression",
            "params": {
                "expressions": [{"object": "Boxed", "path": "Length", "expression": "Params.width"}]
            },
        }
        return [_box("Boxed"), define, bind]

    def test_should_read_a_bound_value_after_the_final_recompute_when_the_batch_recomputes(self):
        # Arrange
        steps = self.bind()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        bound = envelope["structured_content"]["steps"][2]["result"]["bound"][0]
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(bound["value"], {"value": 7.0, "unit": "mm"})

    def test_should_mark_a_bound_value_not_measured_when_the_batch_does_not_recompute(self):
        # Arrange
        steps = self.bind()

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        bound = envelope["structured_content"]["steps"][2]["result"]["bound"][0]
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(bound["value"], "not_measured")

    def test_should_report_one_undo_step_for_the_batch_and_none_for_each_step(self):
        # Arrange
        steps = self.bind()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        content = envelope["structured_content"]
        self.assertEqual(content["undo_steps"], 1)
        self.assertEqual(
            [entry["result"].get("undo_steps") for entry in content["steps"]], [None, 0, 0]
        )


class RefusalTest(_BatchFixture):
    def assert_nothing_started(self, call):
        digest_before = self.digest()
        undo_before = self.undo_names()
        envelope = call()
        self.assertEqual(self.digest(), digest_before)
        self.assertEqual(self.undo_names(), undo_before)
        return envelope

    def test_should_refuse_before_start_when_a_name_repeats_within_the_batch(self):
        # Arrange
        steps = [_box("Same"), _box("Other"), _box("Same")]

        # Act
        envelope = self.assert_nothing_started(lambda: self.run_batch(steps))

        # Assert
        self.assert_refused_before_start(envelope, "batch.name_collision", 2)
        self.assertIsNone(self.document().getObject("Other"))

    def test_should_refuse_before_start_when_a_name_is_already_an_object(self):
        # Arrange
        self.document().addObject("Part::Box", "Taken")
        steps = [_box("Fresh"), _box("Taken")]

        # Act
        envelope = self.assert_nothing_started(lambda: self.run_batch(steps))

        # Assert
        self.assert_refused_before_start(envelope, "batch.name_collision", 1)
        self.assertIsNone(self.document().getObject("Fresh"))

    def test_should_refuse_before_start_when_the_derived_tools_name_is_taken(self):
        # Arrange
        self.document().addObject("Part::Box", "Cutter_tools")
        cut = {
            "tool": "feature_part_boolean",
            "params": {
                "operation": "cut",
                "base": "A",
                "tools": ["B", "C"],
                "name": "Cutter",
            },
        }

        # Act
        envelope = self.assert_nothing_started(lambda: self.run_batch([cut]))

        # Assert
        self.assert_refused_before_start(envelope, "batch.name_collision", 0)

    def test_should_refuse_before_start_when_a_step_tool_is_not_a_step_tool(self):
        for tool in (
            "script_exec",
            "preview_dry_run",
            "document_batch",
            "document_undo",
            "document_recompute",
            "feature_freeze",
            "no_such_tool",
        ):
            with self.subTest(tool=tool):
                # Arrange
                steps = [_box("Ok"), {"tool": tool, "params": {}}]

                # Act
                envelope = self.assert_nothing_started(lambda: self.run_batch(steps))

                # Assert
                self.assert_refused_before_start(envelope, "batch.invalid_step", 1)

    def test_should_refuse_before_start_when_a_step_carries_a_batch_level_field(self):
        for field, value in (("doc", "x"), ("confirm", {"preview_id": "t"}), ("recompute", False)):
            with self.subTest(field=field):
                # Arrange
                step = _box("Boxed")
                step["params"][field] = value

                # Act
                envelope = self.assert_nothing_started(lambda: self.run_batch([step]))

                # Assert
                self.assert_refused_before_start(envelope, "batch.invalid_step", 0)

    def test_should_refuse_before_start_when_a_step_has_an_unknown_or_missing_key(self):
        # Arrange
        unknown = _box("Boxed")
        unknown["params"]["colour"] = "red"
        missing = {"tool": "feature_pad", "params": {"body": "Body"}}

        for step in (unknown, missing):
            with self.subTest(params=sorted(step["params"])):
                # Act
                envelope = self.assert_nothing_started(lambda: self.run_batch([step]))

                # Assert
                self.assert_refused_before_start(envelope, "batch.invalid_step", 0)

    def test_should_refuse_with_validation_error_when_steps_is_empty_or_not_a_list(self):
        for steps in ([], None, "x"):
            with self.subTest(steps=steps):
                # Arrange
                act = lambda: self.run_batch(steps)  # noqa: E731

                # Act / Assert
                with self.assertRaises(ValidationError):
                    act()

    def test_should_declare_a_created_name_rule_for_every_step_tool(self):
        # Arrange
        step_tools = batch.step_tools()

        # Act
        declared = set(batch.CREATED_NAMES)

        # Assert
        self.assertEqual(declared, set(step_tools))
        self.assertEqual(set(tool_catalog.step_op_table()), set(step_tools))


class RecomputeTest(_BatchFixture):
    def two_boxes_and_a_fuse(self):
        return [
            _box("A"),
            _box("B"),
            {
                "tool": "feature_part_boolean",
                "params": {"operation": "fuse", "base": "A", "tools": ["B"], "name": "Fused"},
            },
        ]

    def test_should_recompute_before_a_step_that_reads_geometry_when_earlier_steps_built_it(self):
        # Arrange
        steps = self.two_boxes_and_a_fuse()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertAlmostEqual(self.document().getObject("Fused").Shape.Volume, 1000.0, places=3)

    def count_verifications(self, steps, **extra):
        """Run the batch and count the post-verifies that ran, one per recompute-and-check."""
        runs = []
        real = transaction.post_verify

        def counting(*args, **kwargs):
            runs.append(args[2])
            return real(*args, **kwargs)

        transaction.post_verify = counting
        try:
            envelope = self.run_batch(steps, **extra)
        finally:
            transaction.post_verify = real
        return envelope, runs

    def test_should_verify_every_step_when_the_batch_recomputes(self):
        # Arrange
        steps = [_box("A"), _box("B")]

        # Act
        envelope, runs = self.count_verifications(steps)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(runs, [["A"], ["B"]])

    def test_should_not_recompute_between_steps_that_read_no_geometry_when_recompute_is_false(
        self,
    ):
        # Arrange
        steps = [_box("A"), _box("B")]

        # Act
        envelope, runs = self.count_verifications(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(runs, [])

    def test_should_not_rebuild_the_document_when_a_deferred_batch_has_no_geometry_step(self):
        # Arrange
        # ``Old`` was never recomputed, so it holds ``Touched`` until some recompute rebuilds it.
        self.document().addObject("Part::Box", "Old")
        steps = [_box("A"), _box("B"), _box("C")]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIn("Touched", self.document().getObject("Old").State)

    def test_should_rebuild_the_document_before_a_geometry_step_when_recompute_is_false(self):
        # Arrange
        self.document().addObject("Part::Box", "Old")
        steps = [_box("A"), {"tool": "sketch_create", "params": {"name": "S", "plane": "XY"}}]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertNotIn("Touched", self.document().getObject("Old").State)

    def test_should_report_the_post_verify_of_each_step_when_the_batch_recomputes(self):
        # Arrange
        steps = [_box("A"), _box("B")]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        entries = envelope["structured_content"]["steps"]
        self.assertEqual([entry["post_verify"]["passed"] for entry in entries], [True, True])
        self.assertEqual(
            envelope["structured_content"]["mutation"]["post_verify"], entries[-1]["post_verify"]
        )

    def test_should_join_the_unverified_set_and_skip_the_final_check_when_recompute_is_false(self):
        # Arrange
        steps = [_box("A"), _box("B")]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertTrue(block["post_verify"]["deferred"])
        self.assertEqual(block["unverified"], ["A", "B"])
        self.assertEqual(self.members(), ["A", "B"])
        self.assertIn("Touched", self.document().getObject("B").State)
        self.assertNotIn("states", envelope["structured_content"])

    def test_should_still_recompute_before_a_geometry_step_when_recompute_is_false(self):
        # Arrange
        steps = self.two_boxes_and_a_fuse()

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        # The fuse was created after the last recompute, so only its inputs hold a shape.
        self.assertAlmostEqual(self.document().getObject("A").Shape.Volume, 1000.0, places=3)
        self.assertIn("Touched", self.document().getObject("Fused").State)
        self.assertEqual(self.members(), ["A", "B", "Fused"])

    def test_should_run_one_close_before_a_batch_when_the_set_is_not_empty(self):
        # Arrange
        self.run_batch([_box("A")], recompute=False)

        # Act
        envelope = self.run_batch([_box("B")])

        # Assert
        closes = [n for n in self.undo_names() if n == unverified.CLOSE_TRANSACTION_NAME]
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(closes, [unverified.CLOSE_TRANSACTION_NAME])
        self.assertEqual(self.members(), [])

    def test_should_refuse_before_start_when_the_close_before_the_batch_fails(self):
        # Arrange
        self.run_batch([_box("A")], recompute=False)
        self.document().getObject("A").Length = 0

        # Act
        envelope = self.run_batch([_box("B")])

        # Assert
        self.assertEqual(envelope["detail"]["code"], unverified.CLOSE_FAILED_CODE)
        self.assertIsNone(self.document().getObject("B"))


class RegistryLockTest(_BatchFixture):
    """Steps whose tool reads the document through ``with_document`` before its bracket."""

    def run_with_deadline(self, steps):
        outcome = []
        worker = threading.Thread(target=lambda: outcome.append(self.run_batch(steps)))
        worker.daemon = True
        worker.start()
        worker.join(_DEADLOCK_SECONDS)
        self.assertFalse(worker.is_alive(), "the batch deadlocked on the registry lock")
        return outcome[0]

    def test_should_not_deadlock_when_set_parameters_finds_nothing_to_change(self):
        # Arrange
        steps = [
            _box("Boxed"),
            {
                "tool": "feature_set_parameters",
                "params": {"feature": "Boxed", "parameters": {"Label": "Boxed"}},
            },
        ]

        # Act
        envelope = self.run_with_deadline(steps)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def test_should_not_deadlock_when_define_finds_nothing_to_change(self):
        # Arrange
        define = {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "width", "type": "length", "value": mm(5)}],
            },
        }

        # Act
        envelope = self.run_with_deadline([define, define])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(
            envelope["structured_content"]["steps"][1]["result"]["unchanged"], ["width"]
        )

    def test_should_not_deadlock_when_set_expression_finds_nothing_to_change(self):
        # Arrange
        define = {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "width", "type": "length", "value": mm(5)}],
            },
        }
        bind = {
            "tool": "feature_set_expression",
            "params": {
                "expressions": [{"object": "Boxed", "path": "Length", "expression": "Params.width"}]
            },
        }

        # Act
        envelope = self.run_with_deadline([_box("Boxed"), define, bind, bind])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def test_should_refuse_a_step_that_addresses_another_document(self):
        # Arrange
        held = batch.step_mode.HeldRegistry(batch.step_mode.StepRun("doc-a", object()))

        # Act
        act = lambda: held.with_document("doc-b", lambda handle, document: None)  # noqa: E731

        # Assert
        with self.assertRaises(ValidationError):
            act()


class NoOpStepTest(_BatchFixture):
    def test_should_report_no_post_verify_for_a_step_that_finds_nothing_to_change(self):
        # Arrange
        define = {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "width", "type": "length", "value": mm(5)}],
            },
        }

        # Act
        envelope = self.run_batch([define, define])

        # Assert
        entries = envelope["structured_content"]["steps"]
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIn("post_verify", entries[0])
        self.assertNotIn("post_verify", entries[1])


class TwoWritesToOneObjectTest(_BatchFixture):
    """A step's recompute check must not grade it against what a later step wrote."""

    def padded_body(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)
        pad = batch.step_mode  # keep the import used below explicit
        del pad
        from freecad_buddy.usecases import features

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Pad",
            length=mm(10.0),
        )
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def set_length(self, value):
        return {
            "tool": "feature_set_parameters",
            "params": {"feature": "Pad", "parameters": {"Length": mm(value)}},
        }

    def test_should_pass_when_a_later_step_rewrites_the_value_an_earlier_step_set(self):
        # Arrange
        self.padded_body()

        # Act
        envelope = self.run_batch([self.set_length(15.0), self.set_length(20.0)])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertAlmostEqual(float(self.document().getObject("Pad").Length), 20.0)

    def test_should_pass_when_a_later_step_deletes_the_object_an_earlier_step_edited(self):
        # Arrange
        self.padded_body()
        steps = [
            self.set_length(15.0),
            {"tool": "document_object_delete", "params": {"objects": ["Pad"]}},
        ]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(self.document().getObject("Pad"))
        self.assertNotIn("Pad", envelope["structured_content"]["states"])

    def test_should_name_the_step_when_its_recompute_check_fails(self):
        # Arrange
        from freecad_buddy.usecases import transaction

        self.padded_body()
        document = self.document()
        # A Python-bound property the recompute resets: the step's own check then fails.
        steps = [_box("Other"), self.set_length(15.0)]
        real = batch.step_mode.apply_step

        def failing_check(run, op, precheck, deleted, bindings, check, name, reader, *rest):
            def refuse(_document):
                raise transaction.RecomputeFailure("test.refused", "planted")

            if name == "Pad":
                check = refuse
            return real(run, op, precheck, deleted, bindings, check, name, reader, *rest)

        batch.step_mode.apply_step = failing_check
        try:
            # Act
            envelope = self.run_batch(steps)
        finally:
            batch.step_mode.apply_step = real

        # Assert
        self.assertEqual(envelope["detail"]["code"], "test.refused")
        self.assertEqual(envelope["structured_content"]["failed_step"], 1)
        self.assertIn("step 1 (feature_set_parameters)", envelope["text"])
        self.assertAlmostEqual(float(document.getObject("Pad").Length), 10.0)


class StepCheckTest(TwoWritesToOneObjectTest):
    """A step's check runs right after that step, so a later step on the object cannot hide it."""

    def plant_refusal(self, owner):
        from freecad_buddy.usecases import transaction

        real = batch.step_mode.apply_step

        def planted(run, op, precheck, deleted, bindings, check, name, reader, *rest):
            if name == owner and check is not None:

                def refuse(_document):
                    raise transaction.RecomputeFailure("test.refused", "planted")

                check = refuse
            return real(run, op, precheck, deleted, bindings, check, name, reader, *rest)

        batch.step_mode.apply_step = planted
        return lambda: setattr(batch.step_mode, "apply_step", real)

    def test_should_name_the_step_exactly_when_a_later_step_only_touches_the_object(self):
        # Arrange
        self.padded_body()
        relabel = {
            "tool": "feature_set_parameters",
            "params": {"feature": "Pad", "parameters": {"Label": "Rail"}},
        }
        restore = self.plant_refusal("Pad")
        try:
            # Act
            envelope = self.run_batch([self.set_length(15.0), relabel])
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["detail"]["code"], "test.refused")
        self.assertEqual(envelope["structured_content"]["failed_step"], 0)
        self.assertNotIn("suspect_steps", envelope["detail"].get("data") or {})


class ResultCheckAgainTest(TwoWritesToOneObjectTest):
    """A result check runs again after the last step; a value-pin check does not."""

    def plant_check(self, mark):
        """Step 0's check passes when its step ends and fails at its second run."""
        from freecad_buddy.usecases import step_mode, transaction

        real = batch.step_mode.apply_step
        runs = []

        def check(_document):
            runs.append(True)
            if len(runs) > 1:
                raise transaction.RecomputeFailure("test.degraded", "planted")

        def planted(run, op, precheck, deleted, bindings, original, name, reader, *rest):
            if run.index == 0:
                original = step_mode.result_check(check) if mark else check
            return real(run, op, precheck, deleted, bindings, original, name, reader, *rest)

        batch.step_mode.apply_step = planted
        return lambda: setattr(batch.step_mode, "apply_step", real)

    def test_should_name_the_step_and_the_range_when_the_result_check_fails_at_the_end(self):
        # Arrange
        self.padded_body()
        restore = self.plant_check(mark=True)
        try:
            # Act
            envelope = self.run_batch([self.set_length(15.0), _box("Other")])
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["detail"]["code"], "test.degraded")
        self.assertEqual(envelope["structured_content"]["failed_step"], 0)
        self.assertEqual(envelope["detail"]["data"]["suspect_steps"], [0, 1])
        self.assertAlmostEqual(float(self.document().getObject("Pad").Length), 10.0)

    def test_should_not_run_a_check_again_when_it_is_not_a_result_check(self):
        # Arrange
        self.padded_body()
        restore = self.plant_check(mark=False)
        try:
            # Act
            envelope = self.run_batch([self.set_length(15.0), _box("Other")])
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))


class OldMemberTest(TwoWritesToOneObjectTest):
    """A deferred batch grades the objects that were unverified before it, as a chain does."""

    def plant_shape_check_on_pad(self):
        """``Pad`` fails ``verify_shape`` once the datum of ``Profile`` moved off its start value.

        FreeCAD keeps such an object valid (``isValid()``), so only ``verify_shape`` sees it.
        """
        real = transaction.verify.verify_shape
        document = self.document()

        def planted(registry, doc=None, object=None, **kwargs):  # noqa: A002
            moved = abs(float(document.getObject("Profile").Constraints[8].Value) - 0.0) > 1e-9
            if object == "Pad" and moved:
                return {"status": "SPEC_FAILED", "detail": {"message": "Pad: planted"}}
            return real(registry, doc=doc, object=object, **kwargs)

        transaction.verify.verify_shape = planted
        return lambda: setattr(transaction.verify, "verify_shape", real)

    def mark_pad_unverified(self):
        self.registry.mark_unverified(self.handle, ["Pad"], self.document())

    def datum_then_geometry_step(self):
        return [
            {
                "tool": "sketch_set_datum",
                "params": {"sketch": "Profile", "constraint": 9, "value": mm(5.0)},
            },
            {"tool": "sketch_create", "params": {"name": "Extra", "plane": "XY"}},
        ]

    def test_should_refuse_a_deferred_batch_when_a_step_degrades_an_old_unverified_member(self):
        # Arrange
        self.padded_body()
        self.mark_pad_unverified()
        restore = self.plant_shape_check_on_pad()
        try:
            # Act
            envelope = self.run_batch(self.datum_then_geometry_step(), recompute=False)
        finally:
            restore()

        # Assert
        self.assertNotEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["failed_step"], 0)
        self.assertIsNone(self.document().getObject("Extra"))

    def test_should_free_the_names_of_the_members_when_a_step_deletes_their_body(self):
        # Arrange
        self.padded_body()
        steps = [
            {"tool": "document_object_delete", "params": {"objects": ["Body"]}},
            _box("Pad"),
        ]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(self.document().getObject("Pad").TypeId, "Part::Box")


class SnapshotProofWithBodiesTest(TwoWritesToOneObjectTest):
    """The snapshot restore proves a rollback in a document that holds a PartDesign Body.

    A reopened Body reads ``_ElementMapVersion`` empty, so a proof that compared it never held.
    """

    def bound_box(self):
        from freecad_buddy.usecases import features

        self.padded_body()
        define = features.feature_parameters_define(
            self.registry,
            doc=self.handle,
            varset="Params",
            parameters=[{"name": "L", "type": "length", "value": mm(12)}],
        )
        box = features.feature_part_primitive(
            self.registry,
            doc=self.handle,
            kind="box",
            name="Blk",
            length=mm(10),
            width=mm(10),
            height=mm(10),
        )
        bind = features.feature_set_expression(
            self.registry,
            doc=self.handle,
            expressions=[{"object": "Blk", "path": "Length", "expression": "Params.L"}],
        )
        for envelope in (define, box, bind):
            self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def failing_recreate(self):
        return [
            {"tool": "document_object_delete", "params": {"objects": ["Blk"]}},
            _box("Blk"),
            {"tool": "feature_pad", "params": {"body": "X", "profile": "Y", "name": "Z"}},
        ]

    def test_should_prove_the_rollback_of_a_recreated_bound_object_when_a_body_exists(self):
        # Arrange
        self.bound_box()

        # Act
        envelope = self.run_batch(self.failing_recreate())

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(envelope["status"], "INVALID_INPUT", envelope.get("detail"))
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertEqual(self.document().getObject("Blk").ExpressionEngine[0][1], "Params.L")

    def test_should_prove_the_rollback_of_a_deferred_single_call_when_a_body_exists(self):
        # Arrange
        from infc.rollback_plant import abort_restores_nothing

        self.bound_box()

        def op(document):
            document.getObject("Blk").Label = "Changed"
            raise RuntimeError("planted failure")

        # Act
        with abort_restores_nothing(self.registry, self.handle):
            wrapped = self.registry.with_document(self.handle, lambda _h, d: d)
            _, envelope = transaction.run_mutation(
                wrapped, self.handle, "single", op, recompute=False
            )

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"], envelope["text"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")

    def test_should_still_fail_the_proof_when_a_user_property_differs_after_the_restore(self):
        # Arrange
        self.bound_box()
        real = transaction._restore_from_snapshot

        def restore_then_edit(document, snapshot_path):
            restored = real(document, snapshot_path)
            restored.getObject("Blk").Label = "Edited after the restore"
            return restored

        transaction._restore_from_snapshot = restore_then_edit
        try:
            # Act
            envelope = self.run_batch(self.failing_recreate())
        finally:
            transaction._restore_from_snapshot = real

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertFalse(block["rolled_back"])
        self.assertIn("rollback is not proven", envelope["text"])


class DressUpRecomputeTest(TwoWritesToOneObjectTest):
    """A dress-up recomputes inside its op; a drop on an owner it did not report is refused."""

    def sketch_with_external_edges(self):
        document = self.document()
        sketch = document.addObject("Sketcher::SketchObject", "Sk2")
        document.getObject("Body").addObject(sketch)
        shape = document.getObject("Pad").Shape
        top = [
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if all(abs(v.Point.z - 10.0) < 1e-9 for v in e.Vertexes)
        ]
        for edge in top[:2]:
            sketch.addExternal("Pad", edge)
        document.recompute()
        self.assertEqual(self.external_edges(), 2)
        return top

    def external_edges(self):
        return sum(len(subs) for _, subs in self.document().getObject("Sk2").ExternalGeometry)

    def test_should_refuse_a_fillet_when_its_inner_recompute_drops_an_external_edge_of_a_sketch(
        self,
    ):
        # Arrange
        from freecad_buddy.usecases import features

        self.padded_body()
        top = self.sketch_with_external_edges()
        real = features._check_dressed_every_edge
        # Read here: inside the op the registry lock is held and not re-entrant.
        sketch = self.document().getObject("Sk2")

        def drop_then_check(feature, subelements, before):
            # FreeCAD rewrote the reference of ``Sk2`` while the op recomputed.
            sketch.delExternal(1)
            return real(feature, subelements, before)

        features._check_dressed_every_edge = drop_then_check
        try:
            # Act
            envelope = features.feature_fillet(
                self.registry,
                doc=self.handle,
                body="Body",
                base="Pad",
                name="Round",
                edges=[sub("Pad", top[2])],
                radius=mm(1.0),
            )
        finally:
            features._check_dressed_every_edge = real

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertTrue(block["rolled_back"])
        self.assertIsNone(self.document().getObject("Round"))
        self.assertEqual(self.external_edges(), 2)


class StepBoundaryTest(_BatchFixture):
    def test_should_run_a_single_tool_in_its_own_bracket_when_a_batch_ended_before_it(self):
        from freecad_buddy.usecases import features

        for steps in (
            _chain(),
            [
                _box("A"),
                {"tool": "feature_pad", "params": {"body": "X", "profile": "Y", "name": "Z"}},
            ],
        ):
            with self.subTest(passes=steps is not None and len(steps) == 4):
                # Arrange
                self.run_batch(steps)
                undo_before = len(self.undo_names())
                name = f"Single{len(self.object_names())}"

                # Act
                envelope = features.feature_part_primitive(
                    self.registry,
                    doc=self.handle,
                    kind="box",
                    name=name,
                    length=mm(5),
                    width=mm(5),
                    height=mm(5),
                )

                # Assert
                self.assertIn("mutation", envelope["structured_content"])
                self.assertEqual(len(self.undo_names()) - undo_before, 1)
                self.assertEqual(self.undo_names()[0], f"buddy: part box {name}")

    def test_should_keep_the_code_and_status_of_a_refusal_a_step_raises_before_its_op(self):
        # Arrange
        step = {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "Shape", "type": "string", "value": "x"}],
            },
        }

        # Act
        envelope = self.run_batch([_box("A"), step])

        # Assert
        self.assertEqual(envelope["status"], "INVALID_INPUT")
        self.assertEqual(envelope["detail"]["code"], "parameters.reserved_name")
        self.assertEqual(envelope["structured_content"]["failed_step"], 1)
        self.assertIsNone(self.document().getObject("A"))

    def test_should_report_spec_failed_when_a_step_tool_raises_an_unexpected_error(self):
        # Arrange
        def broken(*args, **kwargs):
            raise RuntimeError("planted")

        table = {**tool_catalog.step_op_table(), "feature_part_primitive": broken}

        # Act
        envelope = batch.document_batch(
            self.registry,
            table,
            tool_catalog._step_schemas(),
            doc=self.handle,
            steps=[_box("A"), _box("B")],
        )

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED")
        self.assertEqual(envelope["structured_content"]["failed_step"], 0)
        self.assertNotIn("suspect_steps", (envelope["detail"] or {}).get("data", {}))
        self.assertNotIn("one of steps", envelope["text"])

    def test_should_keep_invalid_input_when_a_tool_refuses_its_geometry_before_its_op(self):
        # Arrange
        steps = _chain()
        steps[2]["params"]["geometry"] = [{"kind": "not_a_geometry"}]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "INVALID_INPUT")
        self.assertEqual(envelope["structured_content"]["failed_step"], 2)

    def test_should_fail_at_step_zero_and_name_it(self):
        # Arrange
        steps = [{"tool": "feature_pad", "params": {"body": "X", "profile": "Y", "name": "Z"}}]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["structured_content"]["failed_step"], 0)

    def test_should_delete_and_recreate_a_name_within_one_batch(self):
        # Arrange
        self.document().addObject("Part::Box", "Again")
        steps = [
            {"tool": "document_object_delete", "params": {"objects": ["Again"]}},
            _box("Again"),
        ]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertAlmostEqual(self.document().getObject("Again").Shape.Volume, 1000.0, places=3)

    def test_should_roll_back_a_deferred_batch_when_a_later_step_fails(self):
        # Arrange
        define = {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "width", "type": "length", "value": mm(5)}],
            },
        }
        bad = {"tool": "feature_pad", "params": {"body": "X", "profile": "Y", "name": "Z"}}
        digest_before = self.digest()

        # Act
        envelope = self.run_batch([define, bad], recompute=False)

        # Assert
        self.assertEqual(envelope["structured_content"]["failed_step"], 1)
        self.assertTrue(envelope["structured_content"]["mutation"]["rollback_proven"])
        self.assertIsNone(self.document().getObject("Params"))
        self.assertEqual(self.digest(), digest_before)
        self.assertEqual(self.members(), [])

    def test_should_roll_back_a_dress_up_step_when_a_later_step_fails(self):
        # Arrange
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)
        from freecad_buddy.usecases import features

        features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Pad",
            length=mm(10.0),
        )
        shape = self.document().getObject("Pad").Shape
        edge = next(
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if all(abs(v.Point.z - 10.0) < 1e-9 and abs(v.Point.y) < 1e-9 for v in e.Vertexes)
        )
        steps = [
            {
                "tool": "feature_fillet",
                "params": {
                    "body": "Body",
                    "base": "Pad",
                    "name": "Round",
                    "edges": [{"kind": "mapped_name", "object": "Pad", "mapped_name": edge}],
                    "radius": mm(2.0),
                },
            },
            {"tool": "feature_pad", "params": {"body": "X", "profile": "Y", "name": "Z"}},
        ]
        digest_before = self.digest()

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["structured_content"]["failed_step"], 1)
        self.assertTrue(envelope["structured_content"]["mutation"]["rollback_proven"])
        self.assertIsNone(self.document().getObject("Round"))
        self.assertEqual(self.digest(), digest_before)

    def test_should_write_one_approval_and_one_mutation_record_for_a_passing_batch(self):
        # Arrange
        sink = _RecordingSink()

        # Act
        envelope = batch.document_batch(
            self.registry,
            tool_catalog.step_op_table(),
            tool_catalog._step_schemas(),
            doc=self.handle,
            steps=_chain(),
            audit_sink=sink,
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(sink.lines.count(("approval", "approval", "document_batch")), 1)
        self.assertEqual(sink.lines.count(("before", "mutation", "document_batch")), 1)
        self.assertEqual(sink.lines.count(("after", "mutation", "document_batch")), 1)

    def test_should_write_no_audit_line_when_the_batch_is_refused_before_it_starts(self):
        # Arrange
        sink = _RecordingSink()

        # Act
        envelope = batch.document_batch(
            self.registry,
            tool_catalog.step_op_table(),
            tool_catalog._step_schemas(),
            doc=self.handle,
            steps=[_box("A"), _box("A")],
            audit_sink=sink,
        )

        # Assert
        self.assertEqual(envelope["detail"]["code"], "batch.name_collision")
        self.assertEqual(sink.lines, [])


class _RecordingSink:
    """An audit sink that keeps ``(phase, event, tool)`` of every line it is handed."""

    def __init__(self):
        self.lines = []

    def approval(self, tool, *args, **kwargs):
        self.lines.append(("approval", "approval", tool))

    def before(self, event, tool, *args, **kwargs):
        self.lines.append(("before", event, tool))

    def after(self, event, tool, *args, **kwargs):
        self.lines.append(("after", event, tool))


class UndoAndTokenTest(_BatchFixture):
    def test_should_report_no_undo_step_when_a_batch_changes_nothing_after_an_earlier_batch(self):
        # Arrange
        self.run_batch([_box("Boxed")])
        undo_before = self.undo_names()
        unchanged = {
            "tool": "feature_set_parameters",
            "params": {"feature": "Boxed", "parameters": {"Label": "Boxed"}},
        }

        # Act
        envelope = self.run_batch([unchanged])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["undo_steps"], 0)
        self.assertEqual(self.undo_names(), undo_before)

    def test_should_report_one_undo_step_when_the_batch_does_not_recompute(self):
        # Arrange
        steps = [_box("A")]

        # Act
        envelope = self.run_batch(steps, recompute=False)

        # Assert
        self.assertEqual(envelope["structured_content"]["undo_steps"], 1)

    def apply_previewed(self, steps):
        confirm.set_auto_approve(False)
        previewed = preview.preview_dry_run(
            self.registry,
            tool_catalog.preview_op_table(),
            None,
            doc=self.handle,
            operation={"tool": "document_batch", "args": {"steps": steps}},
        )
        return previewed["structured_content"]["preview_id"]

    def test_should_refuse_an_apply_that_changes_the_recompute_mode_of_the_previewed_batch(self):
        # Arrange
        steps = [_box("A")]
        token = self.apply_previewed(steps)

        # Act
        act = lambda: self.run_batch(steps, recompute=False, confirm={"preview_id": token})  # noqa: E731

        # Assert
        with self.assertRaises(ValidationError):
            act()
        self.assertIsNone(self.document().getObject("A"))

    def test_should_refuse_a_second_apply_when_the_token_was_spent_by_a_passing_batch(self):
        # Arrange
        define = {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "width", "type": "length", "value": mm(5)}],
            },
        }
        token = self.apply_previewed([define])
        first = self.run_batch([define], confirm={"preview_id": token})
        self.assertEqual(first["status"], "OK", first.get("detail"))

        # Act
        act = lambda: self.run_batch([define], confirm={"preview_id": token})  # noqa: E731

        # Assert
        with self.assertRaises(ValidationError):
            act()

    def test_should_keep_the_token_usable_when_a_step_refuses_and_the_rollback_is_proven(self):
        # Arrange
        steps = _chain()
        steps[3]["params"]["profile"] = "NoSuchSketch"
        token = self.apply_previewed(steps)

        # Act
        first = self.run_batch(steps, confirm={"preview_id": token})
        second = self.run_batch(steps, confirm={"preview_id": token})

        # Assert
        self.assertEqual(first["status"], "INVALID_INPUT", first.get("detail"))
        self.assertEqual(second["status"], "INVALID_INPUT", second.get("detail"))
        self.assertEqual(first["detail"]["data"], {"step": 3})

    def test_should_return_the_refusal_when_a_refused_batch_is_previewed(self):
        # Arrange
        confirm.set_auto_approve(False)
        steps = [_box("A"), _box("A")]

        # Act
        envelope = preview.preview_dry_run(
            self.registry,
            tool_catalog.preview_op_table(),
            None,
            doc=self.handle,
            operation={"tool": "document_batch", "args": {"steps": steps}},
        )

        # Assert
        self.assertEqual(envelope["status"], "INVALID_INPUT")
        self.assertEqual(envelope["detail"]["code"], "batch.name_collision")


class DeleteThenRecreateTest(_BatchFixture):
    def test_should_still_check_the_result_of_an_object_created_again_after_a_delete(self):
        # Arrange
        from freecad_buddy.usecases import features

        for name, x in (("A", 0.0), ("B", 100.0)):
            self.document().addObject("Part::Box", name).Placement.Base.x = x
        self.document().recompute()
        common = {"operation": "common", "base": "A", "tools": ["B"], "name": "Inter"}
        envelope = features.feature_part_boolean(self.registry, doc=self.handle, **common)
        self.assertNotEqual(envelope["status"], "OK")
        steps = [
            _box("Inter"),
            {"tool": "document_object_delete", "params": {"objects": ["Inter"]}},
            {"tool": "feature_part_boolean", "params": common},
        ]

        # Act
        result = self.run_batch(steps)

        # Assert
        self.assertNotEqual(result["status"], "OK", result.get("detail"))
        self.assertEqual(result["structured_content"]["failed_step"], 2)


class UnprovenRollbackTest(_BatchFixture):
    def test_should_not_report_a_refusal_as_proven_when_the_rollback_cannot_be_proven(self):
        # Arrange
        from infc.rollback_plant import abort_restores_nothing

        steps = [
            _box("A"),
            {"tool": "feature_pad", "params": {"body": "X", "profile": "Y", "name": "Z"}},
        ]
        real = {
            name: getattr(transaction, name) for name in ("fingerprints_equal", "massprops_equal")
        }
        # The abort keeps the work and no later comparison can match: neither the abort nor the
        # snapshot restore is proven.
        transaction.fingerprints_equal = lambda left, right: False
        transaction.massprops_equal = lambda left, right: False
        try:
            with abort_restores_nothing(self.registry, self.handle):
                # Act
                envelope = self.run_batch(steps)
        finally:
            for name, function in real.items():
                setattr(transaction, name, function)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertNotEqual(envelope["status"], "INVALID_INPUT")
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertFalse(block["rolled_back"])
        self.assertFalse(block["rollback_proven"])
        self.assertEqual(envelope["structured_content"]["failed_step"], 1)
        self.assertIn("rollback is not proven", envelope["text"])
        self.assertNotIn("the whole batch was rolled back", envelope["text"])


class ExpressionStepScopeTest(_BatchFixture):
    def define(self):
        return {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "width", "type": "length", "value": mm(7)}],
            },
        }

    @staticmethod
    def bind(target, path, text):
        return {
            "tool": "feature_set_expression",
            "params": {"expressions": [{"object": target, "path": path, "expression": text}]},
        }

    def test_should_read_an_unchanged_binding_again_after_the_final_recompute(self):
        # Arrange
        first = [_box("Boxed"), self.define(), self.bind("Boxed", "Length", "Params.width")]
        self.run_batch(first)
        again = self.bind("Boxed", "Length", "Params.width")
        change = {
            "tool": "feature_parameters_define",
            "params": {
                "varset": "Params",
                "parameters": [{"name": "width", "type": "length", "value": mm(20)}],
            },
        }

        # Act
        envelope = self.run_batch([again, change])
        deferred = self.run_batch([again, change], recompute=False)

        # Assert
        row = envelope["structured_content"]["steps"][0]["result"]["unchanged"][0]
        self.assertEqual(row["value"], {"value": 20.0, "unit": "mm"})
        marked = deferred["structured_content"]["steps"][0]["result"]["unchanged"][0]
        self.assertEqual(marked["value"], "not_measured")


class PreviewBatchTest(_BatchFixture):
    def operation(self, steps):
        return {"tool": "document_batch", "args": {"steps": steps}}

    def test_should_preview_a_batch_and_apply_it_with_the_token_when_the_gate_is_on(self):
        # Arrange
        confirm.set_auto_approve(False)
        steps = _chain()
        envelope = preview.preview_dry_run(
            self.registry,
            tool_catalog.preview_op_table(),
            None,
            doc=self.handle,
            operation=self.operation(steps),
        )
        token = envelope["structured_content"]["preview_id"]
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(self.document().getObject("Pad"))

        # Act
        applied = self.run_batch(steps, confirm={"preview_id": token})

        # Assert
        diff = envelope["structured_content"]["diff"]
        self.assertAlmostEqual(diff["deltas"]["volume"]["delta"], 1280.0, places=3)
        self.assertEqual(applied["status"], "OK", applied.get("detail"))
        self.assertAlmostEqual(self.document().getObject("Pad").Shape.Volume, 1280.0, places=3)

    def test_should_refuse_the_apply_when_the_batch_differs_from_the_previewed_one(self):
        # Arrange
        confirm.set_auto_approve(False)
        envelope = preview.preview_dry_run(
            self.registry,
            tool_catalog.preview_op_table(),
            None,
            doc=self.handle,
            operation=self.operation(_chain(pad_length=10.0)),
        )
        token = envelope["structured_content"]["preview_id"]

        # Act
        act = lambda: self.run_batch(_chain(pad_length=20.0), confirm={"preview_id": token})  # noqa: E731

        # Assert
        with self.assertRaises(ValidationError):
            act()
        self.assertIsNone(self.document().getObject("Pad"))

    def test_should_refuse_an_unconfirmed_batch_when_the_gate_is_on(self):
        # Arrange
        confirm.set_auto_approve(False)

        # Act
        act = lambda: self.run_batch(_chain())  # noqa: E731

        # Assert
        with self.assertRaises(ValidationError):
            act()
        self.assertIsNone(self.document().getObject("Body"))


if __name__ == "__main__":
    unittest.main()


class WrittenReferenceTest(TwoWritesToOneObjectTest):
    """A reference FreeCAD rewrites at a recompute between steps is not what a step wrote."""

    def two_edge_fillet(self):
        """A 20x30x10 pad with an r=2 fillet on its two long top edges."""
        from freecad_buddy.usecases import features

        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)
        self.padded_pad()
        shape = self.document().getObject("Pad").Shape
        edges = [
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if all(abs(v.Point.z - 10.0) < 1e-9 for v in e.Vertexes)
            and abs(e.Vertexes[0].Point.y - e.Vertexes[-1].Point.y) < 1e-9
        ]
        self.assertEqual(len(edges), 2)
        envelope = features.feature_fillet(
            self.registry,
            doc=self.handle,
            body="Body",
            base="Pad",
            name="Round",
            edges=[sub("Pad", edge) for edge in edges],
            radius=mm(2.0),
        )
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def padded_pad(self):
        from freecad_buddy.usecases import features

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Pad",
            length=mm(10.0),
        )
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def plant_drop_on(self, owner, at_check=0):
        """Make the recompute of check number ``at_check`` leave ``owner.Base`` one edge short.

        FreeCAD can rewrite a reference at a recompute. The plant edits it after the step's own
        references were read and before the audit grades them, as a recompute would.
        """
        real = transaction.post_verify
        runs = []

        def drop_an_edge(document, *rest):
            if len(runs) == at_check:
                target, subs = document.getObject(owner).Base
                document.getObject(owner).Base = (target, list(subs)[:1])
            runs.append(True)
            return real(document, *rest)

        transaction.post_verify = drop_an_edge
        return lambda: setattr(transaction, "post_verify", real)

    def plant_drop_at_the_recompute_between_steps(self):
        return self.plant_drop_on("Round")

    def steps(self):
        return [
            {
                "tool": "feature_set_parameters",
                "params": {"feature": "Pad", "parameters": {"Label": "Slab"}},
            },
            _box("Other"),
            {
                "tool": "feature_set_parameters",
                "params": {"feature": "Other", "parameters": {"Label": "Extra"}},
            },
        ]

    def created_fillet_steps(self):
        shape = self.document().getObject("Pad").Shape
        edges = [
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if all(abs(v.Point.z - 10.0) < 1e-9 for v in e.Vertexes)
            and abs(e.Vertexes[0].Point.y - e.Vertexes[-1].Point.y) < 1e-9
        ]
        fillet = {
            "tool": "feature_fillet",
            "params": {
                "body": "Body",
                "base": "Pad",
                "name": "Rounded",
                "edges": [sub("Pad", edge) for edge in edges],
                "radius": mm(2.0),
            },
        }
        relabel = {
            "tool": "feature_set_parameters",
            "params": {"feature": "Pad", "parameters": {"Label": "Slab"}},
        }
        return [fillet, relabel, _box("Other")]

    def test_should_refuse_the_batch_when_a_recompute_drops_a_reference_of_a_created_object(self):
        # Arrange
        self.padded_body()
        restore = self.plant_drop_on("Rounded", at_check=1)
        digest_before = self.digest()
        try:
            # Act
            envelope = self.run_batch(self.created_fillet_steps())
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertIn("Rounded.Base DROPPED", envelope["text"])
        self.assertEqual(self.digest(), digest_before)

    def test_should_report_the_flagged_audit_when_a_deferred_batch_is_refused(self):
        # Arrange
        self.padded_body()
        restore = self.plant_drop_on("Rounded", at_check=0)
        try:
            # Act
            envelope = self.run_batch(self.created_fillet_steps(), recompute=False)
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        audit = envelope["structured_content"]["mutation"]["post_verify"]["tnp_audit"]
        self.assertEqual(audit["status"], "FLAGGED")

    def test_should_commit_when_no_recompute_between_steps_changes_a_reference(self):
        # Arrange
        self.two_edge_fillet()

        # Act
        envelope = self.run_batch(self.steps())

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        audit = envelope["structured_content"]["mutation"]["post_verify"]["tnp_audit"]
        self.assertEqual(audit["status"], "CLEAN", audit)

    def test_should_commit_a_deferred_batch_when_no_recompute_between_steps_changes_a_reference(
        self,
    ):
        # Arrange
        self.two_edge_fillet()

        # Act
        envelope = self.run_batch(self.steps(), recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def test_should_refuse_the_batch_when_a_recompute_between_steps_drops_a_reference(self):
        # Arrange
        self.two_edge_fillet()
        restore = self.plant_drop_at_the_recompute_between_steps()
        digest_before = self.digest()
        try:
            # Act
            envelope = self.run_batch(self.steps())
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertIn("DROPPED", envelope["text"])
        self.assertTrue(envelope["structured_content"]["mutation"]["rollback_proven"])
        self.assertEqual(self.digest(), digest_before)

    def test_should_refuse_a_deferred_batch_when_a_recompute_between_steps_drops_a_reference(
        self,
    ):
        # Arrange
        self.two_edge_fillet()
        restore = self.plant_drop_at_the_recompute_between_steps()
        digest_before = self.digest()
        try:
            # Act
            envelope = self.run_batch(self.steps(), recompute=False)
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertIn("DROPPED", envelope["text"])
        self.assertEqual(self.digest(), digest_before)

    def relabel_pad_then_the_owner(self):
        relabel = lambda name, label: {  # noqa: E731
            "tool": "feature_set_parameters",
            "params": {"feature": name, "parameters": {"Label": label}},
        }
        return [relabel("Pad", "Slab"), relabel("Round", "Edge")]

    def test_should_refuse_the_batch_when_a_later_step_touches_the_owner_of_a_dropped_reference(
        self,
    ):
        # Arrange
        self.two_edge_fillet()
        restore = self.plant_drop_on("Round")
        digest_before = self.digest()
        try:
            # Act
            envelope = self.run_batch(self.relabel_pad_then_the_owner())
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["failed_step"], 0)
        self.assertIn("Round.Base DROPPED", envelope["text"])
        self.assertEqual(self.digest(), digest_before)

    def test_should_refuse_a_deferred_batch_when_a_later_step_touches_the_owner_of_a_drop(self):
        # Arrange
        self.two_edge_fillet()
        restore = self.plant_drop_on("Round")
        digest_before = self.digest()
        try:
            # Act
            envelope = self.run_batch(self.relabel_pad_then_the_owner(), recompute=False)
        finally:
            restore()

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertIn("Round.Base DROPPED", envelope["text"])
        self.assertEqual(self.digest(), digest_before)

    def test_should_commit_when_a_step_deletes_a_fillet_and_a_later_step_creates_it_again(self):
        # Arrange
        self.two_edge_fillet()
        shape = self.document().getObject("Pad").Shape
        other_edges = [
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if all(abs(v.Point.z - 10.0) < 1e-9 for v in e.Vertexes)
            and abs(e.Vertexes[0].Point.x - e.Vertexes[-1].Point.x) < 1e-9
        ]
        self.assertEqual(len(other_edges), 2)
        steps = [
            {"tool": "document_object_delete", "params": {"objects": ["Round"]}},
            {
                "tool": "feature_fillet",
                "params": {
                    "body": "Body",
                    "base": "Pad",
                    "name": "Round",
                    "edges": [sub("Pad", edge) for edge in other_edges],
                    "radius": mm(2.0),
                },
            },
        ]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNotNone(self.document().getObject("Round"))


class DeletedCutTest(_BatchFixture):
    def test_should_commit_when_a_cut_by_two_tools_is_deleted_by_a_later_step(self):
        # Arrange
        cut = {
            "tool": "feature_part_boolean",
            "params": {"operation": "cut", "base": "A", "tools": ["T1", "T2"], "name": "Cut"},
        }
        delete = {"tool": "document_object_delete", "params": {"objects": ["Cut"]}}
        steps = [_box("A"), _box("T1", (5, 0, 0)), _box("T2", (0, 5, 0)), cut, delete]

        # Act
        envelope = self.run_batch(steps)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(self.document().getObject("Cut"))
