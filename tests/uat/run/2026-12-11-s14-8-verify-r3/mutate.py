"""Make mutant copies of the 18e8128e export: one dir per mutant with src/ and tests/ only.

Each edit is an exact string replacement that must match once.
"""
import pathlib
import shutil
import sys

export = pathlib.Path(sys.argv[1])
out = pathlib.Path(sys.argv[2])
B = "src/freecad_buddy/usecases/batch.py"
C = "src/freecad_buddy/hosts/tool_catalog.py"

VERIFY_CALL = """                        block = _verify_step(
                            batch_document, handle, run.last, refs_before, refs_after
                        )
"""
M = {
    # F1: step 0 gets its post-verify but no recompute and no recompute check of its own.
    "F1_no_recompute_step0": [(B, VERIFY_CALL, """                        if index == 0:
                            block = transaction.post_verify(
                                batch_document, handle, run.last.touched, refs_before,
                                tnp_guard.snapshot_references(batch_document),
                                run.last.deleted, run.last.removed_bindings, refs_after,
                            )
                            if not block["passed"]:
                                raise transaction.StepVerifyFailed(block)
                        else:
""" + "\n".join("    " + line for line in VERIFY_CALL.splitlines()) + "\n")],
    # F2: the TNP baseline is never refreshed: every step audits against the pre-batch reading.
    "F2_baseline_not_refreshed": [(B, "                        refs_before = refs_after\n", "")],
    # F2b: the baseline handed on is the reading before the step's recompute (stale reading).
    "F2b_stale_baseline_pre_recompute": [
        (B, "                        refs_after: list = []\n",
            "                        refs_after: list = []\n"
            "                        stale_reading = tnp_guard.snapshot_references(batch_document)\n"),
        (B, "                        refs_before = refs_after\n", "                        refs_before = stale_reading\n")],
    # F3: no recompute/post-verify for a step whose tool reads no geometry.
    "F3_no_verify_non_geometry_step": [(B, "                    if recompute and run.last is not None:\n",
        "                    if recompute and run.last is not None and unverified.reads_geometry(tool):\n")],
    # F4: the end re-check of result-validity checks is removed.
    "F4_no_end_recheck": [(B, "                _recheck_results(batch_document, run, failed_step, len(steps) - 1)\n",
        "                pass\n")],
    # F5: RT-5 regression: a deleted owner's pre-batch records stay stacked in the next baseline.
    "F5_stacked_deleted_records": [(B, "                        refs_before = refs_after\n",
        "                        refs_before = refs_after + [\n"
        "                            r for r in refs_before if r[\"owner\"] in run.last.deleted\n"
        "                        ]\n")],
    # F5c: faithful RT-5 regression: the deleted owner's old records stay in the baseline AND the
    # re-created owner's new records are stacked on top (the old created_references), so one key
    # appears twice.
    "F5c_stacked_created_records": [
        (B, "                        refs_before = refs_after\n",
            "                        refs_before = refs_after + [\n"
            "                            dict(r, stacked=True) for r in refs_before if r[\"owner\"] in run.last.deleted\n"
            "                        ]\n"),
        (B, "        step.touched,\n        refs_before,\n",
            "        step.touched,\n"
            "        refs_before + [\n"
            "            r for r in tnp_guard.snapshot_references(document)\n"
            "            if r[\"owner\"] in step.touched\n"
            "            and r[\"owner\"] in {x[\"owner\"] for x in refs_before if x.get(\"stacked\")}\n"
            "        ],\n")],
    # F6: failed_step names the step before the failing one.
    "F6_failed_step_off_by_one": [(B, "                    failed_step.append(index)\n",
        "                    failed_step.append(max(index - 1, 0))\n")],
    # F7: a failing step stops the batch but keeps the earlier steps.
    "F7_failing_step_keeps_earlier": [(B,
        "                    if isinstance(exc, ValidationError) and not run.in_op:\n                        run.refusal = exc\n                    raise\n",
        "                    if isinstance(exc, ValidationError) and not run.in_op:\n                        run.refusal = exc\n                    break\n")],
    # F8: two undo steps (commit and reopen the transaction between steps).
    "F8_two_undo_steps": [(B, "                results.append(entry)\n",
        "                results.append(entry)\n"
        "                if index < len(steps) - 1:\n"
        "                    batch_document.commitTransaction()\n"
        "                    batch_document.openTransaction(f\"buddy: {label}\")\n")],
    # F9: a deferred batch recomputes after every step.
    "F9_deferred_recomputes_per_step": [(B, "                if not recompute and run.last is not None:\n",
        "                if not recompute and run.last is not None:\n                    batch_document.recompute()\n")],
    # F10: re-entrant registry: steps get the real registry (second acquire of the lock).
    "F10_reentrant_lock": [(B, "        held = step_mode.HeldRegistry(run)\n", "        held = registry\n")],
    # F11: the deferred close before a geometry-reading step is removed.
    "F11_no_deferred_close": [(B,
        "                    _close_applied_steps(\n                        batch_document, handle, members, since, applied, run, failed_step\n                    )\n",
        "                    pass\n")],
    # F12: suspect_steps never reported.
    "F12_no_suspect_steps": [(B, "    if suspects is not None and index is not None:\n        _name_suspects(envelope, suspects)\n",
        "    if False:\n        _name_suspects(envelope, suspects)\n")],
    # Baseline mutants carried over.
    "M04_no_name_collision": [(B,
        '    """Refuse a name a step creates that an earlier step creates or the document already holds."""\n',
        '    """Refuse a name a step creates that an earlier step creates or the document already holds."""\n    return None\n')],
    "M05_doc_accepted": [(B, 'BATCH_LEVEL_FIELDS = frozenset({"doc", "confirm", "recompute"})',
        'BATCH_LEVEL_FIELDS = frozenset({"confirm", "recompute"})')],
    "M08_budget_not_summed": [(C, "    return total or _DEFAULT_STEP_BUDGET_S\n", "    return _DEFAULT_STEP_BUDGET_S\n")],
    "M09_preview_batch_broken": [(C, "    table[batch.TOOL] = _preview_batch(table, _step_schemas())\n", "")],
}
only = set(sys.argv[3:])
for name, edits in M.items():
    if only and name not in only:
        continue
    d = out / name
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(export / "src", d / "src")
    shutil.copytree(export / "tests", d / "tests")
    for f, old, new in edits:
        p = d / f
        t = p.read_text()
        assert t.count(old) == 1, (name, f, t.count(old))
        p.write_text(t.replace(old, new))
    print("made", name)
