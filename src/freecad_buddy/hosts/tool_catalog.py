"""Shared tool catalog: the single source of the RPC/MCP tool surface.

One catalog serves every host. ``tool_specs()`` returns the ordered ``ToolSpec`` list (names,
schemas, timeouts, mutating/audit metadata) and each spec knows how to build its handler from
the use-case registries.

``build_inline_handlers`` builds a ``MethodRegistry`` from the catalog. When a ``Marshal`` is
passed each handler is wrapped in ``marshal.call`` (the headless inline host, whose
``InlineExecutor`` is a same-thread no-op); when ``marshal`` is ``None`` the handler calls the
use case directly (the listener path, where the ``RpcListener`` owns the single ``marshal.call``
and a second layer would deadlock the Qt main thread). ``script_exec`` is the one exception on
the inline host: it gets a further bounded layer that runs the exec body on a worker thread so
its declared budget is enforced.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from freecad_buddy.adapters import export_oracle, export_verdict
from freecad_buddy.adapters.marshal import Marshal, ThreadExecutor
from freecad_buddy.adapters.render_probe import OffscreenRenderPort, render_capability_flag
from freecad_buddy.adapters.rpc_dispatch import MethodRegistry, RpcMethod
from freecad_buddy.contracts import (
    ANCHOR_FRAME_KINDS,
    CHECK_OPTIONAL_KEYS,
    CHECK_REQUIRED_KEYS,
    VERIFY_SHAPE_FNS,
    GuiSessionPort,
    RenderPort,
    ViewportPort,
    with_framing_text,
)
from freecad_buddy.usecases import script_exec as script_exec_uc
from freecad_buddy.usecases import (
    batch,
    confirm,
    exports,
    features,
    framing,
    freeze,
    preview,
    queries,
    screenshot,
    shim,
    sketches,
    verify,
    view_fit,
)
from freecad_buddy.usecases.capabilities import (
    Capabilities,
    auto_approve_enabled,
    exec_registered,
)
from freecad_buddy.usecases.documents import DocumentRegistry
from freecad_buddy.usecases.exports import ExportRegistry
from freecad_buddy.usecases.parameter_types import PARAMETER_PROPERTY_TYPES

_DOC_SCHEMA = {"type": "string", "description": "opaque fcb-doc handle"}
# What a step the budget function cannot price adds: a typed tool's own default budget.
_DEFAULT_STEP_BUDGET_S = 120.0
# A preview saves a copy, reopens it, runs the operation and renders: 60 s around the operation.
_PREVIEW_OVERHEAD_S = 60.0
_PREVIEW_BUDGET_S = _PREVIEW_OVERHEAD_S + _DEFAULT_STEP_BUDGET_S

# HandlerFactory returns the raw, un-marshaled handler for a tool given the use-case registries,
# capabilities, and the two host-injected ports: the ``RenderPort`` (offscreen renders, every
# host) and the ``ViewportPort`` (the live camera, the GUI host only; ``None`` elsewhere).
# ``build_inline_handlers`` optionally wraps its result in ``marshal.call``.
HandlerFactory = Callable[
    [DocumentRegistry, ExportRegistry, Capabilities, RenderPort, ViewportPort | None],
    Callable[..., dict],
]


@dataclass(frozen=True)
class ToolSpec:
    """A tool's wire metadata plus a factory for its un-marshaled handler."""

    name: str
    make_handler: HandlerFactory
    input_schema: dict
    description: str
    timeout_s: float
    mutating: bool = False
    audit_event: str = "mutation"
    structured_output: bool = True
    # Derives one call's run budget from its params; ``None``: ``timeout_s`` is the budget.
    budget: Callable[[dict], float] | None = None

    def run_budget_s(self, params: dict) -> float:
        """The seconds one call may run once sent."""
        return self.timeout_s if self.budget is None else self.budget(params)


def _mesh_verify_handler(doc_registry, export_registry, marshal: Marshal | None, fmt):
    """Build the merged mesh-verify handler (FreeCAD self-read leg + oracle legs).

    The self-read leg touches FreeCAD; when a ``marshal`` is given it runs through it, otherwise
    it is called directly (the listener marshals the whole dispatch). The oracle legs read the
    written file without FreeCAD.
    """
    self_read_uc = {
        "stl": exports.export_self_read_stl,
        "3mf": exports.export_self_read_3mf,
    }[fmt]

    def handler(**params):
        def _self_read():
            return self_read_uc(doc_registry, export_registry, **params)

        self_read = marshal.call(_self_read, 120.0) if marshal is not None else _self_read()
        facts = self_read["structured_content"]
        source = facts["source"]
        band = facts["volume_band"]
        path = facts["path"]
        decimals = shim.display_decimals()
        if fmt == "stl":
            oracle_legs = [
                export_oracle.safe_oracle(
                    "trimesh_stl",
                    lambda: export_oracle.stl_oracle(
                        path, source["volume"], band, decimals, facts.get("facet_counts")
                    ),
                ),
                export_oracle.safe_oracle(
                    "stdlib_stl",
                    lambda: export_oracle.StdlibStlOracle().check(path, facts.get("facet_counts")),
                ),
            ]
        else:
            oracle_legs = [
                export_oracle.safe_oracle(
                    "lib3mf",
                    lambda: export_oracle.mesh3mf_oracle(
                        path,
                        source["is_mm"],
                        source["volume"],
                        band,
                        decimals,
                        facts.get("objects"),
                    ),
                ),
            ]
        return export_verdict.assemble_export_verdict(oracle_legs, facts, facts["banner"])

    return handler


_EXPORT_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "doc": _DOC_SCHEMA,
        "path": {"type": "string"},
        "objects": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["doc", "path"],
    "additionalProperties": False,
}
_MESH_EXPORT_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "doc": _DOC_SCHEMA,
        "path": {"type": "string"},
        "objects": {"type": "array", "items": {"type": "string"}},
        "linear": {"type": "number"},
        "angular": {"type": "number"},
    },
    "required": ["doc", "path"],
    "additionalProperties": False,
}
_VERIFY_EXPORT_INPUT_SCHEMA = {
    "type": "object",
    "properties": {"doc": _DOC_SCHEMA, "export_id": {"type": "string"}},
    "required": ["doc", "export_id"],
    "additionalProperties": False,
}
_EXPORT_STEP_INPUT_SCHEMA = {
    **_EXPORT_INPUT_SCHEMA,
    "properties": {
        **_EXPORT_INPUT_SCHEMA["properties"],
        "ap": {"enum": ["AP214", "AP242"], "default": "AP242"},
    },
}

_SELECTOR_SCHEMA = {
    "type": "object",
    "properties": {
        "object": {"type": "string"},
        "element_type": {"enum": ["face", "edge", "vertex"]},
        "index": {"type": "integer", "minimum": 0},
        "mapped_name": {"type": "string"},
    },
    "required": ["object"],
    "additionalProperties": False,
}
_SCREENSHOT_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "doc": _DOC_SCHEMA,
        "view": {
            "type": "object",
            "properties": {
                "include": {"type": "array", "items": {"type": "string"}},
                "exclude": {"type": "array", "items": {"type": "string"}},
                "styles": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "object": {"type": "string"},
                            "transparency": {"type": "integer", "minimum": 0, "maximum": 100},
                            "color": {
                                "type": "array",
                                "items": {"type": "number"},
                                "minItems": 3,
                                "maxItems": 3,
                            },
                        },
                        "required": ["object"],
                        "additionalProperties": False,
                    },
                },
                "focus": _SELECTOR_SCHEMA,
                "highlight": _SELECTOR_SCHEMA,
                "camera": {
                    "enum": ["iso", "front", "top", "right", "left", "back", "bottom", "custom"],
                    "default": "iso",
                },
                "custom_orientation": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 4,
                    "maxItems": 4,
                },
                "width": {"type": "integer", "default": 1920, "maximum": 1920},
                "height": {"type": "integer", "default": 1920, "maximum": 1920},
            },
            "additionalProperties": False,
        },
    },
    "required": ["doc"],
    "additionalProperties": False,
}


def _quantity_schema(units: list[str]) -> dict:
    """A ``{value, unit}`` quantity whose unit is restricted to ``units``.

    The use cases accept millimetres for lengths and degrees for angles, so the boundary carries
    the same restriction rather than advertising an open string it will later refuse.
    """
    return {
        "type": "object",
        "properties": {
            "value": {"type": "number"},
            "unit": {"enum": units, "description": "explicit unit"},
        },
        "required": ["value", "unit"],
        "additionalProperties": False,
    }


_LENGTH_QUANTITY_SCHEMA = _quantity_schema(["mm"])
_ANGLE_QUANTITY_SCHEMA = _quantity_schema(["deg"])
_PLACEMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "base": {
            "type": "object",
            "properties": {
                "x": _LENGTH_QUANTITY_SCHEMA,
                "y": _LENGTH_QUANTITY_SCHEMA,
                "z": _LENGTH_QUANTITY_SCHEMA,
            },
            "additionalProperties": False,
        },
        "rotation": {
            "type": "object",
            "properties": {
                "axis": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 3,
                    "maxItems": 3,
                    "description": "rotation axis [x, y, z], not all zero; normalised",
                },
                "angle": _ANGLE_QUANTITY_SCHEMA,
            },
            "additionalProperties": False,
        },
    },
    "additionalProperties": False,
    "description": "{base: {x, y, z}, rotation: {axis, angle}}; an omitted key keeps the default "
    "of a new object (base at the origin, no rotation)",
}
# For fields whose dimension is chosen at call time: a constraint datum's, from the target
# constraint's type, and a pattern's offset, from the pattern kind.
_QUANTITY_SCHEMA = _quantity_schema(["mm", "deg"])
# The contracts Selector (contracts/document.py); sketch tools resolve the mapped_name variant.
_SUBELEMENT_SELECTOR_SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"enum": ["mapped_name", "geometric"]},
        "object": {"type": "string", "description": "immutable object Name"},
        "mapped_name": {"type": "string"},
        "element_map_version": {"type": "integer"},
        "element_type": {"enum": ["face", "edge", "vertex"]},
        "query": {"type": "object"},
    },
    "required": ["kind", "object"],
    "additionalProperties": False,
}
_RECOMPUTE_SCHEMA = {
    "type": "boolean",
    "default": True,
    "description": (
        "false commits the edit without a recompute and without checking it; its objects join "
        "the document's unverified set, which the bridge checks in one 'close unverified' "
        "transaction before the next recomputing call (AD-5). The result's post_verify then "
        "carries deferred: true, so passed states no check result. A tool that reads existing "
        "geometry (a face, edge or shape reference, a profile, a base solid) closes the set "
        "first even with recompute false, so it reads no stale shape."
    ),
}
# The confirm gate's wire shape. `autoApprove` is deliberately absent: the posture is an
# operator-set environment flag carried on the capability record, and a client that could ask for
# it on the wire would be self-approving its own mutation.
_CONFIRM_SCHEMA = {
    "type": "object",
    "description": (
        "needed when the operator turned auto-approve off (FREECAD_BUDDY_AUTO_APPROVE set to any "
        "value other than 1); this mutation is then refused without it. When sent, it is checked "
        "in every posture. Call preview_dry_run for the same tool and arguments on the same "
        "document, then pass back the preview_id it returned."
    ),
    "properties": {
        "preview_id": {
            "type": "string",
            "description": "the signed token preview_dry_run returned for this exact operation",
        },
        "elicitation_action": {
            "enum": ["accept"],
            "description": "recorded outcome; decline/cancel never reach a mutation tool",
        },
    },
    "required": ["preview_id"],
    "additionalProperties": False,
}
_GEOMETRY_SPEC_SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"enum": ["line_segment", "circle", "arc_of_circle", "point"]},
        "start": {
            "type": "array",
            "items": {"type": "number"},
            "minItems": 2,
            "maxItems": 3,
            "description": "line start; a point takes start or center, not both",
        },
        "end": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 3},
        "center": {
            "type": "array",
            "items": {"type": "number"},
            "minItems": 2,
            "maxItems": 3,
            "description": "circle/arc center; a point takes start or center, not both",
        },
        "radius": _LENGTH_QUANTITY_SCHEMA,
        "start_angle": _ANGLE_QUANTITY_SCHEMA,
        "end_angle": _ANGLE_QUANTITY_SCHEMA,
        "construction": {"type": "boolean", "default": False},
    },
    "required": ["kind"],
    "additionalProperties": False,
}
_CONSTRAINT_SPEC_SCHEMA = {
    "type": "object",
    "properties": {
        "type": {
            "enum": [
                "Coincident",
                "Horizontal",
                "Vertical",
                "Parallel",
                "Perpendicular",
                "Tangent",
                "Equal",
                "Symmetric",
                "PointOnObject",
                "Block",
                "Distance",
                "DistanceX",
                "DistanceY",
                "Radius",
                "Diameter",
                "Angle",
            ]
        },
        "first": {"type": "integer", "description": "sketch geo_id; -1 HAxis, -2 VAxis"},
        "first_pos": {
            "enum": [0, 1, 2, 3],
            "description": "PointPos: 0 none, 1 start, 2 end, 3 mid",
        },
        "second": {
            "type": "integer",
            "description": "omit for single-point DistanceX/DistanceY: first, first_pos, value",
        },
        "second_pos": {"enum": [0, 1, 2, 3], "description": "requires second"},
        "third": {"type": "integer"},
        "third_pos": {"enum": [0, 1, 2, 3]},
        "value": _QUANTITY_SCHEMA,
        "name": {"type": "string", "description": "intent-bearing constraint name"},
        "driving": {"type": "boolean", "default": True},
    },
    "required": ["type", "first"],
    "additionalProperties": False,
}
_CONSTRAINT_REF_SCHEMA = {
    "anyOf": [
        {"type": "integer", "minimum": 1, "description": "1-based solver id"},
        {"type": "string", "description": "constraint Name"},
    ]
}


