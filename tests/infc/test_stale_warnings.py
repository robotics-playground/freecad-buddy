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

from freecad_buddy.usecases import exports, features, queries, stale, transaction, verify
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
    def write_export(self, fmt, name):
        write = {"step": exports.export_step, "stl": exports.export_stl, "3mf": exports.export_3mf}
        written = write[fmt](self.registry, self.exports, self.handle, self.path(f"{name}.{fmt}"))
        return written["structured_content"]["export_id"]

    def verify_step(self, export_id):
        return exports.verify_export_step(self.registry, self.exports, self.handle, export_id)

    def test_should_repeat_the_write_time_warning_when_a_step_export_is_verified(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.deferred_edit("BoxA")
        export_id = self.write_export("step", "a")

        # Act
        envelope = self.verify_step(export_id)

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_still_warn_when_the_set_closed_after_the_stale_export_was_written(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.deferred_edit("BoxA")
        export_id = self.write_export("step", "a")
        self.registry.document_recompute(self.handle)

        # Act
        envelope = self.verify_step(export_id)

        # Assert
        self.assertEqual(self.members(), [])
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_not_warn_when_a_clean_export_is_verified_after_a_later_deferred_edit(self):
        # Arrange
        self.recomputed_box("BoxA")
        export_id = self.write_export("step", "a")
        self.deferred_edit("BoxA")

        # Act
        envelope = self.verify_step(export_id)

        # Assert
        self.assertNotIn("warnings", envelope["structured_content"])

    def test_should_grade_the_same_when_a_stale_and_a_clean_export_are_verified(self):
        # Arrange
        self.recomputed_box("BoxA")
        clean_id = self.write_export("step", "clean")
        self.deferred_edit("BoxA")
        stale_id = self.write_export("step", "stale")

        # Act
        clean = self.verify_step(clean_id)
        warned_report = self.verify_step(stale_id)

        # Assert
        self.assertEqual(clean["status"], warned_report["status"])
        self.assertEqual(
            [check["id"] for check in clean["structured_content"]["checks"]],
            [check["id"] for check in warned_report["structured_content"]["checks"]],
        )
        self.assertEqual(
            [check["passed"] for check in clean["structured_content"]["checks"]],
            [check["passed"] for check in warned_report["structured_content"]["checks"]],
        )

    def test_should_carry_the_write_time_warning_in_the_self_read_facts_of_a_mesh_export(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.deferred_edit("BoxA")
        stl_id = self.write_export("stl", "a")
        mf_id = self.write_export("3mf", "a")

        # Act
        stl = exports.export_self_read_stl(self.registry, self.exports, self.handle, stl_id)
        mf = exports.export_self_read_3mf(self.registry, self.exports, self.handle, mf_id)

        # Assert
        self.assertEqual(warned(stl), [(UNVERIFIED, ["BoxA"])])
        self.assertEqual(warned(mf), [(UNVERIFIED, ["BoxA"])])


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

    def test_should_stay_silent_when_the_bracket_grades_with_its_own_registry(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.freeze_on_reopen("Part::Box", "BoxA")
        document = self.document()
        bracket_registry = transaction._ResolvedRegistry(self.handle, document)

        # Act
        bracket = verify.verify_shape(bracket_registry, self.handle, "BoxA")
        live = verify.verify_shape(self.registry, self.handle, "BoxA")

        # Assert
        self.assertNotIn("warnings", bracket["structured_content"])
        self.assertEqual(warned(live), [(FROZEN, ["BoxA"])])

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

    def test_should_not_warn_when_a_plain_sketch_is_verified(self):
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
        # Arrange
        name = "BoxA"

        # Act
        envelope = queries.query_mass_properties(self.registry, self.handle, object=name)

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_warn_once_per_stale_object_in_name_order_when_several_are_measured(self):
        # Arrange
        self.registry.with_document(
            self.handle, lambda h, _d: self.registry.mark_unverified(h, ["BoxB"])
        )
        names = ["BoxB", "BoxA"]

        # Act
        envelope = queries.query_mass_properties(self.registry, self.handle, objects=names)

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"]), (UNVERIFIED, ["BoxB"])])

    def test_should_not_warn_when_mass_properties_read_an_unrelated_object(self):
        # Arrange
        name = "BoxB"

        # Act
        envelope = queries.query_mass_properties(self.registry, self.handle, object=name)

        # Assert
        self.assertNotIn("warnings", envelope["structured_content"])

    def test_should_warn_for_the_dependency_when_a_cut_of_a_deferred_edit_is_measured(self):
        # Arrange
        self.cut_of("BoxB", "BoxA")
        self.deferred_edit("BoxA")

        # Act
        envelope = queries.query_mass_properties(self.registry, self.handle, object="Cut")

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_warn_when_an_object_is_queried(self):
        # Arrange
        name = "BoxA"

        # Act
        envelope = queries.query_object(self.registry, self.handle, name)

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
        # Arrange
        names = ["BoxA", "BoxB"]

        # Act
        envelope = queries.query_interference(self.registry, self.handle, objects=names)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(warned(envelope), [(UNVERIFIED, ["BoxA"])])

    def test_should_not_warn_when_the_tools_that_read_no_geometry_run(self):
        # Arrange
        name = "BoxA"

        # Act
        placement = queries.query_placement(self.registry, self.handle, name)
        dependencies = queries.query_dependencies(self.registry, self.handle, name)

        # Assert
        self.assertEqual(warned(placement), [])
        self.assertEqual(warned(dependencies), [])


class DependencyGraphTest(_StaleFixture):
    def test_should_still_measure_when_the_dependency_graph_is_cyclic(self):
        # Arrange
        self.recomputed_box("BoxA")
        obj = self.document().getObject("BoxA")
        document = self.document()

        class Cyclic:
            Name = obj.Name
            Document = document

            @property
            def OutListRecursive(self):
                raise RuntimeError("cyclic dependency detected")

        # Act
        target = self.registry.with_document(
            self.handle,
            lambda handle, doc: stale.stale_warnings(self.registry, handle, doc, [Cyclic()]),
        )

        # Assert
        self.assertEqual(target, [])


class ForeignDocumentTest(_StaleFixture):
    def link_from_assembly(self):
        """A tracked document holding an ``App::Link`` to ``BoxA`` of the part document.

        Returns ``(assembly handle, the part document's Name)``.
        """
        part = self.document()
        # FreeCAD links across documents only when both are saved.
        self.registry.document_save(self.handle, self.path("part-linked.FCStd"))
        created = self.registry.document_create("assembly", self.path("assembly.FCStd"))
        assembly_handle = created["structured_content"]["doc"]
        assembly = self.registry.with_document(assembly_handle, lambda _h, doc: doc)
        link = assembly.addObject("App::Link", "Link")
        link.LinkedObject = part.getObject("BoxA")
        assembly.recompute()
        return assembly_handle, part.Name

    def test_should_warn_frozen_with_a_qualified_name_when_a_link_reaches_a_foreign_frozen_box(
        self,
    ):
        # Arrange
        self.recomputed_box("BoxA")
        self.freeze_on_reopen("Part::Box", "BoxA")
        assembly, part_name = self.link_from_assembly()

        # Act
        envelope = queries.query_object(self.registry, assembly, "Link")

        # Assert
        self.assertEqual(warned(envelope), [(FROZEN, [f"{part_name}#BoxA"])])

    def test_should_warn_unverified_when_a_link_reaches_a_box_of_a_tracked_document(self):
        # Arrange
        self.recomputed_box("BoxA")
        self.deferred_edit("BoxA")
        assembly, part_name = self.link_from_assembly()

        # Act
        envelope = queries.query_object(self.registry, assembly, "Link")

        # Assert
        self.assertEqual(warned(envelope), [(UNVERIFIED, [f"{part_name}#BoxA"])])

    def test_should_not_warn_when_the_linked_box_of_the_other_document_is_clean(self):
        # Arrange
        self.recomputed_box("BoxA")
        assembly, _part_name = self.link_from_assembly()

        # Act
        envelope = queries.query_object(self.registry, assembly, "Link")

        # Assert
        self.assertEqual(warned(envelope), [])


if __name__ == "__main__":
    unittest.main()
