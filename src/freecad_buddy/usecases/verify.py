"""Read-only deterministic validators: ``verify_shape``, ``verify_sketch``, ``verify_recompute``.

Each resolves its document through the registry lock, builds a contracts-owned
``ValidationReport`` whose verdict is DERIVED from its checks (never asserted), and returns it
inside a ``ResultEnvelope``. ``verify_shape`` measures ``obj.Shape`` against the closed §7.2
assertion vocabulary (``usecases.assertions``) in an optional anchor frame, plus
``expect_solid_count``/``expect_valid``/``expect_watertight``, and never recomputes.
``verify_sketch`` and ``verify_recompute`` call ``doc.recompute()`` as a read-refresh, and
``verify_sketch`` then solves the sketch so its solver diagnostics are current; neither opens a
transaction. Unknown object, null ``Shape``, or a non-sketch raises
``ValidationError`` so the dispatch boundary maps it to ``INVALID_INPUT``. ``verify_shape`` with no
``object`` on a document holding several shape-bearing objects returns that ``INVALID_INPUT``
envelope itself, with ``detail.code`` and the candidate names.
"""

from __future__ import annotations

from freecad_buddy.contracts import (
    ASSERTION_FNS,
    CHECK_COMMON_KEYS,
    CHECK_OPTIONAL_KEYS,
    SHAPE_CHECK_FNS,
    VERIFY_SHAPE_FNS,
    ResultEnvelope,
    derive_verdict,
    summary_text,
)
from freecad_buddy.usecases import assertions, shim, stale
from freecad_buddy.usecases.documents import (
    DocumentRegistry,
    ValidationError,
    recompute_error_state,
)


def _banner() -> dict:
    """Return the report banner: FreeCAD version and element-map version (int or None)."""
    return {
        "freecad_version": shim.freecad_version(),
        "element_map_version": shim.element_map_version(),
    }


def _failure_detail(report: dict) -> dict:
    """Build the envelope ``ErrorDetail`` from the report's failed checks.

    The envelope contract requires a non-null ``detail`` whenever the status is not ``OK``. The
    code mirrors the verdict and the message names each failed check's id.
    """
    failed = [c for c in report.get("checks", []) if not c.get("passed")]
    ids = [c.get("id") for c in failed]
    return {
        "code": report["verdict"],
        "message": "; ".join(str(i) for i in ids) or report["verdict"],
        "objects": [report.get("subject", {}).get("object")]
        if report.get("subject", {}).get("object")
        else [],
    }


def summarize_recompute(report: dict) -> str:
    """One-line recompute summary: clean or failing object names."""
    failing = report.get("subject", {}).get("failing_objects", [])
    if not failing:
        return "Recompute clean: no errors."
    n = len(failing)
    names = ", ".join(failing[:3])
    suffix = f" (+{n - 3} more)" if n > 3 else ""
    return f"Recompute: {n} error(s): {names}{suffix}."


def summarize_shape(report: dict) -> str:
    """One-line shape summary: verdict + first failing check."""
    verdict = report.get("verdict", "?")
    obj = report.get("subject", {}).get("object", "?")
    failed = [c for c in report.get("checks", []) if not c.get("passed")]
    if not failed:
        return f"{obj}: shape checks passed ({verdict})."
    first = failed[0]
    return f"{obj}: {first.get('id', 'check')} failed ({verdict})."


def _report_envelope(report: dict, summary: str | None = None) -> ResultEnvelope:
    """Wrap a ValidationReport as a ResultEnvelope whose status mirrors the derived verdict.

    A non-``OK`` verdict carries a non-null ``detail`` per the envelope contract; an ``OK``
    verdict carries ``detail: None``.
    """
    verdict = report["verdict"]
    return {
        "schema": "fcb.result-envelope/1",
        "status": verdict,
        "detail": None if verdict == "OK" else _failure_detail(report),
        "structured_content": report,
        "text": summary if summary is not None else summary_text(report),
    }