def _sketch_schema(properties, required):
    """A sketch tool input schema: doc handle, the tool's own fields, and the confirm gate.

    ``confirm`` is not in ``required``: it is mandatory for a client, but a host running the
    operator auto-approve posture accepts a call without one, and the specs are built before the
    capability record is read. The gate's requirement is stated in ``_CONFIRM_SCHEMA`` instead.
    """
    return {
        "type": "object",
        "properties": {
            "doc": _DOC_SCHEMA,
            **properties,
            "recompute": _RECOMPUTE_SCHEMA,
            "confirm": _CONFIRM_SCHEMA,
        },
        "required": ["doc", *required],
        "additionalProperties": False,
    }


def _sketch_method(name, fn, schema, description):
    """A ``ToolSpec`` for a sketch mutation use case.

    The handler passes no ``audit_sink``: ``HandlerFactory`` has no sink parameter, and the MCP
    server already writes a before/after record for every ``mutating`` tool.
    """

    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda **p: fn(doc_registry, **p)

    return ToolSpec(
        name=name,
        make_handler=make,
        input_schema=schema,
        description=description,
        timeout_s=120.0,
        mutating=True,
    )


def _sketch_specs():
    """The eight ``sketch_*`` mutation specs, in catalog order."""
    return [
        _sketch_method(
            "sketch_create",
            sketches.sketch_create,
            _sketch_schema(
                {
                    "name": {"type": "string"},
                    "plane": {"enum": ["XY", "XZ", "YZ"]},
                    "face": _SUBELEMENT_SELECTOR_SCHEMA,
                    "body": {
                        "type": "string",
                        "description": "PartDesign Body Name to adopt the sketch into",
                    },
                },
                ["name"],
            ),
            "Create a sketch on a base plane (XY/XZ/YZ) or attached to a planar face. "
            "A new sketch is empty, so it commits fully constrained. Pass 'body' to place it "
            "inside the Body that will consume it.",
        ),
        _sketch_method(
            "sketch_add_geometry",
            sketches.sketch_add_geometry,
            _sketch_schema(
                {
                    "sketch": {"type": "string"},
                    "geometry": {
                        "type": "array",
                        "items": _GEOMETRY_SPEC_SCHEMA,
                        "minItems": 1,
                    },
                    "constraints": {
                        "type": "array",
                        "items": _CONSTRAINT_SPEC_SCHEMA,
                        "description": "applied in the same transaction as the geometry",
                    },
                },
                ["sketch", "geometry"],
            ),
            "Add typed geometry; returns 0-based geo_ids. Geometry alone leaves the sketch "
            "under-constrained, which post-verify rolls back (geometry included) — send the "
            "constraints that pin it in the same call.",
        ),
        _sketch_method(
            "sketch_remove_geometry",
            sketches.sketch_remove_geometry,
            _sketch_schema(
                {
                    "sketch": {"type": "string"},
                    "geo_ids": {
                        "type": "array",
                        "items": {"type": "integer", "minimum": 0},
                        "minItems": 1,
                    },
                },
                ["sketch", "geo_ids"],
            ),
            "Remove sketch geometry by 0-based geo_id; FreeCAD drops its dependent constraints.",
        ),
        _sketch_method(
            "sketch_add_constraint",
            sketches.sketch_add_constraint,
            _sketch_schema(
                {
                    "sketch": {"type": "string"},
                    "constraints": {
                        "type": "array",
                        "items": _CONSTRAINT_SPEC_SCHEMA,
                        "minItems": 1,
                    },
                },
                ["sketch", "constraints"],
            ),
            "Add typed constraints; returns 1-based solver ids. A conflicting, malformed or "
            "fully redundant set rolls back with the offending ids named; partially redundant "
            "constraints warn only.",
        ),
        _sketch_method(
            "sketch_remove_constraint",
            sketches.sketch_remove_constraint,
            _sketch_schema(
                {
                    "sketch": {"type": "string"},
                    "constraints": {
                        "type": "array",
                        "items": _CONSTRAINT_REF_SCHEMA,
                        "minItems": 1,
                    },
                },
                ["sketch", "constraints"],
            ),
            "Remove constraints named by 1-based solver id or by name.",
        ),
        _sketch_method(
            "sketch_set_datum",
            sketches.sketch_set_datum,
            _sketch_schema(
                {
                    "sketch": {"type": "string"},
                    "constraint": _CONSTRAINT_REF_SCHEMA,
                    "value": _QUANTITY_SCHEMA,
                    "sense": {
                        "enum": ["autodecide", "external", "internal"],
                        "description": "tangency for a Tangent or Perpendicular constraint",
                    },
                },
                ["sketch", "constraint"],
            ),
            "Change a driving constraint's datum: 'value' for a dimensional constraint (mm for "
            "lengths, deg for angles), or 'sense' for a Tangent or Perpendicular. Exactly one "
            "applies.",
        ),
        _sketch_method(
            "sketch_toggle_construction",
            sketches.sketch_toggle_construction,
            _sketch_schema(
                {
                    "sketch": {"type": "string"},
                    "geo_ids": {
                        "type": "array",
                        "items": {"type": "integer", "minimum": 0},
                        "minItems": 1,
                    },
                },
                ["sketch", "geo_ids"],
            ),
            "Toggle construction mode on the named 0-based sketch geometry.",
        ),
        _sketch_method(
            "sketch_add_external_geometry",
            sketches.sketch_add_external_geometry,
            _sketch_schema(
                {"sketch": {"type": "string"}, "edge": _SUBELEMENT_SELECTOR_SCHEMA},
                ["sketch", "edge"],
            ),
            "Project a model edge into a sketch as external geometry, addressed by a selector.",
        ),
    ]


def _feature_schema(properties, required, conditional=None):
    """A feature tool input schema: doc handle, the tool's own fields, and the confirm gate.

    ``confirm`` is not in ``required``: it is mandatory for a client, but a host running the
    operator auto-approve posture accepts a call without one, and the specs are built before the
    capability record is read. The gate's requirement is stated in ``_CONFIRM_SCHEMA`` instead.

    ``conditional`` maps a value of a discriminating field to the fields that value makes
    mandatory, for a tool whose requirements depend on which variant is being built. It is
    expressed as ``allOf``/``if``/``then`` because a flat ``required`` list cannot say "this
    field is needed only for that kind", and listing such a field unconditionally would refuse
    every call of the other kind.
    """
    schema = {
        "type": "object",
        "properties": {
            "doc": _DOC_SCHEMA,
            **properties,
            "recompute": _RECOMPUTE_SCHEMA,
            "confirm": _CONFIRM_SCHEMA,
        },
        "required": ["doc", *required],
        "additionalProperties": False,
    }
    if conditional:
        field, branches = conditional
        schema["allOf"] = [
            {
                "if": {"properties": {field: {"const": value}}, "required": [field]},
                "then": {"required": list(needed)},
            }
            for value, needed in branches.items()
        ]
    return schema


def _feature_method(name, fn, schema, description):
    """A ``ToolSpec`` for a feature mutation use case.

    ``reversed`` is a wire field whose name shadows a builtin, so the handler forwards the raw
    keyword dict rather than binding it positionally.
    """

    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda **p: fn(doc_registry, **p)

    return ToolSpec(
        name=name,
        make_handler=make,
        input_schema=schema,
        description=description,
        timeout_s=120.0,
        mutating=True,
    )


_EDGE_SELECTOR_LIST_SCHEMA = {
    "type": "array",
    "items": _SUBELEMENT_SELECTOR_SCHEMA,
    "minItems": 1,
    "description": "edges on the base feature; an edge FreeCAD would silently drop is rejected",
}
_FEATURE_NAME_SCHEMA = {
    "type": "string",
    "description": "intent-bearing feature name; becomes the Label and the object Name",
}
_EXTRUDE_PROPERTIES = {
    "body": {"type": "string", "description": "target PartDesign Body Name"},
    "profile": {"type": "string", "description": "sketch Name"},
    "name": _FEATURE_NAME_SCHEMA,
    "length": _LENGTH_QUANTITY_SCHEMA,
    "second_length": dict(
        _LENGTH_QUANTITY_SCHEMA,
        description="second side, opposite the first ('Two sides'); not with midplane",
    ),
    "up_to": {
        "type": "string",
        "description": "extrude Type; validated against the live enum. 'TwoLengths' is retired "
        "in FreeCAD 1.1: use second_length",
    },
    "up_to_face": _SUBELEMENT_SELECTOR_SCHEMA,
    "reversed": {"type": "boolean", "default": False},
    "midplane": {"type": "boolean", "default": False},
    "taper_angle": _ANGLE_QUANTITY_SCHEMA,
}


