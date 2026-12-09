# Story 14.1: red-team report

Range: `3e2142b0...22030256` (branch `feat/gui-responsiveness-14-1`). Fix batch `a77a28d2`, `5629ec40`, `eac80fb1` read first.
Method: `bmad-code-review` lenses (adversarial, edge cases, verification gap), run by one reviewer. Work in an export of `22030256` (`git archive`), host `uv` env with `PYTHONPATH=<export>/src`. No FreeCAD on host. No Docker. No `cua` tools.
Known items in `build-14-1.md` and `review-ledger-14-1.md` (BinTools message, Preferences dialog leak R1-3, headless-only timings, unmeasured GUI thumbnail cost) are not repeated.

## Host gates in the export

`pytest tests/external` with the export source: `15 failed, 2140 passed, 6 skipped`. All 15 failures are in `test_fcb_cua_wrapper.py` (13) and `test_fcb_py_wrapper.py` (2). These are Appendix A items. `test_snapshot_save_settings.py` passes 7 of 7. `test_gate_g2_exit` passes, so the `validators.yaml` sha agrees with `transaction.py`.

## Reproduced

### RT-1: a restore failure hides the `saveCopy` error and leaves the snapshot level in the profile

- Severity: low. Q3.
- File: `src/freecad_buddy/usecases/shim.py:125-137` (`_set_scoped`), `shim.py:157-165` (`ExitStack`).
- Mechanism: the real `GetInt` returns a C `long` (`Base/ParameterPy.cpp:404-411`, `Parameter.cpp:802`). The real `SetInt` parses a C `int` with format `"si"` (`ParameterPy.cpp:392-400`). A stored `CompressionLevel` above `INT_MAX` reads back, then its restore raises `OverflowError`. The key keeps the snapshot value `1`. The `OverflowError` also replaces the original exception, so `_bracket` reports the restore error, not the `saveCopy` error. A value above `INT_MAX` needs a hand edit of `user.cfg` or a C++ `SetInt(long)`. That makes this case unlikely.
- Reproduction: a fake group that copies the real type limits (`SetInt` raises `OverflowError` outside the C int range), in `rt-tests/test_rt_snapshot_settings.py`:

```python
g = Grp({"SaveBinaryBrep": False}, {"CompressionLevel": 2**31})
with shim.snapshot_save_settings(g):
    raise OSError("disk full")
```

- Output:

```
E  assert False
E   +  where False = isinstance(OverflowError('signed integer is greater than maximum'), OSError)
...
>       assert g.i["CompressionLevel"] == 2**31
E       assert 1 == (2 ** 31)
2 failed, 3 passed in 0.02s
```

The other 3 probes pass and support the helper: nested use restores the outer values; a raise in the second `Set` still restores the first key; a key stored as another type (`FCUInt`) stays untouched and the `FCInt` key is removed again.

### RT-2: the level-choice records name a commit that does not hold the measured code

- Severity: low. Q6 (the measurement behind the tuned constant).
- Files: `tests/uat/run/2026-12-09-s14-1-levels/level-{0,1,3,6}.json` (`"commit": "3e2142b0b5c4..."`, no `+worktree`). The `shim.py:34-41` comment cites these runs.
- Evidence: the bench writes `snapshot_level` only when `hasattr(shim, "SNAPSHOT_COMPRESSION_LEVEL")` (`scripts/automation/time_snapshot_phase.py`, `main`). Each level file has `snapshot_level`, and its snapshot time is about 2.3 s (binary). At `3e2142b0` that attribute does not exist, and the bench script does not exist.

```
$ git show 3e2142b0:src/freecad_buddy/usecases/shim.py | grep -c "SNAPSHOT_COMPRESSION_LEVEL\|snapshot_save_settings"
0
$ git cat-file -e 3e2142b0:scripts/automation/time_snapshot_phase.py
fatal: path 'scripts/automation/time_snapshot_phase.py' exists on disk, but not in '3e2142b0'
level-1: commit 3e2142b0, snapshot_level 1, snap samples [2.44, 2.39, 2.21]
```

