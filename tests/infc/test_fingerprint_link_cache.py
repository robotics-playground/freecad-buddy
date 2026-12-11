"""In-FreeCAD tests for the ``App::Link`` entry cache of ``fingerprint()`` (stdlib unittest).

Run via ``FreeCADCmd tests/run_tests.py``. An ``App::Link`` builds a new shape on every read, so its
entry is keyed on the linked object's entry plus the link's input properties (AD-6). These tests
pin that a changed input rebuilds the entry, an unchanged link does not, and that the rollback
proof and the ``document_undo`` check never read the link cache.
"""

import hashlib
import os
import shutil
import tempfile
import types
import unittest
from unittest import mock

import FreeCAD as App
import Part

from freecad_buddy.contracts import massprops_equal
from freecad_buddy.usecases import confirm, result_projection, transaction
from freecad_buddy.usecases import fingerprint as fingerprint_module
from freecad_buddy.usecases.documents import DocumentRegistry
from freecad_buddy.usecases.fingerprint import fingerprint


def _rebuilt(document, **options):
    """Fingerprint ``document``; return the record and the names whose entry was built anew."""
    rebuilt = []
    real = fingerprint_module._entry

    def spy(name, shape, cached):
        entry = real(name, shape, cached)
        if cached is None or entry is not cached[1]:
            rebuilt.append(name)
        return entry

    with mock.patch.object(fingerprint_module, "_entry", spy):
        record = fingerprint(document, **options)
    return record, rebuilt


def _moved(x=0.0, y=0.0, z=0.0):
    return App.Placement(App.Vector(x, y, z), App.Rotation())


def _add_pad(document):
    """A Body holding a 10 x 10 sketch padded 5 mm, recomputed."""
    body = document.addObject("PartDesign::Body", "Body")
    sketch = body.newObject("Sketcher::SketchObject", "Profile")
    sketch.AttachmentSupport = (document.getObject("XY_Plane"), [""])
    sketch.MapMode = "FlatFace"
    corners = [(0, 0), (10, 0), (10, 10), (0, 10)]
    for index, (x, y) in enumerate(corners):
        nx, ny = corners[(index + 1) % 4]
        sketch.addGeometry(Part.LineSegment(App.Vector(x, y, 0), App.Vector(nx, ny, 0)))
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = sketch
    pad.Length = 5
    document.recompute()
    return pad


class _LinkFixture(unittest.TestCase):
    def setUp(self):
        fingerprint_module._ENTRY_CACHE.clear()
        self.document = App.newDocument("link_cache")
        self.box = self.document.addObject("Part::Box", "Box")
        self.link = self.document.addObject("App::Link", "Link")
        self.link.LinkedObject = self.box
        self.document.recompute()

    def tearDown(self):
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)
        fingerprint_module._ENTRY_CACHE.clear()