def _feature_specs():
    """The ``feature_*`` mutation specs, in catalog order."""
    return [
        _feature_method(
            "feature_pad",
            features.feature_pad,
            _feature_schema(_EXTRUDE_PROPERTIES, ["body", "profile", "name"]),
            "Pad a sketch profile into a Body. up_to defaults to 'Length', which requires a "
            "positive length; midplane straddles the profile plane instead of moving the solid.",
        ),
        _feature_method(
            "feature_pocket",
            features.feature_pocket,
            _feature_schema(_EXTRUDE_PROPERTIES, ["body", "profile", "name"]),
            "Cut a pocket from a sketch profile. up_to='ThroughAll' cuts the whole body; the "
            "value is checked against this build's live Pocket Type enumeration.",
        ),
        _feature_method(
            "feature_revolve",
            features.feature_revolve,
            _feature_schema(
                {
                    "body": {"type": "string"},
                    "profile": {"type": "string"},
                    "name": _FEATURE_NAME_SCHEMA,
                    "axis": {
                        **_SUBELEMENT_SELECTOR_SCHEMA,
                        "description": "the profile sketch's V_Axis/H_Axis/N_Axis, or an edge",
                    },
                    "angle": _ANGLE_QUANTITY_SCHEMA,
                    "second_angle": _ANGLE_QUANTITY_SCHEMA,
                    "up_to": {"type": "string"},
                    "reversed": {"type": "boolean", "default": False},
                    "midplane": {"type": "boolean", "default": False},
                },
                ["body", "profile", "name", "axis"],
            ),
            "Revolve a sketch profile about an axis. The axis sets ReferenceAxis, from which "
            "FreeCAD computes the read-only Base/Axis. Angles are in degrees.",
        ),
        _feature_method(
            "feature_loft",
            features.feature_loft,
            _feature_schema(
                {
                    "body": {"type": "string", "description": "target PartDesign Body Name"},
                    "profile": {"type": "string", "description": "first section: sketch Name"},
                    "sections": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 1,
                        "description": "further section sketch Names, in loft order; each has "
                        "the same number of wires as the profile",
                    },
                    "name": _FEATURE_NAME_SCHEMA,
                    "ruled": {"type": "boolean", "default": False},
                    "closed": {
                        "type": "boolean",
                        "default": False,
                        "description": "join the last section back to the profile; needs 2 or "
                        "more sections",
                    },
                    "subtractive": {"type": "boolean", "default": False},
                },
                ["body", "profile", "sections", "name"],
            ),
            "Loft through the profile sketch and the section sketches (additive, or "
            "subtractive with subtractive=true). Every sketch must be fully constrained. A "
            "request above the measured cost limit is refused with detail.code "
            "loft.too_complex.",
        ),
        _feature_method(
            "feature_sweep",
            features.feature_sweep,
            _feature_schema(
                {
                    "body": {"type": "string", "description": "target PartDesign Body Name"},
                    "profile": {"type": "string", "description": "sketch Name"},
                    "spine": {
                        "oneOf": [
                            {"type": "string", "description": "spine sketch Name"},
                            {
                                **_SUBELEMENT_SELECTOR_SCHEMA,
                                "description": "one Edge (mapped_name), or a whole edge or "
                                "wire object (mapped_name omitted)",
                            },
                        ],
                    },
                    "name": _FEATURE_NAME_SCHEMA,
                    "mode": {"enum": ["standard", "frenet"], "default": "standard"},
                    "subtractive": {"type": "boolean", "default": False},
                },
                ["body", "profile", "spine", "name"],
            ),
            "Sweep the profile sketch along a spine (additive, or subtractive with "
            "subtractive=true). Every sketch must be fully constrained. mode 'frenet' follows "
            "the spine's Frenet frame. Refusals with "
            "detail.code: sweep.too_complex, sweep.degenerate_spine (a spine that doubles back "
            "inside one edge).",
        ),
        _feature_method(
            "feature_hole",
            features.feature_hole,
            _feature_schema(
                {
                    "body": {"type": "string"},
                    "profile": {"type": "string"},
                    "name": _FEATURE_NAME_SCHEMA,
                    "diameter": _LENGTH_QUANTITY_SCHEMA,
                    "depth": _LENGTH_QUANTITY_SCHEMA,
                    "depth_type": {"type": "string", "description": "Dimension or ThroughAll"},
                    "thread_type": {"type": "string"},
                    "cut_type": {"type": "string"},
                    "cut_diameter": _LENGTH_QUANTITY_SCHEMA,
                    "cut_depth": _LENGTH_QUANTITY_SCHEMA,
                    "reversed": {"type": "boolean", "default": False},
                },
                ["body", "profile", "name"],
            ),
            "Drill a PartDesign Hole from a sketch profile. thread_type is applied first because "
            "FreeCAD re-populates the legal cut_type set from it.",
        ),
        _feature_method(
            "feature_fillet",
            features.feature_fillet,
            _feature_schema(
                {
                    "body": {"type": "string"},
                    "base": {
                        "type": "string",
                        "description": "feature carrying the edges; must be the Body's Tip",
                    },
                    "name": _FEATURE_NAME_SCHEMA,
                    "edges": _EDGE_SELECTOR_LIST_SCHEMA,
                    "radius": _LENGTH_QUANTITY_SCHEMA,
                },
                ["body", "base", "name", "edges"],
            ),
            "Fillet named edges of the Body's Tip; any other base is rejected, because the "
            "fillet would drop every feature after it. Omitting 'radius' takes FreeCAD's own "
            "1 mm. An edge without exactly two adjacent faces, or whose faces meet tangentially, "
            "is rejected — FreeCAD would drop it and commit a smaller fillet.",
        ),
        _feature_method(
            "feature_chamfer",
            features.feature_chamfer,
            _feature_schema(
                {
                    "body": {"type": "string"},
                    "base": {"type": "string", "description": "must be the Body's Tip"},
                    "name": _FEATURE_NAME_SCHEMA,
                    "edges": _EDGE_SELECTOR_LIST_SCHEMA,
                    "size": _LENGTH_QUANTITY_SCHEMA,
                    "second_size": _LENGTH_QUANTITY_SCHEMA,
                    "angle": _ANGLE_QUANTITY_SCHEMA,
                    "chamfer_type": {"type": "string"},
                },
                ["body", "base", "name", "edges"],
            ),
            "Chamfer named edges. Omitting 'size' takes FreeCAD's own 1 mm. chamfer_type is "
            "checked against the live enumeration; the same Tip rule and silent-drop edge check "
            "as feature_fillet apply.",
        ),
        _feature_method(
            "feature_pattern",
            features.feature_pattern,
            _feature_schema(
                {
                    "body": {"type": "string"},
                    "name": _FEATURE_NAME_SCHEMA,
                    "kind": {"enum": ["linear", "polar"]},
                    "originals": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "feature Names; defaults to the Body Tip",
                    },
                    "direction": _SUBELEMENT_SELECTOR_SCHEMA,
                    "axis": _SUBELEMENT_SELECTOR_SCHEMA,
                    "length": _LENGTH_QUANTITY_SCHEMA,
                    "angle": _ANGLE_QUANTITY_SCHEMA,
                    "offset": _QUANTITY_SCHEMA,
                    "occurrences": {"type": "integer", "minimum": 2},
                    "mode": {"type": "string"},
                    "reversed": {"type": "boolean", "default": False},
                },
                ["body", "name", "kind"],
                ("kind", {"linear": ["direction"], "polar": ["axis"]}),
            ),
            "Linear or polar pattern. occurrences counts the original; omitted, it takes FreeCAD's "
            "own — 2 for linear, 3 for polar. A polar pattern over a full turn steps by "
            "angle/occurrences, not angle/(occurrences-1).",
        ),
        _feature_method(
            "feature_mirror",
            features.feature_mirror,
            _feature_schema(
                {
                    "body": {"type": "string"},
                    "name": _FEATURE_NAME_SCHEMA,
                    "mirror_plane": _SUBELEMENT_SELECTOR_SCHEMA,
                    "originals": {"type": "array", "items": {"type": "string"}},
                },
                ["body", "name", "mirror_plane"],
            ),
            "Mirror features across a datum plane, base plane or planar face; originals default "
            "to the Body Tip.",
        ),
        _feature_method(
            "feature_datum",
            features.feature_datum,
            _feature_schema(
                {
                    "body": {"type": "string"},
                    "name": _FEATURE_NAME_SCHEMA,
                    "kind": {"enum": ["plane", "axis", "point", "cs"]},
                    "attachment": _SUBELEMENT_SELECTOR_SCHEMA,
                    "map_mode": {"type": "string", "default": "FlatFace"},
                    "offset": _LENGTH_QUANTITY_SCHEMA,
                },
                ["body", "name", "kind", "attachment"],
            ),
            "Create a datum plane/axis/point/coordinate system attached via AttachmentSupport "
            "and MapMode, offset along its local Z.",
        ),
        _feature_method(
            "feature_body_create",
            features.feature_body_create,
            _feature_schema(
                {
                    "name": _FEATURE_NAME_SCHEMA,
                    "base_feature": {
                        "type": "string",
                        "description": "existing solid Name for the Body to adopt",
                    },
                },
                ["name"],
            ),
            "Create a PartDesign Body, the container every feature_* tool builds into. Empty by "
            "default; pass 'base_feature' to adopt an existing solid so later features modify it.",
        ),
        _feature_method(
            "feature_set_parameters",
            features.feature_set_parameters,
            _feature_schema(
                {
                    "feature": {"type": "string"},
                    "parameters": {
                        "type": "object",
                        "description": "property name -> Quantity or number for a quantity "
                        "property, number for a unitless float, integer for an integer property, "
                        "boolean for a boolean one, member string for an enumeration, string for "
                        "a string property such as Label, {base: {x, y, z}, rotation: {axis: "
                        "[x, y, z], angle}} for a Placement or AttachmentOffset (x, y, z and angle "
                        "are {value, unit} Quantities in mm and deg, not bare numbers, x, y and z "
                        "within +-1e9 mm; omitted keys keep their value); an integer within "
                        "+-2147483647; validated against the live feature",
                    },
                },
                ["feature", "parameters"],
            ),
            "Edit an object's properties and re-verify the solid in the same transaction. "
            "Unknown, read-only, wrong-type or wrong-unit values are rejected before it opens; the "
            "Placement of an attached object is read-only, write its AttachmentOffset. A Label "
            "FreeCAD makes unique is reported as label {requested, stored}. A written value the "
            "recompute reverts (an expression drives it, or it is clamped) fails as "
            "RECOMPUTE_ERROR parameters.value_overwritten and rolls back. A call that changes "
            "only placements or strings already held opens no transaction (undo_steps 0). An OK "
            "result reports each written placement as placements {property: {requested, "
            "stored}}. A call "
            "whose parameters hold only Visibility (true/false) is display state and needs no "
            "confirm in any posture.",
        ),
        _feature_method(
            "feature_part_primitive",
            features.feature_part_primitive,
            _feature_schema(
                {
                    "kind": {"enum": ["box", "cylinder", "cone", "sphere", "torus"]},
                    "name": _FEATURE_NAME_SCHEMA,
                    "length": dict(_LENGTH_QUANTITY_SCHEMA, description="box only"),
                    "width": dict(_LENGTH_QUANTITY_SCHEMA, description="box only"),
                    "height": dict(_LENGTH_QUANTITY_SCHEMA, description="box, cylinder, cone"),
                    "radius": dict(_LENGTH_QUANTITY_SCHEMA, description="cylinder, sphere"),
                    "radius1": dict(
                        _LENGTH_QUANTITY_SCHEMA,
                        description="cone: base radius (0 for a point); torus: ring radius",
                    ),
                    "radius2": dict(
                        _LENGTH_QUANTITY_SCHEMA,
                        description="cone: top radius (0 for a point); torus: tube radius, "
                        "below radius1",
                    ),
                    "placement": _PLACEMENT_SCHEMA,
                },
                ["kind", "name"],
                (
                    "kind",
                    {
                        "box": ["length", "width", "height"],
                        "cylinder": ["radius", "height"],
                        "cone": ["radius1", "radius2", "height"],
                        "sphere": ["radius"],
                        "torus": ["radius1", "radius2"],
                    },
                ),
            ),
            "Create one Part solid (box, cylinder, cone, sphere or torus) at document level, "
            "outside any Body. Each kind takes only its own fields. Refused with detail.code "
            "part_primitive.fields or part_primitive.dimension (a size at or below 0; a cone with "
            "both radii 0; a torus with radius2 not below radius1; a sphere or torus radius above "
            "3.4e38). A name that is another object's Label is refused.",
        ),
        _feature_method(
            "feature_part_boolean",
            features.feature_part_boolean,
            _feature_schema(
                {
                    "operation": {"enum": ["cut", "fuse", "common"]},
                    "base": {"type": "string", "description": "top-level object Name"},
                    "tools": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 1,
                        "maxItems": 20,
                        "description": "top-level object Names; cut with several tools cuts "
                        "their fuse (an extra object <name>_tools); common is the intersection "
                        "of the base and every tool",
                    },
                    "name": _FEATURE_NAME_SCHEMA,
                    "refine": {"type": "boolean", "default": True},
                },
                ["operation", "base", "tools", "name"],
            ),
            "Cut, fuse or common of top-level solids (Part::Cut, Fuse, Common, or the Multi "
            "types), not PartDesign features. The inputs and any intermediate fuse are hidden. "
            "Refused before any write with detail.code part_boolean.invalid_input (an input named "
            "twice, tools not 1 to 20 Names), part_boolean.not_top_level (a Body "
            "feature or an App::Part member), part_boolean.untrusted_shape (reversed, invalid, "
            "non-solid input, or an input or an object it is built from that is Touched, Invalid "
            "or in Error and needs a recompute: FreeCAD gives wrong numbers) or "
            "part_boolean.too_complex (above "
            "3,000 faces or 1,000 solid pairs: across the inputs plus pairs of solids whose "
            "bounding boxes overlap inside one input). An empty or invalid result fails as "
            "RECOMPUTE_ERROR part_boolean.empty_result or part_boolean.invalid_result and "
            "rolls back.",
        ),
        _feature_method(
            "feature_parameters_define",
            features.feature_parameters_define,
            _feature_schema(
                {
                    "varset": {
                        "type": "string",
                        "description": "VarSet object Name; created when missing",
                    },
                    "parameters": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 100,
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {
                                    "type": "string",
                                    "pattern": "^[A-Za-z_][A-Za-z0-9_]*$",
                                    "description": "not a unit symbol (W, T, mm, deg, in, e, ...)",
                                },
                                "type": {"enum": sorted(PARAMETER_PROPERTY_TYPES)},
                                "value": {
                                    "description": "length: {value, unit: 'mm'}; angle: "
                                    "{value, unit: 'deg'}; float: number; integer: integer "
                                    "within +-2147483647; bool; string",
                                },
                                "group": {"type": "string", "default": "Parameters"},
                                "description": {"type": "string"},
                            },
                            "required": ["name", "type", "value"],
                            "additionalProperties": False,
                        },
                    },
                },
                ["varset", "parameters"],
            ),
            "Create the VarSet when missing, then add or update typed parameters on it in one "
            "transaction. Result {varset, added, updated, unchanged, undo_steps}: a parameter "
            "that already holds the value is listed in unchanged and not written; undo_steps is "
            "1 when the call recorded an undo step and 0 when it changed nothing, in which case "
            "no transaction opened and document_undo would revert an earlier step. group and "
            "description apply when a parameter is created only. A name (or a new VarSet name) "
            "that FreeCAD's expression "
            "parser reads as a unit or constant (W, T, A, V, N, C, K, mm, deg, in, e, pi, ...) "
            "is refused with INVALID_INPUT code parameters.unit_symbol_name, because every "
            "expression that reads it would fail to parse. Other refusals: "
            "parameters.reserved_name, parameters.duplicate_name, parameters.not_a_varset, "
            "parameters.type_conflict, parameters.metadata_immutable (group or description of "
            "an existing parameter), parameters.invalid_string (a control character FreeCAD "
            "would cut or change), parameters.bound_by_expression (update of a property "
            "an expression drives). A length must not be negative and an angle must be "
            "within +-360 deg: FreeCAD would clamp them silently.",
        ),
        _feature_method(
            "feature_set_expression",
            features.feature_set_expression,
            _feature_schema(
                {
                    "expressions": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 100,
                        "items": {
                            "type": "object",
                            "properties": {
                                "object": {"type": "string", "description": "object Name"},
                                "path": {
                                    "type": "string",
                                    "description": "numeric property path, e.g. Length, "
                                    ".Constraints.width, .AttachmentOffset.Base.z, "
                                    ".Placement.Base.y",
                                },
                                "expression": {
                                    "type": ["string", "null"],
                                    "description": "expression text, e.g. Params.width * 2; "
                                    "null clears the binding",
                                },
                            },
                            "required": ["object", "path", "expression"],
                            "additionalProperties": False,
                        },
                    },
                },
                ["expressions"],
            ),
            "Bind or clear expressions on numeric property paths in one transaction, for example "
            "a VarSet parameter on .Constraints.<name> of a sketch, a feature Length, or "
            ".AttachmentOffset.Base.z. Result {bound, cleared, unchanged, undo_steps}: each row "
            "is {object, path, value}, the value read after the recompute; an entry that already "
            "holds the stored text is unchanged, and a call that changes nothing opens no "
            "transaction (undo_steps 0), so document_undo would revert an earlier step; on a "
            "document with touched objects such a call can still record a step and reports "
            "undo_steps 1. A "
            "dependency cycle (RECOMPUTE_ERROR, expression.cycle) or a binding that fails the "
            "recompute aborts the whole call with a proven rollback. Refused with INVALID_INPUT "
            "before it opens, with detail.code: "
            "expression.invalid_path (not a property path, or it resolves to nothing), "
            "expression.unsupported_property (not a number, quantity or bool: bind a leaf such "
            "as .Placement.Base.x, not the whole Placement; also a spreadsheet cell, a shape and "
            "the AttachmentOffset of an object that is not attached), expression.invalid_text "
            "(empty, a control character, over 400 characters), expression.range_unsupported "
            "(a cell range such as A1:B2), expression.invalid_expression (parse "
            "error or unknown reference), expression.not_finite (for example 1mm/0), "
            "expression.value_out_of_range (a negative length, an angle past 360, a value FreeCAD "
            "would clamp or overflow; also raised with RECOMPUTE_ERROR and a rollback, like "
            "expression.not_finite, when the recompute leaves a binding reading wrongly), "
            "expression.unit_mismatch (5 deg on a length, or a unit on a plain number), "
            "expression.not_integer (a fraction on an integer property) and "
            "expression.duplicate_path.",
        ),
    ]


