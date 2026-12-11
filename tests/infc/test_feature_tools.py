"""In-FreeCAD tests for the ten ``feature_*`` tools (stdlib unittest).

Run via ``FreeCADCmd tests/run_tests.py``. Covers a pad, pocket, revolve, hole, fillet, chamfer,
pattern, mirror, datum and parameter edit each reaching a valid solid, the ``Midplane`` symmetric
path, the dynamically re-populated hole enumerations, the dress-up silent-drop rejection, every
pre-bracket validation, and a forced snapshot restore proving the registry was rebound.

Expected values are analytic — hand-computed prism, cylinder and Pappus volumes — never captured
from ``verify_shape`` or any tool under test.
"""

import glob
import math
import os
import unittest

import FreeCAD as App
import Part
import Sketcher

from freecad_buddy.usecases import confirm, features, fingerprint, shim, tnp_guard, transaction
from freecad_buddy.usecases.documents import DocumentRegistry, ValidationError, temp_dir
from infc.rollback_plant import abort_proof_mismatch, abort_restores_nothing

# Snapshots live in the session workdir, not the OS temp directory (AD-25). Globbing the OS temp
# directory here would now match nothing and this leak check would pass without measuring.
_SNAPSHOT_GLOB = os.path.join(temp_dir(), "FCB_TMP_snap_*")

# Fixture solids, all axis-aligned with their minimum corner at the origin so a sketch placed at
# a known Z lands on a known face.
PLATE_L = 40.0
PLATE_W = 40.0
PLATE_H = 10.0
PLATE_VOLUME = PLATE_L * PLATE_W * PLATE_H

BLOCK_L = 10.0
BLOCK_W = 20.0
BLOCK_H = 30.0
BLOCK_VOLUME = BLOCK_L * BLOCK_W * BLOCK_H

CYL_R = 5.0
CYL_H = 20.0
CYL_VOLUME = math.pi * CYL_R**2 * CYL_H

# A PartDesign Hole drills an angled point by default, so a blind hole removes its cylindrical
# depth plus the cone the drill tip leaves beyond it. The cone's height follows from the
# included point angle: a d=2r bore at an included angle A tapers over r / tan(A/2).
DRILL_POINT_ANGLE = 118.0


def blind_hole_volume(radius, depth):
    """The material a blind hole of this radius and dimensioned depth removes.

    The dimensioned depth measures the full-diameter bore; the angled drill point adds a cone
    of height ``radius / tan(angle / 2)`` below it.
    """
    cone_height = radius / math.tan(math.radians(DRILL_POINT_ANGLE / 2.0))
    return math.pi * radius**2 * depth + math.pi * radius**2 * cone_height / 3.0


def _snapshot_leftovers():
    """Every reserved-prefix snapshot directory currently on disk."""
    return sorted(glob.glob(_SNAPSHOT_GLOB))


def mm(value):
    return {"value": value, "unit": "mm"}


def deg(value):
    return {"value": value, "unit": "deg"}


def sub(obj, mapped):
    """A ``mapped_name`` selector naming one subelement of an object."""
    return {"kind": "mapped_name", "object": obj, "mapped_name": mapped}


def whole(obj):
    """A ``mapped_name`` selector naming a whole object, as datum links are spelled."""
    return {"kind": "mapped_name", "object": obj}


class _FeatureFixture(unittest.TestCase):
    """A registry holding one document, with helpers for building PartDesign fixtures."""

    def setUp(self):
        for path in _snapshot_leftovers():
            for name in os.listdir(path):
                os.remove(os.path.join(path, name))
            os.rmdir(path)
        # These tests call the use cases directly, with no host to read the operator flag, so the
        # posture is set here. The gate itself is covered in test_confirm_gate.py.
        self._posture = confirm.set_auto_approve(True)
        self.registry = DocumentRegistry()
        created = self.registry.document_create("feature_tools")
        self.handle = created["structured_content"]["doc"]

    def tearDown(self):
        confirm.set_auto_approve(self._posture)
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)

    def document(self):
        return self.registry.with_document(self.handle, lambda h, d: d)

    def empty_body(self, name="Body"):
        """Add an empty Body; its Tip stays unset until a solid feature is added."""
        document = self.document()
        body = document.addObject("PartDesign::Body", name)
        document.recompute()
        return body

    def body_over(self, solid, name="Body"):
        """Add a Body wrapping an existing solid, returning ``(body, in_body_base_name)``.

        ``Body.BaseFeature`` reports the external object, while the object the Body actually owns
        and dresses up is the ``PartDesign::FeatureBase`` wrapper its Tip names.
        """
        document = self.document()
        body = document.addObject("PartDesign::Body", name)
        body.BaseFeature = solid
        document.recompute()
        return body, body.Tip.Name

    def block(self):
        """A 10x20x30 block wrapped in a Body."""
        document = self.document()
        box = document.addObject("Part::Box", "Box")
        box.Length, box.Width, box.Height = BLOCK_L, BLOCK_W, BLOCK_H
        document.recompute()
        return self.body_over(box)

    def plate(self):
        """A 40x40x10 plate wrapped in a Body."""
        document = self.document()
        box = document.addObject("Part::Box", "Plate")
        box.Length, box.Width, box.Height = PLATE_L, PLATE_W, PLATE_H
        document.recompute()
        return self.body_over(box)

    def cylinder(self):
        """An r=5 h=20 cylinder wrapped in a Body."""
        document = self.document()
        cyl = document.addObject("Part::Cylinder", "Cyl")
        cyl.Radius, cyl.Height = CYL_R, CYL_H
        document.recompute()
        return self.body_over(cyl)

    def _sketch(self, body, name, z, rotation=None):
        """Add a fully constrained-ready sketch to ``body`` at height ``z``."""
        document = self.document()
        sketch = document.addObject("Sketcher::SketchObject", name)
        body.addObject(sketch)
        sketch.Placement = App.Placement(
            App.Vector(0, 0, z), rotation if rotation is not None else App.Rotation()
        )
        return sketch

    def circle_sketch(self, body, name, centre, radius, z=0.0, rotation=None):
        """A sketch holding one fully constrained circle."""
        sketch = self._sketch(body, name, z, rotation)
        sketch.addGeometry(
            Part.Circle(App.Vector(centre[0], centre[1], 0), App.Vector(0, 0, 1), radius), False
        )
        sketch.addConstraint(Sketcher.Constraint("Radius", 0, radius))
        sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, 0, 3, centre[0]))
        sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, 0, 3, centre[1]))
        self.document().recompute()
        self.assertTrue(sketch.FullyConstrained, f"{name} is not fully constrained")
        return sketch

    def rect_sketch(self, body, name, x0, y0, width, height, z=0.0, rotation=None):
        """A sketch holding one fully constrained axis-aligned rectangle."""
        sketch = self._sketch(body, name, z, rotation)
        corners = [
            (x0, y0),
            (x0 + width, y0),
            (x0 + width, y0 + height),
            (x0, y0 + height),
        ]
        for index in range(4):
            start = corners[index]
            end = corners[(index + 1) % 4]
            sketch.addGeometry(Part.LineSegment(App.Vector(*start, 0), App.Vector(*end, 0)), False)
        for index in range(4):
            sketch.addConstraint(Sketcher.Constraint("Coincident", index, 2, (index + 1) % 4, 1))
        for index in (0, 2):
            sketch.addConstraint(Sketcher.Constraint("Horizontal", index))
        for index in (1, 3):
            sketch.addConstraint(Sketcher.Constraint("Vertical", index))
        sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, 0, 1, x0))
        sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, 0, 1, y0))
        sketch.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, width))
        sketch.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, height))
        self.document().recompute()
        self.assertTrue(sketch.FullyConstrained, f"{name} is not fully constrained")
        return sketch

    def loose_rect_sketch(self, body, name, width, height):
        """A closed rectangle held only by its corner and orientation constraints.

        Its position and both side lengths stay free, so the solver reports four degrees of
        freedom.
        """
        sketch = self._sketch(body, name, 0.0)
        corners = [(0.0, 0.0), (width, 0.0), (width, height), (0.0, height)]
        for index in range(4):
            start = corners[index]
            end = corners[(index + 1) % 4]
            sketch.addGeometry(Part.LineSegment(App.Vector(*start, 0), App.Vector(*end, 0)), False)
        for index in range(4):
            sketch.addConstraint(Sketcher.Constraint("Coincident", index, 2, (index + 1) % 4, 1))
        for index in (0, 2):
            sketch.addConstraint(Sketcher.Constraint("Horizontal", index))
        for index in (1, 3):
            sketch.addConstraint(Sketcher.Constraint("Vertical", index))
        self.document().recompute()
        sketch.solve()
        self.assertEqual(sketch.DoF, 4, f"{name} does not carry four degrees of freedom")
        return sketch

    def filleted_pad(self):
        """A 20x30x10 pad whose top front edge carries an r=8 fillet; the fillet is the Tip.

        Returns the fillet's edge name on the pad. An r=8 fillet needs the pad to stay taller
        than 8 mm, so shortening the pad to 5 mm leaves the fillet unbuildable.
        """
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)
        self.assert_ok(
            features.feature_pad(
                self.registry,
                doc=self.handle,
                body="Body",
                profile="Profile",
                name="Pad",
                length=mm(10.0),
            )
        )
        shape = self.document().getObject("Pad").Shape
        edge = next(
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if all(abs(v.Point.z - 10.0) < 1e-9 and abs(v.Point.y) < 1e-9 for v in e.Vertexes)
        )
        self.assert_ok(
            features.feature_fillet(
                self.registry,
                doc=self.handle,
                body="Body",
                base="Pad",
                name="Fillet",
                edges=[sub("Pad", edge)],
                radius=mm(8.0),
            )
        )
        self.assertEqual(self.document().getObject("Body").Tip.Name, "Fillet")
        return edge

    def assert_ok(self, envelope):
        """Assert the envelope committed, returning its ``shape_summary``."""
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        block = envelope["structured_content"]["mutation"]
        self.assertFalse(block["rolled_back"])
        self.assertTrue(block["post_verify"]["passed"])
        state = envelope["structured_content"]["feature_state"]
        self.assertTrue(state["readable"], state)
        self.assertTrue(state["shape_summary"]["is_valid"])
        return state

    def assert_volume(self, envelope, expected, places=4):
        """Assert the created feature's solid has the hand-derived volume."""
        state = self.assert_ok(envelope)
        self.assertAlmostEqual(state["shape_summary"]["volume"], expected, places=places)
        return state

    def assert_rejected_pre_bracket(self, probe, call, *args, **kwargs):
        """Assert ``call`` raises ``ValidationError`` without opening the mutation bracket.

        The I/O matrix requires ``INVALID_INPUT`` pre-bracket: the document untouched and no
        snapshot written. Unchanged state alone would not discriminate — validation moved back
        inside the bracket leaves the document unchanged too, because the rollback restores it.
        The snapshot does discriminate: ``run_mutation`` mints one before it opens its
        transaction, so a snapshot path handed out at all proves the bracket ran.

        :param probe: reads the state the call must not change; compared before and after.
        :returns: the refusal message.
        """
        before = probe()
        real_snapshot_path = transaction.temp_snapshot_path
        minted = []

        def counting_snapshot_path(doc):
            minted.append(doc)
            return real_snapshot_path(doc)

        transaction.temp_snapshot_path = counting_snapshot_path
        try:
            with self.assertRaises(ValidationError) as caught:
                call(*args, **kwargs)
        finally:
            transaction.temp_snapshot_path = real_snapshot_path

        self.assertEqual(minted, [], "the mutation bracket opened and wrote a snapshot")
        self.assertEqual(probe(), before)
        self.assertEqual(_snapshot_leftovers(), [])
        return str(caught.exception)

    def object_count(self):
        return len(self.document().Objects)


class PadTest(_FeatureFixture):
    def test_a_pad_adds_its_prism_and_advances_the_body_tip(self):
        # An 8x16 profile padded 5 mm adds 8*16*5 = 640 mm^3 to an empty Body.
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="TopPad",
            length=mm(5.0),
        )

        state = self.assert_volume(envelope, 8.0 * 16.0 * 5.0)
        self.assertEqual(state["feature"], "TopPad")
        self.assertTrue(state["is_tip"])
        self.assertEqual(self.document().getObject("Body").Tip.Name, "TopPad")

    def test_a_symmetric_pad_straddles_the_profile_plane_without_changing_its_volume(self):
        # Midplane moves material, not volume: 8*16*12 either way, spanning -6..+6 in Z.
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="MidPad",
            length=mm(12.0),
            midplane=True,
        )

        self.assert_volume(envelope, 8.0 * 16.0 * 12.0)
        shape = self.document().getObject("MidPad").Shape
        self.assertAlmostEqual(shape.BoundBox.ZMin, -6.0, places=6)
        self.assertAlmostEqual(shape.BoundBox.ZMax, 6.0, places=6)

    def test_a_one_sided_pad_starts_at_the_profile_plane(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="OneSide",
            length=mm(12.0),
        )

        self.assert_volume(envelope, 8.0 * 16.0 * 12.0)
        shape = self.document().getObject("OneSide").Shape
        self.assertAlmostEqual(shape.BoundBox.ZMin, 0.0, places=6)
        self.assertAlmostEqual(shape.BoundBox.ZMax, 12.0, places=6)

    def test_a_length_driven_pad_without_a_length_is_rejected_before_the_bracket(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="NoLength",
            up_to="Length",
        )

    def test_a_pad_with_no_length_field_at_all_is_rejected_before_the_bracket(self):
        # up_to defaults to Length, so an omitted up_to is still length-driven.
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="NoLength",
        )

    def test_a_pocket_only_extrude_type_is_rejected_for_a_pad(self):
        # ThroughAll is a Pocket value; the Pad enumeration carries UpToLast at that position,
        # which is why the value is checked against the live enum rather than an index.
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Through",
            up_to="ThroughAll",
        )

    def test_an_unknown_body_is_rejected_before_the_bracket(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="NoSuchBody",
            profile="Profile",
            name="Pad",
            length=mm(5.0),
        )

    def test_a_body_name_that_is_not_a_body_is_rejected_before_the_bracket(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Profile",
            profile="Profile",
            name="Pad",
            length=mm(5.0),
        )

    def test_a_name_already_in_use_is_rejected_before_the_bracket(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Profile",
            length=mm(5.0),
        )

    def test_a_length_in_degrees_is_rejected_before_the_bracket(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Pad",
            length=deg(5.0),
        )

    def test_a_second_length_runs_a_second_side_opposite_the_first(self):
        # A 20x30 profile padded 10 mm one way and 4 mm the other spans 14 mm: 20*30*14 = 8400.
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="TwoSided",
            length=mm(10.0),
            second_length=mm(4.0),
        )

        self.assert_volume(envelope, 20.0 * 30.0 * 14.0)
        pad = self.document().getObject("TwoSided")
        self.assertEqual(pad.SideType, "Two sides")
        self.assertEqual(pad.Type2, "Length")
        self.assertAlmostEqual(pad.Length2.Value, 4.0, places=6)
        self.assertAlmostEqual(pad.Shape.BoundBox.ZMin, -4.0, places=6)
        self.assertAlmostEqual(pad.Shape.BoundBox.ZMax, 10.0, places=6)

    def test_a_second_length_with_midplane_is_rejected_before_the_bracket(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)

        message = self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Both",
            length=mm(10.0),
            second_length=mm(4.0),
            midplane=True,
        )

        self.assertIn("second_length", message)
        self.assertIn("midplane", message)

    def test_the_retired_two_lengths_type_is_refused_naming_second_length(self):
        # FreeCAD 1.1 keeps TwoLengths only as the "?TwoLengths" tombstone in the enumeration.
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)

        message = self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Retired",
            length=mm(10.0),
            second_length=mm(4.0),
            up_to="TwoLengths",
        )

        self.assertIn("second_length", message)

    def test_the_tombstone_spelling_of_two_lengths_is_refused_naming_second_length(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)

        message = self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pad,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Retired",
            length=mm(10.0),
            up_to="?TwoLengths",
        )

        self.assertIn("second_length", message)

    def test_a_loose_sketch_elsewhere_in_the_body_does_not_fail_the_pad(self):
        # The Body is touched, and its OutList holds every member; only the pad's own profile
        # is graded.
        body = self.empty_body()
        self.loose_rect_sketch(body, "Unrelated", 5.0, 5.0)
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Pad",
            length=mm(10.0),
        )

        self.assert_volume(envelope, 20.0 * 30.0 * 10.0)

    def test_a_pad_on_an_under_constrained_profile_fails_and_rolls_back(self):
        body = self.empty_body()
        self.loose_rect_sketch(body, "Sketch", 20.0, 30.0)
        before = self.object_count()

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Sketch",
            name="LoosePad",
            length=mm(10.0),
        )

        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertFalse(block["post_verify"]["fully_constrained"])
        self.assertIn("verify_sketch failed on Sketch (dof=4)", block["post_verify"]["explanation"])
        self.assertIsNone(self.document().getObject("LoosePad"))
        self.assertEqual(self.object_count(), before)

    def test_Should_hide_the_profile_and_show_the_pad_When_a_pad_commits_and_show_it_on_undo(self):
        # Arrange
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)

        # Act
        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Pad",
            length=mm(10.0),
        )
        document = self.document()
        hidden = document.getObject("Profile").Visibility
        pad_visible = document.getObject("Pad").Visibility
        self.registry.document_undo(doc=self.handle)
        shown = self.document().getObject("Profile").Visibility

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertFalse(hidden)
        self.assertTrue(pad_visible)
        self.assertTrue(shown)

    def test_Should_keep_the_profile_visible_When_a_pad_fails_and_rolls_back(self):
        # Arrange
        body = self.empty_body()
        self.loose_rect_sketch(body, "Sketch", 20.0, 30.0)

        # Act
        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Sketch",
            name="LoosePad",
            length=mm(10.0),
        )
        visible = self.document().getObject("Sketch").Visibility

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertTrue(visible)