class LinkReuseTest(_LinkFixture):
    def test_Should_rebuild_no_entry_When_nothing_changed_between_two_passes(self):
        # Arrange
        first = fingerprint(self.document)

        # Act
        second, rebuilt = _rebuilt(self.document)

        # Assert
        self.assertEqual(rebuilt, [])
        self.assertEqual(second["digest"], first["digest"])

    def test_Should_equal_a_fresh_pass_When_the_link_entry_is_reused(self):
        # Arrange
        fingerprint(self.document)

        # Act
        reused = fingerprint(self.document)
        fresh = fingerprint(self.document, fresh=True)

        # Assert
        self.assertEqual(reused["digest"], fresh["digest"])
        self.assertEqual(reused["objects"], fresh["objects"])

    def test_Should_change_the_digest_When_the_link_moves_and_restore_it_When_it_moves_back(self):
        # Arrange
        original = fingerprint(self.document)["digest"]

        # Act
        self.link.Placement = _moved(x=5.0)
        self.document.recompute()
        moved = fingerprint(self.document)["digest"]
        self.link.Placement = _moved()
        self.document.recompute()
        restored = fingerprint(self.document)["digest"]

        # Assert
        self.assertNotEqual(moved, original)
        self.assertEqual(restored, original)

    def test_Should_list_the_moved_link_in_changed_When_only_the_link_moved(self):
        # Arrange
        before = fingerprint(self.document)
        self.link.Placement = _moved(x=5.0)
        self.document.recompute()

        # Act
        after = fingerprint(self.document)
        changed = result_projection.changed_objects(before, after, failed=False)

        # Assert
        self.assertEqual([entry["name"] for entry in changed], ["Link"])
        self.assertEqual(_entry_of(after, "Link")["massprops"]["com"][0], 10.0)
        self.assertEqual(_entry_of(after, "Box"), _entry_of(before, "Box"))

    def test_Should_keep_mass_properties_on_a_reused_link_entry_When_the_link_is_unchanged(self):
        # Arrange
        first = fingerprint(self.document)

        # Act
        second = fingerprint(self.document)

        # Assert
        link_entry = next(entry for entry in second["objects"] if entry["name"] == "Link")
        self.assertGreater(link_entry["massprops"]["volume"], 0.0)
        self.assertEqual(link_entry, next(e for e in first["objects"] if e["name"] == "Link"))


class LinkInputTest(_LinkFixture):
    """Each input of the link, changed alone, builds the link entry anew."""

    def _rebuild_after(self, change):
        """Apply ``change``; assert the link, not the box, is rebuilt; return both records."""
        # Arrange
        before = fingerprint(self.document)

        # Act
        change()
        self.document.recompute()
        after, rebuilt = _rebuilt(self.document)

        # Assert
        self.assertIn("Link", rebuilt)
        self.assertNotIn("Box", rebuilt)
        return before, after

    def _assert_rebuilds_and_moves(self, change):
        before, after = self._rebuild_after(change)

        self.assertNotEqual(after["digest"], before["digest"])

    def test_Should_rebuild_the_link_When_Placement_changes(self):
        self._assert_rebuilds_and_moves(lambda: setattr(self.link, "Placement", _moved(y=3.0)))

    def test_Should_rebuild_the_link_When_ElementCount_changes(self):
        self._assert_rebuilds_and_moves(lambda: setattr(self.link, "ElementCount", 2))

    def test_Should_rebuild_the_link_and_keep_the_digest_When_LinkTransform_changes_alone(self):
        # The box sits at the origin and LinkPlacement is the identity: the shape does not move.
        before, after = self._rebuild_after(lambda: setattr(self.link, "LinkTransform", True))

        self.assertEqual(after["digest"], before["digest"])

    def test_Should_rebuild_the_link_When_LinkPlacement_changes(self):
        self.link.LinkTransform = True
        self.document.recompute()

        self._assert_rebuilds_and_moves(lambda: setattr(self.link, "LinkPlacement", _moved(z=3.0)))

    def test_Should_rebuild_the_link_When_Scale_changes(self):
        self._assert_rebuilds_and_moves(lambda: setattr(self.link, "Scale", 2.0))

    def test_Should_rebuild_the_link_When_an_array_element_moves(self):
        self.link.ElementCount = 2
        self.document.recompute()
        # Two passes after ElementCount changes leave the link entry cached, so the element move
        # below meets a warm cache and only the key can tell the link to rebuild.
        fingerprint(self.document)
        fingerprint(self.document)
        _, rebuilt_idle = _rebuilt(self.document)
        self.assertNotIn("Link", rebuilt_idle)

        self._assert_rebuilds_and_moves(
            lambda: setattr(self.link.ElementList[0], "Placement", _moved(y=7.0))
        )

    def test_Should_rebuild_the_link_When_the_linked_sub_element_changes(self):
        self.link.setLink(self.box, "Face1")
        self.document.recompute()

        self._assert_rebuilds_and_moves(lambda: self.link.setLink(self.box, "Face2"))

    def test_Should_rebuild_the_link_in_the_same_pass_When_the_target_geometry_changes(self):
        # Arrange
        before = fingerprint(self.document)
        self.box.Length = 33.0
        self.document.recompute()

        # Act
        after, rebuilt = _rebuilt(self.document)

        # Assert
        self.assertIn("Link", rebuilt)
        self.assertEqual(after["objects"], fingerprint(self.document, fresh=True)["objects"])
        self.assertNotEqual(
            _entry_of(before, "Link")["brep_sha256"], _entry_of(after, "Link")["brep_sha256"]
        )