def _doc_method(attr, timeout, schema, description, *, mutating):
    """A ``ToolSpec`` whose handler forwards straight to a ``DocumentRegistry`` method."""

    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return getattr(doc_registry, attr)

    return ToolSpec(
        name=attr,
        make_handler=make,
        input_schema=schema,
        description=description,
        timeout_s=timeout,
        mutating=mutating,
    )


def _query_method(name, fn, timeout, schema, description, *, structured_output=True):
    """A ``ToolSpec`` for a read-only query use case taking the doc registry."""

    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda **p: fn(doc_registry, **p)

    return ToolSpec(
        name=name,
        make_handler=make,
        input_schema=schema,
        description=description,
        timeout_s=timeout,
        mutating=False,
        structured_output=structured_output,
    )


def _export_method(name, fn, timeout, schema, description, *, mutating):
    """A ``ToolSpec`` for an export use case taking both registries."""

    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda **p: fn(doc_registry, export_registry, **p)

    return ToolSpec(
        name=name,
        make_handler=make,
        input_schema=schema,
        description=description,
        timeout_s=timeout,
        mutating=mutating,
    )


def _mesh_verify_spec(name, fmt, description):
    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return _mesh_verify_handler(doc_registry, export_registry, None, fmt)

    return ToolSpec(
        name=name,
        make_handler=make,
        input_schema=_VERIFY_EXPORT_INPUT_SCHEMA,
        description=description,
        timeout_s=120.0,
        mutating=False,
    )


def _capabilities_spec():
    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda: queries.query_capabilities(
            exec_enabled=exec_registered(caps), render=render_capability_flag()
        )

    return ToolSpec(
        name="query_capabilities",
        make_handler=make,
        input_schema={"type": "object", "properties": {}, "additionalProperties": False},
        description="Runtime capability probes: version, element_map, serializer, "
        "varset backend, render, exec state.",
        timeout_s=30.0,
        mutating=False,
    )


def _screenshot_spec():
    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda **p: screenshot.query_screenshot(doc_registry, render_port, **p)

    return ToolSpec(
        name="query_screenshot",
        make_handler=make,
        input_schema=_SCREENSHOT_INPUT_SCHEMA,
        description="Read-only view-controlled render: constructed scene (include/exclude/"
        "styles/focus/highlight/camera) to a PNG resource_link; never mutates the document.",
        timeout_s=60.0,
        mutating=False,
    )


def _view_fit_spec():
    """The ``view_fit_viewport`` spec: the confirm-exempt mutating shape (AD-31, AD-33).

    ``mutating=True`` with **no ``confirm`` property** — the same wire shape ``document_save``/
    ``document_recompute``/``document_undo`` ship, and the reason this spec is written out rather
    than built through ``_feature_schema``, which adds ``confirm``. The confirm gate is the
    explicit ``confirm.gate_mutation`` call inside the geometry mutation use cases, so a camera
    move that routed through them to obtain an audit record would wrongly demand a ``preview_id``
    for an operation that has no geometry to preview. Declaring it non-mutating instead would
    silently drop the move from the audit log, which is the opposite of the intent — and would
    also lift the quarantine refusal both hosts gate on ``mutating``.

    It is absent from ``READ_ONLY_PROFILE`` by adding nothing: that set is an opt-in allow-list.
    """

    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda **p: view_fit.view_fit_viewport(doc_registry, viewport_port, **p)

    return ToolSpec(
        name="view_fit_viewport",
        make_handler=make,
        input_schema={
            "type": "object",
            "properties": {"doc": _DOC_SCHEMA},
            "required": ["doc"],
            "additionalProperties": False,
        },
        description="Fit the named document's model into its own live viewport. Moves the "
        "human's camera, so call it only after changing geometry they must see — a "
        "deliberately zoomed view is theirs to keep. Needs no confirm; the prior camera is "
        "audit-logged. Refused when the live viewport is showing a different document.",
        timeout_s=30.0,
        mutating=True,
    )


_FREEZE_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "doc": _DOC_SCHEMA,
        "objects": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1,
            "description": "immutable object Names",
        },
    },
    "required": ["doc", "objects"],
    "additionalProperties": False,
}