def _finish(report: dict, summary: str | None = None) -> ResultEnvelope:
    """Attach schema/banner, derive the verdict, and wrap the report in an envelope."""
    report["schema"] = "fcb.validation-report/1"
    report["banner"] = _banner()
    report["verdict"] = derive_verdict(report)
    return _report_envelope(report, summary)


def _resolve_object(document: object, name: str | None):
    """Return the object named ``name`` on ``document``, or raise ``ValidationError``."""
    if not name:
        raise ValidationError("missing required 'object' name")
    obj = document.getObject(name)
    if obj is None:
        raise ValidationError(f"unknown object: {name}")
    return obj


_CANDIDATES_SHOWN = 10
OBJECT_REQUIRED_CODE = "verify_shape.object_required"


# The auto-created origin axes, planes and point carry a Shape but are never what a caller measures.
_ORIGIN_TYPE_IDS = frozenset({"App::Line", "App::Plane", "App::Point"})


class _AmbiguousObject(Exception):
    """The caller named no object and the document holds several shape-bearing ones."""

    def __init__(self, names: list[str], message: str):
        super().__init__(message)
        self.names = names


def _default_object(document: object):
    """Return the object to measure when the caller named none.

    The sole shape-bearing object is unambiguous. With several, the first would be a silent guess
    (often a sketch), so the call is refused with the candidates named. Origin axes, planes and the
    origin point do not count. With none, the document's first object keeps the earlier error path.

    :raises ValidationError: the document has no objects.
    :raises _AmbiguousObject: the document has several shape-bearing objects.
    """
    objects = list(document.Objects)
    if not objects:
        raise ValidationError("document has no objects to verify")
    bearing = [obj for obj in objects if obj.TypeId not in _ORIGIN_TYPE_IDS and _has_shape(obj)]
    if len(bearing) > 1:
        shown = ", ".join(f"{obj.Name} ({obj.Label})" for obj in bearing[:_CANDIDATES_SHOWN])
        extra = len(bearing) - _CANDIDATES_SHOWN
        suffix = f", +{extra} more" if extra > 0 else ""
        raise _AmbiguousObject(
            [obj.Name for obj in bearing],
            f"object is required: document has {len(bearing)} shape objects: {shown}{suffix}",
        )
    return bearing[0] if bearing else objects[0]


def _has_shape(obj: object) -> bool:
    shape = getattr(obj, "Shape", None)
    is_null = getattr(shape, "isNull", None)
    return shape is not None and not (is_null is not None and is_null())


def _validate_shape_check(check: dict) -> None:
    """Refuse a shape-fact check with a foreign key, or a missing or mistyped ``expect``.

    :raises ValidationError: naming the defect.
    """
    fn = check["fn"]
    unknown = set(check) - CHECK_COMMON_KEYS - CHECK_OPTIONAL_KEYS[fn]
    if unknown:
        raise ValidationError(f"{fn} does not take {sorted(unknown)}")
    if "expect" not in check:
        raise ValidationError(f"{fn} needs 'expect'")
    expect = check["expect"]
    if fn == "expect_solid_count":
        # JSON has one number type, so the schema's "integer" admits 1.0; so does this check.
        valid = (
            isinstance(expect, (int, float))
            and not isinstance(expect, bool)
            and (isinstance(expect, int) or expect.is_integer())
        )
    else:
        valid = isinstance(expect, bool)
    if not valid:
        raise ValidationError(f"{fn}.expect has the wrong shape: {expect!r}")


def _require_shape(obj: object, name: str):
    """Return ``obj.Shape`` or raise ``ValidationError`` when it is null/absent."""
    shape = getattr(obj, "Shape", None)
    is_null = getattr(shape, "isNull", None)
    if shape is None or (is_null is not None and is_null()):
        raise ValidationError(f"object has no shape: {name}")
    return shape


def _bbox_extents(shape: object) -> list[float]:
    bb = shape.BoundBox
    return [bb.XLength, bb.YLength, bb.ZLength]