class LinkChainTest(_LinkFixture):
    def setUp(self):
        super().setUp()
        # "AChain" sorts before "Link", the object it links to.
        self.chain = self.document.addObject("App::Link", "AChain")
        self.chain.LinkedObject = self.link
        self.document.recompute()

    def test_Should_rebuild_both_links_When_the_target_of_the_chain_changes(self):
        # Arrange
        fingerprint(self.document)
        self.box.Length = 33.0
        self.document.recompute()

        # Act
        after, rebuilt = _rebuilt(self.document)

        # Assert
        self.assertEqual(sorted(rebuilt), ["AChain", "Box", "Link"])
        self.assertEqual(after["objects"], fingerprint(self.document, fresh=True)["objects"])

    def test_Should_rebuild_only_the_chain_When_only_the_chain_moves(self):
        # Arrange
        fingerprint(self.document)
        self.chain.Placement = _moved(x=40.0)
        self.document.recompute()

        # Act
        after, rebuilt = _rebuilt(self.document)

        # Assert
        self.assertEqual(rebuilt, ["AChain"])
        self.assertEqual(after["objects"], fingerprint(self.document, fresh=True)["objects"])

    def test_Should_rebuild_nothing_When_the_chain_is_unchanged(self):
        # Arrange
        fingerprint(self.document)

        # Act
        _, rebuilt = _rebuilt(self.document)

        # Assert
        self.assertEqual(rebuilt, [])


class CrossDocumentLinkTest(_LinkFixture):
    def test_Should_rebuild_the_link_every_pass_When_its_target_lives_in_another_document(self):
        # Arrange
        folder = tempfile.mkdtemp(prefix="FCB_TMP_link_cache_")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        other = App.newDocument("link_cache_other")
        outside = other.addObject("Part::Box", "Outside")
        other.recompute()
        self.document.saveAs(os.path.join(folder, "main.FCStd"))
        other.saveAs(os.path.join(folder, "other.FCStd"))
        remote = self.document.addObject("App::Link", "Remote")
        remote.LinkedObject = outside
        self.document.recompute()
        fingerprint(self.document)

        # Act
        _, first = _rebuilt(self.document)
        outside.Length = 50.0
        other.recompute()
        self.document.recompute()
        after, second = _rebuilt(self.document)

        # Assert
        self.assertIn("Remote", first)
        self.assertIn("Remote", second)
        self.assertNotIn("Link", second)
        self.assertNotIn("Remote", fingerprint_module._ENTRY_CACHE[self.document.Name])
        self.assertEqual(after["objects"], fingerprint(self.document, fresh=True)["objects"])