class PocketTest(_FeatureFixture):
    def test_Should_hide_the_profile_When_a_pocket_commits(self):
        # Arrange
        body, _ = self.block()
        self.rect_sketch(body, "Cut", 2.0, 4.0, 6.0, 12.0, z=BLOCK_H)

        # Act
        envelope = features.feature_pocket(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Cut",
            name="Recess",
            length=mm(5.0),
        )
        document = self.document()

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertFalse(document.getObject("Cut").Visibility)
        self.assertTrue(document.getObject("Recess").Visibility)

    def test_a_pocket_removes_its_prism_from_the_body(self):
        # A 6x12 profile pocketed 5 mm into the top face removes 6*12*5 = 360 mm^3.
        body, _ = self.block()
        self.rect_sketch(body, "Cut", 2.0, 4.0, 6.0, 12.0, z=BLOCK_H)

        envelope = features.feature_pocket(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Cut",
            name="Recess",
            length=mm(5.0),
        )

        self.assert_volume(envelope, BLOCK_VOLUME - 6.0 * 12.0 * 5.0)

    def test_a_through_all_pocket_cuts_the_whole_body(self):
        # A d=6 circular profile cut through the 30 mm Z extent removes pi*3^2*30.
        body, _ = self.block()
        self.circle_sketch(body, "Bore", (5.0, 10.0), 3.0, z=BLOCK_H)

        envelope = features.feature_pocket(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Bore",
            name="ThroughCut",
            up_to="ThroughAll",
        )

        state = self.assert_volume(envelope, BLOCK_VOLUME - math.pi * 9.0 * BLOCK_H)
        self.assertEqual(state["shape_summary"]["solid_count"], 1)

    def test_a_pad_only_extrude_type_is_rejected_for_a_pocket(self):
        body, _ = self.block()
        self.circle_sketch(body, "Bore", (5.0, 10.0), 3.0, z=BLOCK_H)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pocket,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Bore",
            name="Bad",
            up_to="UpToLast",
        )


class RevolveTest(_FeatureFixture):
    def test_Should_hide_the_profile_When_a_revolve_commits(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(
            body, "Ring", (20.0, 0.0), 6.0, rotation=App.Rotation(App.Vector(1, 0, 0), 90)
        )

        # Act
        envelope = features.feature_revolve(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Ring",
            name="Torus",
            axis=sub("Ring", "V_Axis"),
            angle=deg(360.0),
        )
        document = self.document()

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertFalse(document.getObject("Ring").Visibility)
        self.assertTrue(document.getObject("Torus").Visibility)

    def test_a_full_revolve_about_a_sketch_axis_sweeps_the_pappus_volume(self):
        # Pappus: a circle of radius 6 whose centre is 20 from the axis sweeps
        # 2*pi*20 * pi*6^2 = 14212.2303 mm^3 in a full turn.
        body = self.empty_body()
        self.circle_sketch(
            body,
            "Ring",
            (20.0, 0.0),
            6.0,
            rotation=App.Rotation(App.Vector(1, 0, 0), 90),
        )

        envelope = features.feature_revolve(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Ring",
            name="Torus",
            axis=sub("Ring", "V_Axis"),
            angle=deg(360.0),
        )

        self.assert_volume(envelope, 2 * math.pi * 20.0 * math.pi * 36.0, places=3)

    def test_a_half_revolve_sweeps_half_the_full_turn_volume(self):
        # The angle is applied in degrees: App::PropertyAngle reads degrees, unlike the
        # Sketcher datum API which reads radians.
        body = self.empty_body()
        self.circle_sketch(
            body,
            "Ring",
            (20.0, 0.0),
            6.0,
            rotation=App.Rotation(App.Vector(1, 0, 0), 90),
        )

        envelope = features.feature_revolve(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Ring",
            name="HalfTorus",
            axis=sub("Ring", "V_Axis"),
            angle=deg(180.0),
        )

        self.assert_volume(envelope, math.pi * 20.0 * math.pi * 36.0, places=3)

    def test_the_revolution_axis_is_driven_only_by_reference_axis(self):
        # Base and Axis are read-only and computed during execute; only ReferenceAxis is set.
        body = self.empty_body()
        self.circle_sketch(
            body,
            "Ring",
            (20.0, 0.0),
            6.0,
            rotation=App.Rotation(App.Vector(1, 0, 0), 90),
        )

        features.feature_revolve(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Ring",
            name="Torus",
            axis=sub("Ring", "V_Axis"),
            angle=deg(360.0),
        )

        feature = self.document().getObject("Torus")
        target, subelements = feature.ReferenceAxis
        self.assertEqual(target.Name, "Ring")
        self.assertEqual(list(subelements), ["V_Axis"])

    def test_an_axis_subelement_outside_the_sketch_axes_is_rejected_before_the_bracket(self):
        body = self.empty_body()
        self.circle_sketch(
            body,
            "Ring",
            (20.0, 0.0),
            6.0,
            rotation=App.Rotation(App.Vector(1, 0, 0), 90),
        )

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_revolve,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Ring",
            name="Bad",
            axis=sub("Ring", "Z_Axis"),
            angle=deg(90.0),
        )

    def test_an_angle_in_millimetres_is_rejected_before_the_bracket(self):
        body = self.empty_body()
        self.circle_sketch(
            body,
            "Ring",
            (20.0, 0.0),
            6.0,
            rotation=App.Rotation(App.Vector(1, 0, 0), 90),
        )

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_revolve,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Ring",
            name="Bad",
            axis=sub("Ring", "V_Axis"),
            angle=mm(90.0),
        )


class HoleTest(_FeatureFixture):
    def test_Should_hide_the_profile_When_a_hole_commits(self):
        # Arrange
        body, _ = self.block()
        self.circle_sketch(body, "Centre", (5.0, 10.0), 3.0, z=BLOCK_H)

        # Act
        envelope = features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bore",
            diameter=mm(6.0),
            depth_type="ThroughAll",
        )
        document = self.document()

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertFalse(document.getObject("Centre").Visibility)
        self.assertTrue(document.getObject("Bore").Visibility)

    def test_a_through_hole_removes_its_bore_from_the_body(self):
        # A d=6 hole through the 30 mm Z extent removes pi*3^2*30 = 848.2300 mm^3.
        body, _ = self.block()
        self.circle_sketch(body, "Centre", (5.0, 10.0), 3.0, z=BLOCK_H)

        envelope = features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bore",
            diameter=mm(6.0),
            depth_type="ThroughAll",
        )

        state = self.assert_volume(envelope, BLOCK_VOLUME - math.pi * 9.0 * BLOCK_H)
        self.assertEqual(state["shape_summary"]["solid_count"], 1)

    def test_a_blind_hole_stops_at_its_dimensioned_depth_plus_the_drill_point(self):
        # A d=4 hole 8 mm deep removes the 8 mm bore plus the 118-degree drill-point cone,
        # and leaves the far end of the cylinder intact.
        body, _ = self.cylinder()
        self.circle_sketch(body, "Centre", (0.0, 0.0), 2.0, z=CYL_H)

        envelope = features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Blind",
            diameter=mm(4.0),
            depth=mm(8.0),
        )

        state = self.assert_volume(envelope, CYL_VOLUME - blind_hole_volume(2.0, 8.0), places=3)
        self.assertEqual(state["shape_summary"]["solid_count"], 1)
        # Blind means the bore does not reach the far face: the solid keeps its full extent.
        self.assertAlmostEqual(state["shape_summary"]["bbox"][2], CYL_H, places=6)

    def test_depth_type_up_to_first_is_rejected_because_the_source_comments_it_out(self):
        # DepthTypeEnums is {"Dimension", "ThroughAll"}; UpToFirst is commented out in the
        # source, so it must never reach the property.
        body, _ = self.block()
        self.circle_sketch(body, "Centre", (5.0, 10.0), 3.0, z=BLOCK_H)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_hole,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bad",
            diameter=mm(6.0),
            depth=mm(5.0),
            depth_type="UpToFirst",
        )

    def test_a_dimensioned_hole_without_a_depth_is_rejected_before_the_bracket(self):
        body, _ = self.block()
        self.circle_sketch(body, "Centre", (5.0, 10.0), 3.0, z=BLOCK_H)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_hole,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bad",
            diameter=mm(6.0),
        )

    def test_a_cut_type_outside_the_unthreaded_enum_is_rejected_before_the_bracket(self):
        # With no thread type the cut-type enumeration is the four-member "None" profile, so a
        # metric-screw cut type is not reachable.
        body, _ = self.block()
        self.circle_sketch(body, "Centre", (5.0, 10.0), 3.0, z=BLOCK_H)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_hole,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bad",
            diameter=mm(6.0),
            depth=mm(5.0),
            cut_type="ISO 4762",
        )

    def test_the_same_cut_type_becomes_legal_once_its_thread_type_is_set(self):
        # FeatureHole::onChanged re-populates HoleCutType on every ThreadType write, so the
        # tool sets the thread type first and reads the enumeration back before assigning.
        body, _ = self.block()
        self.circle_sketch(body, "Centre", (5.0, 10.0), 3.0, z=BLOCK_H)

        envelope = features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Threaded",
            depth=mm(20.0),
            thread_type="ISOMetricProfile",
            cut_type="ISO 4762",
        )

        self.assert_ok(envelope)
        feature = self.document().getObject("Threaded")
        self.assertEqual(feature.ThreadType, "ISOMetricProfile")
        self.assertEqual(feature.HoleCutType, "ISO 4762")

    def test_diameter_is_rejected_for_a_threaded_hole(self):
        # A threaded hole is sized from its ThreadSize table entry: assigning Diameter succeeds
        # and the value persists, but the geometry ignores it (measured on FreeCAD 1.1.1 —
        # ThreadType=ISOMetricProfile with Diameter=6.0 still bores ThreadSize M1x0.25). Silently
        # accepting the diameter would report a hole the model does not have.
        body, _ = self.block()
        self.circle_sketch(body, "Centre", (5.0, 10.0), 3.0, z=BLOCK_H)

        with self.assertRaises(ValidationError) as caught:
            features.feature_hole(
                self.registry,
                doc=self.handle,
                body="Body",
                profile="Centre",
                name="Threaded",
                diameter=mm(6.0),
                depth=mm(20.0),
                thread_type="ISOMetricProfile",
            )
        self.assertIn("ThreadSize", str(caught.exception))
        self.assertIsNone(self.document().getObject("Threaded"), "rejected before the bracket")

    def test_a_thread_type_outside_the_build_enum_is_rejected_before_the_bracket(self):
        body, _ = self.block()
        self.circle_sketch(body, "Centre", (5.0, 10.0), 3.0, z=BLOCK_H)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_hole,
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bad",
            diameter=mm(6.0),
            depth=mm(5.0),
            thread_type="NotAThreadStandard",
        )