def gui_session_specs(gui_session: GuiSessionPort | None = None) -> list[ToolSpec]:
    """The GUI-host-only specs: ``feature_freeze`` and ``feature_unfreeze`` (AD-38).

    Not in ``tool_specs()``: the headless hosts never list them, and they are never a batch step
    or a preview operation. ``mutating=True`` with no ``confirm``: ``Std_ToggleFreeze`` is its own
    audited step outside the AD-5 bracket. The GUI proxy builds them with no ``gui_session``, since
    it only forwards; the listener's handlers need the one the addon built.
    """

    def factory(use_case):
        def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
            return lambda **p: use_case(doc_registry, gui_session, **p)

        return make

    return [
        ToolSpec(
            name="feature_freeze",
            make_handler=factory(freeze.feature_freeze),
            input_schema=_FREEZE_INPUT_SCHEMA,
            description="Freeze objects so FreeCAD skips them on every recompute (FreeCAD's "
            "Std_ToggleFreeze), e.g. a slow fuse whose inputs you are still changing. A frozen "
            "shape is not rebuilt and can be out of date: verify_* and export_* warn stale.frozen. "
            "document_undo does not revert a freeze; only feature_unfreeze does. Idempotent: an "
            "object already frozen is not toggled; an object in error is reported, not toggled. "
            "The human's selection is restored. Refused, nothing started, while a FreeCAD task "
            "dialog is open (the human is editing). GUI only.",
            timeout_s=120.0,
            mutating=True,
        ),
        ToolSpec(
            name="feature_unfreeze",
            make_handler=factory(freeze.feature_unfreeze),
            input_schema=_FREEZE_INPUT_SCHEMA,
            description="Unfreeze objects frozen with feature_freeze (or in the file). Each object "
            "unfrozen joins the unverified set (listed in `unverified`): the next call that "
            "recomputes rebuilds and verifies it once; document_recompute forces that now. "
            "Idempotent: an object already unfrozen is not toggled; an object in error is "
            "reported, not toggled. The human's selection is restored. Refused, nothing started, "
            "while a FreeCAD task dialog is open (the human is editing). GUI only.",
            timeout_s=120.0,
            mutating=True,
        ),
    ]


# The read-only assistant profile (G1.6): an explicit allow-list of tool names the Phase-1
# assistant may register. It is NOT a `mutating=False` negation — `document_open`/`close`
# carry `mutating=True` (they open/close documents) yet perform no geometry mutation and the
# assistant needs `document_open` to load the fixture it answers about. The allow-list names the
# seven read-only queries, the three read-only verifiers, and the three non-geometry
# document-lifecycle tools; every geometry-mutation tool (`sketch_*`/`feature_*`/`preview_*`/
# `document_create`/`document_save`/`script_exec`) is absent by construction.
# Four read-only (`mutating=False`) tools are also deliberately excluded: `verify_export_step`/
# `_stl`/`_3mf` require an `export_id` from a prior export (a mutation the read-only assistant
# cannot perform, so they are inert here), and `query_screenshot` is a render the text-QA
# assistant does not need under the G1.3 latency budget.
_PREVIEW_INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "doc": _DOC_SCHEMA,
        "operation": {
            "type": "object",
            "properties": {
                "tool": {
                    "type": "string",
                    "description": "a registered sketch_, feature_, document_object_delete or "
                    "document_batch mutation tool",
                },
                "args": {
                    "type": "object",
                    "description": "that tool's input, minus doc/confirm",
                },
            },
            "required": ["tool", "args"],
            "additionalProperties": False,
        },
        "render": {"enum": ["auto", "off"], "default": "auto"},
        "view": _SCREENSHOT_INPUT_SCHEMA["properties"]["view"],
    },
    "required": ["doc", "operation"],
    "additionalProperties": False,
}


def preview_op_table() -> dict:
    """The ``{tool name: use-case function}`` table ``preview_dry_run`` may run.

    Derived from the catalog's own ``sketch_*``, ``feature_*`` and object-edit spec lists
    intersected with the matching module-level use-case functions, so a tool registered without
    becoming previewable (or the reverse) is a mismatch the tests catch rather than a
    hand-maintained name list that drifts. ``script_exec`` is excluded structurally: it is in
    none of the spec lists and carries neither name prefix.

    The entries are the bare use-case functions, not the wired handlers: the handlers close over
    the live registry, while the preview must supply its own document handle at call time.
    """
    table = step_op_table()
    table[batch.TOOL] = _preview_batch(table, _step_schemas())
    return table


def _preview_batch(op_table: dict, step_schemas: dict) -> Callable:
    """``document_batch`` with the step tables bound, taking only the batch's own arguments.

    A preview passes the operation's ``args`` as keywords, so the tables cannot be keyword
    defaults an argument of the same name could override.
    """

    def run(registry, doc=None, steps=None, recompute=True, confirm=None, audit_sink=None):
        return batch.document_batch(
            registry, op_table, step_schemas, doc, steps, recompute, confirm, audit_sink
        )

    return run


def step_op_table() -> dict:
    """The ``{tool name: use-case function}`` table of the typed tools a batch runs as steps."""
    table = {}
    for spec in _step_specs():
        module = sketches if spec.name.startswith("sketch_") else features
        fn = getattr(module, spec.name, None)
        if fn is not None:
            table[spec.name] = fn
    return table


def _step_specs() -> list[ToolSpec]:
    return [*_sketch_specs(), *_feature_specs(), *_object_edit_specs()]


def _step_schemas() -> dict[str, dict]:
    return {spec.name: spec.input_schema for spec in _step_specs()}


def _object_edit_specs():
    """The ``document_object_delete`` spec: a geometry mutation named for the document it edits.

    Built with ``_feature_method`` and ``_feature_schema`` because it takes the same confirm gate
    and runs the same bracket as a feature; its name keeps it out of the ``feature_`` family, so
    ``preview_op_table`` reads this list as well.
    """
    return [
        _feature_method(
            "document_object_delete",
            features.document_object_delete,
            _feature_schema(
                {
                    "objects": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string"},
                        "description": "object Names to delete; a Body also takes its Group "
                        "members, its Origin and the Origin features",
                    },
                    "with_dependents": {
                        "type": "boolean",
                        "default": False,
                        "description": "also delete the objects that depend on the delete set",
                    },
                },
                ["objects"],
            ),
            "Delete objects in one transaction; one document_undo restores them. An object "
            "outside the delete set whose dependencies hold a deleted object is a dependent "
            "(a pad of a deleted sketch, an object bound by an expression to a deleted VarSet): "
            "with with_dependents false the call is refused with INVALID_INPUT code "
            "delete.has_dependents naming them and nothing is deleted; with true they are deleted "
            "too and listed in dependents. A Body takes its Group, Origin and Origin features, a "
            "link array its elements; deleting a visible feature shows the previous one. An "
            "Origin or Origin feature named without its Body is refused (delete.origin_object). "
            "Result {deleted, dependents}. Previewable with preview_dry_run.",
        ),
    ]


def _batch_budget_s(params: dict) -> float:
    """The run budget of a batch: the sum of its steps' budgets (AD-36).

    A step this cannot price (unknown tool, malformed entry) adds the default typed-tool budget
    and is not refused here: the use case refuses it with ``batch.invalid_step``, which a refusal
    raised by a budget function could not carry.
    """
    specs = {spec.name: spec for spec in _step_specs()}
    steps = params.get("steps")
    total = 0.0
    for step in steps if isinstance(steps, list) else []:
        tool = step.get("tool") if isinstance(step, dict) else None
        step_params = step.get("params") if isinstance(step, dict) else None
        spec = specs.get(tool) if isinstance(tool, str) else None
        total += (
            spec.run_budget_s(step_params if isinstance(step_params, dict) else {})
            if spec
            else _DEFAULT_STEP_BUDGET_S
        )
    return total or _DEFAULT_STEP_BUDGET_S


def _batch_spec() -> ToolSpec:
    """The ``document_batch`` spec, closing over the step table built here."""
    op_table = step_op_table()
    step_schemas = _step_schemas()

    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda **p: batch.document_batch(doc_registry, op_table, step_schemas, **p)

    return ToolSpec(
        name=batch.TOOL,
        make_handler=make,
        input_schema={
            "type": "object",
            "properties": {
                "doc": _DOC_SCHEMA,
                "steps": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": batch.MAX_STEPS,
                    "description": "ordered steps, applied as one mutation; at most "
                    f"{batch.MAX_STEPS} (a longer chain is two batches)",
                    "items": {
                        "type": "object",
                        "properties": {
                            "tool": {
                                "type": "string",
                                "description": "a typed mutating tool: sketch_*, feature_* or "
                                "document_object_delete",
                            },
                            "params": {
                                "type": "object",
                                "description": "exactly that tool's input without doc, confirm "
                                "and recompute",
                            },
                        },
                        "required": ["tool", "params"],
                        "additionalProperties": False,
                    },
                },
                "recompute": {
                    "type": "boolean",
                    "default": True,
                    "description": "batch-level; false skips the recompute and post-verify "
                    "after each step and the touched objects join the unverified set (AD-5)",
                },
                "confirm": _CONFIRM_SCHEMA,
            },
            "required": ["doc", "steps"],
            "additionalProperties": False,
        },
        description="Run several typed mutation steps in order as ONE mutation: one gate, one "
        "snapshot, one undo step. Use it to chain edits (parameters, sketch "
        "geometry, features) in one call instead of one call per edit. Each step is "
        "{tool, params} with that tool's own input; steps skip their own recompute, and the "
        "batch recomputes after every step and runs that step's full post-verify, as a chain of "
        "single calls would, so give a sketch its constraints in the step that adds its geometry "
        "(an under-constrained sketch fails its step; recompute false defers the check). The first "
        "step that fails is failed_step; it rolls back the whole "
        "batch. A sweep, loft or boolean result is checked again after the last step; a failure "
        "there names the step that built it and detail.data.suspect_steps [that step, last]. "
        "With recompute false no step is checked: the batch closes the earlier steps "
        "before a step that reads geometry, and a failure there names the last of them and "
        "detail.data.suspect_steps [first, last], the steps since the previous close. "
        f"At most {batch.MAX_STEPS} steps. Refused before it starts "
        "(INVALID_INPUT, started false): batch.invalid_step (unknown or non-step tool, params "
        "carrying doc/confirm/recompute, an unknown or missing top-level key) and "
        "batch.name_collision (a name a step creates repeats in the batch or is already an "
        "object). Result {doc, steps: [{tool, result, post_verify}], failed_step, states, "
        "undo_steps, mutation}; states holds the final state of each object the steps built and "
        "a step's recompute-dependent values (a bound expression value) are read after the final "
        "recompute (not_measured with recompute false); undo_steps is 1 for the whole batch. "
        "A step's feature_state/sketch_state is the object's FINAL state after the batch, not its "
        "state after that step. "
        "The run budget is the sum of the steps' budgets. Previewable with preview_dry_run.",
        timeout_s=120.0,
        mutating=True,
        budget=_batch_budget_s,
    )


def _preview_budget_s(params: dict) -> float:
    """The run budget of a preview: the copy and render cost plus the previewed batch's budget.

    A typed tool's preview keeps the catalog-fixed ``_PREVIEW_BUDGET_S``, which is that cost plus
    one typed tool's 120 s. A batch preview runs every step on the copy, so it adds the batch's
    summed budget instead.
    """
    operation = params.get("operation")
    if isinstance(operation, dict) and operation.get("tool") == batch.TOOL:
        args = operation.get("args")
        steps = args.get("steps") if isinstance(args, dict) else None
        return _PREVIEW_OVERHEAD_S + _batch_budget_s({"steps": steps})
    return _PREVIEW_BUDGET_S