def _is_watertight(shape: object) -> bool:
    """Whether ``shape`` is a single closed solid: exactly one solid and ``isClosed()``.

    A shape whose ``isClosed`` is absent or raises cannot report closure and surfaces as
    ``ValidationError`` rather than a false ``not watertight``.
    """
    if len(shape.Solids) != 1:
        return False
    is_closed = getattr(shape, "isClosed", None)
    if is_closed is None:
        raise ValidationError("shape does not support closure measurement")
    try:
        return bool(is_closed())
    except Exception as exc:  # noqa: BLE001
        raise ValidationError(f"cannot measure shape closure: {exc}") from exc


def _check_expect_solid_count(shape: object, expect) -> dict:
    measured = len(shape.Solids)
    expected = int(expect)
    passed = measured == expected
    return {
        "id": "shape.solid_count",
        "measured": measured,
        "expected": expected,
        "tolerance": None,
        "passed": passed,
        "detail": {"message": f"solids {measured} vs {expected}"},
    }


def _check_expect_valid(shape: object, expect) -> dict:
    measured = bool(shape.isValid())
    expected = bool(expect)
    passed = measured == expected
    return {
        "id": "shape.valid",
        "measured": measured,
        "expected": expected,
        "tolerance": None,
        "passed": passed,
        "detail": {"message": f"isValid() {measured} vs {expected}"},
    }


def _check_expect_watertight(shape: object, expect) -> dict:
    measured = _is_watertight(shape)
    expected = bool(expect)
    passed = measured == expected
    return {
        "id": "shape.watertight",
        "measured": measured,
        "expected": expected,
        "tolerance": None,
        "passed": passed,
        "detail": {"message": f"watertight {measured} vs {expected}"},
    }


_ASSERTIONS = {
    "expect_solid_count": _check_expect_solid_count,
    "expect_valid": _check_expect_valid,
    "expect_watertight": _check_expect_watertight,
}


def _measured_facts(shape: object) -> list[dict]:
    """Return the bare measured shape facts (all passed, no expected) for a checkless call."""
    return [
        {"id": "shape.volume", "measured": float(shape.Volume), "passed": True},
        {"id": "shape.bbox", "measured": _bbox_extents(shape), "passed": True},
        {"id": "shape.solid_count", "measured": len(shape.Solids), "passed": True},
        {"id": "shape.valid", "measured": bool(shape.isValid()), "passed": True},
        {"id": "shape.watertight", "measured": _is_watertight(shape), "passed": True},
    ]


def verify_shape(
    registry: DocumentRegistry,
    doc: str | None = None,
    object: str | None = None,
    checks: list | None = None,
    anchor_frame: dict | None = None,
) -> ResultEnvelope:
    """Measure an object's shape against the closed assertion vocabulary, read-only.

    ``checks`` is a list of ``{fn, expect, ...}``; a §7.2 ``fn`` is measured by
    ``usecases.assertions`` in ``anchor_frame`` (``{kind, ref}``, the global frame when omitted),
    and ``expect_solid_count``/``expect_valid``/``expect_watertight`` here. When ``checks`` is
    omitted the report carries the bare measured shape facts with ``passed=true`` and no expected.
    When ``object`` is omitted the document's one shape-bearing object is measured; several are
    refused, naming them. The banner records the resolved frame. Never recomputes. An unknown
    object, a null ``Shape``, or a malformed check or frame raises ``ValidationError``.
    """

    def read(handle: str, document: object) -> ResultEnvelope:
        envelope = read_shape(document, object, checks, anchor_frame)
        measured = envelope["structured_content"].get("subject", {}).get("object")
        return stale.attach_stale_warnings(
            envelope, registry, handle, document, stale.objects_named(document, [measured])
        )

    return registry.with_document(doc, read)