class DressUpDropTest(_FeatureFixture):
    """The silent edge-drop is the sharpest trap in the dress-up path.

    ``DressUp::getContinuousEdges`` erases any requested edge without exactly two adjacent faces
    and any whose faces meet above C0. It returns nothing, logs a warning, and the feature still
    reports ``Up-to-date`` with a valid shape — so a committed dress-up would silently ignore
    part of the user's selection.
    """

    def _cylinder_body(self):
        body, base = self.cylinder()
        shape = self.document().getObject(base).Shape
        # The cylinder's seam edge is the one with a single adjacent face; the two circular
        # edges each have two. Located by measurement rather than by assuming an index.
        seam = [
            f"Edge{i}"
            for i, edge in enumerate(shape.Edges, 1)
            if len(shape.ancestorsOfType(edge, Part.Face)) != 2
        ]
        keepers = [
            f"Edge{i}"
            for i, edge in enumerate(shape.Edges, 1)
            if len(shape.ancestorsOfType(edge, Part.Face)) == 2
        ]
        self.assertEqual(len(seam), 1, "the cylinder fixture must have exactly one seam edge")
        self.assertEqual(len(keepers), 2, "the cylinder fixture must have two circular edges")
        return body, base, seam[0], keepers

    def test_a_chamfer_naming_a_droppable_edge_is_rejected_before_the_bracket(self):
        body, base, seam, keepers = self._cylinder_body()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_chamfer,
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Bad",
            edges=[sub(base, seam), sub(base, keepers[0])],
            size=mm(0.5),
        )

    def test_the_rejection_names_the_dropped_edge(self):
        body, base, seam, keepers = self._cylinder_body()

        with self.assertRaises(ValidationError) as caught:
            features.feature_chamfer(
                self.registry,
                doc=self.handle,
                body="Body",
                base=base,
                name="Bad",
                edges=[sub(base, seam), sub(base, keepers[0])],
                size=mm(0.5),
            )

        message = str(caught.exception)
        self.assertIn(seam, message)
        self.assertNotIn(keepers[0], message)

    def test_a_request_whose_every_edge_would_be_dropped_is_rejected_before_the_bracket(self):
        body, base, seam, _ = self._cylinder_body()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_chamfer,
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Bad",
            edges=[sub(base, seam)],
            size=mm(0.5),
        )

    def test_the_dropped_edge_would_otherwise_commit_a_silently_smaller_chamfer(self):
        """Without the guard the two-edge request builds the same solid as a one-edge request.

        This is what makes the drop invisible: FreeCAD reports the feature valid and up to date,
        and only comparing the produced volume against a request the caller did not make reveals
        that one of the two named edges was never chamfered.
        """
        body, base, seam, keepers = self._cylinder_body()
        document = self.document()

        def build(name, subelements):
            feature = document.addObject("PartDesign::Chamfer", name)
            body.addObject(feature)
            feature.Base = (document.getObject(base), subelements)
            feature.Size = 0.5
            document.recompute()
            return feature

        one = build("OnlyKeeper", [keepers[0]])
        self.assertTrue(one.isValid())
        one_volume = one.Shape.Volume
        document.removeObject("OnlyKeeper")
        document.recompute()

        both = build("SeamPlusKeeper", [seam, keepers[0]])
        self.assertTrue(both.isValid(), "the drop is silent: FreeCAD still reports a valid shape")
        self.assertEqual(list(both.State), ["Up-to-date"])
        self.assertAlmostEqual(both.Shape.Volume, one_volume, places=9)

    def test_the_in_bracket_face_count_catches_a_drop_the_pre_bracket_guard_missed(self):
        """The pre-bracket guard predicts the drop; this one counts what FreeCAD actually did.

        The prediction reimplements ``getContinuousEdges``, whose continuity leg reads a stored
        OCC flag Python cannot see, so it can only approximate that condition with a normal
        comparison. The face count needs no prediction: a dressed edge always adds exactly one
        face, so a shortfall is the drop itself. Driven here with the prediction disabled, which
        is the only way to show the second guard carries the case on its own.
        """
        body, base, seam, keepers = self._cylinder_body()
        real_predictor = features._dropped_dressup_edges
        features._dropped_dressup_edges = lambda shape, subelements: []
        try:
            envelope = features.feature_chamfer(
                self.registry,
                doc=self.handle,
                body="Body",
                base=base,
                name="Backstop",
                edges=[sub(base, seam), sub(base, keepers[0])],
                size=mm(0.5),
            )
        finally:
            features._dropped_dressup_edges = real_predictor

        self.assertNotEqual(envelope["status"], "OK")
        self.assertIn("dressed 1 of the 2", envelope["detail"]["message"])
        mutation = envelope["structured_content"]["mutation"]
        self.assertTrue(mutation["rolled_back"])
        self.assertEqual(mutation["rollback_proven"], "rolled_back_verified")
        self.assertIsNone(self.document().getObject("Backstop"))


class DressUpTest(_FeatureFixture):
    def test_a_fillet_on_the_vertical_block_edges_removes_the_corner_material(self):
        # Each 2 mm corner fillet removes (r^2 - pi*r^2/4) * height along a vertical edge:
        # (4 - pi) * 30 per edge, over the four vertical edges.
        body, base = self.block()
        shape = self.document().getObject(base).Shape
        vertical = [
            f"Edge{i}"
            for i, edge in enumerate(shape.Edges, 1)
            if abs(edge.Vertexes[0].Point.z - edge.Vertexes[-1].Point.z) > 1e-9
        ]
        self.assertEqual(len(vertical), 4)

        envelope = features.feature_fillet(
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Corners",
            edges=[sub(base, name) for name in vertical],
            radius=mm(2.0),
        )

        removed = 4.0 * (4.0 - math.pi) * BLOCK_H
        self.assert_volume(envelope, BLOCK_VOLUME - removed, places=3)

    def test_a_chamfer_on_both_cylinder_rims_removes_two_frustum_rings(self):
        # A 45-degree chamfer of size s on a circular rim of radius r removes the difference
        # between the cylinder slice and the frustum: pi*s*(r^2 - (r*(r-s) + (r-s)^2/3 ... )).
        # Measured directly as the volume of a cylinder slice minus a truncated cone:
        #   pi*r^2*s - (pi*s/3)*(r^2 + r*(r-s) + (r-s)^2), per rim.
        body, base = self.cylinder()
        shape = self.document().getObject(base).Shape
        rims = [
            f"Edge{i}"
            for i, edge in enumerate(shape.Edges, 1)
            if len(shape.ancestorsOfType(edge, Part.Face)) == 2
        ]
        self.assertEqual(len(rims), 2)

        size = 0.5
        envelope = features.feature_chamfer(
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Rims",
            edges=[sub(base, name) for name in rims],
            size=mm(size),
        )

        inner = CYL_R - size
        slice_volume = math.pi * CYL_R**2 * size
        frustum = (math.pi * size / 3.0) * (CYL_R**2 + CYL_R * inner + inner**2)
        self.assert_volume(envelope, CYL_VOLUME - 2.0 * (slice_volume - frustum), places=3)

    def test_the_chamfer_type_is_the_verbatim_enum_member(self):
        body, base = self.cylinder()
        shape = self.document().getObject(base).Shape
        rim = next(
            f"Edge{i}"
            for i, edge in enumerate(shape.Edges, 1)
            if len(shape.ancestorsOfType(edge, Part.Face)) == 2
        )

        features.feature_chamfer(
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Rim",
            edges=[sub(base, rim)],
            size=mm(0.5),
            chamfer_type="Equal distance",
        )

        self.assertEqual(self.document().getObject("Rim").ChamferType, "Equal distance")

    def test_an_unknown_chamfer_type_is_rejected_before_the_bracket(self):
        body, base = self.cylinder()
        shape = self.document().getObject(base).Shape
        rim = next(
            f"Edge{i}"
            for i, edge in enumerate(shape.Edges, 1)
            if len(shape.ancestorsOfType(edge, Part.Face)) == 2
        )

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_chamfer,
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Bad",
            edges=[sub(base, rim)],
            size=mm(0.5),
            chamfer_type="Equal Distance",
        )

    def test_a_dress_up_base_outside_the_body_is_rejected_before_the_bracket(self):
        # FreeCAD only warns when a dress-up links out of its Body's scope, leaving a feature
        # whose reference the tree does not own.
        body, base = self.block()
        external = self.document().getObject("Box")
        self.assertNotEqual(external.Name, base)

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_fillet,
            self.registry,
            doc=self.handle,
            body="Body",
            base=external.Name,
            name="Bad",
            edges=[sub(external.Name, "Edge1")],
            radius=mm(1.0),
        )

    def test_a_selector_naming_a_face_rather_than_an_edge_is_rejected(self):
        body, base = self.block()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_fillet,
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Bad",
            edges=[sub(base, "Face1")],
            radius=mm(1.0),
        )

    def test_an_unresolvable_edge_selector_is_rejected(self):
        body, base = self.block()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_fillet,
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Bad",
            edges=[sub(base, "Edge9999")],
            radius=mm(1.0),
        )

    def test_a_repeated_edge_is_rejected(self):
        body, base = self.block()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_fillet,
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Bad",
            edges=[sub(base, "Edge1"), sub(base, "Edge1")],
            radius=mm(1.0),
        )

    def test_an_edge_selector_naming_another_object_is_rejected(self):
        body, base = self.block()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_fillet,
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Bad",
            edges=[sub("Box", "Edge1")],
            radius=mm(1.0),
        )


