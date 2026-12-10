"""In-FreeCAD tests for the stale-shape warnings (AD-5, AD-38).

Run via ``FreeCADCmd tests/run_tests.py``. A deferred edit leaves its object in the unverified
set; a ``Freeze="1"`` patched into a saved ``Document.xml`` freezes one on reopen. Every tool that
measures or writes geometry adds ``stale.unverified`` or ``stale.frozen`` for the objects in its
scope and their ``OutListRecursive``, and never changes the status, the verdict or a check.
"""

import os
import unittest
import zipfile
from pathlib import Path

import FreeCAD as App
import Part
import Sketcher

from freecad_buddy.usecases import exports, features, queries, stale, verify
from freecad_buddy.usecases.exports import ExportRegistry
from infc.test_feature_tools import mm
from infc.test_unverified_close import _Fixture, _box

UNVERIFIED = stale.UNVERIFIED_ID
FROZEN = stale.FROZEN_ID


class _StaleFixture(_Fixture):
    def setUp(self):
        super().setUp()
        self.exports = ExportRegistry()

    def recomputed_box(self, name):
        _box(self.registry, self.handle, name, recompute=True)

    def deferred_edit(self, name):
        """Resize the recomputed box ``name`` with no recompute: it joins the unverified set."""
        envelope = features.feature_set_parameters(
            self.registry,
            doc=self.handle,
            feature=name,
            parameters={"Length": mm(20)},
            recompute=False,
        )
        self.assertEqual(self.members().count(name), 1, envelope)

    def cut_of(self, base, tool, name="Cut"):
        document = self.document()
        document.getObject(tool).Placement.Base = App.Vector(5, 0, 0)
        cut = document.addObject("Part::Cut", name)
        cut.Base = document.getObject(base)
        cut.Tool = document.getObject(tool)
        document.recompute()
        return cut

    def freeze_on_reopen(self, type_id, name):
        """Save the document, set ``Freeze="1"`` on ``name`` in its XML, and reopen it."""
        path = os.path.join(self._scratch, "stale.FCStd")
        self.registry.document_save(self.handle, path)
        self.registry.document_close(self.handle)
        patched = os.path.join(self._scratch, "stale-frozen.FCStd")
        marker = f'<Object type="{type_id}" name="{name}"'
        with zipfile.ZipFile(path) as source, zipfile.ZipFile(patched, "w") as target:
            for item in source.infolist():
                data = source.read(item.filename)
                if item.filename == "Document.xml":
                    text = data.decode("utf-8")
                    self.assertIn(marker, text)
                    data = text.replace(marker, marker + ' Freeze="1"', 1).encode("utf-8")
                target.writestr(item, data)
        self.handle = self.registry.document_open(patched)["structured_content"]["doc"]

    def path(self, name):
        return str(Path(self._scratch) / name)


def warned(envelope):
    return [
        (warning["id"], warning["detail"]["objects"])
        for warning in envelope["structured_content"].get("warnings", [])
        if warning["id"].startswith("stale.")
    ]