def read_shape(
    document: object,
    object: str | None = None,
    checks: list | None = None,
    anchor_frame: dict | None = None,
) -> ResultEnvelope:
    """Measure ``object``'s shape on an already-resolved ``document``, holding no registry lock.

    The registry lock is not reentrant, so a caller already inside ``with_document`` — a mutation
    reporting the state it just produced — must reach the measurement this way rather than
    through :func:`verify_shape`, which would deadlock.

    :raises ValidationError: the object is unknown, its ``Shape`` is null, or a check or the
        anchor frame is malformed.

    Returns, rather than raises, the ``INVALID_INPUT`` envelope for an omitted ``object`` on a
    document with several shape-bearing objects: its ``structured_content`` is empty.
    """
    if object is not None:
        obj = _resolve_object(document, object)
    else:
        try:
            obj = _default_object(document)
        except _AmbiguousObject as ambiguous:
            message = str(ambiguous)
            return {
                "schema": "fcb.result-envelope/1",
                "status": "INVALID_INPUT",
                "detail": {
                    "code": OBJECT_REQUIRED_CODE,
                    "message": message,
                    "objects": ambiguous.names,
                },
                "structured_content": {},
                "text": message,
            }
    shape = assertions.document_shape(obj, _require_shape(obj, obj.Name))

    checks = checks or []
    for check in checks:
        if not isinstance(check, dict):
            raise ValidationError(f"check must be an object, got {check!r}")
        fn = check.get("fn")
        # A non-string fn (a nested object) is unhashable, so the membership test would raise.
        if not isinstance(fn, str) or fn not in VERIFY_SHAPE_FNS:
            raise ValidationError(f"unknown assertion fn: {fn!r}")
        if fn in SHAPE_CHECK_FNS:
            _validate_shape_check(check)
    primitives = [check for check in checks if check["fn"] in ASSERTION_FNS]
    measured, frame = assertions.evaluate_checks(document, shape, anchor_frame, primitives)

    report: dict = {"subject": {"object": obj.Name}}
    if checks:
        pending = iter(measured)
        report["checks"] = [
            next(pending)
            if check["fn"] in ASSERTION_FNS
            else _ASSERTIONS[check["fn"]](shape, check.get("expect"))
            for check in checks
        ]
    else:
        report["checks"] = _measured_facts(shape)
    report["schema"] = "fcb.validation-report/1"
    report["banner"] = {**_banner(), "anchor_frame": frame}
    report["verdict"] = derive_verdict(report)
    return _report_envelope(report, summarize_shape(report))


def _getattr_list(obj: object, name: str) -> list:
    """Return ``obj.name`` coerced to a list, or ``[]`` when the attribute is absent/unreadable."""
    value = getattr(obj, name, None)
    if value is None:
        return []
    try:
        return list(value)
    except TypeError:
        return [value]


def constraint_refs(sketch_obj: object, solver_ids: list) -> list[dict]:
    """Map 1-based solver ids to ``{id, name, type}`` refs naming ``Constraints[id-1]``.

    An id outside the constraint list (a diagnostic naming a constraint the solver has already
    dropped) yields a ref carrying only its id.
    """
    constraints = list(getattr(sketch_obj, "Constraints", []) or [])
    refs = []
    for raw in solver_ids:
        solver_id = int(raw)
        ref: dict = {"id": solver_id}
        if 1 <= solver_id <= len(constraints):
            constraint = constraints[solver_id - 1]
            ref["name"] = str(getattr(constraint, "Name", "") or "")
            ref["type"] = str(getattr(constraint, "Type", "") or "")
        refs.append(ref)
    return refs


def _describe_ref(ref: dict) -> str:
    """Render a ``constraint_refs`` entry as ``<id> <type> '<name>'``, omitting absent parts."""
    parts = [str(ref["id"]), ref.get("type", "")]
    if ref.get("name"):
        parts.append(repr(ref["name"]))
    return " ".join(part for part in parts if part)


