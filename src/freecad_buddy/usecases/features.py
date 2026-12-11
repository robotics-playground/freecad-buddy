"""The ``feature_*`` mutation use cases.

Each tool validates its typed input, then executes one closure through
``transaction.run_mutation`` and rebinds the document that call returns into the registry. The
returned envelope carries the common ``mutation`` block plus a ``feature_state`` block read back
through ``verify_shape``.

Wire conventions: the target ``body`` and the created feature are named by immutable ``Name``;
the mandatory intent-bearing ``name`` becomes the feature's ``Label``. Every dimension is a
``{value, unit}`` quantity, and feature angles arrive and are applied in degrees. Enumerated
property values are checked against the live ``getEnumerationsOfProperty`` reading rather than a
hardcoded list.

Stdlib + FreeCAD App modules only; version-sensitive calls go through ``shim``.
"""

from __future__ import annotations

import itertools
import math
import re
from collections.abc import Collection
from typing import Callable

from freecad_buddy.contracts import ResultEnvelope
from freecad_buddy.contracts.mutation import NOT_MEASURED
from freecad_buddy.usecases import (
    confirm,
    shape_trust,
    shim,
    step_mode,
    transaction,
    unverified,
    verify,
)
from freecad_buddy.usecases.documents import (
    CodedValidationError,
    DocumentRegistry,
    ValidationError,
)
from freecad_buddy.usecases.parameter_types import PARAMETER_PROPERTY_TYPES
from freecad_buddy.usecases.queries import scalar_reading

_ANGLE_UNITS = frozenset({"deg"})
_LENGTH_UNITS = frozenset({"mm"})

_BODY_TYPE = "PartDesign::Body"
_ORIGIN_TYPE = "App::Origin"
_LINK_TYPE = "App::Link"

# Types that carry ``App::GroupExtension`` but whose ``Group`` is an operand list, not a member
# list: a ``PartDesign::Boolean`` keeps the Bodies it fuses, cuts or intersects there (probed on
# 1.1.4: ``hasExtension("App::GroupExtension")`` is true for it).
_OPERAND_GROUP_TYPES = ("PartDesign::Boolean",)
_FEATURE_BASE_TYPE = "PartDesign::FeatureBase"

# FreeCAD rewrites any character outside this set when it names an object, so a name failing the
# pattern would silently become a different object name than the caller asked for.
_OBJECT_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# A pattern occurrence count above this is refused rather than handed to OCC: each occurrence is
# a full boolean against the base solid inside an open transaction under a 120 s timeout.
_MAX_OCCURRENCES = 1000

# The subelement names FeatureSketchBased resolves against a sketch when it is also the
# ReferenceAxis target (FeatureSketchBased.cpp getAxis).
_SKETCH_AXES = frozenset({"V_Axis", "H_Axis", "N_Axis"})

# The only revolution type that reads Angle2; every other type marks the property read-only.
_REVOLVE_TWO_ANGLES = "TwoAngles"

# The extrude type FreeCAD 1.1 retired in favour of a second side (FeaturePad.cpp:39-44). Its
# enumeration slot survives only as a "?"-prefixed tombstone member, so the value cannot be set.
_EXTRUDE_RETIRED_TWO_LENGTHS = "TwoLengths"

# The Hole ThreadType member meaning "no thread". Every other member makes Diameter read-only and
# derives it from the thread's size tables instead.
_HOLE_NO_THREAD = "None"

_PATTERN_TYPES = {
    "linear": "PartDesign::LinearPattern",
    "polar": "PartDesign::PolarPattern",
}

# The pattern Mode members, folded, that spread the occurrences across a total extent (driving
# Length for a linear pattern and Angle for a polar one).
_PATTERN_EXTENT_MODES = frozenset({"extent"})

# The pattern Mode members, folded, that step the occurrences by a fixed Offset instead.
_PATTERN_OFFSET_MODES = frozenset({"spacing"})

_DATUM_TYPES = {
    "plane": "PartDesign::Plane",
    "axis": "PartDesign::Line",
    "point": "PartDesign::Point",
    "cs": "PartDesign::CoordinateSystem",
}

# Two adjacent faces is what DressUp::getContinuousEdges requires of every requested edge.
_DRESSUP_ADJACENT_FACES = 2

# Surface normals this close to parallel on both sides of an edge make it tangent rather than
# C0, which is the second condition getContinuousEdges drops an edge for.
_TANGENT_DOT = 1.0 - 1e-6


def _require_partdesign() -> None:
    """Raise when the running build cannot create the PartDesign objects these tools drive."""
    if not shim.partdesign_available():
        raise ValidationError("PartDesign is unavailable on this FreeCAD build")


def _is_finite(number: int | float) -> bool:
    """Whether ``number`` is a finite float; an int beyond the float range is not."""
    try:
        return math.isfinite(float(number))
    except OverflowError:
        return False


def _quantity_value(value: object, allowed_units: frozenset[str], what: str) -> float:
    """Return a ``{value, unit}`` quantity's magnitude after checking its unit.

    :param allowed_units: the units this dimension accepts; a unit outside the set is rejected
        rather than silently reinterpreted.
    :raises ValidationError: the quantity is malformed or carries a unit for another dimension.
    """
    if not isinstance(value, dict):
        raise ValidationError(f"{what} must be a {{value, unit}} quantity, got {value!r}")
    magnitude = value.get("value")
    unit = value.get("unit")
    if not isinstance(magnitude, (int, float)) or isinstance(magnitude, bool):
        raise ValidationError(f"{what} value must be a number, got {magnitude!r}")
    if not _is_finite(magnitude):
        raise ValidationError(f"{what} value must be finite, got {magnitude!r:.60}")
    if unit not in allowed_units:
        raise ValidationError(f"{what} unit must be one of {sorted(allowed_units)}, got {unit!r}")
    return float(magnitude)


def _length_mm(value: object, what: str) -> float:
    """Return a wire length quantity in millimetres, FreeCAD's internal length unit."""
    return _quantity_value(value, _LENGTH_UNITS, what)


def _angle_degrees(value: object, what: str) -> float:
    """Return a wire angle quantity in degrees, which is what ``App::PropertyAngle`` reads."""
    return _quantity_value(value, _ANGLE_UNITS, what)


def _positive_length(value: object, what: str) -> float:
    """Return a length quantity that must be strictly positive."""
    length = _length_mm(value, what)
    if length <= 0.0:
        raise ValidationError(f"{what} must be positive, got {length}")
    return length


def _bounded_angle(
    value: object, what: str, low: float, high: float, include_high: bool = False
) -> float:
    """Return an angle quantity in degrees after checking it lies within its property's range.

    The lower bound is always exclusive; ``include_high`` makes the upper bound inclusive, which
    is what a full-turn revolution or polar pattern needs.

    :raises ValidationError: the quantity is malformed, or the angle is outside the range.
    """
    angle = _angle_degrees(value, what)
    if angle <= low or (angle > high if include_high else angle >= high):
        bound = f"({low}, {high}]" if include_high else f"({low}, {high})"
        raise ValidationError(f"{what} must be in {bound} degrees, got {angle}")
    return angle


def _selector_subelement(
    selector: object, what: str, whole_object: bool = False
) -> tuple[str, str]:
    """Return ``(object_name, subelement)`` from a contracts ``Selector``.

    Only the ``mapped_name`` variant resolves without a geometric query; a ``geometric``
    selector is rejected until the resolver that grades a query lands.

    :param whole_object: allow an omitted or empty ``mapped_name``, which addresses the whole
        object. Datum axes and planes are referenced that way, and FreeCAD spells such a link
        with a single empty subelement.
    :raises ValidationError: the selector is malformed or of an unresolvable kind.
    """
    if not isinstance(selector, dict):
        raise ValidationError(f"{what} must be an object, got {selector!r}")
    kind = selector.get("kind")
    obj = selector.get("object")
    if not isinstance(obj, str) or not obj:
        raise ValidationError(f"{what} requires an 'object' name")
    if kind != "mapped_name":
        raise ValidationError(
            f"{what} kind must be 'mapped_name'; {kind!r} is not resolvable by a feature tool"
        )
    mapped = selector.get("mapped_name")
    if mapped is None and whole_object:
        return obj, ""
    if not isinstance(mapped, str) or (not mapped and not whole_object):
        raise ValidationError(f"{what} mapped_name selector requires a 'mapped_name'")
    return obj, mapped


def _resolve_object(document: object, name: object, what: str) -> object:
    """Return the object named ``name``, or raise ``ValidationError``."""
    if not isinstance(name, str) or not name:
        raise ValidationError(f"missing required '{what}' name")
    obj = document.getObject(name)
    if obj is None:
        raise ValidationError(f"unknown object in {what}: {name}")
    return obj


def _resolve_body(document: object, name: object) -> object:
    """Return the ``PartDesign::Body`` named ``name``, or raise ``ValidationError``."""
    obj = _resolve_object(document, name, "body")
    if str(getattr(obj, "TypeId", "")) != _BODY_TYPE:
        raise ValidationError(f"object is not a PartDesign Body: {name}")
    return obj


def _resolve_sketch(document: object, name: object, what: str) -> object:
    """Return the ``Sketcher::`` object named ``name``, or raise ``ValidationError``."""
    obj = _resolve_object(document, name, what)
    if not str(getattr(obj, "TypeId", "")).startswith("Sketcher::"):
        raise ValidationError(f"object is not a sketch: {name}")
    return obj


def _require_shape(obj: object) -> object:
    """Return ``obj.Shape``, or raise ``ValidationError`` when it is absent or null."""
    shape = getattr(obj, "Shape", None)
    is_null = getattr(shape, "isNull", None)
    if shape is None or (is_null is not None and is_null()):
        raise ValidationError(f"{obj.Name} carries no shape")
    return shape


def _checked_enum(obj: object, prop: str, value: object, what: str) -> str:
    """Return ``value`` after checking it against ``obj``'s live enumeration for ``prop``.

    :raises ValidationError: the value is not a string, the property exposes no enumeration, or
        the value is outside it.
    """
    if not isinstance(value, str):
        raise ValidationError(f"{what} must be a string, got {value!r}")
    legal = shim.enum_values(obj, prop)
    if not legal:
        raise ValidationError(f"{obj.Name} exposes no {prop} enumeration on this build")
    if value not in legal:
        raise ValidationError(f"{what} {value!r} is not one of {legal}")
    return value


def _name_available(document: object, name: object) -> str:
    """Return the intent-bearing feature name after checking it is a usable, unused name.

    Usable means FreeCAD will accept the name verbatim: a leading digit, punctuation or any
    non-ASCII character is rewritten by ``addObject``, which would create an object under a name
    the caller never asked for.

    :raises ValidationError: the name is missing, not a legal FreeCAD object name, or in use.
    """
    if not isinstance(name, str) or not name:
        raise ValidationError("a feature tool requires a 'name'")
    if not _OBJECT_NAME.match(name):
        raise ValidationError(
            f"{name!r} is not a usable FreeCAD object name; use ASCII letters, digits and "
            "underscores, starting with a letter or underscore"
        )
    if document.getObject(name) is not None:
        raise ValidationError(f"an object named {name} already exists")
    return name


def _add_feature(document: object, body: object, type_id: str, name: str) -> object:
    """Create ``type_id`` named ``name``, label it, and add it to ``body``.

    ``Body.addObject`` validates the feature, inserts it in the tree and advances ``Tip`` for a
    solid feature; the ``Group`` property is written by that call and never here.
    """
    feature = document.addObject(type_id, name)
    if feature.Name != name:
        raise ValidationError(f"{name} is not a usable FreeCAD object name")
    feature.Label = name
    body.addObject(feature)
    return feature


def _finite(value: object) -> float | None:
    """Return ``value`` as a float, or ``None`` when it is not a finite number.

    A degenerate solid can report a NaN or infinite measurement, which no JSON encoder can emit
    and no consumer of the summary schema accepts.
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _shape_summary(obj: object) -> dict | None:
    """Return the created feature's shape summary, or ``None`` when it carries no shape.

    Measurements a degenerate shape reports as non-finite are omitted rather than emitted, so the
    block is always JSON-encodable.
    """
    shape = getattr(obj, "Shape", None)
    is_null = getattr(shape, "isNull", None)
    if shape is None or (is_null is not None and is_null()):
        return None
    bbox = [
        _finite(shape.BoundBox.XLength),
        _finite(shape.BoundBox.YLength),
        _finite(shape.BoundBox.ZLength),
    ]
    summary = {
        "solid_count": len(shape.Solids),
        "face_count": len(shape.Faces),
        "edge_count": len(shape.Edges),
        "vertex_count": len(shape.Vertexes),
        "is_valid": bool(shape.isValid()),
    }
    for field, value in (("volume", _finite(shape.Volume)), ("area", _finite(shape.Area))):
        if value is not None:
            summary[field] = value
    if all(length is not None for length in bbox):
        summary["bbox"] = bbox
    return summary


def _unreadable_state(feature: str) -> dict:
    """A ``feature_state`` block for a feature that could not be graded."""
    return {"schema": "fcb.feature-state/1", "feature": feature, "readable": False}


def _feature_state(document: object, feature: str) -> dict:
    """Read the post-op feature summary, gated on ``verify_shape`` being able to grade it.

    A feature a rollback removed, or whose shape is null or unreadable for any reason, reports
    ``readable: False`` and carries no grading fields rather than a null a consumer would
    dereference. ``schema``, ``feature`` and ``readable`` are present on both paths, and no
    failure to read the state discards the mutation's own envelope.
    """
    try:
        graded = verify.read_shape(document, feature)
    except Exception:  # noqa: BLE001 - an ungradeable feature is reported, never raised
        return _unreadable_state(feature)
    if graded.get("status") != "OK":
        return _unreadable_state(feature)

    try:
        obj = document.getObject(feature)
        summary = _shape_summary(obj) if obj is not None else None
        if summary is None:
            return _unreadable_state(feature)
        body = getattr(obj, "_Body", None)
        tip = getattr(body, "Tip", None) if body is not None else None
        return {
            "schema": "fcb.feature-state/1",
            "feature": feature,
            "readable": True,
            "body": str(body.Name) if body is not None else "",
            "is_tip": tip is not None and str(getattr(tip, "Name", "")) == feature,
            "shape_summary": summary,
        }
    except Exception:  # noqa: BLE001 - an unreadable document is reported, never raised
        return _unreadable_state(feature)


def _feature_mutation(
    registry: DocumentRegistry,
    doc: str | None,
    feature: str,
    label: str,
    tool: str,
    params: dict,
    op: Callable[[object], list[str]],
    audit_sink: object = None,
    precheck: Callable[[object], None] | None = None,
    report: Callable[[object], dict] | None = None,
    state_probe: Callable[[object], object] | None = None,
    deleted: set[str] | None = None,
    recompute_check: Callable[[object], None] | None = None,
    removed_bindings: Collection[tuple[str, str]] = (),
    keep_state: bool = False,
    recompute: bool = True,
) -> ResultEnvelope:
    """Run ``op`` through the mutation bracket and attach the post-op ``feature_state``.

    The document is resolved once and passed into ``run_mutation`` (re-entering the registry lock
    would deadlock), and the document that call returns is rebound into the registry on every
    exit path: the snapshot-restore rollback closes and reopens the document, so a handle left
    pointing at the original object would address a closed document.

    :param feature: the feature whose state the envelope reports; it need not exist yet.
    :param op: applies the typed operation and returns the names of the objects it touched.
    :param precheck: validates the request against the resolved document before the bracket
        opens, so a malformed request raises ``ValidationError`` without writing a snapshot.
    :param report: for an op that creates no shape: reads the fields to add to an ``OK`` result
        from the returned document, in place of ``feature`` and ``feature_state``.
    :param state_probe: reads state the shape fingerprint cannot see; passed to ``run_mutation``.
    :param deleted: the names ``op`` deletes on purpose, filled by ``precheck``; read when the
        bracket opens and passed to ``run_mutation``.
    :param recompute_check: runs after the bracket's recompute; passed to ``run_mutation``.
    :param removed_bindings: the expression bindings ``op`` removes; passed to ``run_mutation``.
    :param keep_state: with ``report``, add ``feature`` and ``feature_state`` to every result and
        let ``report`` add its fields to an ``OK`` one, instead of replacing them.
    :param recompute: ``False`` commits the edit without a recompute or check; its objects join
        the unverified set (AD-5).
    :raises ValidationError: the call carries no confirm authorizing it, or the request is
        malformed; neither writes a snapshot nor opens a transaction.
    """

    step_run = step_mode.active()
    if step_run is not None:
        step_mode.apply_step(
            step_run,
            op,
            precheck,
            deleted,
            removed_bindings,
            recompute_check,
            feature if report is None or keep_state else None,
            lambda document: _feature_state(document, feature),
            report,
        )
        content = {}
        if report is None or keep_state:
            content["feature"] = feature
            content["feature_state"] = _unreadable_state(feature)
        if report is not None:
            content.update(report(step_run.document))
        return step_mode.step_envelope(content)

    rebound: list = []
    if not recompute:
        params = {**params, "recompute": False}

    def call(handle: str, document: object):
        # The close runs before the gate fingerprint: a recomputing bracket would otherwise
        # rebuild the unverified objects and break its own rollback proof.
        refusal, token_digest = unverified.close_before_gate(
            registry, handle, document, tool, recompute, params
        )
        if refusal is not None:
            return document, refusal
        approval, fp_before = confirm.gate_mutation(document, handle, tool, params, token_digest)
        if precheck is not None:
            precheck(document)
        confirm.spend_confirm(approval, params)
        confirm.audit_approval(audit_sink, approval, params)
        rebound.append(document)
        result = transaction.run_mutation(
            document,
            handle,
            label,
            op,
            audit_sink=audit_sink,
            tool=tool,
            params=params,
            fp_before=fp_before,
            state_probe=state_probe,
            deleted=frozenset(deleted or ()),
            recompute_check=recompute_check,
            removed_bindings=removed_bindings,
            recompute=recompute,
        )
        rebound.append(result[0])
        unverified.record_result(registry, handle, result[0], result[1], recompute)
        # The reported state is read here, in the window that produced it: reading it after this
        # one closed would let a concurrent mutation land in between and leave `feature_state`
        # describing a document generation the `mutation` block did not create. `run_mutation`
        # may have reopened the document, so the state is read off what it returned.
        content = result[1].get("structured_content")
        if not isinstance(content, dict):
            content = {}
            result[1]["structured_content"] = content
        if report is None or keep_state:
            content["feature"] = feature
            # A deferred edit rebuilt nothing, so the shape on the object may predate it.
            content["feature_state"] = (
                _feature_state(result[0], feature) if recompute else _unreadable_state(feature)
            )
        if report is not None and result[1]["status"] == "OK":
            content.update(report(result[0]))
        return result

    try:
        _, envelope = registry.with_document(doc, call)
    finally:
        if rebound:
            try:
                registry.rebind(doc, rebound[-1])
            except Exception:  # noqa: BLE001 - a failed rebind must not mask the real outcome
                pass
    return envelope


# --------------------------------------------------------------------------------------------
# Extrudes: pad and pocket
# --------------------------------------------------------------------------------------------


def _extrude_type(feature: object, up_to: object) -> str:
    """Return the extrude ``Type`` string, defaulting to ``Length``, checked against the build.

    The enumeration is never indexed: one of its positions carries a deprecation tombstone.

    :raises ValidationError: ``up_to`` is outside the build's enumeration, or names the retired
        two-length type, whose replacement ``second_length`` the message names.
    """
    # The tombstone spelling itself is a live enumeration member, so it is caught here too.
    if isinstance(up_to, str) and up_to.lstrip("?") == _EXTRUDE_RETIRED_TWO_LENGTHS:
        raise ValidationError(
            f"up_to={_EXTRUDE_RETIRED_TWO_LENGTHS!r} is retired in FreeCAD 1.1; give "
            "'second_length' for a second side opposite the first instead"
        )
    requested = "Length" if up_to is None else up_to
    return _checked_enum(feature, "Type", requested, "up_to")


def _extrude_needs_length(extrude_type: str) -> bool:
    """Whether an extrude of this type is driven by its ``Length`` property."""
    return extrude_type == "Length"


def _precheck_extrude(
    document: object,
    body: object,
    profile: object,
    name: object,
    up_to: object,
    length: object,
    second_length: object,
    midplane: bool,
    taper_angle: object,
    up_to_face: tuple[str, str] | None,
    type_id: str,
) -> None:
    """Validate an extrude request against the resolved document before the bracket opens.

    The type enumeration is read from a scratch instance of the feature type, because the
    enumeration is a property of the class and the real feature does not exist yet.
    """
    _resolve_body(document, body)
    _resolve_sketch(document, profile, "profile")
    _name_available(document, name)
    extrude_type = shim.probe_object(type_id, lambda probe: _extrude_type(probe, up_to))
    if _extrude_needs_length(extrude_type):
        if length is None:
            raise ValidationError(f"up_to={extrude_type!r} is length-driven; 'length' is required")
        _positive_length(length, "length")
    if second_length is not None:
        if midplane:
            raise ValidationError(
                "second_length and midplane are exclusive: midplane splits 'length' evenly "
                "across both sides, while second_length sets the second side's own length"
            )
        _positive_length(second_length, "second_length")
    if taper_angle is not None:
        _bounded_angle(taper_angle, "taper_angle", -90.0, 90.0)
    if up_to_face is not None:
        _resolve_object(document, up_to_face[0], "up_to_face")


def _extrude_tool(
    type_id: str,
    tool: str,
    registry: DocumentRegistry,
    doc: str | None,
    body: str | None,
    profile: str | None,
    name: str | None,
    length: dict | None,
    second_length: dict | None,
    up_to: str | None,
    up_to_face: dict | None,
    reversed_: bool,
    midplane: bool,
    taper_angle: dict | None,
    confirm: dict | None,
    audit_sink: object,
    recompute: bool,
) -> ResultEnvelope:
    """Create one extrude feature (Pad or Pocket) through the mutation bracket."""
    _require_partdesign()
    face = _selector_subelement(up_to_face, "up_to_face") if up_to_face is not None else None

    def precheck(document: object) -> None:
        _precheck_extrude(
            document,
            body,
            profile,
            name,
            up_to,
            length,
            second_length,
            midplane,
            taper_angle,
            face,
            type_id,
        )

    def op(document: object) -> list[str]:
        body_obj = _resolve_body(document, body)
        profile_obj = _resolve_sketch(document, profile, "profile")
        feature = _add_feature(document, body_obj, type_id, name)
        feature.Profile = profile_obj
        feature.Type = _extrude_type(feature, up_to)
        if _extrude_needs_length(feature.Type):
            feature.Length = _length_mm(length, "length")
        if second_length is not None:
            shim.extrude_second_side(feature, _positive_length(second_length, "second_length"))
        if face is not None:
            feature.UpToFace = (_resolve_object(document, face[0], "up_to_face"), [face[1]])
        feature.Reversed = bool(reversed_)
        shim.extrude_symmetric(feature, bool(midplane))
        if taper_angle is not None:
            feature.TaperAngle = _bounded_angle(taper_angle, "taper_angle", -90.0, 90.0)
        hidden = _hide(document, [profile])
        return [feature.Name, body_obj.Name, *hidden]

    params = {
        "doc": doc,
        "body": body,
        "profile": profile,
        "name": name,
        "length": length,
        "second_length": second_length,
        "up_to": up_to,
        "up_to_face": up_to_face,
        "reversed": reversed_,
        "midplane": midplane,
        "taper_angle": taper_angle,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"{tool} {name}",
        tool,
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


def feature_pad(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    profile: str | None = None,
    name: str | None = None,
    length: dict | None = None,
    second_length: dict | None = None,
    up_to: str | None = None,
    up_to_face: dict | None = None,
    reversed: bool = False,  # noqa: A002 - the wire field name
    midplane: bool = False,
    taper_angle: dict | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Pad a sketch profile into the target Body, advancing its ``Tip``.

    ``up_to`` selects the extrude type and defaults to ``"Length"``, which requires a positive
    ``length``; every other value is checked against the build's live ``Type`` enumeration.
    ``midplane`` makes the pad straddle the profile plane, adding half its length to each side
    rather than moving the total volume. ``second_length`` adds a second side of that length
    opposite the first.

    :raises ValidationError: the body or profile is unknown, the name is taken, ``up_to`` is
        outside the build's enumeration or is the retired ``"TwoLengths"``, a length-driven pad
        carries no ``length``, or ``second_length`` is given with ``midplane``.
    """
    return _extrude_tool(
        "PartDesign::Pad",
        "feature_pad",
        registry,
        doc,
        body,
        profile,
        name,
        length,
        second_length,
        up_to,
        up_to_face,
        reversed,
        midplane,
        taper_angle,
        confirm,
        audit_sink,
        recompute,
    )