class ConservativePathTest(_LinkFixture):
    def test_Should_rebuild_the_link_every_pass_When_a_property_cannot_be_read(self):
        # Arrange
        fingerprint(self.document)

        # Act
        with mock.patch.object(
            fingerprint_module, "_property_content", side_effect=RuntimeError("unreadable")
        ):
            first, rebuilt_first = _rebuilt(self.document)
            _, rebuilt_second = _rebuilt(self.document)

        # Assert
        self.assertIn("Link", rebuilt_first)
        self.assertIn("Link", rebuilt_second)
        self.assertEqual(first["objects"], fingerprint(self.document, fresh=True)["objects"])

    def test_Should_rebuild_the_link_every_pass_When_its_target_has_no_entry(self):
        # Arrange
        plane = self.document.addObject("App::Plane", "Plane")
        self.link.LinkedObject = plane
        self.document.recompute()
        fingerprint(self.document)

        # Act
        _, first = _rebuilt(self.document)
        _, second = _rebuilt(self.document)

        # Assert
        self.assertIn("Link", first)
        self.assertIn("Link", second)

    def test_Should_not_key_a_link_When_it_names_a_sub_object(self):
        # Arrange
        usable = {"Body": {"brep_sha256": "0" * 64}}
        document = types.SimpleNamespace(Name="D")
        target = types.SimpleNamespace(Name="Body", Document=document)
        stub = dict(PropertiesList=[], getPropertyStatus=lambda name: [])
        names_sketch = types.SimpleNamespace(LinkedObject=(target, "Sketch."), **stub)
        names_sketch_in_list = types.SimpleNamespace(LinkedObject=(target, ["Sketch."]), **stub)
        names_face = types.SimpleNamespace(LinkedObject=(target, "Face1"), **stub)

        # Act
        keys = [
            fingerprint_module._link_key(link, document, usable)
            for link in (names_sketch, names_sketch_in_list, names_face)
        ]

        # Assert
        self.assertIsNone(keys[0])
        self.assertIsNone(keys[1])
        self.assertIsNotNone(keys[2])

    def test_Should_rebuild_the_link_When_the_sketch_it_names_changes_inside_an_unchanged_body(
        self,
    ):
        # Arrange
        import Part

        body = self.document.addObject("PartDesign::Body", "Body")
        sketch = body.newObject("Sketcher::SketchObject", "Used")
        sketch.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(10, 0, 0)))
        sketch.addGeometry(Part.LineSegment(App.Vector(10, 0, 0), App.Vector(10, 10, 0)))
        sketch.addGeometry(Part.LineSegment(App.Vector(10, 10, 0), App.Vector(0, 10, 0)))
        sketch.addGeometry(Part.LineSegment(App.Vector(0, 10, 0), App.Vector(0, 0, 0)))
        pad = body.newObject("PartDesign::Pad", "Pad")
        pad.Profile = sketch
        unused = body.newObject("Sketcher::SketchObject", "Unused")
        unused.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(5, 0, 0)))
        self.link.setLink(body, "Unused.")
        self.document.recompute()
        fingerprint(self.document)
        unused.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(0, 20, 0)))
        self.document.recompute()

        # Act
        after, rebuilt = _rebuilt(self.document)

        # Assert
        self.assertIn("Link", rebuilt)
        self.assertEqual(after["objects"], fingerprint(self.document, fresh=True)["objects"])

    def test_Should_class_only_App_Link_and_its_element_as_a_link(self):
        # Arrange
        type_ids = ["App::Link", "App::LinkElement", "Part::LinkArrayPolar", "Part::Box", ""]

        # Act
        classes = [
            fingerprint_module._is_link(types.SimpleNamespace(TypeId=type_id))
            for type_id in type_ids
        ]

        # Assert
        self.assertEqual(classes, [True, True, False, False, False])

    def test_Should_finish_with_the_fresh_record_When_the_target_of_a_link_is_removed(self):
        # Arrange
        fingerprint(self.document)
        self.document.removeObject("Box")
        self.document.recompute()

        # Act
        record = fingerprint(self.document)

        # Assert
        self.assertEqual(record["objects"], fingerprint(self.document, fresh=True)["objects"])


class LinkArrayTest(_LinkFixture):
    """``Part::LinkArray*`` marks its placement lists ``Output``; they still move the shape."""

    def test_Should_change_the_digest_When_the_datum_axis_of_a_polar_array_moves(self):
        # Arrange
        self.box.Placement = _moved(x=20.0)
        axis = self.document.addObject("App::Line", "Axis")
        array = self.document.addObject("Part::LinkArrayPolar", "Array")
        array.LinkedObject = self.box
        array.Axis = axis
        array.ShowElement = False
        self.document.recompute()
        before = fingerprint(self.document)

        # Act
        axis.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 1, 0), 90))
        self.document.recompute()
        after = fingerprint(self.document)

        # Assert
        self.assertEqual(after["objects"], fingerprint(self.document, fresh=True)["objects"])
        self.assertNotEqual(after["digest"], before["digest"])