def _preview_spec():
    """The ``preview_dry_run`` spec, closing over the op table built here.

    The table is built inside this factory rather than being threaded through
    ``HandlerFactory``: widening that signature would touch every other spec factory for one
    consumer.
    """
    op_table = preview_op_table()

    def make(doc_registry, export_registry, caps, render_port, viewport_port):  # noqa: ARG001
        return lambda **p: preview.preview_dry_run(doc_registry, op_table, render_port, **p)

    return ToolSpec(
        name="preview_dry_run",
        make_handler=make,
        input_schema=_PREVIEW_INPUT_SCHEMA,
        description="Run a proposed sketch_, feature_, document_object_delete or document_batch "
        "mutation on a "
        "throwaway copy of the document and return a structured geometry diff plus a "
        "preview_id. The live document and its unverified set are never changed. When the "
        "document holds unverified edits (recompute false), the throwaway copy settles them "
        "first, as an apply would on the live document.",
        timeout_s=_PREVIEW_BUDGET_S,
        mutating=False,
        audit_event="preview",
        budget=_preview_budget_s,
    )


READ_ONLY_PROFILE = frozenset(
    {
        "query_capabilities",
        "query_tree_summary",
        "query_object",
        "query_mass_properties",
        "query_interference",
        "query_section",
        "query_parameters",
        "query_dependencies",
        "query_sketch_info",
        "query_placement",
        "verify_shape",
        "verify_sketch",
        "verify_recompute",
        "document_open",
        "document_close",
        "document_list",
    }
)


_VECTOR3_SCHEMA = {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}
_DIRECTION_SCHEMA = {**_VECTOR3_SCHEMA, "not": {"const": [0, 0, 0]}}
_POSITIVE_NUMBER_SCHEMA = {"type": "number", "exclusiveMinimum": 0}
_HOLE_QUERY_SCHEMA = {
    "type": "object",
    "properties": {"diameter": _POSITIVE_NUMBER_SCHEMA, "axis": _DIRECTION_SCHEMA},
    "additionalProperties": False,
}
_FACE_QUERY_SCHEMA = {
    "type": "object",
    "properties": {"normal": _DIRECTION_SCHEMA, "diameter": _POSITIVE_NUMBER_SCHEMA},
    "minProperties": 1,
    "maxProperties": 1,
    "additionalProperties": False,
}
_CHECK_SIDE_SCHEMA = {
    "type": "object",
    "properties": {"hole": _HOLE_QUERY_SCHEMA, "face": _FACE_QUERY_SCHEMA},
    "minProperties": 1,
    "maxProperties": 1,
    "additionalProperties": False,
}
_CHECK_HOLE_SIDE_SCHEMA = {
    "type": "object",
    "properties": {"hole": _HOLE_QUERY_SCHEMA},
    "required": ["hole"],
    "additionalProperties": False,
}
_NON_NEGATIVE_OR_NULL_SCHEMA = {"type": ["number", "null"], "minimum": 0}
_CHECK_KEY_SCHEMAS = {
    "tol": {
        "type": ["object", "null"],
        "properties": {"abs": _NON_NEGATIVE_OR_NULL_SCHEMA, "rel": _NON_NEGATIVE_OR_NULL_SCHEMA},
        "additionalProperties": False,
    },
    "select": _HOLE_QUERY_SCHEMA,
    "select_a": _CHECK_SIDE_SCHEMA,
    "select_b": _CHECK_SIDE_SCHEMA,
    "direction": _DIRECTION_SCHEMA,
    "pattern": {},
}
_NUMBER_SCHEMA = {"type": "number"}
_BOOLEAN_SCHEMA = {"type": "boolean"}
_CHECK_EXPECT_SCHEMAS = {
    "is_valid_solid": _BOOLEAN_SCHEMA,
    "count_cylindrical_holes": {"type": "integer", "minimum": 0},
    "hole_diameter": _NUMBER_SCHEMA,
    "hole_position": {"type": "array", "items": _NUMBER_SCHEMA, "minItems": 2, "maxItems": 2},
    "hole_spacing": {"type": ["number", "array"], "items": _NUMBER_SCHEMA, "minItems": 1},
    "hole_through": _BOOLEAN_SCHEMA,
    "distance_between": _NUMBER_SCHEMA,
    "angle_between": _NUMBER_SCHEMA,
    "expect_bbox": _VECTOR3_SCHEMA,
    "expect_extent": _NUMBER_SCHEMA,
    "expect_volume": _NUMBER_SCHEMA,
    "expect_solid_count": {"type": "integer"},
    "expect_valid": _BOOLEAN_SCHEMA,
    "expect_watertight": _BOOLEAN_SCHEMA,
}


def _check_branch(fn: str, keys: frozenset[str] | None = None, **overrides) -> dict:
    """The input schema of one ``verify_shape`` check, built from the contract key tables.

    ``keys`` narrows the optional keys the branch takes; ``overrides`` replace a key's or
    ``expect``'s fragment.
    """
    keys = CHECK_OPTIONAL_KEYS[fn] if keys is None else keys
    properties = {"fn": {"const": fn}, "expect": overrides.get("expect", _CHECK_EXPECT_SCHEMAS[fn])}
    properties.update({key: overrides.get(key, _CHECK_KEY_SCHEMAS[key]) for key in sorted(keys)})
    required = ["fn", "expect", *sorted(CHECK_REQUIRED_KEYS.get(fn, frozenset()))]
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


_PAIR_KEYS = frozenset({"select_a", "select_b"})


def _check_branches(fn: str) -> list[dict]:
    """The branches of ``fn``: one, except ``hole_spacing``, which has two mutually exclusive forms.

    A pitch check gives one pitch or a list per pattern direction and no pair. A pair check gives
    both hole sides and one distance, and no ``select``.
    """
    if fn != "hole_spacing":
        return [_check_branch(fn)]
    pitch = _check_branch(fn, CHECK_OPTIONAL_KEYS[fn] - _PAIR_KEYS)
    pair_keys = CHECK_OPTIONAL_KEYS[fn] - {"select"}
    pair = _check_branch(
        fn,
        pair_keys,
        expect=_NUMBER_SCHEMA,
        select_a=_CHECK_HOLE_SIDE_SCHEMA,
        select_b=_CHECK_HOLE_SIDE_SCHEMA,
    )
    pair["required"] += sorted(_PAIR_KEYS)
    return [pitch, pair]


def _branch_summary(branch: dict) -> str:
    """``fn {key, key*}`` for one branch, a ``*`` marking a required key."""
    keys = [
        f"{key}*" if key in branch["required"] else key
        for key in branch["properties"]
        if key != "fn"
    ]
    return f"{branch['properties']['fn']['const']} {{{', '.join(keys)}}}"


_VERIFY_SHAPE_BRANCHES = [
    branch for fn in sorted(VERIFY_SHAPE_FNS) for branch in _check_branches(fn)
]

# The schema refuses a bad check before the handler runs, so the handler's own messages never reach
# the caller; this text carries what they said.
_VERIFY_SHAPE_CHECKS_SCHEMA = {
    "type": "array",
    "items": {
        "oneOf": _VERIFY_SHAPE_BRANCHES,
        "description": "{fn, expect, ...}; * marks a required key; a fn takes only the keys "
        "listed: "
        + "; ".join(_branch_summary(branch) for branch in _VERIFY_SHAPE_BRANCHES)
        + ". Select geometry by a query such as {hole: {diameter}} or {face: {normal}}; "
        "sub-element names such as Face3 are banned (AD-13).",
    },
}


SCRIPT_EXEC_SPEC = ToolSpec(
    name="script_exec",
    make_handler=lambda doc_registry, export_registry, caps, render_port, viewport_port: (
        lambda **params: script_exec_uc.script_exec(
            doc_registry,
            params.get("doc"),
            params.get("code", ""),
            params.get("recompute") is not False,
            params.get("timeout_s"),
        )
    ),
    input_schema={
        "type": "object",
        "properties": {
            "doc": _DOC_SCHEMA,
            "code": {"type": "string"},
            "recompute": {
                "type": "boolean",
                "description": "Default true: recompute after the script when an object is "
                "Touched. false leaves it Touched and new_errors as the script left them.",
            },
            "timeout_s": {
                "type": "number",
                "description": "Run budget in seconds. Default 120. The operator maximum "
                "(default 600) caps it: a value over the cap or 0 or less is INVALID_INPUT, never "
                "clamped. Past the budget the call returns TIMEOUT but the script may still run.",
            },
        },
        "required": ["doc", "code"],
        "additionalProperties": False,
    },
    description="Run Python inside FreeCAD for an operation no typed tool covers. Globals: "
    "`FreeCAD`/`App`, `Part`, `doc`; set `result` to return its repr. The call is bracketed: "
    "one transaction named `script_exec <first line>` (start with a comment that says what the "
    "script does), then a recompute when any object is Touched (pass `recompute` false for a "
    "read-only probe) and a commit, so one `document_undo` reverts the script (not when the "
    "script calls doc.undo() itself: a note says so). Nothing is "
    "rolled back: a script that raises "
    "(any exception, SystemExit included) returns INVALID_INPUT `exec.python_error` and keeps "
    "the changes it made. Result {doc, stdout, value_repr, fingerprint_before, "
    "fingerprint_after, changed, new_errors, undo_steps}: changed lists objects whose shape "
    "changed, new_errors the objects the script left invalid (RECOMPUTE_ERROR), undo_steps the "
    "undo entries the call added (null when the undo list cannot be read; counted by name, so "
    "it can read low when a script calls doc.undo() and its first line repeats an earlier "
    "entry, high, up to 20, on a full stack, and is null when all 20 entries carry one name). "
    "undo_steps 0 (read-only script, or one that "
    "touched only another document) means document_undo would revert an earlier step. "
    "Limits: a script "
    "that opens its own transaction adds one undo entry per transaction; a write after the "
    "script commits the bridge transaction is not recorded; a script that closes its document "
    "leaves a stale handle and fingerprint_after null. On TIMEOUT the late return still "
    "commits and nothing aborts it; run a query_* read before the next mutation. Check "
    "geometry with `verify_*` afterwards. Every call is audit-logged with its source. Before "
    "using it, check the typed tool families in the server instructions.",
    timeout_s=script_exec_uc.DEFAULT_TIMEOUT_S,
    mutating=True,
    audit_event="exec",
    budget=lambda params: script_exec_uc.resolve_run_budget_s(params.get("timeout_s")),
)