def feature_pocket(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    profile: str | None = None,
    name: str | None = None,
    length: dict | None = None,
    second_length: dict | None = None,
    up_to: str | None = None,
    up_to_face: dict | None = None,
    reversed: bool = False,  # noqa: A002 - the wire field name
    midplane: bool = False,
    taper_angle: dict | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Cut a pocket from a sketch profile into the target Body, advancing its ``Tip``.

    ``up_to`` selects the extrude type and defaults to ``"Length"``, which requires a positive
    ``length``. ``"ThroughAll"`` cuts the whole body and is a Pocket-only value — the Pad
    enumeration carries a different member at that position, which is why the value is checked
    against the live enumeration of the feature being built. ``second_length`` adds a second side
    of that length opposite the first.

    :raises ValidationError: the body or profile is unknown, the name is taken, ``up_to`` is
        outside the build's enumeration or is the retired ``"TwoLengths"``, a length-driven
        pocket carries no ``length``, or ``second_length`` is given with ``midplane``.
    """
    return _extrude_tool(
        "PartDesign::Pocket",
        "feature_pocket",
        registry,
        doc,
        body,
        profile,
        name,
        length,
        second_length,
        up_to,
        up_to_face,
        reversed,
        midplane,
        taper_angle,
        confirm,
        audit_sink,
        recompute,
    )


# --------------------------------------------------------------------------------------------
# Revolution
# --------------------------------------------------------------------------------------------


def _revolve_axis(document: object, profile_name: object, axis: dict | None) -> tuple[str, str]:
    """Return the validated ``(object, subelement)`` the revolution's ``ReferenceAxis`` names.

    A subelement on the profile sketch itself must be one of the sketch axes the C++ resolver
    recognises; a subelement on any other object is resolved as a shape edge.
    """
    if axis is None:
        raise ValidationError("feature_revolve requires an 'axis' selector")
    target_name, subelement = _selector_subelement(axis, "axis")
    if target_name == profile_name:
        if subelement not in _SKETCH_AXES:
            raise ValidationError(
                f"axis on the profile sketch must be one of {sorted(_SKETCH_AXES)}, "
                f"got {subelement!r}"
            )
        return target_name, subelement
    target = _resolve_object(document, target_name, "axis")
    if subelement in _SKETCH_AXES:
        return target_name, subelement
    shape = _require_shape(target)
    try:
        element = shape.getElement(subelement)
    except Exception as exc:  # noqa: BLE001 - an unresolvable subelement is caller input
        raise ValidationError(f"unresolvable axis selector {subelement!r}: {exc}") from exc
    if getattr(element, "ShapeType", "") != "Edge":
        raise ValidationError(
            f"axis selector {subelement!r} resolves to a "
            f"{getattr(element, 'ShapeType', 'unknown')}, not an Edge"
        )
    return target_name, subelement


def _check_two_angles(up_to: str | None, second_angle: object) -> None:
    """Check the revolution's second angle against the type that reads it.

    FreeCAD only reads ``Angle2`` for the two-angle revolution type and marks it read-only
    otherwise, so a second angle supplied for any other type would be discarded, and a two-angle
    revolution without one would silently take the property's build default.

    :raises ValidationError: exactly one of the two-angle type and ``second_angle`` is present.
    """
    two_angles = up_to == _REVOLVE_TWO_ANGLES
    if second_angle is not None and not two_angles:
        raise ValidationError(
            f"second_angle is only read when up_to={_REVOLVE_TWO_ANGLES!r}; got up_to={up_to!r}"
        )
    if two_angles and second_angle is None:
        raise ValidationError(
            f"up_to={_REVOLVE_TWO_ANGLES!r} is driven by two angles; 'second_angle' is required"
        )


def feature_revolve(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    profile: str | None = None,
    name: str | None = None,
    axis: dict | None = None,
    angle: dict | None = None,
    second_angle: dict | None = None,
    up_to: str | None = None,
    reversed: bool = False,  # noqa: A002 - the wire field name
    midplane: bool = False,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Revolve a sketch profile about an axis into the target Body.

    ``axis`` is a selector naming either one of the profile sketch's own axes
    (``V_Axis``/``H_Axis``/``N_Axis``) or an edge on another object; it is written to
    ``ReferenceAxis``, from which FreeCAD computes the read-only ``Base`` and ``Axis``.
    ``angle`` carries ``deg`` and is applied in degrees.

    :raises ValidationError: the body, profile or axis target is unknown, the axis subelement is
        not a sketch axis or an edge, the name is taken, or ``up_to`` is outside the build's
        enumeration.
    """
    _require_partdesign()

    def precheck(document: object) -> None:
        _resolve_body(document, body)
        _resolve_sketch(document, profile, "profile")
        _name_available(document, name)
        _revolve_axis(document, profile, axis)
        if angle is not None:
            _bounded_angle(angle, "angle", 0.0, 360.0, include_high=True)
        if second_angle is not None:
            _bounded_angle(second_angle, "second_angle", 0.0, 360.0, include_high=True)
        resolved = None
        if up_to is not None:
            resolved = shim.probe_object(
                "PartDesign::Revolution",
                lambda probe: _checked_enum(probe, "Type", up_to, "up_to"),
            )
        _check_two_angles(resolved, second_angle)

    def op(document: object) -> list[str]:
        body_obj = _resolve_body(document, body)
        profile_obj = _resolve_sketch(document, profile, "profile")
        axis_name, subelement = _revolve_axis(document, profile, axis)
        feature = _add_feature(document, body_obj, "PartDesign::Revolution", name)
        feature.Profile = profile_obj
        feature.ReferenceAxis = (_resolve_object(document, axis_name, "axis"), [subelement])
        if up_to is not None:
            feature.Type = _checked_enum(feature, "Type", up_to, "up_to")
        if angle is not None:
            feature.Angle = _bounded_angle(angle, "angle", 0.0, 360.0, include_high=True)
        if second_angle is not None:
            feature.Angle2 = _bounded_angle(
                second_angle, "second_angle", 0.0, 360.0, include_high=True
            )
        feature.Reversed = bool(reversed)
        shim.extrude_symmetric(feature, bool(midplane))
        hidden = _hide(document, [profile])
        return [feature.Name, body_obj.Name, *hidden]

    params = {
        "doc": doc,
        "body": body,
        "profile": profile,
        "name": name,
        "axis": axis,
        "angle": angle,
        "second_angle": second_angle,
        "up_to": up_to,
        "reversed": reversed,
        "midplane": midplane,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"revolve {name}",
        "feature_revolve",
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


# --------------------------------------------------------------------------------------------
# Loft and sweep
# --------------------------------------------------------------------------------------------

# Cost limits. Both OCC builds hold the Python interpreter lock, so the bridge timeout cannot stop
# a slow one; the request is measured and refused before the bracket instead. Timings are whole
# `recompute` calls on a development host, FreeCAD 1.1.4.
#
# A loft section has a size: its edges, a BSpline edge counting its poles. ThruSections cost grows
# with the square of the larger section of each neighbouring pair, so the loft cost is the sum of
# max(size, next size) squared over consecutive sections (the last back to the first when
# closed). Measured recompute, smooth: circle to 1,000-gon (1,000,000) 9.3 s; circle to 1,400-gon
# (1,960,000) 20 s; two 1,000-gons (1,000,000) 5.7 s; two 1,400-gons 11 s; two 2,000-gons 24 s;
# 40 sections of 200 edges (1,560,000) 4.6 s; 500 sections of 16 edges (128,000) 0.64 s. A
# circle to an n-gon is the slowest layout, so the limit is set on it. Whole tool call at the
# limit: circle to 1,000-gon 13.2 s; two 1,000-gons 10.6 s; 500 sections of 44-gons (966,064,
# both limits, the slowest accepted loft) 13.7 s; 24 sections of 200 edges (920,000) 5.2 s.
_LOFT_MAX_COST = 1_000_000
# Sections are bounded on their own, because the tool call also spends time per section:
# smooth loft of 100 circles 0.09 s, 500 circles 1.6 s, 1,500 circles 19 s.
_LOFT_MAX_SECTIONS = 500
# Sweep cost units are profile units times spine units. A profile edge counts its poles (1 for
# any other curve); a spine edge counts 1 plus a tenth of its poles, rounded down. Recompute:
# 100 profile edges along 100 spine lines (10,000) 5.8 s; 200 along 200 (40,000) 69 s; a circle
# along 10,000 lines 32 s through the tool; 250 edges along a 25-turn helix of 392 poles (10,000)
# 18 s. Whole tool call at the limit: a circle along 3,000 lines 9.3 s; 30 edges along 100 lines
# 2.5 s; 8 edges along 375 lines 2.3 s; 35 edges along a 25-turn helix of 770 poles (2,730) 1.1 s.
_SWEEP_MAX_COST = 3000
_SWEEP_POLES_PER_UNIT = 10

# Only BSpline-like spine edges are sampled (a line or an analytic curve cannot reverse), and at
# most _SPINE_MAX_SAMPLED_EDGES of them, so the check itself stays short.
# A spine edge is sampled at this many parameters. A BSpline that doubles back on itself has a
# point of zero velocity: an AdditivePipe over one held the interpreter for more than 280 s
# (8 points through x = 0.5 i cos(0.3 i)). Its consecutive tangents flip to dot = -1.0; every
# legitimate spine tried (helix, sine, hairpin, circle, 100-segment polyline) stays above 0.98.
_SPINE_TANGENT_SAMPLES = 400
_SPINE_MAX_SAMPLED_EDGES = 100
# A long helix turns a quarter turn between two of 400 samples after about 100 turns, which
# reads as a reversal, so an edge is sampled eight times per pole (a pole spans well under a
# quarter turn) when that is more than 400: a 120-turn helix of 3,330 poles builds valid in
# 0.85 s. The total is bounded.
_SPINE_SAMPLES_PER_POLE = 8
_SPINE_MAX_SAMPLES = 100_000

_SWEEP_MODES = {"standard": "Standard", "frenet": "Frenet"}
_SPINE_SHAPE_TYPES = frozenset({"Edge", "Wire"})


class LoftSweepRefusal(CodedValidationError):
    """A refused ``feature_loft`` or ``feature_sweep`` request, carrying its ``detail.code``."""


def _require_bool(value: object, what: str) -> bool:
    if not isinstance(value, bool):
        raise ValidationError(f"{what} must be true or false, got {value!r}")
    return value


def _edge_poles(edge: object) -> int:
    """Return the pole count of a BSpline-like edge, or 0 for any other curve."""
    try:
        return len(edge.Curve.getPoles())
    except Exception:  # noqa: BLE001 - a curve that cannot report poles counts as plain
        return 0


def _section_shape(document: object, name: object, what: str) -> object:
    """Return the shape of the sketch ``name``, which must carry at least one wire."""
    sketch = _resolve_sketch(document, name, what)
    shape = _require_shape(sketch)
    if not shape.Wires:
        raise ValidationError(f"{what} {name} carries no wire")
    return shape


def _require_base_to_subtract(document: object, body: object, subtractive: bool, tool: str) -> None:
    """Refuse a subtractive loft or sweep in a Body that holds no solid yet.

    FreeCAD's loft adds its solid in that case instead of cutting, so the result would grow the
    Body; its sweep fails at recompute.

    :raises LoftSweepRefusal: ``loft.nothing_to_subtract`` or ``sweep.nothing_to_subtract``.
    """
    if subtractive and getattr(_resolve_body(document, body), "Tip", None) is None:
        raise LoftSweepRefusal(
            f"{tool}.nothing_to_subtract",
            f"subtractive {tool} needs a solid in the Body to cut from: {body} holds none",
        )


# A built solid must add or remove at least this much volume (mm^3); a sweep whose spine lies in
# the profile plane gives -1.4e-13.
_MIN_VOLUME_CHANGE = 1e-6
# Volumes of a large Body carry integration noise that grows with the volume.
_RELATIVE_VOLUME_NOISE = 1e-9


# The Boolean-operation check finds self-intersections that isValid() misses (a profile wider than
# the bend of its spine). It holds the interpreter lock, and its time follows the geometry, not the
# face count: a 1,002-face loft took 18.6 s, and a 3-face sweep along a 25-turn helix (770 poles)
# did not finish in 50 s. It runs only when no input edge and no edge of the Body's earlier shape is
# BSpline-like and the result has at most this many faces. A 292-face loft with the check took 3.1 s
# as a whole call; 100 sections of 100 edges (102 faces) took 0.56 s for the check alone. A
# self-intersecting result built from BSpline inputs is not detected.
_BOP_CHECK_MAX_FACES = 300


def _require_clean_bop_check(feature_name: str, shape: object, code: str) -> None:
    """Fail on a Boolean-operation check error, ignoring continuity notes.

    A smooth BSpline sweep reports ``BOPAlgo GeomAbs_C0`` for edges and faces of a valid solid;
    those lines are notes about continuity, not defects.
    """
    try:
        shape.check(True)
    except Exception as exc:  # noqa: BLE001 - FreeCAD raises one error carrying every finding
        lines = [
            line
            for line in str(exc).splitlines()
            if line.strip() and "following errors" not in line
        ]
        if not lines or any("GeomAbs_" not in line for line in lines):
            raise transaction.RecomputeFailure(
                code, f"{feature_name} fails the shape check: {exc}"
            ) from exc


def _solid_result_check(
    feature_name: str, subtractive: bool, code: str, inputs: list[object]
) -> Callable[..., None]:
    """Return a recompute check that the new feature is a valid solid that changed the Body.

    A repeat (``repeat=True``, a batch running it again after a later step) skips the Boolean-
    operation check, which can hold the interpreter for seconds on a large shape.

    FreeCAD reports a degenerate sweep or loft as up to date: a spine in the profile plane builds
    a zero-volume shape, a subtractive cut that misses the Body removes nothing, and a
    self-intersecting sweep leaves a shape that fails the Boolean-operation check.
    """

    def check(document: object, repeat: bool = False) -> None:
        feature = document.getObject(feature_name)
        shape = getattr(feature, "Shape", None)
        if shape is None or shape.isNull():
            raise transaction.RecomputeFailure(code, f"{feature_name} built no shape")
        if not shape.isValid():
            raise transaction.RecomputeFailure(code, f"{feature_name} built an invalid shape")
        if len(shape.Solids) != 1:
            raise transaction.RecomputeFailure(
                code, f"{feature_name} built {len(shape.Solids)} solids, not one"
            )
        base = getattr(feature, "BaseFeature", None)
        base_shape = getattr(base, "Shape", None)
        base_volume = 0.0 if base_shape is None or base_shape.isNull() else base_shape.Volume
        changed = base_volume - shape.Volume if subtractive else shape.Volume - base_volume
        if changed <= max(
            _MIN_VOLUME_CHANGE, _RELATIVE_VOLUME_NOISE * max(base_volume, shape.Volume)
        ):
            verb = "removed" if subtractive else "added"
            raise transaction.RecomputeFailure(
                code, f"{feature_name} {verb} no volume ({changed:g} mm^3)"
            )
        shapes = [getattr(document.getObject(name), "Shape", None) for name in inputs]
        if (
            not repeat
            and len(shape.Faces) <= _BOP_CHECK_MAX_FACES
            and not _has_bspline_edge([*shapes, base_shape])
        ):
            _require_clean_bop_check(feature_name, shape, code)

    return step_mode.repeatable(check)


def _has_bspline_edge(shapes: list[object]) -> bool:
    return any(
        shape is not None and not shape.isNull() and any(map(_edge_poles, shape.Edges))
        for shape in shapes
    )


def _hide(document: object, names: list[object]) -> list[str]:
    """Hide the sketches a feature consumed, as the GUI does; return the hidden names."""
    hidden = []
    for name in names:
        obj = document.getObject(name) if isinstance(name, str) else None
        if obj is not None and str(getattr(obj, "TypeId", "")).startswith("Sketcher::"):
            obj.Visibility = False
            hidden.append(obj.Name)
    return hidden


def _loft_sections(document: object, profile: object, sections: object) -> list[object]:
    """Return the section shapes after checking the section list against the profile.

    :raises ValidationError: the list is empty or malformed, repeats a sketch, holds the profile,
        or names a sketch whose wire count differs from the profile's (FreeCAD raises at
        recompute for that).
    """
    if not isinstance(sections, list) or not sections:
        raise LoftSweepRefusal(
            "loft.invalid_sections", "sections must be a non-empty list of sketch names"
        )
    if len(sections) > _LOFT_MAX_SECTIONS:
        raise LoftSweepRefusal(
            "loft.too_complex",
            f"{len(sections)} sections is above the limit of {_LOFT_MAX_SECTIONS}: loft fewer "
            "sections",
        )
    if len(set(map(str, sections))) != len(sections):
        raise LoftSweepRefusal("loft.invalid_sections", "sections must not repeat a sketch")
    if profile in sections:
        raise LoftSweepRefusal(
            "loft.invalid_sections", f"sections must not hold the profile {profile}"
        )
    wanted = len(_section_shape(document, profile, "profile").Wires)
    shapes = []
    for section in sections:
        shape = _section_shape(document, section, "section")
        if len(shape.Wires) != wanted:
            raise LoftSweepRefusal(
                "loft.wire_count_mismatch",
                f"section {section} has {len(shape.Wires)} wires, the profile has {wanted}; "
                "every section needs the same number of wires",
            )
        shapes.append(shape)
    return shapes


def _section_size(shape: object) -> int:
    return sum(_edge_poles(edge) or 1 for edge in shape.Edges)


def _loft_cost(shapes: list[object], closed: bool = False) -> int:
    sizes = [_section_size(shape) for shape in shapes]
    pairs = list(zip(sizes, sizes[1:]))
    if closed and len(sizes) > 2:
        pairs.append((sizes[-1], sizes[0]))
    return sum(max(pair) ** 2 for pair in pairs)


def feature_loft(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    profile: str | None = None,
    sections: list[str] | None = None,
    name: str | None = None,
    ruled: bool = False,
    closed: bool = False,
    subtractive: bool = False,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Loft through the profile sketch and the section sketches, in the order given.

    ``ruled`` joins consecutive sections with straight surfaces; ``closed`` also joins the last
    section back to the profile and needs at least two sections (FreeCAD resets it silently
    otherwise). ``subtractive`` removes the lofted solid from the Body.

    :raises ValidationError: an input is unknown or not a sketch, or a flag is not a boolean.
    :raises LoftSweepRefusal: ``loft.invalid_sections`` (empty, repeated, or holding the
        profile), ``loft.wire_count_mismatch``, ``loft.closed_needs_sections``,
        ``loft.nothing_to_subtract`` or ``loft.too_complex`` (too many sections, or the sections
        cost more than the limit).
    """
    _require_partdesign()

    def precheck(document: object) -> None:
        _resolve_body(document, body)
        _name_available(document, name)
        shapes = _loft_sections(document, profile, sections)
        _require_bool(ruled, "ruled")
        _require_bool(subtractive, "subtractive")
        if _require_bool(closed, "closed") and len(sections) < 2:
            raise LoftSweepRefusal(
                "loft.closed_needs_sections",
                "closed needs at least 2 sections: FreeCAD ignores it for a single section",
            )
        cost = _loft_cost([_section_shape(document, profile, "profile"), *shapes], closed)
        if cost > _LOFT_MAX_COST:
            raise LoftSweepRefusal(
                "loft.too_complex",
                f"the sections cost {cost} units (the larger section of each neighbouring pair, "
                f"squared; a BSpline edge counts its poles), above the limit of {_LOFT_MAX_COST}: "
                "loft fewer or simpler sections",
            )
        _require_base_to_subtract(document, body, subtractive, "loft")

    def op(document: object) -> list[str]:
        body_obj = _resolve_body(document, body)
        type_id = "PartDesign::SubtractiveLoft" if subtractive else "PartDesign::AdditiveLoft"
        feature = _add_feature(document, body_obj, type_id, name)
        feature.Profile = _resolve_sketch(document, profile, "profile")
        feature.Sections = [(_resolve_sketch(document, s, "section"), [""]) for s in sections]
        feature.Ruled = ruled
        feature.Closed = closed
        hidden = _hide(document, [profile, *sections])
        return [feature.Name, body_obj.Name, *hidden]

    params = {
        "doc": doc,
        "body": body,
        "profile": profile,
        "sections": sections,
        "name": name,
        "ruled": ruled,
        "closed": closed,
        "subtractive": subtractive,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"loft {name}",
        "feature_loft",
        params,
        op,
        audit_sink,
        precheck,
        recompute_check=_solid_result_check(
            name, subtractive, "loft.invalid_result", [profile, *sections]
        ),
        recompute=recompute,
    )


def _spine_target(document: object, spine: object) -> tuple[object, str, list[object]]:
    """Return ``(object, subelement, edges)`` for a sweep spine.

    ``spine`` is a sketch Name, or a ``mapped_name`` selector naming one Edge, or a whole object
    (no ``mapped_name``). A whole object must be an Edge, a Wire or a compound of those.

    :raises ValidationError: the spine is unknown or, for a string, not a sketch.
    :raises LoftSweepRefusal: ``sweep.invalid_spine``: a Body, a subelement that is not an Edge,
        or a whole object that is not an edge, a wire or a compound of those.
    """
    if isinstance(spine, str):
        obj = _resolve_sketch(document, spine, "spine")
        subelement = ""
    else:
        obj_name, subelement = _selector_subelement(spine, "spine", whole_object=True)
        obj = _resolve_object(document, obj_name, "spine")
        if str(getattr(obj, "TypeId", "")) == _BODY_TYPE:
            raise LoftSweepRefusal("sweep.invalid_spine", f"spine must not be a Body: {obj_name}")
    shape = _require_shape(obj)
    if subelement:
        try:
            element = shape.getElement(subelement)
        except Exception as exc:  # noqa: BLE001 - an unresolvable subelement is caller input
            raise LoftSweepRefusal(
                "sweep.invalid_spine", f"unresolvable spine selector {subelement!r}: {exc}"
            ) from exc
        if getattr(element, "ShapeType", "") != "Edge":
            raise LoftSweepRefusal(
                "sweep.invalid_spine",
                f"spine selector {subelement!r} resolves to a "
                f"{getattr(element, 'ShapeType', 'unknown')}, not an Edge",
            )
        return obj, subelement, [element]
    kinds = {shape.ShapeType}
    if shape.ShapeType == "Compound":
        kinds = {sub.ShapeType for sub in shape.SubShapes}
    if not shape.Edges or not kinds <= _SPINE_SHAPE_TYPES:
        raise LoftSweepRefusal(
            "sweep.invalid_spine",
            f"spine {obj.Name} is a {shape.ShapeType}; a spine must be an edge or a wire",
        )
    return obj, "", list(shape.Edges)


def _spine_name(spine: object) -> object:
    return spine.get("object") if isinstance(spine, dict) else spine


def _check_spine_tangents(edges: list[object]) -> None:
    """Refuse a spine edge whose direction reverses between two samples.

    :raises LoftSweepRefusal: ``sweep.degenerate_spine``, or ``sweep.too_complex`` when the
        spine holds more curved edges than the check samples.
    """
    curved = [edge for edge in edges if _edge_poles(edge)]
    if len(curved) > _SPINE_MAX_SAMPLED_EDGES:
        raise LoftSweepRefusal(
            "sweep.too_complex",
            f"the spine holds {len(curved)} BSpline edges, above the limit of "
            f"{_SPINE_MAX_SAMPLED_EDGES}: use fewer spine edges",
        )
    samples = [
        max(_SPINE_TANGENT_SAMPLES, _SPINE_SAMPLES_PER_POLE * _edge_poles(edge)) for edge in curved
    ]
    if sum(samples) > _SPINE_MAX_SAMPLES:
        raise LoftSweepRefusal(
            "sweep.too_complex",
            f"the spine needs {sum(samples)} tangent samples, above the limit of "
            f"{_SPINE_MAX_SAMPLES}: use fewer or simpler spine edges",
        )
    for edge, count in zip(curved, samples, strict=True):
        first, last = edge.ParameterRange
        previous = None
        for index in range(count + 1):
            parameter = first + (last - first) * index / count
            try:
                tangent = edge.tangentAt(parameter)
            except Exception as exc:  # noqa: BLE001 - no tangent means zero velocity
                raise LoftSweepRefusal(
                    "sweep.degenerate_spine",
                    f"the spine has no tangent at parameter {parameter:g}: {exc}",
                ) from exc
            if previous is not None and previous.dot(tangent) < 0.0:
                raise LoftSweepRefusal(
                    "sweep.degenerate_spine",
                    "the spine doubles back on itself inside one edge; FreeCAD cannot sweep "
                    "along it and would hold the bridge. Split it into separate edges or "
                    "redraw it",
                )
            previous = tangent


def _sweep_cost(profile_shape: object, spine_edges: list[object]) -> int:
    profile_units = sum(_edge_poles(edge) or 1 for edge in profile_shape.Edges)
    spine_units = sum(1 + _edge_poles(edge) // _SWEEP_POLES_PER_UNIT for edge in spine_edges)
    return profile_units * spine_units


def feature_sweep(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    profile: str | None = None,
    spine: str | dict | None = None,
    name: str | None = None,
    mode: str = "standard",
    subtractive: bool = False,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Sweep the profile sketch along a spine.

    ``spine`` is a sketch Name or a selector for one Edge or a whole edge or wire object.
    ``mode`` ``"standard"`` keeps the profile's orientation by the Standard law; ``"frenet"``
    follows the Frenet trihedron of the spine. ``subtractive`` removes the swept solid from the
    Body.

    :raises ValidationError: an input is unknown or not a sketch, or a flag is not a boolean.
    :raises LoftSweepRefusal: ``sweep.invalid_spine`` (the profile, a Body, or not an edge or
        wire), ``sweep.invalid_mode``, ``sweep.nothing_to_subtract``, ``sweep.too_complex`` or
        ``sweep.degenerate_spine``.
    """
    _require_partdesign()

    def member() -> str:
        if not isinstance(mode, str) or mode not in _SWEEP_MODES:
            raise LoftSweepRefusal(
                "sweep.invalid_mode", f"mode must be one of {sorted(_SWEEP_MODES)}, got {mode!r}"
            )
        return _SWEEP_MODES[mode]

    def precheck(document: object) -> None:
        _resolve_body(document, body)
        _name_available(document, name)
        profile_shape = _section_shape(document, profile, "profile")
        obj, _, edges = _spine_target(document, spine)
        if obj.Name == profile:
            raise LoftSweepRefusal("sweep.invalid_spine", "spine must not be the profile sketch")
        _require_bool(subtractive, "subtractive")
        resolved = member()
        shim.probe_object(
            "PartDesign::AdditivePipe",
            lambda probe: _checked_enum(probe, "Mode", resolved, "mode"),
        )
        cost = _sweep_cost(profile_shape, edges)
        if cost > _SWEEP_MAX_COST:
            raise LoftSweepRefusal(
                "sweep.too_complex",
                f"the profile and spine cost {cost} units (profile units times spine units), "
                f"above the limit of {_SWEEP_MAX_COST}: use a simpler profile or spine",
            )
        _require_base_to_subtract(document, body, subtractive, "sweep")
        _check_spine_tangents(edges)

    def op(document: object) -> list[str]:
        body_obj = _resolve_body(document, body)
        type_id = "PartDesign::SubtractivePipe" if subtractive else "PartDesign::AdditivePipe"
        feature = _add_feature(document, body_obj, type_id, name)
        feature.Profile = _resolve_sketch(document, profile, "profile")
        obj, subelement, _ = _spine_target(document, spine)
        feature.Spine = (obj, [subelement])
        feature.Mode = _checked_enum(feature, "Mode", member(), "mode")
        hidden = _hide(document, [profile, obj.Name])
        return [feature.Name, body_obj.Name, *hidden]

    params = {
        "doc": doc,
        "body": body,
        "profile": profile,
        "spine": spine,
        "name": name,
        "mode": mode,
        "subtractive": subtractive,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"sweep {name}",
        "feature_sweep",
        params,
        op,
        audit_sink,
        precheck,
        recompute_check=_solid_result_check(
            name, subtractive, "sweep.invalid_result", [profile, _spine_name(spine)]
        ),
        recompute=recompute,
    )


# --------------------------------------------------------------------------------------------
# Hole
# --------------------------------------------------------------------------------------------


def _is_threading(thread_type: str) -> bool:
    """Whether a resolved ``ThreadType`` member describes a thread rather than a plain bore."""
    return thread_type.strip().casefold() != _HOLE_NO_THREAD.casefold()


def _apply_hole_thread(feature: object, thread_type: object, cut_type: object) -> str | None:
    """Set the hole's thread type first, then the enumerations it re-populates.

    ``Hole::onChanged`` rewrites ``HoleCutType``, ``ThreadSize``, ``ThreadClass`` and
    ``ThreadFit`` on every ``ThreadType`` write, so a dependent value is only meaningful once
    the thread type it belongs to is in place. ``Threaded`` is only written for a threading type:
    FreeCAD makes the property read-only and clears it for the unthreaded member itself.

    :return: the resolved thread type, or ``None`` when none was requested.
    """
    resolved = None
    if thread_type is not None:
        resolved = _checked_enum(feature, "ThreadType", thread_type, "thread_type")
        feature.ThreadType = resolved
        if _is_threading(resolved):
            feature.Threaded = True
    if cut_type is not None:
        feature.HoleCutType = _checked_enum(feature, "HoleCutType", cut_type, "cut_type")
    return resolved


def feature_hole(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    profile: str | None = None,
    name: str | None = None,
    diameter: dict | None = None,
    depth: dict | None = None,
    depth_type: str | None = None,
    thread_type: str | None = None,
    cut_type: str | None = None,
    cut_diameter: dict | None = None,
    cut_depth: dict | None = None,
    reversed: bool = False,  # noqa: A002 - the wire field name
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Drill a PartDesign Hole from a sketch profile into the target Body.

    ``depth_type`` defaults to ``"Dimension"``, which requires a positive ``depth``;
    ``"ThroughAll"`` cuts the whole body. ``thread_type`` is applied before ``cut_type``, because
    FreeCAD re-populates the cut-type enumeration from the thread type, so the legal cut types
    depend on which thread was selected. A threaded hole's diameter comes from the thread size
    tables, so ``diameter`` and a threading ``thread_type`` cannot be combined.

    :raises ValidationError: the body or profile is unknown, the name is taken, an enumerated
        value is outside the build's live enumeration for that property, a dimensioned hole
        carries no ``depth``, or ``diameter`` is combined with a threading ``thread_type``.
    """
    _require_partdesign()

    def _validate_enums(probe: object) -> tuple[str, str | None]:
        """Check every enumerated value against ``probe``.

        :return: the resolved ``(depth_type, thread_type)``; the thread type is ``None`` when
            none was requested.
        """
        resolved = _checked_enum(
            probe, "DepthType", "Dimension" if depth_type is None else depth_type, "depth_type"
        )
        return resolved, _apply_hole_thread(probe, thread_type, cut_type)

    def precheck(document: object) -> None:
        _resolve_body(document, body)
        _resolve_sketch(document, profile, "profile")
        _name_available(document, name)
        resolved, thread = shim.probe_object("PartDesign::Hole", _validate_enums)
        if diameter is not None:
            if thread is not None and _is_threading(thread):
                raise ValidationError(
                    f"'diameter' cannot be combined with thread_type={thread!r}: FreeCAD sizes a "
                    "threaded hole from its ThreadSize table entry, so the requested diameter is "
                    "stored but never reaches the geometry. Drop 'diameter', or use "
                    "thread_type='None' to drill a plain bore."
                )
            _positive_length(diameter, "diameter")
        if resolved == "Dimension":
            if depth is None:
                raise ValidationError("depth_type='Dimension' is depth-driven; 'depth' is required")
            _positive_length(depth, "depth")
        if cut_diameter is not None:
            _positive_length(cut_diameter, "cut_diameter")
        if cut_depth is not None:
            _positive_length(cut_depth, "cut_depth")

    def op(document: object) -> list[str]:
        body_obj = _resolve_body(document, body)
        profile_obj = _resolve_sketch(document, profile, "profile")
        feature = _add_feature(document, body_obj, "PartDesign::Hole", name)
        feature.Profile = profile_obj
        feature.DepthType = _checked_enum(
            feature, "DepthType", "Dimension" if depth_type is None else depth_type, "depth_type"
        )
        if diameter is not None:
            feature.Diameter = _positive_length(diameter, "diameter")
        if feature.DepthType == "Dimension":
            feature.Depth = _positive_length(depth, "depth")
        _apply_hole_thread(feature, thread_type, cut_type)
        if cut_diameter is not None:
            feature.HoleCutDiameter = _positive_length(cut_diameter, "cut_diameter")
        if cut_depth is not None:
            feature.HoleCutDepth = _positive_length(cut_depth, "cut_depth")
        feature.Reversed = bool(reversed)
        hidden = _hide(document, [profile])
        return [feature.Name, body_obj.Name, *hidden]

    params = {
        "doc": doc,
        "body": body,
        "profile": profile,
        "name": name,
        "diameter": diameter,
        "depth": depth,
        "depth_type": depth_type,
        "thread_type": thread_type,
        "cut_type": cut_type,
        "cut_diameter": cut_diameter,
        "cut_depth": cut_depth,
        "reversed": reversed,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"hole {name}",
        "feature_hole",
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


# --------------------------------------------------------------------------------------------
# Dress-ups: fillet and chamfer
# --------------------------------------------------------------------------------------------


def _edge_survives_continuity(edge: object, faces: list) -> bool:
    """Whether ``edge``'s two adjacent faces meet at a crease FreeCAD keeps.

    FreeCAD keeps only edges whose face-to-face continuity is ``C0``; a tangent join is a higher
    continuity and is dropped. Tangency is measured by comparing the two surface normals at a
    point on the edge, which is the observable form of that condition.

    The measurement fails closed: an edge whose normals cannot be read — a missing parameter
    range or surface, or a parameterisation that will not invert, as periodic and seam surfaces
    routinely will not — is reported as not surviving. Treating an unmeasurable edge as a keeper
    would reinstate the silent drop the guard exists to prevent.
    """
    parameters = getattr(edge, "ParameterRange", None)
    if not parameters or len(parameters) != 2:
        return False
    try:
        point = edge.valueAt((float(parameters[0]) + float(parameters[1])) / 2.0)
    except Exception:  # noqa: BLE001 - an edge that cannot be sampled cannot be measured
        return False
    normals = []
    for face in faces:
        surface = getattr(face, "Surface", None)
        if surface is None:
            return False
        try:
            u, v = surface.parameter(point)
            normals.append(face.normalAt(u, v))
        except Exception:  # noqa: BLE001 - a normal that cannot be read cannot prove a crease
            return False
    # Parallel normals are a tangent join; anti-parallel normals are a fold, which is a crease.
    return normals[0].dot(normals[1]) < _TANGENT_DOT


def _dropped_dressup_edges(shape: object, subelements: list[str]) -> list[str]:
    """Return the requested subelements a dress-up cannot be shown to keep.

    ``DressUp::getContinuousEdges`` drops, with no error and no return value, any edge that does
    not have exactly two adjacent faces and any edge whose two faces meet at a continuity above
    ``C0``. A dress-up built from a selection those checks thinned still reports ``Up-to-date``
    and a valid shape, so the committed feature would silently ignore part of the request.

    An edge is returned when it fails either check and also when its continuity cannot be
    measured at all, so the result is every edge not positively shown to survive rather than only
    those proven to be dropped.

    :raises ValidationError: a subelement is unresolvable or does not name an edge.
    """
    import Part

    dropped = []
    for subelement in subelements:
        try:
            element = shape.getElement(subelement)
        except Exception as exc:  # noqa: BLE001 - an unresolvable subelement is caller input
            raise ValidationError(f"unresolvable edge selector {subelement!r}: {exc}") from exc
        if getattr(element, "ShapeType", "") != "Edge":
            raise ValidationError(
                f"edge selector {subelement!r} resolves to a "
                f"{getattr(element, 'ShapeType', 'unknown')}, not an Edge"
            )
        faces = shape.ancestorsOfType(element, Part.Face)
        if len(faces) != _DRESSUP_ADJACENT_FACES:
            dropped.append(subelement)
            continue
        if not _edge_survives_continuity(element, faces):
            dropped.append(subelement)
    return dropped


def _dressup_base(
    document: object, body: object, base: object, edges: object
) -> tuple[str, list[str]]:
    """Return the validated ``(base_name, subelements)`` a dress-up's ``Base`` will name.

    The base must already belong to ``body``: FreeCAD only warns when a dress-up links out of
    its Body's scope, leaving a feature whose reference the tree does not own.

    The base must also be the Body's ``Tip``. The new feature becomes the Tip and its solid is
    built from its base alone, so a base below the Tip would silently drop every feature after
    it. FreeCAD's GUI allows that; this bridge refuses it.

    Every requested edge is checked against the base shape's own topology and rejected when
    FreeCAD would drop it, so a dress-up that would ignore part of the selection never opens a
    transaction.
    """
    if not isinstance(edges, list) or not edges:
        raise ValidationError("a dress-up requires a non-empty 'edges' list")
    base_obj = _resolve_object(document, base, "base")
    members = {obj.Name for obj in list(getattr(body, "Group", []) or [])}
    if base_obj.Name not in members:
        raise ValidationError(
            f"dress-up base {base_obj.Name} is not in Body {body.Name}; "
            f"name a feature the Body owns ({sorted(members)})"
        )
    tip = getattr(body, "Tip", None)
    tip_name = str(getattr(tip, "Name", "")) if tip is not None else ""
    if base_obj.Name != tip_name:
        raise ValidationError(
            f"dress-up base {base_obj.Name} is not the Tip of Body {body.Name}; the Tip is "
            f"{tip_name or 'unset'}. A dress-up builds from its base alone, so it would drop "
            "every feature after the base; name the Tip as the base"
        )
    shape = _require_shape(base_obj)
    subelements: list[str] = []
    for index, selector in enumerate(edges):
        target_name, subelement = _selector_subelement(selector, f"edges[{index}]")
        if target_name != base_obj.Name:
            raise ValidationError(
                f"edges[{index}] names {target_name}, not the dress-up base {base_obj.Name}"
            )
        if subelement in subelements:
            raise ValidationError(f"edges[{index}] repeats {subelement}")
        subelements.append(subelement)
    dropped = _dropped_dressup_edges(shape, subelements)
    if dropped:
        raise ValidationError(
            f"{len(dropped)} of {len(subelements)} requested edge(s) on {base_obj.Name} cannot "
            f"be shown to survive the dress-up: {dropped}; each needs exactly two adjacent faces "
            "meeting at a measurable crease, and FreeCAD drops the rest without reporting it"
        )
    return base_obj.Name, subelements


def _check_dressed_every_edge(feature: object, subelements: list[str], base_faces: int) -> None:
    """Raise when the built dress-up covered fewer edges than were requested.

    Each dressed edge becomes one new face, so a clean dress-up of ``n`` edges adds exactly ``n``
    faces. ``getContinuousEdges`` drops an edge it will not dress without an error and without a
    return value, leaving the feature ``Valid`` and ``Up-to-date``, so the face count is the only
    signal that the committed feature is thinner than the request.

    This counts what FreeCAD actually did rather than predicting it, so it holds for every reason
    an edge is dropped, including the face-to-face continuity Python cannot read. It runs inside
    the transaction, so the enclosing bracket rolls the feature back and proves it.

    A feature whose recompute failed is left alone: it carries no usable shape, and the bracket's
    own validity sweep reports that failure with the engine's message. Counting faces there would
    replace a ``RECOMPUTE_ERROR`` with a misleading dropped-edge verdict.

    :raises ValidationError: fewer faces were added than edges requested.
    """
    if not feature.isValid():
        return
    added = len(feature.Shape.Faces) - base_faces
    if added >= len(subelements):
        return
    raise ValidationError(
        f"{feature.Name} dressed {added} of the {len(subelements)} requested edge(s) "
        f"{subelements}: FreeCAD silently drops an edge it will not dress, so the feature would "
        "have committed smaller than the request"
    )


def _dressup_tool(
    type_id: str,
    tool: str,
    registry: DocumentRegistry,
    doc: str | None,
    body: str | None,
    base: str | None,
    name: str | None,
    edges: list | None,
    apply_sizes: Callable[[object], None],
    validate_sizes: Callable[[object], None],
    params: dict,
    audit_sink: object,
    recompute: bool,
) -> ResultEnvelope:
    """Create one dress-up feature (Fillet or Chamfer) through the mutation bracket."""
    _require_partdesign()

    def precheck(document: object) -> None:
        body_obj = _resolve_body(document, body)
        _name_available(document, name)
        _dressup_base(document, body_obj, base, edges)
        shim.probe_object(type_id, validate_sizes)

    def op(document: object) -> list[str]:
        body_obj = _resolve_body(document, body)
        base_name, subelements = _dressup_base(document, body_obj, base, edges)
        base_obj = document.getObject(base_name)
        before = len(base_obj.Shape.Faces)
        feature = _add_feature(document, body_obj, type_id, name)
        feature.Base = (base_obj, subelements)
        apply_sizes(feature)
        document.recompute()
        _check_dressed_every_edge(feature, subelements, before)
        return [feature.Name, body_obj.Name]

    return _feature_mutation(
        registry,
        doc,
        name,
        f"{tool} {name}",
        tool,
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


def feature_fillet(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    base: str | None = None,
    name: str | None = None,
    edges: list | None = None,
    radius: dict | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Fillet the named edges of a feature already in the Body.

    Every requested edge is checked against the base shape before the transaction opens: FreeCAD
    silently discards an edge that does not have exactly two adjacent faces or whose faces meet
    tangentially, and commits the thinner selection as a valid feature. A request naming any such
    edge is rejected rather than committed as a smaller fillet than was asked for.

    :raises ValidationError: the body or base is unknown, the name is taken, an edge selector is
        unresolvable or names a non-edge, or any requested edge would be silently dropped.
    """

    def validate_sizes(_probe: object) -> None:
        if radius is not None:
            _positive_length(radius, "radius")

    def apply_sizes(feature: object) -> None:
        if radius is not None:
            feature.Radius = _positive_length(radius, "radius")

    params = {
        "doc": doc,
        "body": body,
        "base": base,
        "name": name,
        "edges": edges,
        "radius": radius,
        "confirm": confirm,
    }
    return _dressup_tool(
        "PartDesign::Fillet",
        "feature_fillet",
        registry,
        doc,
        body,
        base,
        name,
        edges,
        apply_sizes,
        validate_sizes,
        params,
        audit_sink,
        recompute,
    )


def feature_chamfer(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    base: str | None = None,
    name: str | None = None,
    edges: list | None = None,
    size: dict | None = None,
    second_size: dict | None = None,
    angle: dict | None = None,
    chamfer_type: str | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Chamfer the named edges of a feature already in the Body.

    ``chamfer_type`` defaults to the build's first chamfer type and is checked against the live
    enumeration. Every requested edge is checked against the base shape before the transaction
    opens, for the same silent-drop reason as ``feature_fillet``.

    :raises ValidationError: the body or base is unknown, the name is taken, an edge selector is
        unresolvable or names a non-edge, ``chamfer_type`` is outside the build's enumeration, or
        any requested edge would be silently dropped.
    """

    def validate_sizes(probe: object) -> None:
        if size is not None:
            _positive_length(size, "size")
        if second_size is not None:
            _positive_length(second_size, "second_size")
        if angle is not None:
            _bounded_angle(angle, "angle", 0.0, 180.0)
        if chamfer_type is not None:
            _checked_enum(probe, "ChamferType", chamfer_type, "chamfer_type")

    def apply_sizes(feature: object) -> None:
        if chamfer_type is not None:
            feature.ChamferType = _checked_enum(
                feature, "ChamferType", chamfer_type, "chamfer_type"
            )
        if size is not None:
            feature.Size = _positive_length(size, "size")
        if second_size is not None:
            feature.Size2 = _positive_length(second_size, "second_size")
        if angle is not None:
            feature.Angle = _bounded_angle(angle, "angle", 0.0, 180.0)

    params = {
        "doc": doc,
        "body": body,
        "base": base,
        "name": name,
        "edges": edges,
        "size": size,
        "second_size": second_size,
        "angle": angle,
        "chamfer_type": chamfer_type,
        "confirm": confirm,
    }
    return _dressup_tool(
        "PartDesign::Chamfer",
        "feature_chamfer",
        registry,
        doc,
        body,
        base,
        name,
        edges,
        apply_sizes,
        validate_sizes,
        params,
        audit_sink,
        recompute,
    )


# --------------------------------------------------------------------------------------------
# Transformations: pattern and mirror
# --------------------------------------------------------------------------------------------


def _resolve_originals(document: object, body: object, originals: object) -> list[object]:
    """Return the features a transformation repeats, defaulting to the Body's ``Tip``.

    Each named original must be a distinct member of the target Body: a transformation only
    repeats features its own Body owns, and a repeated name would ask FreeCAD to transform the
    same feature twice.

    :raises ValidationError: the list is empty or malformed, names an unknown object, repeats a
        name, or names a feature the Body does not own.
    """
    if originals is None:
        tip = getattr(body, "Tip", None)
        if tip is None:
            raise ValidationError(f"{body.Name} has no Tip to transform; name 'originals'")
        return [tip]
    if not isinstance(originals, list) or not originals:
        raise ValidationError("'originals' must be a non-empty list of feature names")
    members = {obj.Name for obj in list(getattr(body, "Group", []) or [])}
    resolved: list[object] = []
    seen: set[str] = set()
    for index, item in enumerate(originals):
        obj = _resolve_object(document, item, "originals")
        if obj.Name in seen:
            raise ValidationError(f"originals[{index}] repeats {obj.Name}")
        if obj.Name not in members:
            raise ValidationError(
                f"originals[{index}] names {obj.Name}, which is not in Body {body.Name}; "
                f"name a feature the Body owns ({sorted(members)})"
            )
        seen.add(obj.Name)
        resolved.append(obj)
    return resolved


def _resolve_direction(document: object, selector: object, what: str) -> tuple[object, list[str]]:
    """Return the ``(object, [subelement])`` link a pattern's direction or axis property takes.

    A selector naming a whole datum object omits ``mapped_name``, which FreeCAD spells as a
    single empty subelement; one naming an edge, a face or a sketch axis carries it.
    """
    if selector is None:
        raise ValidationError(f"a transformation requires a '{what}' selector")
    target_name, subelement = _selector_subelement(selector, what, whole_object=True)
    target = _resolve_object(document, target_name, what)
    return target, [subelement]


def _mode_drives_offset(probe: object, mode: str | None) -> bool:
    """Whether the pattern ``mode`` drives ``Offset`` rather than the extent dimension.

    A pattern's two modes are mutually exclusive: one spreads the occurrences across a total
    extent (``Length`` for linear, ``Angle`` for polar) and the other steps them by a fixed
    ``Offset``. FreeCAD marks the property the active mode does not read as read-only, so a write
    to the wrong one is silently discarded.

    The live member is mapped to the dimension it drives: ``Extent`` to the extent dimension,
    ``Spacing`` to ``Offset``. A live member outside that mapping, such as one a future build
    adds, is refused rather than guessed. ``None`` leaves the build default, which is the extent
    mode.

    :raises ValidationError: the mode is outside the build's enumeration, or it is a live member
        this mapping does not cover.
    """
    if mode is None:
        return False
    resolved = _checked_enum(probe, "Mode", mode, "mode")
    folded = resolved.strip().casefold()
    if folded in _PATTERN_OFFSET_MODES:
        return True
    if folded in _PATTERN_EXTENT_MODES:
        return False
    raise ValidationError(
        f"mode {resolved!r} is legal on this build but drives an unknown dimension; "
        f"expected one of {sorted(_PATTERN_EXTENT_MODES | _PATTERN_OFFSET_MODES)}"
    )


def feature_pattern(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    name: str | None = None,
    kind: str | None = None,
    originals: list | None = None,
    direction: dict | None = None,
    axis: dict | None = None,
    length: dict | None = None,
    angle: dict | None = None,
    offset: dict | None = None,
    occurrences: int | None = None,
    mode: str | None = None,
    reversed: bool = False,  # noqa: A002 - the wire field name
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Repeat features linearly along a direction or polarly about an axis.

    ``occurrences`` counts the original, so three occurrences is the original plus two copies.
    A polar pattern spanning a full turn steps by ``angle / occurrences``, not
    ``angle / (occurrences - 1)``, so six occurrences over 360 degrees land 60 degrees apart.

    ``mode`` selects which dimension drives the spacing and is checked against the build's live
    enumeration. The extent mode spreads the occurrences across ``length`` (linear) or ``angle``
    (polar); the offset mode steps them by ``offset`` instead. Only the dimension the resolved
    mode reads may be supplied, because FreeCAD marks the other one read-only. Omitting ``mode``
    leaves the build's default, which is the extent mode.

    :raises ValidationError: the body is unknown, the name is taken, ``kind`` is not
        ``"linear"``/``"polar"``, the direction or axis target is unknown, an original is
        unknown, repeated or outside the Body, ``mode`` is outside the build's enumeration, the
        supplied dimension does not match the resolved mode, or ``occurrences`` is out of range.
    """
    _require_partdesign()
    if kind not in _PATTERN_TYPES:
        raise ValidationError(f"kind must be one of {sorted(_PATTERN_TYPES)}, got {kind!r}")
    type_id = _PATTERN_TYPES[kind]
    if occurrences is not None and (
        not isinstance(occurrences, int)
        or isinstance(occurrences, bool)
        or not 2 <= occurrences <= _MAX_OCCURRENCES
    ):
        raise ValidationError(
            f"occurrences must be an integer between 2 and {_MAX_OCCURRENCES}, got {occurrences!r}"
        )
    selector = direction if kind == "linear" else axis
    what = "direction" if kind == "linear" else "axis"
    extent = length if kind == "linear" else angle
    extent_field = "length" if kind == "linear" else "angle"

    def resolve_extent() -> float:
        if kind == "linear":
            return _positive_length(length, "length")
        return _bounded_angle(angle, "angle", 0.0, 360.0, include_high=True)

    def validate_dimensions(probe: object) -> bool:
        """Check the supplied dimension against the mode that will read it.

        The dimension the resolved mode does not read is refused rather than written, because
        FreeCAD marks it read-only and would discard the write. A linear pattern always needs its
        driving dimension; a polar one may omit it to take the build's default sweep.
        """
        drives_offset = _mode_drives_offset(probe, mode)
        wanted, unwanted = ("offset", extent_field) if drives_offset else (extent_field, "offset")
        if (extent if drives_offset else offset) is not None:
            raise ValidationError(
                f"mode={mode!r} reads {wanted!r}, so {unwanted!r} would be discarded; "
                f"supply only {wanted!r}"
            )
        if drives_offset:
            if offset is None:
                raise ValidationError(f"mode={mode!r} is driven by 'offset'; it is required")
            if kind == "linear":
                _positive_length(offset, "offset")
            else:
                _bounded_angle(offset, "offset", 0.0, 360.0, include_high=True)
        elif kind == "linear" or extent is not None:
            resolve_extent()
        return drives_offset

    def precheck(document: object) -> None:
        body_obj = _resolve_body(document, body)
        _name_available(document, name)
        _resolve_originals(document, body_obj, originals)
        _resolve_direction(document, selector, what)
        shim.probe_object(type_id, validate_dimensions)

    def op(document: object) -> list[str]:
        body_obj = _resolve_body(document, body)
        targets = _resolve_originals(document, body_obj, originals)
        link = _resolve_direction(document, selector, what)
        feature = _add_feature(document, body_obj, type_id, name)
        feature.Originals = targets
        if kind == "linear":
            feature.Direction = link
        else:
            feature.Axis = link
        # Mode is written before either dimension: it decides which of the two FreeCAD leaves
        # writable, and a write to the read-only one is discarded without an error.
        drives_offset = _mode_drives_offset(feature, mode)
        if mode is not None:
            feature.Mode = _checked_enum(feature, "Mode", mode, "mode")
        if drives_offset:
            feature.Offset = (
                _positive_length(offset, "offset")
                if kind == "linear"
                else _bounded_angle(offset, "offset", 0.0, 360.0, include_high=True)
            )
        elif kind == "linear":
            feature.Length = resolve_extent()
        elif angle is not None:
            feature.Angle = resolve_extent()
        if occurrences is not None:
            feature.Occurrences = int(occurrences)
        feature.Reversed = bool(reversed)
        return [feature.Name, body_obj.Name]

    params = {
        "doc": doc,
        "body": body,
        "name": name,
        "kind": kind,
        "originals": originals,
        "direction": direction,
        "axis": axis,
        "length": length,
        "angle": angle,
        "offset": offset,
        "occurrences": occurrences,
        "mode": mode,
        "reversed": reversed,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"{kind} pattern {name}",
        "feature_pattern",
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


def feature_mirror(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    name: str | None = None,
    mirror_plane: dict | None = None,
    originals: list | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Mirror features across a plane into the target Body.

    ``mirror_plane`` is a selector naming a datum plane, one of the Body origin's base planes, or
    a planar face. ``originals`` defaults to the Body's ``Tip``.

    :raises ValidationError: the body or plane target is unknown, the name is taken, or an
        original names no object.
    """
    _require_partdesign()

    def precheck(document: object) -> None:
        body_obj = _resolve_body(document, body)
        _name_available(document, name)
        _resolve_originals(document, body_obj, originals)
        _resolve_direction(document, mirror_plane, "mirror_plane")

    def op(document: object) -> list[str]:
        body_obj = _resolve_body(document, body)
        targets = _resolve_originals(document, body_obj, originals)
        plane = _resolve_direction(document, mirror_plane, "mirror_plane")
        feature = _add_feature(document, body_obj, "PartDesign::Mirrored", name)
        feature.Originals = targets
        feature.MirrorPlane = plane
        return [feature.Name, body_obj.Name]

    params = {
        "doc": doc,
        "body": body,
        "name": name,
        "mirror_plane": mirror_plane,
        "originals": originals,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"mirror {name}",
        "feature_mirror",
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


# --------------------------------------------------------------------------------------------
# Datums and parameter edits
# --------------------------------------------------------------------------------------------


def _check_map_mode(type_id: str, kind: str, mode: str) -> None:
    """Reject a ``map_mode`` the datum kind's own attach engine does not implement.

    The ``MapMode`` enumeration is the union across every attach engine, so the value being
    advertised does not mean this kind can use it. An unimplemented mode is only reported at
    recompute, which is inside the bracket, so an unchecked one costs a snapshot and a rollback
    instead of the pre-bracket rejection unresolvable attachment input is specified to get.

    A build whose engine cannot be probed leaves the mode unchecked rather than guessing.

    :raises ValidationError: ``mode`` is advertised but unimplemented for ``kind``.
    """
    implemented = shim.implemented_map_modes(type_id)
    if implemented is None or mode in implemented:
        return
    raise ValidationError(
        f"map_mode {mode!r} is not implemented for kind {kind!r}; "
        f"{kind} accepts {sorted(implemented)}"
    )


def feature_datum(
    registry: DocumentRegistry,
    doc: str | None = None,
    body: str | None = None,
    name: str | None = None,
    kind: str | None = None,
    attachment: dict | None = None,
    map_mode: str | None = None,
    offset: dict | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Create a datum plane, axis, point or coordinate system attached to existing geometry.

    ``attachment`` is a selector naming the object and subelement the datum attaches to;
    ``map_mode`` is the attachment mode and defaults to ``"FlatFace"``. ``offset`` displaces the
    datum along its own local Z after attachment.

    :raises ValidationError: the body or attachment target is unknown, the name is taken, or
        ``kind`` is not one of ``plane``/``axis``/``point``/``cs``.
    """
    _require_partdesign()
    if kind not in _DATUM_TYPES:
        raise ValidationError(f"kind must be one of {sorted(_DATUM_TYPES)}, got {kind!r}")
    type_id = _DATUM_TYPES[kind]
    if attachment is None:
        raise ValidationError("feature_datum requires an 'attachment' selector")
    target_name, subelement = _selector_subelement(attachment, "attachment", whole_object=True)
    mode = "FlatFace" if map_mode is None else map_mode

    def precheck(document: object) -> None:
        _resolve_body(document, body)
        _name_available(document, name)
        _resolve_object(document, target_name, "attachment")
        _check_map_mode(type_id, kind, mode)
        if offset is not None:
            _length_mm(offset, "offset")

    def op(document: object) -> list[str]:
        import FreeCAD

        body_obj = _resolve_body(document, body)
        target = _resolve_object(document, target_name, "attachment")
        feature = _add_feature(document, body_obj, type_id, name)
        shim.set_attachment(feature, [(target, [subelement])], mode)
        if offset is not None:
            feature.AttachmentOffset = FreeCAD.Placement(
                FreeCAD.Vector(0, 0, _length_mm(offset, "offset")), FreeCAD.Rotation()
            )
        return [feature.Name, body_obj.Name]

    params = {
        "doc": doc,
        "body": body,
        "name": name,
        "kind": kind,
        "attachment": attachment,
        "map_mode": map_mode,
        "offset": offset,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"datum {name}",
        "feature_datum",
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


def _resolve_base_feature(document: object, name: str) -> object:
    """Return the object ``name`` for adoption as a Body's ``BaseFeature``.

    FreeCAD accepts an unusable target silently — a sketch or a shapeless object leaves the Body
    with a null shape, and a solid a second Body already adopted leaves both Bodies reporting the
    same geometry — so each is rejected here rather than committed.

    Adoption is read from the candidate's ``InList``: an adopted object gains a
    ``PartDesign::FeatureBase`` entry there, which a merely referenced object does not.

    :raises ValidationError: the object is unknown, carries no usable shape, or is already
        adopted by another Body.
    """
    target = _resolve_object(document, name, "base_feature")
    shape = getattr(target, "Shape", None)
    if shape is None or shape.isNull():
        raise ValidationError(f"base_feature {name} carries no shape to adopt")
    owners = [str(getattr(obj, "TypeId", "")) for obj in target.InList]
    if _FEATURE_BASE_TYPE in owners:
        raise ValidationError(f"base_feature {name} is already adopted by a Body")
    return target


def feature_body_create(
    registry: DocumentRegistry,
    doc: str | None = None,
    name: str | None = None,
    base_feature: str | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Create an empty PartDesign Body, the container every feature tool builds into.

    The new Body carries no solid: its ``Tip`` is unset and its ``Shape`` is null until a
    feature is added, which FreeCAD reports as valid and up to date. It brings an ``App::Origin``
    and that origin's plane, line and point children, all of which the fingerprint and the render
    set already exclude as datum features.

    ``base_feature`` optionally names an existing solid for the Body to adopt, so later features
    modify that solid instead of building from nothing.

    :raises ValidationError: the name is missing, already in use, or one FreeCAD would rewrite;
        or ``base_feature`` is unknown, carries no shape, or is already adopted by another Body.
    """
    _require_partdesign()

    def precheck(document: object) -> None:
        _name_available(document, name)
        if base_feature is not None:
            _resolve_base_feature(document, base_feature)

    def op(document: object) -> list[str]:
        body = document.addObject(_BODY_TYPE, name)
        if body.Name != name:
            raise ValidationError(f"{name} is not a usable FreeCAD object name")
        body.Label = name
        if base_feature is not None:
            body.BaseFeature = _resolve_base_feature(document, base_feature)
        return [body.Name]

    params = {"doc": doc, "name": name, "base_feature": base_feature, "confirm": confirm}
    return _feature_mutation(
        registry,
        doc,
        name,
        f"create body {name}",
        "feature_body_create",
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


def _parameter_writes(feature: object, parameters: object) -> list[tuple[str, object]]:
    """Return the validated ``(property, value)`` writes a parameter edit will apply.

    A property the feature does not carry, one FreeCAD marks read-only, and a quantity whose
    unit does not match the property's dimension are all caller errors, so each is rejected
    before the transaction opens rather than raising inside it.
    """
    if not isinstance(parameters, dict) or not parameters:
        raise ValidationError("feature_set_parameters requires a non-empty 'parameters' object")
    writes: list[tuple[str, object]] = []
    for prop, raw in parameters.items():
        if prop not in list(feature.PropertiesList):
            raise ValidationError(f"{feature.Name} has no property named {prop!r}")
        if "ReadOnly" in list(feature.getEditorMode(prop) or []):
            hint = ""
            if prop == "Placement" and "AttachmentOffset" in feature.PropertiesList:
                hint = "; its attachment sets it, so write AttachmentOffset instead"
            elif prop == "Placement" and getattr(feature, "_Body", None) is not None:
                hint = (
                    "; a feature inside a Body follows the Body, so move the Body, or the "
                    "AttachmentOffset of its sketch"
                )
            raise ValidationError(f"{feature.Name}.{prop} is read-only{hint}")
        writes.append((prop, _parameter_value(feature, prop, raw)))
    return writes


def _is_number(value: object) -> bool:
    """Whether ``value`` is an int or float; ``bool`` is an ``int`` subclass and is excluded."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _property_family(feature: object, prop: str, type_id: str) -> str | None:
    """Return the wire value family ``feature.prop`` accepts, or ``None`` when it takes none.

    ``"bool"`` for ``App::PropertyBool``, ``"enum"`` for ``App::PropertyEnumeration``,
    ``"placement"`` for ``App::PropertyPlacement`` and ``"string"`` for ``App::PropertyString``.
    The numeric families are read from the current value: ``"quantity"`` when it is a ``Quantity``
    (every unit-bearing property), ``"integer"`` when it is an int, ``"float"`` when it is a plain
    float. A type-id list would miss the many unit property types.
    """
    if type_id == "App::PropertyBool":
        return "bool"
    if type_id == "App::PropertyEnumeration":
        return "enum"
    if type_id == _PLACEMENT_TYPE:
        return "placement"
    if type_id == _STRING_TYPE:
        return "string"
    import FreeCAD

    current = getattr(feature, prop)
    if isinstance(current, FreeCAD.Units.Quantity):
        return "quantity"
    if isinstance(current, int) and not isinstance(current, bool):
        return "integer"
    if isinstance(current, float):
        return "float"
    return None


_PLACEMENT_TYPE = "App::PropertyPlacement"
_STRING_TYPE = "App::PropertyString"
_PLACEMENT_KEYS = frozenset({"base", "rotation"})
_BASE_KEYS = ("x", "y", "z")
_ROTATION_KEYS = frozenset({"axis", "angle"})

# The shape fingerprint, which every mutation computes, raises ``FreeCADError`` once a placement
# base component reaches 1e118 mm (parallel-axis inertia overflows near 1e236); mass properties
# hold up to the same size (probed on FreeCAD 1.1.4 with an 8x16x5 Pad Body and a Part::Box at
# powers of ten from 1e6). 1e9 mm is a thousand kilometres, nine orders inside that limit.
_MAX_PLACEMENT_BASE_MM = 1e9
# Above this the float remainder of an angle modulo 360 loses the rotation (1e20 deg stores as
# 280 deg), so the placement would silently differ from the request.
_MAX_PLACEMENT_ANGLE_DEG = 1e6


def _only_keys(raw: dict, allowed: Collection[str], what: str) -> None:
    unknown = sorted(str(key) for key in raw if key not in allowed)
    if unknown:
        raise ValidationError(f"{what} has unknown keys {unknown}; allowed: {sorted(allowed)}")


# FreeCAD normalises a rotation axis and silently turns one it cannot normalise into the Z axis.
# Probed on 1.1.4 with an axis (m, m, 0): m from 1e-150 to 1e150 normalises exactly, 1e-160 is
# off in the sixth digit, and 1e-200 and 1e200 and beyond give Z. The bounds keep a decade of
# margin inside the exact range.
_MIN_AXIS_LENGTH = 1e-100
_MAX_AXIS_LENGTH = 1e100


def _rotation_axis(raw: object, what: str) -> tuple[float, float, float]:
    """Return a wire rotation axis: three finite numbers whose length FreeCAD normalises exactly."""
    if not isinstance(raw, (list, tuple)) or len(raw) != 3 or not all(map(_is_number, raw)):
        raise ValidationError(f"{what} must be three numbers [x, y, z], got {raw!r}")
    try:
        axis = tuple(float(component) for component in raw)
    except OverflowError:
        raise ValidationError(f"{what} holds a number outside the float range") from None
    if not all(math.isfinite(component) for component in axis):
        raise ValidationError(f"{what} must be finite, got {raw!r}")
    if not _MIN_AXIS_LENGTH <= math.hypot(*axis) <= _MAX_AXIS_LENGTH:
        raise ValidationError(
            f"{what} must have a length between {_MIN_AXIS_LENGTH:g} and {_MAX_AXIS_LENGTH:g}, "
            f"got {raw!r}"
        )
    return axis


def _base_component(raw: object, what: str) -> float:
    """Return a placement base component in mm, refused beyond ``_MAX_PLACEMENT_BASE_MM``.

    :raises ParameterRefusal: ``parameters.out_of_range`` for a larger magnitude.
    """
    millimetres = _length_mm(raw, what)
    if abs(millimetres) > _MAX_PLACEMENT_BASE_MM:
        raise ParameterRefusal(
            "parameters.out_of_range",
            f"{what} must be within +-{_MAX_PLACEMENT_BASE_MM:g} mm, got {millimetres:g} mm",
        )
    return millimetres


def _rotation_angle(raw: object, what: str) -> float:
    """Return a placement rotation angle in degrees, refused beyond ``_MAX_PLACEMENT_ANGLE_DEG``.

    :raises ParameterRefusal: ``parameters.out_of_range`` for a larger magnitude.
    """
    degrees = _angle_degrees(raw, what)
    if abs(degrees) > _MAX_PLACEMENT_ANGLE_DEG:
        raise ParameterRefusal(
            "parameters.out_of_range",
            f"{what} must be within +-{_MAX_PLACEMENT_ANGLE_DEG:g} deg, got {degrees:g} deg",
        )
    return degrees


def _placement_value(raw: object, what: str, current: object = None) -> object:
    """Return the ``FreeCAD.Placement`` a wire placement describes.

    The wire shape is ``{base: {x, y, z}, rotation: {axis: [x, y, z], angle}}``: ``x``, ``y`` and
    ``z`` are ``{value, unit}`` lengths in mm, ``angle`` is a ``{value, unit}`` angle in degrees.
    Every key is optional. An omitted key keeps its component of ``current``, or its default
    (base at the origin, no rotation) when ``current`` is ``None``. A ``rotation`` naming only one
    of ``axis`` and ``angle`` keeps the other from ``current``.

    :param what: the ``<object>.<property>`` named in a refusal.
    :param current: the placement the omitted keys keep, or ``None`` for a new object.
    :raises ValidationError: an unknown key, a malformed or non-finite value, a unit of another
        dimension, or a zero axis.
    """
    import FreeCAD

    if not isinstance(raw, dict):
        raise ValidationError(f"{what} must be a {{base, rotation}} object, got {raw!r}")
    _only_keys(raw, _PLACEMENT_KEYS, what)
    base_raw = raw.get("base", {})
    rotation_raw = raw.get("rotation", {})
    if not isinstance(base_raw, dict):
        raise ValidationError(f"{what}.base must be an {{x, y, z}} object, got {base_raw!r}")
    if not isinstance(rotation_raw, dict):
        raise ValidationError(
            f"{what}.rotation must be an {{axis, angle}} object, got {rotation_raw!r}"
        )
    _only_keys(base_raw, _BASE_KEYS, f"{what}.base")
    _only_keys(rotation_raw, _ROTATION_KEYS, f"{what}.rotation")
    origin = current.Base if current is not None else FreeCAD.Vector(0.0, 0.0, 0.0)
    base = FreeCAD.Vector(
        *(
            _base_component(base_raw[key], f"{what}.base.{key}")
            if key in base_raw
            else getattr(origin, key)
            for key in _BASE_KEYS
        )
    )
    rotation = current.Rotation if current is not None else FreeCAD.Rotation()
    if rotation_raw:
        if "axis" in rotation_raw and "angle" not in rotation_raw and abs(rotation.Angle) < 1e-12:
            raise ValidationError(
                f"{what}.rotation.axis needs an angle: the current rotation is zero, which holds "
                "no axis"
            )
        axis = (
            _rotation_axis(rotation_raw["axis"], f"{what}.rotation.axis")
            if "axis" in rotation_raw
            else tuple(rotation.Axis)
        )
        angle = (
            _rotation_angle(rotation_raw["angle"], f"{what}.rotation.angle")
            if "angle" in rotation_raw
            else math.degrees(rotation.Angle)
        )
        rotation = FreeCAD.Rotation(FreeCAD.Vector(*axis), angle)
    return FreeCAD.Placement(base, rotation)


def _wire_placement(placement: object) -> dict:
    """Render a ``FreeCAD.Placement`` in the wire shape ``_placement_value`` reads."""
    base, rotation = placement.Base, placement.Rotation
    return {
        "base": {key: {"value": getattr(base, key), "unit": "mm"} for key in _BASE_KEYS},
        "rotation": {
            "axis": list(rotation.Axis),
            "angle": {"value": math.degrees(rotation.Angle), "unit": "deg"},
        },
    }


def _require_attached_offset(feature: object, prop: str) -> None:
    """Refuse an ``AttachmentOffset`` write on an object that is not attached.

    The test is ``MapMode``, not the property's ``Hidden`` status: FreeCAD leaves the offset hidden
    on an object that was attached before its support had a shape, and that object still applies it.

    :raises ParameterRefusal: ``parameters.not_attached`` when ``MapMode`` is Deactivated.
    """
    if prop == "AttachmentOffset" and getattr(feature, "MapMode", None) == "Deactivated":
        raise ParameterRefusal(
            "parameters.not_attached",
            f"{feature.Name} is not attached, so FreeCAD ignores its AttachmentOffset "
            "(MapMode Deactivated); attach it first",
        )


def _is_placement_or_string(feature: object, prop: str) -> bool:
    return str(feature.getTypeIdOfProperty(prop)) in (_PLACEMENT_TYPE, _STRING_TYPE)


def _holds_written(feature: object, prop: str, value: object) -> bool:
    """Whether ``feature.prop`` holds the value a write stored.

    A placement compares exactly, a float within a relative 1e-9 (a quantity compares by its
    magnitude in FreeCAD's internal unit, which is what the write stored), and an integer, string,
    boolean or enumeration member by equality.
    """
    current = getattr(feature, prop)
    if hasattr(value, "isSame"):
        return current.isSame(value, 0.0)
    if isinstance(value, float):
        magnitude = current.Value if hasattr(current, "Value") else current
        return math.isclose(float(magnitude), value, rel_tol=1e-9, abs_tol=1e-12)
    if isinstance(value, int) and not isinstance(value, bool):
        magnitude = current.Value if hasattr(current, "Value") else current
        return magnitude == value
    return current == value


class _Reading:
    """Floats read off a property, equal to another reading within what FreeCAD stores.

    FreeCAD saves a float with 16 decimals, so a value restored from the snapshot differs from
    the live one by up to 5.6e-17 absolute (measured over 300 random placements from 1e-8 to 1e12
    plus 1/3000, 0.5 deg and 0.1 + 0.2, each saved and reopened). Two readings are equal when each
    pair differs by at most ``1e-15 * max(1, |a|, |b|)``, 18 times that error and far below any
    edit worth reporting (1e-7 against 1.001e-7 stays different). NaN equals NaN.
    """

    __slots__ = ("numbers",)
    __hash__ = None

    def __init__(self, numbers: tuple[float, ...]) -> None:
        self.numbers = numbers

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _Reading) or len(other.numbers) != len(self.numbers):
            return NotImplemented
        return all(_same_float(a, b) for a, b in zip(self.numbers, other.numbers))

    def __repr__(self) -> str:
        return f"_Reading{self.numbers!r}"


def _same_float(first: float, second: float) -> bool:
    if first != first or second != second:
        return first != first and second != second
    return abs(first - second) <= 1e-15 * max(1.0, abs(first), abs(second))


def _comparable(value: object) -> object:
    """Return ``value`` in a form two readings of an unchanged property compare equal.

    A placement, a quantity and a float become a ``_Reading``: a snapshot restore reads them back
    from the saved file, so an exact comparison fails on a 17-digit value (0.1 + 0.2 reopens as
    0.3).
    """
    if hasattr(value, "Rotation") and hasattr(value, "Base"):
        base, quaternion = value.Base, value.Rotation.Q
        return _Reading(tuple(float(c) for c in (base.x, base.y, base.z, *quaternion)))
    if hasattr(value, "Value") and hasattr(value, "Unit"):
        return _Reading((float(value.Value),))
    if isinstance(value, float):
        return _Reading((value,))
    return value


def _written_state(feature: str, parameters: object) -> Callable[[object], object]:
    """Return a reader of the ``parameters`` properties of ``feature``, for the rollback proof.

    The shape fingerprint cannot see a label or a placement change on an object without a shape.
    """

    def read(document: object) -> object:
        target = document.getObject(feature)
        if target is None or not isinstance(parameters, dict):
            return None
        return {
            prop: _comparable(getattr(target, prop))
            for prop in sorted(parameters)
            if prop in target.PropertiesList
        }

    return read


def _unchanged_parameters_envelope(feature: str, names: list[str]) -> ResultEnvelope:
    """The ``OK`` result of a call that changes nothing: no transaction, no mutation block."""
    return {
        "schema": "fcb.result-envelope/1",
        "status": "OK",
        "detail": None,
        "structured_content": {"feature": feature, "unchanged": names, "undo_steps": 0},
        "text": f"{feature}: {', '.join(names)} already hold the values; no undo step recorded, "
        "so document_undo would revert an earlier step.",
    }


_PARAMETER_CALLS = itertools.count(1)


def mark_values_unmeasured(content: dict) -> None:
    """Replace the values a ``feature_set_expression`` result read before any recompute.

    A binding's value is evaluated by a recompute; a batch with ``recompute: false`` ran none.
    """
    for group in ("bound", "cleared", "unchanged"):
        for row in content.get(group) or []:
            if isinstance(row, dict) and "value" in row:
                row["value"] = NOT_MEASURED
                row["reason"] = "the batch ran with recompute false"


def _recorded_undo_steps(document: object, label: str) -> int:
    """Return 1 when the transaction ``label`` recorded an undo step, else 0.

    The call recorded a step when its own transaction name heads the undo list. The document's
    step count is no measure: it stops growing once the stack holds 20 steps, and a no-change call
    on a document with touched objects still commits a step.
    """
    names = list(document.UndoNames)
    return 1 if names and names[0] == f"buddy: {label}" else 0


def _parameter_value(feature: object, prop: str, raw: object) -> object:
    """Return the raw value to write to ``feature.prop`` from one wire parameter value.

    The value must match the property's family: a ``{value, unit}`` quantity or a bare number for
    a quantity property, a bare number for a unitless float property, an int for an integer
    property, a boolean for a boolean property, a member string for an enumeration, a
    ``{base, rotation}`` object for a placement and a string for a string property. FreeCAD would
    raise on any other pairing inside the transaction.

    :raises ValidationError: naming ``<feature>.<prop>`` and its type when the value does not
        match the family, or when the property is of a type this tool cannot write.
    """
    type_id = str(feature.getTypeIdOfProperty(prop))
    family = _property_family(feature, prop, type_id)
    where = f"{feature.Name}.{prop}"
    if family is None:
        raise ValidationError(f"{where} is a {type_id}, which feature_set_parameters cannot write")
    if family == "quantity" and isinstance(raw, dict):
        if type_id == "App::PropertyAngle":
            return _angle_degrees(raw, f"{prop} value")
        return _length_mm(raw, f"{prop} value")
    if family in ("quantity", "float") and _is_number(raw):
        if not _is_finite(raw):
            raise ValidationError(f"{prop} value must be finite, got {raw!r:.60}")
        return raw
    if family == "integer" and isinstance(raw, int) and not isinstance(raw, bool):
        if abs(raw) > _MAX_INTEGER_PARAMETER:
            raise ParameterRefusal(
                "parameters.out_of_range",
                f"{where} must be an integer within +-{_MAX_INTEGER_PARAMETER}, got {raw!r:.60}",
            )
        return raw
    if family == "bool" and isinstance(raw, bool):
        return raw
    if family == "enum" and isinstance(raw, str):
        return _checked_enum(feature, prop, raw, f"{prop} value")
    if family == "placement" and isinstance(raw, dict):
        _require_attached_offset(feature, prop)
        return _placement_value(raw, where, getattr(feature, prop))
    if family == "string" and isinstance(raw, str):
        return _storable_text(raw, where)
    expected = {
        "quantity": "a {value, unit} quantity or a number",
        "float": "a number",
        "integer": "an integer",
        "bool": "a boolean",
        "enum": "an enumeration member string",
        "placement": "a {base, rotation} object",
        "string": "a string",
    }[family]
    raise ValidationError(f"{where} is a {type_id} and takes {expected}, got {raw!r}")


def feature_set_parameters(
    registry: DocumentRegistry,
    doc: str | None = None,
    feature: str | None = None,
    parameters: dict | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Edit an object's properties and re-verify the solid inside the same transaction.

    ``parameters`` maps property names to values: a ``{value, unit}`` quantity or a bare number
    for a quantity property (``deg`` for an angle property, ``mm`` otherwise), a bare number for
    a unitless float property, an int for an integer property, a boolean for a boolean property,
    a string for an enumerated or string property (``Label`` included), or a
    ``{base: {x, y, z}, rotation: {axis, angle}}`` object for a placement, where an omitted key
    keeps its current value. Each is validated against the live object before the bracket opens.

    The ``Placement`` of an attached object or a feature inside a Body is read-only and refused
    before the bracket. A value the recompute still leaves different from the request (one an
    expression, a clamp or a Python feature rewrites) fails the call as ``RECOMPUTE_ERROR`` with
    ``detail.code`` ``parameters.value_overwritten``; ``Label`` is exempt because FreeCAD makes it
    unique, and the result's ``label`` reports ``{requested, stored}``; ``placements`` does the
    same per written placement property, with the stored value read back in the wire shape. A
    call that writes only placements and strings equal to the current values opens no transaction
    and has no ``mutation`` block: ``unchanged`` lists them and ``undo_steps`` is 0. Every other
    ``OK`` result carries ``undo_steps``, the number of undo steps the call recorded.

    :raises ValidationError: the object is unknown, a named property does not exist, is
        read-only or is of a type this tool cannot write, or a value's type, unit, enumeration
        member or placement key is wrong for its property.
    :raises ParameterRefusal: ``parameters.not_attached`` for an ``AttachmentOffset`` of an
        unattached object, ``parameters.invalid_string`` for a string FreeCAD cannot store
        unchanged; the dispatcher puts the code in ``detail.code``.
    """
    _require_partdesign()

    def writes_of(document: object) -> tuple[object, list[tuple[str, object]]]:
        target = _resolve_object(document, feature, "feature")
        return target, _parameter_writes(target, parameters)

    def unchanged_names(_handle: str, document: object) -> list[str] | None:
        target, writes = writes_of(document)
        if all(_is_placement_or_string(target, prop) for prop, _ in writes) and all(
            _holds_written(target, prop, value) for prop, value in writes
        ):
            return [prop for prop, _ in writes]
        return None

    names = registry.with_document(doc, unchanged_names)
    if names is not None:
        return _unchanged_parameters_envelope(feature, names)

    applied: list[tuple[str, object]] = []
    label = f"set parameters on {feature} {next(_PARAMETER_CALLS)}"

    def precheck(document: object) -> None:
        writes_of(document)

    def op(document: object) -> list[str]:
        target, writes = writes_of(document)
        for prop, value in writes:
            setattr(target, prop, value)
        applied.extend(writes)
        body = getattr(target, "_Body", None)
        touched = [target.Name]
        if body is not None:
            touched.append(body.Name)
        return touched

    def recompute_check(document: object) -> None:
        target = document.getObject(feature)
        for prop, value in applied:
            if prop != "Label" and not _holds_written(target, prop, value):
                raise transaction.RecomputeFailure(
                    "parameters.value_overwritten",
                    f"{feature}.{prop} reads {getattr(target, prop)!r} after the recompute, not "
                    f"the requested {value!r}: an expression, a limit of the property or the "
                    "feature itself changed it"
                    + (
                        "; the object is attached, so write AttachmentOffset instead"
                        if prop == "Placement"
                        and str(getattr(target, "MapMode", "Deactivated")) != "Deactivated"
                        else ""
                    ),
                )

    def report(document: object) -> dict:
        content: dict = {}
        if isinstance(parameters, dict) and "Label" in parameters:
            content["label"] = {
                "requested": parameters["Label"],
                "stored": document.getObject(feature).Label,
            }
        target = document.getObject(feature)
        placements = {
            prop: {"requested": parameters[prop], "stored": _wire_placement(getattr(target, prop))}
            for prop in parameters
            if str(target.getTypeIdOfProperty(prop)) == _PLACEMENT_TYPE
        }
        if placements:
            content["placements"] = placements
        content["undo_steps"] = _recorded_undo_steps(document, label)
        return content

    params = {"doc": doc, "feature": feature, "parameters": parameters, "confirm": confirm}
    return _feature_mutation(
        registry,
        doc,
        feature,
        label,
        "feature_set_parameters",
        params,
        op,
        audit_sink,
        precheck,
        report,
        _written_state(feature, parameters),
        recompute_check=recompute_check,
        keep_state=True,
        recompute=recompute,
    )


# --------------------------------------------------------------------------------------------
# VarSet parameters
# --------------------------------------------------------------------------------------------

_VARSET_TYPE = "App::VarSet"

_DEFAULT_PARAMETER_GROUP = "Parameters"
_MAX_PARAMETERS = 100

# ``App::PropertyInteger`` stores a C ``long``, which is 32 bits on Windows: a larger value raises
# ``OverflowError`` inside the transaction. The bound is the one every platform holds.
_MAX_INTEGER_PARAMETER = 2**31 - 1

# Every ASCII spelling the expression lexer returns as UNIT or CONSTANT
# (docs/references/FreeCAD/src/App/Expression.l). A VarSet property with one of these names adds
# without error, but ``<VarSet>.<name>`` then fails to parse in every expression, e.g.
# ``Failed to parse expression 'VS.W'`` (probed on FreeCAD 1.1.4). Longer names that merely begin
# with a symbol (``W2``, ``min2``) parse.
_EXPRESSION_RESERVED_NAMES = frozenset(
    (
        "A AS C CV F False G GHz GPa H Hz J K M MA MHz MN MOhm MPa MS MeV Mpsi N Nm None Ohm "
        "Pa S T THz Torr True V VA VAs W Wb Ws bar cal cd cft cm cwt deg dm e eV false ft g "
        "gon h in kA kHz kJ kN kOhm kPa kS kV kW kWh kcal keV kg km ksi l lb lbf lbm m mA mF "
        "mH mJ mK mN mS mTorr mV mW mbar mg mi mil min ml mm mmol mol mph nF nH nm oz pF pi "
        "psi rad s sqft st t thou true uF uH uK uS uTorr ug um yd"
    ).split()
)


# The names ``ObjectIdentifier::resolveProperty`` answers itself (App/ObjectIdentifier.cpp, the
# ``_props`` table) before it looks up a property, so ``<VarSet>._pla`` reads the placement and
# never a parameter of that name. ``addProperty`` accepts all of them without error.
_EXPRESSION_PSEUDO_PROPERTIES = frozenset(
    "_shape _pla _matrix __pla __matrix _self _app _part _re _py _math _coll _gui _cq".split()
)

# ``App::PropertyAngle`` and ``App::PropertyLength`` clamp a value to their bounds without an
# error (PropertyUnits.cpp ``AngleStandard``, ``LengthStandard``; probed: -5 mm reads 0 mm and
# 720 deg reads 360 deg), so a value outside them is refused instead of stored changed.
_ANGLE_LIMIT_DEGREES = 360.0


# Names the mutation bracket and the fingerprint read with ``getattr`` from every object they
# touch (``transaction._shape_bearing``, ``fingerprint.fingerprint``, ``tnp_guard``). A VarSet
# property of that name makes the VarSet look like a shape-bearing object, and the call always
# ends ``SPEC_FAILED`` (probed: parameter ``Shape``).
_PROJECT_READ_NAMES = frozenset({"Shape", "ElementMapVersion"})


def _unstorable(character: str) -> bool:
    """Whether FreeCAD fails to keep ``character`` in a string property.

    NUL cuts the value in memory. The characters below read back as ``_`` after the document is
    saved and reopened, which is how a snapshot restore reads it: the C0 controls except tab, line
    feed and carriage return, U+007F to U+0084, U+0086 to U+009F, U+FDD0 to U+FDEF and the last two
    code points of every plane. A lone surrogate cannot be encoded. Every other code point was
    kept in a save and reopen of the whole range (probed on FreeCAD 1.1.4).
    """
    code = ord(character)
    return (
        (code < 0x20 and character not in "\t\n\r")
        or 0x7F <= code <= 0x84
        or 0x86 <= code <= 0x9F
        or 0xD800 <= code <= 0xDFFF
        or 0xFDD0 <= code <= 0xFDEF
        or code & 0xFFFE == 0xFFFE
    )


class ParameterRefusal(CodedValidationError):
    """A refused ``feature_parameters_define`` or ``feature_set_parameters`` request, carrying its
    ``detail.code`` (AD-17)."""


def _storable_text(text: str, what: str) -> str:
    """Return ``text`` after checking FreeCAD keeps it unchanged.

    :raises ParameterRefusal: ``parameters.invalid_string`` when it holds a character FreeCAD
        cuts or rewrites.
    """
    for index, character in enumerate(text):
        if _unstorable(character):
            raise ParameterRefusal(
                "parameters.invalid_string",
                f"{what} holds U+{ord(character):04X} at index {index}, a character FreeCAD "
                "cuts or changes when it stores the string",
            )
    return text


def _parameter_spec(
    raw: object, index: int, builtin: frozenset[str], attributes: frozenset[str]
) -> dict:
    """Return one validated parameter as ``{name, type, value, group, description}``.

    ``value`` is what the property takes: a float in mm or degrees for ``length`` and ``angle``.

    :raises ParameterRefusal: the name is a lexer unit or constant, or a name a VarSet or an
        expression already uses.
    :raises ValidationError: any other malformed field.
    """
    where = f"parameters[{index}]"
    if not isinstance(raw, dict):
        raise ValidationError(f"{where} must be an object, got {raw!r}")
    name, kind, value = raw.get("name"), raw.get("type"), raw.get("value")
    if not isinstance(name, str) or not _OBJECT_NAME.fullmatch(name):
        raise ValidationError(
            f"{where}.name {name!r} must start with a letter or underscore and hold only ASCII "
            "letters, digits and underscores"
        )
    if name in _EXPRESSION_RESERVED_NAMES:
        raise ParameterRefusal(
            "parameters.unit_symbol_name",
            f"{where}.name {name!r} is a unit or constant to FreeCAD's expression parser, so any "
            "expression that reads it fails to parse; choose another name, for example "
            f"{name}_value",
        )
    if (
        name in builtin
        or name in attributes
        or name in _EXPRESSION_PSEUDO_PROPERTIES
        or name in _PROJECT_READ_NAMES
    ):
        raise ParameterRefusal(
            "parameters.reserved_name",
            f"{where}.name {name!r} is a name a VarSet or an expression already uses",
        )
    if kind not in PARAMETER_PROPERTY_TYPES:
        raise ValidationError(
            f"{where}.type must be one of {sorted(PARAMETER_PROPERTY_TYPES)}, got {kind!r}"
        )
    group, description = raw.get("group"), raw.get("description")
    if group is not None and (not isinstance(group, str) or not group):
        raise ValidationError(f"{where}.group must be a non-empty string, got {group!r}")
    if description is not None and not isinstance(description, str):
        raise ValidationError(f"{where}.description must be a string, got {description!r}")
    for text, field in ((group, "group"), (description, "description")):
        if text is not None:
            _storable_text(text, f"{where}.{field}")
    try:
        parsed = _parameter_write_value(kind, value, f"{where}.value")
    except OverflowError:
        raise ValidationError(f"{where}.value is too large to be a number") from None
    return {
        "name": name,
        "type": kind,
        "value": parsed,
        "group": group,
        "description": description,
    }


def _parameter_write_value(kind: str, value: object, what: str) -> object:
    """Return ``value`` as the Python value the ``kind`` property takes.

    A ``length`` or ``angle`` is a float in mm or degrees, from a ``{value, unit}`` quantity.

    :raises ValidationError: the value does not match ``kind``.
    """
    if kind == "length":
        millimetres = _length_mm(value, what)
        if millimetres < 0:
            raise ValidationError(f"{what} must not be negative, got {millimetres} mm")
        return millimetres
    if kind == "angle":
        degrees = _angle_degrees(value, what)
        if abs(degrees) > _ANGLE_LIMIT_DEGREES:
            raise ValidationError(
                f"{what} must be within +-{_ANGLE_LIMIT_DEGREES:g} deg, got {degrees} deg"
            )
        return degrees
    if kind == "float":
        if not _is_number(value) or not math.isfinite(float(value)):
            raise ValidationError(f"{what} must be a finite number, got {value!r}")
        return float(value)
    if kind == "integer":
        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or abs(value) > _MAX_INTEGER_PARAMETER
        ):
            raise ValidationError(
                f"{what} must be an integer within +-{_MAX_INTEGER_PARAMETER}, got {value!r}"
            )
        return value
    if kind == "bool":
        if not isinstance(value, bool):
            raise ValidationError(f"{what} must be true or false, got {value!r}")
        return value
    if not isinstance(value, str):
        raise ValidationError(f"{what} must be a string, got {value!r}")
    return _storable_text(value, what)


def _parameter_specs(parameters: object) -> list[dict]:
    """Return every parameter of the request, validated, in request order.

    :raises ParameterRefusal: a name appears twice.
    :raises ValidationError: the list is empty or too long, or an item is malformed.
    """
    if not isinstance(parameters, list) or not 1 <= len(parameters) <= _MAX_PARAMETERS:
        raise ValidationError(f"'parameters' must be a list of 1 to {_MAX_PARAMETERS} items")
    builtin = shim.varset_builtin_properties()
    if not builtin:
        raise ValidationError("the built-in properties of App::VarSet could not be read")
    attributes = shim.varset_attribute_names()
    specs = [
        _parameter_spec(raw, index, builtin, attributes) for index, raw in enumerate(parameters)
    ]
    names = [spec["name"] for spec in specs]
    for name in names:
        if names.count(name) > 1:
            raise ParameterRefusal(
                "parameters.duplicate_name", f"parameter {name!r} appears more than once"
            )
    return specs


def _precheck_parameters(document: object, varset: object, specs: list[dict]) -> None:
    """Refuse a request the document cannot take, before the bracket opens.

    :raises ParameterRefusal: ``varset`` names another kind of object, an existing property has
        a different type than the request, or an updated property is bound by an expression.
    :raises ValidationError: ``varset`` is not a usable object name, or an updated property is
        read-only.
    """
    if not isinstance(varset, str) or not _OBJECT_NAME.fullmatch(varset):
        raise ValidationError(
            f"varset {varset!r} must start with a letter or underscore and hold only ASCII "
            "letters, digits and underscores"
        )
    if varset in _EXPRESSION_RESERVED_NAMES:
        raise ParameterRefusal(
            "parameters.unit_symbol_name",
            f"varset {varset!r} is a unit or constant to FreeCAD's expression parser, so no "
            f"expression could name it; choose another name, for example {varset}_params",
        )
    target = document.getObject(varset)
    if target is None:
        return
    if target.TypeId != _VARSET_TYPE:
        raise ParameterRefusal(
            "parameters.not_a_varset", f"{varset} is a {target.TypeId}, not an {_VARSET_TYPE}"
        )
    bound = {path for path, _ in target.ExpressionEngine}
    for spec in specs:
        name = spec["name"]
        if name not in target.PropertiesList:
            continue
        existing = target.getTypeIdOfProperty(name)
        wanted = PARAMETER_PROPERTY_TYPES[spec["type"]]
        if existing != wanted:
            raise ParameterRefusal(
                "parameters.type_conflict",
                f"{varset}.{name} is a {existing}; a {spec['type']} parameter is a {wanted}",
            )
        for given, current, field in (
            (spec["group"], target.getGroupOfProperty(name), "group"),
            (spec["description"], target.getDocumentationOfProperty(name), "description"),
        ):
            if given is not None and given != current:
                raise ParameterRefusal(
                    "parameters.metadata_immutable",
                    f"{varset}.{name} exists with {field} {current!r}; FreeCAD does not undo a "
                    f"{field} change, so it is set only when the parameter is created",
                )
        if name in bound:
            raise ParameterRefusal(
                "parameters.bound_by_expression",
                f"{varset}.{name} is bound by an expression, which the next recompute would "
                "apply over the new value; clear the binding first",
            )
        if "ReadOnly" in target.getPropertyStatus(name):
            raise ValidationError(f"{varset}.{name} is read-only")


def _holds_value(target: object, spec: dict) -> bool:
    """Whether ``target`` already has the property with exactly the requested value."""
    name = spec["name"]
    if name not in target.PropertiesList:
        return False
    current = getattr(target, name)
    if spec["type"] == "length":
        return current.getValueAs("mm") == spec["value"]
    if spec["type"] == "angle":
        return current.getValueAs("deg") == spec["value"]
    return current == spec["value"]


def _write_parameter(target: object, spec: dict) -> str:
    """Add or update one parameter on ``target``; return ``added``, ``updated`` or ``unchanged``.

    A property already holding the value is not written: FreeCAD records no undo step for some
    same-value writes (a string), and a call that wrote only those would leave ``document_undo``
    reverting the step before it. Group and description are set when the property is created and
    never after, because FreeCAD does not undo them.
    """
    name = spec["name"]
    if name not in target.PropertiesList:
        target.addProperty(
            PARAMETER_PROPERTY_TYPES[spec["type"]],
            name,
            spec["group"] or _DEFAULT_PARAMETER_GROUP,
            spec["description"] or "",
        )
        setattr(target, name, spec["value"])
        return "added"
    if _holds_value(target, spec):
        return "unchanged"
    setattr(target, name, spec["value"])
    return "updated"


# Property types whose repr carries a memory address or an object handle, so two readings of the
# same value differ and a snapshot restore would never compare equal.
_UNSTABLE_REPR_TYPES = ("App::PropertyPythonObject", "App::PropertyLink", "App::PropertyXLink")


def _varset_state(varset: str) -> Callable[[object], object]:
    """Return a reader of ``varset``'s full property state, for the rollback proof.

    The state is ``None`` while the object does not exist, else every property's type, group,
    documentation, value and bound expression. The shape fingerprint holds none of it.
    """

    def read(document: object) -> object:
        target = document.getObject(varset)
        if target is None:
            return None
        expressions = dict(target.ExpressionEngine)
        state = {}
        for prop in sorted(target.PropertiesList):
            type_id = target.getTypeIdOfProperty(prop)
            try:
                # Such a property has no stable repr and this tool never writes one, so only
                # its presence and type are compared.
                unstable = type_id.startswith(_UNSTABLE_REPR_TYPES)
                value = "<skipped>" if unstable else repr(getattr(target, prop))
            except Exception:  # noqa: BLE001 - an unreadable value still differs from a readable one
                value = "<unreadable>"
            state[prop] = (
                type_id,
                target.getGroupOfProperty(prop),
                target.getDocumentationOfProperty(prop),
                value,
                expressions.get(prop),
            )
        return (target.TypeId, state)

    return read


def _unchanged_envelope(varset: str, names: list[str]) -> ResultEnvelope:
    """The ``OK`` result of a call that changes nothing: no transaction, no mutation block."""
    content = {
        "varset": varset,
        "added": [],
        "updated": [],
        "unchanged": names,
        "undo_steps": 0,
    }
    return {
        "schema": "fcb.result-envelope/1",
        "status": "OK",
        "detail": None,
        "structured_content": content,
        "text": f"{varset}: {len(names)} parameter(s) already hold the values; no undo "
        "step recorded, so document_undo would revert an earlier step.",
    }


def feature_parameters_define(
    registry: DocumentRegistry,
    doc: str | None = None,
    varset: str | None = None,
    parameters: list | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Create the VarSet ``varset`` when missing, then add or update typed parameters on it.

    Each parameter is ``{name, type, value, group?, description?}``; a ``length`` or ``angle``
    value is a ``{value, unit}`` quantity in ``mm`` or ``deg``. A name the VarSet lacks is added;
    one it holds with the same type is updated. ``added``, ``updated`` and ``unchanged`` (already
    holding the value, not written) name them in request order and appear on an ``OK`` result
    only, with ``undo_steps``: 1 when the call recorded an undo step, 0 when it changed nothing.
    A call that changes nothing opens no transaction and has no ``mutation`` block, so
    ``document_undo`` after it would revert an earlier step.

    The rollback proof also reads the VarSet's properties back against their pre-mutation state,
    because the shape fingerprint cannot see a VarSet change.

    :raises ValidationError: the build has no ``App::VarSet``, or a field is malformed.
    :raises ParameterRefusal: a ``ValidationError`` whose ``code`` is one of
        ``parameters.unit_symbol_name``, ``parameters.reserved_name``,
        ``parameters.duplicate_name``, ``parameters.not_a_varset``, ``parameters.type_conflict``
        ``parameters.bound_by_expression``, ``parameters.metadata_immutable`` and
        ``parameters.invalid_string``; the dispatcher puts it in ``detail.code``.
    """
    if not shim.varset_available():
        raise ValidationError("App::VarSet is unavailable on this FreeCAD build")
    outcome: dict[str, list[str]] = {"added": [], "updated": [], "unchanged": []}

    def changes_nothing(_handle: str, document: object) -> bool:
        specs = _parameter_specs(parameters)
        _precheck_parameters(document, varset, specs)
        target = document.getObject(varset)
        return target is not None and all(_holds_value(target, spec) for spec in specs)

    if registry.with_document(doc, changes_nothing):
        return _unchanged_envelope(varset, [p["name"] for p in parameters])

    def precheck(document: object) -> None:
        _precheck_parameters(document, varset, _parameter_specs(parameters))

    def op(document: object) -> list[str]:
        target = document.getObject(varset)
        if target is None:
            target = document.addObject(_VARSET_TYPE, varset)
            if target.Name != varset:
                raise ValidationError(f"{varset} is not a usable FreeCAD object name")
            target.Label = varset
        for spec in _parameter_specs(parameters):
            outcome[_write_parameter(target, spec)].append(spec["name"])
        return [target.Name]

    def report(document: object) -> dict:
        # Undo is switched on inside the bracket when it can be; a document that stays at
        # UndoMode 0 commits no step.
        recorded = bool(outcome["added"] or outcome["updated"]) and bool(document.UndoMode)
        steps = 1 if recorded else 0
        return {"varset": varset, **outcome, "undo_steps": steps}

    params = {"doc": doc, "varset": varset, "parameters": parameters, "confirm": confirm}
    return _feature_mutation(
        registry,
        doc,
        varset,
        f"define parameters on {varset}",
        "feature_parameters_define",
        params,
        op,
        audit_sink,
        precheck,
        report,
        _varset_state(varset),
        recompute=recompute,
    )


class ExpressionRefusal(CodedValidationError):
    """A refused ``feature_set_expression`` request, carrying its ``detail.code`` (AD-17)."""


_MAX_EXPRESSIONS = 100

# FreeCAD ends the whole process (exit 139) while it parses an expression of chained binary
# operators once it has enough terms. Probed on 1.1.4 with `evalExpression` on `1*1*...`: 500
# terms pass and 600 (1,200 characters) crash; `1&&` fails at 550 terms (1,650 characters), `1+`
# at 900; `1^` x 900 and `sin(` nested 300 deep (1,200 characters) pass, and parenthesis and
# unary-minus nesting is refused by the parser at any depth. 400 characters hold at most 200
# two-character terms, 2.7 times below the lowest crash.
_MAX_EXPRESSION_LENGTH = 400

_EXPRESSION_PATH = re.compile(r"\.?[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*|\[[0-9]+\])*")
_EXPRESSION_ITEM_KEYS = frozenset({"object", "path", "expression"})

# A spreadsheet range such as ``sum(A1:ZZ16384)``, with or without a sheet prefix on the second
# cell. A range is evaluated cell by cell while the call holds the interpreter lock: one 31
# character expression over ``C1:ZZ16384`` held a call for 1,087 s on 1.1.4, so the character
# limit bounds parsing and this refusal bounds evaluation. A ternary that compares two cell
# references also matches; none is worth the cost of a range.
_CELL_RANGE = re.compile(
    r"\$?[A-Za-z]{1,3}\$?[0-9]+\s*:\s*"
    r"(?:(?:[A-Za-z_][A-Za-z0-9_]*|<<[^>]*>>)(?:#(?:[A-Za-z_][A-Za-z0-9_]*|<<[^>]*>>))?\.)?"
    r"\$?[A-Za-z]{1,3}\$?[0-9]+"
)

_SHEET_TYPE = "Spreadsheet::Sheet"
_BINDING_RECORD = "ExpressionEngine[{}]"

# Each call names its transaction with the next number, so ``UndoNames`` shows whether the call
# recorded a step: the document's step count stops growing at 20 steps and cannot tell.
_EXPRESSION_CALLS = itertools.count(1)


def _canonical_path(path: str) -> str:
    """Return ``path`` without its leading dot; FreeCAD stores ``Placement.Base.x`` with one."""
    return path.lstrip(".")


def _expression_spec(raw: object, index: int) -> dict:
    """Return one validated request item as ``{object, path, expression}``.

    :raises ExpressionRefusal: the path or the expression text is not one FreeCAD stores as given.
    :raises ValidationError: the item is not an object with exactly those three keys.
    """
    where = f"expressions[{index}]"
    if not isinstance(raw, dict) or set(raw) != _EXPRESSION_ITEM_KEYS:
        raise ValidationError(f"{where} must be an object with exactly object, path and expression")
    name, path, text = raw["object"], raw["path"], raw["expression"]
    if not isinstance(name, str) or not name:
        raise ValidationError(f"{where}.object must be an object Name, got {name!r}")
    if not isinstance(path, str) or not _EXPRESSION_PATH.fullmatch(path):
        raise ExpressionRefusal(
            "expression.invalid_path",
            f"{where}.path {path!r} must be a property path such as Length, "
            ".Constraints.width or .AttachmentOffset.Base.z",
        )
    if text is not None:
        _check_expression_text(text, where)
    return {"object": name, "path": path, "expression": text}


def _check_expression_text(text: object, where: str) -> None:
    """Refuse an expression text FreeCAD would cut, rewrite or crash on.

    :raises ExpressionRefusal: ``expression.invalid_text``.
    """
    if not isinstance(text, str) or not text.strip():
        raise ExpressionRefusal(
            "expression.invalid_text",
            f"{where}.expression must be a non-empty string, or null to clear the binding",
        )
    if len(text) > _MAX_EXPRESSION_LENGTH:
        raise ExpressionRefusal(
            "expression.invalid_text",
            f"{where}.expression has {len(text)} characters; the limit is {_MAX_EXPRESSION_LENGTH} "
            "because FreeCAD ends the process on a very long chained expression",
        )
    for position, character in enumerate(text):
        if _unstorable(character):
            raise ExpressionRefusal(
                "expression.invalid_text",
                f"{where}.expression holds U+{ord(character):04X} at index {position}, a "
                "character FreeCAD cuts or changes when it stores the expression",
            )
    if _CELL_RANGE.search(text):
        raise ExpressionRefusal(
            "expression.range_unsupported",
            f"{where}.expression holds a cell range such as A1:B2, which FreeCAD evaluates cell "
            "by cell and can hold the call for minutes; read single cells",
        )


def _expression_specs(expressions: object) -> list[dict]:
    """Return every request item, validated, in request order.

    :raises ExpressionRefusal: one object and path appear twice.
    :raises ValidationError: the list is empty or too long, or an item is malformed.
    """
    if not isinstance(expressions, list) or not 1 <= len(expressions) <= _MAX_EXPRESSIONS:
        raise ValidationError(f"'expressions' must be a list of 1 to {_MAX_EXPRESSIONS} items")
    specs = [_expression_spec(raw, index) for index, raw in enumerate(expressions)]
    seen: set[tuple[str, str]] = set()
    for spec in specs:
        key = (spec["object"], _canonical_path(spec["path"]))
        if key in seen:
            raise ExpressionRefusal(
                "expression.duplicate_path", f"{key[0]}.{key[1]} appears more than once"
            )
        seen.add(key)
    return specs


def _is_quantity(value: object) -> bool:
    return hasattr(value, "getValueAs")


def _is_numeric(value: object) -> bool:
    return _is_quantity(value) or isinstance(value, (bool, int, float))


def _magnitude(value: object) -> float:
    """Return a number or a quantity as a float in FreeCAD's internal unit."""
    return value.Value if _is_quantity(value) else float(value)


_SHAPE_PROPERTY = "Part::PropertyPartShape"
_ANGLE_PROPERTY = "App::PropertyAngle"
_LENGTH_PROPERTY = "App::PropertyLength"


def _range_problem(
    obj: object, prop: str, candidate: object, current: object
) -> tuple[str, str] | None:
    """Return ``(code, message)`` when FreeCAD would keep a value other than ``candidate``.

    FreeCAD applies an expression result with ``setPathValue``, which skips the range a property
    enforces on a plain assignment, so a length below 0 and an angle beyond a full turn are stored
    as given (a pad of -5 mm flips below its sketch, a revolution of 400 deg sweeps 40 deg). A
    property type with its own range clamps a plain assignment, so assigning the value to a scratch
    object of the same type shows what the property would keep; a type the scratch document cannot
    create is not probed.
    """
    number = _magnitude(candidate)
    type_id = obj.getTypeIdOfProperty(prop)
    if (type_id == _LENGTH_PROPERTY and number < 0) or (
        type_id == _ANGLE_PROPERTY and abs(number) > _ANGLE_LIMIT_DEGREES
    ):
        return "expression.value_out_of_range", f"{number} is outside what a {type_id} accepts"
    if isinstance(current, bool):
        return None
    expected = round(number) if type(current) is int else number
    if type(current) is int and abs(expected) > _MAX_INTEGER_PARAMETER:
        # On x86-64 Linux FreeCAD's expression engine turns a whole number past 2147483647 into
        # -2147483648 (Expression.cpp essentiallyInteger casts it to int), so the wrapped value
        # is refused with the rest; the scratch probe cannot see that wrap.
        wrapped = (
            "; FreeCAD reads a whole number past 2147483647 as -2147483648 on some platforms"
            if expected == -_MAX_INTEGER_PARAMETER - 1
            else ""
        )
        return (
            "expression.value_out_of_range",
            f"{number} is outside the integer range +-{_MAX_INTEGER_PARAMETER}{wrapped}",
        )
    assigned = candidate if _is_quantity(candidate) and type(current) is not int else expected

    def assign(scratch: object) -> object:
        if prop not in scratch.PropertiesList:
            scratch.addProperty(type_id, prop, "", "")
        setattr(scratch, prop, assigned)
        return getattr(scratch, prop)

    try:
        kept = shim.probe_object(obj.TypeId, assign)
    except Exception:  # noqa: BLE001 - a type the scratch document cannot hold is left unprobed
        return None
    if not math.isclose(_magnitude(kept), expected, rel_tol=1e-9, abs_tol=1e-9):
        return (
            "expression.value_out_of_range",
            f"the property keeps {kept} when given {number}, so FreeCAD would not store the value",
        )
    return None


def _path_value(obj: object, path: str) -> object:
    """Read ``path`` on ``obj`` through FreeCAD's own path resolution, in the object's context."""
    return obj.evalExpression("." + _canonical_path(path))


def _value_problem(candidate: object, current: object) -> tuple[str, str] | None:
    """Return ``(code, message)`` when ``candidate`` is a value FreeCAD would store wrongly.

    FreeCAD stores an infinite value, a quantity of another dimension and a fraction on an integer
    property without an error (probed on 1.1.4: ``1mm/0`` reads ``inf mm``, ``5 deg`` bound to a
    length reads ``5 deg``, ``5 mm`` on a float reads ``5.0``, ``2.5`` on an integer reads ``3``).
    A dimensionless quantity or a plain number takes the property's unit.
    """
    number = _magnitude(candidate)
    if not math.isfinite(number):
        return "expression.not_finite", f"the expression evaluates to {number}"
    dimensioned = _is_quantity(candidate) and any(candidate.Unit.Signature)
    if dimensioned and (not _is_quantity(current) or candidate.Unit != current.Unit):
        return (
            "expression.unit_mismatch",
            f"the expression evaluates to {candidate}, which does not match the dimension of "
            f"the property's value {current}",
        )
    if type(current) is int and number != round(number):
        return (
            "expression.not_integer",
            f"the expression evaluates to {number}, which an integer property would round",
        )
    return None


def _stored_expressions(obj: object) -> dict[str, str]:
    """Return the object's bindings by canonical path."""
    return {_canonical_path(path): text for path, text in obj.ExpressionEngine}


def _check_expression_target(document: object, spec: dict, where: str) -> None:
    """Check one item against the document without writing.

    A clear is checked for its object only, so a binding on a path that no longer resolves can
    still be removed.

    :raises ExpressionRefusal: the path does not resolve to a writable number, or the expression
        is not a number FreeCAD stores as written.
    :raises ValidationError: the object is unknown.
    """
    obj = _resolve_object(document, spec["object"], f"{where}.object")
    if spec["expression"] is None:
        return
    path = spec["path"]
    if _canonical_path(path).endswith(".Value"):
        raise ExpressionRefusal(
            "expression.invalid_path",
            f"{where}: bind the property itself, not its .Value: FreeCAD would keep a second "
            "binding that its own property ignores",
        )
    if obj.TypeId == _SHEET_TYPE:
        raise ExpressionRefusal(
            "expression.unsupported_property",
            f"{where}: {obj.Name} is a spreadsheet; FreeCAD ignores a binding on a cell and drops "
            "it when the document is saved, so set the cell contents instead",
        )
    root = _property_root(path)
    try:
        if root not in obj.PropertiesList:
            raise LookupError(f"{obj.Name} has no property {root!r}")
        current = _path_value(obj, path)
    except Exception as exc:  # noqa: BLE001 - FreeCAD raises several types for an unresolved path
        raise ExpressionRefusal(
            "expression.invalid_path", f"{where}: {obj.Name} path {path!r} does not resolve: {exc}"
        ) from None
    if not _is_numeric(current):
        raise ExpressionRefusal(
            "expression.unsupported_property",
            f"{where}: {obj.Name} {path!r} holds a {type(current).__name__}, not a number, "
            "quantity or bool; bind a numeric leaf such as .Placement.Base.x",
        )
    status = obj.getPropertyStatus(root)
    if "ReadOnly" in status:
        raise ExpressionRefusal(
            "expression.unsupported_property", f"{where}: {obj.Name} {root!r} is read-only"
        )
    if root == "AttachmentOffset" and "Hidden" in status:
        raise ExpressionRefusal(
            "expression.unsupported_property",
            f"{where}: {obj.Name} is not attached, so FreeCAD hides and ignores its "
            "AttachmentOffset (AttachExtension.cpp); attach it first",
        )
    if obj.getTypeIdOfProperty(root) == _SHAPE_PROPERTY:
        raise ExpressionRefusal(
            "expression.unsupported_property",
            f"{where}: {obj.Name} {root!r} is a shape; bind a property that drives it",
        )
    try:
        candidate = obj.evalExpression(spec["expression"])
    except Exception as exc:  # noqa: BLE001 - parse errors and unresolved references differ by type
        raise ExpressionRefusal(
            "expression.invalid_expression", f"{where}: {type(exc).__name__}: {exc}"
        ) from None
    if not _is_numeric(candidate):
        raise ExpressionRefusal(
            "expression.invalid_expression",
            f"{where}: the expression evaluates to a {type(candidate).__name__}, not a number",
        )
    problem = _value_problem(candidate, current) or (
        _range_problem(obj, root, candidate, current) if _canonical_path(path) == root else None
    )
    if problem is not None:
        raise ExpressionRefusal(problem[0], f"{where}: {obj.Name} {path!r}: {problem[1]}")


def _property_root(path: str) -> str:
    """Return the property a path starts at: ``Constraints`` for ``.Constraints.width``."""
    return re.split(r"[.\[]", _canonical_path(path))[0]


def _changes_nothing(document: object, spec: dict) -> bool:
    """Whether the item surely leaves its object as it is, judged before anything is written.

    A bind of the stored text changes nothing. A clear changes nothing when no binding starts at
    the same property: FreeCAD stores some paths under another spelling (``Constraints[2]`` as
    ``.Constraints.<name>``), so a clear with a binding nearby is left to the bracket, which
    compares the bindings before and after the write.
    """
    stored = _stored_expressions(document.getObject(spec["object"]))
    if spec["expression"] is not None:
        return stored.get(_canonical_path(spec["path"])) == spec["expression"]
    return all(_property_root(key) != _property_root(spec["path"]) for key in stored)


def _expression_state(document: object) -> dict[str, tuple]:
    """Return every object's bindings, for the rollback proof: the shape fingerprint holds none."""
    return {obj.Name: tuple(sorted(obj.ExpressionEngine)) for obj in document.Objects}


def _value_row(document: object, spec: dict) -> dict:
    """Return ``{object, path, value}``, the value read now; null with a ``reason`` if unread."""
    row = {"object": spec["object"], "path": spec["path"]}
    try:
        number, unit, reason = scalar_reading(
            _path_value(document.getObject(spec["object"]), spec["path"])
        )
    except Exception as exc:  # noqa: BLE001 - an unreadable value is reported, not raised
        number, unit, reason = None, None, f"{type(exc).__name__}: {exc}"
    row["value"] = {"value": number, "unit": unit} if unit and number is not None else number
    if reason is not None:
        row["reason"] = reason
    return row


def _binding_problems(document: object) -> dict[tuple[str, str], tuple[str, str]]:
    """Return ``{(object, path): (code, message)}`` for each binding whose property reads wrongly.

    A binding reads wrongly when its value is not finite, or differs from what its expression
    evaluates to: FreeCAD stored another value (an integer past its range, a clamped length). A
    bool is left out, because FreeCAD converts a number to a bool by design, and so is a binding
    that cannot be evaluated, which the recompute already fails.
    """
    problems: dict[tuple[str, str], tuple[str, str]] = {}
    for obj in document.Objects:
        for key, text in list(getattr(obj, "ExpressionEngine", None) or []):
            if _CELL_RANGE.search(text):
                # Evaluating a range can hold the call for minutes, and a binding made outside
                # this tool may hold one.
                continue
            try:
                value = _path_value(obj, key)
                expected = obj.evalExpression(text)
            except Exception:  # noqa: BLE001 - an unevaluable binding is the recompute's to fail
                continue
            if isinstance(value, bool) or not (_is_numeric(value) and _is_numeric(expected)):
                continue
            reading = _magnitude(value)
            where = f"{obj.Name} {key}"
            if not math.isfinite(reading):
                problems[obj.Name, key] = ("expression.not_finite", f"{where} reads {value}")
            elif not math.isclose(reading, _magnitude(expected), rel_tol=1e-9, abs_tol=1e-9):
                problems[obj.Name, key] = (
                    "expression.value_out_of_range",
                    f"{where} reads {value} but {text!r} evaluates to {expected}; FreeCAD "
                    "stored another value",
                )
    return problems


def _unchanged_expression_envelope(rows: list[dict]) -> ResultEnvelope:
    """The ``OK`` result of a call that changes nothing: no transaction, no mutation block."""
    content = {"bound": [], "cleared": [], "unchanged": rows, "undo_steps": 0}
    return {
        "schema": "fcb.result-envelope/1",
        "status": "OK",
        "detail": None,
        "structured_content": content,
        "text": f"{len(rows)} expression(s) already as requested; no undo step recorded, "
        "so document_undo would revert an earlier step.",
    }


def feature_set_expression(
    registry: DocumentRegistry,
    doc: str | None = None,
    expressions: list | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Bind or clear expressions on property paths, all in one transaction.

    Each item is ``{object, path, expression}``: ``path`` names a numeric property or a numeric
    leaf of one (``Length``, ``.Constraints.width``, ``.AttachmentOffset.Base.z``) and
    ``expression`` is the text to bind, or ``null`` to clear the binding. ``bound``, ``cleared``
    and ``unchanged`` list ``{object, path, value}`` in request order with the value read after
    the recompute; ``undo_steps`` is the number of undo steps the call added. A call that changes
    nothing opens no transaction and has no ``mutation`` block, so ``document_undo`` after it
    would revert an earlier step.

    A cycle that FreeCAD refuses at ``setExpression``, a binding that fails the recompute, and two
    items that address the same stored binding abort the call; the rollback proof reads every
    object's bindings back. An item whose text FreeCAD stores as the expression already bound
    (``a*2`` for ``a * 2``) is ``unchanged``, found after the transaction opened.

    :raises ValidationError: an unknown object, or a malformed list or item.
    :raises ExpressionRefusal: a ``ValidationError`` whose ``code`` is one of
        ``expression.invalid_path``, ``expression.unsupported_property``,
        ``expression.invalid_text``, ``expression.invalid_expression``,
        ``expression.not_finite``, ``expression.unit_mismatch``, ``expression.not_integer``,
        ``expression.range_unsupported``, ``expression.value_out_of_range`` and
        ``expression.duplicate_path``; the dispatcher puts it in ``detail.code``.
    """

    def check(document: object) -> list[dict]:
        specs = _expression_specs(expressions)
        for index, spec in enumerate(specs):
            _check_expression_target(document, spec, f"expressions[{index}]")
        return specs

    def rows_when_nothing_changes(_handle: str, document: object) -> list[dict] | None:
        specs = check(document)
        if all(_changes_nothing(document, spec) for spec in specs):
            return [_value_row(document, spec) for spec in specs]
        return None

    unchanged_rows = registry.with_document(doc, rows_when_nothing_changes)
    if unchanged_rows is not None:
        step_run = step_mode.active()
        if step_run is not None:
            # The rows were read before the batch recomputes; the batch reads them again after.
            specs = _expression_specs(expressions)
            step_run.reports[step_run.index] = lambda document: {
                "unchanged": [_value_row(document, spec) for spec in specs]
            }
            step_run.owners[step_run.index] = [spec["object"] for spec in specs]
        return _unchanged_expression_envelope(unchanged_rows)

    applied: list[dict] = []
    removed: set[tuple[str, str]] = set()
    problems_before: list[dict] = []
    label = f"set expressions {next(_EXPRESSION_CALLS)}"

    def precheck(document: object) -> None:
        check(document)

    def op(document: object) -> list[str]:
        problems_before.append(_binding_problems(document))
        touched: list[str] = []
        written: dict[tuple[str, str], int] = {}
        for index, spec in enumerate(_expression_specs(expressions)):
            if _changes_nothing(document, spec):
                continue
            obj = document.getObject(spec["object"])
            before = _stored_expressions(obj)
            engine_paths = {_canonical_path(path): path for path, _ in obj.ExpressionEngine}
            try:
                obj.setExpression(_canonical_path(spec["path"]), spec["expression"])
            except Exception as exc:  # noqa: BLE001 - a cycle is refused here with a RuntimeError
                message = f"expressions[{index}] {spec['object']} {spec['path']}: {exc}"
                if "cyclic" in str(exc).lower():
                    raise transaction.RecomputeFailure("expression.cycle", message) from exc
                raise RuntimeError(message) from exc
            after = _stored_expressions(obj)
            for key in {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)}:
                if (obj.Name, key) in written:
                    raise RuntimeError(
                        f"expressions[{index}] and expressions[{written[obj.Name, key]}] "
                        f"address the same binding, {obj.Name} {key}"
                    )
                written[obj.Name, key] = index
            if before == after:
                continue
            removed.update(
                (obj.Name, _BINDING_RECORD.format(engine_paths[k]))
                for k in before.keys() - after.keys()
            )
            applied.append(spec)
            if obj.Name not in touched:
                touched.append(obj.Name)
        return touched

    def recompute_check(document: object) -> None:
        new = {
            key: problem
            for key, problem in sorted(_binding_problems(document).items())
            if problems_before[0].get(key) != problem
        }
        if new:
            code = next(iter(new.values()))[0]
            raise transaction.RecomputeFailure(
                code, "; ".join(message for _, message in new.values())
            )

    def report(document: object) -> dict:
        content: dict = {"bound": [], "cleared": [], "unchanged": []}
        for spec in _expression_specs(expressions):
            if spec not in applied:
                group = "unchanged"
            else:
                group = "bound" if spec["expression"] is not None else "cleared"
            content[group].append(_value_row(document, spec))
        content["undo_steps"] = _recorded_undo_steps(document, label)
        return content

    params = {"doc": doc, "expressions": expressions, "confirm": confirm}
    return _feature_mutation(
        registry,
        doc,
        "",
        label,
        "feature_set_expression",
        params,
        op,
        audit_sink,
        precheck,
        report,
        _expression_state,
        recompute_check=recompute_check,
        removed_bindings=removed,
        recompute=recompute,
    )


# --------------------------------------------------------------------------------------------
# Object deletion
# --------------------------------------------------------------------------------------------


class ObjectDeleteRefusal(CodedValidationError):
    """A refused ``document_object_delete`` request, carrying its ``detail.code`` (AD-17)."""


def _names(objects: object) -> set[str]:
    return {obj.Name for obj in objects or ()}


def _origin_objects(owner: object) -> list[object]:
    """Return the origin objects ``owner`` owns: its ``App::Origin`` and that Origin's features.

    A Part::LocalCoordinateSystem carries its axes and planes itself (``OriginFeatures`` with no
    ``Origin`` link). The ``Origin`` attribute is checked by type: a FEM post function has an
    ``Origin`` property that is a vector.
    """
    origin = getattr(owner, "Origin", None)
    if getattr(origin, "TypeId", None) == _ORIGIN_TYPE:
        return [origin, *(origin.OriginFeatures or ())]
    return list(getattr(owner, "OriginFeatures", None) or ())


def _origin_owner(document: object, obj: object) -> object | None:
    """Return the object that owns the origin object ``obj``; ``None`` when ``obj`` is not one.

    A Body, Part or local coordinate system owns axes, planes and a point. Deleting one of them
    alone leaves the owner without a plane the sketches attach to.
    """
    for candidate in document.Objects:
        if candidate.TypeId == _ORIGIN_TYPE or candidate.Name == obj.Name:
            continue
        if obj.Name in _names(_origin_objects(candidate)):
            return candidate
    return None


def _owned_by(owner: object) -> list[object]:
    """Return what deleting ``owner`` takes with it: a Body's group, and its origin objects."""
    owned = []
    if owner.TypeId == _BODY_TYPE:
        owned.extend(owner.Group)
    owned.extend(_origin_objects(owner))
    if owner.isDerivedFrom(_LINK_TYPE) and owner.ElementCount:
        # The GUI delete removes the elements of a link array with it (ViewProviderLink::onDelete).
        owned.extend(owner.ElementList)
    return owned


def _with_owned(document: object, names: set[str]) -> set[str]:
    """Return ``names`` plus everything the Bodies and Parts among them own."""
    expanded = set(names)
    for name in names:
        expanded.update(_names(_owned_by(document.getObject(name))))
    return expanded


def _is_member_container(obj: object) -> bool:
    """Whether ``obj`` only lists members in ``Group``: a Body, Part, group or a subclass of one."""
    return obj.hasExtension("App::GroupExtension") and not any(
        obj.isDerivedFrom(type_id) for type_id in _OPERAND_GROUP_TYPES
    )


def _expression_names(obj: object, members: list[object]) -> bool:
    """Whether an expression on ``obj`` names one of ``members``, by Name or as ``<<Label>>``.

    A Name counts at the start of an identifier path only, so ``VS.Pad2`` (a property of another
    object) does not name the object ``Pad2``. A match that is not a real reference makes the
    caller refuse, which is the safe side.
    """
    for _path, expression in getattr(obj, "ExpressionEngine", None) or ():
        text = str(expression)
        for member in members:
            by_name = rf"(?<![A-Za-z0-9_.#]){re.escape(member.Name)}(?![A-Za-z0-9_])"
            if re.search(by_name, text) or f"<<{member.Label}>>" in text:
                return True
    return False


def _dependents(document: object, delete_set: set[str]) -> list[str]:
    """Return the objects outside ``delete_set`` whose ``OutList`` holds a member of it.

    A pure container (a Body, Part or group) that holds a member only in its ``Group`` is not a
    dependent: removing the member leaves the container valid. Any other holder is, including a
    ``PartDesign::Boolean``, whose ``Group`` is its list of operand Bodies. A container with an
    expression that names a member is a dependent too, because the expression fails once the
    member is gone. ``OutList`` includes the objects an expression names, so an object bound to a
    deleted one is a dependent.
    """
    found = []
    for obj in document.Objects:
        if obj.Name in delete_set:
            continue
        held = _names(obj.OutList) & delete_set
        if not held:
            continue
        only_members = _is_member_container(obj) and held <= _names(obj.Group)
        if only_members and not _expression_names(obj, [document.getObject(n) for n in held]):
            continue
        found.append(obj.Name)
    return found


def _delete_plan(
    document: object, objects: object, with_dependents: bool
) -> tuple[list[str], list[str]]:
    """Return ``(names to delete, names deleted only as dependents)``, both in document order.

    :raises ValidationError: ``objects`` is empty or malformed, or names an unknown object.
    :raises ObjectDeleteRefusal: ``delete.origin_object`` for an Origin or Origin feature whose
        owner is not deleted too; ``delete.has_dependents`` when objects outside the set depend on
        it and ``with_dependents`` is false.
    """
    if not isinstance(objects, list) or not objects:
        raise ValidationError("objects must be a non-empty list of object names")
    requested = {_resolve_object(document, name, "objects").Name for name in objects}
    for name in sorted(requested):
        owner = _origin_owner(document, document.getObject(name))
        if owner is not None and owner.Name not in requested:
            raise ObjectDeleteRefusal(
                "delete.origin_object",
                f"{name} belongs to the Origin of {owner.Name}; delete {owner.Name} to remove it",
            )
    base_set = _with_owned(document, requested)
    delete_set = set(base_set)
    dependents = _dependents(document, delete_set)
    if dependents and not with_dependents:
        raise ObjectDeleteRefusal(
            "delete.has_dependents",
            f"objects that depend on the delete set: {', '.join(dependents)}; "
            "pass with_dependents true to delete them too",
        )
    while dependents:
        delete_set = _with_owned(document, delete_set | set(dependents))
        dependents = _dependents(document, delete_set)
    ordered = [obj.Name for obj in document.Objects if obj.Name in delete_set]
    return ordered, [name for name in ordered if name not in base_set]


def _owning_body(document: object, obj: object) -> object | None:
    """Return the Body whose ``Group`` holds ``obj``, or ``None``."""
    for candidate in document.Objects:
        if candidate.TypeId == _BODY_TYPE and obj.Name in _names(candidate.Group):
            return candidate
    return None


def _object_state(document: object) -> tuple:
    """Read the object set the shape fingerprint cannot see, for the rollback proof.

    Per object: name, label, type, the names it depends on, for a Body its ``Tip`` and ``Group``,
    and ``Visibility``. The dependency names matter: an object that FreeCAD restores without its
    expression dependency has the same name and label as before.
    """
    state = []
    for obj in document.Objects:
        body_state = ()
        if obj.TypeId == _BODY_TYPE:
            tip = obj.Tip.Name if obj.Tip is not None else None
            body_state = (tip, tuple(member.Name for member in obj.Group))
        state.append(
            (
                obj.Name,
                obj.Label,
                obj.TypeId,
                tuple(sorted(_names(obj.OutList))),
                body_state,
                getattr(obj, "Visibility", None),
            )
        )
    return tuple(sorted(state))


def document_object_delete(
    registry: DocumentRegistry,
    doc: str | None = None,
    objects: list | None = None,
    with_dependents: bool = False,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Delete objects, and with them what a Body, Part or link array owns, inside the AD-5 bracket.

    A Body takes its ``Group`` members, its Origin and the Origin features with it. A feature of a
    Body that stays goes through ``Body.removeObject`` first, so ``Tip`` and the next feature's
    ``BaseFeature`` stay valid. Objects outside the delete set whose ``OutList`` holds a deleted
    object are dependents: with ``with_dependents`` false any dependent refuses the call, with
    true the closure of dependents is deleted too. ``deleted`` on an ``OK`` result names every
    removed object in document order and ``dependents`` the ones removed only for that reason.

    The rollback proof reads the object set back (``_object_state``), because a deleted shape-less
    object does not change the shape fingerprint.

    :raises ValidationError: ``objects`` is empty or names an unknown object.
    :raises ObjectDeleteRefusal: ``delete.has_dependents`` or ``delete.origin_object``; the
        dispatcher puts the code in ``detail.code``.
    """
    plan: dict[str, list[str]] = {"deleted": [], "dependents": []}
    deleted: set[str] = set()

    def precheck(document: object) -> None:
        plan["deleted"], plan["dependents"] = _delete_plan(document, objects, with_dependents)
        deleted.update(plan["deleted"])

    def op(document: object) -> list[str]:
        touched = list(plan["deleted"])
        for name in reversed(plan["deleted"]):
            target = document.getObject(name)
            if target is None:
                # Removing a Body can remove its Origin and members first; that is the delete
                # this loop is carrying out, and the survivors check below still runs.
                continue
            body = _owning_body(document, target)
            if body is not None and body.Name not in deleted:
                previous = getattr(target, "BaseFeature", None)
                shown = target.Visibility
                body.removeObject(target)
                if shown and previous is not None and previous.Name not in deleted:
                    # PartDesign ViewProvider::onDelete shows the previous feature when the
                    # deleted one was visible; Document.removeObject alone leaves the Body empty.
                    previous.Visibility = True
                    touched.append(previous.Name)
                if body.Name not in touched:
                    touched.append(body.Name)
            document.removeObject(name)
        survivors = [name for name in plan["deleted"] if document.getObject(name) is not None]
        if survivors:
            raise RuntimeError(f"FreeCAD did not delete: {', '.join(survivors)}")
        return touched

    def report(_document: object) -> dict:
        return dict(plan)

    params = {
        "doc": doc,
        "objects": objects,
        "with_dependents": with_dependents,
        "confirm": confirm,
    }
    first = objects[0] if isinstance(objects, list) and objects else ""
    return _feature_mutation(
        registry,
        doc,
        first,
        f"delete {', '.join(map(str, objects or ()))}",
        "document_object_delete",
        params,
        op,
        audit_sink,
        precheck,
        report,
        _object_state,
        deleted,
        recompute=recompute,
    )


# --------------------------------------------------------------------------------------------
# Part primitives and Part booleans
# --------------------------------------------------------------------------------------------


class PartToolRefusal(CodedValidationError):
    """A refused ``feature_part_primitive`` or ``feature_part_boolean`` request (AD-17 code)."""


# kind -> (FreeCAD type, ((wire field, FreeCAD property), ...)). Fields and properties checked
# against PrimitiveFeature.cpp and FeaturePartBox.cpp.
_PART_PRIMITIVES = {
    "box": ("Part::Box", (("length", "Length"), ("width", "Width"), ("height", "Height"))),
    "cylinder": ("Part::Cylinder", (("radius", "Radius"), ("height", "Height"))),
    "cone": (
        "Part::Cone",
        (("radius1", "Radius1"), ("radius2", "Radius2"), ("height", "Height")),
    ),
    "sphere": ("Part::Sphere", (("radius", "Radius"),)),
    "torus": ("Part::Torus", (("radius1", "Radius1"), ("radius2", "Radius2"))),
}
# A cone may end in a point, so its radii may be zero (both zero is refused); every other
# dimension must be positive.
_ZERO_ALLOWED_FIELDS = {"cone": frozenset({"radius1", "radius2"})}
# Sphere ``Radius`` and Torus ``Radius1``/``Radius2`` carry a quantity constraint capped at
# ``std::numeric_limits<float>::max()`` (PrimitiveFeature.cpp ``quantityRange``) and clamp a larger
# value without a message (probe: a Sphere ``Radius`` of 1e39 reads back as 3.4028e38). Box,
# cylinder and cone sizes use the double range.
_MAX_CONSTRAINED_MM = 3.4e38
_CONSTRAINED_KINDS = frozenset({"sphere", "torus"})


def _part_name_available(document: object, name: object) -> str:
    """Return ``name`` after checking it is a free Name and no other object's Label.

    ``addObject`` gives a new object the Label ``name`` only when no object holds that Label
    (or the ``DuplicateLabels`` preference is on); a part tool promises Name = Label and refuses
    in both cases, so its result does not depend on a preference.

    :raises ValidationError: the name is unusable, taken as a Name, or held as a Label.
    """
    _name_available(document, name)
    holder = next((obj.Name for obj in document.Objects if obj.Label == name), None)
    if holder is not None:
        raise ValidationError(
            f"{name} is the Label of {holder}; FreeCAD would rename the new Label"
        )
    return name


def _part_primitive_values(kind: object, given: dict) -> dict[str, float]:
    """Return the checked millimetre value of each field ``kind`` needs.

    :raises ValidationError: ``kind`` is unknown, or a field is not a finite mm quantity.
    :raises PartToolRefusal: ``part_primitive.fields`` (a field the kind does not take, or one it
        needs is missing) or ``part_primitive.dimension`` (a bound FreeCAD cannot build).
    """
    if not isinstance(kind, str) or kind not in _PART_PRIMITIVES:
        raise ValidationError(f"kind must be one of {sorted(_PART_PRIMITIVES)}, got {kind!r}")
    wanted = [field for field, _ in _PART_PRIMITIVES[kind][1]]
    supplied = sorted(field for field, value in given.items() if value is not None)
    extra = [field for field in supplied if field not in wanted]
    missing = [field for field in wanted if field not in supplied]
    if extra or missing:
        raise PartToolRefusal(
            "part_primitive.fields",
            f"a {kind} takes {wanted}; unexpected {extra}, missing {missing}",
        )
    values = {field: _length_mm(given[field], field) for field in wanted}
    zero_allowed = _ZERO_ALLOWED_FIELDS.get(kind, frozenset())
    for field, value in values.items():
        if value < 0 or (value == 0 and field not in zero_allowed):
            raise PartToolRefusal(
                "part_primitive.dimension",
                f"{field} must be {'0 or more' if field in zero_allowed else 'above 0'} mm, "
                f"got {value:g}",
            )
        if kind in _CONSTRAINED_KINDS and value > _MAX_CONSTRAINED_MM:
            raise PartToolRefusal(
                "part_primitive.dimension",
                f"{field} must be at most {_MAX_CONSTRAINED_MM:g} mm, got {value:g}: FreeCAD "
                "would store a smaller value",
            )
    if kind == "cone" and values["radius1"] == 0 == values["radius2"]:
        raise PartToolRefusal(
            "part_primitive.dimension", "a cone needs at least one radius above 0 mm"
        )
    if kind == "torus" and values["radius2"] >= values["radius1"]:
        raise PartToolRefusal(
            "part_primitive.dimension",
            "a torus needs radius2 below radius1 (tube inside the ring), got radius1 "
            f"{values['radius1']:g} and radius2 {values['radius2']:g}",
        )
    return values


def feature_part_primitive(
    registry: DocumentRegistry,
    doc: str | None = None,
    kind: str | None = None,
    name: str | None = None,
    length: dict | None = None,
    width: dict | None = None,
    height: dict | None = None,
    radius: dict | None = None,
    radius1: dict | None = None,
    radius2: dict | None = None,
    placement: dict | None = None,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Create one ``Part::`` solid (box, cylinder, cone, sphere or torus) at document level.

    The object is never added to a Body. A partial primitive (``Angle*``) keeps FreeCAD's full
    turn. ``placement`` is ``{base: {x, y, z}, rotation: {axis, angle}}`` (see
    ``_placement_value``); an omitted key keeps the default of a new object.

    :raises ValidationError: unknown kind, a bad quantity or unit, a bad placement, or a name that
        is unusable or taken.
    :raises PartToolRefusal: ``part_primitive.fields`` or ``part_primitive.dimension``.
    """
    given = {
        "length": length,
        "width": width,
        "height": height,
        "radius": radius,
        "radius1": radius1,
        "radius2": radius2,
    }

    def precheck(document: object) -> None:
        _part_name_available(document, name)
        _part_primitive_values(kind, given)
        if placement is not None:
            _placement_value(placement, "placement")

    def op(document: object) -> list[str]:
        type_id, fields = _PART_PRIMITIVES[kind]
        values = _part_primitive_values(kind, given)
        obj = document.addObject(type_id, name)
        for field, prop in fields:
            setattr(obj, prop, values[field])
        if placement is not None:
            obj.Placement = _placement_value(placement, "placement")
        return [obj.Name]

    params = {
        "doc": doc,
        "kind": kind,
        "name": name,
        **given,
        "placement": placement,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"part {kind} {name}",
        "feature_part_primitive",
        params,
        op,
        audit_sink,
        precheck,
        recompute=recompute,
    )


_PART_BOOLEAN_OPERATIONS = ("cut", "fuse", "common")
_PART_BOOLEAN_MAX_TOOLS = 20
# Measured on FreeCAD 1.1.4 (whole call: recompute with refine, post_verify, two fingerprints and
# the snapshot). The bridge cannot interrupt a long OCC call, so the limits apply to the input.
# Faces: a box cut by 1,000 disjoint cylinders (3,006 faces) took 8.9 s, the same with 2,000
# (6,006 faces) 34 s; an interleaved box cut took 22.4 s at 3,072 faces, just above the limit.
# Solid pairs do not follow the face count: the common of two families of crossing cylinders took
# 13.4 s at 180 faces (900 pairs) and 37.7 s at 216 faces (1,296 pairs). Pairs are counted across
# every two inputs, because several tools are intersected with each other too: a plate cut by two
# families of 100 crossing cylinders (606 faces, 10,200 pairs in all) took 68.9 s. They are also
# counted inside each input, as the pairs of solids whose bounding boxes overlap, because
# Part::Cut fuses the tool solids pairwise: a plate cut by one compound of 100 + 100 crossing
# cylinders ran longer than 600 s. That term applies to every input and operation, although
# FreeCAD expands a compound into separate arguments only for a fuse and for the tools of a cut;
# it is conservative, and unmeasured for a common and for a cut base. The pass sorts the solids
# on x: 0.031 s for the 990 disjoint cylinders (count 0), 0.006 s for the 100 + 100 crossing
# compound (stopped above the limit). The slowest case measured within the limits is 21.9 s: a
# plate cut by one compound of 30 + 30 crossing cylinders (60 pairs across, 900 inside, 960 in
# all). All are under the 120 s feature timeout. The limits do not count intersecting face
# pairs: two single-solid combs with crossing teeth (652 faces, 1 pair) ran longer than 88 s
# (deferred-work.md).
_PART_BOOLEAN_MAX_FACES = 3000
_PART_BOOLEAN_MAX_SOLID_PAIRS = 1000


def _untrusted_reason(shape: object) -> str:
    """Say why the boolean kernel cannot be trusted on ``shape``."""
    if shape is None or shape.isNull():
        return "it carries no shape"
    try:
        volumes = list(shape_trust.solid_volumes(shape))
        if not volumes:
            return "it holds no solid"
        if None in volumes:
            return f"it is a {shape.ShapeType}, not made only of solids"
        if any(not math.isfinite(volume) or volume <= 0 for volume in volumes):
            return "a solid has a volume of 0 or less (reversed or degenerate)"
        return "it is not a valid shape"
    except Exception as exc:  # noqa: BLE001 - a shape that cannot be inspected is untrusted
        return f"it cannot be inspected ({exc})"


def _part_boolean_inputs(
    document: object, base: object, tools: object
) -> tuple[object, list[object]]:
    """Return ``(base, tools)`` as objects after the shape-free input rules.

    :raises ValidationError: an unknown input.
    :raises PartToolRefusal: ``part_boolean.invalid_input`` (tools not a list of 1 to 20 Names, or
        a repeated input).
    """
    if not isinstance(tools, list) or not 1 <= len(tools) <= _PART_BOOLEAN_MAX_TOOLS:
        raise PartToolRefusal(
            "part_boolean.invalid_input",
            f"tools must be a list of 1 to {_PART_BOOLEAN_MAX_TOOLS} object Names",
        )
    base_obj = _resolve_object(document, base, "base")
    tool_objs = [_resolve_object(document, item, "tools") for item in tools]
    names = [obj.Name for obj in (base_obj, *tool_objs)]
    if len(set(names)) != len(names):
        raise PartToolRefusal(
            "part_boolean.invalid_input", "base and tools must be distinct objects"
        )
    return base_obj, tool_objs


def _overlapping_solid_pairs(shape: object, cap: int) -> int:
    """Count the pairs of solids in ``shape`` whose bounding boxes overlap, stopping above ``cap``.

    Two solids that cannot touch cost the kernel nothing, so only overlapping boxes count: a
    compound of 990 disjoint cylinders counts 0, and a compound of two crossing families of 100
    cylinders counts ``cap + 1`` (the count stops as soon as it passes ``cap``). The solids are
    sorted on x and the inner loop ends at the first solid beyond the current x extent, but
    solids that share one x range and are apart in y or z make the pass quadratic in the solid
    count: the caller runs it only on inputs of at most 3,000 faces, hence 3,000 solids, which
    took 2.7 s for a column of 3,000 spheres (6,000 spheres took 11 s).
    """
    boxes = [solid.BoundBox for solid in shape.Solids]
    order = sorted(range(len(boxes)), key=lambda index: boxes[index].XMin)
    count = 0
    for position, first in enumerate(order):
        a = boxes[first]
        for later in range(position + 1, len(order)):
            b = boxes[order[later]]
            if b.XMin > a.XMax:
                break
            if b.YMin <= a.YMax and a.YMin <= b.YMax and b.ZMin <= a.ZMax and a.ZMin <= b.ZMax:
                count += 1
                if count > cap:
                    return count
    return count


def _check_part_boolean_inputs(base_obj: object, tool_objs: list[object]) -> None:
    """Refuse inputs a boolean cannot take, in cost order: placement, size, then shape trust.

    The face count is read before ``isValid()`` runs, because the validity check on a very large
    input holds the interpreter lock for as long as the boolean would.

    :raises PartToolRefusal: ``part_boolean.not_top_level``, ``part_boolean.too_complex`` or
        ``part_boolean.untrusted_shape``.
    """
    objects = [base_obj, *tool_objs]
    for obj in objects:
        parent = obj.getParentGeoFeatureGroup()
        if parent is not None:
            raise PartToolRefusal(
                "part_boolean.not_top_level",
                f"{obj.Name} sits inside {parent.Name}; a boolean takes top-level objects (a "
                "Body itself is allowed, a Body feature is not)",
            )
    for obj in objects:
        # An input reads Up-to-date while an object it is built from is Touched, so its own
        # State proves nothing: the whole dependency closure is read.
        for upstream in (obj, *obj.OutListRecursive):
            stale = _FAILED_STATES & set(upstream.State)
            if stale and not shim.is_frozen(upstream):
                subject = (
                    obj.Name if upstream is obj else f"{upstream.Name} (a dependency of {obj.Name})"
                )
                raise PartToolRefusal(
                    "part_boolean.untrusted_shape",
                    f"{subject} is {sorted(stale)}, so the shape of {obj.Name} may be out of date; "
                    "recompute the document first",
                )
    shapes = [getattr(obj, "Shape", None) for obj in objects]
    faces = sum(len(shape.Faces) for shape in shapes if shape is not None)
    solids = [len(shape.Solids) if shape is not None else 0 for shape in shapes]
    across = sum(a * b for a, b in itertools.combinations(solids, 2))
    # The pass inside the inputs runs only when the cheap counts pass: on an input of many
    # thousands of solids it would itself hold the interpreter lock for tens of seconds.
    counted = faces <= _PART_BOOLEAN_MAX_FACES and across <= _PART_BOOLEAN_MAX_SOLID_PAIRS
    budget = _PART_BOOLEAN_MAX_SOLID_PAIRS - across
    inside = 0
    for shape in shapes if counted else ():
        if shape is not None:
            inside += _overlapping_solid_pairs(shape, budget - inside)
        if inside > budget:
            break
    if not counted or inside > budget:
        inside_text = f"at least {inside}" if counted else "not counted"
        raise PartToolRefusal(
            "part_boolean.too_complex",
            f"the inputs hold {faces} faces (limit {_PART_BOOLEAN_MAX_FACES}), {across} solid "
            f"pairs across the inputs and {inside_text} overlapping inside one input (the "
            f"pairs together are limited to {_PART_BOOLEAN_MAX_SOLID_PAIRS}); the kernel call "
            "would hold the bridge for tens of seconds or more. Use fewer or simpler inputs",
        )
    for obj, shape in zip(objects, shapes, strict=True):
        if shape is None or not shape_trust.is_measurable_solid(shape):
            raise PartToolRefusal(
                "part_boolean.untrusted_shape",
                f"{obj.Name} cannot be used in a boolean: {_untrusted_reason(shape)}; FreeCAD "
                "returns wrong volumes or an empty result for such a shape",
            )


# The states a recompute leaves on an object whose own execute failed (as ``verify.py`` reads them).
_FAILED_STATES = frozenset({"Invalid", "Error", "Touched"})


def _part_boolean_result_check(name: str, operation: str, inputs: list[str]) -> Callable[..., None]:
    """Return a recompute check that the boolean result is a valid shape with a solid in it.

    FreeCAD reports an empty result as up to date: a common of disjoint or touching solids and a
    cut that removes everything give a ``Compound`` with no solid, and ``post_verify`` passes it.
    A boolean whose kernel result fails FreeCAD's own model check (the default
    ``Mod/Part/Boolean/CheckModel``) leaves the object in an error state with no shape.
    """
    subject = f"the {operation} {name} of {', '.join(map(str, inputs))}"

    def check(document: object, repeat: bool = False) -> None:
        result = document.getObject(name)
        if _FAILED_STATES & set(result.State):
            raise transaction.RecomputeFailure(
                "part_boolean.invalid_result", f"{subject} failed: {result.getStatusString()}"
            )
        shape = getattr(result, "Shape", None)
        if shape is None or shape.isNull() or not shape.Solids:
            raise transaction.RecomputeFailure(
                "part_boolean.empty_result", f"{subject} left no solid"
            )
        if not repeat and not shape.isValid():
            raise transaction.RecomputeFailure(
                "part_boolean.invalid_result", f"{subject} built an invalid shape"
            )
        volumes = [float(solid.Volume) for solid in shape.Solids]
        if any(not math.isfinite(volume) or volume <= 0 for volume in volumes):
            raise transaction.RecomputeFailure(
                "part_boolean.empty_result", f"{subject} left no solid of positive volume"
            )

    return step_mode.repeatable(check)


def feature_part_boolean(
    registry: DocumentRegistry,
    doc: str | None = None,
    operation: str | None = None,
    base: str | None = None,
    tools: list[str] | None = None,
    name: str | None = None,
    refine: bool = True,
    confirm: dict | None = None,
    audit_sink: object = None,
    recompute: bool = True,
) -> ResultEnvelope:
    """Cut, fuse or common of top-level solids, as ``Part::Cut``, ``Fuse`` or ``Common`` objects.

    One tool uses the two-input type. Several tools use ``Part::MultiFuse`` or ``MultiCommon``; a
    cut by several tools cuts their fuse, an extra ``Part::MultiFuse`` named ``<name>_tools``.
    ``Refine`` is set explicitly on every object made. The inputs and the intermediate fuse are
    hidden, as the GUI does (``ViewProviderBoolean``), so a headless call reads the same.

    :raises ValidationError: unknown operation, input or name, or ``refine`` is not a boolean.
    :raises PartToolRefusal: ``part_boolean.invalid_input``, ``part_boolean.not_top_level``,
        ``part_boolean.untrusted_shape`` or ``part_boolean.too_complex``.
    """
    several = isinstance(tools, list) and len(tools) > 1

    def precheck(document: object) -> None:
        if operation not in _PART_BOOLEAN_OPERATIONS:
            raise ValidationError(
                f"operation must be one of {list(_PART_BOOLEAN_OPERATIONS)}, got {operation!r}"
            )
        _require_bool(refine, "refine")
        _part_name_available(document, name)
        if operation == "cut" and several:
            _part_name_available(document, f"{name}_tools")
        _check_part_boolean_inputs(*_part_boolean_inputs(document, base, tools))

    def op(document: object) -> list[str]:
        base_obj, tool_objs = _part_boolean_inputs(document, base, tools)
        intermediate = []
        if operation == "cut":
            tool_obj = tool_objs[0]
            if several:
                tool_obj = document.addObject("Part::MultiFuse", f"{name}_tools")
                tool_obj.Shapes = tool_objs
                intermediate.append(tool_obj)
            result = document.addObject("Part::Cut", name)
            result.Base = base_obj
            result.Tool = tool_obj
        elif not several:
            type_id = "Part::Fuse" if operation == "fuse" else "Part::Common"
            result = document.addObject(type_id, name)
            result.Base = base_obj
            result.Tool = tool_objs[0]
        else:
            type_id = "Part::MultiFuse" if operation == "fuse" else "Part::MultiCommon"
            result = document.addObject(type_id, name)
            result.Shapes = [base_obj, *tool_objs]
        for obj in [*intermediate, result]:
            obj.Refine = refine
        for obj in [base_obj, *tool_objs, *intermediate]:
            obj.Visibility = False
        return [result.Name, *(obj.Name for obj in intermediate)]

    params = {
        "doc": doc,
        "operation": operation,
        "base": base,
        "tools": tools,
        "name": name,
        "refine": refine,
        "confirm": confirm,
    }
    return _feature_mutation(
        registry,
        doc,
        name,
        f"part {operation} {name}",
        "feature_part_boolean",
        params,
        op,
        audit_sink,
        precheck,
        state_probe=_object_state,
        recompute_check=_part_boolean_result_check(
            name, str(operation), [base, *(tools if isinstance(tools, list) else [])]
        ),
        recompute=recompute,
    )