class ExportWarningTest(_StaleFixture):
    def test_should_warn_unverified_when_a_deferred_edit_is_exported(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.deferred_edit("BoxA")
        calls = {
            "step": lambda: exports.export_step(
                self.registry, self.exports, self.handle, self.path("a.step"), ["BoxA"]
            ),
            "stl": lambda: exports.export_stl(
                self.registry, self.exports, self.handle, self.path("a.stl"), ["BoxA"]
            ),
            "3mf": lambda: exports.export_3mf(
                self.registry, self.exports, self.handle, self.path("a.3mf"), ["BoxA"]
            ),
        }

        for fmt, call in calls.items():
            with self.subTest(fmt):
                # Act
                envelope = call()

                # Assert
                self.assertEqual(envelope["status"], "OK")
                self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])
                self.assertIn("BoxA (unverified)", envelope["text"])
                self.assertFalse(envelope["structured_content"]["verified"])

    def test_should_not_warn_when_the_unverified_object_is_not_in_the_export(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.recomputed_box("BoxB")
        self.deferred_edit("BoxB")

        # Act
        envelope = exports.export_step(
            self.registry, self.exports, self.handle, self.path("a.step"), ["BoxA"]
        )

        # Assert
        self.assertNotIn("warnings", envelope["structured_content"])
        self.assertNotIn("Warning", envelope["text"])

    def test_should_not_warn_when_the_set_was_closed_before_the_export(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.deferred_edit("BoxA")
        self.registry.document_recompute(self.handle)

        # Act
        envelope = exports.export_step(
            self.registry, self.exports, self.handle, self.path("a.step"), ["BoxA"]
        )

        # Assert
        self.assertEqual(self.members(), [])
        self.assertNotIn("warnings", envelope["structured_content"])

    def test_should_warn_for_the_dependency_when_a_cut_of_a_deferred_edit_is_exported(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.recomputed_box("BoxB")
        self.cut_of("BoxA", "BoxB")
        self.deferred_edit("BoxB")

        # Act
        envelope = exports.export_step(
            self.registry, self.exports, self.handle, self.path("c.step"), ["Cut"]
        )

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxB"])])

    def test_should_warn_frozen_when_a_frozen_object_is_exported(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.freeze_on_reopen("Part::Box", "BoxA")

        # Act
        envelope = exports.export_step(
            self.registry, self.exports, self.handle, self.path("f.step"), ["BoxA"]
        )

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(warned(envelope), [(FROZEN, ["BoxA"])])

    def test_should_warn_with_both_ids_when_an_object_is_unverified_and_frozen(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.freeze_on_reopen("Part::Box", "BoxA")
        self.registry.with_document(
            self.handle, lambda handle, _d: self.registry.set_unverified(handle, ["BoxA"])
        )

        # Act
        envelope = exports.export_step(
            self.registry, self.exports, self.handle, self.path("b.step"), ["BoxA"]
        )

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"]), (FROZEN, ["BoxA"])])


class VerifyExportWarningTest(_StaleFixture):
    def export_deferred(self, fmt):
        self.recomputed_box("BoxA")
        self.deferred_edit("BoxA")
        write = {"step": exports.export_step, "stl": exports.export_stl, "3mf": exports.export_3mf}
        written = write[fmt](self.registry, self.exports, self.handle, self.path(f"a.{fmt}"))
        return written["structured_content"]["export_id"]

    def test_should_warn_on_the_recorded_objects_when_a_step_export_is_verified(self):
        # Arrange
        export_id = self.export_deferred("step")

        # Act
        envelope = exports.verify_export_step(self.registry, self.exports, self.handle, export_id)

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_not_change_the_verdict_when_a_step_export_is_verified_with_a_warning(self):
        # Arrange
        export_id = self.export_deferred("step")
        before = exports.verify_export_step(self.registry, self.exports, self.handle, export_id)
        self.registry.document_recompute(self.handle)

        # Act
        after = exports.verify_export_step(self.registry, self.exports, self.handle, export_id)

        # Assert
        self.assertNotIn("warnings", after["structured_content"])
        self.assertEqual(before["status"], after["status"])
        self.assertEqual(
            [check["passed"] for check in before["structured_content"]["checks"]],
            [check["passed"] for check in after["structured_content"]["checks"]],
        )

    def test_should_carry_the_warning_in_the_self_read_facts_when_a_mesh_export_is_verified(self):
        # Arrange
        stl_id = self.export_deferred("stl")
        mf_id = self.export_deferred_second()

        # Act
        stl = exports.export_self_read_stl(self.registry, self.exports, self.handle, stl_id)
        mf = exports.export_self_read_3mf(self.registry, self.exports, self.handle, mf_id)

        # Assert
        self.assertEqual(warned(stl), [(UNVERIFIED, ["BoxA"])])
        self.assertEqual(warned(mf), [(UNVERIFIED, ["BoxA"])])

    def export_deferred_second(self):
        written = exports.export_3mf(self.registry, self.exports, self.handle, self.path("b.3mf"))
        return written["structured_content"]["export_id"]


class VerifyWarningTest(_StaleFixture):
    def test_should_warn_and_keep_the_verdict_when_a_deferred_edit_is_measured(self):
        # Arrange
        self.recomputed_box("BoxA")
        clean = verify.verify_shape(self.registry, self.handle, "BoxA")
        self.deferred_edit("BoxA")

        # Act
        envelope = verify.verify_shape(self.registry, self.handle, "BoxA")

        # Assert
        report = envelope["structured_content"]
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])
        self.assertEqual(envelope["status"], clean["status"])
        self.assertEqual(report["verdict"], clean["structured_content"]["verdict"])
        self.assertTrue(all(check["passed"] for check in report["checks"]))
        self.assertNotIn("warnings", clean["structured_content"])

    def test_should_warn_frozen_for_the_dependency_when_the_dependent_is_measured(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.recomputed_box("BoxB")
        self.cut_of("BoxA", "BoxB")
        self.freeze_on_reopen("Part::Box", "BoxA")

        # Act
        envelope = verify.verify_shape(self.registry, self.handle, "Cut")

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(warned(envelope), [(FROZEN, ["BoxA"])])

    def test_should_not_warn_when_an_unrelated_object_is_unverified(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.recomputed_box("BoxB")
        self.deferred_edit("BoxB")

        # Act
        envelope = verify.verify_shape(self.registry, self.handle, "BoxA")

        # Assert
        self.assertNotIn("warnings", envelope["structured_content"])

    def test_should_warn_frozen_when_the_document_is_recompute_verified(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.recomputed_box("BoxB")
        self.freeze_on_reopen("Part::Box", "BoxA")

        # Act
        envelope = verify.verify_recompute(self.registry, self.handle)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(warned(envelope), [(FROZEN, ["BoxA"])])

    def test_should_not_warn_when_the_set_closed_before_the_recompute_verify(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.deferred_edit("BoxA")

        # Act
        envelope = verify.verify_recompute(self.registry, self.handle)

        # Assert
        self.assertEqual(self.members(), [])
        self.assertNotIn("warnings", envelope["structured_content"])

    def test_should_warn_frozen_when_a_frozen_sketch_is_verified(self):
        # Arrange
        document = self.document()
        sketch = document.addObject("Sketcher::SketchObject", "Sk")
        sketch.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(40, 0, 0)), False)
        sketch.addConstraint(Sketcher.Constraint("DistanceX", 0, 40.0))
        document.recompute()
        self.freeze_on_reopen("Sketcher::SketchObject", "Sk")

        # Act
        envelope = verify.verify_sketch(self.registry, self.handle, "Sk")

        # Assert
        self.assertEqual(warned(envelope), [(FROZEN, ["Sk"])])

    def test_should_not_warn_when_a_sketch_was_closed_before_it_is_verified(self):
        # Arrange
        document = self.document()
        sketch = document.addObject("Sketcher::SketchObject", "Sk")
        sketch.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(40, 0, 0)), False)
        document.recompute()

        # Act
        envelope = verify.verify_sketch(self.registry, self.handle, "Sk")

        # Assert
        self.assertEqual(warned(envelope), [])


class QueryWarningTest(_StaleFixture):
    def setUp(self):
        super().setUp()
        self.recomputed_box("BoxA")
        self.recomputed_box("BoxB")
        self.deferred_edit("BoxA")

    def test_should_warn_when_mass_properties_read_a_deferred_edit(self):
        # Act
        single = queries.query_mass_properties(self.registry, self.handle, object="BoxA")
        several = queries.query_mass_properties(
            self.registry, self.handle, objects=["BoxA", "BoxB"]
        )
        other = queries.query_mass_properties(self.registry, self.handle, object="BoxB")

        # Assert
        self.assertEqual(warned(single), [(UNVERIFIED, ["BoxA"])])
        self.assertEqual(warned(several), [(UNVERIFIED, ["BoxA"])])
        self.assertNotIn("warnings", other["structured_content"])

    def test_should_warn_when_an_object_is_queried(self):
        # Act
        envelope = queries.query_object(self.registry, self.handle, "BoxA")

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_warn_when_a_deferred_edit_is_cut_by_a_plane(self):
        # Arrange
        plane = {"normal": "z", "offset": mm(5)}

        # Act
        envelope = queries.query_section(self.registry, self.handle, "BoxA", plane)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_warn_when_a_pair_with_a_deferred_edit_is_measured(self):
        # Act
        envelope = queries.query_interference(self.registry, self.handle, objects=["BoxA", "BoxB"])

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_not_warn_when_the_tools_that_read_no_geometry_run(self):
        # Act
        placement = queries.query_placement(self.registry, self.handle, "BoxA")
        dependencies = queries.query_dependencies(self.registry, self.handle, "BoxA")

        # Assert
        self.assertEqual(warned(placement), [])
        self.assertEqual(warned(dependencies), [])


if __name__ == "__main__":
    unittest.main()