def verify_sketch(
    registry: DocumentRegistry, doc: str | None = None, sketch: str | None = None
) -> ResultEnvelope:
    """Grade a Sketcher sketch per AD-8, reading properties after a recompute and a solve.

    PASS ⇔ ``solve()`` returns 0, ``FullyConstrained`` and ``dof == 0``, with no hard-fail
    condition. HARD FAIL on non-empty conflicting/malformed/redundant, ``dof < 0`` or
    ``dof > 0``, or any degenerate geometry. ``evaluate_bad`` is a reported diagnostic: it is
    true only alongside malformed constraints, which already fail. Partially redundant
    constraints are WARN only. No constraint is ever auto-removed. A non-sketch object raises
    ``ValidationError``.
    """

    def read(handle: str, document: object) -> ResultEnvelope:
        from freecad_buddy.usecases import unverified

        refusal = unverified.close_unverified(registry, handle, document)
        if refusal is not None:
            return refusal
        envelope = read_sketch(document, sketch)
        measured = envelope["structured_content"].get("subject", {}).get("sketch")
        return stale.attach_stale_warnings(
            envelope, registry, handle, document, stale.objects_named(document, [measured])
        )

    return registry.with_document(doc, read)


def _geometry_signature(obj: object) -> tuple | None:
    """The bounding box of each geometry of ``obj``, rounded; ``None`` when it cannot be read."""
    try:
        return tuple(
            tuple(
                round(value, 9)
                for value in (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax)
            )
            for box in (geometry.toShape().BoundBox for geometry in obj.Geometry)
        )
    except Exception:  # noqa: BLE001 - a sketch without readable geometry has no signature
        return None


def read_sketch(document: object, sketch: str | None = None) -> ResultEnvelope:
    """Grade ``sketch`` on an already-resolved ``document``, holding no registry lock.

    The registry lock is not reentrant, so a caller already inside ``with_document`` — a
    mutation reporting the state it just produced — must reach the grading this way rather than
    through :func:`verify_sketch`, which would deadlock.

    :raises ValidationError: ``sketch`` names no object, or names one that is not a sketch.
    """

    obj = _resolve_object(document, sketch)
    if not str(getattr(obj, "TypeId", "")).startswith("Sketcher::"):
        raise ValidationError(f"object is not a sketch: {sketch}")

    document.recompute()
    # DoF returns the last solve's count (SketchObjectPyImp.cpp:2644), and recompute() does not
    # re-execute an untouched sketch opened from a file, so it would read 0. FreeCAD itself
    # solves when no recompute runs (SketchObject.cpp:922).
    solve = getattr(obj, "solve", None)
    was_touched = "Touched" in getattr(obj, "State", ())
    signature_before = _geometry_signature(obj)
    solve_code = int(solve()) if callable(solve) else 0
    purge_touched = getattr(obj, "purgeTouched", None)
    if (
        not was_touched
        and "Touched" in getattr(obj, "State", ())
        and callable(purge_touched)
        and signature_before is not None
        and _geometry_signature(obj) == signature_before
    ):
        # A successful solve() writes the solved geometry back
        # (SketchObjectConstraints.cpp:164-170), which marks the sketch Touched although its
        # geometry is unchanged. Grading is read-only. A solve that moved the geometry keeps the
        # flag, so the next recompute rebuilds what depends on the sketch.
        purge_touched()

    dof = int(getattr(obj, "DoF", getattr(obj, "DoFs", 0)) or 0)
    # solve() writes FullyConstrained only when it returns 0 (SketchObject.cpp:611-623); after
    # any other code the flag still holds an earlier solve's value.
    fully_constrained = solve_code == 0 and bool(getattr(obj, "FullyConstrained", False))
    conflicting = _getattr_list(obj, "ConflictingConstraints")
    malformed = _getattr_list(obj, "MalformedConstraints")
    redundant = _getattr_list(obj, "RedundantConstraints")
    partially_redundant = _getattr_list(obj, "PartiallyRedundantConstraints")

    # evaluateConstraints() detects invalid-index constraints, but on FreeCAD 1.1 it returns
    # True even for a healthy sketch; MalformedConstraints is the authoritative signal, so the
    # method only counts when malformed constraints are actually present.
    evaluate = getattr(obj, "evaluateConstraints", None)
    evaluate_bad = bool(malformed) and (bool(evaluate()) if callable(evaluate) else False)

    detect = getattr(obj, "detectDegeneratedGeometries", None)
    degenerate_count = int(detect(1e-7)) if callable(detect) else 0

    message = (
        f"dof={dof}, conflicting={len(conflicting)}, malformed={len(malformed)}, "
        f"evaluate_bad={evaluate_bad}, degenerate={degenerate_count}"
    )
    # FreeCAD fails execute() on full redundancy (SketchObject.cpp:301-304), so it fails here too.
    if redundant:
        message += "; redundant: " + ", ".join(
            _describe_ref(ref) for ref in constraint_refs(obj, redundant)
        )
    if solve_code != 0:
        message += f"; solve() returned {solve_code}"

    checks = [
        {
            "id": "sketch.fully_constrained",
            "measured": fully_constrained,
            "expected": True,
            "passed": fully_constrained
            and dof == 0
            and not conflicting
            and not malformed
            and not redundant
            and not evaluate_bad
            and degenerate_count == 0,
            "detail": {"message": message},
        }
    ]

    # FreeCAD only logs partial redundancy (SketchObject.cpp:602-606), so it stays a warning.
    warnings = []
    if partially_redundant:
        warnings.append(
            {
                "id": "sketch.partially_redundant",
                "measured": [int(i) for i in partially_redundant],
                "passed": False,
                "detail": {"message": "partially redundant constraints present (warning only)"},
            }
        )

    report = {
        "subject": {
            "sketch": obj.Name,
            "dof": dof,
            "fully_constrained": fully_constrained,
            "geometry_count": int(getattr(obj, "GeometryCount", 0) or 0),
            "constraint_count": int(getattr(obj, "ConstraintCount", 0) or 0),
            "conflicting": constraint_refs(obj, conflicting),
            "malformed": constraint_refs(obj, malformed),
            "redundant": constraint_refs(obj, redundant),
            "partially_redundant": constraint_refs(obj, partially_redundant),
            "solver_status_code": solve_code,
        },
        "checks": checks,
        "warnings": warnings,
    }
    return _finish(report)