So the runs used uncommitted working-tree code. `restore.json` marks this case correctly (`65c3cf3d...+worktree`); the level files do not. The numbers in the comment agree with the files (0: 1.82/1.88/3.22, 1: 2.44/2.39/2.21, 3: 2.26/2.28/2.29, 6: 3.03/3.77/3.79). Also, the comment says "levels 6 and up are slower", but only level 6 was measured with binary BRep. Fix: add `+worktree` to the four files, or measure again at `bc460d1b` or later, and say "level 6 is slower".

## Not reproduced (needs FreeCAD; the infc test to add is named)

- N1 (low, Q4/Q3): `tests/infc/test_mutation_protocol.py` `SnapshotSaveSettingsTest` reads and puts back only `SaveBinaryBrep` and `CompressionLevel`. No mutation-path test checks that `SaveThumbnail` comes back. The external fake test and `PreviewCopySettingsTest` cover the shared helper, so no mutant gets through today. Add to `SnapshotSaveSettingsTest`: set `SaveThumbnail=True`, run a mutation, assert `True` after; and assert the key is absent after when it was absent before.
- N2 (low, test hygiene): `tests/infc/test_preview.py:924-926` cleans up with `RemBool`/`RemInt` with no condition. A profile that held these keys before the test loses them. This disagrees with "the tests save and put back the operator's profile keys" in `build-14-1.md`. Use the put-back pattern of `SnapshotSaveSettingsTest`.
- N3 (low, Q4): the `document_save` test compares only the entry names (`.brp` and no `.bin`). It does not check the compression level of the saved file. A level-only leak would pass it, but the settings check right after it would catch the leak. To add: compare `ZipInfo.compress_size` of one shape entry in the saved file with the control copy.
- N4 (low, Q7): the `snapshot_restore` bench phase labels `contextlib.nullcontext` as "stock (ASCII BRep, level 7)". It is in fact the profile of `-u /tmp/user.cfg`, and the report does not record it. To add: write the three Document keys of that profile into the report.
- N5 (info, Q5): binary restore cannot pass the proof incorrectly for `Shape`. The proof hashes each object's `Shape` with `exportBinary` and fresh mass properties (`usecases/fingerprint.py:382-391`, `fresh=True` in `transaction.py:410,419`). A `.bin` that fails to read gives a null or other shape, so the hash does not match. Then the rollback is reported as unproven, never as proven. Shape properties other than `Shape` (`SuppressedShape`, `AddSubShape`) are not in the proof, but this was the same with ASCII snapshots, so it is not new in 14.1. To prove it in FreeCAD: plant a truncated `Pad.Shape.bin` in a snapshot and assert `rollback_proven` is not `rolled_back_via_snapshot`.
- N6 (info): re-entry check. Nothing in the save path of the reference FreeCAD source (`Gui/Document.cpp`, `Gui/Thumbnail.cpp`, `App/Document.cpp`) calls `processEvents`. So no other bridge call or `AutoSaver` timer can run while the snapshot settings are active. Its `ScopedSaveThumbnailPreference` (`App/RecoverySnapshot.cpp:38-57`) runs on the same thread, so any overlap would be nested and last-in-first-out.

## Checked and clean

- `_bracket` (`transaction.py:717-719`) and `preview_dry_run` (`preview.py:473-474`) wrap only the `saveCopy`. `document_save` (`documents.py:355,547`) is not wrapped. No other `saveCopy` in `src/`.
- The fake in `tests/external/test_snapshot_save_settings.py` matches the real interface: `GetBools()`/`GetInts()` return names (`ParameterPy.cpp:376-390, 414-428`), and Bool and Int are separate maps. It skips no check the helper depends on.
- `_SaveCopySpy` calls the real `saveCopy` and reads the real parameter group and the real zip entries, so the infc checks do not pass falsely.
- The bench `sketch_create` phase calls `sketches.sketch_create` with `run_mutation`, the same use case the MCP tool uses. It checks one timed `saveCopy` per call. The fingerprint cache uses `doc.Name` as its key, and the wrapper forwards that name, so the cache stays warm as the docstring says.

## Verdict

PASS. No high finding. No product or false-pass medium finding. Two low findings reproduced (RT-1, RT-2).