class PlainEntryDriftTest(unittest.TestCase):
    """A compound that takes a shape in clears its TShape ``Free`` flag, which the bytes carry."""

    def setUp(self):
        fingerprint_module._ENTRY_CACHE.clear()
        self.document = App.newDocument("plain_drift")
        self.box = self.document.addObject("Part::Box", "Base")
        self.document.recompute()

    def tearDown(self):
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)
        fingerprint_module._ENTRY_CACHE.clear()

    def _add_array(self):
        array = self.document.addObject("App::Link", "BaseArray")
        array.setLink(self.box)
        array.ElementCount = 2
        self.document.recompute()

    def test_Should_equal_a_fresh_pass_When_an_array_starts_to_use_a_cached_box(self):
        # Arrange
        cached_before = fingerprint(self.document)
        fresh_before = fingerprint(self.document, fresh=True)
        self._add_array()

        # Act
        cached_after = fingerprint(self.document)
        fresh_after = fingerprint(self.document, fresh=True)

        # Assert
        self.assertEqual(cached_before["digest"], fresh_before["digest"])
        self.assertEqual(cached_after["digest"], fresh_after["digest"])
        self.assertEqual(_entry_of(cached_after, "Base"), _entry_of(fresh_after, "Base"))

    def test_Should_keep_the_box_entry_When_the_first_pass_reads_the_array(self):
        # Arrange
        self._add_array()

        # Act
        first = fingerprint(self.document)
        second = fingerprint(self.document)
        fresh = fingerprint(self.document, fresh=True)

        # Assert
        self.assertEqual(_entry_of(first, "Base"), _entry_of(fresh, "Base"))
        self.assertEqual(second["digest"], fresh["digest"])

    def test_Should_equal_a_fresh_pass_When_a_polar_array_starts_to_use_a_cached_pad(self):
        # Arrange
        _add_pad(self.document)
        cached_before = fingerprint(self.document)
        fresh_before = fingerprint(self.document, fresh=True)
        axis = self.document.addObject("App::Line", "Axis")
        array = self.document.addObject("Part::LinkArrayPolar", "PadArray")
        array.LinkedObject = self.document.getObject("Pad")
        array.Axis = axis
        array.ShowElement = False
        self.document.recompute()

        # Act
        cached_after = fingerprint(self.document)
        fresh_after = fingerprint(self.document, fresh=True)

        # Assert
        self.assertEqual(cached_before["digest"], fresh_before["digest"])
        self.assertEqual(_entry_of(cached_after, "Pad"), _entry_of(fresh_after, "Pad"))
        self.assertEqual(cached_after["digest"], fresh_after["digest"])