class PatternTest(_FeatureFixture):
    def _plate_with_hole(self):
        """A 40x40x10 plate carrying one d=4 through hole 8 mm in from the X edge."""
        body, base = self.plate()
        self.circle_sketch(body, "Centre", (8.0, 20.0), 2.0, z=PLATE_H)
        envelope = features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bore",
            diameter=mm(4.0),
            depth_type="ThroughAll",
        )
        self.assert_volume(envelope, PLATE_VOLUME - math.pi * 4.0 * PLATE_H)
        return body, base

    def test_a_linear_pattern_repeats_the_hole_including_the_original(self):
        # Occurrences counts the original, so three occurrences remove three bores.
        self._plate_with_hole()

        envelope = features.feature_pattern(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Row",
            kind="linear",
            originals=["Bore"],
            direction=whole("X_Axis"),
            length=mm(20.0),
            occurrences=3,
        )

        self.assert_volume(envelope, PLATE_VOLUME - 3.0 * math.pi * 4.0 * PLATE_H)

    def _row_of_three(self):
        self._plate_with_hole()
        envelope = features.feature_pattern(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Row",
            kind="linear",
            originals=["Bore"],
            direction=whole("X_Axis"),
            length=mm(20.0),
            occurrences=3,
        )
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def test_a_fractional_count_for_an_integer_property_is_rejected_before_the_bracket(self):
        self._row_of_three()

        message = self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Row").Occurrences,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Row",
            parameters={"Occurrences": 2.5},
        )

        self.assertIn("Row.Occurrences", message)
        self.assertIn("App::PropertyIntegerConstraint", message)

    def test_a_quantity_for_an_integer_property_is_rejected_before_the_bracket(self):
        self._row_of_three()

        message = self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Row").Occurrences,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Row",
            parameters={"Occurrences": mm(4.0)},
        )

        self.assertIn("Row.Occurrences", message)

    def test_an_integer_count_for_an_integer_property_is_applied(self):
        self._row_of_three()

        envelope = features.feature_set_parameters(
            self.registry,
            doc=self.handle,
            feature="Row",
            parameters={"Occurrences": 4},
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(self.document().getObject("Row").Occurrences, 4)

    def test_a_linear_pattern_spaces_its_occurrences_over_the_whole_length(self):
        # Extent mode spreads occurrences across Length, so three over 20 mm land 10 mm apart.
        self._plate_with_hole()

        features.feature_pattern(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Row",
            kind="linear",
            originals=["Bore"],
            direction=whole("X_Axis"),
            length=mm(20.0),
            occurrences=3,
            mode="Extent",
        )

        shape = self.document().getObject("Row").Shape
        centres = sorted(
            round(face.Surface.Center.x, 6)
            for face in shape.Faces
            if type(face.Surface).__name__ == "Cylinder"
        )
        self.assertEqual(len(centres), 3)
        self.assertAlmostEqual(centres[1] - centres[0], 10.0, places=6)
        self.assertAlmostEqual(centres[2] - centres[1], 10.0, places=6)

    def test_a_polar_pattern_over_a_full_turn_steps_by_angle_over_occurrences(self):
        # A full turn divides by Occurrences, not Occurrences-1: six copies land 60 deg apart,
        # and the sixth does not coincide with the first.
        body, _ = self.cylinder()
        self.circle_sketch(body, "Recess", (3.0, 0.0), 1.0, z=CYL_H)
        features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Recess",
            name="Dimple",
            diameter=mm(2.0),
            depth=mm(2.0),
        )

        envelope = features.feature_pattern(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Ring",
            kind="polar",
            originals=["Dimple"],
            axis=whole("Z_Axis"),
            angle=deg(360.0),
            occurrences=6,
        )

        self.assert_volume(envelope, CYL_VOLUME - 6.0 * blind_hole_volume(1.0, 2.0), places=3)

    def test_fewer_than_two_occurrences_is_rejected_before_the_bracket(self):
        self._plate_with_hole()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pattern,
            self.registry,
            doc=self.handle,
            body="Body",
            name="Bad",
            kind="linear",
            originals=["Bore"],
            direction=whole("X_Axis"),
            length=mm(10.0),
            occurrences=1,
        )

    def test_an_unknown_pattern_kind_is_rejected_before_the_bracket(self):
        self._plate_with_hole()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pattern,
            self.registry,
            doc=self.handle,
            body="Body",
            name="Bad",
            kind="spiral",
            originals=["Bore"],
            direction=whole("X_Axis"),
            length=mm(10.0),
            occurrences=3,
        )

    def test_an_unknown_original_is_rejected_before_the_bracket(self):
        self._plate_with_hole()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pattern,
            self.registry,
            doc=self.handle,
            body="Body",
            name="Bad",
            kind="linear",
            originals=["NoSuchFeature"],
            direction=whole("X_Axis"),
            length=mm(10.0),
            occurrences=3,
        )

    def test_a_mode_outside_the_build_enum_is_rejected_before_the_bracket(self):
        # The value is checked against the live enumeration rather than a hardcoded list.
        self._plate_with_hole()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_pattern,
            self.registry,
            doc=self.handle,
            body="Body",
            name="Bad",
            kind="linear",
            originals=["Bore"],
            direction=whole("X_Axis"),
            length=mm(10.0),
            occurrences=3,
            mode="NotAPatternMode",
        )

    def test_should_refuse_the_retired_length_spelling_when_mode_is_given(self):
        # Arrange
        self._plate_with_hole()
        legal = shim.probe_object(
            "PartDesign::LinearPattern", lambda probe: shim.enum_values(probe, "Mode")
        )

        # Act
        with self.assertRaises(ValidationError) as caught:
            features.feature_pattern(
                self.registry,
                doc=self.handle,
                body="Body",
                name="Bad",
                kind="linear",
                originals=["Bore"],
                direction=whole("X_Axis"),
                length=mm(10.0),
                occurrences=3,
                mode="length",
            )

        # Assert
        self.assertEqual(str(caught.exception), f"mode 'length' is not one of {legal}")

    def test_should_step_occurrences_by_the_offset_when_a_linear_pattern_uses_spacing(self):
        # Arrange
        self._plate_with_hole()

        # Act
        envelope = features.feature_pattern(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Row",
            kind="linear",
            originals=["Bore"],
            direction=whole("X_Axis"),
            offset=mm(10.0),
            occurrences=3,
            mode="Spacing",
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        row = self.document().getObject("Row")
        self.assertEqual(row.Mode, "Spacing")
        self.assertAlmostEqual(row.Offset.Value, 10.0, places=6)
        centres = sorted(
            round(face.Surface.Center.x, 6)
            for face in row.Shape.Faces
            if type(face.Surface).__name__ == "Cylinder"
        )
        self.assertEqual(len(centres), 3)
        self.assertAlmostEqual(centres[1] - centres[0], 10.0, places=6)
        self.assertAlmostEqual(centres[2] - centres[1], 10.0, places=6)

    def test_should_step_occurrences_by_the_offset_when_a_polar_pattern_uses_spacing(self):
        # Arrange
        body, _ = self.cylinder()
        self.circle_sketch(body, "Recess", (3.0, 0.0), 1.0, z=CYL_H)
        features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Recess",
            name="Dimple",
            diameter=mm(2.0),
            depth=mm(2.0),
        )

        # Act
        envelope = features.feature_pattern(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Ring",
            kind="polar",
            originals=["Dimple"],
            axis=whole("Z_Axis"),
            offset=deg(60.0),
            occurrences=3,
            mode="Spacing",
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        ring = self.document().getObject("Ring")
        self.assertEqual(ring.Mode, "Spacing")
        self.assertAlmostEqual(ring.Offset.Value, 60.0, places=6)
        angles = sorted(
            round(math.degrees(math.atan2(face.Surface.Center.y, face.Surface.Center.x)), 6)
            for face in ring.Shape.Faces
            if type(face.Surface).__name__ == "Cylinder" and abs(face.Surface.Radius - 1.0) < 1e-6
        )
        self.assertEqual(len(angles), 3)
        self.assertAlmostEqual(angles[1] - angles[0], 60.0, places=6)
        self.assertAlmostEqual(angles[2] - angles[1], 60.0, places=6)


class FreeCADDefaultTest(_FeatureFixture):
    """A field FreeCAD fills in is optional here: omitting it takes the application's default.

    Each case also sends an explicit value, so an implementation that ignored the argument
    entirely would fail rather than pass the omission cases by accident.
    """

    def test_a_fillet_with_no_radius_takes_freecads_own(self):
        body, base = self.block()
        shape = self.document().getObject(base).Shape
        edge = next(
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if abs(e.Vertexes[0].Point.z - e.Vertexes[-1].Point.z) > 1e-9
        )

        envelope = features.feature_fillet(
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Soft",
            edges=[sub(base, edge)],
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertAlmostEqual(self.document().getObject("Soft").Radius.Value, 1.0, places=6)

    def test_a_fillet_still_honours_an_explicit_radius(self):
        body, base = self.block()
        shape = self.document().getObject(base).Shape
        edge = next(
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if abs(e.Vertexes[0].Point.z - e.Vertexes[-1].Point.z) > 1e-9
        )

        features.feature_fillet(
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Soft",
            edges=[sub(base, edge)],
            radius=mm(2.0),
        )

        self.assertAlmostEqual(self.document().getObject("Soft").Radius.Value, 2.0, places=6)

    def test_a_chamfer_with_no_size_takes_freecads_own(self):
        body, base = self.block()
        shape = self.document().getObject(base).Shape
        edge = next(
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if abs(e.Vertexes[0].Point.z - e.Vertexes[-1].Point.z) > 1e-9
        )

        envelope = features.feature_chamfer(
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Bevel",
            edges=[sub(base, edge)],
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertAlmostEqual(self.document().getObject("Bevel").Size.Value, 1.0, places=6)

    def test_a_linear_pattern_with_no_occurrences_takes_freecads_two(self):
        body, base = self.plate()
        self.circle_sketch(body, "Centre", (8.0, 20.0), 2.0, z=PLATE_H)
        features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bore",
            diameter=mm(4.0),
            depth_type="ThroughAll",
        )

        envelope = features.feature_pattern(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Row",
            kind="linear",
            originals=["Bore"],
            direction=sub(base, "Edge1"),
            length=mm(24.0),
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(self.document().getObject("Row").Occurrences, 2)

    def test_a_polar_pattern_with_no_occurrences_takes_freecads_three(self):
        """FreeCAD defaults polar patterns to 3, not to the linear default of 2."""
        body, base = self.plate()
        self.circle_sketch(body, "Centre", (8.0, 20.0), 2.0, z=PLATE_H)
        features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bore",
            diameter=mm(4.0),
            depth_type="ThroughAll",
        )

        envelope = features.feature_pattern(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Ring",
            kind="polar",
            originals=["Bore"],
            axis=sub("Centre", "N_Axis"),
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(self.document().getObject("Ring").Occurrences, 3)


class MirrorTest(_FeatureFixture):
    def test_a_mirror_across_a_bisecting_plane_doubles_the_hole(self):
        # The plate spans 0..40 in X, so the plane through x=20 bisects it; a bore 8 mm from one
        # edge mirrors to 8 mm from the other, removing a second pi*2^2*10.
        body, base = self.plate()
        self.circle_sketch(body, "Centre", (8.0, 20.0), 2.0, z=PLATE_H)
        features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bore",
            diameter=mm(4.0),
            depth_type="ThroughAll",
        )
        document = self.document()
        plane = document.addObject("PartDesign::Plane", "MidPlane")
        body.addObject(plane)
        plane.AttachmentSupport = [(document.getObject("YZ_Plane"), [""])]
        plane.MapMode = "ObjectXY"
        plane.AttachmentOffset = App.Placement(App.Vector(0, 0, 20.0), App.Rotation())
        document.recompute()

        envelope = features.feature_mirror(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Pair",
            mirror_plane=whole("MidPlane"),
            originals=["Bore"],
        )

        state = self.assert_volume(envelope, PLATE_VOLUME - 2.0 * math.pi * 4.0 * PLATE_H)
        self.assertEqual(state["shape_summary"]["solid_count"], 1)

    def test_an_unresolvable_mirror_plane_is_rejected_before_the_bracket(self):
        body, _ = self.plate()
        self.circle_sketch(body, "Centre", (8.0, 20.0), 2.0, z=PLATE_H)
        features.feature_hole(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Centre",
            name="Bore",
            diameter=mm(4.0),
            depth_type="ThroughAll",
        )

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_mirror,
            self.registry,
            doc=self.handle,
            body="Body",
            name="Bad",
            mirror_plane=whole("NoSuchPlane"),
            originals=["Bore"],
        )


class DatumTest(_FeatureFixture):
    def test_a_datum_plane_is_attached_and_offset_along_its_local_z(self):
        body, _ = self.block()

        envelope = features.feature_datum(
            self.registry,
            doc=self.handle,
            body="Body",
            name="Raised",
            kind="plane",
            attachment=whole("XY_Plane"),
            map_mode="ObjectXY",
            offset=mm(5.0),
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        datum = self.document().getObject("Raised")
        self.assertEqual(datum.MapMode, "ObjectXY")
        self.assertAlmostEqual(datum.Placement.Base.z, 5.0, places=6)

    def test_each_datum_kind_creates_its_own_partdesign_type(self):
        # The MapMode enumeration is the union across attach engines, so a mode it advertises is
        # not necessarily one a given datum kind's engine implements — an axis rejects the
        # Translate a plane accepts. Each kind is therefore driven with a mode its own engine
        # implements, against a subelement of the right shape type.
        body, base = self.block()
        cases = {
            "plane": ("PartDesign::Plane", "Vertex1", "Translate"),
            "axis": ("PartDesign::Line", "Edge1", "Tangent"),
            "point": ("PartDesign::Point", "Vertex1", "Vertex"),
            "cs": ("PartDesign::CoordinateSystem", "Vertex1", "Translate"),
        }

        for kind, (type_id, subelement, map_mode) in cases.items():
            envelope = features.feature_datum(
                self.registry,
                doc=self.handle,
                body="Body",
                name=f"Datum{kind}",
                kind=kind,
                attachment=sub(base, subelement),
                map_mode=map_mode,
            )
            self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
            self.assertEqual(self.document().getObject(f"Datum{kind}").TypeId, type_id)

    def test_an_unknown_datum_kind_is_rejected_before_the_bracket(self):
        self.block()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_datum,
            self.registry,
            doc=self.handle,
            body="Body",
            name="Bad",
            kind="helix",
            attachment=whole("XY_Plane"),
        )

    def test_an_unknown_attachment_target_is_rejected_before_the_bracket(self):
        self.block()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_datum,
            self.registry,
            doc=self.handle,
            body="Body",
            name="Bad",
            kind="plane",
            attachment=whole("NoSuchObject"),
        )

    def test_a_mode_the_kinds_engine_does_not_implement_is_rejected_before_the_bracket(self):
        # Measured on FreeCAD 1.1.1: every kind advertises all 55 MapMode values, but the axis
        # engine implements 19 and rejects FlatFace at recompute — inside the bracket — so the
        # caller paid a snapshot and a rollback for input the I/O matrix rejects as INVALID_INPUT.
        _, base = self.block()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_datum,
            self.registry,
            doc=self.handle,
            body="Body",
            name="Bad",
            kind="axis",
            attachment=sub(base, "Face1"),
            map_mode="FlatFace",
        )

    def test_a_mode_rejected_only_by_its_references_still_reaches_the_bracket(self):
        # The guard excludes by kind alone. Translate is implemented for a plane and fails on a
        # face reference because it needs a vertex, which is a reference fault the precheck
        # cannot see — it must surface as a rolled-back RECOMPUTE_ERROR, not a pre-bracket
        # rejection, or the guard would be rejecting valid kind/mode pairs.
        _, base = self.block()

        envelope = features.feature_datum(
            self.registry,
            doc=self.handle,
            body="Body",
            name="RefFault",
            kind="plane",
            attachment=sub(base, "Face1"),
            map_mode="Translate",
        )

        self.assertNotEqual(envelope["status"], "OK")
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])


class BodyCreateTest(_FeatureFixture):
    """The Body creator: every feature_* tool needs a Body no other tool could make.

    _FeatureFixture.empty_body builds one with document.addObject directly, which is why the
    gap never surfaced in these tests — nothing here went through the tool surface.
    """

    def test_a_created_body_is_an_empty_partdesign_body(self):
        envelope = features.feature_body_create(self.registry, doc=self.handle, name="Bracket")

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        body = self.document().getObject("Bracket")
        self.assertIsNotNone(body)
        self.assertEqual(body.TypeId, "PartDesign::Body")
        self.assertEqual(body.Label, "Bracket")
        self.assertIsNone(body.Tip)
        self.assertEqual(list(body.Group), [])

    def test_a_pad_succeeds_against_a_body_this_tool_created(self):
        # The end-to-end proof that the gap is closed: before this tool existed, no MCP caller
        # could reach feature_pad at all, because nothing could produce its 'body' argument.
        created = features.feature_body_create(self.registry, doc=self.handle, name="Bracket")
        self.assertEqual(created["status"], "OK", created.get("detail"))
        body = self.document().getObject("Bracket")
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Bracket",
            profile="Profile",
            name="Block",
            length=mm(5.0),
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        pad = self.document().getObject("Block")
        self.assertTrue(pad.isValid())
        self.assertAlmostEqual(pad.Shape.Volume, 8.0 * 16.0 * 5.0, places=6)

    def test_a_name_already_in_use_is_rejected_before_the_bracket(self):
        # FreeCAD uniquifies a duplicate to "Bracket001" rather than raising, so an unchecked
        # collision would hand back an object under a name the caller never asked for.
        first = features.feature_body_create(self.registry, doc=self.handle, name="Bracket")
        self.assertEqual(first["status"], "OK", first.get("detail"))

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_body_create,
            self.registry,
            doc=self.handle,
            name="Bracket",
        )

    def test_a_name_freecad_would_rewrite_is_rejected_before_the_bracket(self):
        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_body_create,
            self.registry,
            doc=self.handle,
            name="1Bracket",
        )

    def test_the_bodys_origin_children_stay_out_of_the_fingerprint(self):
        # A Body brings App::Origin plus its Plane/Line/Point children. They are datum features,
        # which fingerprint() already skips; asserted here so a later change cannot let the
        # infinite-extent planes back into the digest. The empty Body itself is recorded, with
        # the zeroed entry the fingerprint gives a null shape.
        features.feature_body_create(self.registry, doc=self.handle, name="Bracket")
        document = self.document()

        origin_types = {o.TypeId for o in document.Objects if o.TypeId.startswith("App::")}
        self.assertTrue(origin_types, "a Body must bring its Origin children")
        record = fingerprint.fingerprint(document)

        self.assertEqual([entry["name"] for entry in record["objects"]], ["Bracket"])

    def test_a_body_adopts_an_existing_solid_as_its_base_feature(self):
        document = self.document()
        document.addObject("Part::Box", "Box")
        document.recompute()

        envelope = features.feature_body_create(
            self.registry, doc=self.handle, name="Bracket", base_feature="Box"
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        body = document.getObject("Bracket")
        self.assertIsNotNone(body.Tip)
        self.assertAlmostEqual(body.Shape.Volume, 10.0 * 10.0 * 10.0, places=6)

    def test_a_pad_on_an_adopted_body_adds_to_the_adopted_solid(self):
        # A feature on an adopted Body adds to the adopted solid, so the resulting volume is
        # the solid plus the feature, never the feature alone.
        document = self.document()
        document.addObject("Part::Box", "Box")
        document.recompute()
        created = features.feature_body_create(
            self.registry, doc=self.handle, name="Bracket", base_feature="Box"
        )
        self.assertEqual(created["status"], "OK", created.get("detail"))
        body = document.getObject("Bracket")
        self.rect_sketch(body, "Profile", 2.0, 2.0, 4.0, 4.0, z=10.0)

        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Bracket",
            profile="Profile",
            name="Block",
            length=mm(5.0),
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        pad = document.getObject("Block")
        self.assertAlmostEqual(pad.Shape.Volume, 1000.0 + 4.0 * 4.0 * 5.0, places=6)

    def test_omitting_base_feature_still_creates_an_empty_body(self):
        envelope = features.feature_body_create(self.registry, doc=self.handle, name="Bracket")

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        body = self.document().getObject("Bracket")
        self.assertIsNone(body.Tip)
        self.assertTrue(body.Shape.isNull())

    def test_a_sketch_as_base_feature_is_rejected_before_the_bracket(self):
        # FreeCAD accepts this silently and leaves the Body with a null shape and status
        # 'Touched', so nothing downstream would report it.
        document = self.document()
        document.addObject("Sketcher::SketchObject", "Sketchy")
        document.recompute()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_body_create,
            self.registry,
            doc=self.handle,
            name="Bracket",
            base_feature="Sketchy",
        )

    def test_a_shapeless_object_as_base_feature_is_rejected_before_the_bracket(self):
        document = self.document()
        document.addObject("App::FeaturePython", "NoShape")
        document.recompute()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_body_create,
            self.registry,
            doc=self.handle,
            name="Bracket",
            base_feature="NoShape",
        )

    def test_a_solid_another_body_already_adopted_is_rejected(self):
        # Measured: FreeCAD permits this and leaves BOTH Bodies reporting the same volume,
        # which no later check in this bridge would catch.
        document = self.document()
        document.addObject("Part::Box", "Box")
        document.recompute()
        first = features.feature_body_create(
            self.registry, doc=self.handle, name="First", base_feature="Box"
        )
        self.assertEqual(first["status"], "OK", first.get("detail"))

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_body_create,
            self.registry,
            doc=self.handle,
            name="Second",
            base_feature="Box",
        )

    def test_an_unknown_base_feature_is_rejected_before_the_bracket(self):
        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_body_create,
            self.registry,
            doc=self.handle,
            name="Bracket",
            base_feature="NoSuchObject",
        )


