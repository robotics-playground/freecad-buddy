"""Timeline timers for the failure path, installed into the live GUI FreeCAD through script_exec.

Wraps module attributes the mutation bracket looks up at call time and appends one JSON line per
start/end to TIMELINE. A restart of FreeCAD removes every wrapper. Measurement only, never
committed product code.
"""

import contextlib
import json
import time

from freecad_buddy.contracts import fingerprint as contract_fp
from freecad_buddy.usecases import fingerprint as fp_module
from freecad_buddy.usecases import phase_clock, shim, tnp_guard, transaction

TIMELINE = "/tmp/fcb-1410b/timeline.jsonl"
_state = {"gate": None}


def _log(event, **fields):
    fields.update(event=event, t=round(time.perf_counter(), 4), wall=time.strftime("%H:%M:%S"))
    with open(TIMELINE, "a") as handle:
        handle.write(json.dumps(fields, default=str) + "\n")


def _doc_state(document):
    touched = []
    seat = None
    for obj in document.Objects:
        if "Touched" in obj.State:
            touched.append(obj.Name)
        if obj.Name == "seat_plug":
            shape = getattr(obj, "Shape", None)
            seat = {"null": shape is None or shape.isNull(), "state": list(obj.State)}
    return {"touched_n": len(touched), "touched": sorted(touched)[:15], "seat_plug": seat}


def _wrap(module, name, describe=None):
    original = getattr(module, name)
    if getattr(original, "_fcb_timed", False):
        return

    def timed(*args, **kwargs):
        extra = describe(args, kwargs) if describe else {}
        _log("start", fn=name, **extra)
        try:
            result = original(*args, **kwargs)
        except BaseException as exc:
            _log("end", fn=name, error=f"{type(exc).__name__}: {exc}"[:300])
            raise
        _log("end", fn=name)
        return result

    timed._fcb_timed = True
    setattr(module, name, timed)


def _fingerprint_wrapper(original):
    def timed(document, *args, **kwargs):
        _log("start", fn="fingerprint", fresh=kwargs.get("fresh", False), doc=document.Name)
        record = original(document, *args, **kwargs)
        if record is None:
            _log("end", fn="fingerprint", stopped_early=True)
            return record
        nulls =[e["name"] for e in record["objects"] if e["brep_sha256"] == fp_module._NULL_SHAPE_SHA256]
        info = {"entries": len(record["objects"]), "nulls": nulls, "digest": record["digest"][:12]}
        if _state["gate"] is None:
            _state["gate"] = record
        else:
            info["massprops_changed_vs_first"] = contract_fp.massprops_changed(record, _state["gate"])[:10]
        _log("end", fn="fingerprint", **info)
        return record

    timed._fcb_timed = True
    return timed


@contextlib.contextmanager
def _phase(name, _original=phase_clock.phase):
    _log("start", fn=f"phase:{name}")
    with _original(name):
        yield
    _log("end", fn=f"phase:{name}")


def _document_state(args, kwargs):
    return _doc_state(args[0]) if args else {}


if globals().get("BASE_EMULATION"):
    # Same-session A/B: the base b7637ab1 behaviour of the two 14.10b changes. The proof pass
    # takes no `expected` (full fresh pass), and `_serialize` writes without the throwaway compound.
    _head_fingerprint = transaction.fingerprint

    def _base_proof_fingerprint(document, *args, _inner=_head_fingerprint, **kwargs):
        kwargs.pop("expected", None)
        return _inner(document, *args, **kwargs)

    transaction.fingerprint = _base_proof_fingerprint
    _head_serialize = fp_module._serialize

    def _base_serialize(shape):
        import os as _os
        import tempfile as _tempfile

        fd, path = _tempfile.mkstemp(prefix="FCB_TMP_fp_", suffix=".bin", dir=fp_module.temp_dir())
        _os.close(fd)
        try:
            shape.exportBinary(path)
            with open(path, "rb") as handle:
                return handle.read()
        finally:
            _os.remove(path)

    fp_module._serialize = _base_serialize
    _log("base_emulation")
if not getattr(fp_module.fingerprint, "_fcb_timed", False):
    fp_module.fingerprint = _fingerprint_wrapper(fp_module.fingerprint)
if not getattr(transaction.fingerprint, "_fcb_timed", False):
    transaction.fingerprint = _fingerprint_wrapper(transaction.fingerprint)
phase_clock.phase = _phase
for _name in ("_prove_rollback", "_restore_from_snapshot", "recompute_and_verify", "post_verify"):
    _wrap(transaction, _name, _document_state if _name != "post_verify" else None)
for _name in ("_capture_gui", "_restore_gui", "_delete_snapshot", "_audit_after"):
    _wrap(transaction, _name)
_wrap(tnp_guard, "snapshot_references")
_wrap(tnp_guard, "audit_references")
_wrap(shim, "close_pending_transaction")
_wrap(shim, "relink_expressions")
_original_restore = transaction._restore_from_snapshot


def _restore_with_state(document, path, _inner=_original_restore):
    restored = _inner(document, path)
    _log("restored_state", **_doc_state(restored))
    return restored


_restore_with_state._fcb_timed = True
transaction._restore_from_snapshot = _restore_with_state
_log("installed")
result = "installed"