def tool_specs() -> list[ToolSpec]:
    """The ordered tool surface, excluding ``script_exec`` (gated via ``SCRIPT_EXEC_SPEC``)."""
    return [
        _doc_method(
            "document_create",
            30.0,
            {
                "type": "object",
                "properties": {"label": {"type": "string"}, "path": {"type": "string"}},
                "required": ["label"],
                "additionalProperties": False,
            },
            "Create a new document; mint and return its opaque handle. With a path it is saved "
            "there: the label becomes the file stem, .FCStd is appended when missing, and the "
            "result reports label and path.",
            mutating=True,
        ),
        _doc_method(
            "document_open",
            60.0,
            {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
            "Open an .FCStd file; return its opaque handle.",
            mutating=True,
        ),
        _doc_method(
            "document_save",
            120.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA, "path": {"type": "string"}},
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Save (or save-as) the document named by its handle. A save-as sets the label to "
            "the file stem and appends .FCStd when missing; the result reports label and path.",
            mutating=True,
        ),
        _doc_method(
            "document_close",
            30.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA},
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Close the document by handle; releases the handle.",
            mutating=True,
        ),
        _doc_method(
            "document_recompute",
            120.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA},
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Full recompute; report touched-object count and per-object error states.",
            mutating=True,
        ),
        _doc_method(
            "document_undo",
            120.0,
            {
                "type": "object",
                "properties": {
                    "doc": _DOC_SCHEMA,
                    "expect_fingerprint": {
                        "type": ["string", "object"],
                        "description": "the pre-mutation fingerprint to compare the result "
                        "against; without it matches_pre_op is null. A digest string (64 "
                        "lowercase hex), or the {digest, serializer} object a mutation result "
                        "carries, which must name this build's serializer. A digest this server "
                        "published resolves to the record it holds, which also matches on the "
                        "per-object geometric invariants, which an op that consumed a shape as a "
                        "profile changes the serialization of without changing the geometry; any "
                        "other digest matches byte-exactly. A whole FingerprintRecord, which must "
                        "carry this build's serializer, matches as a held record does",
                    },
                },
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Undo the last committed transaction, recompute, and report the before/after "
            "fingerprints. Refuses when the undo stack is empty or undo is unavailable; "
            "restoration is reported as a measured comparison, never assumed.",
            mutating=True,
        ),
        _doc_method(
            "document_list",
            30.0,
            {"type": "object", "properties": {}, "additionalProperties": False},
            "List open documents with handle, name, label, and transient flag.",
            mutating=False,
        ),
        _capabilities_spec(),
        _screenshot_spec(),
        _view_fit_spec(),
        _query_method(
            "query_tree_summary",
            queries.query_tree_summary,
            30.0,
            {
                "type": "object",
                "properties": {
                    "doc": _DOC_SCHEMA,
                    "focus": {
                        "type": "string",
                        "description": "object Name; show only its subtree under a 'path:' line",
                    },
                    "expand": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "object Names to open one level; their ancestors open "
                        "only along the path",
                    },
                    "depth": {
                        "type": "integer",
                        "default": 1,
                        "minimum": 1,
                        "description": "levels open below the start. With focus the start is "
                        "that object (depth 1 = it and its children); without focus the start is "
                        "the document (depth 1 = top level, collapsed). Ignored when filters are "
                        "given",
                    },
                    "filters": {
                        "type": "object",
                        "additionalProperties": False,
                        "description": "reveal matches inside the start subtree on their "
                        "paths, in place of depth; both given = a match passes both",
                        "properties": {
                            "types": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "tree codes in any case (PAD), or TypeIds "
                                "matched exactly. A code is not unique (Part::Plane and "
                                "App::Plane are both PLANE); give the TypeId to select one",
                            },
                            "name_pattern": {
                                "type": "string",
                                "description": "regex searched over 'Name Label'",
                            },
                        },
                    },
                },
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Document tree as plain text in the shape of FreeCAD's Model panel (containment, "
            "not dependencies), as plain text: a '<STATUS>: <summary>' line, a 'framing:' line "
            "when a viewport is open, then the tree. One object per line: "
            "'<v|-> [CODE] Name[ \"Label\"][ (+N)][ *tip][ ~frozen][ !status]'. v = visible, "
            "- = hidden; "
            "CODE = type code (BODY, PAD, SKETCH, DPLANE...); (+N) = N children not shown; "
            "(+N more) = an ancestor opened only along a path; *tip = the Body's Tip; "
            "~frozen = frozen, FreeCAD does not rebuild it (feature_unfreeze); "
            "!status = error state; an App::Link line ends '-> target'. Capped at 200 lines. "
            "The one-line text names every errored object in the start subtree.",
            structured_output=False,
        ),
        _query_method(
            "query_object",
            queries.query_object,
            30.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA, "object": {"type": "string"}},
                "required": ["doc", "object"],
                "additionalProperties": False,
            },
            "Report an object's name, label, type, property values, error state, and frozen flag "
            "(a frozen object is not an error).",
        ),
        _query_method(
            "query_mass_properties",
            queries.query_mass_properties,
            30.0,
            {
                "type": "object",
                "properties": {
                    "doc": _DOC_SCHEMA,
                    "object": {"type": "string"},
                    "objects": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 1,
                        "maxItems": 50,
                    },
                },
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Volume, area, bbox, centre of mass, topology counts, and is_valid of a shape. "
            "Give exactly one of object (one record) or objects (1 to 50 names, result "
            "{objects: [...]} in input order; an object with no shape gives "
            "{name, shape: null}).",
        ),
        _query_method(
            "query_interference",
            queries.query_interference,
            60.0,
            {
                "type": "object",
                "properties": {
                    "doc": _DOC_SCHEMA,
                    "objects": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 2,
                        "maxItems": 20,
                        "description": "every pair is measured",
                    },
                    "pairs": {
                        "type": "array",
                        "items": {
                            "type": "array",
                            "items": {"type": "string"},
                            "minItems": 2,
                            "maxItems": 2,
                        },
                        "minItems": 1,
                        "maxItems": 100,
                    },
                },
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Common volume and minimum distance for object pairs, measured on each object's "
            "own shape in its container's frame (name a Body, not a feature inside it). Give "
            "exactly one of objects (2 to 20 names, every pair) or pairs (1 to 100 [a, b] "
            "pairs). Result {pairs: [{a, b, common_volume, min_distance, boolean_failed}]}. "
            "boolean_failed true means the overlap is unmeasured, not zero, with "
            "common_volume null: either a shape is not a valid solid with positive volume "
            "(min_distance is null too), or the boolean returned nothing and either the distance "
            "is unknown or, at distance 0, a fuse cross-check could not prove the shapes only "
            "touch. Solids that only touch give common_volume 0 with boolean_failed false; an "
            "overlap below 1.5e-12 of the summed volumes can read as touching. A pair whose faces "
            "multiplied exceed 150000 is refused, and a call still measuring after 40 s stops, "
            "both with INVALID_INPUT code interference.too_complex. Cost grows with face "
            "count, so query few large pairs per call. Numbers only, no verdict.",
        ),
        _query_method(
            "query_section",
            queries.query_section,
            60.0,
            {
                "type": "object",
                "properties": {
                    "doc": _DOC_SCHEMA,
                    "object": {"type": "string", "description": "immutable Name"},
                    "plane": {
                        "type": "object",
                        "description": "the cut plane normal . p = offset, in the frame of the "
                        "object's container (the object's own Placement is applied)",
                        "properties": {
                            "normal": {
                                "oneOf": [
                                    {"enum": ["x", "y", "z"]},
                                    {
                                        "type": "array",
                                        "items": {"type": "number"},
                                        "minItems": 3,
                                        "maxItems": 3,
                                    },
                                ],
                                "description": "an axis name or a non-zero [nx, ny, nz]",
                            },
                            "offset": _LENGTH_QUANTITY_SCHEMA,
                        },
                        "required": ["normal", "offset"],
                        "additionalProperties": False,
                    },
                    "points": {
                        "type": "object",
                        "description": "return each wire as a polyline; omit for counts only. "
                        "deflection must be at least 1e-6 of the shape's bounding-box diagonal",
                        "properties": {
                            "deflection": _LENGTH_QUANTITY_SCHEMA,
                            "max_points": {
                                "type": "integer",
                                "minimum": 2,
                                "maximum": 5000,
                                "default": 1000,
                                "description": "points returned in total, over all wires",
                            },
                        },
                        "required": ["deflection"],
                        "additionalProperties": False,
                    },
                },
                "required": ["doc", "object", "plane"],
                "additionalProperties": False,
            },
            "Cross-section of one object at a plane, in the frame of the object's container (its "
            "own Placement is applied, the container's is not). Result {wires, closed_wires, "
            "length, area, bbox}; a plane that misses gives wires 0, area 0, bbox null. area is "
            "null when it is unmeasured, never 0: a shell or face, an open wire, more than 300 "
            "wires, a failed boolean, or two area methods that disagree. With points: polylines "
            "in mm, at most max_points points in total, truncated true when any is left out. "
            "Refused with INVALID_INPUT: an invalid or reversed shape, or one with no face "
            "(section.untrusted_shape); more than 3,000 faces, or BSpline or Bezier faces with "
            "about 800 poles or more in one face, such as a coil spring (section.too_complex); a "
            "plane on a planar face (section.plane_on_face, offset it by 1e-6 mm or more). "
            "Solids that overlap or touch inside one compound are not detected: area counts each "
            "solid. Numbers only, no verdict.",
        ),
        _query_method(
            "query_parameters",
            queries.query_parameters,
            30.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA},
                "required": ["doc"],
                "additionalProperties": False,
            },
            "List the document's parameters: every property of each VarSet {name, type, value, "
            "unit, group, description}, every aliased spreadsheet cell {name, cell, contents, "
            "value, unit}, and every expression binding {object, path, expression}. A value "
            "that cannot be read is null with a reason. Each list holds 500 rows at most; "
            "totals counts all and truncated says when one was cut. Reads without a recompute.",
        ),
        _query_method(
            "query_dependencies",
            queries.query_dependencies,
            30.0,
            {
                "type": "object",
                "properties": {
                    "doc": _DOC_SCHEMA,
                    "object": {"type": "string"},
                    "max_edges": {"type": "integer", "minimum": 1, "default": 2000},
                },
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Dependency links by Name: in/out lists for an object, or whole-doc edges "
            "capped at max_edges (truncation flagged).",
        ),
        _query_method(
            "query_sketch_info",
            queries.query_sketch_info,
            30.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA, "sketch": {"type": "string"}},
                "required": ["doc", "sketch"],
                "additionalProperties": False,
            },
            "List a sketch's geometry and constraints with driving flags.",
        ),
        _query_method(
            "query_placement",
            queries.query_placement,
            30.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA, "object": {"type": "string"}},
                "required": ["doc", "object"],
                "additionalProperties": False,
            },
            "Report an object's local and global placement (position, axis, angle).",
        ),
        _query_method(
            "verify_shape",
            verify.verify_shape,
            60.0,
            {
                "type": "object",
                "properties": {
                    "doc": _DOC_SCHEMA,
                    "object": {
                        "type": "string",
                        "description": "immutable Name; required when the document has more "
                        "than one shape-bearing object",
                    },
                    "checks": _VERIFY_SHAPE_CHECKS_SCHEMA,
                    "anchor_frame": {
                        "type": "object",
                        "properties": {
                            "kind": {"enum": sorted(ANCHOR_FRAME_KINDS)},
                            "ref": {"type": ["string", "null"]},
                        },
                        "required": ["kind"],
                        "additionalProperties": False,
                    },
                },
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Measure a shape against the closed assertion vocabulary (is_valid_solid, "
            "count_cylindrical_holes, hole_diameter/position/spacing/through, distance_between, "
            "angle_between, expect_bbox/extent/volume, expect_solid_count/valid/watertight) in "
            "an anchor_frame {kind: named_datum|base_sketch_plane|largest_planar_face, ref}. Each "
            "check is {fn, expect, ...} with only the keys its fn takes. Omit object only when the "
            "document has one shape-bearing object; otherwise the call is refused naming them.",
        ),
        _query_method(
            "verify_sketch",
            verify.verify_sketch,
            60.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA, "sketch": {"type": "string"}},
                "required": ["doc", "sketch"],
                "additionalProperties": False,
            },
            "Grade a sketch: PASS iff FullyConstrained after recompute (AD-8).",
        ),
        _query_method(
            "verify_recompute",
            verify.verify_recompute,
            120.0,
            {
                "type": "object",
                "properties": {"doc": _DOC_SCHEMA},
                "required": ["doc"],
                "additionalProperties": False,
            },
            "Recompute and report failing objects with their status strings.",
        ),
        _export_method(
            "export_step",
            exports.export_step,
            120.0,
            _EXPORT_STEP_INPUT_SCHEMA,
            "Write shapes to STEP (unit=MM, AP pinned). Several objects: one product each, named "
            "by Label. Omit objects for all visible solids; result verified:false.",
            mutating=True,
        ),
        _export_method(
            "export_stl",
            exports.export_stl,
            120.0,
            _MESH_EXPORT_INPUT_SCHEMA,
            "Write shapes to one merged binary STL from one tessellation. Omit objects for all "
            "visible solids; result verified:false.",
            mutating=True,
        ),
        _export_method(
            "export_3mf",
            exports.export_3mf,
            120.0,
            _MESH_EXPORT_INPUT_SCHEMA,
            "Write shapes to 3MF from one tessellation. Several objects: one mesh object each, "
            "named by Label. Omit objects for all visible solids; result verified:false.",
            mutating=True,
        ),
        _export_method(
            "verify_export_step",
            exports.verify_export_step,
            120.0,
            _VERIFY_EXPORT_INPUT_SCHEMA,
            "Re-import a written STEP and grade volume/isValid/counts against source, and check "
            "the file's FILE_SCHEMA against the requested AP.",
            mutating=False,
        ),
        _mesh_verify_spec(
            "verify_export_stl",
            "stl",
            "Verify a written STL: trimesh + second oracle + FreeCAD self-read merged.",
        ),
        _mesh_verify_spec(
            "verify_export_3mf",
            "3mf",
            "Verify a written 3MF: lib3mf + trimesh + FreeCAD self-read merged.",
        ),
        *_sketch_specs(),
        *_feature_specs(),
        *_object_edit_specs(),
        _batch_spec(),
        _preview_spec(),
    ]