def verify_recompute(registry: DocumentRegistry, doc: str | None = None) -> ResultEnvelope:
    """Recompute the document and report every object left in an error state, read-only.

    Calls ``doc.recompute()`` (a read-refresh) then collects every object left in an error state
    ("Invalid"/"Error", or still "Touched" — a silent skip), reporting its ``Name`` and
    ``getStatusString()`` in a failed check tagged ``recompute.*`` so the verdict classes as
    ``RECOMPUTE_ERROR``. A clean document yields a single passed check.
    """

    def read(handle: str, document: object) -> ResultEnvelope:
        from freecad_buddy.usecases import unverified

        refusal = unverified.close_unverified(registry, handle, document)
        if refusal is not None:
            return refusal
        document.recompute()

        failing = [
            {"name": obj.Name, "status": _status_string(obj)}
            for obj in document.Objects
            if recompute_error_state(obj)
        ]

        if failing:
            checks = [
                {
                    "id": "recompute.object",
                    "measured": entry["status"],
                    "expected": None,
                    "passed": False,
                    "detail": {
                        "code": "recompute.error",
                        "message": f"{entry['name']}: {entry['status']}",
                        "objects": [entry["name"]],
                    },
                }
                for entry in failing
            ]
        else:
            checks = [
                {
                    "id": "recompute.clean",
                    "measured": 0,
                    "expected": 0,
                    "passed": True,
                    "detail": {"message": "no object left in an error state"},
                }
            ]

        report = {
            "subject": {"failing_objects": [entry["name"] for entry in failing]},
            "checks": checks,
        }
        report["schema"] = "fcb.validation-report/1"
        report["banner"] = _banner()
        report["verdict"] = derive_verdict(report)
        envelope = _report_envelope(report, summarize_recompute(report))
        return stale.attach_stale_warnings(
            envelope, registry, handle, document, document.Objects, closure=False
        )

    return registry.with_document(doc, read)


def _status_string(obj: object) -> str:
    """Return ``obj.getStatusString()`` or an empty string when unavailable."""
    getter = getattr(obj, "getStatusString", None)
    return getter() if callable(getter) else ""