class SavedShapeTest(unittest.TestCase):
    """Fingerprinting takes each shape into a throwaway compound; saved geometry and element maps
    stay the same."""

    def setUp(self):
        fingerprint_module._ENTRY_CACHE.clear()
        self.folder = tempfile.mkdtemp(prefix="fcb_fp_saved_")
        self.document = App.newDocument("fp_saved")
        _add_pad(self.document)
        box = self.document.addObject("Part::Box", "Base")
        array = self.document.addObject("App::Link", "BaseArray")
        array.setLink(box)
        array.ElementCount = 2
        self.document.recompute()

    def tearDown(self):
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)
        shutil.rmtree(self.folder, ignore_errors=True)
        fingerprint_module._ENTRY_CACHE.clear()

    def _saved(self, name):
        path = os.path.join(self.folder, f"{name}.FCStd")
        self.document.saveCopy(path)
        return App.openDocument(path)

    def test_Should_save_the_same_geometry_and_element_map_When_the_document_was_fingerprinted(
        self,
    ):
        # Arrange
        plain = self._saved("plain")
        maps_before = _element_maps(self.document)

        # Act
        fingerprint(self.document, fresh=True)
        fingerprinted = self._saved("fingerprinted")

        # Assert
        self.assertTrue(maps_before["Pad"])
        self.assertEqual(_element_maps(self.document), maps_before)
        self.assertEqual(_element_maps(fingerprinted), _element_maps(plain))
        self.assertEqual(_geometry(fingerprinted), _geometry(plain))
        self.assertEqual(
            sorted(_geometry(plain)),
            ["Base", "BaseArray", "BaseArray_i0", "BaseArray_i1", "Body", "Pad", "Profile"],
        )

    def test_Should_leave_every_object_state_and_the_undo_count_When_the_document_is_fingerprinted(
        self,
    ):
        # Arrange
        states_before = {obj.Name: list(obj.State) for obj in self.document.Objects}
        undo_count_before = self.document.UndoCount

        # Act
        fingerprint(self.document, fresh=True)

        # Assert
        self.assertEqual(
            {obj.Name: list(obj.State) for obj in self.document.Objects}, states_before
        )
        self.assertEqual(self.document.UndoCount, undo_count_before)

    def test_Should_fingerprint_equal_on_mass_properties_When_a_fingerprinted_document_reopens(
        self,
    ):
        # Arrange
        before = fingerprint(self.document, fresh=True)

        # Act
        reopened = self._saved("reopened")

        # Assert
        self.assertTrue(massprops_equal(fingerprint(reopened, fresh=True), before))


class BypassTest(_LinkFixture):
    def _poison_link_entry(self):
        """Replace the cached link entry, key kept, with one that matches no real shape."""
        fingerprint(self.document)
        key, entry = fingerprint_module._ENTRY_CACHE[self.document.Name]["Link"]
        poisoned = dict(entry, brep_sha256="0" * 64)
        fingerprint_module._ENTRY_CACHE[self.document.Name]["Link"] = (key, poisoned)
        return poisoned

    def test_Should_serve_the_poisoned_entry_When_the_link_cache_is_read(self):
        # Arrange
        poisoned = self._poison_link_entry()

        # Act
        record = fingerprint(self.document)

        # Assert
        self.assertIn(poisoned, record["objects"])

    def test_Should_ignore_the_poisoned_entry_When_fresh_or_link_cache_is_off(self):
        # Arrange
        poisoned = self._poison_link_entry()
        expected = fingerprint(self.document, fresh=True)["digest"]
        self._poison_link_entry()

        # Act
        fresh = fingerprint(self.document, fresh=True)
        self._poison_link_entry()
        no_link_cache = fingerprint(self.document, link_cache=False)

        # Assert
        self.assertNotIn(poisoned, fresh["objects"])
        self.assertEqual(fresh["digest"], expected)
        self.assertEqual(no_link_cache["digest"], expected)

    def test_Should_still_reuse_plain_entries_When_link_cache_is_off(self):
        # Arrange
        fingerprint(self.document)

        # Act
        _, rebuilt = _rebuilt(self.document, link_cache=False)

        # Assert
        self.assertEqual(rebuilt, ["Link"])

    def test_Should_prove_the_rollback_on_fresh_entries_When_the_link_cache_is_poisoned(self):
        # Arrange
        expected = fingerprint(self.document, fresh=True)
        self._poison_link_entry()

        # Act
        _, proof, record = transaction._prove_rollback(
            self.document, expected, snapshot_path="", undo_enabled=True
        )

        # Assert
        self.assertEqual(proof, "rolled_back_verified")
        self.assertEqual(record["digest"], expected["digest"])