class SetParametersTest(_FeatureFixture):
    def _padded_body(self):
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)
        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="Block",
            length=mm(5.0),
        )
        self.assert_volume(envelope, 8.0 * 16.0 * 5.0)
        return body

    def test_editing_a_driving_length_rebuilds_the_solid_inside_the_bracket(self):
        self._padded_body()

        envelope = features.feature_set_parameters(
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"Length": mm(8.0)},
        )

        self.assert_volume(envelope, 8.0 * 16.0 * 8.0)

    def test_Should_commit_with_a_clean_tnp_audit_When_the_length_edit_moves_an_attached_datum(
        self,
    ):
        # Arrange
        body = self._padded_body()
        document = self.document()
        block_shape = document.getObject("Block").Shape
        top_face = next(
            f"Face{index}"
            for index, face in enumerate(block_shape.Faces, start=1)
            if abs(face.BoundBox.ZMin - 5.0) < 1e-6 and abs(face.BoundBox.ZMax - 5.0) < 1e-6
        )
        datum = document.addObject("PartDesign::Plane", "TopDatum")
        body.addObject(datum)
        datum.AttachmentSupport = [(document.getObject("Block"), (top_face,))]
        datum.MapMode = "FlatFace"
        document.recompute()

        # Act
        envelope = features.feature_set_parameters(
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"Length": mm(8.0)},
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        block = envelope["structured_content"]["mutation"]
        self.assertFalse(block["rolled_back"])
        self.assertEqual(block["post_verify"]["tnp_audit"]["status"], "CLEAN")
        recorded = {(r["owner"], r["prop"]) for r in tnp_guard.snapshot_references(document)}
        self.assertIn(("TopDatum", "AttachmentSupport"), recorded)
        self.assertAlmostEqual(document.getObject("TopDatum").Placement.Base.z, 8.0, places=6)

    def test_editing_an_enumerated_property_checks_the_live_enum(self):
        self._padded_body()

        envelope = features.feature_set_parameters(
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"Type": "Length"},
        )

        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(self.document().getObject("Block").Type, "Length")

    def test_an_unknown_property_is_rejected_before_the_bracket(self):
        self._padded_body()

        self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Block").Length.Value,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"NoSuchProperty": mm(1.0)},
        )

    def test_a_length_given_in_degrees_is_rejected_before_the_bracket(self):
        self._padded_body()

        self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Block").Length.Value,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"Length": deg(8.0)},
        )

    def test_an_enum_member_outside_the_live_enum_is_rejected_before_the_bracket(self):
        self._padded_body()

        self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Block").Type,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"Type": "NotAnExtrudeType"},
        )

    def test_an_unknown_feature_is_rejected_before_the_bracket(self):
        self._padded_body()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="NoSuchFeature",
            parameters={"Length": mm(8.0)},
        )

    def test_an_empty_parameter_map_is_rejected_before_the_bracket(self):
        self._padded_body()

        self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={},
        )

    def test_a_value_for_a_property_it_cannot_write_is_rejected_before_the_bracket(self):
        self._padded_body()

        message = self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Block").Length.Value,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"Shape": 1},
        )

        self.assertIn("Block.Shape", message)
        self.assertIn("Part::PropertyPartShape", message)

    def test_a_number_for_a_boolean_property_is_rejected_before_the_bracket(self):
        self._padded_body()

        message = self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Block").Reversed,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"Reversed": 1},
        )

        self.assertIn("Block.Reversed", message)
        self.assertIn("App::PropertyBool", message)

    def test_a_boolean_for_a_length_property_is_rejected_before_the_bracket(self):
        self._padded_body()

        message = self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Block").Length.Value,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"Length": True},
        )

        self.assertIn("Block.Length", message)

    def test_a_quantity_for_a_unitless_float_property_is_rejected_before_the_bracket(self):
        self._padded_body()

        message = self.assert_rejected_pre_bracket(
            lambda: self.document().getObject("Block").FuzzyTolerance,
            features.feature_set_parameters,
            self.registry,
            doc=self.handle,
            feature="Block",
            parameters={"FuzzyTolerance": mm(0.1)},
        )

        self.assertIn("Block.FuzzyTolerance", message)
        self.assertIn("App::PropertyFloatConstraint", message)

    def test_a_recompute_that_breaks_a_later_feature_reports_it_in_the_tnp_audit(self):
        self.filleted_pad()

        envelope = features.feature_set_parameters(
            self.registry,
            doc=self.handle,
            feature="Pad",
            parameters={"Length": mm(5.0)},
        )

        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        audit = block["post_verify"]["tnp_audit"]
        self.assertEqual(audit["status"], "FLAGGED")
        broken = [
            f
            for f in audit["findings"]
            if f["verdict"] == "BROKEN" and f["layer"] == 0 and f["owner"] == "Fillet"
        ]
        self.assertTrue(broken, audit["findings"])
        self.assertAlmostEqual(self.document().getObject("Pad").Length.Value, 10.0, places=6)


class DressUpTipTest(_FeatureFixture):
    def test_a_dress_up_on_a_feature_below_the_tip_is_rejected_naming_the_tip(self):
        edge = self.filleted_pad()

        message = self.assert_rejected_pre_bracket(
            self.object_count,
            features.feature_chamfer,
            self.registry,
            doc=self.handle,
            body="Body",
            base="Pad",
            name="Chamfer",
            edges=[sub("Pad", edge)],
            size=mm(1.0),
        )

        self.assertIn("Fillet", message)
        self.assertIn("Tip", message)

    def test_a_fillet_that_cannot_build_when_the_abort_restores_nothing_is_restored_from_snapshot(
        self,
    ):
        # When the abort restores nothing, only the snapshot can bring the document back; the
        # restore is proven on mass properties because reopening re-serializes every shape and
        # changes its B-rep bytes.
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 20.0, 30.0)
        self.assert_ok(
            features.feature_pad(
                self.registry,
                doc=self.handle,
                body="Body",
                profile="Profile",
                name="Pad",
                length=mm(10.0),
            )
        )
        shape = self.document().getObject("Pad").Shape
        edge = next(
            f"Edge{i}"
            for i, e in enumerate(shape.Edges, 1)
            if all(abs(v.Point.z - 10.0) < 1e-9 and abs(v.Point.y) < 1e-9 for v in e.Vertexes)
        )

        with abort_restores_nothing(self.registry, self.handle):
            envelope = features.feature_fillet(
                self.registry,
                doc=self.handle,
                body="Body",
                base="Pad",
                name="Fillet",
                edges=[sub("Pad", edge)],
                radius=mm(500.0),
            )

        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"], block["post_verify"]["explanation"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertIsNone(self.document().getObject("Fillet"))
        self.assertAlmostEqual(
            self.document().getObject("Pad").Shape.Volume, 20.0 * 30.0 * 10.0, places=6
        )


class RollbackTest(_FeatureFixture):
    def test_a_feature_leaving_an_invalid_solid_rolls_back_with_the_document_restored(self):
        # A pad whose profile lies outside any material still builds, so the failure is planted
        # by naming a length the extrude cannot realise: a zero-length extrude has no solid.
        body = self.empty_body()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)
        before = len(self.document().Objects)

        def failing_op(document):
            pad = document.addObject("PartDesign::Pad", "Broken")
            body_obj = document.getObject("Body")
            body_obj.addObject(pad)
            pad.Profile = document.getObject("Profile")
            pad.Length = 0.0
            return ["Broken", "Body"]

        envelope = features._feature_mutation(
            self.registry,
            self.handle,
            "Broken",
            "planted invalid extrude",
            "test",
            {},
            failing_op,
        )

        self.assertNotEqual(envelope["status"], "OK")
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertIsNotNone(block["rollback_proven"])
        self.assertFalse(envelope["structured_content"]["feature_state"]["readable"])
        self.assertIsNone(self.document().getObject("Broken"))
        self.assertEqual(len(self.document().Objects), before)
        self.assertEqual(_snapshot_leftovers(), [])


class RegistryRebindTest(_FeatureFixture):
    """The snapshot-restore rebind, proven on a document whose fingerprint round-trips.

    The pre-mutation document holds a plain solid rather than a Body: a Body's ``App::Plane``
    origin planes are infinite (a face spanning +/-1e100), and the floating-point noise in a
    quantity of that magnitude changes their serialized B-rep across a save and reload, so no
    rollback on such a document can be hash-proven. That is recorded as deferred work; here the
    fixture avoids it so the rebind itself is what the test measures. The Body the later
    assertions need is created after the restore, through the tool.
    """

    def keep_solid(self):
        """A plain solid whose fingerprint survives ``saveCopy`` and reopen unchanged."""
        document = self.document()
        box = document.addObject("Part::Box", "Keep")
        box.Length, box.Width, box.Height = BLOCK_L, BLOCK_W, BLOCK_H
        document.recompute()
        return box

    def _force_snapshot_restore(self):
        """Drive a failing feature op down the snapshot-restore path and return its envelope.

        Abort restores this pattern cleanly on FreeCAD 1.1.x, so the escalation is forced by
        making the post-abort re-hash disagree once — the same state ``run_mutation`` reaches
        when undo fails to restore the pre-transaction boundary (FreeCAD #6031).
        """

        def op(document):
            ghost = document.addObject("Part::Box", "Ghost")
            ghost.Length, ghost.Width, ghost.Height = 1.0, 2.0, 3.0
            raise RuntimeError("planted rollback-boundary failure")

        with abort_proof_mismatch():
            return features._feature_mutation(
                self.registry, self.handle, "Keep", "forced restore", "test", {}, op
            )

    def test_a_forced_snapshot_restore_rebinds_the_registry_to_the_live_document(self):
        self.keep_solid()
        original = self.document()

        envelope = self._force_snapshot_restore()

        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")

        rebound = self.document()
        self.assertIsNot(rebound, original)
        self.assertIn(rebound, App.listDocuments().values())
        self.assertIsNotNone(rebound.getObject("Keep"))
        self.assertIsNone(rebound.getObject("Ghost"))

    def test_the_next_feature_call_on_the_rebound_handle_succeeds(self):
        self.keep_solid()
        self._force_snapshot_restore()

        document = self.document()
        body = document.addObject("PartDesign::Body", "Body")
        document.recompute()
        self.rect_sketch(body, "Profile", 0.0, 0.0, 8.0, 16.0)
        envelope = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Profile",
            name="AfterRestore",
            length=mm(5.0),
        )

        self.assert_volume(envelope, 8.0 * 16.0 * 5.0)

    def test_a_raise_after_the_snapshot_restore_still_rebinds_the_handle(self):
        """The rebind runs in a ``finally``, so it survives a raise on the way out of the bracket.

        The snapshot restore has already closed the caller's document by the time
        ``run_mutation`` returns, so a rebind skipped on the exception path would leave the handle
        holding a deleted object and every later call would fail on it.
        """
        self.keep_solid()
        original = self.document()

        def failing_op(document):
            ghost = document.addObject("Part::Box", "Ghost")
            ghost.Length, ghost.Width, ghost.Height = 1.0, 2.0, 3.0
            raise RuntimeError("planted rollback-boundary failure")

        real_run = transaction.run_mutation

        def restore_then_break_the_caller(*args, **kwargs):
            """Drive the real restore, then return a tuple the caller's 2-way unpack rejects."""
            document, envelope = real_run(*args, **kwargs)
            return (document, envelope, "surplus")

        transaction.run_mutation = restore_then_break_the_caller
        try:
            with abort_proof_mismatch(), self.assertRaises(ValueError):
                features._feature_mutation(
                    self.registry, self.handle, "Keep", "raising exit", "test", {}, failing_op
                )
        finally:
            transaction.run_mutation = real_run

        rebound = self.document()
        self.assertIsNot(rebound, original)
        self.assertIn(rebound, App.listDocuments().values())
        self.assertIsNotNone(rebound.getObject("Keep"))
        self.assertIsNone(rebound.getObject("Ghost"))


class CapabilityTest(_FeatureFixture):
    def test_every_feature_tool_refuses_when_partdesign_is_unavailable(self):
        from freecad_buddy.usecases import shim

        real_probe = shim.partdesign_available
        shim.partdesign_available = lambda: False
        try:
            for call, kwargs in (
                (features.feature_pad, {"body": "B", "profile": "P", "name": "N"}),
                (features.feature_pocket, {"body": "B", "profile": "P", "name": "N"}),
                (features.feature_revolve, {"body": "B", "profile": "P", "name": "N"}),
                (features.feature_hole, {"body": "B", "profile": "P", "name": "N"}),
                (features.feature_fillet, {"body": "B", "base": "P", "name": "N"}),
                (features.feature_chamfer, {"body": "B", "base": "P", "name": "N"}),
                (features.feature_pattern, {"body": "B", "name": "N", "kind": "linear"}),
                (features.feature_mirror, {"body": "B", "name": "N"}),
                (features.feature_datum, {"body": "B", "name": "N", "kind": "plane"}),
                (features.feature_set_parameters, {"feature": "F", "parameters": {"A": 1}}),
            ):
                with self.assertRaises(ValidationError):
                    call(self.registry, doc=self.handle, **kwargs)
        finally:
            shim.partdesign_available = real_probe

    def test_the_capability_banner_reports_partdesign_on_this_build(self):
        from freecad_buddy.usecases import shim

        banner = shim.capability_banner()
        self.assertIn("partdesign_available", banner)
        self.assertTrue(banner["partdesign_available"])


FRUSTUM_VOLUME = 20.0 / 3.0 * (400.0 + 144.0 + math.sqrt(400.0 * 144.0))
CIRCLE_AREA = math.pi * 3.0**2
STRAIGHT_SPINE = 30.0
ARC_SPINE = STRAIGHT_SPINE + 30.0
_VERTICAL = App.Rotation(App.Vector(1, 0, 0), 90)


class _StubShape:
    """A shape with only what the loft and sweep result check reads."""

    def __init__(self, solids=1, volume=10.0, valid=True, faces=3, check_message=None):
        self.Solids = [object()] * solids
        self.Volume = volume
        self.Faces = [object()] * faces
        self.Edges = []
        self._valid = valid
        self._check_message = check_message

    def isNull(self):
        return False

    def isValid(self):
        return self._valid

    def check(self, run_bop):
        if self._check_message is not None:
            raise ValueError(self._check_message)


class _StubDocument:
    def __init__(self, shape):
        self._feature = type("Feature", (), {"Shape": shape, "BaseFeature": None})()

    def getObject(self, name):
        return self._feature


