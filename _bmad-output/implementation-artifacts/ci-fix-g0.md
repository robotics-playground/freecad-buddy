# CI fix: G0 ci-check stale verify_export_step

## Cause

CI run 48418497459 (commit 1c7298b9), job `g0-verdict`:
`FAILURE verify_export_step (stale: source hash mismatch)`.

Commit 4b8761dc changed `src/freecad_buddy/usecases/exports.py`, one of four files that
`verify_export_step` hashes (`_VALIDATOR_SOURCES` in `benchmarks/runner.py`):

```
-_3MF_OBJECT_TAG = re.compile(r'<object id="(\d+)" type="(model|surface)">')
+_3MF_OBJECT_TAG = re.compile(r'<object id="(\d+)" type="(model|surface)"(?: name="[^"]*")?>')
```

Nobody re-scored the export fault suite after that change.

## Fix

Re-scored with `benchmarks/g0/export-fault-injection/score_export_verify.py` on FreeCAD 26.3
inside the `fcb-desktop` container (private path, private HOME, removed after the run).
All three export verifiers scored; `score_export_verify.py` merged the blocks into
`benchmarks/_registry/validators.yaml`. No hash was hand-edited.

| Validator | Old sha | New sha | Score |
|---|---|---|---|
| verify_export_step | f78af8ca2797... | 42eacb7749ec... | sensitivity 1.0, false_alarm 0.0, Wilson [0.7412, 1.0], 10/10 planted + 1 control |
| verify_export_stl | f78af8ca2797... | 42eacb7749ec... | sensitivity 1.0, false_alarm 0.0, Wilson [0.7225, 1.0] |
| verify_export_3mf | f78af8ca2797... | 42eacb7749ec... | sensitivity 1.0, false_alarm 0.0, Wilson [0.7225, 1.0] |

Run id `er-2026-12-09-1`. The scorer writes one shared sha for all three blocks.

## Other validators

`runner._validator_src_hasher(name)` against the registry: `verify_shape`, `grader`,
`assertions`, `audit_references`, `fingerprint`, `run_mutation`, `verify_sketch`,
`spec_assertions` and `verify_export_step` are CURRENT. The runner has no source hasher for
`verify_export_stl`, `verify_export_3mf` and `verify_render_tone`, so `ci-check` cannot call
them stale. G0 cites only `verify_export_step` (`benchmarks/g0/gate.yaml`).

## Scorer trap (no code change)

Run `score_export_verify.py` as `__main__` under FreeCAD 26.3 and it fails with
`NameError: name 'stats' is not defined` (then `hashlib`): FreeCAD's Init scripts run in the
`__main__` namespace and drop its module-level names after `import Part`. Run it as a
non-`__main__` module with the opt-in flag instead:

```
FREECAD_BUDDY_RUN_EXPORT_SCORER=1 fcb-py -c "import runpy; runpy.run_path('benchmarks/g0/export-fault-injection/score_export_verify.py', run_name='score_export_verify')"
```

## Verified / not verified

- Verified: runner source hash equals registry sha for `verify_export_step`.
- Not verified here: full `ci-check G0` pass. It also needs the G0.4 artifact that only the
  CI `headless` leg produces; a local run reports only `G0.4 INVALID_INPUT`.