def with_framing(
    raw: Callable[..., dict],
    doc_registry: DocumentRegistry,
    viewport_port: ViewportPort | None,
    fresh: bool = False,
) -> Callable[..., dict]:
    """Wrap ``raw`` so its ``OK`` results carry the live-viewport framing verdict (AD-32).

    The single attachment point. No tool attaches the block or appends the sentence itself: one
    wrapper here is what keeps ~40 hand-written ``text`` strings from drifting into 40 wordings.

    The read runs **after** ``raw`` returns, so it measures the call's own effect: a pad that
    grew the model past the edge warns on that same call. Every exit from ``run_mutation`` is
    already outside the AD-5 transaction bracket and past ``commitTransaction``, so this needs no
    transaction reasoning — and it is the same reason ``view_fit_viewport`` reports the fitted
    view rather than the pre-fit one it just replaced.

    On **any** non-``OK`` terminal status the block is omitted entirely — one rule, no either/or.
    A verdict on a ``TIMEOUT`` invites a reader to treat a cached answer as current, and geometry
    a rollback undid must never be measured.

    ``fresh`` skips the cache: ``script_exec`` can change what the viewport shows (``Visibility``)
    without changing the fingerprint digest the cache key holds.
    """
    if viewport_port is None:
        return raw

    def handler(**params):
        envelope = raw(**params)
        if not isinstance(envelope, dict) or envelope.get("status") != "OK":
            return envelope
        verdict = _read_framing_quietly(
            doc_registry, viewport_port, params.get("doc"), envelope, fresh
        )
        if verdict is None:
            return envelope
        text = with_framing_text(envelope["text"], verdict)
        return {**envelope, "framing": verdict, "text": text}

    return handler


def _read_framing_quietly(
    doc_registry: DocumentRegistry,
    viewport_port: ViewportPort,
    doc: object,
    envelope: dict,
    fresh: bool = False,
) -> dict | None:
    """``read_framing`` for the document the call targeted, or ``None`` when it cannot answer.

    The verdict is advisory, so a framing read that raises must not turn a completed tool call
    into a failure: a handle the registry no longer knows, or a view that died between the call
    and the read, degrades to no block at all.
    """
    if not isinstance(doc, str):
        return None
    try:
        return framing.read_framing(
            doc_registry, viewport_port, doc, _geometry_proxy(envelope), fresh
        )
    except Exception:  # noqa: BLE001 - an advisory verdict must never fail a completed call
        return None


def _geometry_proxy(envelope: dict) -> str | None:
    """The call's own post-commit fingerprint digest, or ``None`` when it published none.

    Free and exact where it exists: the call already computed it and stored it in the envelope. It
    is never computed here — ``usecases/fingerprint.py`` serializes every shape and would cost more
    than the projection the cache exists to avoid.

    Two shapes carry it, and both must be read. ``run_mutation`` nests it as
    ``mutation.fingerprint_after.digest``; the lifecycle tools that recompute or undo publish it as
    a bare top-level string instead. Reading only the nested form left ``document_recompute`` and
    ``document_undo`` — both of which change geometry — contributing ``None``, so two of them in a
    row under a static camera produced an identical cache key and served the first call's
    ``fits: true`` for a model that no longer fits.
    """
    structured = envelope.get("structured_content", {})
    if not isinstance(structured, dict):
        return None
    mutation = structured.get("mutation")
    if isinstance(mutation, dict):
        after = mutation.get("fingerprint_after")
        digest = after.get("digest") if isinstance(after, dict) else None
        return digest if isinstance(digest, str) else None
    after = structured.get("fingerprint_after")
    return after if isinstance(after, str) else None


def build_inline_handlers(
    doc_registry: DocumentRegistry,
    export_registry: ExportRegistry,
    caps: Capabilities,
    marshal: Marshal | None,
    render_port: RenderPort | None = None,
    apply_posture: bool = True,
    *,
    viewport_port: ViewportPort | None = None,
    gui_session: GuiSessionPort | None = None,
) -> MethodRegistry:
    """Build a ``MethodRegistry`` from the shared catalog.

    ``marshal`` given → each handler is wrapped in ``marshal.call`` (headless inline host).
    ``marshal`` is ``None`` → handlers call the use case directly (the listener owns the single
    ``marshal.call`` and a second layer would deadlock the Qt main thread). ``render_port``
    defaults to a fresh ``OffscreenRenderPort`` (the one render capability serves every host).

    ``viewport_port`` is the AD-29 live-camera seam: the GUI addon injects a live port, every
    other host injects ``None``. It is threaded into every ``make_handler``; a host without one
    passes ``None`` and ``view_fit_viewport``, its only consumer, degrades honestly.

    ``gui_session`` given (the GUI addon) → the freeze tools are registered too (AD-38).

    With a ``marshal``, ``script_exec`` alone gets an inner bounded marshal so its body runs on a
    worker thread and its budget is enforced; every other tool stays on the calling thread.

    The auto-approve posture is applied to the process here rather than closed into each mutation
    handler: it describes the host, not the tool, and the mutation use cases read it at the point
    they gate. ``apply_posture`` is False for a registry built as a component of another one (the
    read-only profile), because the posture belongs to the host that serves calls, not to every
    registry construction — a second build must never re-arm or disarm the gate for the first.
    """
    if apply_posture:
        confirm.set_auto_approve(auto_approve_enabled(caps))
    port = render_port if render_port is not None else OffscreenRenderPort()
    methods = MethodRegistry()
    bounded = Marshal(ThreadExecutor()) if marshal is not None else None

    def wrap(raw, timeout_s):
        if marshal is None:
            return raw

        def handler(**params):
            return marshal.call(lambda: raw(**params), timeout_s)

        return handler

    def bound_off_main_thread(raw, spec):
        """Run ``raw`` on a worker thread, raising ``MarshalTimeout`` once the budget elapses."""
        if bounded is None:
            return raw

        def handler(**params):
            return bounded.call(lambda: raw(**params), spec.run_budget_s(params))

        return handler

    specs = list(tool_specs())
    if exec_registered(caps):
        specs.append(SCRIPT_EXEC_SPEC)
    if gui_session is not None:
        specs.extend(gui_session_specs(gui_session))

    for spec in specs:
        raw = spec.make_handler(doc_registry, export_registry, caps, port, viewport_port)
        if spec.name == "script_exec":
            raw = bound_off_main_thread(raw, spec)
        framed = with_framing(raw, doc_registry, viewport_port, fresh=spec.name == "script_exec")
        methods.register(
            RpcMethod(
                name=spec.name,
                handler=wrap(framed, spec.timeout_s),
                input_schema=spec.input_schema,
                description=spec.description,
                timeout_s=spec.timeout_s,
                mutating=spec.mutating,
                audit_event=spec.audit_event,
                structured_output=spec.structured_output,
                budget=spec.budget,
            )
        )

    # The FreeCAD self-read legs of the mesh verifiers are exposed as RPC methods (not MCP tools)
    # so the external proxy can run the third-party oracle legs on its own side (AD-9/AD-12: the
    # oracles must not run inside FreeCAD) and RPC only this FreeCAD-side leg here.
    for leg_name, leg_fn in (
        ("export_self_read_stl", exports.export_self_read_stl),
        ("export_self_read_3mf", exports.export_self_read_3mf),
    ):
        raw = (lambda fn: lambda **p: fn(doc_registry, export_registry, **p))(leg_fn)
        methods.register(
            RpcMethod(
                name=leg_name,
                handler=wrap(raw, 120.0),
                input_schema=_VERIFY_EXPORT_INPUT_SCHEMA,
                description="FreeCAD self-read leg for mesh export verification (internal).",
                timeout_s=120.0,
                mutating=False,
                internal=True,
            )
        )
    return methods


def build_readonly_profile(
    doc_registry: DocumentRegistry,
    export_registry: ExportRegistry,
    caps: Capabilities,
    marshal: Marshal | None,
    render_port: RenderPort | None = None,
) -> MethodRegistry:
    """Build the read-only assistant ``MethodRegistry`` from the ``READ_ONLY_PROFILE`` allow-list.

    Builds the full catalog registry via ``build_inline_handlers`` (so each tool is wired exactly
    as the production server wires it), then re-registers only the methods whose name is in the
    allow-list. Every geometry-mutation tool is absent because it is not in the allow-list —
    ``script_exec`` is excluded even when exec is enabled. The returned registry is the same shape
    the MCP server consumes, so the assistant drives the identical tool surface (no private path).

    The auto-approve posture is not applied: this build is a means of wiring handlers, not a host
    taking over the process, and every mutation tool is filtered out of the result anyway.
    """
    full = build_inline_handlers(
        doc_registry, export_registry, caps, marshal, render_port, apply_posture=False
    )
    profile = MethodRegistry()
    for method in full.methods():
        if method.name in READ_ONLY_PROFILE:
            profile.register(method)
    return profile


__all__ = [
    "READ_ONLY_PROFILE",
    "SCRIPT_EXEC_SPEC",
    "ToolSpec",
    "build_inline_handlers",
    "build_readonly_profile",
    "gui_session_specs",
    "tool_specs",
]