class _LoftSweepFixture(_FeatureFixture):
    """Loft sections and sweep spines built as plain sketches in a Body."""

    def square(self, body, name, offset, side, z):
        return self.rect_sketch(body, name, offset, offset, side, side, z=z)

    def line_spine(self, body, name, base=(0.0, 0.0), length=STRAIGHT_SPINE):
        """A vertical line in a sketch whose plane contains the Z axis, rising from ``base``."""
        sketch = self._sketch(body, name, 0.0, _VERTICAL)
        sketch.Placement = App.Placement(App.Vector(base[0], base[1], 0.0), _VERTICAL)
        sketch.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(0, length, 0)), False)
        sketch.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
        sketch.addConstraint(Sketcher.Constraint("Vertical", 0))
        sketch.addConstraint(Sketcher.Constraint("DistanceY", 0, 1, 0, 2, length))
        self.document().recompute()
        self.assertTrue(sketch.FullyConstrained, f"{name} is not fully constrained")
        return sketch

    def segmented_spine(self, body, name, segments):
        """A vertical spine of ``segments`` collinear 0.01 mm lines in one sketch, one edge each."""
        sketch = self._sketch(body, name, 0.0, _VERTICAL)
        sketch.addGeometry(
            [
                Part.LineSegment(App.Vector(0, i * 0.01, 0), App.Vector(0, (i + 1) * 0.01, 0))
                for i in range(segments)
            ],
            False,
        )
        self.document().recompute()
        return sketch

    def arc_spine(self, body, name):
        """The vertical 30 mm line, then a 30 mm arc of radius 20 that continues it."""
        sketch = self.line_spine(body, name)
        sketch.addGeometry(
            Part.ArcOfCircle(
                Part.Circle(App.Vector(-20, 30, 0), App.Vector(0, 0, 1), 20.0), 0.0, 1.5
            ),
            False,
        )
        sketch.addConstraint(Sketcher.Constraint("Tangent", 0, 2, 1, 1))
        sketch.addConstraint(Sketcher.Constraint("Radius", 1, 20.0))
        sketch.addConstraint(Sketcher.Constraint("Angle", 1, 1.5))
        self.document().recompute()
        self.assertTrue(sketch.FullyConstrained, f"{name} is not fully constrained")
        return sketch

    def folded_spine(self, body, name):
        """A BSpline that runs forward and back along one line: a zero-velocity point."""
        sketch = self._sketch(body, name, 0.0, _VERTICAL)
        curve = Part.BSplineCurve()
        curve.interpolate([App.Vector(0.5 * i * math.cos(i * 0.3), 0, 0) for i in range(8)])
        sketch.addGeometry(curve, False)
        self.document().recompute()
        return sketch

    def polygon_sketch(self, body, name, sides, z, radius=10.0):
        """An unconstrained regular polygon: built only to be measured or refused."""
        sketch = self._sketch(body, name, z)
        corners = [
            App.Vector(
                radius * math.cos(2 * math.pi * i / sides),
                radius * math.sin(2 * math.pi * i / sides),
                0,
            )
            for i in range(sides)
        ]
        for index in range(sides):
            sketch.addGeometry(
                Part.LineSegment(corners[index], corners[(index + 1) % sides]), False
            )
        self.document().recompute()
        return sketch

    def loose_square(self, body, name, side, z):
        """A closed square with free position and size: it builds, but is not constrained."""
        sketch = self._sketch(body, name, z)
        corners = [(0.0, 0.0), (side, 0.0), (side, side), (0.0, side)]
        for index in range(4):
            start = App.Vector(*corners[index], 0)
            end = App.Vector(*corners[(index + 1) % 4], 0)
            sketch.addGeometry(Part.LineSegment(start, end), False)
        for index in range(4):
            sketch.addConstraint(Sketcher.Constraint("Coincident", index, 2, (index + 1) % 4, 1))
        self.document().recompute()
        self.assertFalse(sketch.FullyConstrained)
        return sketch

    def open_square(self, body, name, side, z):
        """Three sides of a square: a wire that bounds no face."""
        sketch = self._sketch(body, name, z)
        corners = [(0.0, 0.0), (side, 0.0), (side, side), (0.0, side)]
        for index in range(3):
            start = App.Vector(*corners[index], 0)
            end = App.Vector(*corners[index + 1], 0)
            sketch.addGeometry(Part.LineSegment(start, end), False)
        self.document().recompute()
        return sketch

    def ring_sketch(self, body, name, z):
        """Two concentric circles: one face with a hole, so two wires."""
        sketch = self._sketch(body, name, z)
        for radius in (8.0, 4.0):
            circle = Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), radius)
            sketch.addGeometry(circle, False)
        self.document().recompute()
        return sketch

    def two_square_loft_body(self):
        body = self.empty_body()
        self.square(body, "Base", 0.0, 20.0, 0.0)
        self.square(body, "Top", 4.0, 12.0, 20.0)
        return body

    def loft(self, **overrides):
        args = {
            "doc": self.handle,
            "body": "Body",
            "profile": "Base",
            "sections": ["Top"],
            "name": "Lofted",
            "ruled": True,
        }
        args.update(overrides)
        return features.feature_loft(self.registry, **args)

    def sweep(self, **overrides):
        args = {
            "doc": self.handle,
            "body": "Body",
            "profile": "Ring",
            "spine": "Path",
            "name": "Swept",
        }
        args.update(overrides)
        return features.feature_sweep(self.registry, **args)

    def sweep_body(self, spine="line"):
        body = self.empty_body()
        self.circle_sketch(body, "Ring", (0.0, 0.0), 3.0)
        if spine == "line":
            self.line_spine(body, "Path")
        else:
            self.arc_spine(body, "Path")
        return body

    def plate_with_cutter(self):
        """A 40x40x10 plate, a 3 mm profile circle centred at (20, 20) on its bottom, a spine up."""
        body, _ = self.plate()
        self.circle_sketch(body, "Ring", (20.0, 20.0), 3.0)
        self.line_spine(body, "Path", base=(20.0, 20.0), length=10.0)
        return body

    def feature_type(self, name):
        return self.document().getObject(name).TypeId

    def tnp_status(self, envelope):
        return envelope["structured_content"]["mutation"]["post_verify"]["tnp_audit"]["status"]

    def preview(self, operation):
        from freecad_buddy.hosts.tool_catalog import preview_op_table
        from freecad_buddy.usecases import preview

        return preview.preview_dry_run(
            self.registry, preview_op_table(), None, doc=self.handle, operation=operation
        )


class LoftTest(_LoftSweepFixture):
    def test_Should_build_the_frustum_volume_When_two_squares_are_lofted_ruled(self):
        # Arrange
        self.two_square_loft_body()

        # Act
        envelope = self.loft()

        # Assert
        self.assert_volume(envelope, FRUSTUM_VOLUME, places=3)
        self.assertEqual(self.feature_type("Lofted"), "PartDesign::AdditiveLoft")
        self.assertEqual(self.document().getObject("Body").Tip.Name, "Lofted")

    def test_Should_write_the_sections_in_order_When_three_sections_are_lofted_smooth(self):
        # Arrange
        body = self.two_square_loft_body()
        self.square(body, "Third", 0.0, 20.0, 30.0)

        # Act
        envelope = self.loft(sections=["Top", "Third"], ruled=False)

        # Assert
        state = self.assert_ok(envelope)
        volume = state["shape_summary"]["volume"]
        self.assertTrue(12.0**2 * 30.0 < volume < 20.0**2 * 30.0, volume)
        feature = self.document().getObject("Lofted")
        self.assertEqual([section.Name for section, _ in feature.Sections], ["Top", "Third"])
        self.assertFalse(feature.Ruled)

    def test_Should_refuse_the_result_When_a_closed_loft_folds_back_through_itself(self):
        # Arrange
        body = self.two_square_loft_body()
        self.square(body, "Third", 0.0, 20.0, 40.0)
        before = self.object_count()

        # Act
        envelope = self.loft(sections=["Top", "Third"], ruled=False, closed=True)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["detail"]["code"], "loft.invalid_result")
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])
        self.assertEqual(self.object_count(), before)

    def test_Should_remove_the_frustum_volume_When_the_loft_is_subtractive(self):
        # Arrange
        body, _ = self.plate()
        self.square(body, "Base", 10.0, 10.0, 0.0)
        self.square(body, "Top", 12.0, 6.0, 10.0)
        cut = 10.0 / 3.0 * (100.0 + 36.0 + math.sqrt(100.0 * 36.0))

        # Act
        envelope = self.loft(subtractive=True)

        # Assert
        self.assert_volume(envelope, PLATE_VOLUME - cut, places=3)
        self.assertEqual(self.feature_type("Lofted"), "PartDesign::SubtractiveLoft")

    def test_Should_restore_the_pre_op_state_When_a_loft_is_undone(self):
        # Arrange
        self.two_square_loft_body()
        pre_op = fingerprint.fingerprint(self.document())["digest"]
        self.assert_ok(self.loft())

        # Act
        undone = self.registry.document_undo(doc=self.handle, expect_fingerprint=pre_op)

        # Assert
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertTrue(undone["structured_content"]["matches_pre_op"])
        self.assertIsNone(self.document().getObject("Lofted"))

    def test_Should_report_a_clean_tnp_audit_When_a_loft_commits(self):
        # Arrange
        self.two_square_loft_body()

        # Act
        envelope = self.loft()

        # Assert
        self.assertEqual(self.tnp_status(envelope), "CLEAN")

    def test_Should_roll_back_and_leave_undo_usable_When_the_sections_bound_no_solid(self):
        # Arrange
        body = self.empty_body()
        self.open_square(body, "Base", 20.0, 0.0)
        self.open_square(body, "Top", 12.0, 20.0)
        self.rect_sketch(body, "Pocket", 0.0, 0.0, 8.0, 8.0)
        before = self.object_count()

        # Act
        envelope = self.loft()

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertIsNotNone(block["rollback_proven"])
        self.assertIsNone(self.document().getObject("Lofted"))
        self.assertEqual(self.object_count(), before)
        padded = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Pocket",
            name="Block",
            length=mm(5.0),
        )
        self.assert_ok(padded)
        undone = self.registry.document_undo(doc=self.handle)
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertIsNone(self.document().getObject("Block"))

    def test_Should_refuse_before_the_bracket_When_the_input_is_not_acceptable(self):
        # Arrange
        body = self.two_square_loft_body()
        self.ring_sketch(body, "Holed", 20.0)
        self.document().addObject("Part::Box", "Box")
        self.document().recompute()
        cases = {
            "closed with one section": ({"closed": True}, "closed"),
            "profile in sections": ({"sections": ["Base"]}, "profile"),
            "repeated section": ({"sections": ["Top", "Top"]}, "repeat"),
            "empty sections": ({"sections": []}, "sections"),
            "section is not a sketch": ({"sections": ["Box"]}, "not a sketch"),
            "unknown section": ({"sections": ["Nope"]}, "Nope"),
            "wire count mismatch": ({"sections": ["Holed"]}, "wires"),
            "ruled is not a bool": ({"ruled": "yes"}, "ruled"),
            "subtractive is not a bool": ({"subtractive": 1}, "subtractive"),
            "taken name": ({"name": "Base"}, "already exists"),
        }

        for label, (overrides, expected) in cases.items():
            with self.subTest(label):
                # Act
                message = self.assert_rejected_pre_bracket(
                    self.object_count, self.loft, **overrides
                )

                # Assert
                self.assertIn(expected, message)

    def test_Should_refuse_with_a_code_When_the_sections_cost_more_than_the_limit(self):
        # Arrange
        self.two_square_loft_body()
        real_limit = features._LOFT_MAX_COST
        features._LOFT_MAX_COST = 15

        # Act
        try:
            with self.assertRaises(features.LoftSweepRefusal) as caught:
                self.loft()
            message = self.assert_rejected_pre_bracket(self.object_count, self.loft)
        finally:
            features._LOFT_MAX_COST = real_limit

        # Assert
        self.assertEqual(caught.exception.code, "loft.too_complex")
        self.assertIn("cost 16 units", message)
        self.assertIn("limit of 15", message)

    def test_Should_accept_a_request_exactly_at_the_cost_limit_When_the_limit_is_tight(self):
        # Arrange
        self.two_square_loft_body()
        real_limit = features._LOFT_MAX_COST
        features._LOFT_MAX_COST = 16

        # Act
        try:
            envelope = self.loft()
        finally:
            features._LOFT_MAX_COST = real_limit

        # Assert
        self.assert_ok(envelope)

    def test_Should_count_the_poles_When_a_section_edge_is_a_bspline(self):
        # Arrange
        body = self.empty_body()
        sketch = self._sketch(body, "Spline", 0.0)
        curve = Part.BSplineCurve()
        points = [App.Vector(10 * math.cos(i), 10 * math.sin(i), 0) for i in range(6)]
        curve.interpolate(points, PeriodicFlag=True)
        sketch.addGeometry(curve, False)
        self.document().recompute()
        poles = len(sketch.Shape.Edges[0].Curve.getPoles())

        # Act
        size = features._section_size(sketch.Shape)
        cost = features._loft_cost([sketch.Shape, sketch.Shape])

        # Assert
        self.assertGreater(poles, 1)
        self.assertEqual(size, poles)
        self.assertEqual(cost, poles**2)

    def test_Should_carry_the_documented_code_When_a_loft_refusal_names_one(self):
        # Arrange
        body = self.two_square_loft_body()
        self.ring_sketch(body, "Holed", 20.0)
        cases = {
            "closed with one section": ({"closed": True}, "loft.closed_needs_sections"),
            "profile in sections": ({"sections": ["Base"]}, "loft.invalid_sections"),
            "repeated section": ({"sections": ["Top", "Top"]}, "loft.invalid_sections"),
            "empty sections": ({"sections": []}, "loft.invalid_sections"),
            "wire count mismatch": ({"sections": ["Holed"]}, "loft.wire_count_mismatch"),
        }

        for label, (overrides, code) in cases.items():
            with self.subTest(label):
                # Act
                with self.assertRaises(features.LoftSweepRefusal) as caught:
                    self.loft(**overrides)

                # Assert
                self.assertEqual(caught.exception.code, code)

    def test_Should_refuse_with_a_code_When_there_are_more_sections_than_the_limit(self):
        # Arrange
        body = self.two_square_loft_body()
        self.square(body, "Third", 0.0, 20.0, 30.0)
        real_limit = features._LOFT_MAX_SECTIONS
        features._LOFT_MAX_SECTIONS = 1

        # Act
        try:
            with self.assertRaises(features.LoftSweepRefusal) as caught:
                self.loft(sections=["Top", "Third"])
        finally:
            features._LOFT_MAX_SECTIONS = real_limit

        # Assert
        self.assertEqual(caught.exception.code, "loft.too_complex")
        self.assertIn("limit of 1", str(caught.exception))

    def test_Should_refuse_before_the_bracket_When_the_profile_is_not_a_sketch(self):
        # Arrange
        self.two_square_loft_body()
        self.document().addObject("Part::Box", "Box")

        # Act
        message = self.assert_rejected_pre_bracket(self.object_count, self.loft, profile="Box")

        # Assert
        self.assertIn("not a sketch", message)

    def test_Should_refuse_before_the_bracket_When_a_section_sketch_is_empty(self):
        # Arrange
        body = self.two_square_loft_body()
        self._sketch(body, "Blank", 10.0)
        self.document().recompute()

        # Act
        message = self.assert_rejected_pre_bracket(self.object_count, self.loft, sections=["Blank"])

        # Assert
        self.assertIn("carries no", message)

    def test_Should_roll_back_with_spec_failed_When_a_section_sketch_is_not_fully_constrained(self):
        # Arrange
        body = self.two_square_loft_body()
        self.loose_square(body, "Loose", 12.0, 20.0)
        before = self.object_count()

        # Act
        envelope = self.loft(sections=["Loose"])

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED", envelope.get("detail"))
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])
        self.assertEqual(self.object_count(), before)

    def test_Should_cost_the_larger_section_of_each_pair_squared_When_sections_differ(self):
        # Arrange
        body = self.empty_body()
        circle = self.circle_sketch(body, "Round", (0.0, 0.0), 5.0)
        square = self.square(body, "Boxy", 0.0, 4.0, 10.0)
        wide = self.square(body, "Wide", 0.0, 6.0, 20.0)
        shapes = [circle.Shape, square.Shape, wide.Shape]

        # Act
        open_cost = features._loft_cost(shapes)
        closed_cost = features._loft_cost(shapes, closed=True)

        # Assert
        self.assertEqual(open_cost, 4**2 + 4**2)
        self.assertEqual(closed_cost, open_cost + 4**2)

    def test_Should_refuse_a_loft_that_the_edge_sum_would_accept_When_sections_are_large(self):
        # Arrange
        body = self.empty_body()
        self.polygon_sketch(body, "Base", 1100, 0.0)
        self.polygon_sketch(body, "Top", 1100, 20.0)

        # Act
        with self.assertRaises(features.LoftSweepRefusal) as caught:
            self.loft()

        # Assert
        self.assertEqual(caught.exception.code, "loft.too_complex")
        self.assertIn("cost 1210000 units", str(caught.exception))

    def test_Should_refuse_the_result_When_a_subtractive_loft_misses_the_solid(self):
        # Arrange
        body, _ = self.plate()
        self.square(body, "Base", 100.0, 10.0, 0.0)
        self.square(body, "Top", 102.0, 6.0, 10.0)
        before = self.object_count()

        # Act
        envelope = self.loft(subtractive=True)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["detail"]["code"], "loft.invalid_result")
        self.assertIn("removed no volume", envelope["detail"]["message"])
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])
        self.assertEqual(self.object_count(), before)
        self.assertAlmostEqual(self.document().getObject("Body").Shape.Volume, PLATE_VOLUME, 4)

    def test_Should_refuse_before_the_bracket_When_a_subtractive_loft_has_no_solid_to_cut(self):
        # Arrange
        self.two_square_loft_body()

        # Act
        with self.assertRaises(features.LoftSweepRefusal) as caught:
            self.loft(subtractive=True)
        message = self.assert_rejected_pre_bracket(self.object_count, self.loft, subtractive=True)

        # Assert
        self.assertEqual(caught.exception.code, "loft.nothing_to_subtract")
        self.assertIn("holds none", message)

    def test_Should_hide_the_consumed_sketches_When_a_loft_commits_and_show_them_on_undo(self):
        # Arrange
        self.two_square_loft_body()
        document = self.document()

        # Act
        self.assert_ok(self.loft())
        hidden = [document.getObject(n).Visibility for n in ("Base", "Top")]
        self.registry.document_undo(doc=self.handle)
        shown = [self.document().getObject(n).Visibility for n in ("Base", "Top")]

        # Assert
        self.assertEqual(hidden, [False, False])
        self.assertEqual(shown, [True, True])

    def test_Should_write_closed_to_the_feature_When_the_result_check_is_off(self):
        # Arrange
        body = self.two_square_loft_body()
        self.square(body, "Third", 0.0, 20.0, 40.0)
        real_check = features._solid_result_check
        features._solid_result_check = lambda *args, **kwargs: lambda document: None

        # Act
        try:
            envelope = self.loft(sections=["Top", "Third"], ruled=False, closed=True)
        finally:
            features._solid_result_check = real_check

        # Assert
        self.assert_ok(envelope)
        self.assertTrue(self.document().getObject("Lofted").Closed)

    def test_Should_reach_the_loft_When_preview_dry_run_names_it(self):
        # Arrange
        self.two_square_loft_body()
        operation = {
            "tool": "feature_loft",
            "args": {
                "body": "Body",
                "profile": "Base",
                "sections": ["Top"],
                "name": "Lofted",
                "ruled": True,
            },
        }

        # Act
        envelope = self.preview(operation)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(self.document().getObject("Lofted"))


