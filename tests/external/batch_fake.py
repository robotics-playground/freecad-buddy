"""Host fake for document_batch: a fake App.Document and the FreeCAD-touching seams stubbed.

The batch use case (batch.py), step mode (step_mode.py), the bracket (transaction._bracket and
post_verify) and the TNP audit decision logic (tnp_guard.audit_references) run as shipped. Only
FreeCAD reads are faked: fingerprint, saveCopy settings, the reference snapshot reader and the
per-entry geometric grading helpers. ``Doc.on_recompute`` callbacks model what a FreeCAD recompute
rewrites, since a recompute rewrites stored references (``GeoFeature::onChanged``).
"""

from __future__ import annotations

import contextlib
import copy

from freecad_buddy.usecases import (
    batch,
    features,
    shim,
    tnp_guard,
    transaction,
    unverified,
)

FP = {"schema": "fcb.fingerprint/1", "serializer": "exportBrep", "objects": [], "digest": "d" * 64}


class Obj:
    def __init__(self, name, type_id="Part::Feature"):
        self.Name = name
        self.Label = name
        self.TypeId = type_id
        self.OutList = []
        self.Visibility = True
        self.State = []
        self.valid = True

    def isValid(self):  # noqa: N802
        return self.valid

    def getStatusString(self):  # noqa: N802
        return "Valid" if self.valid else "Invalid"


class Doc:
    """``refs``: {(owner, prop, target): [indexed names]}; ``on_recompute``: callbacks."""

    def __init__(self, names):
        self.Name = "D"
        self.Label = "D"
        self.FileName = ""
        self.UndoMode = 1
        self.UndoNames = []
        self.objects = {name: Obj(name) for name in names}
        self.refs = {}
        self.on_recompute = []
        self.recomputes = 0
        self._tx = None

    @property
    def Objects(self):  # noqa: N802
        return list(self.objects.values())

    def getObject(self, name):  # noqa: N802
        return self.objects.get(name)

    def addObject(self, type_id, name):  # noqa: N802
        obj = Obj(name, type_id)
        self.objects[name] = obj
        return obj

    def removeObject(self, name):  # noqa: N802
        self.objects.pop(name, None)

    def recompute(self):
        self.recomputes += 1
        for callback in list(self.on_recompute):
            callback(self)
        return 0

    def saveCopy(self, _path):  # noqa: N802
        pass

    def openTransaction(self, name):  # noqa: N802
        self._tx = (
            name,
            copy.deepcopy(self.objects),
            copy.deepcopy(self.refs),
            list(self.on_recompute),
            dict(self.flags) if hasattr(self, "flags") else {},
        )

    def commitTransaction(self):  # noqa: N802
        if self._tx is not None:
            self.UndoNames.insert(0, self._tx[0])
        self._tx = None

    def abortTransaction(self):  # noqa: N802
        if self._tx is not None:
            _, self.objects, self.refs, self.on_recompute, flags = self._tx
            if hasattr(self, "flags"):
                self.flags = flags
        self._tx = None


def fake_snapshot_references(doc, owners=None):
    records = []
    for (owner, prop, target), names in sorted(doc.refs.items()):
        if doc.getObject(owner) is None or (owners is not None and owner not in owners):
            continue
        records.append(
            {
                "owner": owner,
                "prop": prop,
                "target": target,
                "entries": [
                    {"mapped": None, "indexed": n, "missing": False, "witness": None} for n in names
                ],
                "element_map_version": "1",
                "target_witness": None,
                "target_counts": None,
            }
        )
    return records


class Registry:
    def __init__(self, doc):
        self.doc = doc
        self.rebound = []

    def with_document(self, _doc, fn):
        return fn("h", self.doc)

    def rebind(self, _doc, document):
        self.rebound.append(document)

    def unverified(self, _handle, _document=None):
        return []


def install(monkey):
    """Stub the FreeCAD-touching seams. ``monkey`` is a pytest MonkeyPatch."""
    monkey.setattr(transaction, "fingerprint", lambda *_a, **_k: FP)
    monkey.setattr(transaction, "temp_snapshot_path", lambda _d: "/nonexistent/fcb-rt.FCStd")
    monkey.setattr(transaction, "_delete_snapshot", lambda _p: None)
    monkey.setattr(shim, "snapshot_save_settings", contextlib.nullcontext)
    monkey.setattr(shim, "close_pending_transaction", lambda _n: None)
    monkey.setattr(shim, "properties_snapshot", lambda _d: {})
    monkey.setattr(shim, "touch_objects", lambda *_a: None)
    monkey.setattr(shim, "element_map_available", lambda: True)
    monkey.setattr(shim, "element_map_version_string", lambda: "1")
    monkey.setattr(tnp_guard, "snapshot_references", fake_snapshot_references)
    monkey.setattr(tnp_guard, "_grade_resolution", lambda *_a: None)
    monkey.setattr(tnp_guard, "_live_element", lambda *_a: None)
    monkey.setattr(tnp_guard, "_axis_shifts", lambda *_a: None)
    monkey.setattr(
        tnp_guard,
        "_grade_ancestry",
        lambda record, before, _after: tnp_guard._finding(record, before, "PASS", 2, "fake"),
    )
    monkey.setattr(batch.confirm_gate, "gate_mutation", lambda *_a, **_k: ({"path": "auto"}, FP))
    monkey.setattr(batch.confirm_gate, "audit_approval", lambda *_a, **_k: None)
    monkey.setattr(batch.confirm_gate, "spend_confirm", lambda *_a, **_k: None)
    monkey.setattr(unverified, "record_result", lambda *_a, **_k: None)


def step_tool(
    tool, op, state_name=None, recompute_check=None, deleted=None, precheck=None, report=None
):
    """A typed tool that goes through the real ``features._feature_mutation`` step seam."""

    def run(registry, doc=None, recompute=True, **params):
        return features._feature_mutation(
            registry,
            doc,
            state_name or params.get("name") or "x",
            tool,
            tool,
            params,
            lambda document: op(document, params),
            precheck=precheck,
            report=report,
            deleted=deleted,
            recompute_check=recompute_check,
            state_probe=None,
            recompute=recompute,
        )

    return run


def schema(*props):
    return {"type": "object", "properties": {p: {} for p in props}, "required": []}