class UndoCheckTest(unittest.TestCase):
    def setUp(self):
        fingerprint_module._ENTRY_CACHE.clear()
        self._posture = confirm.set_auto_approve(True)
        self.registry = DocumentRegistry()
        created = self.registry.document_create("link_undo")
        self.handle = created["structured_content"]["doc"]
        self.document = self.registry.with_document(self.handle, lambda h, d: d)
        self.box = self.document.addObject("Part::Box", "Box")
        link = self.document.addObject("App::Link", "Link")
        link.LinkedObject = self.box
        self.document.recompute()

    def tearDown(self):
        confirm.set_auto_approve(self._posture)
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)
        fingerprint_module._ENTRY_CACHE.clear()

    def test_Should_report_the_true_digest_before_the_undo_When_the_link_cache_is_poisoned(self):
        # Arrange
        def resize(document):
            document.getObject("Box").Length = 50.0
            return ["Box"]

        document, _ = transaction.run_mutation(self.document, self.handle, "resize box", resize)
        self.registry.rebind(self.handle, document)
        true_digest = fingerprint(document, fresh=True)["digest"]
        fingerprint(document)
        key, entry = fingerprint_module._ENTRY_CACHE[document.Name]["Link"]
        fingerprint_module._ENTRY_CACHE[document.Name]["Link"] = (
            key,
            dict(entry, brep_sha256="0" * 64),
        )

        # Act
        structured = self.registry.document_undo(doc=self.handle)["structured_content"]

        # Assert
        self.assertEqual(structured["fingerprint_before"], true_digest)

    def test_Should_bypass_the_link_cache_in_both_fingerprints_When_a_document_is_undone(self):
        # Arrange
        def relabel(document):
            document.getObject("Box").Label = "Renamed"
            return ["Box"]

        document, _ = transaction.run_mutation(self.document, self.handle, "relabel", relabel)
        self.registry.rebind(self.handle, document)
        link_cache_flags = []
        real = fingerprint_module.fingerprint

        def spy(target, fresh=False, link_cache=True):
            link_cache_flags.append(link_cache)
            return real(target, fresh, link_cache)

        # Act
        with mock.patch.object(fingerprint_module, "fingerprint", spy):
            self.registry.document_undo(doc=self.handle)

        # Assert
        self.assertEqual(link_cache_flags, [False, False])


class LinkFreeDigestTest(unittest.TestCase):
    def tearDown(self):
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)
        fingerprint_module._ENTRY_CACHE.clear()

    def test_Should_keep_the_digest_format_When_the_document_has_no_link(self):
        # Arrange
        fingerprint_module._ENTRY_CACHE.clear()
        document = App.newDocument("link_free")
        box = document.addObject("Part::Box", "Box")
        cylinder = document.addObject("Part::Cylinder", "Cylinder")
        cut = document.addObject("Part::Cut", "Cut")
        cut.Base, cut.Tool = box, cylinder
        document.recompute()
        material = repr(
            [
                (
                    obj.Name,
                    hashlib.sha256(fingerprint_module._serialize(obj.Shape)).hexdigest(),
                    fingerprint_module._massprops(obj.Shape),
                )
                for obj in sorted(document.Objects, key=lambda o: o.Name)
            ]
        ).encode("utf-8")

        # Act
        record = fingerprint(document)

        # Assert
        self.assertEqual(record["digest"], hashlib.sha256(material).hexdigest())
        self.assertEqual([entry["name"] for entry in record["objects"]], ["Box", "Cut", "Cylinder"])


def _entry_of(record, name):
    return next(entry for entry in record["objects"] if entry["name"] == name)


def _shaped_objects(document):
    """The objects ``fingerprint`` hashes with a non-null shape, by name."""
    shaped = {}
    for obj in document.Objects:
        shape = getattr(obj, "Shape", None)
        if shape is not None and not shape.isNull() and not fingerprint_module._is_datum(obj):
            shaped[obj.Name] = shape
    return shaped


def _element_maps(document):
    return {name: shape.ElementMap for name, shape in _shaped_objects(document).items()}


def _geometry(document):
    """Mass properties and vertex points of each shape: geometry, not the bytes it is saved as."""
    return {
        name: (fingerprint_module._massprops(shape), [tuple(v.Point) for v in shape.Vertexes])
        for name, shape in _shaped_objects(document).items()
    }


if __name__ == "__main__":
    unittest.main()