class SweepTest(_LoftSweepFixture):
    def assert_straight_sweep(self, mode, selector, subtractive):
        """Sweep the 3 mm circle up a straight line and check the volume by hand."""
        if subtractive:
            self.plate_with_cutter()
        else:
            self.sweep_body()
        spine = sub("Path", "Edge1") if selector else "Path"

        envelope = self.sweep(mode=mode, spine=spine, subtractive=subtractive)

        swept = CIRCLE_AREA * (10.0 if subtractive else STRAIGHT_SPINE)
        expected = PLATE_VOLUME - swept if subtractive else swept
        self.assert_volume(envelope, expected, places=3)
        kind = "Subtractive" if subtractive else "Additive"
        self.assertEqual(self.feature_type("Swept"), f"PartDesign::{kind}Pipe")
        expected_mode = "Frenet" if mode == "frenet" else "Standard"
        self.assertEqual(self.document().getObject("Swept").Mode, expected_mode)

    def test_Should_sweep_additive_standard_When_the_spine_is_a_sketch_name(self):
        self.assert_straight_sweep("standard", selector=False, subtractive=False)

    def test_Should_sweep_additive_frenet_When_the_spine_is_a_sketch_name(self):
        self.assert_straight_sweep("frenet", selector=False, subtractive=False)

    def test_Should_sweep_additive_standard_When_the_spine_is_an_edge_selector(self):
        self.assert_straight_sweep("standard", selector=True, subtractive=False)

    def test_Should_sweep_additive_frenet_When_the_spine_is_an_edge_selector(self):
        self.assert_straight_sweep("frenet", selector=True, subtractive=False)

    def test_Should_cut_subtractive_standard_When_the_spine_is_a_sketch_name(self):
        self.assert_straight_sweep("standard", selector=False, subtractive=True)

    def test_Should_cut_subtractive_frenet_When_the_spine_is_a_sketch_name(self):
        self.assert_straight_sweep("frenet", selector=False, subtractive=True)

    def test_Should_cut_subtractive_standard_When_the_spine_is_an_edge_selector(self):
        self.assert_straight_sweep("standard", selector=True, subtractive=True)

    def test_Should_cut_subtractive_frenet_When_the_spine_is_an_edge_selector(self):
        self.assert_straight_sweep("frenet", selector=True, subtractive=True)

    def test_Should_sweep_the_whole_wire_When_the_spine_has_a_line_and_an_arc(self):
        # Arrange
        self.sweep_body(spine="arc")

        # Act
        envelope = self.sweep(mode="frenet")

        # Assert
        self.assert_volume(envelope, CIRCLE_AREA * ARC_SPINE, places=1)

    def test_Should_sweep_only_that_edge_When_the_selector_names_one_edge_of_a_wire(self):
        # Arrange
        self.sweep_body(spine="arc")

        # Act
        envelope = self.sweep(spine=sub("Path", "Edge1"))

        # Assert
        self.assert_volume(envelope, CIRCLE_AREA * STRAIGHT_SPINE, places=3)

    def test_Should_sweep_the_whole_object_When_the_selector_omits_the_mapped_name(self):
        # Arrange
        self.sweep_body(spine="arc")

        # Act
        envelope = self.sweep(spine={"kind": "mapped_name", "object": "Path"}, mode="frenet")

        # Assert
        self.assert_volume(envelope, CIRCLE_AREA * ARC_SPINE, places=1)

    def test_Should_restore_the_pre_op_state_When_a_sweep_is_undone(self):
        # Arrange
        self.sweep_body()
        pre_op = fingerprint.fingerprint(self.document())["digest"]
        self.assert_ok(self.sweep())

        # Act
        undone = self.registry.document_undo(doc=self.handle, expect_fingerprint=pre_op)

        # Assert
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertTrue(undone["structured_content"]["matches_pre_op"])
        self.assertIsNone(self.document().getObject("Swept"))

    def test_Should_report_a_clean_tnp_audit_When_a_sweep_commits(self):
        # Arrange
        self.sweep_body(spine="arc")

        # Act
        envelope = self.sweep(spine=sub("Path", "Edge1"))

        # Assert
        self.assertEqual(self.tnp_status(envelope), "CLEAN")

    def test_Should_roll_back_When_the_profile_is_open_and_the_sweep_builds_no_solid(self):
        # Arrange
        body = self.empty_body()
        self.open_square(body, "Ring", 6.0, 0.0)
        self.line_spine(body, "Path")
        before = self.object_count()

        # Act
        envelope = self.sweep()

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertIsNotNone(block["rollback_proven"])
        self.assertEqual(self.object_count(), before)

    def test_Should_refuse_before_the_bracket_When_the_input_is_not_acceptable(self):
        # Arrange
        self.sweep_body()
        self.document().addObject("Part::Box", "Box")
        self.document().recompute()
        cases = {
            "spine is the profile": ({"spine": "Ring"}, "profile"),
            "spine string is not a sketch": ({"spine": "Box"}, "not a sketch"),
            "unknown spine": ({"spine": "Nope"}, "Nope"),
            "solid as whole-object spine": (
                {"spine": {"kind": "mapped_name", "object": "Box"}},
                "edge or a wire",
            ),
            "face as spine element": ({"spine": sub("Box", "Face1")}, "not an Edge"),
            "geometric selector": (
                {"spine": {"kind": "geometric", "object": "Path"}},
                "mapped_name",
            ),
            "spine of a number": ({"spine": 3}, "spine"),
            "mode fixed": ({"mode": "fixed"}, "standard"),
            "mode capitalised": ({"mode": "Standard"}, "frenet"),
            "subtractive is not a bool": ({"subtractive": "no"}, "subtractive"),
            "taken name": ({"name": "Ring"}, "already exists"),
        }

        for label, (overrides, expected) in cases.items():
            with self.subTest(label):
                # Act
                message = self.assert_rejected_pre_bracket(
                    self.object_count, self.sweep, **overrides
                )

                # Assert
                self.assertIn(expected, message)

    def test_Should_refuse_without_hanging_When_the_spine_doubles_back_on_itself(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(body, "Ring", (0.0, 0.0), 3.0)
        self.folded_spine(body, "Path")

        # Act
        with self.assertRaises(features.LoftSweepRefusal) as caught:
            self.sweep()
        message = self.assert_rejected_pre_bracket(self.object_count, self.sweep)

        # Assert
        self.assertEqual(caught.exception.code, "sweep.degenerate_spine")
        self.assertIn("doubles back", message)

    def test_Should_refuse_with_a_code_When_the_sweep_costs_more_than_the_limit(self):
        # Arrange
        self.sweep_body()
        real_limit = features._SWEEP_MAX_COST
        features._SWEEP_MAX_COST = 0

        # Act
        try:
            with self.assertRaises(features.LoftSweepRefusal) as caught:
                self.sweep()
        finally:
            features._SWEEP_MAX_COST = real_limit

        # Assert
        self.assertEqual(caught.exception.code, "sweep.too_complex")
        self.assertIn("limit of 0", str(caught.exception))

    def test_Should_name_only_live_enumeration_members_When_the_mode_map_is_read(self):
        # Arrange
        probes = [
            shim.probe_object(type_id, lambda probe: shim.enum_values(probe, "Mode"))
            for type_id in ("PartDesign::AdditivePipe", "PartDesign::SubtractivePipe")
        ]

        # Act
        mapped = set(features._SWEEP_MODES.values())

        # Assert
        for members in probes:
            self.assertTrue(mapped <= set(members), members)

    def helix_object(self, turns=5):
        """A helix of radius 10 and pitch 5 in a plain Part feature outside the Body."""
        document = self.document()
        helix = document.addObject("Part::Feature", "Helix")
        helix.Shape = Part.makeHelix(5.0, 5.0 * turns, 10.0)
        document.recompute()
        return helix

    def test_Should_sweep_along_a_helix_When_the_spine_is_a_whole_part_object(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(
            body, "Ring", (10.0, 0.0), 1.5, rotation=App.Rotation(App.Vector(1, 0, 0), 90)
        )
        helix = self.helix_object()
        length = sum(edge.Length for edge in helix.Shape.Edges)
        spine = {"kind": "mapped_name", "object": "Helix"}

        # Act
        envelope = self.sweep(spine=spine, mode="frenet")

        # Assert
        state = self.assert_ok(envelope)
        expected = math.pi * 1.5**2 * length
        self.assertAlmostEqual(state["shape_summary"]["volume"] / expected, 1.0, delta=0.03)

    def test_Should_count_curved_spine_units_When_the_spine_is_a_bspline(self):
        # Arrange
        body = self.empty_body()
        ring = self.circle_sketch(body, "Ring", (10.0, 0.0), 1.5)
        helix = self.helix_object(turns=20)
        poles = sum(len(edge.Curve.getPoles()) for edge in helix.Shape.Edges)

        # Act
        cost = features._sweep_cost(ring.Shape, list(helix.Shape.Edges))

        # Assert
        self.assertGreater(poles, 10)
        self.assertEqual(cost, 1 * (1 + poles // 10))

    def test_Should_count_profile_poles_When_the_profile_edge_is_a_bspline(self):
        # Arrange
        body = self.empty_body()
        sketch = self._sketch(body, "Ring", 0.0)
        curve = Part.BSplineCurve()
        points = [App.Vector(3 * math.cos(i), 3 * math.sin(i), 0) for i in range(6)]
        curve.interpolate(points, PeriodicFlag=True)
        sketch.addGeometry(curve, False)
        self.line_spine(body, "Path")
        self.document().recompute()
        poles = len(sketch.Shape.Edges[0].Curve.getPoles())
        spine_edges = list(self.document().getObject("Path").Shape.Edges)

        # Act
        cost = features._sweep_cost(sketch.Shape, spine_edges)

        # Assert
        self.assertGreater(poles, 1)
        self.assertEqual(cost, poles)

    def test_Should_refuse_a_sweep_costing_one_unit_above_3000_When_the_real_limit_is_used(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(body, "Ring", (0.0, 0.0), 3.0)
        self.segmented_spine(body, "Path", 3001)

        # Act
        with self.assertRaises(features.LoftSweepRefusal) as caught:
            self.sweep()

        # Assert
        self.assertEqual(caught.exception.code, "sweep.too_complex")
        self.assertIn("cost 3001 units", str(caught.exception))
        self.assertIn("limit of 3000", str(caught.exception))

    def test_Should_cost_3000_units_within_the_real_limit_When_a_circle_runs_along_3000_lines(
        self,
    ):
        # Arrange
        body = self.empty_body()
        profile = self.circle_sketch(body, "Ring", (0.0, 0.0), 3.0)
        spine = self.segmented_spine(body, "Path", 3000)

        # Act
        cost = features._sweep_cost(profile.Shape, list(spine.Shape.Edges))

        # Assert
        self.assertEqual(cost, 3000)
        self.assertLessEqual(cost, features._SWEEP_MAX_COST)

    def test_Should_accept_a_sweep_at_the_cost_limit_and_refuse_one_below_it(self):
        # Arrange
        self.sweep_body()
        real_limit = features._SWEEP_MAX_COST

        # Act
        try:
            features._SWEEP_MAX_COST = 1
            at_limit = self.sweep()
            self.registry.document_undo(doc=self.handle)
            features._SWEEP_MAX_COST = 0
            with self.assertRaises(features.LoftSweepRefusal) as caught:
                self.sweep()
        finally:
            features._SWEEP_MAX_COST = real_limit

        # Assert
        self.assert_ok(at_limit)
        self.assertEqual(caught.exception.code, "sweep.too_complex")
        self.assertIn("cost 1 units", str(caught.exception))

    def test_Should_refuse_with_a_code_When_the_spine_has_more_curved_edges_than_are_sampled(self):
        # Arrange
        self.sweep_body()
        helix = self.helix_object()
        spine = {"kind": "mapped_name", "object": "Helix"}
        real_limit = features._SPINE_MAX_SAMPLED_EDGES
        features._SPINE_MAX_SAMPLED_EDGES = 0

        # Act
        try:
            with self.assertRaises(features.LoftSweepRefusal) as caught:
                self.sweep(spine=spine)
        finally:
            features._SPINE_MAX_SAMPLED_EDGES = real_limit

        # Assert
        self.assertEqual(caught.exception.code, "sweep.too_complex")
        self.assertIn("limit of 0", str(caught.exception))
        self.assertTrue(helix.Shape.Edges)

    def test_Should_carry_the_documented_code_When_a_sweep_refusal_names_one(self):
        # Arrange
        self.sweep_body()
        self.document().addObject("Part::Box", "Box")
        self.document().recompute()
        cases = {
            "spine is the profile": ({"spine": "Ring"}, "sweep.invalid_spine"),
            "spine is a body": (
                {"spine": {"kind": "mapped_name", "object": "Body", "mapped_name": "Edge1"}},
                "sweep.invalid_spine",
            ),
            "face as spine element": ({"spine": sub("Box", "Face1")}, "sweep.invalid_spine"),
            "solid as spine": (
                {"spine": {"kind": "mapped_name", "object": "Box"}},
                "sweep.invalid_spine",
            ),
            "mode fixed": ({"mode": "fixed"}, "sweep.invalid_mode"),
            "unresolvable edge": ({"spine": sub("Path", "Edge9")}, "sweep.invalid_spine"),
        }

        for label, (overrides, code) in cases.items():
            with self.subTest(label):
                # Act
                with self.assertRaises(features.LoftSweepRefusal) as caught:
                    self.sweep(**overrides)

                # Assert
                self.assertEqual(caught.exception.code, code)

    def test_Should_refuse_before_the_bracket_When_the_edge_selector_does_not_resolve(self):
        # Arrange
        self.sweep_body()

        # Act
        message = self.assert_rejected_pre_bracket(
            self.object_count, self.sweep, spine=sub("Path", "Edge99")
        )

        # Assert
        self.assertIn("unresolvable spine selector", message)

    def test_Should_refuse_before_the_bracket_When_the_selector_names_a_profile_edge(self):
        # Arrange
        self.sweep_body()

        # Act
        message = self.assert_rejected_pre_bracket(
            self.object_count, self.sweep, spine=sub("Ring", "Edge1")
        )

        # Assert
        self.assertIn("profile", message)

    def test_Should_refuse_before_the_bracket_When_the_profile_is_not_a_sketch(self):
        # Arrange
        self.sweep_body()
        self.document().addObject("Part::Box", "Box")

        # Act
        message = self.assert_rejected_pre_bracket(self.object_count, self.sweep, profile="Box")

        # Assert
        self.assertIn("not a sketch", message)

    def test_Should_leave_undo_usable_When_a_sweep_rolls_back(self):
        # Arrange
        body = self.empty_body()
        self.open_square(body, "Ring", 6.0, 0.0)
        self.line_spine(body, "Path")
        self.rect_sketch(body, "Pocket", 0.0, 0.0, 8.0, 8.0)
        self.assertEqual(self.sweep()["status"], "RECOMPUTE_ERROR")
        padded = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Pocket",
            name="Block",
            length=mm(5.0),
        )
        self.assert_ok(padded)

        # Act
        undone = self.registry.document_undo(doc=self.handle)

        # Assert
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertIsNone(self.document().getObject("Block"))

    def vertical_path(self, body, name, legs):
        """A vertical polyline: each leg climbs (positive) or falls (negative) by its length."""
        sketch = self._sketch(body, name, 0.0, _VERTICAL)
        height = 0.0
        for index, leg in enumerate(legs):
            start = App.Vector(0, height, 0)
            height += leg
            sketch.addGeometry(Part.LineSegment(start, App.Vector(0, height, 0)), False)
            sketch.addConstraint(Sketcher.Constraint("Vertical", index))
            if index == 0:
                sketch.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
            else:
                sketch.addConstraint(Sketcher.Constraint("Coincident", index - 1, 2, index, 1))
            if leg > 0:
                sketch.addConstraint(Sketcher.Constraint("DistanceY", index, 1, index, 2, leg))
            else:
                sketch.addConstraint(Sketcher.Constraint("DistanceY", index, 2, index, 1, -leg))
        self.document().recompute()
        self.assertTrue(sketch.FullyConstrained, f"{name} is not fully constrained")
        return sketch

    def assert_refused_result(self, envelope, before, fragment):
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["detail"]["code"], "sweep.invalid_result")
        self.assertIn(fragment, envelope["detail"]["message"])
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertIsNotNone(block["rollback_proven"])
        self.assertEqual(self.object_count(), before)

    def test_Should_refuse_the_result_When_the_spine_lies_in_the_profile_plane(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(body, "Ring", (0.0, 0.0), 3.0)
        path = self._sketch(body, "Path", 0.0)
        path.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(30, 0, 0)), False)
        path.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
        path.addConstraint(Sketcher.Constraint("Horizontal", 0))
        path.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, 30.0))
        self.document().recompute()
        before = self.object_count()

        # Act
        envelope = self.sweep()

        # Assert
        self.assert_refused_result(envelope, before, "no volume")

    def test_Should_refuse_the_result_When_the_spine_climbs_and_falls_back_the_same_way(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(body, "Ring", (0.0, 0.0), 3.0)
        self.vertical_path(body, "Path", [10.0, -10.0])
        before = self.object_count()

        # Act
        envelope = self.sweep()

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["detail"]["code"], "sweep.invalid_result")
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])
        self.assertEqual(self.object_count(), before)

    def test_Should_refuse_the_result_When_a_subtractive_spine_lies_in_the_profile_plane(self):
        # Arrange
        body, _ = self.plate()
        self.circle_sketch(body, "Ring", (20.0, 20.0), 3.0)
        path = self._sketch(body, "Path", 0.0)
        path.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(30, 0, 0)), False)
        path.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
        path.addConstraint(Sketcher.Constraint("Horizontal", 0))
        path.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, 30.0))
        self.document().recompute()
        before = self.object_count()

        # Act
        envelope = self.sweep(subtractive=True)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
        self.assertEqual(envelope["detail"]["code"], "sweep.invalid_result")
        self.assertEqual(self.object_count(), before)
        self.assertAlmostEqual(self.document().getObject("Body").Shape.Volume, PLATE_VOLUME, 4)

    def test_Should_refuse_the_result_When_the_profile_is_wider_than_the_bend_of_the_spine(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(body, "Ring", (0.0, 0.0), 10.0)
        path = self._sketch(body, "Path", 0.0, _VERTICAL)
        arc = Part.ArcOfCircle(
            Part.Circle(App.Vector(-2, 0, 0), App.Vector(0, 0, 1), 2.0), 0.0, 1.5
        )
        path.addGeometry(arc, False)
        path.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
        path.addConstraint(Sketcher.Constraint("PointOnObject", 0, 3, -1))
        path.addConstraint(Sketcher.Constraint("Radius", 0, 2.0))
        path.addConstraint(Sketcher.Constraint("Angle", 0, 1.5))
        self.document().recompute()
        self.assertTrue(path.FullyConstrained)
        before = self.object_count()

        for mode in ("standard", "frenet"):
            with self.subTest(mode):
                # Act
                envelope = self.sweep(mode=mode)

                # Assert
                self.assertEqual(envelope["status"], "RECOMPUTE_ERROR", envelope.get("detail"))
                self.assertEqual(envelope["detail"]["code"], "sweep.invalid_result")
                self.assertEqual(self.object_count(), before)

    def test_Should_refuse_the_result_When_a_subtractive_sweep_misses_the_solid(self):
        # Arrange
        body, _ = self.plate()
        self.circle_sketch(body, "Ring", (100.0, 100.0), 3.0)
        self.line_spine(body, "Path", base=(100.0, 100.0), length=10.0)
        before = self.object_count()

        # Act
        envelope = self.sweep(subtractive=True)

        # Assert
        self.assert_refused_result(envelope, before, "removed no volume")

    def test_Should_refuse_before_the_bracket_When_a_subtractive_sweep_has_no_solid_to_cut(self):
        # Arrange
        self.sweep_body()

        # Act
        with self.assertRaises(features.LoftSweepRefusal) as caught:
            self.sweep(subtractive=True)
        message = self.assert_rejected_pre_bracket(self.object_count, self.sweep, subtractive=True)

        # Assert
        self.assertEqual(caught.exception.code, "sweep.nothing_to_subtract")
        self.assertIn("holds none", message)

    def test_Should_accept_a_long_helix_When_it_has_more_than_a_hundred_turns(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(
            body, "Ring", (5.0, 0.0), 0.3, rotation=App.Rotation(App.Vector(1, 0, 0), 90)
        )
        document = self.document()
        helix = document.addObject("Part::Helix", "Helix")
        helix.Pitch, helix.Height, helix.Radius = 1.0, 120.0, 5.0
        document.recompute()
        spine = {"kind": "mapped_name", "object": "Helix"}

        # Act
        envelope = self.sweep(spine=spine, mode="frenet")

        # Assert
        state = self.assert_ok(envelope)
        length = sum(edge.Length for edge in helix.Shape.Edges)
        expected = math.pi * 0.3**2 * length
        self.assertAlmostEqual(state["shape_summary"]["volume"] / expected, 1.0, delta=0.1)

    def test_Should_hide_the_consumed_sketches_When_a_sweep_commits_and_show_them_on_undo(self):
        # Arrange
        self.plate_with_cutter()

        # Act
        self.assert_ok(self.sweep(subtractive=True))
        hidden = [self.document().getObject(n).Visibility for n in ("Ring", "Path")]
        self.registry.document_undo(doc=self.handle)
        shown = [self.document().getObject(n).Visibility for n in ("Ring", "Path")]

        # Assert
        self.assertEqual(hidden, [False, False])
        self.assertEqual(shown, [True, True])

    def test_Should_leave_a_part_object_spine_visible_When_a_sweep_commits(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(
            body, "Ring", (10.0, 0.0), 1.5, rotation=App.Rotation(App.Vector(1, 0, 0), 90)
        )
        helix = self.helix_object()

        # Act
        self.assert_ok(self.sweep(spine={"kind": "mapped_name", "object": "Helix"}))

        # Assert
        self.assertTrue(helix.Visibility)

    def test_Should_pass_a_check_that_reports_only_continuity_notes_When_the_result_is_clean(self):
        # Arrange
        message = (
            "BOP check found the following errors:\n"
            "Error in Edge: BOPAlgo GeomAbs_C0\nError in Face: BOPAlgo GeomAbs_C0\n"
        )
        shape = _StubShape(check_message=message)

        # Act
        outcome = features._require_clean_bop_check("W", shape, "sweep.invalid_result")

        # Assert
        self.assertIsNone(outcome)

    def test_Should_fail_a_check_that_reports_a_real_defect_among_continuity_notes(self):
        # Arrange
        message = (
            "BOP check found the following errors:\n"
            "Error in Edge: BOPAlgo GeomAbs_C0\nError in Face: BOPAlgo SelfIntersect\n"
        )
        shape = _StubShape(check_message=message)

        # Act
        def act():
            features._require_clean_bop_check("W", shape, "sweep.invalid_result")

        # Assert
        with self.assertRaises(transaction.RecomputeFailure) as caught:
            act()
        self.assertEqual(caught.exception.code, "sweep.invalid_result")
        self.assertIn("SelfIntersect", str(caught.exception))

    def test_Should_fail_the_result_When_the_shape_holds_more_than_one_solid(self):
        # Arrange
        check = features._solid_result_check("W", False, "sweep.invalid_result", [])
        document = _StubDocument(_StubShape(solids=2))

        # Act
        def act():
            check(document)

        # Assert
        with self.assertRaises(transaction.RecomputeFailure) as caught:
            act()
        self.assertIn("2 solids", str(caught.exception))

    def test_Should_fail_the_result_When_the_shape_is_not_valid(self):
        # Arrange
        check = features._solid_result_check("W", False, "sweep.invalid_result", [])
        document = _StubDocument(_StubShape(valid=False))

        # Act
        def act():
            check(document)

        # Assert
        with self.assertRaises(transaction.RecomputeFailure) as caught:
            act()
        self.assertIn("invalid shape", str(caught.exception))

    def test_Should_skip_the_boolean_check_When_the_result_has_more_faces_than_the_limit(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(body, "Ring", (0.0, 0.0), 10.0)
        path = self._sketch(body, "Path", 0.0, _VERTICAL)
        arc = Part.ArcOfCircle(
            Part.Circle(App.Vector(-2, 0, 0), App.Vector(0, 0, 1), 2.0), 0.0, 1.5
        )
        path.addGeometry(arc, False)
        path.addConstraint(Sketcher.Constraint("Coincident", 0, 1, -1, 1))
        path.addConstraint(Sketcher.Constraint("PointOnObject", 0, 3, -1))
        path.addConstraint(Sketcher.Constraint("Radius", 0, 2.0))
        path.addConstraint(Sketcher.Constraint("Angle", 0, 1.5))
        self.document().recompute()
        real_limit = features._BOP_CHECK_MAX_FACES
        features._BOP_CHECK_MAX_FACES = 0

        # Act
        try:
            envelope = self.sweep()
        finally:
            features._BOP_CHECK_MAX_FACES = real_limit

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))

    def test_Should_refuse_with_a_code_When_the_spine_needs_more_samples_than_the_limit(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(
            body, "Ring", (10.0, 0.0), 1.5, rotation=App.Rotation(App.Vector(1, 0, 0), 90)
        )
        self.helix_object()
        real_limit = features._SPINE_MAX_SAMPLES
        features._SPINE_MAX_SAMPLES = 100

        # Act
        try:
            with self.assertRaises(features.LoftSweepRefusal) as caught:
                self.sweep(spine={"kind": "mapped_name", "object": "Helix"})
            message = self.assert_rejected_pre_bracket(
                self.object_count, self.sweep, spine={"kind": "mapped_name", "object": "Helix"}
            )
        finally:
            features._SPINE_MAX_SAMPLES = real_limit

        # Assert
        self.assertEqual(caught.exception.code, "sweep.too_complex")
        self.assertIn("tangent samples", message)

    def test_Should_leave_the_sketches_visible_and_undo_usable_When_a_sweep_result_is_refused(self):
        # Arrange
        body = self.empty_body()
        self.circle_sketch(body, "Ring", (0.0, 0.0), 3.0)
        self.vertical_path(body, "Path", [10.0, -10.0])
        self.rect_sketch(body, "Pocket", 0.0, 0.0, 8.0, 8.0)
        envelope = self.sweep()

        # Act
        padded = features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Pocket",
            name="Block",
            length=mm(5.0),
        )
        undone = self.registry.document_undo(doc=self.handle)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR")
        document = self.document()
        self.assertTrue(document.getObject("Ring").Visibility)
        self.assertTrue(document.getObject("Path").Visibility)
        self.assert_ok(padded)
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertIsNone(document.getObject("Block"))

    def test_Should_reach_the_sweep_When_preview_dry_run_names_it(self):
        # Arrange
        self.sweep_body()
        operation = {
            "tool": "feature_sweep",
            "args": {"body": "Body", "profile": "Ring", "spine": "Path", "name": "Swept"},
        }

        # Act
        envelope = self.preview(operation)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(self.document().getObject("Swept"))


if __name__ == "__main__":
    unittest.main()
