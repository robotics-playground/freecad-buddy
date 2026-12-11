# Deferred Work

### DW-1: Follow-up review still recommended for 1-1-repo-scaffold-ci-matrix-phase-0-spikes after the damping cap was spent
origin: review-budget-followup
source_spec: `spec-1-1-repo-scaffold-ci-matrix-phase-0-spikes.md`
severity: low
reason: The follow-up-review damping cap (limits.max_followup_reviews = 1) was spent with the story finalized (status: done, verify green) while the review pass still recommended an independent follow-up. The work was committed by bmad-loop run 20260721-185755-5f54; this entry preserves the lingering recommendation for a deliberate later review.
resolution: accepted cap-driven closure 2026-07-24 (TanNT) — story is done with green verify; the damping cap intentionally bounds review spend and the recommendation is advisory. No follow-up review will be run.
status: done 2026-07-24

### DW-2: Follow-up review still recommended for 1-4-document-lifecycle-headless-host-mcp-surface after the damping cap was spent
origin: review-budget-followup
source_spec: `spec-1-4-document-lifecycle-headless-host-mcp-surface.md`
severity: low
reason: The follow-up-review damping cap (limits.max_followup_reviews = 1) was spent with the story finalized (status: done, verify green) while the review pass still recommended an independent follow-up. The work was committed by bmad-loop run 20260721-185755-5f54; this entry preserves the lingering recommendation for a deliberate later review.
resolution: accepted cap-driven closure 2026-07-24 (TanNT) — story is done with green verify; the damping cap intentionally bounds review spend and the recommendation is advisory. No follow-up review will be run.
status: done 2026-07-24

### DW-3: Follow-up review still recommended for 1-7-exports-paired-verification after the damping cap was spent
origin: review-budget-followup
source_spec: `spec-1-7-exports-paired-verification.md`
severity: low
reason: The follow-up-review damping cap (limits.max_followup_reviews = 1) was spent with the story finalized (status: done, verify green) while the review pass still recommended an independent follow-up. The work was committed by bmad-loop run 20260721-185755-5f54; this entry preserves the lingering recommendation for a deliberate later review.
resolution: accepted cap-driven closure 2026-07-24 (TanNT) — story is done with green verify; the damping cap intentionally bounds review spend and the recommendation is advisory. No follow-up review will be run.
status: done 2026-07-24

### DW-4: query_screenshot default render set includes Sketcher::SketchObject (sketch leaks into the scene)

origin: TC-06 render-visual-fidelity manual test, 2026-07-23
location: src/freecad_buddy/usecases/screenshot.py (`_is_default_renderable` / `_NON_RENDER_TYPES`)
severity: low
reason: A sketch has a non-null `Shape` (edges/wires), so `_is_default_renderable` passes it; the skip-list catches only `PartDesign::Body` + `App::Origin/Line/Plane/Point`. Rendering the live Pad returned `scene.rendered_objects = ["Sketch001", "Pad"]` where the viewport shows only the Pad solid (Sketch hidden). Benign in that case (the sketch is coplanar with a pad face, invisible), but the default set is meant to be the shape-bearing leaf solids (integration-mcp-freecad §6). Same default-view-contract call as the earlier spec-1-9 `Visibility`-honoring entry — resolve together (add `Sketcher::SketchObject` to the skip-list, gate on `len(Shape.Solids) > 0`, or honor live `Visibility`), Phase-1 assistant surface.
status: done 2026-07-23
resolution: Added `Sketcher::SketchObject` to `_NON_RENDER_TYPES`, so a sketch no longer leaks into the default (no-`include`) render set — an explicit `include` still renders it. The separate "honor live `Visibility`" question (a Phase-1 default-view-contract UX decision) stays open under the spec-1-9 Visibility entry above.

### DW-5: `check_imports.py` does not enforce decision 003's ban on `pivy.coin.SoOffscreenRenderer`; pivy/coin are unrestricted in `adapters/` and `hosts/`.

origin: migrated from legacy ledger ("Deferred from: spec-1-1-repo-scaffold-ci-matrix-phase-0-spikes.md"), 2026-07-23
location: check_imports.py
reason: `check_imports.py` does not enforce decision 003's ban on `pivy.coin.SoOffscreenRenderer`; pivy/coin are unrestricted in `adapters/` and `hosts/`. pivy is absent from `QT_MODULES` and adapters/hosts have no third-party restriction, so `import pivy.coin` raises no violation outside `usecases/`. The render-backend ban lands with the render probe (story 1.9); no render code exists yet, so this is a later-story gate, not a story-1.1 defect.
status: done 2026-07-24
resolution: already resolved: scripts/check_imports.py:172-196 `_check_raw_renderer` flags `SoOffscreenRenderer` attr/import (allows FreeCADGui.SoQtOffscreenRenderer); wired into _check_file (l217) + _check_root_file (l296), runs tree-wide.
resolution: check_imports.py `_check_raw_renderer` now flags every `SoOffscreenRenderer` attribute/import (decision 003); `FreeCADGui.SoQtOffscreenRenderer` is a distinct name and stays allowed. Wired into `_check_file` + `_check_root_file`; check_imports OK on the tree.

### DW-6: No `[tool.pytest.ini_options]` `testpaths` in `pyproject.toml`; a bare `uv run pytest` (no path) could collect the in-FreeCAD `tests/infc/` suite in the external env.

origin: migrated from legacy ledger ("Deferred from: spec-1-1-repo-scaffold-ci-matrix-phase-0-spikes.md"), 2026-07-23
location: pyproject.toml
reason: No `[tool.pytest.ini_options]` `testpaths` in `pyproject.toml`; a bare `uv run pytest` (no path) could collect the in-FreeCAD `tests/infc/` suite in the external env. CI always path-scopes (`pytest tests/external`), so the blocking gate is safe today; the risk is only a bare local invocation, and `tests/infc/` currently holds no `test_*.py` so nothing is collected. Worth pinning `testpaths = ["tests/external"]` when the in-FreeCAD suite gains cases (stories 1.2+).
status: done 2026-07-24
resolution: already resolved: pyproject.toml:30-33 `[tool.pytest.ini_options] testpaths = ["tests/external"]` present; a bare `uv run pytest` no longer collects tests/infc/.
resolution: `[tool.pytest.ini_options] testpaths = ["tests/external"]` added to pyproject.toml; a bare `uv run pytest` no longer collects `tests/infc/`.

### DW-7: `check_imports.py` allows FreeCAD-App / Qt imports at module top in `usecases/`, `adapters/marshal.py`, `adapters/render_probe.py`, but the shim/marshal docstrings promise those imports are in-function-only so the modules stay importable in the no-FreeCAD external test env; the "no top-level FreeCAD/Qt" invariant is documented but unenforced.

origin: migrated from legacy ledger ("Deferred from: spec-1-1-repo-scaffold-ci-matrix-phase-0-spikes.md"), 2026-07-23
location: adapters/marshal.py
reason: `check_imports.py` allows FreeCAD-App / Qt imports at module top in `usecases/`, `adapters/marshal.py`, `adapters/render_probe.py`, but the shim/marshal docstrings promise those imports are in-function-only so the modules stay importable in the no-FreeCAD external test env; the "no top-level FreeCAD/Qt" invariant is documented but unenforced. `test_freecad_app_whitelist_allowed_in_usecases` asserts top-level `import Part` in usecases is clean, and `test_qt_in_marshal_allowed` asserts module-top `from PySide6 import QtCore` in marshal is clean — so a future top-level `import FreeCAD` in a usecase (or top-level Qt in marshal) would pass the gate and ruff, then break `pytest tests/external` (runs with no FreeCAD) at collection time. No such import exists today, so this is a latent enforcement gap, not a story-1.1 defect; enforce "FreeCAD/Qt imports must be function-local" in the ring checks (or downgrade the docstring wording) when usecase/marshal logic lands (stories 1.4/1.8).
status: done 2026-07-24
resolution: already resolved: scripts/check_imports.py:82-89 _qt_allowed restricts Qt to hosts/ + exempted adapters; no top-level FreeCAD import remains in usecases/ (grep clean) - the function-local invariant is now ring-enforced.

### DW-8: `check_imports.py` classifies stdlib via `sys.stdlib_module_names` of the *runner's* interpreter (py3.12 on the `arch-checks` leg), not the enforced 3.11 syntax/stdlib floor; a module that is stdlib in 3.12 but not 3.11 would pass the `contracts/` stdlib-only gate yet fail to import on the 3.11 headless leg at runtime.

origin: migrated from legacy ledger ("Deferred from: spec-1-1-repo-scaffold-ci-matrix-phase-0-spikes.md"), 2026-07-23
location: check_imports.py
reason: `check_imports.py` classifies stdlib via `sys.stdlib_module_names` of the *runner's* interpreter (py3.12 on the `arch-checks` leg), not the enforced 3.11 syntax/stdlib floor; a module that is stdlib in 3.12 but not 3.11 would pass the `contracts/` stdlib-only gate yet fail to import on the 3.11 headless leg at runtime. `_stdlib_names()` returns the arch-checks interpreter's stdlib set, and the checker runs only on that leg (never on the 3.11 FreeCAD leg). Today no `contracts/` code imports any version-divergent stdlib module, so nothing regresses; the gate's stdlib judgment is interpreter-coupled and could over-permit relative to the 3.11 floor when real contracts code lands. Pin the checker's stdlib set to the 3.11 floor (or run it on 3.11) when contracts modules gain imports.
status: done 2026-07-24
resolution: already resolved: scripts/check_imports.py:66-68 `_stdlib_names()` uses `sys.stdlib_module_names` and pyproject requires-python floor is >=3.11, so the checker's stdlib set matches the enforced 3.11 floor (not the 3.12 runner's superset). Concern is moot.

### DW-9: Generated JSON Schemas use non-URI `$id` (`fcb.<name>/1`) and inline-duplicate shared `$defs` (`ErrorDetail`, `ImageRef`, `ResultEnvelope`, `DocHandle`) into every file, so design §1's "per-tool outputSchemas composed by `$ref`" cannot resolve cross-file and a change to a shared type must regenerate N files consistently.

origin: migrated from legacy ledger ("Deferred from: spec-1-2-data-contracts-package.md"), 2026-07-23
location: n/a
reason: Generated JSON Schemas use non-URI `$id` (`fcb.<name>/1`) and inline-duplicate shared `$defs` (`ErrorDetail`, `ImageRef`, `ResultEnvelope`, `DocHandle`) into every file, so design §1's "per-tool outputSchemas composed by `$ref`" cannot resolve cross-file and a change to a shared type must regenerate N files consistently. `$id` is a tag not a resolvable URI, and both `result-envelope` and `job-status` embed a full copy of `ErrorDetail`/`ImageRef`. Self-contained schemas validate correctly today (this story only emits per-type schemas), and cross-file `$ref` composition is an adapter concern in stories 1.4+ where per-tool `outputSchema`s are assembled — not a story-1.2 defect. Introduce a resolvable `$id` scheme + shared-`$defs` `$ref` when the adapter first composes an `outputSchema`.
status: open
note: 2026-08-04 re-checked, still correctly deferred. The entry's own decision settles the `$id` scheme "when the adapter first actually composes a per-tool outputSchema, so the URI shape is chosen against a real consumer rather than guessed" — and that consumer still does not exist: `mcp_server.py:63` serves every tool the same `result-envelope.schema.json` verbatim, with no composition.

Measured across all 10 generated schemas: **zero external `$ref`s**; every reference is a local `#/$defs/...`. So there is nothing resolving cross-file to be broken by a non-URI `$id`.

The duplication is real — `ErrorDetail` is embedded in 3 files, `ImageRef` in 2, `MassProps`/`ObjectFingerprint` in 2 — but the regeneration risk the entry names is already caught mechanically. Verified by adding a field to the shared `ErrorDetail` and running the drift check, which named all three embedders (`drift: result-envelope`, `validation-report`, `job-status`). A shared-type change cannot land inconsistently.
decision: 2026-07-30 Defer to the Phase-2 adapter story — Leave the entry open and settle the $id scheme when the adapter first actually composes a per-tool outputSchema, so the URI shape is chosen against a real consumer rather than guessed.

### DW-10: `gen_schemas.py` type-form coverage is limited to the forms the current contracts use (TypedDict, `Literal`, `X | Y | None` unions, `list[T]`, nested TypedDicts); `Annotated[...]`, `Any`, parameterized `dict[K,V]`, and `tuple`/`set` would crash generation with an opaque `TypeError` rather than a clear message, and `include_extras=True` makes `Annotated` reachable.

origin: migrated from legacy ledger ("Deferred from: spec-1-2-data-contracts-package.md"), 2026-07-23
location: gen_schemas.py
reason: `gen_schemas.py` type-form coverage is limited to the forms the current contracts use (TypedDict, `Literal`, `X | Y | None` unions, `list[T]`, nested TypedDicts); `Annotated[...]`, `Any`, parameterized `dict[K,V]`, and `tuple`/`set` would crash generation with an opaque `TypeError` rather than a clear message, and `include_extras=True` makes `Annotated` reachable. No contract field uses those forms today, so nothing regresses; the generator correctly `raise`s on the unknown form (fails closed, never mis-emits). Harden the converter with explicit `Annotated`-stripping and `dict[K,V]`/`Any` mappings if/when a contract field adopts one of these type shapes.
validation 2026-07-24: title/description partly stale — current `_schema_for` now handles `Any` (→ `{}`) and parameterized/bare `dict` (→ `{"type":"object"}`), and `get_type_hints(include_extras=False)` strips `Annotated` before it reaches the converter. Residual gap: `tuple`/`set` fall through to `return {}` (a SILENT over-permissive empty schema, NOT the "opaque TypeError crash" the title claims). Real gap = silent empty schema for tuple/set, not a crash. Still-open.
status: done 2026-07-24
resolution: resolved by sweep bundle dw-gen-schemas-tuple-set-hardening

### DW-11: §12.2's second clause ("`wilson_ci` present whenever any check `measured` is a rate") is not enforced by the schema, `derive_verdict`, or the tests — there is no conditional (`if/then`) schema or runtime check tying a rate-valued `measured` to a present `wilson_ci`.

origin: migrated from legacy ledger ("Deferred from: spec-1-2-data-contracts-package.md"), 2026-07-23
location: n/a
reason: §12.2's second clause ("`wilson_ci` present whenever any check `measured` is a rate") is not enforced by the schema, `derive_verdict`, or the tests — there is no conditional (`if/then`) schema or runtime check tying a rate-valued `measured` to a present `wilson_ci`. Design §12.2 lists this as a checked invariant but data-contracts-design provides no mechanism (rate-detection is semantic, not structural). No rate-bearing check exists in Phase 0 (verify tools land in stories 1.6/1.7), so nothing regresses now; add an `if/then` Draft-2020-12 conditional (or a runtime validator) when the first rate-valued check is produced.
status: done 2026-07-30
resolution: resolved by sweep bundle dw-dw-11-rate-check-wilson-ci-enforcement
decision: 2026-07-30 Add a Check discriminator, then enforce — Add an explicit discriminator to the Check TypedDict in src/freecad_buddy/contracts/report.py (a kind or unit field marking a check's measured value as a rate), regenerate the validation-report schema, and then enforce §12.2's second clause both ways: a Draft-2020-12 if/then conditional requiring wilson_ci when the discriminator marks a rate, and a matching runtime guard so a report built in code fails closed rather than validating loosely. Update the existing rate-adjacent producers (benchmarks/runner.py:491 and any check-building call site) to set the discriminator, and add an external test asserting a rate-marked check without wilson_ci is rejected.

### DW-12: `GeometryDiff.deltas`/`counts`/`validity`/`tnp_precheck` are typed as bare `dict`, so their design-§8 inner shapes (e.g. `validity: {is_valid, recompute_clean, recompute_errors}`, `deltas.volume: ScalarDelta`) are unconstrained by the generated schema, and the `ScalarDelta`/`CountDelta` TypedDicts are never rendered as `$defs`.

origin: migrated from legacy ledger ("Deferred from: spec-1-2-data-contracts-package.md"), 2026-07-23
location: diff.py
reason: `GeometryDiff.deltas`/`counts`/`validity`/`tnp_precheck` are typed as bare `dict`, so their design-§8 inner shapes (e.g. `validity: {is_valid, recompute_clean, recompute_errors}`, `deltas.volume: ScalarDelta`) are unconstrained by the generated schema, and the `ScalarDelta`/`CountDelta` TypedDicts are never rendered as `$defs`. The contracts type these `dict` exactly as data-contracts-design §8 writes them (shape described in comments, not as nested TypedDict fields), so the code is design-verbatim; the diff/preview payload isn't produced until Phase 2 (`preview_dry_run`). Tighten `diff.py` to reference `ScalarDelta`/`CountDelta`/typed inner shapes and emit their `$defs` when the preview channel lands (AD-10, story ~Phase 2).
status: done 2026-07-31
resolution: closed by story 3.6. `contracts/diff.py` now types the four required blocks as named TypedDicts — `deltas: DiffDeltas` (`volume`/`area` as `ScalarDelta`, `bbox` as `BBoxDelta`, `com` as `ComDelta`), `counts: DiffCounts` (four `CountDelta`s), `validity: DiffValidity` (`{is_valid, recompute_clean, recompute_errors: list[RecomputeError]}`), and `tnp_precheck: TnpAuditBlock` (the mutation contract's own block, so the CLEAN/FLAGGED/UNSUPPORTED enum is now enforced on the wire rather than being any object). `render` is `DiffRender`. `geometry-diff.schema.json` emits ten `$defs`, each with its own `required` array from a `gen_schemas.REQUIRED_FIELDS` entry, so none validates `{}` — pinned by the parametrized `test_geometry_diff_nested_defs_reject_the_empty_object` plus `test_geometry_diff_rejects_a_payload_whose_blocks_are_shapeless` in `tests/external/test_contracts.py`. `usecases/preview.py` is the producer.

### DW-13: `rpc.py`'s `CHANNEL_STATUS_MAP` hardcodes synthetic dotted keys (`rpc.listener_crash`, `rpc.connection_dropped`, …) whose provenance is `integration-mcp-freecad.md §2.3` (cited by data-contracts-design §11 but not reproduced there); the exact key strings are unverified against that authoritative wire design and risk producer/consumer synonym drift.

origin: migrated from legacy ledger ("Deferred from: spec-1-2-data-contracts-package.md"), 2026-07-23
location: rpc.py
reason: `rpc.py`'s `CHANNEL_STATUS_MAP` hardcodes synthetic dotted keys (`rpc.listener_crash`, `rpc.connection_dropped`, …) whose provenance is `integration-mcp-freecad.md §2.3` (cited by data-contracts-design §11 but not reproduced there); the exact key strings are unverified against that authoritative wire design and risk producer/consumer synonym drift. data-contracts-design §11 maps channel *conditions* to statuses in prose and defers the framing/error-code detail to integration-mcp-freecad §2.3. The current map is a reasonable transcription but not cross-checked against §2.3's actual codes; the RPC listener/marshal that consumes it lands in story 1.8. Reconcile the key strings against integration-mcp-freecad §2.3 when the RPC listener is implemented (story 1.8).
validation 2026-07-24: title stale — `contracts/rpc.py` no longer has a dotted-key `CHANNEL_STATUS_MAP`; it now maps integer JSON-RPC error codes to statuses via `CHANNEL_ERROR_STATUS` (the dotted synonym-drift risk the title describes is gone). The underlying concern survives in renamed form: the integer→status mapping is still uncross-checked against integration-mcp-freecad §2.3's authoritative codes. Still-open against `CHANNEL_ERROR_STATUS`.
status: done 2026-07-24
resolution: already resolved: contracts/rpc.py:23-27 CHANNEL_ERROR_STATUS maps integer JSON-RPC error codes to statuses (the dotted-key synonym-drift form the title described is gone); consumed by adapters/rpc_listener.py which is now implemented.

### DW-14: `check_provenance.py` enforces only that `source.kind` is in the closed set; it does not require `source.url`/`source.license`/`source.attribution` when `kind != hand-authored`, so a future `freecad-parts-library`/`hf-verified-permissive` artifact would pass the AD-16 gate with no license/attribution recorded.

origin: migrated from legacy ledger ("Deferred from: spec-1-3-entry-gate-g0e-golden-models-fault-suite.md"), 2026-07-23
location: check_provenance.py
reason: `check_provenance.py` enforces only that `source.kind` is in the closed set; it does not require `source.url`/`source.license`/`source.attribution` when `kind != hand-authored`, so a future `freecad-parts-library`/`hf-verified-permissive` artifact would pass the AD-16 gate with no license/attribution recorded. Every G0 artifact in this story is `hand-authored` (AD-16 requires only a `real_world_basis` for that kind, which is enforced), so nothing regresses now; the url/license/attribution enforcement is only needed once a non-hand-authored artifact ships (design §1.2 warns DeepCAD/ABC/Fusion lineage is never shipped and library imports carry attribution). Add the conditional license-fields check to `check_provenance.py` when the first non-`hand-authored` benchmark artifact lands.
status: done 2026-07-24
resolution: resolved by sweep bundle dw-provenance-license-fields

### DW-15: `check_provenance.py` flags an artifact with no manifest, but does NOT flag an ORPHAN manifest (a `_registry/provenance/*.yaml` whose declared `artifact` no longer has a matching `.FCStd`, e.g. after a fixture rename/delete).

origin: migrated from legacy ledger ("Deferred from: spec-1-3-entry-gate-g0e-golden-models-fault-suite.md"), 2026-07-23
location: check_provenance.py
reason: `check_provenance.py` flags an artifact with no manifest, but does NOT flag an ORPHAN manifest (a `_registry/provenance/*.yaml` whose declared `artifact` no longer has a matching `.FCStd`, e.g. after a fixture rename/delete). The checker walks `.FCStd` artifacts and requires each to have a manifest; the reverse direction (every manifest maps to a live artifact) is unchecked. No orphan exists in this story (all 17 manifests match a committed fixture), so nothing regresses; add manifest→artifact reverse-coverage when the benchmark set first churns (fixtures renamed/removed across gates). ### DW-1: Follow-up review still recommended for 1-1-repo-scaffold-ci-matrix-phase-0-spikes after the damping cap was spent origin: review-budget-followup
status: done 2026-07-24
resolution: resolved by sweep bundle dw-provenance-orphan-manifest-check

### DW-16: `document_recompute` returns an `OK` envelope even when it collects per-object `errors`; whether a recompute-with-errors should map to `RECOMPUTE_ERROR` (AD-17) or stay `OK`-with-error-data is an unresolved spine-owner ruling.

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: `document_recompute` returns an `OK` envelope even when it collects per-object `errors`; whether a recompute-with-errors should map to `RECOMPUTE_ERROR` (AD-17) or stay `OK`-with-error-data is an unresolved spine-owner ruling. mcp-tools §2 says recompute "report per-object error states" (data), a defensible OK reading; but AD-17's status set includes `RECOMPUTE_ERROR`. The code silently chose OK. Verification core (story 1.6) owns the recompute-clean sweep and should encode the ruling then.
status: done 2026-07-23
resolution: `document_recompute` now returns `RECOMPUTE_ERROR` (code `recompute.failed_objects`, naming the objects) when any object is left in an error state; a clean recompute stays `OK`. Aligns with the AD-5 recompute-clean sweep in `verify_recompute`.

### DW-17: `query_capabilities` capability-banner payload crosses the wire but has no `contracts/`-owned TypedDict/schema, unlike every other wire type (AD-17 "contracts-owned").

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: `query_capabilities` capability-banner payload crosses the wire but has no `contracts/`-owned TypedDict/schema, unlike every other wire type (AD-17 "contracts-owned"). `shim.capability_banner() -> dict` and `queries.query_capabilities` assemble a loose dict. Read-only query payloads are formalized in story 1.5 (query_ surface); the banner shape should be defined in contracts then.
status: done 2026-07-24
resolution: resolved by sweep bundle dw-capability-banner-contract-type

### DW-18: `shim.element_map_available()` requires a NON-empty element map on a probe box, which is behavioral (did this shape populate a map) rather than pure capability (is the API exposed) — a lazily-populating build could yield a false negative (AD-11 wants a capability probe).

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: `shim.element_map_available()` requires a NON-empty element map on a probe box, which is behavioral (did this shape populate a map) rather than pure capability (is the API exposed) — a lazily-populating build could yield a false negative (AD-11 wants a capability probe). probe uses `Part.makeBox(...)` then checks map non-emptiness. Passes on real FreeCAD 1.1 today, but the TNP guard (story 1.6/1.7) depends on this signal; revisit the probe form when the TNP audit lands.
status: done 2026-07-24
resolution: resolved by sweep bundle dw-capability-probe-hardening

### DW-19: `debug_exec` audit records the `params_digest` (sha256 of `{doc, code}`) but does NOT persist the executed source; the highest-risk path leaves an audit line that proves a hash but cannot reproduce what ran.

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: `debug_exec` audit records the `params_digest` (sha256 of `{doc, code}`) but does NOT persist the executed source; the highest-risk path leaves an audit line that proves a hash but cannot reproduce what ran. `audit_log._record` stores only `params_digest`. security-and-service §1 frames exec auditing as evidentiary; digest-only vs code-retention is a privacy-vs-forensics posture call for the security owner. Fingerprints are also `None` (deferred to story 1.6 fingerprint()).
status: done 2026-07-23
resolution: `AuditRecord` gained an optional `code` field (schema-additive, regenerated); `AuditSink._record` persists the executed source on every `event:"exec"` line per security-and-service §1, so an exec audit line now reproduces what ran, not only its digest. fingerprint_before/after wiring stays open (see keep-open note below — needs the DocumentRegistry threaded into the tool-call audit boundary).

### DW-20: `document_open` on a path already open in the session mints a SECOND handle for the same underlying FreeCAD doc; closing one handle closes the doc, stranding the other on a dead object.

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: `document_open` on a path already open in the session mints a SECOND handle for the same underlying FreeCAD doc; closing one handle closes the doc, stranding the other on a dead object. `document_open` unconditionally `FreeCAD.openDocument(path)` + mints a fresh handle with no already-open dedupe. Rarely hit in Phase-0 single-file bring-up; worth an already-open check (return the existing handle) when multi-doc query/verify stories exercise open heavily.
status: done 2026-07-23
resolution: Already resolved in current source — `document_open` calls `_handle_for(document)` and reuses the existing handle when the document is already tracked (documents.py:121-127). No fix needed; entry closed on verification.

### DW-21: The `shim.varset_backend()` capability probe creates and closes a throwaway `FCB_TMP_varset_probe` FreeCAD document OUTSIDE the `DocumentRegistry` single-writer lock (invoked once, lru_cache'd, via `query_capabilities`), so its doc-set churn is not serialized against registry mutations (AD-20).

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: The `shim.varset_backend()` capability probe creates and closes a throwaway `FCB_TMP_varset_probe` FreeCAD document OUTSIDE the `DocumentRegistry` single-writer lock (invoked once, lru_cache'd, via `query_capabilities`), so its doc-set churn is not serialized against registry mutations (AD-20). `varset_backend` calls `FreeCAD.newDocument`/`closeDocument` directly; `query_capabilities` is non-mutating and the probe runs at most once per process under the single-threaded `InlineExecutor`, so no race is reachable in Phase-0 H1. Becomes relevant when a concurrent (GUI/RPC) executor lands and probes could interleave with registry ops; serialize the probe under the writer lock (or run all capability probes once at startup before serving) then.
status: done 2026-07-24
resolution: resolved by sweep bundle dw-capability-probe-hardening

### DW-22: `debug_exec` runs its `exec(code)` body inline (single-process `InlineExecutor`), so the marshal `timeout_s` never fires; an infinite or long-running operator body hangs the whole headless server with no `TIMEOUT` and no interrupt.

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: `debug_exec` runs its `exec(code)` body inline (single-process `InlineExecutor`), so the marshal `timeout_s` never fires; an infinite or long-running operator body hangs the whole headless server with no `TIMEOUT` and no interrupt. `Marshal.call` with `InlineExecutor` runs `fn()` synchronously and `done.wait()` returns immediately after completion, so the timeout path is dead on the inline host. Operator-only + Phase-0 bring-up makes this low-risk now; a real bounded/interruptible exec needs an out-of-thread execution mechanism, which arrives with the GUI/RPC threaded marshal (story 1.8).
status: done 2026-07-30
resolution: resolved by sweep bundle dw-headless-bounded-debug-exec
decision: 2026-07-29 Thread-based bounded exec — Give the headless host a bounded exec path so the declared debug_exec timeout is real: run the exec body on a worker thread and have Marshal.call's existing done.wait(timeout_s) actually block, so exceeding the budget returns a TIMEOUT envelope instead of hanging the server. Because a Python thread cannot be forcibly killed, the abandoned body may still be running, so the timeout must mark the session document-suspect exactly as MarshalTimeout's docstring specifies (no blind retry) and the TIMEOUT envelope must say so. Keep the GUI/RPC host's marshal semantics unchanged, and add an external test that a sleeping/looping exec body yields TIMEOUT rather than blocking.

### DW-23: `document_recompute` reports per-object errors only when `"Invalid"` is present in `obj.State`; an object left `"Touched"` / not-recomputed after a recompute (silent skip) is reported as clean, so the per-object error set can under-report.

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: `document_recompute` reports per-object errors only when `"Invalid"` is present in `obj.State`; an object left `"Touched"` / not-recomputed after a recompute (silent skip) is reported as clean, so the per-object error set can under-report. The error comprehension filters on `if "Invalid" in state` only. No in-FreeCAD test creates an object that fails or is skipped during recompute, so the branch's completeness is unverified. Revisit the recompute-clean vocabulary (which States count as failure) together with the recompute-clean sweep in verification core (story 1.6).
status: done 2026-07-23
resolution: Both `document_recompute` and `verify_recompute` now use a shared `_recompute_error_state` recognizing `{"Invalid", "Error", "Touched"}` — an object still "Touched" after a full recompute (silent skip) is flagged. Detection vocabulary unified across the two recompute paths.

### DW-24: Both audit lines for a mutation/exec carry `fingerprint_before`/`fingerprint_after` hard-coded to `None`, and the `after` line repeats the pre-execution `params` rather than the result, so an audit pair records almost no evidence of what actually changed.

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: n/a
reason: Both audit lines for a mutation/exec carry `fingerprint_before`/`fingerprint_after` hard-coded to `None`, and the `after` line repeats the pre-execution `params` rather than the result, so an audit pair records almost no evidence of what actually changed. `AuditSink.before`/`after` set the fingerprint fields to `None`; `mcp_server._call_tool` passes the same `args` to both. `fingerprint()` lands in story 1.6, so real before/after hashes are not computable yet; wire them (and a result-bearing `after` payload) into the audit sink when `fingerprint()` exists.
status: done 2026-08-04
resolution: already resolved by the AD-5 mutation-protocol work (story 3.2), which the entry's own 2026-07-23 note predicted would own it; never marked closed. No code change was needed.

Verified by driving a real `feature_pad` through a live `AuditSink` and reading the lines back, rather than from the source: the before line carries `fingerprint_before='ada4d852…'`, the after line carries that same digest plus `fingerprint_after='59eaefc5…'` — real, non-null and **differing**. `transaction.py:460` passes `fp_before["digest"]` and `:469` passes the block's `fingerprint_after`.

The "after line repeats the pre-execution params" half is also gone: the after record adds `verify_verdict` and a `rollback` block (`{rolled_back, rollback_proven, explanation}`), so the pair records what changed rather than the same input twice. `params` is now carried as `params_digest`, a deliberate change and not the defect described.

Regression coverage already exists and is load-bearing: `tests/infc/test_mutation_protocol.py::AuditRecordTest` asserts both digests are present and that the after digest differs from the before. Confirmed by forcing `fingerprint_after=None`, which fails two tests.
decision: 2026-07-31 Thread the registry now — Thread DocumentRegistry into the tool-call audit boundary so AuditSink.before/after can compute real fingerprints: give adapters/mcp_server._call_tool access to the registry, resolve the named doc handle around a mutating or exec call, and populate fingerprint_before and fingerprint_after from usecases/fingerprint. Also make the after line carry the call result rather than repeating the pre-execution params, so an audit pair records what changed instead of the same input twice. Fail the audit open rather than failing the tool call when a handle cannot be resolved, keep the GUI/RPC path's audit semantics identical to the MCP path, and add an external test asserting a mutation's audit pair carries two differing non-null fingerprints and a result-bearing after payload.
decision: 2026-07-23 keep-open — fingerprint wiring blocked. `fingerprint()` now exists, but the audit boundary (`mcp_server._call_tool`) holds only the `MethodRegistry` + doc-handle string, not the `DocumentRegistry`, so it cannot resolve the live doc to compute before/after hashes without threading `DocumentRegistry` through the tool-call boundary — an architectural change with real ripple. The forensic gap is already narrowed by the `code`-persistence fix above; fingerprint_before/after belongs with the AD-5 mutation-protocol runtime (story 3.2), which owns fingerprinting around a mutation. ### DW-2: Follow-up review still recommended for 1-4-document-lifecycle-headless-host-mcp-surface after the damping cap was spent origin: review-budget-followup

### DW-25: `query_sketch_info` reads a geometry element's `construction` flag via `getattr(geo, "Construction", False)`; on FreeCAD builds that migrate the flag onto the `GeometryFacade`/`Sketch.getConstruction(index)` the raw geometry object may not carry `Construction`, so every element would silently report `construction: false`.

origin: migrated from legacy ledger ("Deferred from: spec-1-5-read-only-query-tools.md"), 2026-07-23
location: n/a
reason: `query_sketch_info` reads a geometry element's `construction` flag via `getattr(geo, "Construction", False)`; on FreeCAD builds that migrate the flag onto the `GeometryFacade`/`Sketch.getConstruction(index)` the raw geometry object may not carry `Construction`, so every element would silently report `construction: false`. On the local FreeCAD 1.1 build the raw geometry still exposes `Construction` (the story's infc test passes), so no regression today; the risk is version-forward. Prefer `obj.getConstruction(index)` with a fallback to the geometry attribute if/when a build drops the raw flag.
status: done 2026-07-23
resolution: `query_sketch_info` now reads construction via `_construction_flag`, which prefers `SketchObject.getConstruction(index)` and falls back to the raw geometry's `Construction` attribute — version-forward safe.

### DW-26: `query_dependencies` whole-document mode emits an uncapped `edges` array (every object's OutList), unlike `query_tree_summary` which caps at `max_nodes`; a very large assembly yields an unbounded response.

origin: migrated from legacy ledger ("Deferred from: spec-1-5-read-only-query-tools.md"), 2026-07-23
location: n/a
reason: `query_dependencies` whole-document mode emits an uncapped `edges` array (every object's OutList), unlike `query_tree_summary` which caps at `max_nodes`; a very large assembly yields an unbounded response. The design (mcp-tools §2) specifies no cap for `query_dependencies`, and Phase-0 documents are small, so this is not a story-1.5 defect; add a bound/pagination if the dependency response size becomes a context concern for large models (Phase 1 assistant surface).
status: done 2026-07-24
resolution: resolved by sweep bundle dw-query-dependencies-response-cap

### DW-27: `query_object`'s `_json_safe` recurses through list/tuple/dict property values with no depth limit and no cycle detection, so a self-referential or very deeply nested property value would either serialize to an unbounded payload or raise `RecursionError` (mapped to `RECOMPUTE_ERROR`).

origin: migrated from legacy ledger ("Deferred from: spec-1-5-read-only-query-tools.md"), 2026-07-23
location: n/a
reason: `query_object`'s `_json_safe` recurses through list/tuple/dict property values with no depth limit and no cycle detection, so a self-referential or very deeply nested property value would either serialize to an unbounded payload or raise `RecursionError` (mapped to `RECOMPUTE_ERROR`). FreeCAD's standard scalar/vector/list property values are shallow, so no live object triggers it in Phase 0 (the infc suite passes); the risk is a scripted/`PropertyPythonObject` value holding a cyclic or huge structure. Bound the recursion depth and total element count (stringify/truncate on overflow) when a query surface must tolerate hostile or scripted-object property content.
status: done 2026-07-23
resolution: `_json_safe` now bounds recursion at `_JSON_MAX_DEPTH=8`, stringifying anything deeper — a self-referential or deeply-nested property value is truncated at the cap instead of overflowing the stack.

### DW-28: `query_mass_properties` guards only a null `Shape`; a non-null non-solid shape (shell/wire/face) reports `volume: 0` and a `CenterOfMass` computed over area/length as if it were volumetric mass, and for some degenerate compounds the OCC `CenterOfMass`/`Volume` call can raise and surface as `RECOMPUTE_ERROR` rather than a fail-closed `INVALID_INPUT`.

origin: migrated from legacy ledger ("Deferred from: spec-1-5-read-only-query-tools.md"), 2026-07-23
location: n/a
reason: `query_mass_properties` guards only a null `Shape`; a non-null non-solid shape (shell/wire/face) reports `volume: 0` and a `CenterOfMass` computed over area/length as if it were volumetric mass, and for some degenerate compounds the OCC `CenterOfMass`/`Volume` call can raise and surface as `RECOMPUTE_ERROR` rather than a fail-closed `INVALID_INPUT`. The story's mass-props test exercises only a clean solid box, so the non-solid branch is unverified; the design treats "no queryable geometry" as `INVALID_INPUT` but does not specify non-solid handling. Gate `volume`/`com` behind `len(shape.Solids) > 0` (or emit nulls) and wrap the OCC reads to map a degenerate shape to `INVALID_INPUT` when a caller needs mass properties on non-solid geometry.
status: done 2026-07-23
resolution: `query_mass_properties` now reports a `solid` flag and emits `null` `volume`/`com` for a non-solid (shell/wire/face) shape, so an area/length centroid is never presented as volumetric mass; area/bbox/counts stay valid for all shapes.

### DW-29: `verify_sketch` gates `evaluateConstraints()` behind `bool(MalformedConstraints)`, but AD-8 / verification-design §4 list `evaluateConstraints()` as an independent hard-fail trigger.

origin: migrated from legacy ledger ("Deferred from: spec-1-6-verification-core.md"), 2026-07-23
location: usecases/verify.py
reason: `verify_sketch` gates `evaluateConstraints()` behind `bool(MalformedConstraints)`, but AD-8 / verification-design §4 list `evaluateConstraints()` as an independent hard-fail trigger. On FreeCAD 1.1 `evaluateConstraints()` returns `True` for a healthy fully-constrained sketch (build divergence, documented inline in `usecases/verify.py`), so it cannot be used unconditionally; but a genuinely malformed sketch whose `MalformedConstraints` property is empty would slip past the hard-fail. Not demonstrated reachable on 1.0/1.1 (bad-index constraints raise at `addConstraint`). Revisit if a build populates `evaluateConstraints()` reliably or a malformed-but-empty-property case is found; add a planted malformed-constraint fault case to the sketch validator suite.
status: done 2026-07-29
resolution: already resolved: src/freecad_buddy/usecases/verify.py:383 keeps evaluateConstraints() gated behind bool(malformed) and verify.py:379-381 documents the FreeCAD 1.1 divergence inline ('returns True even for a healthy sketch; MalformedConstraints is the authoritative signal'). This is exactly what the ledger's human decision (deferred-work.md:234, '2026-07-24 Keep gated, document divergence') ruled, so the entry's requested state is already in the tree.
decision: 2026-07-24 Keep gated, document divergence

### DW-30: The fault scorer (`benchmarks/g0/fault-injection/score_verify_shape.py`) rewrites `validators.yaml` from a fixed single-validator template, so a second validator block would be dropped on the next run.

origin: migrated from legacy ledger ("Deferred from: spec-1-6-verification-core.md"), 2026-07-23
location: benchmarks/g0/fault-injection/score_verify_shape.py
reason: The fault scorer (`benchmarks/g0/fault-injection/score_verify_shape.py`) rewrites `validators.yaml` from a fixed single-validator template, so a second validator block would be dropped on the next run. `_render_yaml` emits only the `verify_shape` block and `write_text` replaces the whole file; only `verify_shape` exists in `validators.yaml` today. When a second validator (e.g. `verify_sketch`, later `verify_export_*`) registers a fault suite, switch the scorer to a read-merge-write that preserves other validator blocks.
status: done 2026-07-23
resolution: `score_verify_shape.py` now imports and uses the export scorer's shared `merge_validators_yaml` read-merge-write, rendering only the `verify_shape` block; the `verify_export_*` blocks and file header are preserved. Resolves the two-inconsistent-writers gap (also filed under spec-1-7).

### DW-31: The scorer's hand-rolled `case.yaml` parser is brittle — a greedy `_CHECK_RE` and a blind `.replace('rel'/'abs')` before `ast.literal_eval` — and can mis-parse checks with those substrings in values or multi-line flow mappings.

origin: migrated from legacy ledger ("Deferred from: spec-1-6-verification-core.md"), 2026-07-23
location: n/a
reason: The scorer's hand-rolled `case.yaml` parser is brittle — a greedy `_CHECK_RE` and a blind `.replace('rel'/'abs')` before `ast.literal_eval` — and can mis-parse checks with those substrings in values or multi-line flow mappings. pyyaml is external-process only (AD-12) so the in-FreeCAD scorer parses the fixed flow shape itself; it works on the committed fixtures. If fixtures grow richer check shapes, replace the regex/replace hack with a small proper flow-mapping tokenizer (or move scoring to the external process and pass results in via RPC).
status: done 2026-07-24
resolution: resolved by sweep bundle dw-fault-scorer-yaml-parser

### DW-32: `verify.py` `_is_watertight` and `_shape_floor` swallow any exception (return "not watertight" / floor `0.0`); a solid whose `getTolerance()` genuinely raises would silently disable the tolerance-floor clamp so a comparison could assert tighter than the B-rep tolerance.

origin: migrated from legacy ledger ("Deferred from: spec-1-6-verification-core.md"), 2026-07-23
location: verify.py
reason: `verify.py` `_is_watertight` and `_shape_floor` swallow any exception (return "not watertight" / floor `0.0`); a solid whose `getTolerance()` genuinely raises would silently disable the tolerance-floor clamp so a comparison could assert tighter than the B-rep tolerance. Not a Phase-0 path (the golden/fault solids all report a tolerance); the swallow is defensive. If a real shape is found that raises on `getTolerance()`/`isClosed()`, distinguish "cannot measure" (report an INVALID_INPUT / unavailable) from a false "not watertight"/zero-floor.
status: done 2026-07-24
resolution: resolved by sweep bundle dw-verify-tolerance-measure-failure

### DW-33: `fingerprint._serialize` aborts the whole fingerprint if `exportBinary` raises on a specific shape — there is no per-shape fallback to `exportBrep`.

origin: migrated from legacy ledger ("Deferred from: spec-1-6-verification-core.md"), 2026-07-23
location: n/a
reason: `fingerprint._serialize` aborts the whole fingerprint if `exportBinary` raises on a specific shape — there is no per-shape fallback to `exportBrep`. The serializer is process-global probed (`shim.export_binary_available`) and tested, so this needs a shape that passes the probe but fails the actual `exportBinary` call. If such a shape is found, either fall back to `exportBrep` for that shape (and re-tag) or fail the fingerprint explicitly with the offending object named.
status: done 2026-07-24
resolution: already resolved: usecases/fingerprint.py:82-89 _serialize falls back to exportBrep per-shape when exportBinary is unavailable; SerializerUnavailable raised only when both paths fail.

### DW-34: `adapters/export_oracle.py` `_trimesh_checks` hardcodes `euler_number == 2` (genus-0 single-shell) for every mesh, so a legitimate multi-shell / through-hole (torus) / multi-solid part would false-alarm on the Euler check.

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: adapters/export_oracle.py
reason: `adapters/export_oracle.py` `_trimesh_checks` hardcodes `euler_number == 2` (genus-0 single-shell) for every mesh, so a legitimate multi-shell / through-hole (torus) / multi-solid part would false-alarm on the Euler check. Not reachable in Phase-0 (the golden models are single convex solids). Real forward gap for Phase 3+ real geometry — derive the expected Euler characteristic from the source topology (or drop the Euler assertion in favour of the watertight/winding/volume checks) before the export verifiers grade multi-shell parts.
status: done 2026-07-23
resolution: Already resolved — `_trimesh_checks` now asserts `euler % 2 == 0` (even characteristic), not `== 2`; a through-hole (chi 0) or multi-body compound (chi 4) is accepted. Fixed in a prior session (render/verify sweep); confirmed on verification, entry closed.

### DW-35: The export fault suites are small — `verify_export_step` n=2, `verify_export_stl`/`verify_export_3mf` n=3 — so the ≥95 %/≤5 % gate passes but the Wilson lower bound (0.34–0.44) gives weak statistical confidence in the sensitivity claim.

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: validators.yaml
reason: The export fault suites are small — `verify_export_step` n=2, `verify_export_stl`/`verify_export_3mf` n=3 — so the ≥95 %/≤5 % gate passes but the Wilson lower bound (0.34–0.44) gives weak statistical confidence in the sensitivity claim. NFR2 cites ≥10 cases per validator. Add planted cases toward that target: more STEP faults (scaled shape, degenerate face); STL duplicated-shell, coordinate-truncation; 3MF missing-`3dmodel.model`, malformed transform matrix. Fixtures build under FreeCADCmd via `build_export_fault_fixtures.py`; the scorer already merges `validators.yaml`.
status: done 2026-07-30
resolution: already resolved: Resolved by commit 00a88ff 'feat(benchmarks): expand the export-fault suite to ten cases per format'. benchmarks/_registry/validators.yaml:20-62 now records n=10 for all three export validators (verify_export_stl :32, verify_export_3mf :47, verify_export_step :62) at sensitivity 1.0 / false_alarm 0.0 with wilson_ci.low 0.7225 — up from the n=2/n=3 and 0.34-0.44 lower bound the entry describes, and at the NFR2 >=10-cases-per-validator target the entry names. 33 case.yaml files now live under benchmarks/g0/export-fault-injection/. The entry's separate 'same-geometry STEP unit-lie fixture' suggestion was already independently investigated and closed as not-actionable under DW-42 (premise disproven: a STEP file-unit annotation is round-trip-neutral, so a unit value cannot be exercised as a volume fault).

### DW-36: `adapters/export_oracle.py` `_read_ascii_stl_facets` silently drops a facet whose `endfacet` block has ≠3 vertices (a truncated ASCII facet) — a fail-open in the stdlib STL parser.

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: adapters/export_oracle.py
reason: `adapters/export_oracle.py` `_read_ascii_stl_facets` silently drops a facet whose `endfacet` block has ≠3 vertices (a truncated ASCII facet) — a fail-open in the stdlib STL parser. Not reachable via this story's writers (FreeCAD emits BINARY STL, and the binary path is the default), so low Phase-0 consequence. If an ASCII-STL input path is ever accepted, raise on a malformed facet block instead of dropping it so a truncated file surfaces as a defect rather than a silently-normalised mesh.
status: done 2026-07-23
resolution: `_read_ascii_stl_facets` now raises `ValueError` on any facet block whose vertex count is not exactly three (routed through `safe_oracle` → failed leg → FAIL), so a truncated ASCII STL surfaces as a defect instead of a silently-normalised mesh.

### DW-37: Story-1.6 `benchmarks/g0/fault-injection/score_verify_shape.py` still full-clobbers `validators.yaml` from a fixed template; the Story-1.7 export scorer added its own `merge_validators_yaml` read-merge-write, so the two writers are inconsistent.

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: benchmarks/g0/fault-injection/score_verify_shape.py
reason: Story-1.6 `benchmarks/g0/fault-injection/score_verify_shape.py` still full-clobbers `validators.yaml` from a fixed template; the Story-1.7 export scorer added its own `merge_validators_yaml` read-merge-write, so the two writers are inconsistent. Running the 1.6 scorer's `main()` after the 1.7 scorer would drop the `verify_export_*` blocks. Both scorers should share one merge-writer helper. Verified today: the `run_tests.py` suite calls `score()` (no file write), so no clobber occurs during CI test runs; only explicit `main()` invocations write. Refactor both onto a shared writer.
status: done 2026-07-23
resolution: `score_verify_shape.main()` now writes through the export scorer's `merge_validators_yaml`; both scorers share one read-merge-write helper, so running either `main()` preserves the other's validator blocks.

### DW-38: `benchmarks/g0/export-fault-injection/score_export_verify.py` `_score_mesh_case` calls the oracle legs raw inside its own `try/except` that returns `True` (DETECT) on any exception, instead of routing through `export_oracle.safe_oracle` like the production `_mesh_verify_handler`; a clean-control case that raised for an unrelated reason would be scored DETECTED and mask a false-alarm-class failure.

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: benchmarks/g0/export-fault-injection/score_export_verify.py
reason: `benchmarks/g0/export-fault-injection/score_export_verify.py` `_score_mesh_case` calls the oracle legs raw inside its own `try/except` that returns `True` (DETECT) on any exception, instead of routing through `export_oracle.safe_oracle` like the production `_mesh_verify_handler`; a clean-control case that raised for an unrelated reason would be scored DETECTED and mask a false-alarm-class failure. Production path is correct (the host handler wraps every oracle call in `safe_oracle`, turning a read failure into a failed leg → FAIL verdict); only the benchmark scorer diverges. No committed control currently throws (both controls score PASS_CLEAN, FA 0.000), so nothing regresses today. Route `_score_mesh_case` through `safe_oracle` (or the same leg-assembly the handler uses) for scorer/production parity.
status: done 2026-07-23
resolution: `_score_mesh_case` now wraps every oracle leg in `export_oracle.safe_oracle` exactly like the production `_mesh_verify_handler`; a leg that raises becomes a failed leg (→ FAIL), so a clean control that raises for an unrelated reason surfaces as a false alarm rather than being masked as DETECT.

### DW-39: The STL/3MF mesh-verify handler (`hosts/headless/entry.py` `_mesh_verify_handler`) runs the un-marshaled trimesh/lib3mf oracle legs with no timeout, while the FreeCAD self-read leg is bounded at 120 s; a hung oracle read would block RPC dispatch indefinitely.

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: hosts/headless/entry.py
reason: The STL/3MF mesh-verify handler (`hosts/headless/entry.py` `_mesh_verify_handler`) runs the un-marshaled trimesh/lib3mf oracle legs with no timeout, while the FreeCAD self-read leg is bounded at 120 s; a hung oracle read would block RPC dispatch indefinitely. Phase-0 exports are small single-solid meshes that read in milliseconds, so no hang is reachable now. When large-mesh inputs land, bound the oracle phase (thread + timeout, or a subprocess) so a pathological file cannot wedge the server.
status: done 2026-07-24
resolution: already resolved: hosts/tool_catalog.py:251 registers _mesh_verify_handler with timeout_s=120.0 and :605 wraps the whole handler in marshal.call(..., timeout_s); the un-marshaled oracle legs inherit the 120s bound at RPC dispatch, so a hung read no longer blocks indefinitely.

### DW-40: `adapters/export_oracle.py` `_lib3mf_mesh` inspects only the first mesh object of a 3MF model (`iterator.MoveNext()` once), so a defect in the 2nd+ mesh object of a multi-mesh container passes the manifold/geometry checks undetected.

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: adapters/export_oracle.py
reason: `adapters/export_oracle.py` `_lib3mf_mesh` inspects only the first mesh object of a 3MF model (`iterator.MoveNext()` once), so a defect in the 2nd+ mesh object of a multi-mesh container passes the manifold/geometry checks undetected. This story's writer emits a single mesh per 3MF (one `MeshPart.meshFromShape` → one `Mesh` write), so a multi-mesh container is not producible here. Iterate all mesh objects (fail if any is non-manifold) if a multi-mesh 3MF input path is ever accepted.
status: done 2026-07-23
resolution: `_lib3mf_mesh` → `_lib3mf_meshes` (iterates the whole `GetMeshObjects` iterator); `mesh3mf_oracle` now manifold-checks EVERY mesh object and fails if any is non-manifold (the `lib3mf.manifold_and_oriented` check reports `{meshes, non_manifold}`). The trimesh geometry leg still runs on the first mesh.

### DW-41: `adapters/export_oracle.py` `mesh3mf_oracle`'s trimesh geometry leg is built from the lib3mf-parsed vertex/triangle arrays (`_trimesh_from_lib3mf`), so the lib3mf and trimesh "oracles" share lib3mf's geometry parse; the 3MF independence is weaker than the STL path (where trimesh loads the file itself).

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: adapters/export_oracle.py
reason: `adapters/export_oracle.py` `mesh3mf_oracle`'s trimesh geometry leg is built from the lib3mf-parsed vertex/triangle arrays (`_trimesh_from_lib3mf`), so the lib3mf and trimesh "oracles" share lib3mf's geometry parse; the 3MF independence is weaker than the STL path (where trimesh loads the file itself). A lib3mf parse bug would propagate into both 3MF legs, and the flattened single-leg design means there is no true cross-oracle geometry check for 3MF. By-design for Phase-0 (the container/unit/manifold lies are what §6.4 targets and are caught 3/3), but a later story wanting genuine 3MF geometry independence should add a second independent 3MF geometry reader (or an independent container parse).
status: done 2026-07-24
resolution: closed by human decision: The container/unit/manifold lies §6.4 targets are caught 3/3 and no multi-mesh geometry defect is producible by the Phase-0 writer; accept the shared lib3mf parse as an explicit, documented Phase-0 posture.
decision: 2026-07-24 Accept shared-parse design — The container/unit/manifold lies §6.4 targets are caught 3/3 and no multi-mesh geometry defect is producible by the Phase-0 writer; accept the shared lib3mf parse as an explicit, documented Phase-0 posture.

### DW-42: The `step-unit-lie` fault fixture writes a genuinely smaller solid (`makeBox(1,2,3)`, vol 6) mislabeled against the full box (vol 6000), so `verify_export_step` detects it via a gross shape/volume mismatch rather than via a mislabeled `write.step.unit`; the per-call unit-pinning path (`shim.pin_step_config` / `write.step.unit=MM`) has no fault-suite case exercising a true same-geometry 1000× unit scale.

origin: migrated from legacy ledger ("Deferred from: spec-1-7-exports-paired-verification.md"), 2026-07-23
location: n/a
reason: The `step-unit-lie` fault fixture writes a genuinely smaller solid (`makeBox(1,2,3)`, vol 6) mislabeled against the full box (vol 6000), so `verify_export_step` detects it via a gross shape/volume mismatch rather than via a mislabeled `write.step.unit`; the per-call unit-pinning path (`shim.pin_step_config` / `write.step.unit=MM`) has no fault-suite case exercising a true same-geometry 1000× unit scale. The verifier's volume check WOULD catch a real unit-lie (a mm box written as `unit=M` re-imports 1000× larger, a gross volume mismatch), so this is a coverage gap, not a product defect — the unit-pinning invariant is functionally guarded but not directly exercised by its own fault case. Add a fixture that writes the clean box with `write.step.unit` set to `M`/`CM` and references the mm facts, so detection depends on the unit knob rather than on swapping in a different shape.
status: done 2026-07-23
resolution: Investigated, premise disproven, closed as not-actionable-as-stated. A `step-unit-scale-lie` fixture (clean box written with `write.step.unit=M`, referencing mm facts) was built and scored under FreeCAD — it was MISSED, not detected. Empirical finding: the STEP unit is a file-unit annotation, so a mm box written in metres re-imports back to the SAME mm volume (round-trip-neutral). A `write.step.unit` value therefore cannot be exercised as a volume fault; the existing `step-unit-lie` (a genuine 1/10-scale geometry mismatch) is the only detectable form. The `write.step.unit=MM` per-call pinning invariant is a functional guard, not a re-import volume fault — the coverage gap is real but unclosable by a fault case, so no fixture is added. Fixture builder docstring updated to record this; the ledger's original "re-imports 1000x larger" assumption was incorrect. ### DW-3: Follow-up review still recommended for 1-7-exports-paired-verification after the damping cap was spent origin: review-budget-followup

### DW-43: In GUI/RPC mode the mesh-verify tools (`verify_export_stl`/`verify_export_3mf`) run their third-party oracle legs (trimesh/lib3mf/stdlib STL parse) inside the listener's single `marshal.call`, i.e. on the Qt main thread, freezing the FreeCAD GUI for the whole mesh parse; only the `_self_read` leg needs the main thread.

origin: migrated from legacy ledger ("Deferred from: spec-1-8-gui-host-addon-rpc-marshal.md"), 2026-07-23
location: hosts/tool_catalog.py
reason: In GUI/RPC mode the mesh-verify tools (`verify_export_stl`/`verify_export_3mf`) run their third-party oracle legs (trimesh/lib3mf/stdlib STL parse) inside the listener's single `marshal.call`, i.e. on the Qt main thread, freezing the FreeCAD GUI for the whole mesh parse; only the `_self_read` leg needs the main thread. `hosts/tool_catalog.py` `_mesh_verify_handler` runs oracle legs in the same handler the listener wraps in `marshal.call` (`adapters/rpc_listener.py`). Confirmed by both pass-2 reviewers. A clean fix needs a partial-marshal mechanism (marshal only the self-read leg, run oracles on the listener thread) — a small design task beyond this story's scope. Impact bounded: two verify tools, GUI mode only, and export/verify are already documented as accepted op-duration freezes (integration-mcp-freecad.md §3.3).
status: done 2026-07-24
resolution: closed by human decision: The freeze is bounded to two GUI-mode verify tools and already covered by integration-mcp-freecad section 3.3's accepted op-duration freezes; close as accepted.
decision: 2026-07-24 Accept freeze (documented) — The freeze is bounded to two GUI-mode verify tools and already covered by integration-mcp-freecad section 3.3's accepted op-duration freezes; close as accepted.

### DW-44: `query_screenshot` camera presets `front`/`top`/`bottom`/`right`/`left`/`back` are unverified magic quaternions (only `iso` is cited from `make_snapshot.py` and only `iso` is exercised by the in-FreeCAD tests); `back` = `(0,0,0.707,0.707)` is a 90° Z-rotation, not a back view.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: usecases/screenshot.py
reason: `query_screenshot` camera presets `front`/`top`/`bottom`/`right`/`left`/`back` are unverified magic quaternions (only `iso` is cited from `make_snapshot.py` and only `iso` is exercised by the in-FreeCAD tests); `back` = `(0,0,0.707,0.707)` is a 90° Z-rotation, not a back view. `usecases/screenshot.py` `_CAMERA_QUATS` hard-codes seven presets; `tests/infc/test_screenshot.py` never asserts pixel content per preset. Phase-0 default is `iso` (correct), so no shipped path is wrong today; add a per-preset visual/orientation check (or re-derive the six non-iso quaternions against FreeCAD's `StdViewIsometric`/`StdViewFront`/… camera orientations) when a caller depends on a specific non-iso view.
status: done 2026-07-29
resolution: resolved by sweep bundle dw-camera-preset-quaternions

### DW-45: `OffscreenRenderPort._aim_camera` frames a `SoCube` proxy sized to the focus bbox and `viewAll`s it, so the effective framing is the cube's half-diagonal, not the intended ~20% margin — focus framing is systematically loose and the grow factor is approximate.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: adapters/render_probe.py
reason: `OffscreenRenderPort._aim_camera` frames a `SoCube` proxy sized to the focus bbox and `viewAll`s it, so the effective framing is the cube's half-diagonal, not the intended ~20% margin — focus framing is systematically loose and the grow factor is approximate. `adapters/render_probe.py` `_aim_camera` builds a cube at bbox center with bbox dims. Functionally correct (the element is in frame) but not tight; Phase-0 has no framing-precision assertion. Tighten to frame the actual sub-shape (or compute the camera distance from the bbox extents directly) if a caller needs precise element zoom.
status: done 2026-07-29
resolution: resolved by sweep bundle dw-render-scene-framing-edges

### DW-46: `query_screenshot`'s default object set (`include` omitted) renders every shape-bearing object regardless of the object's live `Visibility` flag, so an object the user has hidden still appears in the constructed scene.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: usecases/screenshot.py
reason: `query_screenshot`'s default object set (`include` omitted) renders every shape-bearing object regardless of the object's live `Visibility` flag, so an object the user has hidden still appears in the constructed scene. `usecases/screenshot.py` `_visible_objects` treats "has a non-null Shape" as visible; `subgraphFromObject` ignores `Visibility` (FreeCAD `Application.cpp`). This is a by-design constructed-scene choice for Phase-0 (the tool composes its own scene), but whether the default should honor live `Visibility` is a product/UX decision — revisit when the assistant surface (Phase 1) defines the default-view contract.
resolution: decided + built 2026-07-24 (TanNT: "the default should mirror what I see") — `usecases/screenshot.py` `_is_default_renderable` now excludes an object with `Visibility=false` from the default (no-`include`) set, so the default render mirrors the live viewport; an explicit `include` still bypasses the filter and renders a hidden object. Covered by infc test `test_default_set_honors_visibility`.
status: done 2026-07-24

### DW-47: A `focus`/`highlight` `mapped_name` selector that fails to resolve (`shape.getElement` raises / returns None) silently frames the whole object while `focused_on` still echoes the unresolved `mapped_name`, so the response confirms an element that was not actually framed.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: adapters/render_probe.py
reason: A `focus`/`highlight` `mapped_name` selector that fails to resolve (`shape.getElement` raises / returns None) silently frames the whole object while `focused_on` still echoes the unresolved `mapped_name`, so the response confirms an element that was not actually framed. `adapters/render_probe.py` `_focus_sub_shape` swallows the `getElement` failure and returns the whole shape; `usecases/screenshot.py` `_resolve_selector` accepts any truthy `mapped_name` without checking it resolves. Element-map-backed selectors are out of scope this story (mapped-name resolution firms up with the TNP/sub-element tools); when it lands, either validate the mapped name resolves or drop it from the echo on fallback.
status: done 2026-07-24
resolution: verified resolved 2026-07-24 — when the sub-element fails to frame (`_focus_bbox` returns None → `_aim_camera` falls back to whole-scene `viewAll`, returning `focused=False`), `usecases/screenshot.py` `_focused_on(focus_echo, result.focused)` returns object-only and drops the sub-element fields, so an unresolved `mapped_name` is no longer echoed as framed.

### DW-48: When every requested object is skipped (empty document, or an `include` list of names that all resolve to no subgraph), the renderer `viewAll`s a scene holding only the camera + light, producing a blank/undefined-framed PNG returned as `OK`.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: adapters/render_probe.py
reason: When every requested object is skipped (empty document, or an `include` list of names that all resolve to no subgraph), the renderer `viewAll`s a scene holding only the camera + light, producing a blank/undefined-framed PNG returned as `OK`. `adapters/render_probe.py` `render` appends nothing to `root` when all objects skip; `_aim_camera` then `viewAll`s an effectively empty graph. Reachable only with an empty doc or an all-nonexistent include (the latter now rejected by the loop-1 existence validation), so the residual case is a genuinely empty document. Consider returning an explicit "empty scene" note (rendered_objects: []) rather than a blank image when the scene has no drawable geometry.
status: done 2026-07-29
resolution: resolved by sweep bundle dw-render-scene-framing-edges

### DW-49: `query_screenshot` `styles` + `highlight` on the SAME object: the highlight accent material silently overrides the requested style color/transparency (accent takes precedence in `_style_wrap`), so a caller styling and highlighting one object loses the style with no signal.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: adapters/render_probe.py
reason: `query_screenshot` `styles` + `highlight` on the SAME object: the highlight accent material silently overrides the requested style color/transparency (accent takes precedence in `_style_wrap`), so a caller styling and highlighting one object loses the style with no signal. `adapters/render_probe.py` `_style_wrap` applies the accent material OR the style, not both, when `accent` is true. Benign for Phase-0 (highlight is the stronger intent), but a caller wanting "transparent AND accented" gets only the accent. Compose both (accent color + style transparency) or document the precedence in the tool description when the assistant surface exercises combined styling.
status: done 2026-07-29
resolution: resolved by sweep bundle dw-screenshot-accent-style-compose
decision: 2026-07-24 Compose accent + style — Compose the accent color with the requested style transparency (accent hue + style alpha) in _wrap_style so a styled-and-highlighted object retains both, rather than silently dropping the style.

### DW-50: A `focus` that resolves to a single vertex (or a zero-thickness edge/face) yields a degenerate `BoundBox` (one or more axis lengths 0); `_grow_bbox` grows by `max(dims)*0.2` which is 0 for an all-zero box, and the proxy cube then clamps to 1e-6, producing an extreme/near-singular camera zoom.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: adapters/render_probe.py
reason: A `focus` that resolves to a single vertex (or a zero-thickness edge/face) yields a degenerate `BoundBox` (one or more axis lengths 0); `_grow_bbox` grows by `max(dims)*0.2` which is 0 for an all-zero box, and the proxy cube then clamps to 1e-6, producing an extreme/near-singular camera zoom. `adapters/render_probe.py` `_grow_bbox` + `_bbox_proxy`. Vertex/degenerate-element focus is an uncommon Phase-0 path (the in-FreeCAD test focuses a face). Add an absolute minimum framing extent (e.g. a small fixed world-units floor) so a point/thin-element focus frames a sensible neighborhood rather than zooming to a singularity.
status: done 2026-07-24
resolution: already resolved: adapters/render_probe.py:294-296 `_frame_bbox` clamps each axis via `max(bbox.XLength, 1e-3)`, giving a degenerate vertex/thin-element focus an absolute minimum framing extent instead of a near-singular zoom.

### DW-51: The offscreen render does not check the return value of `SoQtOffscreenRenderer.render()` / `writeToImage()`; a partial or garbage-but-non-empty PNG (e.g. a failed GL write that still leaves bytes) passes the usecase's non-empty-file check and is returned as a valid `resource_link`.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: adapters/render_probe.py
reason: The offscreen render does not check the return value of `SoQtOffscreenRenderer.render()` / `writeToImage()`; a partial or garbage-but-non-empty PNG (e.g. a failed GL write that still leaves bytes) passes the usecase's non-empty-file check and is returned as a valid `resource_link`. `adapters/render_probe.py` `render` calls `renderer.render(root)` and `writeToImage(out_path)` without inspecting their booleans; `usecases/screenshot.py` only guards `size > 0`. The 0-byte/absent case IS caught. A truncated PNG is unlikely with the software rasterizer but unverified; inspect the `writeToImage` return (and optionally validate the PNG header/size matches width×height expectations) if a caller reports corrupt images.
status: done 2026-07-24
resolution: partially resolved 2026-07-24 — `adapters/render_probe.py` render now raises `RenderError` when the output file is absent or 0-byte after `writeToImage` (post-render `isfile`/`getsize==0` check), so an empty/failed write no longer returns a valid `resource_link` (the `writeToImage` boolean is None-on-success on some builds, so the file check is the real signal). Residual truncated-but-non-empty PNG (no PNG-header/dimension validation) is acknowledged and left open as low-risk under the software rasterizer.

### DW-52: `scripts/check_imports.py` has no rule banning `FreeCAD.ActiveDocument` as an operation target (AD-20), so the loop-2 fix (render the explicit handle, never `ActiveDocument`) is enforced only by manual review, not by the CI ring gate.

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: scripts/check_imports.py
reason: `scripts/check_imports.py` has no rule banning `FreeCAD.ActiveDocument` as an operation target (AD-20), so the loop-2 fix (render the explicit handle, never `ActiveDocument`) is enforced only by manual review, not by the CI ring gate. `check_imports.py` enforces Qt/third-party import placement per ring but not the `ActiveDocument`-banned-target rule; the loop-1 regression (renderer reading `ActiveDocument`) passed `check_imports` + ruff clean. Add an AST rule flagging `FreeCAD.ActiveDocument` / `App.ActiveDocument` reads outside the sanctioned document-lifecycle usecases, so this class of AD-20 violation is caught mechanically across all stories.
status: done 2026-07-23
resolution: Already resolved — `check_imports._check_active_document` bans `FreeCAD./App.ActiveDocument` and `setActiveDocument` tree-wide (wired into both `_check_file` and `_check_root_file`). Added in a prior session; confirmed on verification, entry closed.

### DW-53: The `gui_smoke` human token has no cryptographic signature — its `binds_reports_sha256` is a public SHA-256, so anyone who can write the run's `human/` dir can forge a valid PASS token.

origin: migrated from legacy ledger ("Deferred from: spec-1-10-gate-g0-exit.md"), 2026-07-23
location: n/a
reason: The `gui_smoke` human token has no cryptographic signature — its `binds_reports_sha256` is a public SHA-256, so anyone who can write the run's `human/` dir can forge a valid PASS token. validation-harness-design §7 models tokens as artifacts the runner checks for presence + binding (never performs), so this is a design-level posture; a real signature/secret would need a spine amendment, not a story fix.
status: done 2026-07-24
resolution: closed by human decision: Accept validation-harness-design section 7's trusted-operator posture; the token is a presence+binding artifact by design and a public SHA-256 is sufficient under that trust model. Close.
decision: 2026-07-24 Keep presence+binding model — Accept validation-harness-design section 7's trusted-operator posture; the token is a presence+binding artifact by design and a public SHA-256 is sufficient under that trust model. Close.

### DW-54: A `<criterion>.json.tmp` file can linger in `reports/` if the process crashes between the atomic write's `write_text` and `replace`.

origin: migrated from legacy ledger ("Deferred from: spec-1-10-gate-g0-exit.md"), 2026-07-23
location: n/a
reason: A `<criterion>.json.tmp` file can linger in `reports/` if the process crashes between the atomic write's `write_text` and `replace`. `_write_report_atomic` has no try/finally cleanup; harmless to a clean verdict (verdict reads `<criterion>.json`, not `.tmp`), but tmp files accumulate across crashes.
status: done 2026-07-23
resolution: `runner._atomic_write_json` now removes the `.tmp` file (`unlink(missing_ok=True)`) on any failure between the tmp write and the `os.replace`, so a crash mid-write leaves no stray `<criterion>.json.tmp`.

### DW-55: `benchmarks/g0/gate.yaml` cites `verify_shape` as G0.5's validator, but G0.5 is a STEP export round-trip whose validator is `verify_export_step` (already registered in validators.yaml).

origin: migrated from legacy ledger ("Deferred from: spec-1-10-gate-g0-exit.md"), 2026-07-23
location: benchmarks/g0/gate.yaml
reason: `benchmarks/g0/gate.yaml` cites `verify_shape` as G0.5's validator, but G0.5 is a STEP export round-trip whose validator is `verify_export_step` (already registered in validators.yaml). leg-b currency for G0.5 hashes the wrong validator source; the correct citation is `verify_export_step`. Pre-existing in the loop-0 verbatim-preserved criteria, not introduced by story 1.10; changing a cited_validator touches the criteria block the story preserved intact.
status: done 2026-07-23
resolution: `benchmarks/g0/gate.yaml` G0.5 `cited_validators` changed `[verify_shape]` → `[verify_export_step]` — leg-b currency now hashes the correct validator source for the STEP round-trip criterion.

### DW-56: Every `INVALID_INPUT` outcome (an ordinary client error — unknown handle, unknown object, bad path, stale/mismatched export_id, missing param) emits a full Python traceback to the server's stderr and to the GUI-mode `addon.log`, because the marshal re-raises the `ValidationError` and the log handler renders it with `exc_info`.

origin: migrated from legacy ledger ("Deferred from: spec-1-4-document-lifecycle-headless-host-mcp-surface.md"), 2026-07-23
location: scripts/automation/run_mcp_edge_cases.py
reason: Every `INVALID_INPUT` outcome (an ordinary client error — unknown handle, unknown object, bad path, stale/mismatched export_id, missing param) emits a full Python traceback to the server's stderr and to the GUI-mode `addon.log`, because the marshal re-raises the `ValidationError` and the log handler renders it with `exc_info`. The Epic-1 edge-case MCP sweep (`scripts/automation/run_mcp_edge_cases.py`, 13/13 pass) produced 199 stderr lines for 13 deliberate error cases — one traceback per client error, zero genuine crashes. A client typo should not spill a stack trace into the error-capture channel; tracebacks should be reserved for unexpected/`RECOMPUTE_ERROR`/`WORKER_CRASHED`. Behavior is correct at the contract layer (right closed status, no crash), so this is log-hygiene, not a functional defect — downgrade `INVALID_INPUT`-class logging below traceback level (or log the message without `exc_info`) so the stderr/addon.log channel stays scannable for real faults.
status: done 2026-07-23
resolution: `rpc_dispatch._error_envelope` now emits a full stderr traceback only for the unexpected/`RECOMPUTE_ERROR`/`WORKER_CRASHED` class; expected client errors (`INVALID_INPUT`, `TIMEOUT`) log one `logger.info` line instead. The truncated traceback is still retained in the envelope's machine `detail.data` for debugging — only the stderr/addon.log channel is de-noised.

### DW-57: FIXED — the offscreen render used a single fixed `SoDirectionalLight`, so faces angled away from its world-space direction rendered near-black, diverging from FreeCAD's viewport (which uses a camera-following headlight). Found by the TC-06 visual-fidelity comparison (MCP render vs. a `PrintWindow` capture of the live FreeCAD window).

origin: migrated from legacy ledger ("Deferred from: spec-1-9-view-controlled-screenshots.md"), 2026-07-23
location: n/a
reason: FIXED — the offscreen render used a single fixed `SoDirectionalLight`, so faces angled away from its world-space direction rendered near-black, diverging from FreeCAD's viewport (which uses a camera-following headlight). Found by the TC-06 visual-fidelity comparison (MCP render vs. a `PrintWindow` capture of the live FreeCAD window). `render_probe._add_lighting` now aims the headlight along the camera view direction (`SbRotation.multVec` of the orientation quaternion on -Z) and adds `SoEnvironment.ambientIntensity=0.7` (empirically fit to the viewport tone: a lit face reads RGB ~(158,165,169), the ambient reproduces ~(159,164,169)); confirmed against `docs/references/FreeCAD/src/Gui/View3DInventorViewer.cpp` headlight setup. Verified in H1: side faces render shaded grey matching the viewport, not black. No open action — recorded so the visual-fidelity check and its capture method (Win32 `PrintWindow` flag `2 = PW_RENDERFULLCONTENT`) are discoverable. ### DW-4: query_screenshot default render set includes Sketcher::SketchObject (sketch leaks into the scene) origin: TC-06 render-visual-fidelity manual test, 2026-07-23 location: src/freecad_buddy/usecases/screenshot.py (`_is_default_renderable` / `_NON_RENDER_TYPES`) severity: low reason: A sketch has a non-null `Shape` (edges/wires), so `_is_default_renderable` passes it; the skip-list catches only `PartDesign::Body` + `App::Origin/Line/Plane/Point`. Rendering the live Pad returned `scene.rendered_objects = ["Sketch001", "Pad"]` where the viewport shows only the Pad solid (Sketch hidden). Benign in that case (the sketch is coplanar with a pad face, invisible), but the default set is meant to be the shape-bearing leaf solids (integration-mcp-freecad §6). Same default-view-contract call as the earlier spec-1-9 `Visibility`-honoring entry — resolve together (add `Sketcher::SketchObject` to the skip-list, gate on `len(Shape.Solids) > 0`, or honor live `Visibility`), Phase-1 assistant surface.
status: done 2026-07-23
resolution: Added `Sketcher::SketchObject` to `_NON_RENDER_TYPES`, so a sketch no longer leaks into the default (no-`include`) render set — an explicit `include` still renders it. The separate "honor live `Visibility`" question (a Phase-1 default-view-contract UX decision) stays open under the spec-1-9 Visibility entry above.

### DW-59: G1 broken-doc break kinds unverified on the FreeCAD 1.0.x leg (renumbered from a duplicate DW-5)
origin: review-edge-case-hunter, spec-2-1-entry-gate-g1e-eval-rubric-grader
source_spec: `spec-2-1-entry-gate-g1e-eval-rubric-grader.md`
severity: low
location: benchmarks/g1/dev/broken-docs/build_broken_docs.py (_overconstrained / _cut_missing_tool / _pad_missing_sketch / _broken_expression)
reason: The 30 broken-recompute fixtures were verified genuinely-in-error only on local FreeCAD 1.1. A different leg (1.0.x) could conceivably not error a given break kind on open+recompute (e.g. auto-drop a redundant sketch constraint, or tolerate a Cut whose Tool was removed). This fails HONESTLY if it happens — the infc self-check (`test_broken_docs_g1`) runs on both blocking CI legs and asserts each named object has a non-empty getStatusString(), so a non-broken fixture surfaces as a red CI leg, not a silent pass. Recorded so that if the 1.0.x infc leg flags a fixture, the fix is to swap that case to a cross-leg-reliable break kind. No action unless CI flags it.
status: done 2026-07-24
resolution: already resolved: tests/infc/test_broken_docs_g1.py:31-52 asserts non-empty getStatusString() for each named broken object on both blocking CI legs; a non-erroring break kind surfaces as a red leg. Inherently a cross-leg runtime verification concern - no in-code fix exists or is needed (no action unless CI flags it).

### DW-60: build_broken_docs import side-effect guard is argv-based (renumbered from a duplicate DW-6)
origin: review-edge-case-hunter, spec-2-1-entry-gate-g1e-eval-rubric-grader
source_spec: `spec-2-1-entry-gate-g1e-eval-rubric-grader.md`
severity: low
location: benchmarks/g1/dev/broken-docs/build_broken_docs.py (`_is_top_level_script`)
reason: FreeCADCmd sets `__name__` to the file stem (not `__main__`), so the generator guards top-level execution by matching `sys.argv[1]` against `__file__`. The infc self-check imports the module (for `gen.CASES`) under a run where `argv[1]` is `tests/run_tests.py`, so `build_all()` does not fire — verified green. The residual edge: a hypothetical discovery runner that passed the generator's own path as argv[1] would re-trigger a rebuild-on-import, overwriting the 30 committed fixtures. Low risk (no such runner exists); recorded in case the generator is ever imported by a path-passing harness.
status: done 2026-07-30
resolution: resolved by sweep bundle dw-broken-docs-import-guard

### DW-61: merge_validators_yaml block-preservation is untested from a verify-only tree (renumbered from a duplicate DW-7)
origin: review-adversarial-general, spec-2-1-entry-gate-g1e-eval-rubric-grader
source_spec: `spec-2-1-entry-gate-g1e-eval-rubric-grader.md`
severity: low
location: benchmarks/g0/export-fault-injection/score_export_verify.py (`merge_validators_yaml`), consumed by benchmarks/g1/fault-injection/score_grader.py
reason: The shared `merge_validators_yaml` read-merge-write is the mechanism every fault scorer uses so none clobbers another's blocks (grader appended while the four `verify_*` blocks survive verbatim). It is only ever exercised against the already-populated committed `validators.yaml`, so a regression in `_split_blocks`/merge that dropped a sibling block on a *fresh* write (starting from a verify-only YAML) would go uncaught by the G1 tests — and the G0 export scorer shares the same untested seam. Pre-existing shared-plumbing gap surfaced by the 2.1 review, not caused by this story's core change. Fix: a unit test feeding a verify-only YAML through `merge_validators_yaml({"grader": ...})` asserting all five top-level keys survive.
status: done 2026-07-24
resolution: already resolved: tests/external/test_export_fault_score.py test_merge_preserves_verify_shape_block now feeds validators.yaml through merge_validators_yaml and asserts the verify_shape block + suite path survive, closing the untested-fresh-write seam; merge helper at benchmarks/g0/export-fault-injection/score_export_verify.py:296-311.

### DW-62: grader AND-conjunction is discriminator-tested for only one break kind (renumbered from a duplicate DW-8)
origin: review-adversarial-general, spec-2-1-entry-gate-g1e-eval-rubric-grader (follow-up review 2026-07-24)
source_spec: `spec-2-1-entry-gate-g1e-eval-rubric-grader.md`
severity: low
location: benchmarks/g1/fault-injection/ (`fault-and-discriminator-boss` is the only right-object+wrong-cause case)
reason: The grader PASSes iff object AND cause both match. Only `fault-and-discriminator-boss` (broken-expression `be` kind) proves the grader is AND not OR — a case with the RIGHT object plus a DIFFERENT diagnosis's cause (own cause absent), which an OR grader would wrongly PASS. The other three break kinds (over-constrained `oc`, pad-missing-sketch `pd`, cut-missing-tool `cut`) have no AND-discriminator: a regression turning the grader into OR-of(object,cause) for those kinds would not be caught, because their wrong-object and wrong-cause cases each still fail an OR grader on one leg. Coverage gap, not a shipped defect (the grader is AND today). Fix: add one right-object+foreign-cause discriminator case per remaining break kind.
status: done 2026-07-30
resolution: resolved by sweep bundle dw-g1-grader-suite-integrity

### DW-63: committed grader validator_sha does not cover the fault-case files, so a score-preserving suite edit slips --check (renumbered from a duplicate DW-9)
origin: review-adversarial-general, spec-2-1-entry-gate-g1e-eval-rubric-grader (follow-up review 2026-07-24)
source_spec: `spec-2-1-entry-gate-g1e-eval-rubric-grader.md`
severity: low
location: benchmarks/g1/fault-injection/score_grader.py (`_validator_sha` hashes only grader.py + rubric.md)
reason: `validator_sha` = sha256(grader.py + rubric.md); the fault `case.yaml` files (candidate_answers, cause_keywords, expectations) are NOT in the hash. `--check` recomputes the live score and compares committed sensitivity/false_alarm to the fresh run, so any edit that CHANGES the score is still caught. The residual gap: an edit that leaves the aggregate rate unchanged (swap one detected planted answer for another equally-detected one; add a planted case that is also detected) mutates what the sensitivity number measures while keeping validator_sha and the numbers identical, so `--check` reports "committed score matches" over a changed suite. Low consequence (a score-changing edit is caught; the ≥10-planted+≥1-control degenerate guard still holds). Fix: fold a hash of the sorted fault `case.yaml` set into `validator_sha` so any suite mutation stales the committed score.
status: done 2026-07-30
resolution: resolved by sweep bundle dw-g1-grader-suite-integrity

- source_spec: `spec-2-2-assistant-claude-backend.md`
  summary: Repo-wide `ruff check .` is red on 10 pre-existing E501 lines in `scripts/automation/run_mcp_e2e.py`, `scripts/automation/run_mcp_edge_cases.py`, and `tests/external/test_check_imports.py`.
  evidence: Confirmed present at baseline HEAD 7144c04 (git stash of those paths reported "no local changes to save"); none of the three files is touched by Story 2.2. The CI `Ruff` step and the spec's `ruff check .` command would already be red on these before this story — a pre-existing hygiene defect, not a 2.2 regression.

- source_spec: `spec-2-2-assistant-claude-backend.md`
  summary: A malformed broken-doc fixture (blank expected object / empty cause_keywords) is graded as a normal `spec_failed.wrong_diagnosis` model miss, not surfaced as an INVALID_INPUT authoring error.
  evidence: In `benchmarks/g1/actor_run.py` `_grade_case` catches the grader's `ValueError` on a malformed `expected` and builds a fail verdict with a non-None answer, so `_build_case_report` assigns `spec_failed.wrong_diagnosis`. `report._classify` maps only `invalid_input.*`/`*.malformed` codes to INVALID_INPUT, so a fixture-authoring bug is laundered into an ordinary SPEC_FAILED and is indistinguishable from a genuine wrong answer. Fixtures are provenance-manifested so the trigger is unlikely, but the docstring's "surfaced as a typed fail" overstates the separation. Fix: emit an `invalid_input.malformed_case` code on the caught-ValueError path.

- source_spec: `spec-2-3-local-backend-react-adapter.md`
  summary: The ReAct adapter's fail-closed / no-elicitation confirmation posture (AC2) holds structurally but is not pinned by a test asserting the adapter emits only system/user/assistant roles and never issues an elicitation/confirm.
  evidence: `src/freecad_buddy/adapters/react_adapter.py` has no elicitation code path (correct for the read-only Phase 1), so the posture is currently correct by absence. But when mutation tools + the confirm/preview gate arrive in Epic 3, nothing encodes the invariant that this adapter must stay on the no-elicitation matrix row (token fallback / fail-closed). A regression that added an elicitation call would pass all current tests. Fix: add a test asserting the adapter's message roles are a subset of {system, user, assistant} and no confirm/elicitation message is emitted.

- source_spec: `spec-2-3-local-backend-react-adapter.md`
  summary: The `FREECAD_BUDDY_G1_ACTOR_BACKEND=live` operator opt-in documented in `benchmarks/harness/actor.py`/`benchmarks/g1/actor_run.py` docstrings and the `benchmarks/runner.py:105-107` comment ("only `live` wires an operator's real backend; any other value runs the scripted double") contradicts the actual runner gate, which hard-fails exit 2 on any value other than `offline`.
  evidence: `benchmarks/runner.py:454-461` checks `backend_choice != "offline"` → `UsageError` (exit 2), so setting the documented `=live` switch produces a clean hard-fail rather than wiring a live backend. Pre-existing: both the `!= "offline"` gate and the stale line-105 comment already existed at the 2.2 baseline `6a11855`; this story only reworded the error message (decision 010→011 pointer), it did not introduce the contradiction. Surfaced incidentally by the 2.3 review. Fix: reconcile the sibling docstrings/comment with the `offline`-only opt-in semantics (or restore a `live` construction path) when the live local eval is actually wired for an operator.

- source_spec: `spec-2-4-gate-g1-exit.md`
  summary: A genuinely staged held-out set is unsealed by `run G1 --exit` but never evaluated — the exit eval runs `run_actor_eval`, which hardcodes `BROKEN_DOCS = benchmarks/g1/dev/broken-docs`, so the unsealed temp extraction is decrypted and discarded and the exit reports dev-set numbers under a held-out banner.
  evidence: `benchmarks/runner.py` `run_exit_command` calls `seal.unseal_heldout(...)` into `extract_dir`, then `run_actor_eval(actor, backend, repeats=_EXIT_REPEATS)` which loads cases via `benchmarks/g1/actor_run.py:_load_broken_cases()` (`BROKEN_DOCS = HERE / "dev" / "broken-docs"`); `extract_dir` is never read and is `rmtree`d in the `finally`. Harmless while `case_count: 0` (the current placeholder — no live held-out cases exist, and the live eval is operator-gated per decision 010), but a latent laundering path the moment real held-out cases are staged: dev pass-rate would be presented as the held-out pass-rate and the dev/held-out gap (leg-c) would be structurally ~0. Fix at the point live held-out cases are authored: thread `extract_dir` into the eval (a `cases_dir` param on `run_actor_eval`/`_load_broken_cases`) so the exit evaluates the unsealed set, and derive `dev_rate.json` from an independent dev run rather than the same eval.

- source_spec: `spec-2-4-gate-g1-exit.md`
  summary: `verdict_command` and `attest_command` decide "this is an exit run" purely by the presence of a `dev_rate.json` sidecar file in the run dir, rather than by the gate's `verdict.heldout == "sealed"` signal that leg-c itself keys on — a filename-based discriminator as fragile as the hardcoded gate-id branch the spec forbids for leg-c detection.
  evidence: `benchmarks/runner.py` `verdict_command` (`if (run_dir / "dev_rate.json").is_file(): return _exit_verdict_command(...)`) and `attest_command` both branch onto the exit codepath (which skips the criteria-keyed `load_reports`) solely on that sidecar. No non-exit path writes `dev_rate.json` today, so it is exit-only by construction and nothing misroutes now; but a future run that happens to emit that filename, or a stray file, would silently reroute verdict/attest onto the exit legs. Low consequence in Phase 1 (single sealed gate G1, exit-only writer). Fix: key the exit-run branch on `gate_def["verdict"].get("heldout") == "sealed"` (the same signal `check_exit_run` uses), not on an artifact filename.

- source_spec: `spec-2-4-gate-g1-exit.md`
  summary: `SEAL.json`'s `case_id_list_sha256` is computed at seal time but never re-derived or checked on unseal — a written-and-never-read integrity field that implies a case-set-substitution guarantee the code does not enforce.
  evidence: `benchmarks/harness/seal.py` `seal_heldout` writes `case_id_list_sha256` into the manifest, but `unseal_heldout` verifies only `archive_sha256` over the encrypted bytes; the case-id-list hash is never recomputed from the extracted tree and compared. The manifest itself is unauthenticated plaintext JSON (no MAC/signature), so both hashes are editable in place — the SHA check catches accidental corruption, not a motivated editor. Accepted for now by decision 012 (trusted operator, non-confidential, `case_count: 0` placeholder), but the field reads as an enforced integrity binding it is not. Fix when live held-out cases are staged: re-derive `case_id_list_sha256` from the extracted tree on unseal and raise `SealError` on mismatch, or drop the field.
  

- source_spec: `spec-2-4-gate-g1-exit.md`
  summary: An unseal with the WRONG key is only detected when the XOR-decrypted bytes fail to parse as a tar; a wrong key whose plaintext happens to form a valid (e.g. empty) tar "unseals" garbage silently, still appends an `unseal_events` entry, and yields an empty/wrong extraction.
  evidence: `benchmarks/harness/seal.py` `unseal_heldout` verifies `archive_sha256` over the *encrypted* bytes (independent of the key), then XORs with the supplied key and relies on `tarfile.open(...)` raising `TarError` to catch a wrong key. No plaintext hash is recorded at seal time, so there is no positive confirmation the decrypted bytes are the sealed archive. Mostly caught in practice (random bytes rarely parse as a tar), and low-consequence while `case_count: 0`, but there is no wrong-key detection independent of tar-parseability, and the unseal event is appended before the extraction is validated. Fix: record a `plaintext_sha256` at seal time and verify the decrypted bytes against it before extracting (and before appending the unseal event).

### DW-58: Follow-up review still recommended for 2-4-gate-g1-exit after the damping cap was spent
origin: review-budget-followup
source_spec: `spec-2-4-gate-g1-exit.md`
severity: low
reason: The follow-up-review damping cap (limits.max_followup_reviews = 1) was spent with the story finalized (status: done, verify green) while the review pass still recommended an independent follow-up. The work was committed by bmad-loop run 20260724-004118-3961; this entry preserves the lingering recommendation for a deliberate later review.
resolution: accepted cap-driven closure 2026-07-24 (TanNT) — story is done with green verify; the damping cap intentionally bounds review spend and the recommendation is advisory. No follow-up review will be run.
status: done 2026-07-24

- source_spec: `spec-dw-15-provenance-orphan-manifest-check.md`
  summary: The new orphan-manifest reverse pass in `check_provenance.check_tree` assumes every provenance manifest maps to a `<artifact_id>.FCStd`; a legitimately-authored manifest for a non-`.FCStd` fixture (export-fault `.stl`/`.3mf`/`.step`, or a text case carrying only `candidate_answer`) would be falsely flagged as an orphan.
  evidence: The reverse pass checks only `(benchmarks_root / (artifact_id + ".FCStd")).is_file()`. All 47 current manifests declare an id that maps to a live `.FCStd`, so nothing false-fires today; but `_iter_artifacts`/`_check_missing_fixtures` already handle non-`.FCStd` export-fault fixtures and text cases, and the reverse pass has no matching exemption. Fix when the first non-`.FCStd` provenance manifest is authored: extend the reverse check to accept the fixture's real extension (`.stl`/`.3mf`/`.step`) or exempt text-case manifests, mirroring the forward-direction handling.

- source_spec: `spec-dw-44-camera-preset-quaternions.md`
  summary: The camera-preset tests prove the `_CAMERA_QUATS` table transcribes `Gui/Camera.cpp` correctly, but nothing verifies that a preset quaternion, once fed through `coin.SbRotation(*scene.orientation)` in the offscreen render path, orients the constructed scene the way FreeCAD orients the live viewport for the same named view.
  evidence: `adapters/render_probe.py:157` passes the quaternion to `coin.SbRotation` (float32) and `_aim_camera`/`viewAll` then frames the scene; the new `CameraPresetTest` in `tests/infc/test_screenshot.py` only compares float64 table values against hand-transcribed `Camera.cpp` constants and never renders. So a correct table plus a wrong axis convention, sign convention, or float32 rounding in the render path would still pass every assertion. Pre-existing gap, not introduced by DW-44 — the table was previously untested altogether. Notably `left` is stored as the negation of `Camera::left()`: mathematically the same rotation, but only an actual render proves the offscreen path treats it that way. Fix when a caller depends on a specific non-iso view (FR13's visual judge consumes dimensioned front/top/right projections): add a render-leg assertion that a known asymmetric fixture projects the expected silhouette per preset, tagged into the non-blocking xvfb leg so it never gates the headless core.

- source_spec: `spec-dw-49-screenshot-accent-style-compose.md`
  summary: `query_screenshot` `styles` accepts a `color` whose components are never range-checked, so an out-of-gamut RGB reaches Coin's `SoMaterial.diffuseColor` unclamped and renders a silently wrong hue.
  evidence: `usecases/screenshot.py` `_coerce_color` validates only that the value is a 3-element numeric sequence — it raises on a wrong length or a non-numeric element but performs no `0.0 <= c <= 1.0` check, unlike its sibling `_coerce_transparency` which enforces the 0-100 range explicitly. A caller passing `[255, 0, 0]` (8-bit thinking, a natural mistake given the 0-100 transparency scale on the same object) gets no `INVALID_INPUT`; the value is handed to `material.diffuseColor.setValue` and clipped by Coin. Pre-existing, not introduced by DW-49, but newly consequential once the style material actually binds via `setOverride(True)`. Fix: range-check the components in `_coerce_color` and raise `ValidationError` with the offending value.

- source_spec: `spec-dw-49-screenshot-accent-style-compose.md`
  summary: Duplicate `styles` entries naming the same object are silently collapsed to the last one, so an earlier style is discarded with no signal — the same silent-drop class of bug DW-49 was filed about.
  evidence: `adapters/render_probe.py` `render` builds `styles = {style.object: style for style in scene.styles}`, a dict comprehension in which a later entry overwrites an earlier one for the same Name. `usecases/screenshot.py` `_styles` appends one `StyleSpec` per raw entry with no duplicate detection, so `{"styles": [{"object":"Box","color":[1,0,0]}, {"object":"Box","transparency":50}]}` is accepted and only the transparency survives — the color vanishes without an error or a warning. Fix: reject duplicate object Names in `_styles` with `ValidationError`, or merge the entries field-wise; either is a fail-closed improvement over last-write-wins.

- source_spec: `spec-dw-49-screenshot-accent-style-compose.md`
  summary: A `highlight` naming an object that is not in the rendered set silently no-ops — the envelope reports OK with no accent drawn and no indication the highlight was dropped.
  evidence: `adapters/render_probe.py` applies the accent only where `scene.highlight == name` inside the loop over `scene.objects`; an object excluded by `exclude`, or one whose `subgraphFromObject` returns `None`, never matches, so the highlight silently disappears. `usecases/screenshot.py` `_selector` resolves the highlight against the document and validates the object exists, but does not check membership in the post-include/exclude `objects` list. Contrast `_focus_bbox`, which handles the analogous "focus object not in rendered" case explicitly and signals it back through `RenderResult.focused` so the usecase can avoid echoing a granularity it did not frame — the highlight path has no equivalent echo. Fix: either reject a highlight outside the rendered set with `ValidationError`, or echo the applied highlight in the scene block so the caller can tell it was dropped.

- source_spec: `spec-dw-49-screenshot-accent-style-compose.md`
  summary: A `transparency: 100` style on a highlighted object renders it fully invisible, so the accent the caller asked to see is the one thing they cannot see — accepted with no clamp and no signal.
  evidence: `usecases/screenshot.py` `_coerce_transparency` accepts exactly 100 and maps it to 1.0; nothing downstream clamps it. `adapters/render_probe.py` `_wrap_style` now applies `style.transparency` on the highlight path too (the DW-49 composition), so `{"styles":[{"object":"Box","transparency":100}],"highlight":{"object":"Box"}}` writes the accent diffuse onto a fully transparent material. The combination was unreachable before DW-49, because the highlight branch discarded the style entirely. Whether to clamp highlight transparency to a visible ceiling, or leave "the caller asked for invisible, they get invisible", is a product decision rather than a defect — the composition itself is behaving as specified. Fix if a caller reports a vanished highlight: clamp on the highlight path and echo the clamp, or document the interaction in the tool description.

- source_spec: `spec-dw-49-screenshot-accent-style-compose.md`
  summary: `styles` accepts non-finite `color` components and `transparency` (NaN/inf) because both coercers use a bare `float()`, while `_orientation` in the same module guards with `math.isfinite` — an internal inconsistency that reaches Coin's `setValue` unvalidated.
  evidence: `usecases/screenshot.py` `_coerce_transparency` range-checks 0-100 but `float("nan")` fails that comparison silently (`0.0 <= nan <= 100.0` is `False`), so NaN is rejected there by accident rather than by intent, whereas `_coerce_color` performs no finiteness or range check at all and hands NaN/inf straight to `material.diffuseColor.setValue`. `_custom_orientation` in the same file already establishes the `math.isfinite` guard as the local convention. Distinct from the separately deferred unclamped-range entry: that one is about in-range-but-wrong values, this is about values that are not numbers at all. Fix: add an explicit `math.isfinite` check to both coercers and raise `ValidationError` naming the offending component.

- source_spec: `spec-dw-22-headless-bounded-debug-exec.md`
  summary: `debug_exec` holds the non-reentrant `DocumentRegistry._lock` for the entire duration of its `exec(code)` body, so a wedged operator body permanently blocks all 16 `with_document` call sites, making the document-suspect flag unclearable in-process.
  evidence: `usecases/documents.py` declares `self._lock = threading.Lock()` and `with_document` holds it across `fn(handle, document)`; `usecases/debug_exec.py` passes its whole `exec` body as that `fn`. Every read/verify/export/screenshot use case resolves its document through `with_document`, so an abandoned exec body blocks all of them. The DW-22 gate refuses *mutations* on a suspect handle and directs the operator to run a `query_*` read to clear the flag — but that read takes the same lock and will itself block until its budget expires, returning `TIMEOUT` instead of the `OK` that clears the flag. The suspect state is therefore terminal for the process, and DW-22's fix is a prompt diagnosis rather than a recovery. Pre-existing lock design, surfaced by DW-22 rather than caused by it; out of scope there because the recorded decision explicitly rejects forcible termination and scopes the work to host/adapter wiring. Fix would need the exec body to run outside the registry lock (resolve the handle, release, then exec) or a bounded `acquire(timeout=...)` that returns `INVALID_INPUT` rather than blocking.
  note: Story 13-13 `script_exec` also takes both fingerprints inside this lock. Measured added time (freecadcmd): 32 objects 0.03 to 0.4 s, 184 objects 0.02 to 2.0 s, 30 objects x 406 faces 5.7 to 6.9 s (`tests/infc/test_script_exec_bracket.py` prints it); the budget stays 30 s.

- source_spec: `spec-dw-22-headless-bounded-debug-exec.md`
  summary: `mcp_server.py` assigns `__all__` twice — the list at the top of the module is dead because the one at the bottom silently replaces it.
  evidence: `adapters/mcp_server.py` defines `__all__ = ["Capabilities", "exec_registered", "build_server", "configure_stderr_logging"]` near the imports and then `__all__ = [...]` again at end of file with a longer list including `registered_tools` and `serve_stdio`. The second binding wins at import time, so the first is unreachable code that will drift out of sync with the real export surface. Pre-existing at baseline `1658cb2`, unrelated to the DW-22 change. Fix: delete the first assignment.

- source_spec: `spec-dw-22-headless-bounded-debug-exec.md`
  summary: A suspect-document refusal returns `INVALID_INPUT`, a status whose contract meaning is caller-supplied bad input, so a client cannot distinguish "your arguments are wrong" from "retry later after a read".
  evidence: The closed status set is `OK|SPEC_FAILED|RECOMPUTE_ERROR|TIMEOUT|OOM_KILLED|WORKER_CRASHED|INVALID_INPUT`, with no state-conflict member. `adapters/rpc_listener.py` already makes this same choice for its own suspect gate (`_invalid_input("document-suspect: ...")`), so DW-22 mirrored an established precedent rather than introducing the ambiguity. The consequence is that a client implementing retry-on-`INVALID_INPUT`-with-corrected-arguments will loop pointlessly, since no argument change resolves a suspect handle. Fix would be a status-set addition, which is an enum change and therefore a major schema bump — deliberately out of scope for a bugfix. Worth deciding at the next contract revision, and if resolved it should change both hosts together.

- source_spec: `spec-dw-22-headless-bounded-debug-exec.md`
  summary: `debug_exec` has no body-level budget on the GUI/RPC host — the listener returns `TIMEOUT` to the client, but the exec body keeps the Qt main thread forever, so a wedged operator body freezes the whole FreeCAD UI.
  evidence: `hosts/gui_addon/bootstrap.py` calls `build_inline_handlers(doc_registry, ExportRegistry(), caps, None, OffscreenRenderPort())` with `marshal=None`, so `build_inline_handlers`'s bounded layer is skipped and `debug_exec` is dispatched raw. `rpc_listener._handle_request` wraps the dispatch in `self._marshal.call(..., timeout_s)` against a `QtMainThreadExecutor`, which releases the *listener* thread at the budget and returns a `TIMEOUT` envelope plus a suspect mark — but the body posted to the Qt event loop is never interrupted and continues to own the main thread. Measured on the real catalog with `timeout_s=0.2`: the body ran on the main thread and the call took 1.50 s, i.e. the budget was not enforced. Unchanged from baseline and deliberately out of scope for DW-22, whose intent contract says "Do not change ... the GUI/RPC host's marshal semantics" and whose amended spec says to leave the `marshal is None` path alone. Fix would need a Qt-side mechanism (a processEvents-driven watchdog or moving the exec body to a worker with explicit main-thread hand-back), which is a design question, not a wiring change.

- source_spec: `spec-dw-22-headless-bounded-debug-exec.md`
  summary: The `doc`-less suspect slot is cleared by any successful doc-less read, including `query_capabilities`, which touches no document and therefore confirms nothing.
  evidence: `adapters/mcp_server.py` clears via `elif method is not None and not mutating and envelope.get("status") == "OK": suspect.clear(doc)`, and `clear(None)` resets `_no_doc`. `query_capabilities` is registered `mutating=False` with an empty input schema (`hosts/tool_catalog.py` `_capabilities_spec`), so it reads only runtime probes yet satisfies the clear condition. The doc-less slot is set by a timed-out `document_create`/`document_open` — exactly the cases where a handle may have been half-minted. `adapters/rpc_listener._update_suspect` has identical behavior (`if doc is None: self._suspect_no_doc = False`), so this is mirrored reference semantics rather than a divergence introduced by DW-22; tightening it in one host only would create the cross-host inconsistency this ledger separately warns about. Fix: require the clearing read to name a `doc`, or exempt tools whose schema has no `doc` property, and apply it to both hosts in the same change.

- source_spec: `spec-dw-22-headless-bounded-debug-exec.md`
  summary: The document-suspect gate is duplicated between `adapters/mcp_server.py` and `adapters/rpc_listener.py`, and the two copies already word their operator-facing messages differently.
  evidence: `_SuspectDocuments.is_suspect`/`mark`/`clear` in `mcp_server.py` are functional equivalents of `_is_suspect`/`_mark_suspect`/`_update_suspect` in `rpc_listener.py`, including the doc-less slot and the clear-only-on-non-mutating-OK rule. They diverge in observable text: the listener refuses with "run a query_* read to confirm state before mutating" while the MCP path says "...its body may still be running; run a query_* read to confirm the document still responds before mutating", and the listener builds its timeout envelope from scratch (`_timeout_envelope`, message "marshaled call timed out") while the MCP path amends dispatch's envelope and so reports the budget value plus a traceback. Same failure, two operator experiences depending on host. DW-22 mirrored the listener deliberately rather than refactoring, because unifying the gate touches the GUI host that the intent contract puts out of scope. Fix: extract one shared gate both hosts call, with a single message set, and delete the duplicate.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: `score_grader._validator_sha` reads `GRADER_SOURCE` unguarded, so a missing/unreadable `benchmarks/g1/grader.py` escapes as a bare `FileNotFoundError` traceback instead of the module's clean `SuiteError` exit.
  evidence: The rubric is guarded (`if not RUBRIC.is_file(): raise SuiteError(...)`) but the very next line calls `GRADER_SOURCE.read_bytes()` with no check. Verified by monkeypatching `score_grader.GRADER_SOURCE` to a missing path: `UNGUARDED FileNotFoundError: [Errno 2] No such file or directory`. Pre-existing — the pre-DW-62/63 code had the identical unguarded `GRADER_SOURCE.read_bytes()` call, so this change neither introduced nor widened it; the suite-hash work only added a sibling guard next to it, which makes the asymmetry more visible. Low consequence (the grader source is tracked and its absence breaks the module import path anyway). Fix: add `if not GRADER_SOURCE.is_file(): raise SuiteError(...)` beside the rubric guard.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: `_committed_score_drift` compares only `sensitivity` and `false_alarm`, so a hand-edited `wilson_ci`/`n`/`r` in the committed `grader` block survives `--check` and is then cited as the gate's confidence bound.
  evidence: `benchmarks/g1/fault-injection/score_grader.py` `_committed_score_drift` checks `validator_sha`, `sensitivity`, and `false_alarm` only; `wilson_ci.{rate,low,high,n,r}` are written by `_render_block` but never re-verified. `stats.wilson_ci(16,16)` reproduces the committed `low: 0.8064` exactly and `wilson_ci(13,13)` reproduces the previous `0.7719`, so the current values are correct — but editing `low` to `0.99`, or leaving `n` at a stale value, passes `--check` and the whole external suite. Pre-existing field-coverage gap in the drift check (the same three-field comparison predates this change); surfaced incidentally because this change is what makes `n`/`r` move with the suite. Applies equally to the G0 scorers' identical `_committed_score_drift` shape. Fix: fold the `wilson_ci` block into the drift comparison.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: `benchmarks/_registry/validators.yaml` is a shared mutable file that one test rewrites while others read it, so the external suite is order-dependent and would race under any parallel test runner.
  evidence: `tests/external/test_harness_g1.py` `test_faults_g1_routes_to_scorer_exit_0` invokes the real `faults G1` path, which writes the tracked `_registry/validators.yaml`, restoring it from a snapshot in a `finally`; `test_score_grader_meets_bars_exit_0` subprocesses `--check` against that same file. Serially correct today (392 tests pass, and no `-n auto`/xdist `addopts` is configured in `pyproject.toml`), so this is a forward risk, not a current failure. Pre-existing: the write-and-restore test and the reader predate this change, which only added another reader. Fix: have the scorer-writing test target a tmp `VALIDATORS_YAML` via monkeypatch rather than snapshot-restoring the tracked file.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: Nothing verifies that a fault case's `question_ref` resolves to a real `broken-docs` case id, so a typo'd or dangling ref binds the case to no question and is silently accepted.
  evidence: `score_grader.score()` reads the ref as `case.get("question_ref", "")` with no `_require` and passes it to the grader as the question string, which the deterministic grader never inspects; `tests/external/test_harness_g1.py` asserts the ref is present and parses its kind segment but never checks membership in `{c["id"] for c in _load_broken_cases()}`. All 20 refs resolve today, so this is a missing guard rather than a live defect. Pre-existing — the optional-ref handling and the inventory test both predate this change, which only added three more cases that rely on the convention. Fix: assert ref membership in the inventory test and `_require` it in the scorer.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: `fault-and-discriminator-boss` declares a narrower `cause_keywords` set than the `g1-broken-be-boss-post` case it references, so it grades the discriminator property against a keyword set the real question does not use.
  evidence: The broken doc's `expected.cause_keywords` includes `missing object`, which the fault case's `expected_findings.cause_keywords` omits. A discriminator's correctness is defined as "own cause absent, foreign cause present", so a keyword the real question owns but the fault case drops widens the set of answers that read as discriminating. Pre-existing: `fault-and-discriminator-boss` predates this change (it is the case the three new ones were modeled on), and the three added here do copy their referenced doc's set verbatim, so the change narrowed rather than widened the inconsistency. Fix: align the case's keyword set with its broken doc, then re-score.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: `score_grader.py` itself is not folded into `validator_sha`, so an edit to the scoring rule — the DETECT/PASS_CLEAN mapping, the Wilson computation, or the bars — leaves the digest untouched and the committed score reads as current.
  evidence: `_validator_sha` hashes `GRADER_SOURCE` (`benchmarks/g1/grader.py`), `RUBRIC`, and now the suite's `case.yaml` set; `score_grader.py` lives inside the hashed directory but the enumeration is `rglob("case.yaml")`, so it is never read. Verified `score_grader.py != GRADER_SOURCE`. DW-63's stated failure was a score-*preserving* suite edit slipping `--check`; a score-*changing* scorer edit still slips it, because the scorer recomputes the score from its own edited rule and then compares that fresh value against the committed one it just re-derived. Pre-existing scope boundary rather than a regression — the pre-DW-63 hash did not cover the scorer either. The same shape applies to the G0 scorers. Fix: fold the scorer module's own bytes into the digest at both hash sites, or state explicitly in the decision note that scorer edits are governed by review rather than by the hash.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: The byte-exact digest framing is hand-duplicated across two rings with no shared definition, so the scorer and the runner mirror can drift into disagreement and permanently stale gate leg-b.
  evidence: `score_grader._validator_sha` and `runner._validator_src_hasher` independently re-implement the identical framing (`len(identity).to_bytes(4, "big")`, identity, `len(content).to_bytes(8, "big")`, content) over independently re-implemented enumerations (`_suite_case_files` vs `_grader_suite_sources`), including the duplicated `p.name == "case.yaml"` filter added in this review pass — which had to be applied twice, in two files, to keep one contract. `test_runner_grader_hash_mirrors_the_scorer_hash` catches drift after the fact but does not prevent it. Not extractable without crossing the ring boundary: `benchmarks/runner.py` may not import from `benchmarks/g1/fault-injection/`, and the scorer runs under uv while the runner is imported by the gate. Fix: hoist the framing into a shared `benchmarks/harness/` helper both sides call.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: The suite hook in the runner's currency hasher is a hardcoded `if name == "grader"` branch, so any future suite-backed validator silently hashes source-only and never stales on a case edit.
  evidence: `benchmarks/runner.py` `_validator_src_hasher` folds the suite in under `if name == "grader":` while `_VALIDATOR_SOURCES` — the structure a reader consults to learn a validator's complete source set — lists only `grader.py` and `rubric.md`. The comment above that entry claims an ordering guarantee ("grader.py, rubric.md, then the suite folded in by `_grader_suite_sources`") for a tail the structure does not express. A `verify_*` validator later given its own case-backed suite would need this same special case added by hand, and its absence would be silent. Fix: attach an optional suite root to the `_VALIDATOR_SOURCES` entry itself so the folding is data-driven.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: `main()` computes the score and the digest from two separate reads of the suite, so a case edited between them yields a `validator_sha` describing a suite state the committed score was not measured over.
  evidence: `benchmarks/g1/fault-injection/score_grader.py` `main()` calls `score()` at the top (which reads every `case.yaml` via `_suite_case_files`) and `_validator_sha()` only at write time inside the `if not check_only:` branch, re-reading the same files. The window is milliseconds and requires a concurrent edit, so this is a latent correctness gap, not a live defect. Pre-existing in shape — `_validator_sha()` was always called at write time — but the blast radius is new: before this change the digest covered only `grader.py` + `rubric.md`, neither of which `score()` reads, so the two reads could not disagree about the scored population. Fix: compute the digest once before `score()` and reuse it.

- source_spec: `spec-dw-62-63-g1-grader-suite-integrity.md`
  summary: `test_every_break_kind_has_an_and_discriminator_case` reimplements the grader's AND rule from three private helpers instead of asserting through `DeterministicGrader.grade`, so a refactor of `grade()` could leave it green while it tests nothing about the shipped grader.
  evidence: The test imports `_mentions_cause`, `_mentions_object`, and `_normalize` from `grader` and composes them inline as `names_object and not own_cause and foreign_cause`; it never calls `grade()`. `grade()` currently does compose exactly those helpers (`has_object = _mentions_object(...)`, `has_cause = _mentions_cause(...)`, `passed = has_object and has_cause`), so the test is accurate today, and `test_grader_fails_planted_wrong_passes_correct_over_suite` independently exercises the public seam over the same cases — but that backstop is undocumented and incidental. The test needs the decomposed legs to express its own property (own-cause-absent AND foreign-cause-present is not observable from a single `pass_` boolean), so this is a design question, not a mechanical swap. Fix: derive the legs from `grade()` verdicts against synthesized `expected` dicts, or document the coupling to the private helpers.

- source_spec: `spec-dw-11-rate-check-wilson-ci-enforcement.md`
  summary: Neither the `WilsonCI` schema `$def` nor the runtime guard checks that an interval is internally coherent, so a meaningless CI satisfies the "wilson_ci present" invariant at gate exit.
  evidence: Verified against the generated schema and `require_wilson_ci_for_rates`: a report carrying a rate check and `wilson_ci = {"rate": 5.0, "low": 0.99, "high": 0.01, "n": 0, "r": -3}` is accepted by both surfaces. `rate` outside [0,1], `low > high`, negative `r`, `r > n`, and `n == 0` all pass. DW-11 scoped enforcement to CI *presence* (and, after this review pass, member *type*), not value coherence, so this is a boundary the spec deliberately did not cross rather than a regression — but `benchmarks/harness/verdict.py:216` reads `wilson_ci["r"]` as evidence of an R>=10 majority run, and a consumer reading `r = -3` is no better off than one reading a missing `r`. Fix needs its own decision: add `minimum`/`maximum` to the `WilsonCI` `$def` via a bounds manifest in `gen_schemas.py` and matching range checks in the guard, or state explicitly that interval coherence is the producer's responsibility and is asserted where the CI is computed (`usecases/stats.py`) rather than where it is carried.

- source_spec: `spec-dw-11-rate-check-wilson-ci-enforcement.md`
  summary: `measured_kind: "rate"` is accepted on a check whose `measured` is a string or entirely absent, so a check can declare rate semantics while measuring nothing numeric.
  evidence: Verified on both surfaces: a check `{"id": "x", "passed": true, "measured_kind": "rate", "measured": "twelve apples"}` validates against the generated schema, as does the same check with no `measured` key at all. The discriminator's stated purpose is to declare that *its `measured` value* is a rate, but nothing binds the two fields — the same unenforced-prose shape DW-11 was opened to close, one level down. Not caused by this change in the sense that the field is new and has no producer yet; it is the next gap the same mechanism creates. Fix: a second conditional (or a `dependentSchemas` on the `Check` `$def`) binding `measured_kind: "rate"` to `measured` being present and numeric, plus the matching guard leg. Requires deciding whether `measured` should additionally be constrained to [0,1], which interacts with the CI-bounds entry above.

- source_spec: `spec-dw-11-rate-check-wilson-ci-enforcement.md`
  summary: `ReportBanner.wilson_ci` is singular while `checks` is plural, so a report carrying two rate checks is structurally incapable of describing the second, and nothing records the restriction.
  evidence: Verified that two rate checks measuring `0.9` and `0.2` validate against a single banner CI, and that a lone rate check measuring `0.1` validates against `wilson_ci.rate = 0.9` — the enforced invariant is "a CI object exists on the banner", never "the CI describes this rate". The one-rate-per-report limitation this implies is absent from the spec, from `ReportBanner`'s docstring, from `data-contracts-design.md` §12.2, and from any test. Pre-existing in the contract shape (`wilson_ci` has been singular since the type was introduced); surfaced now because DW-11 is the first mechanism that makes multi-rate reports expressible. Fix: document the restriction on `ReportBanner.wilson_ci`, and have the guard raise when more than one rate check is present since the second provably cannot be described — or move `wilson_ci` onto `Check` in a major bump, which is out of scope for an additive change.


- source_spec: `spec-dw-11-rate-check-wilson-ci-enforcement.md`
  summary: A `wilson_ci` carrying `NaN` or `Infinity` is accepted by both enforcement surfaces, and the resulting report serializes to text no strict JSON parser will read back.
  evidence: Verified against both surfaces after this review pass: a rate check plus `wilson_ci = {"rate": nan, "low": inf, "high": 0.95, "n": 30, "r": 27}` passes `require_wilson_ci_for_rates` silently and validates against the generated schema, because `isinstance(nan, float)` is `True` and JSON Schema `"number"` places no finiteness constraint. Two consequences compound: `benchmarks/harness/verdict.py:216` compares `wilson_ci["r"]` numerically and every comparison against `NaN` is `False`, so a non-finite CI silently clears a gate threshold; and `json.dumps` emits bare `NaN`/`Infinity` literals, which are invalid JSON per RFC 8259, so a report that passed both surfaces cannot be re-read by a strict parser (Python `json` accepts them back by default, which hides the defect in-repo). Distinct from the CI-bounds ledger entry above: that one concerns in-domain-but-incoherent values (`rate: 5.0`, `low > high`), whereas these values are not real numbers at all and break serialization rather than interpretation. Fix: add `math.isfinite` to the guard predicate (`math` is stdlib, so the `contracts/` stdlib-only rule holds) and emit a finiteness constraint on the `WilsonCI` numeric members, or record explicitly that producers own finiteness and assert it in `usecases/stats.py` where the CI is computed.

### DW-64: Follow-up review still recommended for dw-dw-11-rate-check-wilson-ci-enforcement after the damping cap was spent
origin: review-budget-followup
source_spec: `spec-dw-11-rate-check-wilson-ci-enforcement.md`
severity: low
reason: The follow-up-review damping cap (limits.max_followup_reviews = 1) was spent with the story finalized (status: done, verify green) while the review pass still recommended an independent follow-up. The work was committed by bmad-loop run 20260730-192356-ac65; this entry preserves the lingering recommendation for a deliberate later review.
status: done 2026-07-31
resolution: the recommended independent review was performed directly (two blind reviewers, no shared context, dispatched synchronously) and acted on in commit fcd6ffd. Both converged on the same top finding, verified before acting: no producer set `measured_kind` and no non-test caller invoked `require_wilson_ci_for_rates`, so DW-11's enforcement could not fire on any real report. `benchmarks/runner.py::_exit_case_reports` — the one producer of a real `banner.wilson_ci` — now calls the guard, and the guard rejects intervals that cannot exist (non-finite, proportion outside [0,1], bounds unordered, n<=0, r outside [0,n]). Reviewer findings left deliberately unaddressed, each filed below: measured_kind is not bound to the type of `measured` (DW-67); a single banner CI cannot describe two distinct rate checks (DW-68); the CONDITIONALS generator framework and its unreachable branches are speculative complexity (DW-69).

### DW-67: `measured_kind: "rate"` is not bound to the type of `measured`, so a check can declare a rate while carrying a non-numeric measured value.
origin: review-adversarial-general, review-edge-case-hunter (DW-64 review), 2026-07-31
location: src/freecad_buddy/contracts/report.py
reason: `Check.measured` is typed `float | str | bool | list | None` and `measured_kind` is declared independently, so a check with `measured: "not-a-number"` and `measured_kind: "rate"` passes both the schema and the runtime guard. Both reviewers confirmed this by probe. The discriminator is the sole load-bearing signal of the rate/wilson_ci rule, so leaving it unconstrained means a producer can satisfy the letter of the rule while describing something that is not a rate. Fix: constrain the schema so `measured_kind: "rate"` implies a numeric `measured` in `[0, 1]`, and mirror it in the guard.
status: done 2026-08-01
resolution: `_non_rate_measured_ids` runs in `require_wilson_ci_for_rates` and raises when a check declares `measured_kind: "rate"` while its `measured` is not a number in `[0, 1]`. Booleans are rejected explicitly, because `bool` subclasses `int` and `True` would otherwise read as the rate 1.0; `nan` and the infinities are rejected by the same range test. The constraint is scoped to the rate discriminator, so a count or text check may still measure a string or a list.

Covered by four tests, two of them falsified by stubbing the helper to return no offenders: a non-numeric `measured` (string, None, list, True, False), one outside the unit interval (-0.1, 1.1, nan, inf), the inclusive bounds 0 and 1, and a non-rate discriminator carrying an arbitrary value. The schema half of the entry's fix is not done — the runtime guard now rejects what the schema still admits.

### DW-68: A report with two distinct rate checks is satisfied by one banner-level `wilson_ci`, so the second rate silently inherits the first's interval.
origin: review-adversarial-general, review-edge-case-hunter (DW-64 review), 2026-07-31
location: src/freecad_buddy/contracts/report.py, data-contracts-design §12.2
reason: `banner.wilson_ci` is a single object but the rate antecedent fires on any rate-marked entry across `checks` and `warnings`. Two rate checks with different denominators are both "covered" by one arbitrary interval and both surfaces call that correct; `_rate_check_ids` even de-duplicates the ids. Not reachable today (only one rate producer exists), but the contract cannot express the second rate it encounters. Fix needs a design decision: either a per-check CI, or an explicit rule that the banner CI describes the tier and checks may not each carry their own rate.
status: done 2026-08-04
resolution: ruled by the operator — the banner CI describes one rate, and a report may declare at most one rate check. `require_wilson_ci_for_rates` now refuses a report carrying more.

Counted by occurrence, not over `_rate_check_ids`, which de-duplicates: two checks sharing an id are still two rates and one interval, and a rule counting distinct ids would let that pair through. Pinned by its own test.

Re-verified the entry's "not reachable today" claim before acting, because this session changed rate producers: `g2_collect.py:51` remains the only `measured_kind: "rate"` producer and each `_rate_report` carries exactly one rate check — G2.2's second check is a `_failed_check`, not rate-marked. The full suite passes unchanged with the rule in place, which is the evidence that no real producer violates it.

### DW-69: The `CONDITIONALS` schema-generator framework is a five-key generic mechanism serving one entry, with an unreachable `_non_null` fallback and a test that exercises a monkeypatched mock.
origin: review-adversarial-general (DW-64 review), 2026-07-31
location: scripts/gen_schemas.py
reason: `CONDITIONALS` plus the `_conditional` builder, `_ref_props`, `_non_null`, and `_enum_members` exist to emit one `if`/`then` for `ValidationReport`. `_non_null`'s empty-`branches` fallback is unreachable at the only live call site and incoherent in both directions it could be reached from (redundant `not` when there was no `anyOf`; an unsatisfiable schema when the fragment was null-only). `test_generator_conditional_guard_raises_on_clobbering_root_key` monkeypatches `_conditional` to return a hijacked dict, so it proves only that a hand-written lambda trips the clash guard the real builder cannot trip. CLAUDE.md §2 forbids single-use abstractions and error handling for impossible scenarios. Fix: delete the unreachable fallback and the mock-only test; consider collapsing the framework to a literal conditional unless a second entry is imminent.
status: done 2026-08-01
resolution: `_non_null`'s empty-`branches` fallback is deleted, and `test_generator_conditional_guard_raises_on_clobbering_root_key` — which monkeypatched `_conditional` to return a hijacked dict and so proved only that a hand-written lambda trips a guard the real builder cannot trip — is removed.

Unreachability was confirmed against the generated artifact rather than by reading: the one live call site passes `ReportBanner.properties.wilson_ci`, whose fragment is `anyOf: [{$ref: WilsonCI}, {type: null}]`, so exactly one branch survives the null filter and `len(branches) == 1` always holds. Re-running `gen_schemas.py` after the deletion produces byte-identical output for every schema, which is what proves the removed code was dead.

The entry's third suggestion — collapsing the five-key `CONDITIONALS` framework to a literal conditional — is not done. It is a larger change to the generator's shape, and unlike the two deletions it is not provable by a no-op diff.

### DW-65: build_export_fault_fixtures.py still carries the argv-based rebuild-on-import hazard DW-60 removed from the G1 generator
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-dw-60-broken-docs-import-guard.md`
severity: medium
location: benchmarks/g0/export-fault-injection/build_export_fault_fixtures.py (`_is_top_level_script`, lines 549-566)
reason: DW-60 replaced the argv/`__file__` heuristic in the G1 broken-doc generator with an explicit `FREECAD_BUDDY_BUILD_BROKEN_DOCS=1` env opt-in, so import is side-effect-free by construction. The G0 export-fault generator still guards its module-level `build_all()` by matching `Path(sys.argv[1]).resolve()` against `__file__` — verified byte-identical in shape at review time — so any harness importing it for its case list while `argv[1]` happens to be that file's own path would silently overwrite the committed export fixtures. The defect class is now closed in one of two generators while the shipped G1 README and docstring describe the opt-in as the convention, which a reader will reasonably assume is repo-wide. Three further copies of the same heuristic exist (`benchmarks/g0/fault-injection/score_verify_shape.py`, `benchmarks/g0/export-fault-injection/score_export_verify.py`, `benchmarks/g0/collect_evidence_infc.py`), though those are scorers/collectors that do not overwrite committed fixtures, so only the generator carries the destructive consequence. Pre-existing and outside DW-60's stated scope (its intent names only the G1 broken-doc generator). Fix: the same one-line env-flag opt-in (e.g. `FREECAD_BUDDY_BUILD_EXPORT_FAULTS=1`) plus an import-safety test mirroring `tests/infc/test_broken_docs_g1.py`, and a decision on whether to unify the convention across the remaining three call sites.
status: done 2026-07-31
resolution: resolved by commit 69372c4. The argv heuristic is replaced by an explicit `FREECAD_BUDDY_BUILD_EXPORT_FAULT_FIXTURES=1` opt-in (plus `__name__ == "__main__"` so a direct run still works), matching the DW-60 convention. The same fix was applied to all three remaining copies named in this entry rather than only the destructive one, so the defect class is now closed repo-wide. `tests/infc/test_g0_import_safety.py` covers all four.

### DW-66: Two argv-heuristic modules are imported by the same in-FreeCAD suite process, making the DW-60 pattern reachable rather than hypothetical
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-dw-60-broken-docs-import-guard.md`
severity: medium
location: benchmarks/g0/fault-injection/score_verify_shape.py (lines 324-338), benchmarks/g0/collect_evidence_infc.py (lines 190-198), imported by tests/infc/test_fault_score.py:17, tests/infc/test_fault_score_parser.py:16, tests/infc/test_g0_evidence.py:27
severity_note: distinct from DW-65, which records the destructive G0 export *generator*; this entry records the reachability evidence for the remaining copies
reason: DW-65 filed the surviving argv heuristic in the G0 export generator on the grounds that it overwrites committed fixtures, and set the other three copies aside as scorers/collectors without destructive consequence. This pass verified something DW-65 did not record: two of those three modules are imported by `tests/infc` test modules that run inside the same `FreeCADCmd tests/run_tests.py` process, whose `sys.argv[1]` is `tests/run_tests.py`. The module-level guard therefore evaluates on every suite run and fails to fire only because that argv value happens not to match those files' paths — exactly the accidental coupling DW-60 was filed to remove, now demonstrated live in the suite rather than argued in the abstract. Any change to how the runner is invoked (a wrapper passing a different `argv[1]`, direct `FreeCADCmd benchmarks/g0/fault-injection/score_verify_shape.py`, or a future harness importing these for their parsers) flips a guard that no test covers. `grep -rn "_is_top_level_script"` confirms five surviving copies repo-wide including `tests/run_tests.py` itself, which spec DW-60 **Never** places out of scope. Fix: convert the two suite-imported copies to the same explicit env-flag opt-in and add import-safety coverage, or — if their module-level bodies are genuinely non-destructive — replace the heuristic with a plain `if __name__ == "__main__"` plus a documented `FreeCADCmd -c` entry point, so no argv coupling remains anywhere in `benchmarks/`.
status: done 2026-07-31
resolution: resolved by commit 69372c4 together with DW-65. Reachability was confirmed rather than assumed: reverting `score_verify_shape.py` to the argv guard fails the new import-safety test with a *changed* `validators.yaml` digest, so the suite run really did rewrite the registry. All four modules now use per-module env opt-ins.

### DW-70: TNP guard produces only BROKEN — REPOINTED, DROPPED, RE_BASELINED and per-reference PASS are unreachable
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: high
location: src/freecad_buddy/usecases/tnp_guard.py (`audit_references`), src/freecad_buddy/contracts/mutation.py (`RefVerdict`)
reason: Story 3.2 deliberately scopes the guard to Layer 0 (its spec **Never** section assigns Layer 1 mapped-name diff and Layer 2 `getElementHistory` to Story 3.5), and the closed `RefVerdict` enum ships all six members now because the wire vocabulary is contracts-owned. The consequence a reader will not expect: on the supported path the audit compares nothing against its `snapshot` argument, so a mutation that repoints `Pad.Profile` from a mapped name to a different element leaves every object `isValid()`, the audit returns `CLEAN`, and `post_verify` commits it. The `RE_BASELINED` exclusion in `post_verify`'s failing-finding filter and the `ElementMapVersion` re-baseline rule (verification-design §3.4) are likewise inert because nothing emits that verdict. This pass added a missing-element sweep so `?`-marked unresolved references are caught, which closes the loudest hole, but silent re-points remain invisible until 3.5. Fix: Story 3.5 implements the per-entry comparison; until then no caller should read a `CLEAN` TNP verdict as evidence that references survived a mutation.
status: done 2026-07-31
resolution: resolved by story 3.5 (re-derived after the first implementation was reverted on an intent gap; see `docs/decisions/014-tnp-intended-target-is-what-the-op-wrote.md`). `audit_references(doc, snapshot, written)` now runs Layer 1 (per-entry resolution, mapped-name, geometric-witness and entry-count diff, plus the `ElementMapVersion` re-baseline branch) and Layer 2 (`getElementHistory` source-ancestry cross-check over the entries Layer 1 left ambiguous). All six `RefVerdict` members are reachable and each is proven by an executable in-FreeCAD test in `tests/infc/test_tnp_guard.py` (36 cases) built on a PartDesign body whose pad carries a real 30-entry element map — a `Part::Box` has `ElementMapSize == 0` and would have exercised nothing. Measured verdict coverage: `PASS` at layers 1 and 2, `BROKEN` at layer 1 (non-resolving entry, deleted owner) and layer 0 (a `?`-marked link), `REPOINTED` at layer 1 (mapped-name change, witness move, entry gain) and at layer 2 (divergent ancestry on an entry whose name and witness both coincide — the `must_not_be_caught_by: layer_1_witness_comparison` case), `DROPPED` at layer 1 with entries-before/after counts in `detail`, `RE_BASELINED` at layer 1 which reports but does not fail. **The exemption is keyed to the value the op wrote, never to reference ownership**: `run_mutation` captures the references once more immediately after the op returns and before `recompute()`, and a record is exempt only when its live entry names equal the ones the op assigned. The `record["owner"] in touched` test the first implementation shipped is absent, and pinned absent by a contract test — it exempted `Fillet.Base` on every `feature_fillet` and so disabled the dressup silent-drop detector outright. Resolution is never exempted: an op-written reference that stops resolving is still `BROKEN`. Mutation-tested: reintroducing the owner-level exemption fails three tests including the end-to-end rollback case, disabling the count check fails five, and disabling the Layer-2 divergence check fails one. Two measured FreeCAD facts drove the capture design: link properties store the *indexed* subname, so the mapped shadow is resolved via `getElementMappedName` at capture time (without it every mapped-name re-point is invisible), and a whole-object link stores the subname `""` (measured on `PartDesign::Plane.AttachmentSupport`), which names no element and passes before the resolution check. Witness design: sub-shape type plus bounding-box corners, compared with an epsilon floored at the element's own `Shape.getTolerance`, written `not (delta <= tol)` so a NaN coordinate reads as moved; `CenterOfMass` is excluded because `Part.Vertex` has none, and `Shape.hashCode()` is banned and pinned banned by a contract test.

### DW-71: `run_mutation`'s snapshot-restore path returns a new document object that no registry rebinds
origin: review-edge-case-hunter
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: high
location: src/freecad_buddy/usecases/transaction.py (`_restore_from_snapshot`, `run_mutation` return), src/freecad_buddy/usecases/documents.py (`DocumentRegistry._by_handle`)
reason: The snapshot restore closes the original document and reopens it from the `saveCopy`, minting a new object (and a new immutable `Name`). `run_mutation` returns `(document, envelope)` precisely so the call site can rebind, but `DocumentRegistry` has no rebind method, so `_by_handle[handle]` still maps to the closed object. No caller exists yet — Story 3.2 ships the runtime, not the tools — so nothing is broken today; the first `sketch_*`/`feature_*` tool (Stories 3.3/3.4) inherits a live footgun where every post-rollback call on that handle touches a deleted document. `_restore_from_snapshot` also re-points `restored.FileName` at the user's original path, so a later `document_save` would write snapshot content over the user's file. Fix: add `DocumentRegistry.rebind(handle, document)` and make it the documented obligation of every mutation tool call site, and decide whether `FileName` should be cleared instead of preserved.
status: done 2026-07-31
resolution: resolved by story 3.3. `DocumentRegistry.rebind(doc, document)` (documents.py) replaces the object a handle holds under the registry lock and raises `ValidationError` on an unknown handle; `usecases/sketches._sketch_mutation` is the single bracket helper every one of the eight `sketch_*` tools routes through, and it calls `rebind` on every exit path, not only the rollback one. `tests/infc/test_sketch_tools.RegistryRebindTest` forces the snapshot-restore escalation (abort restores cleanly on FreeCAD 1.1.x, so the re-hash is made to disagree once) and asserts the handle then resolves to the reopened live document and that the next tool call on it succeeds; `tests/external/test_sketch_contract` pins that `rebind` is called exactly once in the module so no tool can bypass the helper. **`FileName` decision: preserved, deliberately not cleared.** The snapshot is a `saveCopy` of the pre-mutation state and the restore is only accepted after the fingerprint proves equality with `fp_before`, so a later `document_save` writes exactly the content the user would have saved immediately before the mutation — not foreign data. Clearing `FileName` would instead break `document_save`, whose registry `_transient` flag still says the document has a save target; the overwrite hazard the entry describes does not survive the fingerprint proof that gates the path.

### DW-72: No G2 fault scorer or criteria collector is wired, so nothing scores the mutation runtime
origin: review-adversarial-general
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: medium
location: benchmarks/runner.py (`_FAULT_SCORERS` lines 75-77, `_collect_report` line 318), benchmarks/_registry/validators.yaml
reason: `_FAULT_SCORERS` has no `G2` entry, so `runner faults G2` still raises `UsageError`, and all six G2 criteria fall through `_collect_report` to `not_collected_report`. There is also no `run_mutation` or `assertions` row in `validators.yaml` and no `_VALIDATOR_SOURCES` entry, so the rollback and assertion validators cannot produce a citable sensitivity/false-alarm figure and editing them will not stale any score — the exact protection the registry exists to give (NFR2). Story 3.2's task list did not name these files, and G2.1/G2.2 cannot be scored end-to-end until an actor can drive a mutation tool, so this is correctly later work rather than a gap in this story. Fix: wire a G2 scorer plus registry rows when Stories 3.3/3.4 land the first driveable mutation tools, before any G2 pass rate is quoted.
status: done 2026-08-01
resolution: superseded — every claim is now false against the working tree. `_FAULT_SCORERS` carries a `G2` entry (runner.py:77) pointing at `benchmarks/g2/fault-injection/score_g2_validators.py`, which exists; `validators.yaml` carries both an `assertions` and a `run_mutation` block; and `_VALIDATOR_SOURCES` carries entries for both (runner.py:113-114). `faults G2` runs and writes the registry. The surviving blocker is DW-73: no `planted_op` resolves to a callable, so every validator reports NOT SCORED rather than a number.
reassessed: 2026-07-31 (story 3.3) — still blocked, now with a measured reason rather than an anticipated one. Story 3.3 lands the first driveable mutation tools, so the entry's own trigger condition was tested against the suite. Counted directly: **24 of the 28 G2 fault cases still declare `fixture: pending`** and cannot be materialized by sketch tools alone. By `targets_validator`, 11 cases (`tnp/`, `coincidental-hash/`, `dressup-drop/`) target `audit_references`, which DW-70 records as emitting only `BROKEN` until Story 3.5 implements Layers 1–2 — scoring them now would measure a guard that structurally cannot produce the REPOINTED/DROPPED verdicts 8 of them expect. A further 13 (`wrong-parameter/`) target `assertions@harness.assertions.evaluate` over pad/pocket/fillet/hole/pattern/mirror/revolve fixtures, none of which sketch tools can build — those need `feature_*` from Story 3.4. Only the 4 `rollback-boundary/` cases have committed fixtures and target `run_mutation`, and every one of their `planted_op` identifiers still resolves to nothing (DW-73), so even that suite would score zero cases today. Wiring a `G2` scorer against 4/28 reachable-but-unimplemented cases would produce a sensitivity figure over a population that is not the suite, which NFR2 exists to prevent. Unchanged fix, now precisely gated: land the scorer with DW-73's ops once Story 3.4 supplies `feature_*` fixtures and Story 3.5 supplies a guard that can emit more than `BROKEN`. No G2 pass rate may be quoted before then.
reassessed: 2026-07-31 (story 3.5, re-derived) — one of the two remaining gates is now closed, the other is not, so this stays open. Re-counted against the working tree: `find benchmarks/g2/fault-injection -name case.yaml | wc -l` = **28** cases (DW-93's "29" was an overcount), of which **24 still declare `fixture: pending`** — unchanged by this story, which deliberately proves the layers by in-FreeCAD unit tests over documents the tests build rather than by materializing fixtures. Per-suite split: `tnp/` 8 + `dressup-drop/` 3 + `coincidental-hash/` 2 + `wrong-parameter/` 11 + `rollback-boundary/` 4 = 28. By `targets_validator`: **13 target `audit_references`**, and the verdict-space objection against those is now **retired** — DW-70 is resolved and every verdict those 13 declare (`DROPPED`@1, `BROKEN`@0, `BROKEN`@1, `REPOINTED`@2, `PASS`, `RE-BASELINED`) is emitted by the guard with executable coverage. **11 target `assertions@harness.assertions.evaluate`** and were unblocked by Story 3.4. **4 target `run_mutation`** and remain blocked: their `planted_op` identifiers (`nested_open_transaction_then_raise`, `sketch_on_datum_plane_then_raise`, `add_solid_then_raise`, `add_solid`) still resolve to no callable anywhere in the repo — re-grepped this pass, 0 hits each — so DW-73 stands unchanged, and DW-89 still blocks hash-proving any rollback fixture built on a PartDesign Body. The blocking set narrowed from {DW-70, DW-73, DW-89} to {DW-73, DW-89}. Per this story's **Never** clause no `_FAULT_SCORERS` entry, no `validators.yaml` row and no G2 pass rate were touched or quoted. One suite-vocabulary mismatch was observed and deliberately **not** edited (AD-13 — the suite is independent): `g2-fault-tnp-control-elementmap-version-bump` declares `expected_verdict: "RE-BASELINED"` with a hyphen while the contract enum member is `RE_BASELINED` with an underscore; the scorer landing with DW-72 must reconcile the two spellings rather than assume a match.

### DW-73: The four rollback-boundary `planted_op` identifiers are implemented nowhere and validated by nothing
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: medium
location: benchmarks/g2/fault-injection/rollback-boundary/*/case.yaml (`planted_op`)
reason: Materializing the fixtures required naming the op that plants each fault (`nested_open_transaction_then_raise`, `sketch_on_datum_plane_then_raise`, `add_solid_then_raise`, `add_solid`); none resolves to a callable anywhere in the repo, and no test asserts they do. Because the fixtures are now committed, `check_provenance`'s pending exemption no longer applies and the cases *look* complete, trading a declared-and-gate-checked gap (`fixture: pending`) for an unchecked one. Fix: land the ops with the G2 scorer (DW-72) and add a test asserting every `planted_op` resolves, mirroring how G0/G1 pin their `targets_validator` values.
status: done 2026-08-01
resolution: resolved by commit 5615db5. `planted_ops.py` implements all 28 ops against `run_mutation`'s op contract, so each fault is planted through the production bracket rather than by hand-editing the document. Six ops cannot be driven on this build and each says why, measured rather than assumed — notably FreeCAD#6031 does not reproduce on 1.1.0 (a nested openTransaction plus one abortTransaction restores the object set exactly), and `Part::MultiFuse.Shapes` is a PropertyLinkList with no subelement to re-point.

### DW-74: `g2-fault-rollback-6031-sketch-on-plane` expectation was re-pointed to measured behaviour, weakening the suite
origin: review-adversarial-general
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: medium
location: benchmarks/g2/fault-injection/rollback-boundary/g2-fault-rollback-6031-sketch-on-plane/case.yaml
reason: The case was authored expecting `rolled_back_via_snapshot`; measured against the real runtime on FreeCAD 1.1.1 abort *does* restore the sketch, so it yields `rolled_back_verified`. The implementation recorded the measured value and added an `expected_path_by_build` map holding both outcomes rather than faking the fault — the honest handling — but the result is a `planted_defect` whose expected outcome is now the clean fast path, behaviourally identical to its own `PASS_CLEAN` control, which inflates sensitivity if scored naively. `expected_path_by_build` is read by no scorer or test. Contributing cause worth checking first: the fixture generator creates a PartDesign Body via `addObject` only, and Origin datum planes are created by the GUI command, so the sketch-on-plane op may have had no datum plane to attach to — i.e. the measurement may be a fixture artifact rather than a build property. Fix: verify the fixture carries Origin planes, then either author an op that reproduces the #6031 boundary on 1.1.x or mark the case unreachable on this build. Human decision at G2.2 scoring time.
status: done 2026-08-02
resolution: ruled by the operator — mark the case unreachable on this build rather than author a replacement fault.

**The entry's contributing-cause hypothesis is disproved.** It suspected the measurement was a fixture artifact: that the generator built the Body with `addObject` only, leaving no Origin datum plane for the sketch to attach to. Opened the committed `fixture.FCStd` and read its object list — it carries `Origin`, `XY_Plane`, `XZ_Plane`, `YZ_Plane`, the three axes and the origin point. The fixture is complete, so the measurement is a genuine property of FreeCAD 1.1.x, not a missing datum.

No code change was needed: both #6031 ops are already in `planted_ops.UNDRIVEABLE` with their measured reasons, so the scorer excludes them from the population and reports `run_mutation` as `not_scored` rather than counting them as misses. That is what keeps the sensitivity honest — the concern the entry raised about naive scoring does not apply to the scorer as built.

Authoring a replacement fault was rejected: it would mean planting a defect this build does not have, which grades the guard against a fiction. If a future FreeCAD reintroduces the #6031 boundary, the case and its `expected_path_by_build` map are already in place to score it.

### DW-75: `hole_through` compares a hole wall's extent to the whole solid's extent, not the material thickness at the hole
origin: review-adversarial-general
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: medium
location: benchmarks/harness/assertions.py (`_measure_hole_through`, `_extent_along`)
reason: The primitive tests `wall >= solid - tol` where `solid` is every vertex of the shape projected onto the hole axis. On a stepped, filleted or otherwise non-prismatic part the solid's axial extent exceeds the local thickness the hole must clear, so a correctly through-drilled hole grades blind; conversely a blind hole in a thin local boss on a thick part can pass as through. `_extent_along` also returns `0.0` for fewer than two points, so a seamless full-cylinder wall with no vertices reads as blind. The two dev cases using it (`g2-dev-013-pocket`, `g2-dev-023-hole`) target flat plates where the approximation holds, so nothing is mis-graded today. Fix: measure thickness along the hole axis at the hole (ray/section against the solid) before any non-prismatic case uses this primitive; `verification-design.md` §7.2 owns the `hole_through` definition, so the reconcile belongs there.
status: done 2026-08-01
resolution: resolved by commit 7eea236. `_local_material_extent` intersects the hole's own cylindrical surface with the solid via `Shape.common()` and measures the axial span that survives, so the comparison is against local material rather than the whole solid's projection. Measured on a 40x40x30 block fused to a 40x40x5 ledge: the through bore read wall=5 against solid=30 and graded blind; it now reads a 5 mm local span. The hole AXIS line cannot be used — `common()` on it returns 0 edges because the axis runs inside the bore. `_extent_along` now returns None rather than 0.0 for fewer than two points.

### DW-76: `_is_hole_wall`'s radial probe collapses four distinct failures into `False` and misses thin walls
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: medium
location: benchmarks/harness/assertions.py (`_is_hole_wall`)
reason: The probe steps up to 0.5 mm radially outward and asks `shape.isInside`, so a hole within ~0.5 mm of a part edge probes outside the material and is not counted — `count_cylindrical_holes` then under-reports and the case fails with no diagnostic. The same bare `False` is returned when `valueAt` raises, when `ParameterRange` is short, and when `isInside` is unsupported, so an operator cannot distinguish a wrong actor from a grader limitation. A near-zero `Radius` also collapses the step toward 0 and leaves the probe on the surface. Fix: scale the step to the local wall thickness, clamp it away from zero, and return a distinguishable "ungradeable" outcome rather than a geometry verdict.
status: done 2026-08-01
resolution: resolved by commit 7eea236. The probe samples 9 angular positions (odd, so no tie) and requires a majority, so a hole within 0.5 mm of an edge is still counted. Each of the four conditions that previously returned a bare False — `valueAt` raising, a short `ParameterRange`, `isInside` unsupported, a genuine boss — is now distinguished, and the first three raise `UnmeasurableGeometry`, which `evaluate` maps to an INVALID_INPUT check so a grading failure is reported rather than counted as 'not a hole'.

### DW-77: `run_mutation` leaves the bracket unguarded outside the `op`/`recompute`/`post_verify` try
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: medium
location: src/freecad_buddy/usecases/transaction.py (`run_mutation`, `_prove_rollback`)
reason: Only `op()`, `recompute()` and `post_verify()` run inside the `try`. Six calls that can raise sit outside it: `saveCopy` (disk full, unwritable temp), the pre-bracket and post-commit `fingerprint()` (raises `SerializerUnavailable` on a shape exposing neither exporter), `commitTransaction`, the post-abort `abortTransaction`/`recompute`, and the `fingerprint()` inside `_prove_rollback`. Each escapes `run_mutation` raw: the caller gets a bare exception with no `MutationBlock`, the `before` audit line is already written with no matching `after`, and the `FCB_TMP_snap_*` directory leaks. The post-commit case is the worst — the document is already permanently mutated when it fires. Not reachable through any current caller (Stories 3.3–3.7 own the typed ops that could produce such a shape) and no I/O-matrix row covers it, so it is a hardening gap rather than a live defect. Fix: wrap the bracket so every exit path returns an envelope and deletes or reports the snapshot, and add matrix rows for snapshot-unavailable and fingerprint-unavailable.
measured: 2026-08-01 — fault-injected each site under FreeCADCmd before implementing, and this entry's text is partly wrong. A transaction is genuinely left OPEN, but only by a failing `commitTransaction`. `saveCopy` raises BEFORE `openTransaction` (transaction.py:474 precedes :476), so it leaks the snapshot dir but leaves no open transaction. The pre-bracket `fingerprint()` leaks nothing. The worst case is the post-commit `fingerprint()`: the document is already permanently mutated while the caller gets a bare exception and a leaked snapshot. All four escape raw rather than returning the closed-status envelope the contract promises.

status: done 2026-08-01
resolution: resolved by commit cd0376b. Setup, commit and the post-commit fingerprint each run in a guard that returns an envelope instead of raising. Fault injection corrected this entry's text — see the `measured:` line above. `abortTransaction` is safe to call unconditionally in the commit guard (App/Document.cpp:622-639 no-ops with no active transaction). A failed post-commit fingerprint reports `rolled_back: False` and KEEPS the snapshot, because the mutation landed and restoring is an operator decision.

### DW-78: `post_verify` reports `is_valid`/`fully_constrained` as assertions on short-circuit paths
origin: review-adversarial-general
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: low
location: src/freecad_buddy/usecases/transaction.py (`post_verify`, `_block`)
reason: On the `verify_sketch` failure paths `_block(True, True, ...)` hardcodes `is_valid=True`, and on every `verify_shape` failure path `fully_constrained` is passed `None`. `PostVerifyBlock` documents `fully_constrained: None ⇔ no sketch involved`, so a mutation whose pad failed `verify_shape` before the sketch loop ran reports "no sketch involved" when one was touched; likewise an op touching only a sketch reports `is_valid=true` without any shape having been graded. Both are unmeasured values presented as measurements, which the module docstring says it never does. Consequence is confined to how a consumer reads a block that already carries `passed=false` plus a naming `explanation`, so no verdict changes. Fix: add an explicit not-measured encoding distinct from `None`-means-no-sketch, which needs a contracts change and therefore a spec decision.
status: done 2026-08-04

resolution: resolved by commit af15cb8. `PostVerifyBlock.is_valid` and `fully_constrained` gain an explicit `"not_measured"` value, distinct from `None`, applied at the four short-circuit sites where the grading loop never ran.

Four sites, not the three the entry describes. The `if invalid:` gate at `transaction.py:220` also returns above both loops, so its `fully_constrained` is equally unmeasured — while its `recompute_clean=False` and `is_valid=False` stay real, because `_invalid_objects` measured them. At the `verify_sketch` raise both fields become `"not_measured"`, since no shape was graded either. The measured paths are untouched.

The boundary held. Three pre-existing tests read `fully_constrained` and two use `assertFalse`, which passes for `None` but fails for a truthy string; all three drive the path where the value is the measured conjunction. None was modified — editing them would have hidden a sentinel leaking onto a path that did measure, and the review checked for exactly that.

### DW-79: `MutationBlock` is `total=False` while its JSON Schema marks six fields required
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-3-2-mutation-protocol-runtime.md`
severity: low
location: src/freecad_buddy/contracts/mutation.py, src/freecad_buddy/contracts/jsonschema/mutation.schema.json
reason: Every field of `MutationBlock`, `PostVerifyBlock`, `TnpAuditBlock` and `RefFinding` is optional to the type checker (`total=False`, with `# required` only as a comment), while the generated schema lists six as `required`. A producer omitting `rollback_proven` type-checks clean and fails only at wire validation; the same split is why `params_digest` could be declared and pinned by a test yet never populated until this pass. The schema also sets no `additionalProperties: false`, so a misspelled field validates while the real one silently defaults. Fix: split the required keys into a `total=True` base class per block and close the schema objects — a contracts-wide change affecting the other generated schemas, so it wants one deliberate pass rather than a drive-by.
status: done 2026-08-04
ruling 2026-08-03: fix as option A — split the required keys into a `total=True` base class per block and close the schema with `additionalProperties: false`. The type/schema split is proven, not argued: an empty `MutationBlock` type-checks clean while the schema rejects it with `'transaction_id' is a required property`, and `additionalProperties` is measurably absent, so a misspelled field is accepted and the real one silently defaults.

The operator's wider principle — the wire contract mirrors FreeCAD's own optionality — does not apply to these four blocks: `MutationBlock`, `PostVerifyBlock`, `TnpAuditBlock` and `RefFinding` have no FreeCAD counterpart, and `transaction_id`/`rollback_proven` are bridge-invented. By that principle they are ours to decide, so the required set stays as the schema already declares it. The principle is recorded in CLAUDE.md and audited separately by DW-104.

resolution: resolved by commit f4df065. The four blocks split into `total=True` bases carrying their required keys plus `total=False` subclasses for the optional ones, so the type states what a `# required` comment only claimed: `MutationBlock` 6 required, `PostVerifyBlock` 5, `TnpAuditBlock` 3, `RefFinding` 4. A parametrized test pins each against `gen_schemas.REQUIRED_FIELDS` so the two cannot drift.

The schemas also close with `additionalProperties: false`, which the generator had no support for. Closure is opt-in via a `CLOSED_TYPES` manifest rather than a blanket default, because closing a type is a breaking change for any producer sending an extra field. Both object-body builders needed it — `_register_def` for `$defs` and `build_schema` for the wire root, which never calls `_register_def`; changing only the first would have left `MutationBlock` open as its own root, the one place it matters.

`geometry-diff.schema.json` closes too, and that is correct rather than collateral: `GeometryDiff.tnp_precheck` is a `TnpAuditBlock` filled by the same producer, so a misspelled field is rejected in both wire paths.

A third disagreement surfaced while planning and is fixed by the same change: `PostVerifyBlock.fully_constrained` was already required by the manifest and the schema while carrying no `# required` comment. That is the argument for stating requiredness in the type rather than fixing instances.

One test defect worth recording. The misspelling test first used `{}` for its nested blocks, which fail their own `required` checks, so it was rejected whether or not the root was closed — it passed for the wrong reason and could not falsify the closure. Measured both ways: with valid nested blocks the typo alone is rejected when closed and accepted when open. A `test_a_valid_mutation_block_is_accepted` guard now fails loudly if the fixture stops being valid.

### DW-80: `sketcher_available()` caches a transient import failure for the process lifetime
origin: review-adversarial-general
source_spec: `spec-3-3-sketch-tools.md`
severity: medium
location: src/freecad_buddy/usecases/shim.py (`sketcher_available`)
reason: The probe is `lru_cache(maxsize=1)` over no arguments and catches bare `Exception`, so a single failed `import Sketcher` pins `False` until the process restarts. `warm_capability_probes` runs it at startup, which is exactly when a GUI addon bootstrap is most likely to hit a partially-initialised module or an unloaded workbench. The consequence is total for the story's surface: every `sketch_*` call raises `ValidationError: Sketcher is unavailable on this FreeCAD build` and `query_capabilities` reports `sketcher_available: false` for the rest of the session, with no way to clear it short of restarting FreeCAD. The other cached probes (`element_map_available`, `serializer_tag`) interrogate stable build properties; Sketcher availability is load-order-sensitive in a way those are not, so the shared caching idiom does not transfer cleanly. Not reachable in headless runs, where the import order is fixed — which is why it survived the test suite. Fix: either cache only the successful result and re-probe on failure, or expose a cache-clear the addon bootstrap calls once the workbench list has settled.
status: done 2026-08-01
resolution: resolved by commit 8106eb9. `sketcher_available` no longer caches a failure: the `lru_cache` is replaced by a `_sketcher_probed_ok` flag set only on success, so a probe that fails while the workbench is still loading is re-run on the next call instead of disabling every sketch tool for the life of the process.

### DW-81: Two structural tests grep source text where a behavioural assertion is needed
origin: review-adversarial-general
source_spec: `spec-3-3-sketch-tools.md`
severity: low
location: tests/external/test_sketch_contract.py (`test_the_sketch_use_case_never_opens_a_transaction_itself`, `test_every_sketch_tool_rebinds_the_document_through_the_one_bracket_helper`)
reason: Both assert over the module's source string rather than its behaviour: the first checks the substrings `openTransaction`/`commitTransaction`/`abortTransaction` are absent, the second that `registry.rebind(` appears exactly once. A tool calling `getattr(document, "open" + "Transaction")()` passes the first; the second passed throughout the window in which the rebind was genuinely skipped on the raising exit path, which is the high-severity defect this pass fixed. They are cheap smoke tests standing in for an AD-5 invariant and the DW-71 closure. The in-FreeCAD suite now covers the rebind behaviourally (both the snapshot-restore and the raising path), so the residual gap is narrower than it was — the source-grep pair should be kept as a cheap guard but no longer counted as the proof. Fix: add an in-FreeCAD assertion that no transaction is left open after each tool, and treat the greps as supplementary.
status: done 2026-08-01
resolution: resolved by the commit that follows this entry. `NoTransactionLeftOpenTest` in `tests/infc/test_sketch_tools.py` asserts the invariant behaviourally through `Document.HasPendingTransaction`, which reads True while an opened transaction holds changes and False once it is committed or aborted — so a leaked transaction is directly observable rather than inferred from the module's source text. It covers the success path of six sketch tools, the rolled-back path, and the path where the op raises inside the bracket, which is the one that would actually leak because the tool never reaches its own commit.

Falsifiability was checked rather than assumed: suppressing the single `document.commitTransaction()` in `transaction.py` makes the success-path test fail. The two source-grep tests are kept as the cheap guard the entry recommends, no longer as the proof.

### DW-82: `_length_mm` accepts only `mm` while the wire schema advertises an open unit string
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-3-3-sketch-tools.md`
severity: low
location: src/freecad_buddy/usecases/sketches.py (`_LENGTH_UNITS`, `_quantity_value`), src/freecad_buddy/hosts/tool_catalog.py (`_QUANTITY_SCHEMA`)
reason: The catalog types `unit` as a bare `{"type": "string", "description": "explicit unit, e.g. mm or deg"}` with no enum, so `cm`, `in` and `m` validate at the MCP boundary and are then rejected by the use case. An agent working a project configured in inches will reasonably send `in` and get a rejection the schema gave it no way to anticipate. The minimal-contract choice (mm only, no conversion) is defensible and matches the internal-units convention, but the schema should carry the enum so the boundary rejects what the use case rejects. Fix: put `enum: ["mm"]` / `enum: ["deg"]` on the length and angle quantity schemas, which means splitting the shared `_QUANTITY_SCHEMA` in two, or accept and convert the other units via `Base.Quantity`. A wire-schema change, so it wants a deliberate pass.
status: done 2026-08-03
resolution: resolved by commit df811c7. `_QUANTITY_SCHEMA` splits into three by dimension: `enum: ["mm"]` for lengths, `enum: ["deg"]` for angles, and both for the three fields whose dimension is chosen at call time — a sketch constraint's `value`, `sketch_set_datum`'s `value`, and `feature_pattern`'s `offset` (a length for a linear pattern, an angle for a polar one).

Conversion was available and declined: `Base.Quantity` converts natively (`1 in -> 25.4 mm`, `1.5708 rad -> 90.0002 deg`), but it would convert silently at 20 call sites and needs its own rounding decision — note the radian case does not land on exactly 90.

Verified over live MCP on a direct tool call: `feature_pad` with `unit: "mm"` reaches the use case and returns an envelope, while `"in"` and `"deg"` are both refused at the input-schema gate with no envelope at all. The `deg`-on-a-length case is a gain beyond the reported defect — that call previously passed the boundary and failed later.

**One limit found while verifying, worth knowing before relying on the gate.** The enum binds a DIRECT tool call. It does not bind a call routed through `preview_dry_run`, whose `operation.args` is typed as a generic object, so the inner tool's schema is not applied to it: a preview carrying `unit: "in"` reaches the use case and is refused there instead. The rejection still happens, one layer later and as an `INVALID_INPUT` envelope rather than a protocol error. Tightening that would mean `preview_dry_run` validating `args` against the named tool's schema, which is its own change.

### DW-83: Every sketch tool recomputes the document outside the mutation bracket
origin: review-adversarial-general
source_spec: `spec-3-3-sketch-tools.md`
severity: medium
location: src/freecad_buddy/usecases/sketches.py (`_sketch_mutation`), src/freecad_buddy/usecases/verify.py (`verify_sketch`)
reason: `_sketch_mutation` attaches `sketch_state` after `registry.with_document` has returned, so `verify_sketch` reacquires the registry lock and calls `document.recompute()` in a second, separate critical section. The recompute itself is safe — it re-locks rather than running unlocked, and every `verify_*` tool has always done a read-refresh recompute — but it means the committed state a tool reports is read in a different lock window than the one that produced it, so a concurrent mutation between the two windows makes `sketch_state` describe a document generation the `mutation` block did not create. AD-5's "no recompute outside `run_mutation`" is about geometry writes, and a read-refresh is not one, which is why this is a coherence question rather than a protocol violation. Pre-existing in shape: the same two-window pattern governs every verify-embedding tool, so fixing it in the sketch layer alone would diverge from its siblings. Fix wants one decision for all of them — either read the state inside the mutation's own `with_document` call, or document the two-window read as the contract.
status: done 2026-08-04
resolution: ruled by the operator — read the reported state inside the mutation's own window. Applied to both verify-embedding families, not the sketch layer alone.

`verify_sketch` and `verify_shape` were each a `read(handle, document)` closure plus one `with_document`; the closure is now the public `read_sketch(document, sketch)` / `read_shape(document, object, checks)` and the original functions are thin wrappers. `_sketch_state` and `_feature_state` take a resolved document and are called inside `call`, off the document `run_mutation` returned — which matters because a snapshot restore reopens it.

The lock is `threading.Lock`, not `RLock`, so this was not optional: measured directly, re-entering `with_document` from inside it **deadlocks** (still blocked after 5s). That is why the fix needed a lock-free read path rather than simply moving the existing call.

The entry described two windows; measured, a sketch mutation took **three** — the mutation, `rebind`, and the state read. Two is the achievable floor, since `rebind` cannot run until the bracket returns the document it may have reopened. The test asserts 2 and fails at 3.

`features.py` cost two extra windows rather than one, because `_feature_state` called `verify_shape` AND its own `with_document`. Both are gone.

Verified by counting lock acquisitions rather than asserting on values: the two windows agree whenever nothing races, which is every single-threaded test, so a value assertion could not falsify this. Reverting to the post-bracket read fails the test at 3 != 2.

### DW-84: `redundant_only_sketch` decides from the recompute log, which can lag the object's state
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-3-3-sketch-tools.md`
severity: medium
location: src/freecad_buddy/usecases/shim.py (`redundant_only_sketch`)
reason: The probe matches a prefix of `getStatusString()`, which `App/DocumentObject.cpp:312-327` returns from the recompute *log* (`Document.cpp:3228-3231`, `findRecomputeLog`) and only while `isError()`. The log records whichever recompute last wrote it, so it is not guaranteed to describe the object's current fault, and a message that opens with the redundant prefix but names a second fault would still match a `startswith` test. Both call sites are now scoped — `tnp_guard` requires the snapshot to have recorded no references for the object, and `_invalid_objects` requires the object to be in `touched` — so a wrong verdict is bounded by a check that grades the sketch afterwards, which is why this is deferred rather than patched. The clean signal is the solver code (`solve() == -2`) rather than the log string, but reading it means a solver call inside a probe that is currently pure property reads. Fix: compare the full status string rather than its prefix, or derive redundancy from `RedundantConstraints` plus an empty `ConflictingConstraints`/`MalformedConstraints` instead of the log message.
status: done 2026-08-01
resolution: resolved by commit 8106eb9. `redundant_only_sketch` no longer reads `getStatusString()`. It requires `RedundantConstraints` non-empty with `ConflictingConstraints` and `MalformedConstraints` both empty and `DoF` non-negative, matching the priority order in `SketchObject::solve`, so the verdict comes from the sketch's current solver diagnostics rather than from whichever recompute last wrote the log.

### DW-85: The confirm gate is advertised on all eight mutating tools and enforced nowhere
origin: review-adversarial-general, review-edge-case-hunter
source_spec: `spec-3-3-sketch-tools.md`
severity: low
location: src/freecad_buddy/hosts/tool_catalog.py (`_CONFIRM_SCHEMA`)
reason: `_CONFIRM_SCHEMA = {"type": "object"}` accepts any shape and the value is threaded into the audit params and otherwise ignored, so every `sketch_*` tool — including the destructive `sketch_remove_geometry` and `sketch_remove_constraint` — publishes a `confirm` parameter that does nothing. Story 3.3 mandates exactly this (accepted-but-unenforced, so 3.7 can enforce without a schema change) and `project-context` requires the eventual gate to fail closed, so the current state is the specified one and not a defect. Recorded so the gap is tracked rather than rediscovered: until Story 3.7 lands, a client reading the tool schema can reasonably infer a confirmation gate exists. Fix: Story 3.7, which should also narrow the schema from a bare object to the preview/elicitation token shape it actually validates.
status: done 2026-07-31
resolution: closed by story 3.7, which took choice (a) — bind the token to digests the gate recomputes — and rejected (b), the preview registry, because 3.6's landed `TempDocCleanupTest` pins that nothing outlives the preview call and the GUI topology splits the MCP proxy from the in-FreeCAD listener, so a registry in one process would be invisible to the other. `preview_id` is now a self-authenticating token: `usecases/confirm.py:mint_preview_token` signs `{doc, tool, args_digest, fingerprint_before, exp}` with a per-process `secrets.token_bytes(32)` secret, and `verify_confirm` re-derives every field from the call it is asked to run — the resolved handle, the tool name, the caller's own arguments, and a fresh `fingerprint(document)["digest"]` — comparing each with `hmac.compare_digest`. The re-derivation is strictly stronger than a store lookup: it proves the document is still in the state the preview measured, so replay after apply falls out of the state check with no nonce store. The gate fires from `_feature_mutation`/`_sketch_mutation` before `run_mutation`, so a rejected call writes no snapshot and opens no transaction (pinned by `assert_refused_without_touching_the_document` in `tests/infc/test_confirm_gate.py`, which counts `temp_snapshot_path` mints and asserts `UndoCount == 0`). `_CONFIRM_SCHEMA` is narrowed to `{preview_id, elicitation_action}` with `additionalProperties: False` and `required: ["preview_id"]`; `autoApprove` appears in no published schema and a wire `confirm` carrying it is refused by the unknown-field check rather than ignored — the posture rides `Capabilities.auto_approve` from `FREECAD_BUDDY_AUTO_APPROVE`, mirroring `allow_exec`. Expiry is enforced: `expires_at` and the token's `exp` are derived from one deadline in `usecases/preview.py`, so the advertised value and the checked one cannot drift (pinned by `test_the_advertised_expiry_is_the_one_carried_inside_the_token`).
reassessed: 2026-07-31 (story 3.6) — still open and unchanged in scope; Story 3.6 mints the token the gate will bind to but deliberately does not validate it. What 3.7 now inherits, concretely: `preview_dry_run` returns `structured_content.preview_id` as an opaque `fcb-preview:<token>` string and `structured_content.expires_at` as an ISO-8601 UTC deadline 900 s out (`usecases/preview.py`, `_PREVIEW_TTL_SECONDS`). The token is **stateless** — no TempDoc, no server-side record, and nothing outlives the call, because the copy is closed before the envelope is built (this story's own acceptance criterion, pinned by `TempDocCleanupTest`). So `confirm.preview_id` validation in 3.7 cannot be a lookup against retained state as written; it must either (a) bind the token to a digest 3.7 recomputes (the diff's `fingerprint_before` is on the diff for exactly this, and `params_digest` is already in the audit vocabulary), or (b) introduce a preview registry, which is a new decision this story did not take. Recorded so 3.7 makes that choice explicitly rather than discovering the token has no backing store. The `expires_at` value is advertised but enforced nowhere — 3.7 owns the expiry check too.

### DW-86: `setDatum` admits `Tangent` and `Perpendicular`, but `sketch_set_datum` refuses every non-dimensional type
origin: review-adversarial-general
source_spec: `spec-3-3-sketch-tools.md`
severity: low
location: src/freecad_buddy/usecases/sketches.py (`sketch_set_datum`, `_DIMENSIONAL`)
reason: The tool rejects any target whose `constraint_type` is outside `_DIMENSIONAL`, but `SketchObjectConstraints.cpp:197-198` admits two more: `if (!vals[ConstrId]->isDimensional() && type != Tangent && type != Perpendicular) return -1;`. The comment directly above it documents the semantics — for tangency, `value == 0` is autodecide, `Pi/2` external and `-Pi/2` internal — so a datum on those types selects a tangency sense rather than a size. The tool therefore makes a real, source-documented capability unreachable. This is plausibly a deliberate scope cut (the story enumerates dimensional datums only, and the sense-selection semantics need their own wire vocabulary and validation rather than the length/angle quantity the tool accepts today), which is why it is deferred rather than patched: widening it silently would ship a datum path whose units mean something different from every other datum. Fix: decide whether the tangency-sense datum is in scope; if it is, give it an explicit enum-shaped input rather than reusing the `Quantity`, and document the three-value semantics on the tool.
status: done 2026-08-04
ruling 2026-08-03: fix as option A — expose the capability rather than document the refusal. The operator's direction is to follow FreeCAD and reach all of its functionality, so a datum FreeCAD accepts must not stay unreachable.

The sense is expressed as a NAMED enum (`autodecide` / `external` / `internal`), not as the shared `{value, unit}` angle. `SketchObjectConstraints.cpp:195` documents the mapping — `0` autodecide, `+Pi/2` external, `-Pi/2` internal — and the tool performs it. Reusing the quantity field would make one input mean a size on every other datum type and a three-way sense here, which is the inconsistency this entry warned about; a named enum cannot be confused with a measurement.

resolution: resolved by commits cccea73 (use case + tests, see the note below), 8b64e19 (fixture) and 4184d38 (wire schema). `sketch_set_datum` takes an optional `sense` — `autodecide`, `external` or `internal` — mapped in the use case to the radian value `SketchObjectConstraints.cpp:196` documents: 0, +Pi/2, -Pi/2. Exactly one of `value` and `sense` applies, enforced in the use case as `sketch_create` already does for its `plane`/`face` pair. The driving check moved above the type branch so it guards both kinds.

Verified over live MCP on FreeCAD 1.1.1: `sense="external"` on a Tangent between two pinned circles commits `OK`, and a direct call with `sense="sideways"` is refused at the input-schema gate with no envelope.

**What this does not prove.** The tests establish that each of the three senses is ACCEPTED and commits, not that each produces DIFFERENT geometry: collapsing all three to 0.0 still passes, because every value is legal. Distinguishing them needs a geometric assertion on the resulting tangency, which is its own piece of work and was deliberately left undone rather than claimed.

Two process notes so the history is readable. The implementation landed under commit cccea73, whose message describes only a plan correction — the controller ran `git add -A` while fixing the plan mid-task and swept up the implementer's in-progress work. The code is correct and reviewed; only the commit boundary is wrong, and it is left as-is rather than rewriting shared history. Separately, the first fixture draft was under-constrained: a Tangent between two free circles leaves DoF=5 while `post_verify` requires a committed sketch to be fully constrained, so it failed for a reason unrelated to the datum. The implementer diagnosed that and stopped rather than redesign the brief.

### DW-87: Several constraint types validate a supplied `third` or position and then discard it
origin: review-edge-case-hunter
source_spec: `spec-3-3-sketch-tools.md`
severity: low
location: src/freecad_buddy/usecases/sketches.py (`_constraint_args`)
reason: `_constraint_args` reads `third` once at the top and validates it as a geo id for every type, but only `Symmetric` and the `Angle`/`Tangent`/`Perpendicular` branches consume it. For `Radius`, `Parallel`, `Equal`, `PointOnObject` and the `Horizontal`/`Vertical`/`Block` group, a caller-supplied `third` is range-checked and then dropped, so the request is accepted and a constraint the caller did not describe is built. The same holds for a `second_pos` on `PointOnObject`. Each of those types has an explicit arity guard that rejects the fields the C++ constructor would not take, so the dropped values cannot reach the solver and cannot produce a wrong constraint shape — the defect is that a malformed request is silently normalised rather than named, not that the geometry is wrong. This pass fixed the two cases where a dropped field genuinely changed the constraint (`Angle`, and `Tangent`/`Perpendicular` in an earlier pass); the remainder are reporting hygiene. Fix: extend each type's arity guard to reject any field it does not consume, mirroring the `Horizontal`/`Vertical`/`Block` form that already rejects `has_second`/`has_value`.
status: done 2026-08-01
resolution: resolved by the commit that follows this entry. `_constraint_args` now rejects a `third` on any type outside `_THIRD_TYPES` (`Symmetric` plus the `Angle`/`Tangent`/`Perpendicular` via-point forms, the only constructors that take one) and rejects a `second_pos` on `PointOnObject`, which binds a point to a whole edge and takes no second position. A request naming a field its type cannot consume is now named rather than silently normalised.

Covered by `test_a_third_on_a_type_that_cannot_consume_it_is_rejected_rather_than_dropped` over five types and `test_a_second_pos_on_point_on_object_is_rejected_rather_than_dropped`, both asserting the rejection is pre-bracket.

### DW-88: `renameConstraint` and `setDriving` run unguarded inside the bracket
origin: review-edge-case-hunter
source_spec: `spec-3-3-sketch-tools.md`
severity: medium
location: src/freecad_buddy/usecases/sketches.py (`_apply_constraints`)
reason: `_apply_constraints` calls `sketch_obj.renameConstraint(index, name)` and `sketch_obj.setDriving(index, False)` after each `addConstraint`, with no pre-bracket validation of either. `SketchObjectPyImp.cpp` raises on a duplicate or syntactically invalid constraint name, and `SketchObjectConstraints.cpp:283-288`'s `testDrivingChange` returns -3 for a constraint whose geometry is entirely external, which makes `setDriving` raise. Both are caller input that the module validates for every other field before the transaction opens, so a name collision or an ill-formed name costs a `saveCopy` snapshot, an opened transaction and a rollback instead of the `INVALID_INPUT` the I/O matrix specifies for malformed input. The outcome is safe — the enclosing bracket aborts and proves the rollback, so no partial state commits — which is why this is deferred rather than patched; it is the same class of pre-bracket gap earlier passes closed for arity, sign and geo-id validation, and wants the same treatment. Fix: validate the requested names against the sketch's existing `Constraint.Name` set and against FreeCAD's `validConstraintName` rules in `precheck`, reject a duplicate within the request itself, and reject `driving: false` on a constraint whose geometry is all-external or whose type carries no driving flag.
status: done 2026-08-01
resolution: resolved by commit 2cf5a14. `_check_constraint_names` runs in `_check_constraint_specs`, rejecting a name already on the sketch and a name repeated within the request, so the collision no longer costs a snapshot and a rollback.

The entry overstated the gap in two places, both corrected by measurement on FreeCAD 1.1.1 rather than assumed. `PropertyConstraintList::validConstraintName` (`PropertyConstraintList.cpp:502-505`) is `return !name.empty()` and nothing more, so there are no "syntactically invalid name" rules to mirror; an empty name is accepted and leaves the constraint unnamed, which is why the guard skips falsy names. And `testDrivingChange`'s -3 branch (`SketchObjectConstraints.cpp:283-288`) is guarded by `&& isdriving`, so it cannot fire for the `setDriving(index, False)` this module calls — confirmed by driving it against an all-external dimensional constraint, which succeeded. Only the duplicate-name case was real.

### DW-89: A PartDesign Body's infinite origin planes make every snapshot-restore rollback on such a document unprovable
origin: story-3-4-feature-tools implementation
source_spec: `spec-3-4-feature-tools.md`
severity: high
location: src/freecad_buddy/usecases/fingerprint.py (`fingerprint`, per-object B-rep hash)
reason: `fingerprint()` hashes the serialized shape of every shape-bearing object. A `PartDesign::Body` auto-creates an `App::Origin` whose `App::Plane` children are *infinite* datum planes: `XZ_Plane.Shape` is a single face spanning +/-1e100 with `Area == 8.000000000000003e+100`. Serializing, saving and reloading that face reproduces it as `8e+100` — the low-order bits of a 1e100-magnitude float do not survive the round trip — so its B-rep hash changes across `saveCopy` + reopen. Measured directly with the repo's own `fingerprint()`: a document holding nothing but a bare `PartDesign::Body` compares unequal after `transaction._restore_from_snapshot`, with `XZ_Plane` the differing entry (the Body itself differs too once it carries a `BaseFeature`). The consequence is specific and load-bearing: `_prove_rollback` escalates to the snapshot restore, re-hashes, still mismatches, and raises `RollbackNotProven` — so any mutation on a document containing a PartDesign Body that takes the snapshot-restore path returns `SPEC_FAILED` with `rolled_back: false` and the snapshot kept, never `rolled_back_via_snapshot`, even though the document was in fact correctly restored. The abort path is unaffected (it does not save and reload), so this only bites the #6031 escalation, which is why no earlier story saw it — none created a Body. Story 3.4's rebind test therefore proves the path on a plain-solid fixture and records this rather than weakening the assertion to match. Fix: exclude infinite/unbounded datum geometry from the fingerprint (an `App::Plane`/`App::Line` origin child carries no modelling intent and its shape is a display artifact), or quantize the per-object B-rep hash the way the mass-property tuple is already quantized. Until then G2.3's exact-undo criterion cannot be claimed for any PartDesign document that takes the snapshot path.
status: done 2026-07-31
resolution: resolved by commit 08202dc. `fingerprint()` now skips datum features, reusing the same four types the tree summary and default render set already exclude. Confirmed live on FreeCAD 1.1.1: only `XZ_Plane` differs across saveCopy + reopen (Area 8.000000000000003e+100 against 8e+100 for the other two planes), and the seven objects a bare Body contributed were all datum geometry, so nothing of the model is lost. `validators.yaml` re-scored because fingerprint.py is a validator source.

### DW-90: `MapMode` advertises attachment modes a given datum kind's engine does not implement
origin: story-3-4-feature-tools implementation
source_spec: `spec-3-4-feature-tools.md`
severity: medium
location: src/freecad_buddy/usecases/features.py (`feature_datum`)
reason: `feature_datum` validates nothing about `map_mode` beyond passing it through, because the `MapMode` enumeration a datum object exposes is the union across every `AttachEngine`, not the set its own engine implements. Measured on FreeCAD 1.1.1: `PartDesign::Line` and `PartDesign::Point` both advertise `Translate`, `FlatFace` and `ObjectXY` in `getEnumerationsOfProperty("MapMode")` and reject all three at recompute with "Attachment mode X is not implemented"; an axis needs `Tangent`/`TwoPointLine`/`AxisOfInertia*`, a point needs `Vertex`/`OnEdge`/`CenterOfMass`. The story's own `_checked_enum` discipline is therefore not applicable to this property — the live enumeration is not the authority, and checking against it would admit values that then fail. The outcome is safe: the mismatch surfaces as a `RECOMPUTE_ERROR` envelope carrying the engine's own message and a proven rollback, which is a correct closed-set status rather than a wrong commit. It is recorded because the failure mode is a bracket-cost `RECOMPUTE_ERROR` where the I/O matrix specifies a pre-bracket `INVALID_INPUT` for unresolvable attachment input, and because a caller reading the tool schema reasonably infers every advertised `MapMode` is usable for every `kind`. Fix: probe the mode per datum kind (build a throwaway datum of that type in the precheck, assign the mode, recompute and read `isValid()`/`getStatusString()`), or carry a source-verified per-kind mode table derived from `Mod/Part/App/Attacher.cpp`'s per-engine `modeRefTypes`.
status: done 2026-08-01
resolution: resolved by commit 2cf5a14. `shim.implemented_map_modes` probes the mode set per datum type and `_check_map_mode` rejects an unimplemented one before the bracket opens.

The probe took two attempts, and the first was wrong. Assigning an unimplemented mode does not raise: measured on FreeCAD 1.1.1, all four kinds accept all 55 assignments, and a datum with no references recomputes clean and `Valid` regardless of mode, because the engine never evaluates it. `throwWrongMode` (`Attacher.cpp:1074-1090`) is only reached once references exist, so the probe attaches each mode to a throwaway box face, recomputes, and matches the message. That separates the two rejection classes the entry conflated: 30 modes are unimplemented for a plane against 36 for an axis and 45 for a point, leaving 25/19/10 implemented, while the rest fail on the shape of the reference and are deliberately left to the bracket because the fault is the reference, not the kind.

### DW-91: The dress-up edge-survival guard reimplements a C++ predicate Python does not expose
origin: story-3-4-feature-tools implementation
source_spec: `spec-3-4-feature-tools.md`
severity: medium
location: src/freecad_buddy/usecases/features.py (`_dropped_dressup_edges`, `_edge_is_tangent`)
reason: `DressUp::getContinuousEdges` drops a requested edge on two conditions: `findAncestorsShapes(edge, FACE).size() != 2`, and `BRep_Tool::Continuity(edge, face1, face2) != GeomAbs_C0`. The first is exactly reproducible from Python via `Shape.ancestorsOfType(edge, Part.Face)`. The second is not: `getContinuousEdges` is C++-only (its only callers are `TaskFilletParameters.cpp`, `TaskChamferParameters.cpp` and `TaskThicknessParameters.cpp`, all Gui), and `Edge.Continuity` reports the curve's own continuity — measured as `CN` for every edge of a filleted box and for a cylinder's seam alike, so it is not the face-to-face continuity OCC stores on the shared edge. The guard therefore approximates the second condition by comparing the two adjacent surface normals at the edge midpoint and treating near-parallel (abs(dot) >= 1 - 1e-6) as tangent. That is a geometric test where OCC's is a stored-flag test, so the two can disagree: a shape whose tangency flag was never registered would pass the guard and still be dropped by FreeCAD, and a numerically near-tangent crease could be rejected where FreeCAD would keep it. The guard is still strictly better than none — the adjacency leg alone catches the reproducible silent-drop case, and the whole guard is proven to bite by mutation test (reverting it fails five tests) — but it is not an exact mirror of the C++. Fix: ask upstream to expose `getContinuousEdges` (or `BRep_Tool::Continuity`) to Python, or detect the drop after the fact by comparing the requested subelement count against the edge count the feature actually dressed, and fail inside the bracket where the rollback proof already applies.
status: done 2026-08-01
resolution: resolved by commit 2cf5a14, by the entry's own second suggestion rather than the upstream API request. `_check_dressed_every_edge` compares the feature's face count against the base's inside the transaction: a dressed edge adds exactly one face, so a shortfall is the drop itself. This measures FreeCAD's decision instead of reimplementing `getContinuousEdges`, so it covers the continuity condition Python cannot read, and the enclosing bracket rolls it back and proves it.

The approximate predictor in `_dropped_dressup_edges` is kept, because it rejects pre-bracket and so costs no snapshot; the face count is a backstop for what it cannot see. Both were measured. Sweeping all 15 edges of a filleted box found no case where the normal comparison and FreeCAD disagree, so the divergence the entry describes is real in principle but was not reproducible on ordinary geometry — which is why it went unnoticed. The backstop's independence is pinned by `test_the_in_bracket_face_count_catches_a_drop_the_pre_bracket_guard_missed`, which disables the predictor and confirms the cylinder-seam drop still yields `SPEC_FAILED`, `rolled_back`, `rolled_back_verified` and no committed object.

### DW-92: A `feature_pattern` `mode` value cannot be portable across the two blocking CI legs
origin: story-3-4-feature-tools implementation
source_spec: `spec-3-4-feature-tools.md`
severity: medium
location: src/freecad_buddy/usecases/features.py (`feature_pattern`), src/freecad_buddy/hosts/tool_catalog.py (`feature_pattern` schema)
reason: The pattern `Mode` enumeration is spelled differently on the two blocking legs, not merely ordered differently. Verified: FreeCAD 1.0.0 `FeatureLinearPattern.cpp` declares `ModeEnums[] = {"length", "offset"}` and `FeaturePolarPattern.cpp` declares `{"angle", "offset"}`; FreeCAD 1.1.1 (probed live) reports `['Extent', 'Spacing']` for both, the values having moved to `Part/App/LinearPatternExtension.cpp:50` and `PolarPatternExtension.cpp:51`. `TransformMode` diverges the same way: `{"Transform tool shapes", ...}` on 1.0.0 versus `['Features', 'Whole shape']` on 1.1.1. The tool handles this correctly — it validates against `getEnumerationsOfProperty` at call time and leaves `Mode` unset when the caller omits it, so the FreeCAD default applies and both legs work — but it means no literal `mode` string a caller sends is valid on both legs, and the tool's JSON schema types `mode` as a bare `{"type": "string"}` with no enum, so a client cannot discover the legal set without a live call. An agent that learns `mode: "Extent"` against 1.1.x gets `INVALID_INPUT` on the 1.0.x leg. This also contradicts the "probed identical across legs" claim for `Mode`/`TransformMode` in `spec-3-4-feature-tools.md`'s Design Notes, which was read from the vendored 1.2-dev checkout rather than from tag 1.0.0. Fix: either expose the live enumeration through `query_capabilities` so a client can read the legal set for the running build, or add a shim accessor mapping a leg-independent wire vocabulary onto whichever spelling the build exposes, the way `extrude_symmetric` already hides the `Midplane`/`SideType` divergence.
status: done 2026-08-03
resolution: resolved by commit 9abc722. `query_capabilities` now carries an `enums` block reporting the live `getEnumerationsOfProperty` reading for the ten `(type_id, property)` pairs the feature tools validate, so a client can discover the legal set for the build it is talking to.

Widened past the single property this entry names: `_checked_enum` guards six fixed properties across ten pairs, all with the same discoverability gap, and covering them cost the same machinery as covering one. `feature_set_parameters` is excluded because it validates whatever property the caller names, so its set is open.

Values are reported verbatim in FreeCAD's own order, including the `?`-prefixed member `Pad.Type` carries. Measured before deciding: assigning `?TwoLengths` succeeds and it reads back unchanged, so it is a legal value on this build rather than a disabled member to filter away.

The values are deliberately NOT baked into the tools' JSON schemas. A JSON Schema `enum` is static while these are build-dependent, so hardcoding one would state as fixed the very thing that varies — which is the defect, not the fix.

Verified over live MCP on FreeCAD 1.1.1 by contrast rather than by presence: the block reports `['Extent', 'Spacing']` for a linear pattern's `Mode`; driving `feature_pattern` with the reported `Extent` returns OK, while the 1.0.x spelling `length` is refused `INVALID_INPUT: mode 'length' is not one of ['Extent', 'Spacing']`. The rejection quotes the same list the block reports, so the block is authoritative rather than decorative.

**This does not make one literal value work on both legs** — nothing can, because the two FreeCAD versions genuinely disagree on the spelling. It lets a client learn the legal set for the build in front of it, which is the most that is true. The 1.0.x spelling cannot be checked from a 1.1.1 host; that leg is covered by CI.

One limitation recorded so it is not read as stronger than it is: the generated schema types `enums` as a bare `{"type": "object"}` with no inner structure. That is a pre-existing generator limitation — `_schema_for` maps every `dict[...]` annotation that way and several existing contract fields are already emitted so — not something this change introduced.

### DW-93: The G2 fault scorer stays blocked on the TNP guard and the unresolved `planted_op` callables
origin: story-3-4-feature-tools implementation
source_spec: `spec-3-4-feature-tools.md`
severity: medium
location: benchmarks/runner.py (`_FAULT_SCORERS`), benchmarks/_registry/validators.yaml
reason: Story 3.4's task list required an explicit reassessment of DW-72/DW-73 now that `feature_*` exists, rather than a silent skip. Re-counted against the working tree: the suite holds 29 cases, 24 still declaring `fixture: pending`. By `targets_validator`, 13 target `audit_references` (`tnp/` 8, `dressup-drop/` 3, `coincidental-hash/` 2), which DW-70 records as structurally unable to emit anything but `BROKEN` until Story 3.5 lands Layers 1–2 — and 8 of those declare an expected verdict of `REPOINTED`/`DROPPED`/`PASS` that the guard cannot produce, so scoring them now would measure a validator against a verdict space it does not have. 11 target `assertions@harness.assertions.evaluate` over pad/pocket/fillet/hole/pattern/mirror/revolve fixtures — this is the subset Story 3.4 unblocks, and those fixtures are now buildable. The remaining 4 `rollback-boundary/` cases target `run_mutation` and still name `planted_op` identifiers (`nested_open_transaction_then_raise`, `sketch_on_datum_plane_then_raise`, `add_solid_then_raise`, `add_solid`) that resolve to no callable anywhere in the repo, unchanged by this story — DW-73 stands as written. So the reachable population moved from 4/28 to 15/29, still roughly half the suite, and wiring a `G2` scorer now would publish a sensitivity figure over a population that is not the suite — the exact thing NFR2 exists to prevent. DW-89 compounds this for the rollback leg specifically: any rollback-boundary fixture built on a PartDesign Body cannot be hash-proven at all until the fingerprint stops hashing infinite origin planes. Decision: `_FAULT_SCORERS` and `validators.yaml` are left untouched, and no G2 pass rate is quoted. Fix: land the scorer plus DW-73's ops once Story 3.5 supplies a guard that can emit more than `BROKEN` and DW-89 is resolved; at that point all 29 cases are reachable together.
status: done 2026-08-01
resolution: superseded by DW-98 and the tree. Its fixture half is discharged — zero cases declare `fixture: pending` — and its blocked-scorer half is now tracked by DW-73 (unresolved `planted_op` callables) and DW-98 (validators registered but scored 0.0). Kept as history rather than a live blocker.
reassessed: 2026-07-31 (story 3.5, re-derived) — the TNP-guard half of this entry's title is now discharged; the `planted_op` half is not, so the entry stays open. Story 3.5 landed Layers 1–2, DW-70 is closed, and the guard emits every member of `RefVerdict` with executable in-FreeCAD coverage (36 cases in `tests/infc/test_tnp_guard.py`), so the 13 `audit_references` cases are no longer being measured against a verdict space the validator does not have. Corrected count: the suite holds **28** cases, not the 29 recorded above — `find benchmarks/g2/fault-injection -name case.yaml | wc -l` returns 28 and the per-suite split is `tnp/` 8 + `dressup-drop/` 3 + `coincidental-hash/` 2 + `wrong-parameter/` 11 + `rollback-boundary/` 4 = 28. 24 remain `fixture: pending`. Reachable-in-principle population is therefore 24/28 (13 guard + 11 assertion), with the 4 `rollback-boundary/` cases still blocked on DW-73's four unresolved `planted_op` callables (re-grepped this pass: still no callable) and on DW-89 for hash-proving a PartDesign-Body rollback. Note for the scorer: the `dressup-drop` silent-edge-drop fault has **no Python-reachable trigger** on FreeCAD 1.1.1 — `FeatureDressUp::getContinuousEdges` is C++-only (DW-91), and the reachable failure modes either mark the link `?Edge1` and invalidate the object (a Layer-0 verdict, measured by shrinking the pad below the fillet radius) or require the op itself to write the shorter list (which is the intended-removal control). The guard's own test plants the drop in the post-capture window with a document proxy; a materialized fixture will need the same device or a C++-side trigger. Per this story's **Never** clause the scorer and registry were not wired and no G2.4 or other G2 pass rate is quoted here. Remaining gate: DW-73 + DW-89.


### DW-94: Story 3.5 review findings, re-triaged against the re-derived guard
origin: story-3-5-tnp-guard-layers-1-2 re-derivation
source_spec: `_bmad-output/implementation-artifacts/spec-3-5-tnp-guard-layers-1-2.md`
severity: low
location: src/freecad_buddy/usecases/tnp_guard.py
reason: The first Story 3.5 implementation was reverted on an intent gap, and its review deferred six findings against code that no longer exists. Every one was re-checked against the re-derived guard this pass; four were fixed rather than re-deferred, and two remain open and are recorded here. **Fixed during re-derivation, each with a test:** (1) *unchecked entry gain* — `_grade_record` now compares `after_count != before_count` and grades a gain `REPOINTED`, covered by `test_a_gained_entry_is_flagged_rather_than_passing_silently`; (2) *NaN witness grading PASS* — `_witness_moved` is written `not (abs(a - b) <= tolerance)` so a NaN coordinate reads as moved, covered by `test_a_nan_witness_component_reads_as_moved_rather_than_equal`; (3) *one-sided witness skipping the check* — a witness readable on one side only now counts as moved rather than as unchanged (`before is not after`), covered by `test_a_one_sided_witness_is_graded_rather_than_skipped`; (4) *`snapshot_references` running three times per audit* — `audit_references` now computes the live snapshot once and threads it to both `_missing_element_findings` and `_reference_findings`, so one document walk replaces three. (5) *target identity is never compared* — `_grade_record` now compares `record["target"]` against `live["target"]` in the record-level checks and grades a change `REPOINTED` at layer 1. This was **measured before fixing**: two `Part::Box` objects with identical geometry both report `mapped: None` and `history: None`, so re-pointing a `Sketcher` `AttachmentSupport` from one to the other graded `PASS layer 2 | Face1 has no comparable element history`. Covered by `test_a_link_repointed_to_a_different_object_is_flagged`. **Still open:** (6) *the `?`-missing double report is only partly closed* — `_reference_findings` skips any record whose live entries carry the missing marker, so a `?`-marked reference is reported once by Layer 0 as intended (covered by `test_a_missing_marked_entry_is_reported_once_rather_than_by_both_layers`); but the skip is per record, so a record holding one `?` entry alongside one genuinely re-pointed entry would have the re-point suppressed with it, trading a double count for a missed finding on a mixed record. Not reproduced on a live document this pass — constructing a mixed record needs FreeCAD to invalidate exactly one entry of a multi-entry link while re-pointing another, which no probed operation produced — so it is recorded as a code-reading observation rather than a measured defect. Fix: dedupe per entry rather than per record. Narrow, and it does not weaken this story's acceptance criteria, so it is recorded rather than fixed inside this story's scope.

**Finding (6) resolved 2026-08-01.** `_reference_findings` now calls `_without_missing_entries`, which drops the Layer-0-reported entries from the snapshot and live sides at the same indices — positional filtering, because `_grade_entries` pairs the two lists by position and removing from one side alone would grade each surviving reference against its neighbour's snapshot. A record whose every entry is missing is still skipped outright, so the empty remainder cannot emit a spurious "names no element" PASS.

The entry recorded this as a code reading rather than a measured defect. It is now measured, and the mixed record it needed already existed in the test fixture: shrinking the pad below the fillet radius leaves `Edge1`/`Edge2` missing and `Edge3`/`Edge4` surviving, and `Edge4`'s witness genuinely moves. The per-record skip was hiding that real REPOINTED verdict. `test_a_missing_marked_entry_is_reported_once_rather_than_by_both_layers` asserted `{layers} == {0}` over the whole record, which held only because the finding was suppressed; it now asserts per missing entry that no layer above 0 re-reports it, which is the contract it was written for. Covered additionally by `test_a_missing_entry_does_not_suppress_a_repoint_on_the_same_record` (falsified by reverting the fix) and `test_a_record_whose_every_entry_is_missing_is_left_to_layer_zero`.

**The three sub-findings below are also resolved 2026-08-01, closing DW-94.**

*Deleted target grading PASS* — fixed. `_grade_resolution` now grades a named target the document no longer holds as `BROKEN` at layer 1, instead of reading the absent object as "nothing to compare". Measured before fixing: called with a record naming an absent object, the helper returned `None` — no finding. Deleting the real Pad was not a reproduction, because FreeCAD cascades the delete and removes the Fillet with it, which the vanished-owner check already catches; the gap needs the target name to survive on a live owner. A target that is present but shapeless deliberately stays unchecked, pinned by `test_a_target_that_is_present_but_shapeless_stays_unchecked`, because a shapeless object has no elements to resolve against and never did.

*`_history` converting outside its `try`* — already fixed in an earlier pass, verified against the current source: `int(record[0])`/`str(record[1])` are inside the guarded block.

*`_capture_entry` outside the per-property `try`* — already fixed in an earlier pass, verified against the current source: the call sits inside the `try` that closes with `except Exception: continue`.
status: done 2026-08-01

- source_spec: `_bmad-output/implementation-artifacts/spec-3-5-tnp-guard-layers-1-2.md`
  summary: A reference whose target object was deleted grades PASS rather than BROKEN, because the resolution check short-circuits when `getObject` returns `None`.
  evidence: `tnp_guard.py:525-527` reads `unresolved = shape is not None and _resolve_element(shape, name) is None`. When the target object is gone, `doc.getObject(record["target"])` returns `None`, so `shape` is `None` and `unresolved` is `False` — no finding. `_grade_record` catches a vanished *owner* (`:608`) and a *changed* target name (`:619`), but not an unchanged target name whose object no longer exists. Whether Layer 0 catches it depends on FreeCAD marking the owner invalid, which for `FeatureDressUp` is the trap this story documents as not firing.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-5-tnp-guard-layers-1-2.md`
  summary: `_history` performs its `int()`/`str()` conversion outside the `try` that guards the probe, so a build returning an unexpected history shape raises out of `snapshot_references` and is reported to the operator as a failed mutation.
  evidence: `tnp_guard.py:208-214` — the `try` wraps `getter(mapped)` only; `return (int(record[0]), str(record[1]))` sits outside it. A non-integral first member raises `ValueError`/`TypeError`, which propagates through `_capture_entry` and `snapshot_references` into `run_mutation`'s `try` at `transaction.py:474`, where it is caught and rendered as an op failure with a rollback. Every sibling probe helper (`_witness`, `_mapped_name`, `_element_tolerance`) wraps its conversions; this one does not.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-5-tnp-guard-layers-1-2.md`
  summary: `_capture_entry` is called outside the per-property `try/except` in `snapshot_references`, so one unreadable shape aborts the entire snapshot instead of skipping that property.
  evidence: The property guard closes at `tnp_guard.py:310` (`except Exception: continue`), while `_capture_entry` runs at `:323` in the `for target, subs in _link_sub_entries(value)` loop below it. `_capture_entry` performs `getElementMappedName`, `getElement`, a `BoundBox` read and `getElementHistory` — all of which touch geometry that may raise on a damaged object. A raise there escapes `snapshot_references` and fails every mutation on that document, where the pre-existing contract was to skip the unreadable property and record no reference for it.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-6-preview-dry-run-diff.md`
  summary: The generated JSON Schema does not constrain the arity of any fixed-length geometric array, so a `bbox` of two numbers or an empty `com.shift` validates.
  evidence: `contracts/diff.py:60-70` declares `BBoxDelta.before/after` (6 components) and `ComDelta.before/after`/`shift` (3 components) as `list[float]`, which emits `{"items":{"type":"number"},"type":"array"}`. Measured against the regenerated schema: `2-element bbox rejected: False`, `empty com.shift rejected: False`, while `string in ScalarDelta.before rejected: True`. `gen_schemas.py:224-226` already emits `prefixItems`/`minItems`/`maxItems` for `tuple[...]` annotations, so the arity is expressible today. `MassProps` in `fingerprint.schema.json` has the same looseness, so this is pre-existing house style rather than a regression introduced here.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-6-preview-dry-run-diff.md`
  summary: The design's `renders: [{kind: "before"|"after", resource_link}]` array is not implemented; only the after-state is rendered and the resource link is dropped from the diff.
  evidence: `mcp-tools-design.md:442-445` specifies the array. `preview.py:258-261` projects the screenshot's structured block down to `{available, reason}`, discarding `resource_link`, `dirty_document` and `empty_scene`. Measured with an available port: the envelope carries `images: [{uri: ".../FCB_TMP_shot_*.png"}]` while `diff.render` is `{"available": true, "reason": null}` — the diff says a render exists but offers no way to reach it, correlatable only by position in `envelope["images"]`. Scoping the preview to a single after-render is defensible; the dropped link is the part worth closing.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-6-preview-dry-run-diff.md`
  summary: An unprovable rollback inside a preview leaves an orphaned `FCB_TMP_snap_*` directory, because the preview cleans its own TempDoc but not the snapshot `run_mutation` took of it.
  evidence: Reproduced by forcing the rollback path: `run_mutation` retains its snapshot directory when rollback cannot be proven (`transaction.py`), and the preview's `_discard_tempdoc` (`preview.py:198-212`) removes only the preview's own temp directory. The snapshot is of a throwaway copy, so nothing needs restoring from it, and the preview still returns an `OK` envelope that gives no sign the directory was left behind.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-6-preview-dry-run-diff.md`
  summary: Two previews running concurrently against the same live document can produce a false live-mutation verdict, because `saveCopy` and the live fingerprint comparison are not atomic with respect to each other.
  evidence: Reasoned from source, not reproduced. `preview.py` resolves the live document, releases the registry lock, then performs `saveCopy` and later re-fingerprints the live document to prove it unchanged. Nothing serializes two previews, so preview A's re-fingerprint can observe the document between preview B's operations. The single-writer rule covers mutations; a preview is not a mutation and is not covered by it.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-6-preview-dry-run-diff.md`
  summary: A live document that is already dirty (`Touched`/`Invalid`) before a preview can re-recompute on read and fail the live-unchanged check, reporting a mutation the preview did not make.
  evidence: Reasoned from source, not reproduced. `screenshot.py:109,145` established this exact hazard for the render path and handles it with a `_document_is_dirty` escape that skips the guard and emits a `dirty_document` note instead of a false mutation report. `preview.py`'s live-unchanged comparison has no equivalent escape, and a preview is more likely than a screenshot to run against a mid-edit document.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: Undo does not restore a byte-identical fingerprint when a sketch is involved, so a naive G2.3 "hash-identical in 100 %" criterion will fail for every sketch-bearing op.
  evidence: Measured on a pad-over-sketch fixture during story 3.7: the object set is fully restored and the mass properties are identical, but the `Sketch`'s `brep_sha256` changes (`7d2813d08e9d` -> `361b2fe61e18`), so `matches_pre_op` reports `false`. This is the OCCT BRep re-layout that `contracts/fingerprint.py:68-77` already documents as the reason `massprops_equal` exists: OCCT re-lays-out a shape's BRep bytes the first time a freshly-loaded shape is touched, while the exact geometric invariants stay identical. G2.3 therefore needs either the `massprops_equal` oracle or `restored_objects` plus a mass-property comparison as its criterion, rather than digest equality. Worth resolving before Story 3.8, which is where G2.3 is scored.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `gate_mutation` fingerprints the whole document on every gated call, on top of the fingerprint `run_mutation` takes moments later — two full shape serializations per mutation.
  evidence: `usecases/confirm.py:242` reads `fingerprint(document)["digest"]` on the token path to compare against the reading the preview took, and `transaction.py:470` takes its own `fingerprint(document)` immediately afterwards inside the bracket. Both serialize every shape in the document. Not measured as a problem at fixture scale; may matter on large trees under the G1.3 latency budget. The two readings serve different purposes (authorization vs rollback proof) so they cannot simply be shared without threading the first into the bracket.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: A preview token does not survive a listener restart, and the resulting rejection names the signature rather than the restart.
  evidence: The signing secret is a per-process `secrets.token_bytes(32)` (`usecases/confirm.py:31`). This is correct and intentional — the mutation runs in the process that minted the token — but a GUI user who restarts FreeCAD between preview and apply receives `confirm.preview_id carries an invalid signature`, which reads as tampering rather than as an expired session. A message distinguishing the two would avoid a misleading security signal.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: The approval audit record is written before the mutation runs and is never reconciled with its outcome, so the log cannot distinguish an approved-and-applied mutation from an approved-and-rolled-back one.
  evidence: `features.py:374` and `sketches.py:546` call `confirm.audit_approval` before `transaction.run_mutation`, and nothing writes a follow-up record. `AuditSink.approval` (`audit_log.py:85-94`) carries neither `verify_verdict` nor `rollback`, unlike `AuditSink.after`. An auditor must correlate the `approval` line against a separate `mutation` line by timestamp, and no correlation id is emitted on either. Not caused by this story's gate design — the record is written at the only point where authorization is known — but closing it needs either a correlation id or an outcome field.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `audit_approval` swallows every write failure silently, so an authorized mutation can proceed with no approval record and an `OK` envelope that gives no sign the record was lost.
  evidence: `usecases/confirm.py:303-305` catches bare `Exception` and passes, with no counter, stderr warning, or degraded-mode flag on the envelope. The swallow is deliberate (an unwritable sink must not abort an authorized mutation, mirroring the preview audit path at `preview.py:583-584`), but the gate's value is the record it produces, so a silent loss defeats it. A stderr warning on the first failure would preserve both properties.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `set_approval_sink` is installed from two hosts into one process-wide slot with no teardown, so a stopped listener leaves its dead sink installed.
  evidence: `adapters/mcp_server.py:157-161` and `adapters/rpc_listener.py:126-130` both call `confirm.set_approval_sink(audit)`. `RpcListener.stop()` does not unset it, and both call sites discard the previous value the setter returns for exactly this purpose (`confirm.py:287`). In the GUI configuration both a listener and a proxy exist, so whichever constructs last wins. Benign today because each process serves one host, but the restore path exists and is unused.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `restored_objects` reports only shape-bearing fingerprint entries, so a `Body` or `Origin` the undo failed to restore is invisible in the field whose stated purpose is telling that case apart from an OCCT re-serialization.
  evidence: `documents.py:339` builds the list from `after["objects"]`, and `fingerprint()` skips objects with a null or absent `Shape` (`fingerprint.py:138-141`). Probed on a `PartDesign::Body` document: `document.Objects` lists `['Body','Origin','X_Axis',...,'Box']` while the fingerprint entries omit `Body` and `Origin`. Reading `document.Objects` directly would make the field serve the discrimination its docstring claims.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: A `preview_dry_run` whose operation fails on the throwaway copy still mints a valid apply token, so a preview that proved an op breaks the solid also authorizes running it live.
  evidence: `preview.py:474` sets `gated_args_digest` from the exemption unconditionally; the op envelope's `status` is never consulted, and the token is minted whenever a digest exists. Measured path: a `feature_fillet` at a radius the solid cannot take returns `RECOMPUTE_ERROR` with `validity.is_valid: false`, and the same envelope carries a fully valid `preview_id` that the gate then accepts on the live document. Deliberately NOT patched in this review pass: `tests/infc/test_preview.py:411` (`test_a_failing_op_still_returns_an_ok_envelope`) asserts the token IS present, and spec 3-6's I/O matrix row "Op fails post-verify on the copy" pins the `OK` envelope while saying nothing about the token. Whether a failing preview should authorize an apply is an undecided design question spanning both stories, not a patch — gating it would contradict a landed 3.6 test. Needs an explicit decision: either the token is withheld (and the 3.6 test amended), or the contract states that a token authorizes "this op in this state" and never "this op will succeed".

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: In the GUI split-process topology, `FREECAD_BUDDY_AUTO_APPROVE` set in the shell that starts the external proxy has no effect and emits no warning, because the gate lives in the FreeCAD process which reads its own environment.
  evidence: `hosts/gui_external/entry.py:175-178` builds a proxy registry via `Capabilities.from_env(dict(os.environ))` but never calls `build_inline_handlers`, which is the only place `confirm.set_auto_approve` is applied (`tool_catalog.py:1213`). The in-FreeCAD side reads the flag separately at `gui_addon/bootstrap.py:88`. The proxy also never reaches the `SECURITY: mutation auto-approve ENABLED` stderr warning in `mcp_server.py:161`, so an operator who sets the flag on the wrong side sees neither the effect nor a diagnostic. Not caused by this story's design — the posture correctly belongs to the process that gates — but the operator-facing behaviour is a silent no-op.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `RpcListener` installs the approval sink but not the auto-approve posture, leaving the two halves of one posture installed from different places with an undocumented ordering dependency.
  evidence: `adapters/rpc_listener.py:127-130` calls `confirm.set_approval_sink(audit)` and nothing else; the posture is applied only by `build_inline_handlers`. In `gui_addon/bootstrap.py` the ordering happens to hold (the registry build precedes the listener construction), but any host that constructs an `RpcListener` over a hand-built registry gets the module default `False` regardless of its `Capabilities`. Nothing enforces or tests the ordering.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `args_digest` renders non-JSON-serializable values via `default=repr`, which embeds the object's memory address, so any such value would make the preview and apply digests differ on every call.
  evidence: `usecases/confirm.py:67` passes `default=repr` to `json.dumps`; an unserializable object renders as `<X object at 0x13F04337C20>`, and two distinct instances of the same class digest differently. All 18 mutation tools currently pass plain JSON parameters, so this is latent. If one ever carries a FreeCAD `Vector` or `Quantity`, every apply would be rejected with "issued for different arguments" — a message pointing at the arguments rather than at the serializer. The comment on that line says `default=repr` "keeps the digest from raising"; it does not note that it also makes the digest non-deterministic.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `document_undo` does not rebind the registry handle after mutating the document, unlike every other mutation path.
  evidence: `features.py:386` and `sketches.py:559` both call `registry.rebind` because a document object can be replaced underneath its handle; `documents.py:document_undo` mutates in place and returns without touching `self._by_handle`. Latent rather than live: `Document::undo` replays transaction deltas in place and never closes or reopens the document (`docs/references/FreeCAD/src/App/Document.cpp:174-225`). It is still an asymmetry against an invariant the other paths maintain.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `document_undo` reports no `redo_count`, so a caller cannot tell a re-doable undo from an unrecoverable one.
  evidence: The structured result (`documents.py:330-341`) carries `undo_count` but not the redo depth the undo just created, though `getAvailableRedoNames`/`RedoCount` expose it (`docs/references/FreeCAD/src/App/Document.cpp:332-341`). A caller deciding whether to offer a redo after a `matches_pre_op: false` report has no field to read.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `document_undo` reports `OK` after its mandatory recompute without checking whether that recompute left objects in an error state.
  evidence: `documents.py:337-338` calls `document.undo()` then `document.recompute()` and proceeds straight to fingerprinting; no object `State` sweep runs, unlike `document_recompute` which collects errors and returns `_recompute_error_envelope` (`documents.py:265-278`). An undo whose recompute leaves an object invalid is reported as a successful undo whose digest happens not to match, rather than as a recompute failure.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: The stale-state check the gate performs is blind to every shape-less object, so a document can gain a `Body`, `Origin`, datum, or empty `Sketch` between preview and apply without invalidating the token.
  evidence: `usecases/confirm.py` compares only `fingerprint(document)["digest"]`, and `fingerprint()` skips objects with a null or absent `Shape` (`usecases/fingerprint.py:138-141` — the same skip this story already patched `restored_objects` around in `documents.py`). Concrete path: client A previews `sketch_add_geometry` and receives a token bound to digest D; client B then calls `sketch_create`, whose new sketch is empty and therefore unhashed, leaving the digest at D; A's token still verifies and the mutation commits against a document whose object set differs from the one the preview diff described. The gate's own module docstring says it "re-derives all four", which overstates what the digest actually witnesses. Closing it means either extending the signed payload with an object-set digest or having `fingerprint()` record shape-less objects — both cross into the fingerprint contract rather than the gate.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: A mutation whose committed change leaves the document digest unchanged lets the same preview token replay without limit, because replay is prevented only by the fingerprint moving.
  evidence: The design note in the spec states replay protection "falls out for free, because the fingerprint has moved", and there is no nonce store by design. `fingerprint()` digests serialized shape bytes and quantized mass properties only, so an op that changes neither leaves the digest equal and the token still verifies. `sketch_toggle_construction` (`usecases/sketches.py`) is the candidate: a construction-mode edge is excluded from the sketch's Shape. Not measured end-to-end during this pass — the claim is that the replay defense is conditional on the op moving the digest, which the spec presents as unconditional. Worth either measuring per-op or stating the limit in the design note.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `preview_dry_run` can return an `OK` envelope carrying `preview_id: null` while the published `confirm` schema declares `preview_id` as a required string, so a schema-following client has no defined handling for that result.
  evidence: `usecases/preview.py` mints no token when `gated_args_digest is None` (an op that returned without reaching the gate), and `summarize_preview` renders it as `Preview None: ...`. `_CONFIRM_SCHEMA` (`hosts/tool_catalog.py`) declares `"preview_id": {"type": "string"}` with `"required": ["preview_id"]`. A client that passes the null through receives `confirm.preview_id is not a preview token` — an error naming the token when the real cause is that the preview authorized nothing. Reachable in production only if an op bypasses the gate; today only the stubbed op tables in `tests/infc/test_preview.py` do. The `preview_dry_run` output schema should either declare `preview_id` nullable with the reason, or the null case should be a non-`OK` status.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-7-confirmation-flow-verified-undo.md`
  summary: `preview_exemption` is scoped to the calling thread but not to the temp document, so its docstring claim that "the exemption is scoped to the copy" is not what the code enforces.
  evidence: `usecases/confirm.py` `gate_mutation` returns `mode: "preview_copy"` as soon as `_active_exemption()` is non-`None`, before examining `handle` at all; nothing compares `handle` against the preview's `temp_handle`. Not reachable today: `_resolve_operation` (`usecases/preview.py`) rejects a `doc` key in `operation.args`, and every entry in `preview_op_table()` (verified: all 18 route through `_feature_mutation`/`_sketch_mutation`, including `feature_fillet`/`feature_chamfer` via `_dressup_tool`) takes exactly one document. So the property holds by the shape of today's op table, not by an invariant the gate enforces. A one-line `handle == temp_handle` comparison inside the exemption would make the docstring true and keep it true for any op added later.

### DW-95: Follow-up review still recommended for 3-7-confirmation-flow-verified-undo after the damping cap was spent
origin: review-budget-followup
source_spec: `spec-3-7-confirmation-flow-verified-undo.md`
severity: low
reason: The follow-up-review damping cap (limits.max_followup_reviews = 1) was spent with the story finalized (status: done, verify green) while the review pass still recommended an independent follow-up. The work was committed by bmad-loop run 20260731-184817-b11e; this entry preserves the lingering recommendation for a deliberate later review.
status: done 2026-08-04
resolution: the recommended follow-up review was performed. It measured a replay claim an earlier pass had recorded as explicitly unmeasured, and found a second defect the earlier passes could not see. Filed as DW-110 (one token accepted six times when the mutation leaves the digest unmoved), DW-111 (a preview alone writes an `approval` audit line for a mutation that never happened) and DW-112 (the three tests guarding DW-111 filter out the record that would fail them). DW-111 was reproduced independently with a real sink and no apply; DW-110's absence of any nonce or single-use marker was confirmed by reading the gate. One Minor was also reported and not filed: `documents.py:407` labels a `document_undo` RECOMPUTE_ERROR envelope with `summarize_document_recompute`, so the human-facing text reads as a recompute summary while the structured content stays correct.

### DW-96: The live G2.1 pass-rate stays an operator ceremony — no dev case names a tool call
origin: story-3-8-gate-g2-exit implementation
source_spec: `spec-3-8-gate-g2-exit.md`
severity: medium
location: benchmarks/g2/dev/*/case.yaml, benchmarks/g2/case_run.py (`_command_resolver`), benchmarks/runner.py (`_drive_live_cases`)
reason: Story 3.8 shipped the live case driver (`case_run.run_case`: preview -> confirm -> apply -> undo -> grade, proven end to end under FreeCAD 1.1.1 by `tests/infc/test_g2_driver.py`), but it cannot be pointed at the benchmark unattended. Every one of the 40 dev cases carries a natural-language `spec` ("Pad the profile 5 mm in the positive Z direction.") and its geometry assertions, and **none carries a `tool` or `args` key** — verified: `grep -rl "tool:" benchmarks/g2/dev/` and `grep -rl "args:" benchmarks/g2/dev/` both return nothing, and the full key set across all 40 is `{id, gate, criterion, op_type, spec, inputs, assertions}`. The held-out split has the same shape (key names only were read; content stays sealed). Translating a command into a tool call is precisely what the copilot under test does, so a scripted resolver in the runner would grade a lookup table instead of the actor — which is why `_command_resolver()` returns `None` and every G2 criterion reports an honest `not_collected` naming the missing actor. This is the same posture decisions 010/011 fixed for G1. Fix: the operator runs the exit with a real MCP-client actor supplying the resolver; no code change is required to accept one, only a wired backend.
status: done 2026-08-02
resolution: ruled by the operator — accept that G2.1 stays operator-run with a real MCP-client actor. This is the intended posture, not a gap to close in code.

Adding `tool`/`args` to the dev cases and building a resolver in the runner were both rejected for the same reason: translating a natural-language command into a tool call is precisely the behaviour the copilot under test performs, so either option would grade a lookup table instead of the actor and make the G2.1 pass rate meaningless. The current state is correct — `_command_resolver()` returns `None` and every G2 criterion reports an honest `not_collected` naming the missing actor, rather than a number nobody should trust.

No code change. The runner already accepts a resolver; the exit needs a wired actor backend at the time it is run.

### DW-97: G2.3 cannot be met for sketch-consuming ops — the AD-6 digest is byte-identity, not geometric identity
origin: story-3-8-gate-g2-exit implementation
source_spec: `spec-3-8-gate-g2-exit.md`
severity: high
location: src/freecad_buddy/usecases/fingerprint.py (`_serialize`), tests/infc/test_g2_driver.py (`test_undoing_a_padded_sketch_does_not_reach_the_pre_op_digest`)
reason: Measured live under FreeCAD 1.1.1 while wiring the G2 driver. Drive a `feature_pad` over a fully constrained sketch through the real preview -> confirm -> apply bracket, then `document_undo(expect_fingerprint=<pre-op digest>)`: the undo genuinely restores the model — the Pad is gone, `restored_objects` matches the pre-op set, and the sketch returns with **identical** edges, vertices, coordinates, placement and bounding box — yet `matches_pre_op` is `False`. Isolated per object: `Box`, `Origin001`, and all six origin planes/axes serialize byte-identically; only `Sketch` differs. Diffed the raw bytes: pre and post serializations are both 913 bytes and differ in exactly **5 single bytes**, all inside the OCCT `TShapes` records (`0x48` -> `0x4A`, i.e. one flag bit, bit 1), with every geometry byte untouched. Serialization is otherwise stable — a plain `touch()` + `recompute()` of the same sketch or box reproduces its digest exactly — so this is not serializer nondeterminism; consuming the sketch as a PartDesign profile flips a per-TShape housekeeping bit that undo does not clear. Consequence: G2.3's rule is "hash-identical in 100% of cases", and every `pad`/`pocket`/`revolve`/`hole` case in the benchmark consumes a sketch, so the criterion is unmeetable with the current oracle regardless of how correct the undo is. Existing coverage missed it because `tests/infc/test_document_undo.py` only undoes `Part::Feature` property edits (resize a box), never a PartDesign feature over a sketch. Fix options, in order of preference: (a) normalize the OCCT flag bits before hashing in `_serialize`; (b) have G2.3 read the mass-property cross-oracle rather than the digest for sketch-bearing documents; (c) narrow the G2.3 rule to the ops it can honestly cover. Not worked around in this story — the shortfall is pinned by an executing test so it cannot regress silently or be claimed green.
status: done 2026-08-01
resolution: resolved by commit a50ab54. `document_undo`'s `expect_fingerprint` now also accepts the whole `FingerprintRecord`, and matches when the digest matches OR `massprops_equal` passes — the same per-object volume/area/COM/moments comparison the screenshot read-only check uses, over data `fingerprint()` already stores. A digest string keeps byte-exact behaviour. The mechanism this entry recorded was wrong: measured 477 -> 1127 bytes with the count field at offset 40 going 1 -> 6, not '913 bytes differing in 5 flag bits'. Padding attaches a pcurve per new face and the undo drops the faces without dropping the representations, so a fix aimed at masking flag bits would not have worked.
note (2026-10-07, Story 11.2): a digest string that `document_undo` resolves through the server's record cache is now compared like a record (digest, else `massprops_equal`). The G2 driver passes the pre-op digest the preview and the bracket published, so G2.3 now measures geometric identity for published digests (fix option (b)); the post-undo digest of a pad-over-sketch still differs from the pre-op digest. An unknown digest keeps byte-exact behaviour.

### DW-98: The five G2 validators are registered but scored 0.0 — no `planted_op` is executable
origin: story-3-8-gate-g2-exit implementation
source_spec: `spec-3-8-gate-g2-exit.md`
severity: medium
location: benchmarks/g2/fault-injection/score_g2_validators.py, benchmarks/_registry/validators.yaml
reason: Discharges the fixture half of DW-93 and replaces its blocked-scorer half. All 24 `fixture: pending` declarations are gone: `tnp/` (8), `dressup-drop/` (3), `coincidental-hash/` (2) and `wrong-parameter/` (11) now carry real `fixture.FCStd` inputs built by four new FreeCADCmd generators, each case names its `planted_op`, and each has a provenance manifest (`check_provenance OK`). `faults G2` is wired and no longer exit-2. What is still missing is the other half of DW-73: a `planted_op` identifier still resolves to **no callable anywhere in the repo**, for all 24 cases as well as the 4 pre-existing `rollback-boundary/` ones. The fixtures are pre-mutation *inputs* by design (a defect hand-carved into a shape validates nothing), so detection requires running each named op through the live mutation path, which needs FreeCAD and a driver. `score_g2_validators.py` therefore reports every validator with `detected=0`, writes `sensitivity: 0.0`, prints `NOT SCORED: planted_op requires a live in-FreeCAD mutation run`, and exits 1 — the scores are in the registry so leg-b reads them as current-but-below-bar rather than "not in registry", and the gate fails honestly on the measurement rather than on a missing row. Two further gaps: `fingerprint` and `verify_sketch` are cited by G2.3/G2.5 but **no fault case targets either** (`targets_validator` counts: `assertions` 11, `audit_references` 13, `run_mutation` 4, `fingerprint` 0, `verify_sketch` 0), so neither has a suite to be scored over at all; and DW-91's finding stands that the `dressup-drop` silent drop has no Python-reachable trigger on 1.1.1. Fix: implement the `planted_op` callables and author fault suites for `fingerprint` and `verify_sketch`.
status: done 2026-08-01
resolution: resolved by commit 5615db5. `score_g2_infc.py` is an in-FreeCAD scorer modelled on `score_verify_shape.py`, replacing the hardcoded `detected = 0` that the out-of-FreeCAD scorer could never improve on. Measured and reproduced independently: `assertions` 8/8 and `audit_references` 3/3, both at false_alarm 0.000; the other three carry an explicit not_scored reason and the run exits 1 with BARS NOT MET. Caveat: `audit_references` scores 1.000 over only 3 planted cases (CI lower bound 0.439), which clears the bar arithmetically but is thin evidence and should not be read as G2.4 being met.

### DW-99: `benchmarks/g2/heldout/` was committed in plaintext before it was sealed
origin: story-3-8-gate-g2-exit implementation
source_spec: `spec-3-8-gate-g2-exit.md`
severity: medium
location: benchmarks/g2/heldout/
reason: Unlike G1, whose `heldout/` was a `.gitkeep`-only placeholder when Story 2.4 sealed it, G2's 8 held-out cases were committed as readable `case.yaml` files by Story 3.1 and have been in git history ever since. Story 3.8 seals them going forward, which stops further casual reading and makes the unseal/burn ceremony enforceable, but it cannot restore the property that nobody has seen them — anyone with the repo can read them out of history. Expunging them would require rewriting `main`'s history, which the spec explicitly places out of scope for an unattended story. The seal is therefore weaker for G2 than for G1 and the README says so, because a seal implying more integrity than it has is worse than a documented weaker one. Fix (operator decision): either accept the reduced evidentiary value and record it beside the G2 exit result, or author a fresh held-out split that has never been committed unsealed and seal that instead.
status: done 2026-08-01
resolution: resolved by commit 1a21035. The exposed split is retired and replaced with 8 freshly authored commands sealed before they were ever committed, so no plaintext of the new set exists in git. Authored by a subagent with no access to the session that drives the exit; the derivations were verified independently without reading the command text (spherical cap, Pappus, through-hole, corner fillets, hole pattern, mirrored caps -- each matching to four decimal places). Round-trip verified: unsealing recovers 8 cases and the archive holds no readable command text. Remaining limit, recorded in benchmarks/g2/README.md: the key is machine-generated and stored at ~/.freecad-buddy-g2-unseal.key rather than operator-held, so the set is protected against the exit actor but not against the key holder. The 8 exposed commands stay usable as dev cases.

### DW-100: Re-sealing an already-sealed held-out set silently destroys it (`case_count` drops to 0)
origin: story-3-8-gate-g2-exit implementation
source_spec: `spec-3-8-gate-g2-exit.md`
severity: high
location: benchmarks/harness/seal.py (`seal_heldout`, `_staged_case_dirs`), benchmarks/runner.py (`seal_command`)
reason: Hit live while sealing G2. The documented ceremony is stage cases -> `seal` -> delete the staged plaintext, which leaves `heldout/` holding only `SEAL.json` + `heldout.tar.enc`. Running `seal` **again** at that point is accepted without any warning: `_staged_case_dirs` globs `*/case.yaml`, finds nothing (the plaintext is gone by design), and `seal_heldout` treats an empty set as the valid `case_count: 0` placeholder Story 2.4 introduced for G1. It then overwrites both `heldout.tar.enc` and `SEAL.json` with an empty archive, and the sealed cases are unrecoverable from the repo — in this instance they were only recoverable because Story 3.1 had committed them in plaintext (DW-99), which is exactly the property a correctly-sealed future set will not have. Exit code is 0 and the printed line reads `case_count=0`, the only signal. The `case_count: 0` placeholder is legitimate for a never-populated set, so the fix is not to forbid it: `seal` should refuse (exit-2) when a valid `SEAL.json` with `case_count > 0` already exists and no cases are staged, requiring an explicit `--force` to replace a populated seal with an empty one. Related but distinct from the already-logged 2.4 defer that a re-seal wipes `unseal_events`/`burned` history.
status: done 2026-07-31
resolution: resolved by commit 25bb8bb. `seal_heldout` raises `SealError` when a populated seal exists and nothing is staged. Reproduced first: seal two cases, delete the plaintext as the ceremony directs, seal again -> case_count 0 with a new archive hash and no error. Re-sealing a `case_count: 0` placeholder stays allowed, and so does re-sealing over a populated seal WITH cases staged, which is the post-burn recovery `test_a_burned_g2_set_refuses_until_resealed` pins -- a first attempt keyed the refusal only to the existing manifest and broke that path.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-8-gate-g2-exit.md`
  summary: leg-b reports a cited validator as CURRENT even when its fault suite holds zero cases, so `fingerprint` and `verify_sketch` can pass validator currency having validated nothing.
  evidence: `check_validator_currency` (`benchmarks/harness/verdict.py:126-144`) compares only the stored `validator_sha` against the working tree; it never asserts the suite exists. Measured `targets_validator` counts across `benchmarks/g2/fault-injection/`: `assertions` 11, `audit_references` 13, `run_mutation` 4, `fingerprint` 0, `verify_sketch` 0. Today the gate still fails because `stats.sensitivity(0, 0)` returns 0.0, but that is the score check, not the currency check — once DW-98's `planted_op` callables land and the three populated suites score honestly, the two empty-suite validators pass leg-b with no fault case behind them. Fix: fail leg-b for a cited validator whose suite contributed no cases.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-8-gate-g2-exit.md`
  summary: `seal_heldout` silently erases a prior seal's `unseal_events` and `burned` history on re-seal, and accepts a gate that disagrees with the existing manifest.
  evidence: `benchmarks/harness/seal.py:93-121` rebuilds the manifest from scratch on every call — `unseal_events` is reset to `[]` and any `burned` stamp is dropped — so re-sealing a burned set makes it usable again with no record that it was ever burned. The same call also writes whatever `gate` it is handed without comparing it to `read_manifest(heldout_dir)`, so a G1 set can be silently relabelled G2. Distinct from DW-100 (which covers the zero-staged-cases path); this is the history-erasure and gate-mismatch pair. Fix: carry `unseal_events`/`burned` forward, and refuse a gate that contradicts the existing manifest.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-8-gate-g2-exit.md`
  summary: The held-out cipher is a nonce-free keystream derived from the key alone, so re-sealing a fresh set under the same key lets anyone who can reconstruct one plaintext decrypt the other.
  evidence: `_keystream` (`benchmarks/harness/seal.py:32-42`) seeds SHA-256 from `_KEYSTREAM_ROUNDS_TAG + key` only — no nonce, no per-seal salt — so two seals under one key share a byte-identical keystream, and `_xor` is a plain XOR. G2's 8 cases were committed in plaintext before sealing (DW-99), so the current archive's keystream is recoverable by XOR against a tar rebuilt from history using `_build_tar_bytes`' own deterministic parameters. That makes DW-99's stated remediation ("author a fresh held-out split that has never been committed unsealed and seal that instead") ineffective on its own: sealed under the same key, the new set is decryptable with the recovered keystream. Nothing in the README, `docs/decisions/012-*`, or DW-99 says the key must also be rotated. Fix: derive the keystream from the key plus a per-seal random salt stored in `SEAL.json`, and state in the DW-99 remediation that a fresh split requires a fresh key.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-8-gate-g2-exit.md`
  summary: `score_g2_validators.py` writes a 0.0 sensitivity into the registry for a validator it explicitly reports as NOT SCORED, so an unmeasured validator is recorded as a measurement.
  evidence: Running `faults G2` prints `NOT SCORED: planted_op requires a live in-FreeCAD mutation run` for `assertions`, `audit_references` and `run_mutation`, and `NOT SCORED: no fault case targets this validator` for `fingerprint` and `verify_sketch` — then writes `sensitivity: 0.0, false_alarm: 0.0` for all five and prints `wrote .../validators.yaml`. A reader of `benchmarks/_registry/validators.yaml` cannot distinguish "measured, and the validator detected nothing" from "never measured". Today the 0.0 fails leg-b so the gate is honest by accident, but the registry is the artifact NFR2 makes citable and it currently records fiction. Related to but distinct from the already-logged empty-suite currency entry, which covers `check_validator_currency`; this covers the writer. Fix: record an explicit `not_scored` reason instead of a numeric score, and let leg-b fail on its presence.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-8-gate-g2-exit.md`
  summary: Sealing the held-out set deleted the two tests that were the only check on its op-type coverage and its disjointness from the dev split, and nothing on the unseal path re-asserts either property.
  evidence: `tests/external/test_g2_benchmark.py` lost `test_heldout_split_covers_every_op_type` and `test_heldout_commands_are_disjoint_from_dev_commands` in this change; both read plaintext `case.yaml` files, so sealing genuinely makes them unrunnable in CI and their removal is correct. What replaced them attests only the count: `SEAL.json` carries `case_count: 8` and the new `test_heldout_holds_only_the_sealed_pair` asserts no plaintext leaked. A held-out set that silently lost an op type, or that duplicated a dev command, would now pass every check in the repo — and leg-c's dev/held-out gap comparison is only meaningful over a set that is actually disjoint from dev and covers the same op taxonomy. Fix: record the op-type multiset and the per-case command digests in `SEAL.json` at seal time, and re-assert them inside the unseal path once a real exit evaluator exists, so the properties are verified where the plaintext is legitimately available.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-8-gate-g2-exit.md`
  summary: The 11 `wrong-parameter` fault fixtures contain a single `Part::Feature` solid and no `PartDesign::Body` or `Sketcher::SketchObject`, so none of the PartDesign ops their `planted_op` names can be run against them.
  evidence: `build_wrong_parameter_fixtures.py:34-63` builds each fixture with `_box_document`/`_plate_document`/`_cylinder_document`, each adding one `Part::Feature`. Inspected object inventories confirm it, e.g. `g2-fault-wrong-param-pad-direction` holds `[('Part::Feature', 'Box')]` and `g2-fault-wrong-param-revolve-angle` holds `[('Part::Feature', 'Cylinder')]`. Their declared ops are `pad_in_negative_z`, `pocket_at_wrong_depth`, `hole_at_wrong_diameter` and `revolve_through_wrong_angle`, while `features.feature_pad`/`pocket`/`revolve`/`hole` (`src/freecad_buddy/usecases/features.py:511,557,660,781`) each require a `body` and a `profile`. DW-98 frames the remaining work as implementing the `planted_op` callables, but for these 11 cases the fixture itself is the wrong shape, so implementing the callable is not sufficient — the fixture must be rebuilt with a Body and a sketch first. The `tnp/`, `dressup-drop/` and `coincidental-hash/` fixtures were inspected and are structurally sound. Both `check_provenance` and `test_fault_case_carries_its_materialized_fixture` pass over these fixtures, because neither asserts the fixture can host its op. Fix: rebuild the `wrong-parameter` fixtures with a `PartDesign::Body` plus a profile sketch when the `planted_op` callables are implemented.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-8-gate-g2-exit.md`
  summary: The four fault-fixture generators are documented as deterministic but embed a random document UUID and wall-clock timestamps, and no test or CI step ever re-runs them, so a committed fixture cannot be checked against its declared generator.
  evidence: All four scripts open with `"""Deterministic FreeCADCmd generator ...` (`build_tnp_fixtures.py:1`, `build_dressup_fixtures.py:1`, `build_coincidental_fixtures.py:1`, `build_wrong_parameter_fixtures.py:1`), but each `.FCStd` carries a fresh `Uid` and `CreationDate` plus zip-member mtimes, so re-running a generator produces different bytes for identical geometry. The generators are referenced only by the `generator:` field of the 24 provenance manifests; no workflow or test executes them. The `generator:` line is therefore an unverifiable claim, which is the property AD-16's provenance gate exists to establish. Fix: either normalize the written document (fixed `Uid`, pinned timestamps) so a regeneration check is possible, or state in the manifest that the generator output is not byte-reproducible and that the committed fixture is the authority.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-8-gate-g2-exit.md`
  summary: `score_g2_validators.py --check` is documented as the CI verification of the committed G2 scores, but the runner invokes the scorer with no arguments so `--check` is unreachable, and no workflow calls it — unlike G1's equivalent.
  evidence: The `main` docstring (`benchmarks/g2/fault-injection/score_g2_validators.py`) states that `--check` "computes and asserts the bars WITHOUT writing ... so CI verifies the committed scores against the current suites". `faults_command` runs `subprocess.run([sys.executable, str(scorer_path)])` (`benchmarks/runner.py:646`) with no argv, and `.github/workflows/` references only `gen_schemas.py --check` and G1's `score_grader.py --check`. A G2 fault `case.yaml` edit changes the population the committed sensitivity was measured over and stales `validator_sha`, but nothing in CI recomputes it; the staleness surfaces only when a human runs `verdict G2`. Fix: add a G2 `--check` step to the workflow that already runs the G1 one, and let `faults` forward its argv.

### DW-101: Follow-up review still recommended for 3-8-gate-g2-exit after the damping cap was spent
origin: review-budget-followup
source_spec: `spec-3-8-gate-g2-exit.md`
severity: low
reason: The follow-up-review damping cap (limits.max_followup_reviews = 1) was spent with the story finalized (status: done, verify green) while the review pass still recommended an independent follow-up. The work was committed by bmad-loop run 20260731-184817-b11e; this entry preserves the lingering recommendation for a deliberate later review.
status: done 2026-08-04
resolution: the recommended follow-up review was performed. It found four defects the original passes missed, each filed as its own entry and each confirmed by execution rather than by reading: DW-106 (G2.2/G2.3 measure a population that excludes every case they judge), DW-107 (three tests build a status combination production cannot emit, which is why DW-106 survived three reviews), DW-108 (G2.4 counts non-TNP fault cases against the TNP guard) and DW-109 (G2.1's rate counts the fault suites its rule excludes). DW-106 was verified against the producer directly — `transaction.py` emits `"OK"` only on the commit path — and DW-107 was falsified by patching one fixture to its real status and watching the assertion stop being reached. Two Criticals in a gate that reports green over an unmeasured population is a material result; the review was worth running.

### DW-102: `sketch_create` leaves the sketch at document level, so a pad over MCP warns that its profile is out of scope
origin: final whole-branch review of feature_body_create, 2026-08-01
severity: low
location: src/freecad_buddy/usecases/sketches.py (`sketch_create`)
reason: `sketch_create` adds the sketch with `document.addObject` and never calls `body.addObject(sketch)`, so a sketch consumed as a pad profile lives outside the Body that pads it. FreeCAD then emits `PartDesign::Pad: Link(s) to object(s) 'Profile' go out of the allowed scope 'Block'. Instead, the linked object(s) reside within 'N/A'.` The pad still succeeds and the solid is valid, so the consequence today is a warning rather than a wrong result, which is why this is recorded rather than patched. Confirmed pre-existing, not introduced by `feature_body_create`: the identical warning reproduces on the pre-branch path with a Body created directly through `addObject`. What changed is reachability — before `feature_body_create` existed no MCP client could obtain a Body, so no client could reach the warning at all. The in-FreeCAD fixture helper `_sketch` (`tests/infc/test_feature_tools.py:152`) does call `body.addObject(sketch)`, which is why the test suite never showed it. Fix: give `sketch_create` an optional `body` argument that adopts the sketch into that Body, or have the extrude tools adopt an out-of-scope profile inside the bracket. The first is the smaller change and matches how a user builds in the GUI.
status: done 2026-08-02
resolution: resolved by commits 9aefa5b (use case + tests), 8e79981 (test hardening) and d6d2566 (wire schema). `sketch_create` takes an optional `body`; given, the new sketch is adopted with `Body.addObject`. Applied to BOTH creation branches, since the base-plane path returns early and a fix on that path alone would leave a face-attached sketch unadopted. Omitted, the sketch is created at document level exactly as before, so no existing caller changed.

The entry called this cosmetic; measured before fixing, that is right and the fix is scoped accordingly. Geometry is identical either way — same volume, both valid and `Up-to-date`, and the unadopted case survives save and reopen with its profile link still resolving. The real cost is the tree.

**The warning itself is not the acceptance criterion, because it is not observable.** Measured on FreeCAD 1.1.1: it never reaches the addon log, `getStatusString()` or `State` — PartDesign emits it to the GUI Report View only. A first draft of the plan had the live check grep the addon log for it, which would have passed vacuously; every test asserts `Body.Group` membership instead. Confirming the Report View is clear needs a human looking at it.

Verified over live MCP by contrast: with `body`, `query_tree_summary` shows `Prof` as a direct child of `Bracket`; without it, `Prof` appears only as the Pad's profile reference and never as a Body child. Pad volume 500.0 in both.

### DW-103: 35 of the 40 G2 dev cases cannot be driven for want of a Body
origin: phase validation sweep, 2026-08-01
severity: medium
location: benchmarks/g2/dev/, benchmarks/g0/golden-models/
reason: Every G2 dev case opens a golden model as its input document, and all five golden models contain only `Part::Feature` — none holds a `PartDesign::Body`. The five `sketch` cases do not need one; the other 35 (pad, pocket, revolve, hole, dressup, pattern, mirror) each name a `body` that their fixture does not contain, so they cannot run even once a command resolver exists. This sits behind the blocker G2.1 already reports (`no command resolver`) and is not visible from it. `feature_body_create` does not resolve this on its own: it creates an EMPTY Body, while these cases expect to operate on the fixture's existing solid. Fix needs a decision between rebuilding the golden models to carry a Body, having each case call `feature_body_create` first and build its own geometry, or giving the tool the `BaseFeature` adoption that the design deliberately excluded.
status: done 2026-08-02
resolution: the fixture blocker is removed by commits ae232a4 (use case + 7 tests) and 51b33d6 (wire schema). `feature_body_create` takes an optional `base_feature`; given, the new Body adopts that solid, so later features modify it rather than building from nothing.

**Rebuilding the golden models was considered and rejected on measured cost.** `tests/infc/test_golden_models.py:73` asserts each fixture holds exactly one object, and a Body brings eleven (Body, Origin, three axes, three planes, the origin point, and the `PartDesign::FeatureBase`). Six files consume those fixtures, including the E2E sweep, which reads the document root positionally. `base_feature` unblocks the same 35 cases without touching any of it.

The precheck owns validation FreeCAD does not perform. Measured on 1.1.1: a sketch and a shapeless object are both accepted silently, leaving the Body with a null shape and status `Touched`, and a solid a second Body adopts is also accepted, leaving both Bodies reporting the same geometry. Adoption is detected from the candidate's `InList`, where an adopted object gains a `PartDesign::FeatureBase` entry that a merely referenced object (a `Part::Cut` operand, say) does not — verified against `Body.cpp:445-473`.

Verified over live MCP against the real `box-10-20-30.FCStd`: the adopted Body reports the fixture's 6000.0, and a 6x12x5 pad on its top face yields 6360.0 with the bbox growing to [10, 20, 35]. The fixture was closed without saving.

**This removes the fixture blocker only; it does not make the 35 cases run.** They still need the command resolver G2.1 reports, and their `case.yaml` files carry no `tool`/`args` for a driver to execute (DW-96).

### DW-104: The tools' required-field lists were never audited against FreeCAD's own optionality
origin: operator ruling on DW-79, 2026-08-03
severity: medium
location: src/freecad_buddy/hosts/tool_catalog.py (17 `required` lists across the sketch and feature tools)
reason: The wire schemas impose required fields the application does not. Measured on FreeCAD 1.1.1: a bare `PartDesign::LinearPattern` defaults `Occurrences=2`, `Length=100.0 mm`, `Mode='Extent'`, `Reversed=False` and `TransformMode='Features'` — none is required — yet `feature_pattern` lists `occurrences` as required, so the bridge refuses a call FreeCAD would accept and fill in. Seventeen `required` lists exist across the sketch and feature tools and none has been checked against the underlying defaults.

The operator's principle, now recorded in CLAUDE.md: a field FreeCAD accepts as optional is optional on the wire, a field it requires is required, and fields the bridge invents are ours to decide.

Not a blanket drop. "FreeCAD has a default" does not always mean "the caller should omit it" — a pad with no `length` is legal to FreeCAD and useless as an instruction, and an intent-bearing `name` has no FreeCAD counterpart at all. Each list needs a per-field ruling against the measured default, and each drop is a wire-contract change that may touch existing tests and callers, which is why this is its own pass rather than folded into DW-79. Fix: probe each tool's target type for its defaults, compare against the declared `required` list, and rule per field.
status: done 2026-08-04
resolution: audited all 17 lists against measured FreeCAD 1.1.1 behaviour; spec at `docs/superpowers/specs/2026-08-04-required-field-parity-design.md`. Three fields drop — `feature_fillet.radius`, `feature_chamfer.size`, `feature_pattern.occurrences` — and everything else stays, each for a stated reason.

**The entry's own premise was half wrong.** `Occurrences` defaults to 2 for a linear pattern but **3 for a polar one**, so "defaults `Occurrences=2`" holds only for the linear kind and no single wire default would be right for both. Both values are pinned by their own test.

**A property having a default does not mean FreeCAD accepts the omission.** `Revolution.ReferenceAxis`, `Mirrored.MirrorPlane` and every `Profile` all default to `None` and recompute `Touched, Invalid` with no shape. The test used throughout was whether the feature recomputes to a valid solid with the field left alone, not whether the property has a value.

The drop was not schema-only: `_positive_length(radius, "radius")` raises on `None`, so removing the field from `required` alone would have moved the rejection one layer down without changing the answer. Use case and wire changed together, matching the pattern `feature_pattern` already followed for `angle`.

`name` is kept required although FreeCAD auto-names, because it is bridge-invented: it sets both the `Label` and the object `Name`, and every downstream tool addresses objects by the name the caller chose. `feature_datum.attachment` is kept because the tool builds attached datums and its `map_mode` defaults to `FlatFace`; an unattached datum is a different object, not a defaulted one.

The audit also found the inverse defect — a requirement both layers enforce and the wire never states — filed as DW-113.

Verified by reverting: removing the use-case guards fails three of the five new in-FreeCAD tests. Each omission case is paired with an explicit-value case, so an implementation ignoring the argument entirely would fail rather than pass by accident.

### DW-105: `feature_pattern`'s `offset` was absent from the wire schema, making offset-mode patterns unreachable
origin: DW-82 implementation, 2026-08-03
severity: medium
location: src/freecad_buddy/hosts/tool_catalog.py (`feature_pattern` schema)
reason: `feature_pattern` implements two spacing behaviours — an extent mode that spreads occurrences across a total `length`/`angle`, and an offset mode that steps by a fixed `offset` (`_PATTERN_OFFSET_MODES`, `features.py:63`). The use case reads an `offset` argument and validates it as a length for a linear pattern and an angle for a polar one (`features.py:1356`/`1358`). The wire schema declared `length`, `angle` and `mode` but **never declared `offset`**, and the schema sets `additionalProperties: False`, so any caller sending it was refused at the input-schema gate. The offset-mode half of the tool was therefore unreachable over MCP, exactly as the whole feature surface was before `feature_body_create` existed.
status: done 2026-08-03
resolution: closed by commit df811c7, which added `"offset": _QUANTITY_SCHEMA` while splitting the quantity schemas for DW-82. Found by the implementer while executing that plan: the plan's mapping table named a row for the field, and there was nothing to retarget because the key did not exist. The wide schema is correct for it — the dimension is chosen at runtime by `kind`, so narrowing it to millimetres would refuse every polar pattern that steps by offset.

Recorded as its own entry rather than folded into DW-82 because it is a different defect: DW-82 was a field whose declared type was too permissive, this was a field that was never declared at all.

### DW-106: G2.2's rollback clause and G2.3's snapshot path measure a population that structurally excludes every case they judge
origin: DW-101 follow-up review of 3-8-gate-g2-exit, 2026-08-04
source_spec: `spec-3-8-gate-g2-exit.md`
severity: high
location: benchmarks/harness/g2_collect.py (`_applied` at :97, consumed at :224 and :236 and :300)
reason: `_applied()` keeps only outcomes whose `status == "OK"`, but a failed post-verify never carries that status, so G2.2's second clause and G2.3's snapshot-restore check both iterate a list from which every case they exist to judge has already been removed. Verified independently of the reporting review by reading the producer: `usecases/transaction.py` emits `"OK"` at exactly one place (`:571-574`), on the commit path, reached only when `report["passed"]` is True; every rollback path returns `SPEC_FAILED` (`:595`) or `_rollback_status(report)` (`:269-275`), which returns only `RECOMPUTE_ERROR` or `SPEC_FAILED`. So `status == "OK"` and `post_verify.passed is False` cannot co-occur. Consequence: G2.2's rollback criterion reports `passed=True` over a population it never inspected, and G2.3 prints `snapshot-restore path taken by: none` even when the path was taken. The `(N driven case(s) executed no op: ...)` note also misdescribes those rows — they executed, mutated, and rolled back. Fix: `_applied()` must keep outcomes that carry a `mutation` block regardless of terminal status, and keep excluding only the `INVALID_INPUT` rows that genuinely executed nothing.
status: done 2026-08-04
resolution: the reported fix — widen `_applied()` to keep anything carrying a mutation block — was measured before adopting and **rejected**: over 20 committed plus 5 rolled-back ops it corrected the snapshot count (0 -> 5) but drove the undo rate 1.0 -> 0.8 and raised a spurious `G2.3.expectation` failure. Cause: `case_run.py:178` skips `document_undo` for a rolled-back op, so those rows carry no `undo` record and a single widened population counts each as an undo that failed to match.

The root cause is one concept doing two jobs, so the fix splits it. `_executed()` selects rows carrying a `mutation` block — the discriminator `case_run._apply` already provides, since both its `INVALID_INPUT` returns emit an empty `structured_content`. `_committed()` keeps the old status predicate. G2.2 grades both clauses over `_executed`; G2.3 grades its undo rate over `_committed` and its snapshot-restore report over `_executed`. Falsified after fixing: reverting `_executed` to the status predicate fails exactly the four tests that cover it.

### DW-107: Three G2.2 rollback tests build a status/post_verify combination production cannot emit, so they cannot falsify what they guard
origin: DW-101 follow-up review of 3-8-gate-g2-exit, 2026-08-04
source_spec: `spec-3-8-gate-g2-exit.md`
severity: medium
location: tests/external/test_gate_g2_exit.py (:290, :313, :331)
reason: `test_g2_2_fails_a_failed_verify_whose_rollback_is_unproven`, `test_g2_2_fails_a_rollback_with_no_human_readable_explanation` and `test_g2_2_passes_a_proven_rollback_carrying_its_reason` each construct a `FakeOutcome` taking the dataclass default `status="OK"` together with `post_verify.passed=False` — the combination DW-106 shows is unreachable. Falsified directly rather than argued: setting `status="SPEC_FAILED"` on the first test makes it fail immediately with `no driven case executed an op: nothing to measure post-verify over`, proving the assertion never reached the unproven-rollback check it names. The file was restored afterwards; the working tree is unchanged. These three tests are why DW-106 stayed invisible through three review passes — they exercise the collector only along a path production never produces. Fix with DW-106, in the same change: the fixtures must carry the terminal status their scenario really produces.
status: done 2026-08-04
resolution: the three fixtures now carry the terminal status their scenario really produces (`SPEC_FAILED`), and three tests were added for the population split — a rolled-back op graded rather than filtered out, a snapshot restore reported, and an undo rate that ignores a rolled-back op. One of the new tests was itself found unable to falsify on first writing: it asserted `"c2" in json.dumps(report)`, which matched an unrelated mention of the same case id in the unexecuted-note, so it was tightened to assert the check's `measured` count. Verified by reverting the collector and confirming each test fails.

### DW-108: G2.4's population is every fault-declaring case, not the cases targeting the validator it cites
origin: DW-101 follow-up review of 3-8-gate-g2-exit, 2026-08-04
source_spec: `spec-3-8-gate-g2-exit.md`
severity: high
location: benchmarks/harness/g2_collect.py (`collect_g2_4` at :360), benchmarks/g2/case_run.py (`CaseOutcome`, :44-65)
reason: `collect_g2_4` selects every case declaring a `fault.kind`, but only the 8 `tnp/` cases target `audit_references`, the validator G2.4 cites. The 8 `wrong-parameter` planted defects (geometry errors) and the 2 `rollback-boundary` ones (transaction aborts) also declare a planted defect, and a correctly-working TNP guard leaves them `CLEAN` — which the collector then files as `false_clean`. A perfect guard therefore fails G2.4, with the report naming ten false-cleans that never occurred. `CaseOutcome` carries no suite or `targets_validator` field, so the collector has nothing to filter on and the fix needs a new field carried from the case file. Same class as a defect a prior pass already patched once (dev cases -> fault-declaring cases); that patch stopped one step short of the cited validator.
status: done 2026-08-04
resolution: the entry's own cost estimate was wrong, and so were the reviewer's counts. **`targets_validator` already exists in all 28 G2 fault case files** — no new field was invented, only threaded through `CaseOutcome` (which read `fault.kind` and dropped it). The real distribution: `audit_references` 13 (tnp 8, dressup-drop 3, coincidental-hash 2), `assertions` 11, `run_mutation` 4. So G2.4's correct population is 13, not the 8 reported, and the contamination is 15, not 10.

`collect_g2_4` now selects the cases whose declared `targets_validator` names one of the criterion's own `cited_validators`, read from `gate.yaml` rather than hardcoded. Eight pre-existing test fixtures declared no validator and were given the declaration real `tnp/` cases carry; verified they still pass with the filter reverted, so updating them weakened nothing.

### DW-109: G2.1's pass rate counts the fault suites its own rule says never count
origin: DW-101 follow-up review of 3-8-gate-g2-exit, 2026-08-04
source_spec: `spec-3-8-gate-g2-exit.md`
severity: low
location: benchmarks/harness/g2_collect.py (`collect_g2_1` at :199)
reason: `benchmarks/g2/gate.yaml:15` and `benchmarks/g2/README.md:11` both state the fault suites "never count toward the G2.1 pass rate", and the spec repeats it as a Never clause, but `collect_g2_1` measures over the whole unfiltered outcome list. Since this commit made a dev `run G2` drive `fault-injection/` into the same list `dev/` feeds (`benchmarks/runner.py:84`), the planted defects now enter the rate. A perfect copilot — 40/40 dev cases passing, 17 planted defects failing their assertions exactly as designed, 11 controls passing — measures 0.75 against a 0.85 bar. Low severity because it fails closed: it cannot turn a red gate green, only make G2.1 unpassable. The number reported is still not the rate the rule names. Depends on the same missing suite field as DW-108.
status: done 2026-08-04
resolution: same one-field fix as DW-108. `collect_g2_1` excluded nothing at all — it called `_majority_passed(outcomes)` on the raw list, while `runner.py:82-83` states the contract every other collector honours: "both feed the same outcome list; each collector selects its own population from it". It now drops fault cases before measuring, and reports `not_collected` if a run holds only fault cases rather than dividing by zero. Measured before fixing with real suite sizes: 20 passing dev cases plus 11 planted defects gave 0.6452 against the 0.85 bar.

### DW-110: A preview token replays without limit when the mutation leaves the document digest unchanged
origin: DW-95 follow-up review of 3-7-confirmation-flow-verified-undo, 2026-08-04
source_spec: `spec-3-7-confirmation-flow-verified-undo.md`
severity: medium
location: src/freecad_buddy/usecases/confirm.py (`:195-200`)
reason: Promotes an earlier review note that recorded this as explicitly **not measured end-to-end**. It is now measured. The gate performs five checks — expiry, doc, tool, `args_digest`, and `fingerprint_before` — and carries no nonce store and no single-use marker (grep for `nonce|jti|single_use|consumed|_used` over `confirm.py` returns 0). So the only replay defence is the digest comparison at `:197`, and any committed mutation that does not move the digest leaves its token verifying until expiry. Measured under FreeCAD 1.1.1: one `preview_dry_run` token for `feature_set_parameters` writing a property the value it already holds was accepted **six times**, `UndoCount` 1 -> 7, every call `status: OK` with `rolled_back: False`, the digest `b909aea3eea2f4e0` before and after. Reachable on destructive tools too: `sketch_remove_geometry` on a construction edge (excluded from the sketch Shape) left the digest at `bbafb0fc7051d705`, so the gate accepted the replayed token and only the tool's own index-bound precheck refused it — an accidental guard that does not generalise to a tool whose target identity survives its first application. The contract overstates the guarantee: the spec's I/O matrix (`:60`) promises `INVALID_INPUT` for "Replay after apply" with "no separate nonce store", and the design note (`:221`) says replay "falls out for free, because the fingerprint has moved". Both assume the digest always moves; it moves only for shape-changing ops. Fix: either add a single-use marker, or correct the design note and the I/O matrix to state the condition.
status: done 2026-08-04
resolution: ruled by the operator — add the single-use marker rather than correcting the design note. `PreviewTokenPayload` carries a `jti`, and `verify_confirm` refuses a token whose id an authorized mutation already spent.

Keying the spent set on the token string was measured and rejected: two previews of the same operation on an unchanged document produce byte-identical tokens, because `exp` is whole seconds and every other payload field is equal, so spending one would pre-spend the other. `jti` also makes the two distinguishable.

The set is bounded by the expiry it stores rather than by a size cap. `verify_confirm` refuses an expired token BEFORE consulting the spent set, so an entry past its own deadline can never authorize anything again and is swept on the next write — keeping the set proportional to the tokens live in one TTL window, not to the tokens ever issued.

Spent by `spend_confirm` at the same point as the approval audit, after any precheck, so a call refused before it runs leaves its token usable and the caller can correct the arguments and re-send rather than re-preview. Only the token path spends: an auto-approved call presented no token, and a preview authorized nothing.

`test_replaying_an_accepted_token_after_the_apply_is_refused` asserted the mechanism ("no separate nonce store") rather than the behaviour, so it was updated to assert the refusal. The state-check path keeps its own coverage in the test at `:391`. The spec's I/O matrix row and design note both stated the guarantee unconditionally and were corrected in the same change.

### DW-111: `preview_dry_run` writes an `approval` audit record for a mutation that never happened
origin: DW-95 follow-up review of 3-7-confirmation-flow-verified-undo, 2026-08-04
source_spec: `spec-3-7-confirmation-flow-verified-undo.md`
severity: medium
location: src/freecad_buddy/usecases/confirm.py (`:241-249`), src/freecad_buddy/usecases/features.py (`:375`), src/freecad_buddy/usecases/sketches.py (`:546`)
reason: `gate_mutation`'s exemption branch returns a `preview_copy` `ApprovalRecord`, and both mutation use cases pass every record — that one included — to `confirm.audit_approval`. Because a preview runs the op use case on its throwaway copy, the exemption branch fires and an `approval` line lands in the production audit log for an operation that was never authorized and never applied. Reproduced independently of the reporting review, with a real sink and **only** a `preview_dry_run` and no apply: `approval records written by a preview alone: 1`, `mode='preview_copy'`, `fingerprint_before=None`, and the recorded handle was the temp copy's (`fcb-doc:azPwFiYxk6TuK3BQ-CU85g`) while the live document was `fcb-doc:Lrz3cvKnBlVpg4kYDB6MUQ` — so the line names a document `_discard_tempdoc` destroys before the envelope is built. This contradicts the sink's stated contract verbatim (`adapters/audit_log.py:5-6`: "An **authorized geometry mutation** additionally appends one `event:"approval"` record"); a preview is neither authorized nor a mutation. Fix: do not audit the `preview_copy` mode, or have the preview pass no sink.
status: done 2026-08-04
resolution: the suppression signal was already present and simply unread. `audit_approval` wrote any record handed to it and never inspected `approval["mode"]`, while `preview.py:472` calls the op with no `audit_sink`, so the write fell through to the module-global production sink at `confirm.py:325`. `audit_approval` now returns without writing for the `preview_copy` mode. Falsified after fixing: removing the two-line guard fails exactly the two tests that cover it.

### DW-112: The three approval-record tests filter out the very record that would fail them
origin: DW-95 follow-up review of 3-7-confirmation-flow-verified-undo, 2026-08-04
source_spec: `spec-3-7-confirmation-flow-verified-undo.md`
severity: medium
location: tests/infc/test_confirm_gate.py (`:405`, `:422`, `:428`)
reason: Why DW-111 was invisible. `test_an_accepted_token_writes_an_approval_record_naming_the_token_mode` (`:405`) and `test_an_auto_approved_call_records_that_it_was_automatic_and_what_it_covered` (`:422`) both filter `self.sink.records` by `mode == "preview_token"` / `"auto_approve"` **before** asserting `len(approvals) == 1`, so the spurious `preview_copy` record is removed from the population the assertion counts and both pass whether or not it is written. `test_a_refused_call_writes_no_approval_record` (`:428`) does assert `records == []`, but calls `self.pad(None)` with no preview, so the exemption branch never runs — the one test whose assertion could catch it uses the one fixture that cannot produce it. `preview_copy` appears nowhere under `tests/` (grep returns nothing). Fix with DW-111: assert the total record count, not a filtered subset, and add a preview-only case.
status: done 2026-08-04
resolution: the two filtered assertions now check the total record count before filtering by mode, so a spurious record fails them instead of being removed from the population they count. A `test_a_preview_writes_no_approval_record` case was added — the preview-only fixture the existing tests lacked. Both were confirmed to fail against the unfixed code.

### DW-113: `feature_pattern`'s direction and axis are demanded by both layers and declared by neither
origin: DW-104 required-field audit, 2026-08-04
severity: low
location: src/freecad_buddy/hosts/tool_catalog.py (`feature_pattern` schema), src/freecad_buddy/usecases/features.py (`_resolve_direction`, :1244)
reason: The inverse of the defect DW-104 fixed. `feature_pattern` names `direction` for a linear pattern and `axis` for a polar one, and `_resolve_direction` raises `ValidationError` on `None` for whichever the `kind` selects. Measured on FreeCAD 1.1.1: `LinearPattern.Direction` and `PolarPattern.Axis` both default to `None` and the feature then recomputes `Touched, Invalid` with no shape — so both FreeCAD and the use case demand the field, and the wire `required` list mentions neither. Which one is needed depends on `kind`, which a flat `required` list cannot express; JSON Schema states it with `if`/`then`, and **the catalog uses no conditional schema anywhere today** (`allOf`, `oneOf` and `"if"` all return nothing from `tool_catalog.py`). Low severity because the current behaviour is not wrong — a missing selector is refused with a clear message naming the field — but the boundary is silent about a requirement it enforces, which is the contract-honesty gap DW-104 set out to close. Fix: introduce the conditional schema, and decide at the same time whether the drift-checker and `preview_dry_run`'s generic `operation.args` need to understand it.
status: done 2026-08-04
resolution: `_feature_schema` takes an optional `conditional` mapping a discriminating field's value to the fields that value makes mandatory, emitted as `allOf`/`if`/`then`. `feature_pattern` declares `("kind", {"linear": ["direction"], "polar": ["axis"]})`, so the boundary states the requirement both FreeCAD and `_resolve_direction` already enforced. Neither selector is in the unconditional `required` list, which would refuse every call of the other kind.

The catalog's first conditional schema, as the entry anticipated. No drift-checker change was needed — `gen_schemas --check` passes, because input schemas are hand-authored for the MCP client and are not generated from the contract types.

Validated with a real `Draft202012Validator` rather than by reading the keywords: a linear call carrying `direction` and a polar call carrying `axis` are accepted, and each kind missing its selector is refused. Writing that test caught a mistake of my own — the first fixture used `{"object": "Pad"}`, which is not a valid selector: a selector carries its own `kind` (`mapped_name`/`geometric`), distinct from the pattern's.

- source_spec: `_bmad-output/implementation-artifacts/spec-harness-copy-install-proxy-discovery.md`
  summary: `AGENTS.md` §16 still describes proxy venv discovery as only a walk from the package `__file__`, without the `repo-root.txt` marker that a built-copy install now uses.
  evidence: `AGENTS.md:440` reads "(walk from the package's `__file__` to the repo root) and run the serve module directly"; `CLAUDE.md:440` and `integration-mcp-freecad.md:136` gained the marker clause. Deferred because the fix edits an agent-context file, and `AGENTS.md` also carries the operator's own uncommitted edits.

- source_spec: `_bmad-output/implementation-artifacts/spec-harness-copy-install-proxy-discovery.md`
  summary: The `_discover_external_python` docstring promises the returned venv has `freecad_buddy` and `mcp` importable, but the code only checks that the interpreter file exists.
  evidence: `bootstrap.py` docstring: "Returns the venv python whose ``freecad_buddy`` + ``mcp`` are importable, or ``None``."; the loop returns on `if candidate.is_file():`. A venv synced without the `mcp` extra passes discovery and the proxy then fails at spawn, visible only in `mcp-proxy.log`. Pre-existing line, unchanged by this spec.

- source_spec: `_bmad-output/implementation-artifacts/spec-harness-copy-install-proxy-discovery.md`
  summary: The "MCP proxy not auto-started" log message tells the operator to run `uv sync`, which is the wrong fix for a built-copy install whose `repo-root.txt` marker is missing or stale.
  evidence: `_start_mcp_proxy` logs "no .venv/venv interpreter found next to the addon ... Create the project venv (uv sync) so the addon can find it". For a copy install the cause is the marker, and the fix is a rebuild with `scripts/build_addon.py`. Message text predates this spec.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: Six external tests fail at baseline because `benchmarks/_registry/validators.yaml` carries stale `validator_sha` rows for the G1 `grader` and the G2 `verify_sketch` validators, so the CI `External suite` step is red before any new change.
  evidence: `test_gate_g1_exit.py` (2), `test_gate_g2_exit.py` (1) and `test_harness_g1.py` (3) fail identically at `029a886` in a clean worktree and on `feat/epic-4-spec-to-part`.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: Story 4.2 must define `expect_bbox`/`expect_extent` axis order in the anchor frame (sorted extents or frame-axis order) before grading, because `g3-dev-009` on `XZ_Plane` expects `[30.0, 30.0, 20.0]` and a frame-axis reading of a revolve about the sketch v-axis gives `[30, 20, 30]`.
  evidence: Unverified — settled by the 4.2 `expect_bbox` definition and a replay of 009 on both legs.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: Story 4.2's plan replayer must convert each `{tool, args}` plan step to the `PlanStep` tuple, bind `'$doc'` to the handle `document_create` returns, run preview/confirm (AD-5), and confirm the plan assumptions (body plane named `XY_Plane`, XZ sketch normal -Y, a pocket that cuts nothing is accepted, the `select: {diameter, axis}` selector syntax, and a `largest_planar_face` origin at the face centroid).
  evidence: `scripted_backend.py:26` `PlanStep = tuple[str, dict]`; the G3 plans store mappings and have only passed schema checks, never a FreeCAD replay.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: The 16 G3 fault-case provenance manifests record `license_checked: {by: claude-agent (not the operator)}` and need an operator countersign.
  evidence: `benchmarks/_registry/provenance/g3-fault-plan-*.yaml` and `g3-threat-*.yaml`; the license check is an agent self-attestation until the operator signs.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: The sealed G3 held-out split (7 specs) was restored without being re-read and may carry the same weak-assertion defect that DW-122 and review pass 1 fixed in the dev specs.
  evidence: `benchmarks/g3/heldout/SEAL.json` `unseal_events: []`; reading the specs spends an unseal event, so the check belongs to the operator before the G3 exit run.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: Planted corrupted plans for specs 003, 007, 008, 010 and 011 have no faithful control, so Story 4.2 must prove each planted plan grades PASS_CLEAN with its planted step reverted before a DETECT on it counts toward sensitivity.
  evidence: Only 3 of 10 planted plans are pinned to a control (`PAIRED_WITH_CONTROL` in `tests/external/test_g3_benchmark.py`); `hole-on-wrong-face` also differs from `blind-hole-made-through` at steps 3 and 6. Settled by a FreeCAD replay with the planted step reverted.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: `.github/workflows/ci.yml` is invalid YAML because a step name contains an unquoted `: ` (`name: G2 fault fixtures are all materialized (no 'fixture: pending')`), so GitHub cannot parse the workflow and no CI job runs.
  evidence: `yaml.safe_load` on `029a886:.github/workflows/ci.yml` fails at that line; introduced by `74fa25f` (2026-07-31). Quoting the name fixes the parse; the G3 stub step added by this story parses once it is quoted.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: `view_fit_viewport` frames a 1.81 mm x 0.86 mm region (an all-grey viewport) on a document whose body holds a coordinate-system datum attached to a one-point sketch, while FreeCAD's own Fit all frames the 60 mm plate correctly.
  evidence: Live FreeCAD 1.1.1, replay of `g3-fault-plan-control-named-datum-honoured`; `tests/uat/run/2026-10-03-02/evidence/07-named-datum-control.png` (after `view_fit_viewport`, status bar "1.81 mm x 0.86 mm") vs `08-named-datum-fitall.png` (after the Fit all toolbar button). The fit likely bounds a datum or sketch object, not the solid.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-1-entry-gate-g3e-spec-set-assertions-fault-suite.md`
  summary: `g3-dev-007` expects the volume of a flat-bottomed 15 mm blind bore, but the prose does not say flat-bottomed, so a faithful build with `feature_hole` (118 degree drill point) fails `expect_volume` by 135.9 mm^3, outside the 0.1 % band.
  evidence: Live replay: a `feature_hole` build of the bore gave 60667.63 mm^3 against the spec's 60803.54; the plans now use `feature_pocket`. Needs a spec decision: state "flat-bottomed" in the prose, or include the drill-point cone in the expected volume.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2-assertion-primitives.md`
  summary: Story 4.2b — replay every G3 corrupted plan through MCP, grade each built part with its spec's assertions, record sensitivity >= 95 % / false-alarm <= 5 % with a G3 `validator_sha` (G3.E.4), and prove each covered spec's anchor frame resolves identically on the 1.0.x and 1.1.x legs (G3.E.3).
  evidence: Split from Story 4.2 on 2026-10-03 to keep each spec under the token budget; 4.2b needs the 4.2a primitives first. Decisions already taken by the human for 4.2b: (3A) resolve frames on every part the corrupted-plan suite builds (controls and reverted planted plans) on both legs, plus a symmetric-shape tie-break test per frame kind; `gate.yaml` G3.E.3 lists covered specs and leaves the rest listed as not proven. (4A) add `faithful_args` to the planted step of all 10 planted cases; the scorer replays each plan planted and reverted; a reverted build that does not grade clean makes the case `INVALID_INPUT`; reverted builds count as clean controls (14 controls). Post-hoc data edit, disclosed in `benchmarks/g3/README.md`. Only FreeCAD 1.1 is installed locally; the 1.0.x leg needs a new micromamba env or CI (G0.4 per-leg artifact pattern, `.github/workflows/ci.yml:110-141`).

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2-assertion-primitives.md`
  summary: The AD-13 `largest_planar_face` tie-break step "lowest sorted mapped name" reads a mapped name whose `;:H<tag>` part changes between sessions, so the step can pick different faces on different runs or legs; Story 4.2b must test it on both legs and, if it is unstable, propose an AD-13 correction (drop the mapped-name step for a geometric one, or compare names with the tag part removed).
  evidence: Replays of `g3-fault-plan-control-equivalent-step-order` on FreeCAD 1.1.1 resolved to `#78:1;:H453,F` (headless) and `#78:1;:H1306,F` (GUI) — `tests/uat/run/2026-10-03-03/evidence/00-headless-replay.jsonl:1`, `01-gui-replay.jsonl:1`. The step is reached only after area and centroid Z tie; no current G3 spec reaches it. The banner `entity` text is therefore not comparable across runs for this kind.

- source_spec: `_bmad-output/implementation-artifacts/spec-4-2b-replay-scoring-cross-leg-frames.md`
  summary: On FreeCAD 1.0.0 the in-FreeCAD suite has 2 failures and 1 error (`test_feature_tools` linear pattern with no occurrences gets 3, test expects 2; `test_document_lifecycle` capability probe expects a `?`-prefixed enum member that 1.0 does not list), so the CI 1.0.x headless leg stops before its later steps, including the G3 replay and frame check.
  evidence: `FreeCADCmd tests/run_tests.py` in a micromamba env with `freecad=1.0.0 python=3.11` gives `FAILED (failures=2, errors=1, skipped=17)` at both `479e44e` and the Story 4.2b tree; the same tests pass on 1.1. Settle by making the two tests version-aware or by fixing the default the tools rely on.

- source_spec: `_bmad-output/implementation-artifacts/spec-drop-freecad-1-0-support.md`
  summary: Resolves two entries above. (1) The FreeCAD 1.0.0 in-FreeCAD suite failures (2 failures, 1 error) that stopped the CI 1.0.x headless leg. (2) The unparseable `.github/workflows/ci.yml`.
  evidence: (1) The 1.0.x leg is removed: the project targets FreeCAD 1.1 only (decision D1, 2026-10-03). `ci.yml` has one headless leg `{freecad: "1.1.3", python: "3.11"}`, and the 1.0-only tests are removed. On FreeCAD 1.1.3 the in-FreeCAD suite gives `Ran 672 tests ... OK (skipped=1)`. (2) The step name `"G2 fault fixtures are all materialized (no 'fixture: pending')"` is quoted. `yaml.safe_load` parses all three workflows, and `ci.yml` has jobs `arch-checks`, `headless`, `g0-verdict` and `render`.
  resolution: resolved by spec-drop-freecad-1-0-support.

- source_spec: none
  summary: TC-99 (AD-25) fails differently than documented — the per-session working directory and its start-of-session sweep are now partly implemented, so the TC-99 AD-25 scenarios (03, 04, 05) no longer show the recorded deviation; decide which parts to promote into the green gate and update TC-99 and the spine gap note.
  evidence: UAT run `tests/uat/run/2026-10-03-04` (HEAD bece7ac, FreeCAD 1.1.4), TC-99-03/04/05 reported FAILS-DIFFERENTLY by the UAT runner; test-plan §9 says a TC-99 scenario that fails differently is a real finding.

- source_spec: none
  summary: A second RPC client against the in-FreeCAD listener connects and then hangs, instead of the documented immediate refusal (`WinError 10061`) — TC-99-07 (AD-26, sequential `_accept_loop`) fails differently, so a waiting client can block with no busy error and no timeout reported.
  evidence: UAT run `tests/uat/run/2026-10-03-04`, TC-99-07 FAILS-DIFFERENTLY (second client connects and hangs). Settle by reading `adapters/rpc_listener.py` `_accept_loop` backlog and the client's connect/read timeouts, and by deciding whether AD-26's `-32000` busy error is now required.

- source_spec: none
  summary: GUI test recovery is blocked when FreeCAD and the `cua-driver` daemon run elevated but the agent shell does not — a modal dialog cannot be dismissed in the background (UIA timeout), and `WM_CLOSE`, `taskkill` and `kill_app` are all refused, so a stuck FreeCAD needs a human.
  evidence: UAT run `tests/uat/run/2026-10-03-04`, TC-99-08: FreeCAD pid 32296 stuck on a modal "Open document" dialog after `invoke_menu ["File","Open…"]` with MCP down; Cancel click `background_unavailable`, `WM_CLOSE` denied, `taskkill` Access denied, `kill_app` `foreign_process_termination_denied`. Settle in the GUI e2e harness standard: launch FreeCAD at the same integrity level as the agent shell, and avoid modal file dialogs in scripted steps (open documents through MCP or a path argument).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-1-documents-and-queries.md`
  summary: Correct UAT test cases TC-02-13 (save-as label becomes the file stem) and TC-15 (renders now sit in `<workdir>/tmp/FCB_TMP_session_<pid>_<token>/`, not directly in `tmp/`) in Story 10.7.
  evidence: `tests/uat/testcases/TC-02-document-ingestion-and-handles.md:528` expects the create label after reopen; `TC-15-self-verifying-fit-regression.md:273-279` counts files directly under `<workdir>/tmp`. Story 10.1 forbids UAT test-case edits.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-1-documents-and-queries.md`
  summary: The default workdir `freecad-buddy-workdir/` is cwd-relative and not git-ignored, so a host started from the repo root leaves it untracked there.
  evidence: `git status` shows `?? freecad-buddy-workdir/` at the repo root before Story 10.1 started; `documents.py` `workdir_root` default is relative.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-1-documents-and-queries.md`
  summary: Correct the test-case defects that UAT run 2026-10-04-01 found in TC-02-01, TC-02-15, TC-05-14, TC-08-06 and TC-12-13 (Story 10.7).
  evidence: `tests/uat/run/2026-10-04-01/report.md` section "Test-case defects for Story 10.7" lists each Then, the actual product result, and why the product is correct.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-2-sketch-and-verify-correctness.md`
  summary: Add G2 fault cases that target `verify_sketch` (redundant sketch, non-converged solve, partial redundancy only) so its score is measured, not `not_scored`.
  evidence: `benchmarks/_registry/validators.yaml` `verify_sketch` has `sensitivity: 0.0` and `not_scored: "no fault case targets this validator"`; Story 10.2 changed its pass rule.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-2-sketch-and-verify-correctness.md`
  summary: Check in the FreeCAD 1.1.4 GUI that `verify_sketch` (which now calls `solve()`) does not mark a saved, already-solved document modified.
  evidence: `solve()` writes geometry only when it returns 0 and the geometry differs (`SketchObject.cpp:611-623`); all Story 10.2 runs were headless FreeCADCmd 1.1.3.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-2-sketch-and-verify-correctness.md`
  summary: Correct TC-03-05 and TC-03-06 in Story 10.7: the MixedProfile set carries a fully redundant constraint, which now fails like FreeCAD's own execute instead of passing with a warning.
  evidence: Story 10.2 D1 (follow FreeCAD: full redundancy is a HARD FAIL); `SketchObject.cpp:301-304`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-2-sketch-and-verify-correctness.md`
  summary: Correct TC-03-12 ("Redundant constraints warn and commit") and the TC-07 duplicate-Horizontal step (`TC-07-verification-and-export-pairing.md:120`) in Story 10.7: full redundancy now rolls back with `RECOMPUTE_ERROR`.
  evidence: Story 10.2 D1/D2; `tests/uat/testcases/TC-03-sketch-authoring.md:471-491` expects `OK` and a `sketch.redundant` warning.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-3-feature-tools-and-mutation-protocol.md`
  summary: Post-verify now runs `audit_references` on short-circuit paths; if it raises on an invalid object, the op-exception handler replaces the `RECOMPUTE_ERROR` verdict with a generic `SPEC_FAILED`.
  evidence: Unverified (maybe-false, medium if true). Settle by running `sketch_remove_geometry` that leaves a Pad with a null shape (TC-05-17 shape) through post-verify and checking the status stays `RECOMPUTE_ERROR` with a `FLAGGED` audit.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: Correct TC-14-13 in Story 10.7: framing measures the whole 3D view whatever its size, so a window small enough to make the MDI area scroll the 3D view is not a framing failure; drop the "visible area" expectation.
  evidence: Story 10.4 D8 (user, 2026-10-05): F-27 is not a product defect; AD-30 keeps `getSize()` as the bound.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: Correct the UAT text that says a sketch never appears in a render (`TC-06-render-and-gui-visual-fidelity.md:108`, `:194`; `TC-13-gui-mcp-parity.md:365`) in Story 10.7: a visible sketch is now in the default render set.
  evidence: Story 10.4 D5 (user, 2026-10-05): sketches and meshes join `is_default_renderable`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: `query_screenshot` with an explicit `include` naming a datum (`PartDesign::Plane`) crashes the headless renderer with `RuntimeError: Access violation` in `subgraphFromObject`.
  evidence: Pre-existing; observed during Story 10.4 implementation under FreeCADCmd 1.1.3. The default set excludes datums (D4), but an explicit include still sends one to the port. Outside the Story 10.4 spec.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: `document_save` over MCP leaves the GUI document marked modified (title keeps `*`, `Gui.getDocument(...).Modified` is `True`); the toolbar Save clears it.
  evidence: UAT run `tests/uat/run/2026-10-05-01` O-2 (`s3-console-after-mcp-save.png`); run `2026-10-04-01` saw the same symptom and blamed `view_fit_viewport`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: The `feature_datum` map-mode probe (`usecases/shim.py:273-310` `implemented_map_modes`) recomputes a throwaway datum in every `MapMode`, and each mode its single face reference cannot satisfy writes an `AttachEngine3D::calculateAttachedPlacement` error to the FreeCAD console, which floods the GUI notification area ("Too many opened non-intrusive notifications").
  evidence: Seen by the user in the FreeCAD 1.1.4 GUI during UAT run `2026-10-05-01` (errors from objects `Probe` and `PositionBySupport`). Pre-existing since `2cf5a14` (2026-08-01); the errors are expected by the probe, only their display is the defect. Runs once per process per datum type (`lru_cache`).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: An `OK` `view_fit_viewport` can return its `framing` block as `checked:"cached"` with `stale_reason` "unverified key component(s): geometry", although the fit just measured the view in pass 3; the fit's own pass-3 verdict should be the one reported.
  evidence: UAT run `tests/uat/run/2026-10-05-01` O-7 (`s4b-2-fit-mcp.json`; the first fit reported `computed`). Values matched, so the defect is the freshness label only.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: `query_screenshot` renders every object with the stock material, not its live `ViewObject.ShapeColor`, so a transparency-only style "keeps its own colour" only for an uncoloured object.
  evidence: UAT run `tests/uat/run/2026-10-05-01` O-1: a red box (`ShapeColor=(0.9,0.1,0.1)`) rendered byte-identical to the grey one (`s2-red-*.png`); `subgraphFromObject` builds a fresh view provider. Pre-existing.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: Story 10.7 test-case corrections from UAT run `2026-10-05-01`: TC-06-04 needs a transparency-only step, TC-13-03 needs a Then for F-15 (hidden stays hidden, no `*`), no test case covers a mesh-only document, and `TC-14-viewport-framing-and-auto-fit.md:140` still names the removed `_fill_factor`.
  evidence: `tests/uat/run/2026-10-05-01/report.md` "Test-case defects for Story 10.7"; Story 10.4 D9 replaced the `fitAll(factor)` pass.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: The GUI `Modified` restore in `render_probe._LiveState` is checked only with fake GUI objects; add a 10.7b probe check (modified flag after a render that includes a hidden object).
  evidence: infc runs under FreeCADCmd where render mode is never `gui_constructed`; UAT S3 covered it once manually.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-4-render-and-framing.md`
  summary: With a perspective camera, `view_fit_viewport`'s `boxZoom` pass pans on the focal plane, so a model away from that plane may land off-centre (unverified; medium if true).
  evidence: maybe-false. Settle by switching the 3D view to perspective and fitting a Body with a pad and a datum plane; pass 3 still grades the result, so the failure mode is `SPEC_FAILED not_framed`, not a false `OK`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-5-step-export-schema.md`
  summary: Correct TC-07-05 in Story 10.7: its `grep -c "AP214"` on the AP214 export counts 0 for a correct file, because an AP214 `FILE_SCHEMA` reads `AUTOMOTIVE_DESIGN { 1 0 10303 214 … }`, never `AP214`. Assert `AUTOMOTIVE_DESIGN` for AP214 and `AP242_MANAGED_MODEL_BASED_3D_ENGINEERING` for AP242.
  evidence: Story 10.5 D5; fault fixtures `benchmarks/g0/export-fault-injection/step-*/export.step` line 6 (AP214 header).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-5-step-export-schema.md`
  summary: Correct TC-07-07 in Story 10.7: its Then "exactly three round-trip checks run" lists `export_step.volume`, `export_step.valid`, `export_step.topology_counts`; `verify_export_step` now also returns `export_step.schema`, so a correct result has four checks.
  evidence: Story 10.5 D3; `tests/uat/testcases/TC-07-verification-and-export-pairing.md` TC-07-07; `src/freecad_buddy/usecases/exports.py` `verify_export_step` appends `_schema_check`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-5-step-export-schema.md`
  summary: Bring `mcp-tools-design.md` §3.5 `verify_export_step.outputSchema-result` in line with the shipped report. It describes a `reimport` block and a `PASS`/`FAIL` verdict; the tool returns a `checks` list (`export_step.volume`, `.valid`, `.topology_counts`, `.schema`) with an `OK`/non-`OK` verdict. The drift was present before Story 10.5.
  evidence: `_bmad-output/planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/mcp-tools-design.md` §3.5; `src/freecad_buddy/usecases/exports.py` `verify_export_step` report.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-5-step-export-schema.md`
  summary: `export_step` pins `write.step.unit=MM` and never restores it, so after one bridge export FreeCAD's own File > Export writes MM even when the user's `Mod/Part/STEP` `Unit` preference is `M` or `INCH` (medium, pre-existing since Story 1.7).
  evidence: FreeCAD applies the `Unit` preference to the static only once, at Part load (`OCAF/ImportExportSettings.cpp:133-147`, called from `AppPart.cpp:577`); `WriterStep` never re-applies it. Fix: read the old value with `Part.exportUnits()["write.step.unit"]` (`AppPartPy.cpp:2426-2446`) before the pin and restore it in the same `finally` as `shim.restore_step_schema()`.

- source_spec: `_bmad-output/implementation-artifacts/spec-dw-step-unit-restore.md`
  summary: `verify_export_step` has no `export_step.unit` check, so a STEP written in the wrong unit is not caught; the length unit entity in the file header would let a check read it the same way `export_step.schema` reads `FILE_SCHEMA`.
  evidence: DW-42 records that a wrong `write.step.unit` re-imports with a matching volume, so no current check sees it; a plain `exportStep` with the static at `INCH` writes `CONVERSION_BASED_UNIT('INCH',…)`, which a header read can detect.

- source_spec: none
  summary: Story 10.6 goal B (AC3) — a second RPC client that connects while a session is active gets the AD-26 busy error, never a hang.
  evidence: Split from Story 10.6 at the step-01 scope check; independent of goal A (listener accept path only). AC3 cites TC-99-07, but UAT run 2026-10-03-04 uses TC-99-07 for the temp sweep; confirm the test-case mapping when planned.

- source_spec: none
  summary: Story 10.6 goal C (AC4, F-26) — after an unclean FreeCAD kill, the relaunched addon must not adopt an orphan or foreign server on `:8765`; it verifies `/healthz` session identity first.
  evidence: Split from Story 10.6 at the step-01 scope check; touches the bootstrap spawn guard and the proxy health endpoint only. UAT run 2026-10-03-04 F-26 (TC-01-14, TC-10-12, TC-12-15, TC-99-08).

- source_spec: none
  summary: Story 10.6 goal D (AC5, AC6; F-24, F-31, F-32) — log a dropped in-flight call and a malformed first frame once at the right level, no traceback on a clean exit, and make the discovery-file comment state the ACL protection Windows actually applies.
  evidence: Split from Story 10.6 at the step-01 scope check; log calls and one comment only (`rpc_client.py:252-254`, `rpc_listener.py:269-271`, `rpc_listener.py:197-198`).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6-headless-bounded-execution.md`
  summary: AD-27 says a timed-out mutation's AD-5 transaction is "aborted with rollback proved" when the op returns; both hosts instead let a late body commit and leave the document suspect.
  evidence: Human decision D2 (2026-10-06) kept the late commit for Story 10.6; TC-10-10 tests the late-commit behaviour. A fix needs a `run_mutation` bracket that rolls back at its commit point when its call was abandoned; lifecycle tools outside the bracket (`document_recompute`, `document_save`, `document_close`, `document_undo`) need their own answer.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-1-mass-properties-that-tell-shapes-apart.md`
  summary: A compound of faces or shells with no solids (imported surface model) records zero `inertia` and zero `principal_moments`, so `massprops_equal` cannot see a rotation or mirror of it about its centre.
  evidence: Pre-existing (moments were already zero for such compounds); Story 11.1 kept today's no-solids rule. A fix combines per-face or per-shell `MatrixOfInertia` with the parallel-axis rule, as the solids path does.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-1-mass-properties-that-tell-shapes-apart.md`
  summary: No G2 fault case plants a rotation or mirror about the centre of mass, so the gate does not measure the detection Story 11.1 added; only infc tests cover it.
  evidence: `benchmarks/_registry/validators.yaml` keeps `fingerprint` at `not_scored: "no fault case targets this validator"`; `benchmarks/g2/fault-injection/` has no rotation or mirror case.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-1-mass-properties-that-tell-shapes-apart.md`
  summary: `volume`, `area` and `com` still round to the absolute `Q = 1e-6`, so a part above about 1e9 mm³ (an assembly-scale model) crosses rounding boundaries on a no-op recompute, the same failure the per-object tensor step fixed for moments.
  evidence: Recompute jitter is about 1.1e-15 relative (Story 11.1 drawer probe); 1.1e-15 x 1e9 is above `Q`. Pre-existing rule, not changed by Story 11.1.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-1-mass-properties-that-tell-shapes-apart.md`
  summary: No test detects recompute jitter growing past the calibrated tensor step (exponent 9) after a FreeCAD or OCCT upgrade; calibration rests on a manual probe of `kiwibox-drawer.FCStd`.
  evidence: The only step test pins the formula; a regression test needs a committed large part whose recompute reproduces last-bit jitter.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-2-quiet-result-envelope.md`
  summary: The MCP text content is the whole result envelope as JSON, while `mcp-tools-design.md` §1.3 says `content` carries the one-line `text` summary and `structuredContent` the data.
  evidence: `adapters/mcp_server.py:86` dumps the envelope (compact since Story 11.2) and also sends `structuredContent=dict(envelope)`. Pre-existing divergence. Evidence (2026-10-08): Claude Code passes only `structuredContent` to the model when a result has it, so the JSON content block reaches only other clients. `query_tree_summary` now sends one plain text block and no `structuredContent`.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-2-quiet-result-envelope.md`
  summary: UAT test cases still describe the `fcb.mutation/1` and `fcb.geometry-diff/1` shapes; Story 10.7 must move them to `/2`.
  evidence: `tests/uat/testcases/TC-05-mutation-protocol-and-rollback.md:53` (`transaction_id`, `/1`), `:119` (`findings == []` no longer tells the short-circuit block apart; use `counts`), `:331` (`transaction_id`), `:372` (full record), `:479` (`fingerprint_before.objects`), `:515` (`{digest: "abc"}` now fails the serializer check, not the `objects` check), `:547` (PASS findings dropped; use `counts`); `TC-08-preview-confirm-and-undo.md:48` (`fcb.geometry-diff/1`).

- source_spec: `_bmad-output/implementation-artifacts/spec-11-2-quiet-result-envelope.md`
  summary: The DW-97 byte-level undo gap remains for an `expect_fingerprint` digest the server cache does not hold (after a FreeCAD restart, or after 64 newer records), while DW-97 reads done.
  evidence: `usecases/documents.py` `_resolve_expectation` falls back to byte comparison on a cache miss; a pad-over-sketch undo then reports `matches_pre_op: false` with the geometry restored.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-3-one-call-per-mutation.md`
  summary: `data-contracts-design.md` §6 `AuditRecord.approval` lists modes `elicitation | client_confirm | auto_approve | operator_flag` and a `diff_digest` field; the shipped `approval` record uses modes `preview_token | auto_approve | display_state` (plus the unwritten `preview_copy`), carries `tool`, `doc`, `args_digest`, `fingerprint_before`, and `source` only on `auto_approve`, and never carries `diff_digest`.
  evidence: Human decision D2 (2026-10-07) aligned only `source` with the change proposal. Design text at `data-contracts-design.md:187-190`; shipped shape at `contracts/confirm.py` `ApprovalRecord` and `usecases/confirm.py` `verify_confirm` / `gate_mutation`. `audit-record.schema.json` types `approval` as a plain object, so no schema drift check catches it.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-3-one-call-per-mutation.md`
  summary: `CLAUDE.md` §15 names `README.md` as the source of the branching model and contribution rules, but the root `README.md` (first committed in Story 11.3) holds only "Operator setup".
  evidence: Story 11.3 review, blind layer. The fix edits an agent-context file (`CLAUDE.md`) or adds README sections outside the story scope, so it is deferred.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-4-cheap-correct-rollback-proof-and-fingerprints.md`
  summary: Bridge overhead per mutation on the drawer copy stays at 17.6 s headless and 9.4 s in the GUI (warm gate), far above the ≤ 3 s target that Story 11.6 AC3 and the epic acceptance still state.
  evidence: Story 11.4 profile (`tests/uat/run/2026-10-07-02/evidence/headless-profile-new.txt`): `fingerprint` x 2 11.2 s (23 rebuilt objects integrated again), `verify_shape` `isValid` 5.3 s (AD-5), `features._feature_state` 5.5 s (repeats `isValid` and builds a shape summary), `saveCopy` 2.5 s. Human decision 2026-10-07 replaced the Story 11.4 target with the measured result (≤ 18 s headless, ≤ 10 s GUI). Story 11.6 AC3 needs the same decision before it runs.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-4-cheap-correct-rollback-proof-and-fingerprints.md`
  summary: The per-object fingerprint cache keeps the bytes of a shape's first fingerprint when OCCT adds data to the same TShape in place (pcurves a pad adds to its profile sketch, triangulation a GUI render adds), so an in-process digest can stay equal while a fresh serialization would differ.
  evidence: `usecases/fingerprint.py` `_entry` reuses a cached entry on `isEqual`. `tests/infc/test_g2_driver.py` now asserts the post-undo digest equals the pre-op digest; `tests/infc/test_document_undo.py` clears `_ENTRY_CACHE` to keep the byte-difference path covered. Both rollback proofs compute fresh, so they are not affected.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-4-cheap-correct-rollback-proof-and-fingerprints.md`
  summary: Cached fingerprint entries are shared dict objects across `FingerprintRecord`s, so a caller that changes a returned record would corrupt the cache.
  evidence: `usecases/fingerprint.py` `fingerprint` appends the cached entry itself. No caller changes a record today.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-4-cheap-correct-rollback-proof-and-fingerprints.md`
  summary: The abort-path proof now accepts equal mass properties when the digest differs, so a partial abort that leaves a change mass properties cannot see (point reflection, 180° turn about a principal axis, rotation of a no-solid compound such as a multi-wire sketch) is proven `rolled_back_verified`; no G2 case plants one on the abort path.
  evidence: `usecases/transaction.py` `_prove_rollback`; limit listed in `contracts/fingerprint.py` `massprops_equal`. AD-5 adopts the fallback; the existing entry about rotation and mirror cases covers only the fingerprint validator, not `run_mutation`.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-4-cheap-correct-rollback-proof-and-fingerprints.md`
  summary: A closed document keeps its held shapes in the fingerprint entry cache until four newer documents evict it, so a closed 184-object drawer copy keeps its B-rep in memory.
  evidence: `usecases/fingerprint.py` `_ENTRY_CACHE` is keyed by `doc.Name` and no close path (`document_close`, preview copy discard, `_restore_from_snapshot`) drops the entry. Bounded at four documents.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-6-measured-build-session.md`
  summary: In the FreeCAD GUI, the abort-path rollback proof falls back to the snapshot restore (`rolled_back_via_snapshot`, document closed and reopened, about 32 s) on `kiwibox-drawer-rebuild.FCStd`, while headless on the same file it proves `rolled_back_verified` on the same document.
  evidence: `tests/uat/run/2026-10-07-03/` — 2 of 2 GUI runs of `time_mutation_overhead.py` (`gui-timing-rebuild*.json`) against 1 of 1 headless run (`headless-timing-rebuild.json`). A headless diagnostic (abort + recompute + fresh fingerprint) found 0 objects with changed mass properties. The audit record does not name the objects that did not match, so the root cause is unknown. Story 11.4 GUI on the original drawer passed.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-6-measured-build-session.md`
  summary: `query_tree_summary` (depth 1, Body filter) on a 178-object document returned 11,612 chars, over the Epic 11 10K-per-result target; it was the only result over 3.3K chars in the measured session.
  evidence: `tests/uat/run/2026-10-07-03/report.md` (AC2 FAIL row); the `tree` field holds 12,024 of the JSON chars.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-6-measured-build-session.md`
  summary: No MCP tool makes a `Part::Common`, so an agent splits a model into print pieces with base-feature copies and region pockets; when more than one piece body takes the same master, it takes another piece as base and FreeCAD logs out-of-scope `BaseFeature` links on every recompute.
  evidence: Build session `a3153685` summary and the headless log in `tests/uat/run/2026-10-07-03/report.md` ("Other findings"). Relates to the derived-piece rule in `skills/design-decomposition/SKILL.md`.
  resolution: resolved by Story 13-17 (`feature_part_boolean` `common`) and Story 13-19: `skills/design-decomposition/SKILL.md` makes derived pieces with `feature_part_primitive` and `feature_part_boolean`; `gap-list.md` lists both tools as covered and drops the Part primitives and booleans row.

- source_spec: `_bmad-output/implementation-artifacts/spec-11-6-measured-build-session.md`
  summary: `session_metrics.py` reads a spilled result's status from its spill file; when Claude Code later deletes that file, the result silently stops counting as a feature, so the calls-per-feature median of a re-measured transcript can drift with no warning.
  evidence: `_status` returns `None` for an absent spill file. Every spill file of the four measured transcripts exists today, so the committed numbers are unaffected; a count of missing spill files in the output line would expose drift.

- source_spec: `_bmad-output/implementation-artifacts/spec-b1-sketch-centre-mesh-independent.md`
  summary: `fingerprint` raises on a non-null empty `Compound` (no vertices); `_center_of_mass` now raises `RuntimeError: Bnd_Box is void` from `optimalBoundingBox` before `_quantize` raises `OverflowError` on the void `BoundBox` field, so a fix of B2 cause 1 in `_quantize` alone still leaves the fingerprint failing on that shape.
  evidence: `Part.Compound([]).optimalBoundingBox(False, False)` raises `RuntimeError: Bnd_Box is void` on FreeCAD 1.1.4; `BoundBox` returns ±1.797e308. B2 in `tests/uat/run/2026-10-08-02/bugs.md` produces that shape (empty Pocket result).

- source_spec: `_bmad-output/implementation-artifacts/spec-b1-sketch-centre-mesh-independent.md`
  summary: Other readers of `Shape.BoundBox` depend on the GUI display mesh too: the fingerprint `bbox` field (in the digest) and the TNP witness `element.BoundBox` (`usecases/tnp_guard.py:171`); a GUI mesh rebuild can move a witness on an unchanged edge.
  evidence: maybe-false for the TNP witness (medium if true): not measured. Settle by recording a witness, rebuilding the downstream mesh in the GUI (or `tessellate` headless on a sub-edge shared with a solid), and comparing. The `bbox` dependence is measured: `BoundBox` changed on 8 of 14 drawer sketches after meshing.

- source_spec: `_bmad-output/implementation-artifacts/spec-b1-sketch-centre-mesh-independent.md`
  summary: The mutation audit record does not name the objects that failed the rollback proof, which kept B1's cause unknown across two UAT runs; `massprops_changed` already returns those names.
  evidence: `deferred-work.md` B1 entry ("The audit record does not name the objects that did not match"); the cause was found only with an ad hoc in-GUI probe.

- source_spec: `_bmad-output/implementation-artifacts/spec-b1-sketch-centre-mesh-independent.md`
  summary: The `run_mutation` validator hash covers `usecases/transaction.py` and `contracts/fingerprint.py` but not `usecases/fingerprint.py`, which decides the rollback proof, and no G2 fault case covers "unchanged sketch, rebuilt mesh, proof must hold".
  evidence: `benchmarks/g2/fault-injection/score_g2_validators.py:45-47`; `run_mutation` `validator_sha` did not change with this fix.

- source_spec: `_bmad-output/implementation-artifacts/spec-mcp-display-precision.md`
  summary: Assertion messages print display-rounded operands next to a once-rounded deviation, so a FAIL can read `|6.0 - 6.0| = 0.004 <= 0.001` and a straddle PASS can read `|6.02 - 6.01| = 1e-07`.
  evidence: medium; `usecases/assertions.py` check messages; the frozen rule rounds operands for display but not for the verdict. Needs a human choice of message format (e.g. print operands with extra digits when the deviation is below the display step).

- source_spec: `_bmad-output/implementation-artifacts/spec-mcp-display-precision.md`
  summary: G3 frames-check compares anchor frames read through MCP, which now rounds them to display decimals, so its stated 1e-6 mm resolution is really 0.005 mm.
  evidence: medium; `benchmarks/g3/fault-injection/score_g3_replay.py:266-273` reads `structuredContent`, `FRAME_DECIMALS = 6` at `:80`. Options: scorer pins the `Decimals` preference to 6 for its run, or turns the `RoundToDisplay` preference off.

- source_spec: `_bmad-output/implementation-artifacts/spec-mcp-display-precision.md`
  summary: Echoed inputs other than `tolerance`/`tol` are rounded: tessellation deflection `tess.linear` 0.0125 reads 0.01, top-level `volume_band` reads rounded while `checks[].tolerance.abs` stays raw, declared `expect` 6.015 reads 6.02.
  evidence: low; `usecases/exports.py:234`, `adapters/export_verdict.py:90`, `contracts/numbers.py` `_RAW_KEYS`. Widening the raw-key list changes a human-frozen rule.

- source_spec: `_bmad-output/implementation-artifacts/spec-mcp-display-precision.md`
  summary: `query_object` still stringifies `Rotation`, `Matrix` and `BoundBox` property values with full-length floats.
  evidence: low; `usecases/queries.py` `_json_safe` `str(value)` fallback after the new Quantity/Vector branches.

- source_spec: `_bmad-output/implementation-artifacts/spec-mcp-display-precision.md`
  summary: Verdicts near a band edge depend on the machine's `Decimals` preference, and validator runs in `benchmarks/_registry/validators.yaml` do not record the value used.
  evidence: low; `shim.display_decimals()` reads the live preference inside scorers.

- source_spec: `_bmad-output/implementation-artifacts/spec-release-0-0-1.md`
  summary: Remove `"release-as": "0.0.1"` from `release-please-config.json` once `v0.0.1` is tagged.
  evidence: The pin is required for the first release only; while it stays, every later release-please PR proposes 0.0.1 again (review findings BH5/EC15).

- source_spec: `_bmad-output/implementation-artifacts/spec-ci-honest-green.md`
  summary: G3.2 and G3.3 cite `verify_recompute`, but no fault scorer scores it, so it has no `validators.yaml` entry and no `_VALIDATOR_SOURCES` entry; G3 leg-b reports it `not in registry` until a fault suite and scorer exist.
  evidence: medium; `benchmarks/g3/gate.yaml:129,133`. `tests/external/test_g0_ci_check.py` names it as the one exception (`_UNSCORED_CITED`) to the rule that every cited validator has a `_VALIDATOR_SOURCES` entry, because it has no scorer whose source list the map can match. When a scorer registers it, that test fails: remove it from `_UNSCORED_CITED` and add its `_VALIDATOR_SOURCES` entry.

- source_spec: `_bmad-output/implementation-artifacts/spec-ci-honest-green.md`
  summary: Decide whether `runner.py ci-check G0` should also require G0.2 (tool count and schema), which CI already produces and passes.
  evidence: CI log shows `G0.2: PASS (verdict=OK)` from CI evidence alone; decision D2 named only G0.4 (review finding EC2).

- source_spec: `_bmad-output/implementation-artifacts/spec-ci-honest-green.md`
  summary: Make the G0.4 CI evidence measure the real headless test count and result instead of the fixed `emit_ci_evidence.py --green true --tests 30`.
  evidence: The headless job always emits green with 30 tests, so the G0.4 half of `ci-check` can fail only on missing evidence (review finding VG2; pre-existing).

- source_spec: `_bmad-output/implementation-artifacts/spec-12-1-script-exec-official-tool.md`
  summary: The `script_exec` audit record shape in `security-and-service-design.md` §1 (`exec_call`/`exec_result`, `code_sha256`, `caller`) differs from the code (`event:"exec"`, `params_digest`, `code`, no caller identity).
  evidence: Pre-existing design drift since `72eb277`; with `script_exec` on for any MCP client, the missing caller identity matters more. Decide: correct the design, or add the fields (review finding 16).
  resolution: resolved by spec-13-2-script-exec-role-docs: `security-and-service-design.md` §1 now shows the code's field names (`event:"exec"`, `params_digest`, `code`, `doc` handle, `actor` operator); the digests on the `after` line follow the Story 13-13 bracket. Caller identity stays open in the entry whose summary starts `Audit records carry`.

- source_spec: `_bmad-output/implementation-artifacts/spec-12-1-script-exec-official-tool.md`
  summary: `CLAUDE.md`/`AGENTS.md` section 16 says headless automation is unaffected, but the headless `tools/list` now includes `script_exec`, and no CI job, `run_mcp_*` sweep or bmad-loop run sets `FREECAD_BUDDY_UNATTENDED=1`.
  evidence: Default flipped to on (Story 12.1); decide whether automation without a human sets the marker, then fix the agent-context text (review finding 17).

- source_spec: `_bmad-output/implementation-artifacts/spec-12-1-script-exec-official-tool.md`
  summary: Audit records carry `"actor": "operator"` for every call, including agent `script_exec` calls.
  evidence: `AuditSink.__init__(path, actor="operator")` is a pre-existing default; a log reader can take an agent script for an operator action (review finding 20).

- source_spec: `_bmad-output/implementation-artifacts/spec-12-1-script-exec-official-tool.md`
  summary: The GUI proxy answers a direct `script_exec` call while it is off with `unknown method` and writes no audit pair; only `build_server` has the denied path.
  evidence: Pre-existing: `build_proxy_server` (`hosts/gui_external/entry.py`) never had a denied branch for `debug_exec` either (review finding 23).

- source_spec: `_bmad-output/implementation-artifacts/spec-12-1-script-exec-official-tool.md`
  summary: A hand-started or orphan MCP proxy lists `script_exec` from its own environment while the GUI listener has it off (`ScriptExec` cleared), so calls fail with `unknown method`.
  evidence: `gui_external/entry.py:185` reads `Capabilities.from_env` of the proxy process only; the new default-on makes the mismatch reachable. Possible fix: AND with the listener handshake `exec_enabled`. Related to Story 10.6 AC4 orphan proxies (review finding 24).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6a-two-process-headless-host.md`
  summary: A local process that connects to the RPC listener and sends nothing holds its only connection, because `_handshake` has no read timeout and `_accept_loop` serves one connection at a time; the headless front's first call then fails with `WORKER_CRASHED`.
  evidence: `adapters/rpc_listener.py` `_handshake` reads the hello line with no `settimeout`. Same in GUI mode, where the discovery file publishes the port; the headless worker port is not published but is reachable by a scan. Possible fix: a short handshake timeout on accepted connections (review finding 11).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6a-two-process-headless-host.md`
  summary: No test drives the headless CLI, kills the real worker, and checks that the next call returns the "restart the headless host" message.
  evidence: `test_should_return_the_restart_message_without_rpc_when_the_worker_has_exited` uses a fake `_ExitedProcess`; passing a bare `RpcClient` in `hosts/headless/entry.py` `run()` would fail no test. Story 10.6 tests drive the same front-to-worker path (review finding 12).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6-headless-bounded-execution.md`
  summary: The `script_exec` `ThreadExecutor` bound in `build_inline_handlers` has no production host since the headless worker passes no marshal; its docstring still names the headless inline host, and `test_mcp_surface.py` tests that path as "the real catalog".
  evidence: `hosts/headless/worker.py` `run()` passes `None`, as `gui_addon/bootstrap.py:144` does. Kept because sprint-change-proposal-2026-10-13 §2 keeps `test_mcp_surface.py` and `test_confirm_contract.py` unchanged; remove the path and point those tests at `marshal=None` in a later story (review finding 6).

- source_spec: none
  summary: Story 10.6 goal B (AC3) — a second RPC client that connects while a session is active gets the AD-26 busy error, never a hang.
  evidence: Split again at the step-01 scope check of the goal D plan (2026-10-13); independent of goal D. Also covers the 10.6a review finding that a silent local connection can hold the listener's only slot.

- source_spec: none
  summary: Story 10.6 goal C (AC4, F-26) — after an unclean FreeCAD kill, the relaunched addon must not adopt an orphan or foreign server on `:8765`; it verifies `/healthz` session identity first.
  evidence: Split again at the step-01 scope check of the goal D plan (2026-10-13); touches the GUI bootstrap and proxy health endpoint and needs a cua-driver GUI check.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6d-rpc-logging-and-discovery-acl.md`
  summary: `RpcClient` writes no log line for a read timeout, a refused connect, a rejected handshake or a malformed reply, so `mcp-proxy.log` has no record of those failed calls.
  evidence: Only the dropped in-flight call logs (F-24, AC5); `rpc_client.py` `_timeout_envelope("listener read timed out")`, `connect refused`, `handshake rejected` and `malformed listener response` return envelopes silently.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6d-rpc-logging-and-discovery-acl.md`
  summary: On POSIX the discovery file holding the session token is created with the umask mode and only then set to 0600, and a `chmod` failure is ignored without a log line.
  evidence: `rpc_listener.py` `_write_discovery` calls `path.write_text(...)` then `os.chmod(path, 0o600)` inside `except OSError: pass`. Creating it with `os.open(..., 0o600)` removes the window.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6d-rpc-logging-and-discovery-acl.md`
  summary: The UAT test cases still look for the old `frame read failed` ERROR lines and have no step for the new INFO/WARNING levels, the absence of tracebacks, or the method name in the `mcp-proxy.log` drop line.
  evidence: `tests/uat/testcases/TC-10-concurrency-timeout-and-quarantine.md:450,484,529` grep the old messages only.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6b-rpc-busy-refusal.md`
  summary: The RPC listener runs every handshake on one accept thread with a 5 s hello deadline, so a local process that keeps opening silent connections makes each new client wait up to 5 s, and a valid client queued behind it can hit its own 5 s hello timeout.
  evidence: `rpc_listener.py` `_accept_loop` calls `_handshake` inline; `_HELLO_TIMEOUT_S = 5.0` on both ends. A short-lived thread per handshake would close it. The active session is not affected (review finding 11).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6b-rpc-busy-refusal.md`
  summary: TC-10 cites `rpc_listener.py` line numbers that moved, and no UAT step covers the 5 s hello deadline, the headless probe lift after a busy answer, or the unbuilt AD-26 multi-client mode.
  evidence: For example TC-10 cites `adapters/rpc_listener.py:36` for `_MAX_FRAME_BYTES`, now at `:43`. Fits Story 10.7 (UAT suite and harness maintenance) (review finding 17).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6c-proxy-identity-and-orphan-exit.md`
  summary: The MCP proxy pins the newest live discovery record at start, so a second FreeCAD that writes its record before the proxy pins can take the proxy away from the FreeCAD that spawned it.
  evidence: `gui_external/entry.py` `run` calls `client.pin()`, which uses `discover()` (newest by mtime). Passing the addon pid to the child (a CLI option) would remove the race (review finding 13).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6c-proxy-identity-and-orphan-exit.md`
  summary: An orphan MCP proxy never exits when Windows reuses its FreeCAD pid or `pid_alive` answers True on access denied, and the relaunched addon then refuses to spawn and names an unrelated pid.
  evidence: `usecases/process.py:25,33` return True on `ERROR_ACCESS_DENIED` and on exceptions; the watchdog and the addon both rely on `pid_alive` alone. A second signal (process creation time in the discovery record) would close it (review finding 14).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6c-proxy-identity-and-orphan-exit.md`
  summary: AD-2 says the addon probes `/healthz` "for the session id", but the addon classifies the holder by service and pid and nothing reads `session_id`.
  evidence: `ARCHITECTURE-SPINE.md:53`. Owner edit (review finding 18).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-6c-proxy-identity-and-orphan-exit.md`
  summary: No UAT scenario covers a second live FreeCAD whose proxy holds `:8765`, the forced orphan wait, or the provisioning path with a held port; `/healthz` adds an unauthenticated route that reveals the FreeCAD pid, under the open AD-3 HTTP auth gap.
  evidence: TC-01-14, TC-10-12, TC-12-15 relaunch only after the orphan is gone; TC-99-02 records the AD-3 gap (review findings 20, 21, 22).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-7-uat-suite-and-harness-maintenance.md`
  summary: `uat_watchdog.py` `check_temp` scans the OS temp folder for `FCB_TMP_snap_*`, but snapshots now live under `<workdir>/tmp/FCB_TMP_session_*/`, so the `--since` leak check can never fire, and `tests/uat/README.md` rule 9 still promises that stop.
  evidence: `scripts/automation/uat_watchdog.py:149-150` vs `usecases/transaction.py:107` and `usecases/documents.py:61-73`. Story 10.7 decision D1 fixed only the timestamp crash (review finding 2).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-7-uat-suite-and-harness-maintenance.md`
  summary: The Story 10.7 live route checks ran on a FreeCAD above the agent shell's integrity level, so the `Stop-Process` unclean-kill route (TC-12-15, harness §7) and the `launch_app` `additional_arguments` open route are unconfirmed on 1.1.4.
  evidence: `get_Handle()` on pid 33392 returned "Access is denied" (spec Implementation Notes). Settle in the 10.7b or 10.8 preflight with the `cua-driver` daemon started from the agent shell (review findings 7, 8).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-7-uat-suite-and-harness-maintenance.md`
  summary: TC-12-09 opens the modal Preferences dialog through a `script_exec` `QTimer` and dismisses it with a second `script_exec`; if marshalled calls stall behind the modal loop, the dialog stays up for the rest of the suite (medium, unverified).
  evidence: Route never run. Settle by running TC-12-09 once and checking that a `script_exec` call is served while the modal loop is up (review finding 10).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-7-uat-suite-and-harness-maintenance.md`
  summary: Committed UAT test cases and the GUI harness standard depend on gitignored `_automation/uat/` scripts (`launch_env.sh`, `close_all.py`, `fcb.py`, `launch.json`) with machine-specific paths, so another operator or the 10.7b runner cannot reproduce them from the repository.
  evidence: `.gitignore:32`; harness Tools table; TC-11-17 launch step. Natural owner is Story 10.7b, which builds the scripted runner (review finding 11).

- source_spec: none
  summary: Story 10.7b part R — executable scenario file format, scripted UAT runner (no LLM call) with launch-configuration grouping under a dedicated `-u` UAT profile and non-elevated FreeCAD, scripted pixel check against window captures, and escalation-ladder reporting (epics.md Story 10.7b AC4-AC7).
  evidence: Split from Story 10.7b at bmad-build scope check (2026-10-13): independently shippable, and it builds on part P (probe and offline reader), which ships first.

- source_spec: none
  summary: Story 10.7b part S — update `tests/uat/test-plan.md` §9 to the sampling rule (agent reads the capture for every FAIL, every probe/MCP disagreement, the first scenario of each test case and a random 20 % sample; the rest are graded by the scripted pixel check) (epics.md Story 10.7b AC8).
  evidence: Split from Story 10.7b at bmad-build scope check (2026-10-13): a doc change that is meaningful only once the part R pixel check exists.

- source_spec: none
  summary: Story 10.7b part V — replay every deterministic Then of UAT run 2026-10-03-04 through the scripted runner and explain every verdict difference (epics.md Story 10.7b AC9).
  evidence: Split from Story 10.7b at bmad-build scope check (2026-10-13): needs parts P and R plus encoded scenarios; it is the acceptance proof for the runner.
  resolution: resolved by spec-10-7b-v-replay-run-2026-10-03-04, replay run `tests/uat/run/2026-10-23-01` (`replay.md`: 255 rows, 0 unexplained).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-7b-r-scripted-uat-runner.md`
  summary: The first `query_capabilities` in a GUI session leaves FreeCAD with no active document or 3D view for the probe, and `View > Visibility` is then refused; the capability probes open `FCB_TMP_varset_probe`, `FCB_TMP_partdesign_probe` and `FCB_TMP_type_probe` without `hidden=True` (conflicts with AD-31, no GUI change the user did not ask for).
  evidence: `src/freecad_buddy/usecases/shim.py:85,200,227` (the map-mode and enum probes at `:311`, `:344` pass `hidden=True`). Scripted UAT pilot: TC-11-17 FAIL `pixel view: expected "a 3D view", observed null`, while its capture shows the box (part R review finding 15). Settle with a regression test that the active document and view are unchanged after the banner.
  resolution: resolved by spec-10-8-a-probe-documents-keep-active-view: every probe document opens with `hidden=True, temp=True` through `shim._scratch_document`; in-FreeCAD regression test; live TC-11-17 PASS with the probe view present.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-7b-r-scripted-uat-runner.md`
  summary: `cua-driver invoke_menu` intermittently refuses the allow-listed `View > Visibility > Show All Objects` step (`menu_path_unavailable`, "menu path segment 1 …") during an unattended scripted UAT run, so one pilot scenario per run lands in the escalation queue for a harness reason.
  evidence: Part R live runs 6 and verify-r2: TC-02-02 then TC-14-02 ESCALATE on that step; both PASS in earlier runs with unchanged files. Options for part V: a bounded retry of menu delivery only (a transport step, not a check), or a non-menu route to show the golden objects.
  resolution: resolved by spec-10-7b-v-replay-run-2026-10-03-04 (D3): the runner delivers a refused Show All again, up to 3 attempts, confirmed through the probe; `results.json` records `attempts`. Replay run `tests/uat/run/2026-10-23-01` and its scratch run before it: one refusal (TC-02-04, `attempts: 2`), no Show All ESCALATE.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-7b-s-uat-review-sampling-rule.md`
  summary: Measure the scripted pixel check's false-alarm rate on real FreeCAD 1.1.4 captures (navigation cube, corner axis, Tasks overlay), not only on the synthetic controls in `tests/uat/runner/pixel_faults.py`.
  evidence: `pixel_faults.py` has 4 planted faults and 2 synthetic controls (D4); no real capture is committed (part R D2). Natural owner is part V, which produces real captures from the 2026-10-03-04 replay (part S review finding 21).
  resolution: resolved by spec-10-7b-v-replay-run-2026-10-03-04 (D4), replay run `tests/uat/run/2026-10-23-01`: agent read of all 45 real captures; of 32 pixel-checked scenarios the agent judged the visual Then met on 27, judged 2 in part (TC-03-07, TC-03-20) and could not judge 2 from the capture (TC-03-13, TC-12-07); 1 pixel false alarm (TC-11-17, the probe reported no active 3D view; the window shows the box framed); 0 misses.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-7b-v-replay-run-2026-10-03-04.md`
  summary: Story 10.8 must encode the 30 runner-expressible scenarios the part V replay left `not encoded`, and settle the 15 replay scenarios whose `agent_check` asks for a live action the replay did not take (GUI Fit All, Sketcher edit mode, a capture before the save or between steps, the MCP render kept).
  evidence: `tests/uat/run/2026-10-23-01/replay.md` rows `not encoded`: TC-03-01, TC-03-02, TC-03-03, TC-03-04, TC-03-08, TC-03-10, TC-03-11, TC-03-12, TC-03-14, TC-03-16, TC-03-18, TC-03-21, TC-04-01, TC-04-08, TC-04-11, TC-04-12, TC-04-14, TC-04-18, TC-04-20, TC-08-04, TC-08-07, TC-08-09, TC-08-10, TC-08-11, TC-08-15, TC-08-16, TC-09-06, TC-14-04, TC-14-06, TC-14-08. Agent read in `report.md`: NOT JUDGED TC-02-01, TC-02-12, TC-02-13, TC-02-15, TC-02-16, TC-02-17, TC-03-05, TC-03-06, TC-03-13, TC-07-03, TC-12-07, TC-13-04, TC-13-06; PARTIAL TC-03-07, TC-03-20.

- source_spec: none
  summary: Story 10.8 goal 2 — encode the 30 runner-expressible scenarios that the part V replay left `not encoded` (list in the Story 10.8 hand-off entry above).
  evidence: Split from Story 10.8 at bmad-build scope check (2026-10-23): test-asset work that ships on its own; must land before the gate run so those scenarios run scripted, not agent-driven.
  resolution: resolved by spec-10-8-b-encode-remaining-runner-scenarios: 27 scenario files; TC-03-01 (rotation "distinct from"), TC-03-04 ("carries a passed check", a set check) and TC-14-04 (ratio `>= 0.85`, an inequality) not encoded (`comparison op`); the 35 partial files hand their `left_out` Thens to the agent through `agent_check` (D1). Live validation on FreeCAD 1.1.4 (scratch runs, not committed) of the files kept: 2 PASS, 1 FAIL (TC-08-07: stale test-case premise, an empty Body moves the fingerprint by design since Story 10.3, `usecases/fingerprint.py:402-405`), 24 ESCALATE (`agent_check` only), no run error.

- source_spec: none
  summary: Story 10.8 goal 3 — full gate run TC-01..TC-14, TC-99 and the G3 live replay on FreeCAD 1.1.4 through the 10.7b runner with agent review per test-plan §9, settling the 15 open part V agent checks; report committed under `tests/uat/run/` (epics.md Story 10.8 AC1).
  evidence: Split from Story 10.8 at bmad-build scope check (2026-10-23): depends on goal 1 (query_capabilities no-active-view fix, Critical TC-11-17) and goal 2; several hours of agent-driven GUI work, best in a fresh session with the desktop free.
  status: run 2026-10-23-02 done 2026-10-23..24 (`tests/uat/run/2026-10-23-02/report.md`, `bugs.md`): Gate 1 red (Critical 126/174 = 72.4 %, High 54/67 = 80.6 %; 33 FAIL, 33 BLOCKED), Gate 2 not run, G3 headless unchanged, G3 GUI not run. Fixes on branch `fix/uat-gate-1-failures`; re-run into a new run folder pending (spec D2).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-b-encode-remaining-runner-scenarios.md`
  summary: Correct the TC-08-07 test case: its premise that an empty body leaves the document digest unchanged is stale since Story 10.3. The Critical scenario FAILs on every run until the test case is corrected, so the correction must land before the Story 10.8 goal 3 gate run.
  evidence: `usecases/fingerprint.py` records an object with a null `Shape` (an empty Body) as the hash of empty bytes plus zeroed mass properties (commit `a1ef9ab`, Story 10.3); goal 2 live run: `feature_body_create { name: "Probe" }` moved the digest `b083c60b…` to `5d575dcd…`, scenario `tc-08-07.json` FAIL.
  resolution: resolved by spec-10-8-c-tc-08-07-stale-fingerprint-premise: premise and its Then removed from the test case and the scenario file; live TC-08-07 has no FAIL (ESCALATE on its visual agent_check only).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-b-encode-remaining-runner-scenarios.md`
  summary: The scenario schema has no not-equal check and no set-membership or inequality check, so TC-03-01, TC-03-04 and TC-14-04 stay agent-run.
  evidence: `tests/uat/runner/scenario.py` expect ops are `equals`, `approx`, `regex`, `absent`; TC-03-01 "rotation distinct from PlateProfileXY", TC-03-04 "carries a passed check with id=sketch.fully_constrained", TC-14-04 "ratio >= 0.85" (spec Implementation Notes).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-b-encode-remaining-runner-scenarios.md`
  summary: For the Story 10.8 goal 3 gate run, an `agent_check` that names a before-capture or between-step Given needs the agent to re-run that scenario's steps by MCP up to the named step and capture there, since the runner hands over only after the last step.
  evidence: The runner captures once, after the last step (`tests/uat/runner/README.md`, Per scenario); 36 committed scenario files name such a capture in `agent_check` (part V and D1 files, and goal 2 files such as TC-03-08, TC-04-14, TC-08-09, TC-09-06, TC-14-08).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: Display freeze during UAT run 2026-10-23-02: after some minutes with no physical input, GPU-drawn windows (FreeCAD, WezTerm) stop repainting on screen and in captures until a physical mouse move; it stopped P11 (TC-13), P12 (TC-14, TC-99) and the G3 GUI replay. Cause not proven; the two full-screen `Cua.AgentCursorOverlay` windows of `cua-driver` are the main suspect. A Gate 1 re-run needs a display that keeps painting.
  evidence: Seen 2026-10-24 about 08:15-09:18 and 10:04-12:20; `cua-driver` `move_cursor` does not end it; an idle test without `cua-driver` activity did not freeze (lead log `lead-log-2026-10-24-uat-fixes.md` §2; `tests/uat/run/2026-10-23-02/evidence/lead-desktop-0910.png`, `p10-recovery-watch.txt`; `bugs.md` N-01).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: Discovery files `rpc-<pid>.json` of dead FreeCADs are never removed: 61 in `%APPDATA%\FreeCAD\v1-1\freecad-buddy` at the end of run 2026-10-23-02, the oldest from 2026-08-01, each holding a dead token. AD-25 binds every file writer ("unbounded artifact growth"). Proposed fix, not made: the bridge-start sweep also deletes `rpc-<pid>.json` whose pid is dead.
  evidence: Lead log §5 W5; run P9 finding B8; TC-10-03 picked a stale file through `glob(...)[0]` (`bugs.md` N-02, B-18).
  resolution: resolved by Story 13-20: `RpcListener._sweep_orphan_discovery` (`adapters/rpc_listener.py`) runs at bridge start and deletes `rpc-<pid>.json` whose JSON pid is an integer and `pid_alive` is False; it keeps live, own, unreadable and non-integer-pid files.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: The H1 stdio front can deadlock on a pip-installed numpy: with numpy 2.4.6, `verify_export_stl` hangs in `import trimesh` because a thread is blocked on `sys.stdin.buffer.readline()` when `import numpy` runs. FreeCAD's conda numpy 1.26.4 does not hang. Possible fix: import the oracle modules at front start, before the stdio reader starts. Owner decision needed.
  evidence: `adapters/export_oracle.py:187`, reached from `rpc_proxy.py:49`; minimal repro `scratchpad/fix/w3/repro_numpy_stdin.py` (lead log §5 W3; `bugs.md` N-03).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: A `feature_pattern` with 200 occurrences recomputes without any limit (more than 10 min and 5 GB in a fix-work probe); 20 occurrences commit. Possible robustness defect against intent Phase 4 ("survives a long unattended run without crash, hang"); not tested through the bridge.
  evidence: Lead log §5 W4 (TC-05-06 reproducer search; `bugs.md` N-04).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: FreeCADCmd started without `-u` (for example `freecadcmd tests/run_tests.py` for the in-FreeCAD suite) saves its parameters on exit and rewrites the developer `user.cfg` and `system.cfg`. The documented test command and the harness should pass `-u <temp>\user.cfg -s <temp>\system.cfg` so a test never changes the developer profile.
  evidence: 2026-10-24 12:52:29 a fix-work `freecadcmd.exe` call rewrote `user.cfg` 67547 → 67483 B (`4c415695…`), and `system.cfg` at 12:52:29 and 12:56:02; no copy of the previous file existed (lead log §4; run `report.md` Teardown; `bugs.md` N-05).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: The `fcb` micromamba env of `tests/uat/APPENDIX-B-environment-setup.md` step 3 (and micromamba itself) does not exist on this machine, so the H1 preconditions cannot pass as written; run 2026-10-23-02 used a scratchpad stand-in venv. Create the env per APPENDIX-B before the re-run.
  evidence: `tests/uat/run/2026-10-23-02/evidence/h1-setup.txt`; `run_mcp_e2e.py:44` exit 2 "fcb env python not found" (lead log §5 W5 "Open"; `bugs.md` N-06).
  resolution: resolved by spec-10-9-uat-runner-in-container (G3): both sweeps run the H1 host inside the `fcb-desktop` container through `fcb-py`; `run_mcp_e2e.py` 29/29 and `run_mcp_edge_cases.py` 14/14 passed there with no conda env; `FCB_ENV` is gone from `scripts/automation/`, `APPENDIX-B-environment-setup.md` step 3 and `test-plan.md`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: TC-08-12 and TC-09-15 need a re-run only, no fix: TC-08-12 failed on an agent execution fault (another scenario ran in the same GUI during the 900 s TTL wait), TC-09-15 on a physical mouse over the 3D view (preselection highlight in the capture).
  evidence: `tests/uat/run/2026-10-23-02/evidence/tc-08-12-checks.txt`, `tc-09-15-checks.txt`, `tc-09-15-after.png` (`bugs.md` B-14, B-16).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: Phases P11 (TC-13, 16 agent-driven), P12 (TC-14, 11 agent-driven; TC-99, 5) and the G3 GUI replay (`tests/uat/run/2026-10-03-04/evidence/g3_gui_replay.py`) did not run; with the BLOCKED TC-12 scenarios (TC-12-01, -03, -12, -13, -15) they must run in the re-run folder. Gate 2 has no result until then.
  evidence: `tests/uat/run/2026-10-23-02/report.md` Execution notes, Gate 2, G3 replay (32 Gate 1 scenarios and 5 TC-99 BLOCKED by the display freeze).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: TC-11-18 is BLOCKED: its Then needs an H1 render, and the H1 stand-in venv has no `pivy` (`include-system-site-packages=false`), so the H1 render reports "offscreen probe render failed: No module named 'pivy'". Re-run on an H1 env that has `pivy`.
  evidence: `tests/uat/testcases/TC-11-security-posture-and-artifact-hygiene.md:883`; `tests/uat/run/2026-10-23-02/evidence/tc-11-18-checks.txt` (`bugs.md` N-07).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: `document_save` reports `saved true` but the window title keeps the modified mark `*`; FreeCAD's own GUI Save clears it. Likely the App-level save does not clear the `Gui::Document` modified flag (not verified).
  evidence: TC-01-10 run note: `document_save {doc, path}` then `document_save {doc}`, title stays `* tc-01-10-box - FreeCAD 1.1.4`; `usecases/documents.py:341` saveAs, `:533` save (`bugs.md` N-08).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: The profile sketch consumed by `feature_pad`, `feature_pocket` or `feature_revolve` stays visible; FreeCAD's own Pad command hides it. No Then covers it.
  evidence: `usecases/features.py:516-532`; `tests/uat/run/2026-10-23-02/evidence/tc-04-10-top.png`, TC-04-06/15/17, TC-05-15 captures (`bugs.md` N-09).
resolution: `feature_pad`, `feature_pocket`, `feature_revolve` and `feature_hole` call `_hide(document, [profile])` inside the mutation, as loft and sweep do (`usecases/features.py`). Tests: `PadTest`, `PocketTest`, `RevolveTest`, `HoleTest` in `tests/infc/test_feature_tools.py` (story 14.3b round 5, R5-1).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: `feature_datum` returns a wrong feature state: `feature_state.body ""`, `is_tip false`, and `shape_summary` volume 4e+101, area 8e+100 for an infinite datum plane.
  evidence: `usecases/features.py:329-335` reads `_Body`, `:296`; TC-04-13 run note (`bugs.md` N-10).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: The mutation summary text prints `None` ("Mutation rolled back (None): ...", "...could not be proven: None.") and, for a committed but unhashable mutation, says "Mutation failed and its rollback could not be proven: <path>." although the commit landed. No Then reads the text.
  evidence: `usecases/transaction.py:491-497` `summarize_mutation`; TC-05-10, TC-05-12, TC-05-18, TC-11-12 run notes (`bugs.md` N-11).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: Failed-check messages print a fixed `<=` even when the check failed, for example `|7200.0 - 6000.0| = 1200.0 <= 6 mm^3`.
  evidence: `usecases/assertions.py:861`, `:892`, `:917`, `:954`; `usecases/exports.py:360`; TC-07-20 run note (`bugs.md` N-12).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: A failing `script_exec` posts its full Python traceback as a GUI notification in the human's FreeCAD (badge and pop-up), the same channel that the TC-08-02 fix closes for a failing preview.
  evidence: Run P5 observation (a); `tests/uat/run/2026-10-23-02/evidence/tc-08-12-notifications.png` ("Box: Length of box too small" plus traceback) (`bugs.md` N-13).
  resolution: code done by Story 13-13: `script_exec` catches the script exception and returns `INVALID_INPUT` `exec.python_error`; nothing is written to `sys.stderr` (test `test_Should_report_the_partial_change_and_no_stderr_When_a_script_raises_after_a_write`). Open until the GUI check: the verifier confirms no notification badge in the container FreeCAD (TC-08-12 style run).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: `query_tree_summary` reports "2 objects, 2 shown" while one of the two lines carries the `-` hidden marker, so the "shown" count disagrees with the tree it prints.
  evidence: TC-06-06 run note; run P5 observation (b) (`bugs.md` N-14).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: Temp hygiene (AD-25): the GUI session folder under `<workdir>/tmp` survives File > Exit, and an H1 worker leaves an empty `FCB_TMP_session_<pid>_<token>` after a clean stdin close; only the next start sweep removes them.
  evidence: Run P5 observations (c)(d), P8 F-P8-6, P9 B9 (`bugs.md` N-15).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: A document created over MCP becomes the active document (window title `* tc11-18`) but has no MDI tab and no tree entry in the GUI.
  evidence: `tests/uat/run/2026-10-23-02/evidence/tc-11-18-after.png`; run P9 B10 (`bugs.md` N-16).

- source_spec: `_bmad-output/implementation-artifacts/spec-linux-appimage-proxy-env.md`
  summary: The proxy child drops `PYTHONHOME` and `PYTHONPATH` on every launch route, including the verbatim `FREECAD_BUDDY_MCP_CMD` / `McpCommand` override, and neither CLAUDE.md section 16 nor the `McpCommand` preference text says so.
  evidence: `managed_venv.no_window_kwargs` builds the env for `bootstrap._spawn_mcp_proxy`, which every route uses; an override command that relies on either variable loses it silently.

- source_spec: `_bmad-output/implementation-artifacts/spec-linux-appimage-proxy-env.md`
  summary: `rpc_client._appdata_dir` sorts FreeCAD `v*` folders as strings, so it would pick `v1-9` before `v1-10`; since the Linux fix, Linux uses this sort too.
  evidence: `src/freecad_buddy/adapters/rpc_client.py` `sorted(..., reverse=True)` over folder names; no FreeCAD `v1-10` exists yet, so no current failure.

- source_spec: `_bmad-output/implementation-artifacts/spec-linux-appimage-proxy-env.md`
  summary: `tests/close-loop/` (Docker harness plus a host script that needs a running container) is a third test location that the project structure design and CLAUDE.md section 12 do not list, and nothing states that pytest and CI do not run it.
  evidence: `project-structure.md:111` "tests/ — two worlds that never mix"; CLAUDE.md section 12 lists only `infc/` and `external/`.

- source_spec: none
  summary: Story 10-9-uat-runner-in-container — port the scripted UAT runner (`tests/uat/runner/`), the UAT probe and `scripts/automation/uat_watchdog.py` from the Windows host to the `fcb-desktop` container, and rewrite test-case steps written as `invoke_menu`/`element_index` to the pixel or keyboard route.
  evidence: UAT now runs only in the container (CLAUDE.md section 9), but `tests/uat/runner/launch.py:27` launches `C:\Program Files\FreeCAD 1.1\bin\freecad.exe` and uses `tasklist`, `%APPDATA%` and the host `cua-driver` daemon; 16 test-case files use element actions that the container FreeCAD (AppImage Qt without AT-SPI bridge) cannot serve. Until it lands, runner scenarios are NOT RUN.
  resolution: resolved by spec-10-9-uat-runner-in-container (G2): the runner, its probe launch and the watchdog run inside the container (`fcb-py`); smoke run `tests/uat/run/2026-11-17-10-9-smoke/` launched and tore down 3 FreeCAD groups with no run error, and the watchdog gave exit 0, 1 and 1 on its three cases. The remaining part, test-case steps that need element actions, is the next entry.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-9-uat-runner-in-container.md`
  summary: Container FreeCAD showed `cua-driver` only its top-level window (no `element_index`, no menu path), and 16 test-case files use element actions.
  evidence: AppImage Qt 6.8.3 (conda-forge) is built without the AT-SPI bridge (Qt `configure.cmake:665` needs `ATSPI2_FOUND`).
  resolution: resolved by spec-10-9-uat-runner-in-container (decision 14): the image rebuilds `libQt6Gui` and `libQt6XcbQpa` from the pinned qtbase 6.8.3 with the bridge; FreeCAD shows 346 elements with File, Edit and View, and an element-token click changes FreeCAD (`tests/uat/run/2026-11-17-10-9-smoke/evidence/demo-*.png`). The hang of the first rebuilt image was a FreeCAD deadlock (gdb: main thread in `pthread_mutex_lock` under `NotificationArea::pushNotification` under `showInNotificationArea`, `NotificationArea.cpp:1143`; the bridge's `Received text event for invalid interface` warning re-enters it), removed by `QT_LOGGING_RULES=qt.accessibility.atspi.warning=false` in `fcb-freecad start` and the runner. Guards: `journey_box.py` PASS 49.7%, 0 of 1,458,240 pixels differ from the original-library scene, `check_harness.py` all PASS.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-9-uat-runner-in-container.md`
  summary: The driver's `invoke_menu` (cua-driver 0.28.1) refuses FreeCAD's Qt menu bar (`menu path segment 0 has no safe activation action`: top-level menu items expose only `ShowMenu`), so test-case steps written as `invoke_menu` need the element-token route; the runner's menu step already presses the leaf item by token.
  evidence: `tests/uat/run/2026-11-17-10-9-smoke/evidence/demo-*.png`; `tests/uat/runner/capture.py` `invoke_menu`. A newer driver (0.53.0 is released) may accept the path; the pinned version is 0.28.1. `tests/uat/testcases/TC-01-session-lifecycle-and-transport.md` lines 391, 530, 615 and 650 still close FreeCAD with `invoke_menu` `["File", "Exit"]`.
  resolution: resolved for the test cases by spec-10-10-uat-testcases-in-container: no test case relies on `invoke_menu` for a FreeCAD menu; menu steps press the leaf by `element_token` or send the shortcut key (measured per item, `tests/uat/run/2026-11-18-10-10-proof/K2-menu-*.txt`, `C1-action-census.txt`). The driver limit itself stays (cua-driver 0.28.1).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-9-uat-runner-in-container.md`
  summary: `tests/uat/testcases/TC-*.md` still hold other Windows-host commands in their Given and step text (`tasklist`, `netstat`, `$APPDATA\FreeCAD/v1-1\...`, PowerShell `& cua-driver call ...`), and `freecad-automation-verification.md` still documents the conda `fcb` env.
  evidence: Story 10-9 replaced `$FREECAD_EXE` (21 uses), `$FCB_ENV` (8) and `$FCB_PYTHON` (24, now `scripts/automation/fcb_py.sh`) in step and Given text only, no Then changed; each kind was run in the container. The other host commands are outside those three variables and need the same pass. Known to need it first: TC-10 worker-pid steps (`Get-Process -Id`), and TC-11-19 (its sleeper started with `"$FCB_PYTHON"` now runs in the container, while its checks use host `tasklist`, `taskkill` and `$APPDATA`; the whole case belongs to a container rewrite).
  resolution: resolved by spec-10-10-uat-testcases-in-container (R1-26, R2-14): census of host commands 905 lines before, 0 after (`tests/uat/run/2026-11-18-10-10-proof/census-*.txt`); each command kind and 48 GUI routes run in the container; verifier PASS at `498b53d` (`verify-10-10.md`). `freecad-automation-verification.md` (conda `fcb` env) was outside that Story and is not changed.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-9-uat-runner-in-container.md`
  summary: `tests/uat/probe/run_faults.py` has no preflight for a running container FreeCAD: when one holds `:8765`, every case reads `no verdict: :8765 still held` (0/5 detected, exit 1, about 2 minutes) instead of one clear stop message.
  evidence: verifier-10-9 at `f23d58d`; `tests/uat/probe/README.md:154` tells the operator to stop FreeCAD first. The failure is visible (exit 1), so no false pass.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-9-uat-runner-in-container.md`
  summary: `tests/uat/probe/README.md` lines 28 and 41 (manual examples) still show the Windows `freecad.exe` launch and the `%APPDATA%` discovery path; the `run_faults.py` lines are already container text.
  evidence: verifier-10-9 at `f23d58d`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-9-uat-runner-in-container.md`
  summary: The unit test for the `check_harness.py` `mcp-session-env` check (match by `/proc/<pid>/exe`) checks the script text only; the behaviour is proven live (10 of 10 full runs, D-Bus wait removed gives red every time), not by the unit test.
  evidence: verifier-10-9 at `73c84d4` (V-4).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-10-uat-testcases-in-container.md`
  summary: `tests/uat/test-plan.md` §6 "Pixel points": a tree row scrolled out of view still has a frame, so the converted point hits another widget (the property panel). The rule should say to scroll the row into view first. The selection read after the click catches the miss.
  evidence: verifier-10-10 at `498b53d` (row B30 on a 40-box document), `tests/uat/run/2026-11-18-10-10-verify/rerun-498b53d/`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-10-uat-testcases-in-container.md`
  summary: The 10-10 proof tools have blind spots: `then-check.py` compares only Then heads and gives a `hand` verify line a reason by its kind automatically; `census.sh` counts only host-command words. A check that became always-true or never-true is visible only to a reader or a live run (red team RT-1..RT-3 were found that way).
  evidence: red team `redteam-10-10.md`. Story 10-8 runs every scenario end to end, which is the stronger check.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-10-uat-testcases-in-container.md`
  summary: `cua-driver` 0.28.1 exits 0 on a tool error (dead pid, missing `window_id`) and ignores bad JSON on stdin; `fcb_paths.sh` maps the repo root with no left boundary (no payload has that form). Steps are judged by the printed text (`test-plan.md` §6).
  evidence: red team `redteam-10-10.md`, "Not reproduced".

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-f-uat-testcase-defects.md`
  summary: `tests/uat/runner/scenario.py` validation accepts a control character in a scenario `regex`, so a JSON `\b` written for a word boundary compiles and the check never matches.
  evidence: `scenario.py:180-184` only calls `re.compile`; `tc-08-04.json` carried the defect and failed every runner run. Blocker: slice 10-8-f may not edit runner code, so `scenario.py` still accepts such a regex in any file outside `tests/uat/scenarios/` (the committed files are guarded by a pytest case added in 10-8-f). Unblock: a story that may edit runner code adds the reject in `scenario.py`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-f-uat-testcase-defects.md`
  summary: `mcp-tools-design.md:249` says the `query_tree_summary` tree reaches the client as `content[1]` with `structured_content` holding counts, but §1.3 (`:60`) says the tool is text-only with no `structuredContent`.
  evidence: code wins (`mcp_server.py:127-138` `_plain_text`); the next test-case author can read `:249` and restore a `structured_content.shown` reader. Blocker: design documents are outside the 10-8-f boundary (test text only). Unblock: epic-10 close correct-course batch.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: Canary dev line (FreeCAD 2026.09.16 = 26.3.0 dev, OCCT 8.0.1, Python 3.14.10): 5 In-FreeCAD tests fail on undo and rollback. `test_document_undo.RefusalTest` (2: `ValidationError not raised` for a refused undo; `1 != 0 : the build ignored the UndoMode write`), `test_g2_driver.DrivenCaseTest.test_should_match_the_pre_op_state_on_geometry_when_undoing_a_padded_sketch` (digest differs), `test_mutation_protocol.RollbackProofTest` (2: `'rolled_back_verified' != 'rolled_back_via_snapshot'`; an unprovable rollback claims restoration). Cause not investigated; grouping these five by area (undo and rollback) is itself unverified. Hypothesis, not verified: the `UndoMode` write having no effect points to an undo API change on the dev line.
  evidence: local run of the canary job steps in `mambaorg/micromamba:2.3.3`, `freecad>=2026`, `Ran 866 tests ... FAILED (failures=15, skipped=28)`, run twice with the same 15 failures. Unblock: investigate on a dev-line FreeCAD, then fix the shim or the tests; the blocking 1.1.x leg stays green.
  blocker: the next FreeCAD development line is not a supported version under AD-11 (allowed-to-fail canary only), and the cause on OCCT 8 / Python 3.14 is not isolated.
  unblock: a story that targets the next FreeCAD line, or a supported-version change that makes the dev line blocking.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: Canary dev line: 3 `test_document_undo.ExpectFingerprintRecordTest` tests fail because the fixture no longer reproduces a byte divergence (`'8c7c87bc...' == '8c7c87bc...' : fixture must reproduce the byte divergence`). The dev line writes the same bytes where 1.1.x wrote different bytes, so the fixture premise does not hold there.
  evidence: same local canary run, `test_a_record_expectation_matches_on_geometry_when_the_bytes_differ`, `test_should_match_on_the_cached_record_when_a_published_digest_differs_in_bytes`, `test_should_state_the_byte_measurement_when_no_record_is_held_for_the_digest`.
  blocker: the next FreeCAD development line is not a supported version under AD-11 (allowed-to-fail canary only), and the cause on OCCT 8 / Python 3.14 is not isolated.
  unblock: a story that targets the next FreeCAD line, or a supported-version change that makes the dev line blocking.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: Canary dev line: `test_confirm_gate.SpentTokenTest.test_a_replay_is_refused_even_when_the_mutation_left_the_digest_unmoved` fails (`'779c183a...' != '0f55e13e...'`): the document digest differs where the test expects it unmoved.
  evidence: same local canary run.
  blocker: the next FreeCAD development line is not a supported version under AD-11 (allowed-to-fail canary only), and the cause on OCCT 8 / Python 3.14 is not isolated.
  unblock: a story that targets the next FreeCAD line, or a supported-version change that makes the dev line blocking.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: Canary dev line: 2 `test_export_tools.ExportStepSchemaTest` tests fail because the STEP writer error text changed from `Writing of STEP failed` to `Error writing to file: <path>` (`test_should_restore_occ_default_schema_when_export_step_raises`, `test_should_restore_prior_step_unit_when_export_step_raises`). The tests match the message text.
  evidence: same local canary run. The fix is a looser match in the tests or a check on the exception type.
  blocker: the next FreeCAD development line is not a supported version under AD-11 (allowed-to-fail canary only), and the cause on OCCT 8 / Python 3.14 is not isolated.
  unblock: a story that targets the next FreeCAD line, or a supported-version change that makes the dev line blocking.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: Canary dev line: 2 `test_tnp_guard.LayerOneTest` tests fail (`[] is not true : shrinking the pad below the fillet radius invalidates its links`): the dev line no longer marks the invalidated link `?Edge1` in this scenario, so the guard's Layer 1 input is empty. A behaviour change in FreeCAD's element map is the likely cause; AD-7 depends on `element_map_available()`.
  evidence: same local canary run, `test_a_missing_entry_does_not_suppress_a_repoint_on_the_same_record`, `test_a_missing_marked_entry_is_reported_once_rather_than_by_both_layers`. Unblock: reproduce on the dev line and decide whether the guard needs a new capability probe.
  blocker: the next FreeCAD development line is not a supported version under AD-11 (allowed-to-fail canary only), and the cause on OCCT 8 / Python 3.14 is not isolated.
  unblock: a story that targets the next FreeCAD line, or a supported-version change that makes the dev line blocking.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: Canary dev line: `test_verify_tools.VerifySketchTest.test_should_leave_geometry_and_state_unchanged_when_a_solved_file_sketch_is_verified` finds `'Touched'` in the sketch state after `verify_sketch` (`AssertionError: 'Touched' unexpectedly found in ['Touched']`). The read-only check may now touch the document on the dev line; not investigated.
  evidence: same local canary run.
  blocker: the next FreeCAD development line is not a supported version under AD-11 (allowed-to-fail canary only), and the cause on OCCT 8 / Python 3.14 is not isolated.
  unblock: a story that targets the next FreeCAD line, or a supported-version change that makes the dev line blocking.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: Canary dev line: `test_assertion_primitives.LargestPlanarFaceTieBreakTest.test_should_fail_frame_checks_and_still_measure_volume_when_the_tie_is_unresolvable` fails (`AssertionError: True is not false`): the tie between largest planar faces resolves where the test expects it unresolvable. Not investigated.
  evidence: same local canary run.
  blocker: the next FreeCAD development line is not a supported version under AD-11 (allowed-to-fail canary only), and the cause on OCCT 8 / Python 3.14 is not isolated.
  unblock: a story that targets the next FreeCAD line, or a supported-version change that makes the dev line blocking.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: With the 15 known dev-line failures the canary is red every week, so a new regression shows as the same red. No check compares a run with the known set. Fixing the failures listed above returns a usable signal; until then the seven failure entries above are the baseline. The skip counts (28 In-FreeCAD, 4 External) are also not compared with the 1.1.3 leg: a capability probe that returns False on the dev line makes tests skip with no red.
  evidence: review r1 of 10-8-e (verification gap, edge cases). Unblock: fix or xfail-by-id the known failures, or compare the failing ids with a committed list.
  blocker: the 15 known dev-line failures keep the canary red every week.
  unblock: fix or mark the known failures by id (the seven entries above), then compare each run with the committed list.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: conda-forge `main` lags the weekly builds: it resolved `2026.09.16` (uploaded 2026-09-23), although FreeCAD tagged `26.3rc2` on 2026-10-18 and `weekly-2026.11.18` (27.1.0 dev) exists (`plan-10-8.md` section 5). AD-11 says "conda-forge if published, else weekly AppImage", but `freecad>=2026` still solves with the old build, so the AppImage fallback never triggers and the canary can test a build two months old. A second cause: the spec relies on calendar versions. If the feedstock publishes `26.3.0` or `27.1.0` style numbers, they compare below `2026`, the solver keeps the last calendar build, and nothing turns red. The job now prints the resolved build (`micromamba list`) so the age is visible.
  evidence: plan-10-8 section 5 (tags and feedstock) and the local solve. Unblock: decide an age limit that switches to the AppImage path, then wire it.
  blocker: no age rule exists that switches the canary to the weekly AppImage, and the feedstock publishes on its own schedule.
  unblock: the leader or user decides an age limit, then a story wires the AppImage path (and a version rule that also accepts `26.3.0` or `27.1.0` style numbers).

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: The canary omits the `ci.yml` step "Two-process headless host" (`ci.yml:118-123`). Those three tests skip silently without `PYTHONPATH=<prefix>/lib`; the reasons for the 4 skipped External tests were not recorded (`pytest -rs` would show them). The two-process host is not tested on Python 3.14 and OCCT 8. Decision 32 asked for the two suites only.
  evidence: review r1 of 10-8-e (blind hunter); local External run `1809 passed, 4 skipped`. Unblock: copy that step, with its three-PASSED check, into `canary.yml`.
  blocker: decision 32 scoped the canary to the two suites only.
  unblock: a decision to widen the canary; then copy the step, with its three-PASSED check, into `canary.yml`.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-e-canary-dev-freecad.md`
  summary: Two External-suite flakes showed in the dev-line job: a `test_rpc_listener` hello deadline failure (passed 10 of 10 on re-run) and `tests/external/test_marshal_self_submit.py:48` timing, where the measured time was 0.19992 s against a 0.2 s bound on the host. Neither is dev-line specific; both are timing assertions.
  evidence: verifier-10-8-e (`verify-10-8-e.md`). `deferred-work.md` already holds a different RPC listener entry (the 5 s hello deadline and silent connections); it does not cover these flakes.
  blocker: the tests depend on wall-clock timing with no margin on a loaded host.
  unblock: widen the bounds or make the clock injectable in a test-hardening story.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-02-15 FAIL (test-case defect): the Then reads `schema` and `detail.code` from the `query_tree_summary` refusal, but that tool is text only by design (`mcp-tools-design.md` §1.3); raw text `INVALID_INPUT: unknown or stale document handle: ...` (`TC-02-document-ingestion-and-handles.md:630`).
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-11; `report.md` row TC-02-15.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: exempt `query_tree_summary` in the Then and check its text line; re-run TC-02-15 into a new run folder (decision 35).
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: the Then reads the `query_tree_summary` refusal as its text line (`TC-02-document-ingestion-and-handles.md:628`, `:630`); live: runner `tc-02-15.json` 0 FAIL.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-09-12 FAIL (test-case defect): same wire shape as TC-02-15; `detail.message` and `detail.code` read from the text-only `query_tree_summary` refusal (`TC-09-error-contract-and-fault-injection.md:505-506`).
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-11; `report.md` row TC-09-12.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: exempt `query_tree_summary` in the Then; re-run TC-09-12 into a new run folder.
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: the Then reads the `query_tree_summary` refusal as its text line (`TC-09-error-contract-and-fault-injection.md:503-506`); live: runner `tc-09-12.json` 0 FAIL.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-02-17 FAIL (test-case defect): expected MSVC text `ios_base::failbit set: iostream stream error`; Linux FreeCAD 1.1.4 gives `basic_ios::clear: iostream error` (`TC-02-document-ingestion-and-handles.md:707`).
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-12; `report.md` row TC-02-17.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: accept both platform texts, or check only that the two tails are equal apart from the path; re-run TC-02-17.
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: the tails are compared by the `Invalid project file <path>:` prefix and equal text after the path is replaced; platform text recorded, not required; live: runner `tc-02-17.json` 0 FAIL and the three bad opens read on Linux.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-03-03 FAIL (test-case defect, lead regrade): the visual Then on sketch elevation (`TC-03-sketch-authoring.md:131`) cannot be seen in the top-down Sketcher edit view the scenario defines; no camera step.
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-13; `report.md` row TC-03-03.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: add an Isometric step before the capture; update the runner scenario file if its agent_check depends on it; re-run TC-03-03.
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: new step opens the sketch in edit mode and presses Isometric by token, then Fit All; live: `evidence/tc-03-03-after.png` read.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-03-20 FAIL (test-case defect, lead regrade): "as thin as in the before image" (`TC-03-sketch-authoring.md:895`) cannot be seen in the top-down Sketcher edit view; no camera step.
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-13; `report.md` row TC-03-20.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: add an Isometric step before both captures; re-run TC-03-20.
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: new steps take the before and after captures in edit mode with the Isometric view; live: `evidence/tc-03-20-before.png`, `-after.png` read.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-07-03 FAIL (test-case defect, lead regrade): the visual Then (`TC-07-verification-and-export-pairing.md:147`) needs Sketcher edit mode, which the scenario does not contain; the end-state window shows one black line in the iso view.
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-14; `report.md` row TC-07-03.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: add the Sketcher edit-mode step before the capture; re-run TC-07-03.
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: new step opens `Sketch` in edit mode and fits there before the capture; live: `evidence/tc-07-03-after.png` read.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-07-05 FAIL (test-case defect): the Then says `text` equals `STEP export written -> <path>.` (`TC-07-verification-and-export-pairing.md:210`); the product appends the framing warning (`src/freecad_buddy/contracts/envelope.py:111`, required by `TC-14-viewport-framing-and-auto-fit.md:399`) because the Given does not fit the view.
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-15; `report.md` row TC-07-05.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: change "equals" to "starts with", or fit the view in the Given; re-run TC-07-05.
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: the Given shows the model and fits it, so `text` equals the STEP line; live: unfitted export carried the warning, fitted export equalled the line.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-13-04 FAIL (test-case defect): the window stays in Top view after GUI Fit All while the render is iso, so proportion and camera cannot match (`TC-13-gui-mcp-parity.md:287`); the test case sets no window camera.
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-16; `report.md` row TC-13-04.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: set the window camera to Isometric before the capture; re-run TC-13-04.
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: the When presses Isometric by token before Fit All; live: `evidence/tc-13-04-after.png` and `-mcp.png` read, same silhouette and camera.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-13-10 FAIL (test-case defect): "the viewport solid reads as that thickness" (`TC-13-gui-mcp-parity.md:574`) cannot be met in the top view that the GUI Fit All route keeps; no camera step.
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-17; `report.md` row TC-13-10.
  blocker: spec D2: no fix inside the UAT run; test cases are frozen during a run.
  unblock: add an Isometric press before the capture; re-run TC-13-10.
  resolution: resolved by Story 10-8-g (spec `spec-10-8-g-smoke-testcase-defects.md`; commit `56e746b`). Check run `tests/uat/run/2026-11-18-10-8-g-check/`: the When presses Isometric by token and Fit All before the before capture; live: `evidence/tc-13-10-before.png`, `-after.png` read.

- source_spec: `_bmad-output/implementation-artifacts/spec-10-8-d-uat-gate-1-run.md`
  summary: UAT run 2026-11-18-01, TC-02-13 FAIL (harness limit): the `fcb-desktop` image has no emoji font; U+1F527 draws as an empty box (`fc-list ":charset=1f527"` empty). Label text is intact (`TC-02-document-ingestion-and-handles.md:518`).
  evidence: `tests/uat/run/2026-11-18-01/bugs.md` B-18; `report.md` row TC-02-13.
  blocker: spec D2: no harness change inside the UAT run.
  unblock: install an emoji font in the image (`tests/close-loop/docker/`); rebuild; re-run TC-02-13.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-2-script-exec-role-docs.md`
  summary: Define the observe-only `script_exec` bracket for the cases the amended AD-5 leaves open: the bridge transaction after a `TIMEOUT` late return, a script that aborts, undoes or commits its own transaction, an empty transaction that FreeCAD drops (so one `document_undo` reverts an earlier step), the transaction name for a blank, comment or very long first code line, a script that changes only another document (the bridge transaction on `doc` closes empty and FreeCAD's application-wide transaction stays open on the other document), a script that fails the bracket itself (fingerprint, `openTransaction` refused, recompute or commit raising), a script that closes its document or raises `SystemExit`, whether the bracket registers both fingerprints so `document_undo` matches on invariants (`result_projection.remember`), the AD-32 framing cache key after a Visibility-only script, and whether the RPC `contract_version` bumps when a script exception moves from `RECOMPUTE_ERROR` to `INVALID_INPUT` (AD-28).
  evidence: Review of Story 13-2 (edge-case and blind lenses). AD-27 aborts the in-flight AD-5 transaction with rollback proved; AD-5 now says `script_exec` never rolls back after it returns; the two meet only at TIMEOUT. Settle in the Story 13-13 spec checkpoint with a measured FreeCAD run for each case.
  resolution: resolved by Story 13-13 (spec `spec-13-13-script-exec-bracket.md`): the 21 cases are measured in FreeCAD 1.1.4 and ruled in the spec matrix; `usecases/script_exec.py` implements them (`tests/infc/test_script_exec_bracket.py`); AD-5 other-document sentence corrected and AD-27 reads "for `script_exec` the late return commits; nothing aborts it" (decision 43). The GIL-holding long-call limit stays documented (decision 45).

- source_spec: `_bmad-output/implementation-artifacts/spec-13-4-skill-routing-gap-list.md`
  summary: `skills/urdf-export` and `skills/sdf-export` name MCP tools that do not exist in `tool_specs()`; an agent that follows them calls a missing tool.
  evidence: `_bmad-output/implementation-artifacts/redteam-13-4.md` (low, not in Story 13-4 scope).
  blocker: Phase 5 robot-description tools are out of scope for SPEC-mcp-usage-improvement (non-goal "Phase 5 work").
  unblock: the Phase 5 epic that adds URDF/SDF export tools; or a skills-only Story that marks those steps as not yet available.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-4-skill-routing-gap-list.md`
  summary: `sketch_add_constraint` accepts a `third` argument for `Tangent` and `Perpendicular` and then drops it (found by reading the code, not run). Also confirm whether rolling back every call that leaves the sketch with DoF > 0 is intended or too strict for incremental constraining.
  evidence: `_bmad-output/implementation-artifacts/verify-13-4.md` "Round 2", product notes.
  blocker: outside Story 13-4 (skills only); needs a reproduction in FreeCAD before any fix.
  unblock: a Story that touches `sketch_add_constraint`, or a small bug Story after a measured run confirms the drop.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-6-query-mass-properties-objects.md`
  summary: Skill references still say `query_mass_properties` takes one `object` per call (`skills/freecad-scripting-idioms/references/gap-list.md:14`, `skills/code-cad-conversion/references/verification-kit.md:4`, `gap-list.md:64` validity via `verify_shape`; `urdf-export` and `sdf-export` loop per link).
  evidence: Blind Hunter and Edge Case lens of Story 13-6; skills are outside the 13-6 files.
  blocker: skills text belongs to the skill-update Stories, not to the tool change.
  unblock: the Epic 13 Story that updates skills after the typed tools land (the gap list owner), or a skills-only Story.
  resolution: resolved by Story 13-12: `gap-list.md` and `verification-kit.md` name `query_mass_properties` `objects` (1 to 50 names), and `urdf-export` and `sdf-export` call it once for every body or link.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-6-query-mass-properties-objects.md`
  summary: `tool-contracts.md` T-2 still lists a `solids` field and gives no exception for the `object` path with no shape; code follows decision 8 and the approved plan.
  evidence: Blind Hunter lens of Story 13-6; `tool-contracts.md:55-59`.
  blocker: `tool-contracts.md` is the SPEC contract, owned by the leader.
  unblock: leader edits T-2 to match decisions 8 and 21.
  resolution: resolved at the Story 13-6 merge: `tool-contracts.md` T-2 drops `solids` (decision 8), names the unknown-name error (decision 21) and the empty-shape record.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-6-query-mass-properties-objects.md`
  summary: (unverified, would be medium) `query_mass_properties` now runs `isValid()` per object under the fixed 30 s query budget; 50 heavy shapes or a heavy single shape could reach TIMEOUT.
  evidence: Blind Hunter and Edge Case lens; no measurement yet. Settle by timing a 50-object call on a large multi-feature part in the container.
  blocker: needs a container run (verifier).
  unblock: container UAT of Story 13-6 with a large part.
  resolution: measured by verifier-13-6 in `fcb-desktop`: 50 objects x 172 faces (8,600 faces) took 3.68-3.71 s over 3 runs against the 30 s budget (`verify-13-6.md`, `tests/uat/run/13-6-r1/evidence/live-13-6.json`).

- source_spec: `_bmad-output/implementation-artifacts/spec-13-6-query-mass-properties-objects.md`
  summary: `query_mass_properties` reports `is_valid: true` and the last good volume for an object in an error state that keeps its previous shape (for example a Pad whose recompute failed); nothing in the record shows the error.
  evidence: `_bmad-output/implementation-artifacts/redteam-13-6.md` RT-3 (reproduced; also true before Story 13-6 on the `object` path).
  blocker: reporting object state in the record is a contract addition outside T-2.
  unblock: a Story that adds an object-state field to measurement records, or a skill rule to run `verify_recompute` before trusting measurements.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-7-query-interference.md`
  summary: `query_interference` measures each object's own container-local `Shape`; parts inside `App::Part` or `App::Link` instances need a global-frame shape.
  evidence: `queries.py` `_interference_shape` reads `obj.Shape`; a part under a placed container, or a feature inside a moved Body, is measured in its local frame. Assemblies are Phase 5 (M-20); `query_mass_properties` has the same frame.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-7-query-interference.md`
  summary: A `query_interference` call with many large pairs can still pass the 60 s budget; the face-product guard limits one pair, not the sum.
  evidence: The pair loop has no deadline check. Unverified (medium): a container run with a disjoint pair of large compounds (`distToShape` 45 s each, several pairs) would show whether the main thread stays blocked.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-7-query-interference.md`
  summary: T-2 in `tool-contracts.md` lists `min_distance` as a non-null Quantity; the code returns null when `distToShape` fails.
  evidence: `queries.py` `query_interference`; design doc §3.2.3 states the widening. The leader owns the contract text.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-7-query-interference.md`
  summary: `query_interference` does not detect solids that overlap each other inside one `Compound`, or a self-intersecting solid that passes `isValid()`.
  evidence: `_is_measurable_solid` uses `isValid()` and per-solid volume only. A BOP self-interference check (`shape.check(True)`) or pairwise solid checks would close it at a cost not yet measured.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-7-query-interference.md`
  summary: The `query_interference` text and record do not say why a pair is `boolean_failed` (untrusted input, or a kernel failure at contact).
  evidence: Both give the same text line; a reason field or a named object in the text would be additive.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-8-query-section.md`
  summary: The bridge cannot recover from one long FreeCAD/OCC call that holds the Python GIL. The marshal timeout cannot fire during the call; after the proxy `TIMEOUT` the bridge answers `WORKER_CRASHED` "handshake rejected" for minutes while FreeCAD stays alive. Seen with `query_interference` on two 900-box compounds (13-7 F2, about 8 minutes) and with `query_section` on a 3-face coil spring (13-8 RT-1, 112-210 s). Each tool now refuses inputs above measured cost limits, but any typed tool (fillet, boolean, export) can hit the same state.
  evidence: `_bmad-output/implementation-artifacts/verify-13-7.md` (F2), `_bmad-output/implementation-artifacts/redteam-13-8.md` (RT-1).
  blocker: architecture decision under AD-27 (worker isolation, a watchdog that restarts the worker, or a documented limit); approval tier: architecture.
  unblock: the user decides the AD-27 direction; then a Story implements it.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-8-query-section.md`
  summary: `skills/freecad-scripting-idioms/references/gap-list.md:38` still routes "Section or slice of a shape" to `shape.slice(...)` in `script_exec`, the method that returns no wires within 1e-5 mm of a face.
  evidence: Review finding (Blind Hunter): the gap list says no typed tool covers sections; `query_section` now does, and `slice` gives false misses (probe in the spec).
  blocker: skill routing to the new measure tools is Story 13-12 (plan: "Skill routing to the new measure, parameter and delete tools").
  unblock: Story 13-12 replaces the row with `query_section` and drops the `slice` advice.
  resolution: resolved by Story 13-12: `gap-list.md` drops the section row and the `shape.slice` advice, and lists `query_section` as covered; `verification-thinking` routes sections to it with the `section.plane_on_face` fix.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-8-query-section.md`
  summary: `query_section` and `query_interference` do not detect solids that touch or overlap inside one `Compound`: the section area counts each solid and touching solids merge into shared wire groups.
  evidence: Probe: two stacked 10x10x5 boxes cut on the shared face read area 200; two boxes side by side cut at mid height give one closed and one open wire. Same class as the 13-7 entry on overlapping solids.
  blocker: a compound self-check (`shape.check(True)` or pairwise solid checks) has no measured cost yet.
  unblock: a Story that measures the check cost and adds a refusal code.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-8-query-section.md`
  summary: `queries.py` `_mm_quantity` is a third copy of the `{value, unit}` parser (`features.py:89`, `sketches.py:111`), and it is stricter (rejects extra keys).
  evidence: Review finding (Blind Hunter, Duplicated Code). Sharing one helper edits `features.py` and `sketches.py`, outside this Story.
  blocker: touching two other tool modules for a cosmetic gain; the stricter key check would change their behaviour.
  unblock: a refactor Story that moves the parser to one module and decides on extra keys.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-8-query-section.md`
  summary: `query_section` pole-load guard counts only BSpline and Bezier faces; surfaces of extrusion or revolution over a BSpline curve and offset surfaces over a BSpline surface are not counted.
  evidence: Round-2 Edge Case Hunter: an OffsetSurface face has no `NbUPoles`, so it bypasses `_bspline_pole_load`. Cost of these surfaces in `Shape.section` was not measured.
  blocker: no measurement of section cost on swept-curve and offset surfaces.
  unblock: a probe of section time against basis-curve poles, then extend `_bspline_pole_load`.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-14-typed-verify-shape-check-schema.md`
  summary: `verify_shape` value rules (expect type, positive diameter, non-zero direction, `hole_spacing` form) are written twice, as JSON Schema in `hosts/tool_catalog.py` and as Python in `usecases/assertions.py`.
  evidence: Only the key tables moved to `contracts/assertions.py` (decision 11). Review found seven disagreements between the two; they are fixed and tested, but a new value rule needs both edits.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-14-typed-verify-shape-check-schema.md`
  summary: No test sends a bad `verify_shape` check through the server's `tools/call` handler to pin the SDK's input validation and its message.
  evidence: Gap lens. Story 13-14 relies on the MCP SDK validating `inputSchema` before dispatch; its verifier checks this with one live call. A permanent test would catch an SDK change.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-5-multi-object-export.md`
  summary: `export_step`, `export_stl` and `export_3mf` write `obj.Shape` in the object's own coordinates, so the placement of an `App::Part` that holds the object is not applied (one object or several).
  evidence: measured on host FreeCAD 1.1: Box inside an `App::Part` placed at x=100 exports with `XMin` 0.0 in STEP for `shape.exportStep` and for `Import.export`; `getGlobalPlacement().Base.x` is 100.0. Pre-existing for the single-object path. Edge Hunter finding in the Story 13-5 review.
  blocker: the intended behaviour (global or local coordinates) is a product decision; assemblies are not in SPEC-mcp-usage-improvement.
  unblock: a decision on global coordinates, then a Story that applies `getGlobalPlacement()` to the shapes before export and verification.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-5-multi-object-export.md`
  summary: Default selection (omitted `objects`) ignores `App::Link` objects, which have no `Shape`.
  evidence: Edge Hunter finding in the Story 13-5 review (low, not reproduced; Assembly workbench documents are outside the Phase 1 to 3 flows).
  blocker: no reproduction document; assemblies are not in scope.
  unblock: an assembly Story, or a measured report of a document that loses a solid this way.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-5-multi-object-export.md`
  summary: `verify_export_step` fails `export_step.topology_counts` for a BooleanFragments object, in the single-object path and in the several-object path.
  evidence: red team RT-7 (`_bmad-output/implementation-artifacts/redteam-13-5.md`): faces 25 against 19 on re-import, same on the single path (`bf_single`); not caused by Story 13-5.
  blocker: needs a decision whether FreeCAD's re-import of fragments (split faces) is a verification fault or an expected difference.
  unblock: a Story that measures the fragment topology on re-import and sets the count rule for compound results.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-20-usage-report.md`
  summary: `rpc_client._live_records` sorts discovery files with `p.stat()` inside the sort key, so a file deleted between `glob` and `stat` (now possible when a bridge start sweeps orphans) raises `FileNotFoundError`, which the `except OSError: return` turns into no discovery at all.
  evidence: `adapters/rpc_client.py:123`; reached only when a client discovers while another bridge starts, unverified in practice; a fix wraps `stat()` per file and skips a vanished one.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-20-usage-report.md`
  summary: The spill-stub patterns `_SPILL` (`scripts/automation/replay_result_sizes.py`) and `_PERSISTED` (`scripts/automation/session_metrics.py`) match the file path with `\S+?\.txt`, so a spill path with a space (a Windows profile name with a space) is not recognised by `session_metrics` or `usage_report`.
  evidence: both patterns use `\S`; the current profile path has no space, so no report was affected; unverified for other profiles.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-9-varset-parameters.md`
  summary: The AD-6 fingerprint hashes shapes only, so a change to a VarSet or a Spreadsheet that no shape reflects is invisible to the fingerprint, to `mutation.changed` and to the rollback proof.
  evidence: `fingerprint.py` skips objects without a shape; `feature_parameters_define` on a VarSet with no bound object leaves the digest unchanged. Story 13-9 added a `state_probe` to `run_mutation` for its own tool only; `feature_set_parameters` on a VarSet property and a future spreadsheet writer have no such proof.
  blocker: an architecture decision: put VarSet and Spreadsheet property state in the fingerprint (changes every digest) or require a `state_probe` from every tool that writes non-shape state.
  unblock: a decision record from the leader or architect, then a Story.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-9-varset-parameters.md`
  summary: No G2 fault-injection case plants a VarSet-only rollback, so `run_mutation` sensitivity for the new state proof is measured by infc tests only.
  evidence: `benchmarks/_registry/validators.yaml` `run_mutation` stays `not_scored`; the two planted tests live in `tests/infc/test_feature_parameters.py`.
  blocker: the G2 suite and its scorer are outside this Story.
  unblock: a Story that adds a VarSet-only planted case to `benchmarks/g2/fault-injection/rollback-boundary/`.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-9-varset-parameters.md`
  summary: A VarSet that already holds a property named like an object attribute (`TypeId`, `PropertiesList`) breaks `feature_parameters_define` and `query_parameters`.
  evidence: Edge Case Hunter probe: `vs.TypeId` reads the property. Only `script_exec` can create it, since the tool now refuses such names.
  blocker: no tool path creates the state; reading through non-shadowable accessors is a wider change.
  unblock: a report of a real document holding such a property.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-9-varset-parameters.md`
  summary: `skills/parametric-patterns/SKILL.md` Decision Rules still say no typed tool adds a VarSet property or calls `setExpression`.
  evidence: `feature_parameters_define` now adds the property; `feature_set_expression` is Story 13-10.
  blocker: Story 13-12 owns the skill routing text.
  unblock: Story 13-12.
  resolution: resolved by Story 13-12: `parametric-patterns` routes VarSet variables to `feature_parameters_define`, bindings to `feature_set_expression` and reads to `query_parameters`; `gap-list.md` drops the VarSet row.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-11-object-delete.md`
  summary: `document_object_delete` does not scan objects in other open documents that link to a deleted object.
  evidence: `_dependents` reads `document.Objects` only; an `App::Link` or XLink in another document breaks silently (edge-case lens, probed on 1.1).
  blocker: needs a cross-document `InList` scan and a decision on refusing versus listing.
  unblock: a real multi-document case.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-11-object-delete.md`
  summary: Unverified (medium): the expression re-link may add an undo step or clear redo in the GUI host.
  evidence: measured only under `FreeCADCmd` (UndoCount and RedoCount equal before and after); `Document::_checkTransaction` opens a transaction when the application has an active transaction name, which a GUI command sets.
  blocker: needs the container GUI.
  unblock: container UAT reads UndoCount and RedoCount after `document_undo` of a bound-pad delete.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-11-object-delete.md`
  summary: `skills/freecad-scripting-idioms/references/gap-list.md` and `SKILL.md` still route object deletion to `script_exec`.
  evidence: `document_object_delete` now ships.
  blocker: Story 13-12 owns the skill routing text.
  unblock: Story 13-12.
  resolution: resolved by Story 13-12: `gap-list.md` drops the delete row and lists `document_object_delete` as covered; `freecad-scripting-idioms` no longer advises `body.removeObject` in a script.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-11-object-delete.md`
  summary: The `document_object_delete` container exemption compares names only (`features.py:2414`): a GroupExtension holder that also links to one of its Group members through a `PropertyLink` is treated as a pure container, so the delete returns OK and clears that link.
  evidence: `_bmad-output/implementation-artifacts/verify-13-11.md` "Round 2" R2-1 (synthetic Python object; no stock FreeCAD type found affected).
  blocker: no stock FreeCAD type reproduces it; low.
  unblock: a real document type that holds a member in Group and also links to it, or a small refactor that checks link properties besides Group.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-10-set-expression.md`
  summary: A mutation that leaves a shape with an infinite dimension commits, and the document then cannot be fingerprinted (`feature_set_expression` now rolls this back through `recompute_check`; other tools do not).
  evidence: Items `Other.Height = 5 mm` then `Box.Height = 1 mm / (Other.Height - 5 mm)` pass the pre-call checks and commit; `fingerprint` raises on `PrincipalProperties`, the bracket reports `SPEC_FAILED` with the snapshot kept, and later calls on the document fail at setup. `post_verify` does not check for a non-finite property or shape. The same state follows any recompute that makes a dependent expression infinite (for example `feature_parameters_define` changing a value that an existing binding divides by).
  blocker: the check belongs in `post_verify` or `fingerprint`, shared code that every tool uses.
  unblock: an AD-5 decision on a non-finite check before commit.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-10-set-expression.md`
  summary: No G2 fault case measures the `audit_references` rule that excuses a binding the op removed.
  evidence: `ExpressionBindingTest` in `tests/infc/test_tnp_guard.py` covers the rule, but `benchmarks/g2/fault-injection/` has no case for "binding removed by the op" and "binding lost during the recompute", so `audit_references` is scored without them.
  blocker: a new fault suite case and a re-score, not asked by this Story.
  unblock: a G2 fault-suite story.

- source_spec: `_bmad-output/implementation-artifacts/epic-13-status.md`
  summary: External tests fail intermittently on the Windows host and pass on re-run (also `tests/external/test_headless_two_process` GIL timing, verify-13-18 N2): `tests/external/test_marshal_self_submit.py::test_submitting_to_a_loop_this_thread_must_pump_deadlocks` (failed once in 5 runs alone at 04574455, and in several full runs) and `tests/external/test_mcp_cache_proxy.py::test_should_answer_both_calls_when_two_parallel_calls_meet_a_lost_session` (verifiers 13-9/13-10/13-11 saw it fail on base too). Neither file is touched by Epic 13. A flaky test can hide a real failure in CI (the repo rule is that CI must not hide failures).
  evidence: leader gate runs on the integration head after the 13-1..13-10 merges; verify-13-9.md N1; verify-13-11.md.
  blocker: timing races outside Epic 13 scope; needs a root-cause look, not a retry.
  unblock: a small Story that finds the race in each test and makes it deterministic.
- source_spec: `_bmad-output/implementation-artifacts/spec-13-18-loft-sweep.md`
  summary: `feature_sweep` does not detect a BSpline spine with a zero-velocity point and no tangent reversal.
  evidence: Review finding (unverified, would be medium): `_check_spine_tangents` refuses only a negative tangent dot product. A zero-velocity cusp without reversal may still hold the interpreter in `AdditivePipe`. A probe of such a curve (derivative length near zero at one sample, tangent continuous) settles it.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-18-loft-sweep.md`
  summary: Three low follow-ups from the Story 13-18 round-2 verification. (1) No test pins the sweep cost limit: setting it back to 10,000 turns no test red (R2-F1). (2) The design doc says every closed loft tried builds invalid, but 8 squares on a smooth ring build valid and the tool accepts them (R2-F2). (3) The code comments cite lower timings than measured: worst accepted loft 13.7 s (500 sections of 44-gons), sweep 9.3 s (circle along 3,000 lines).
  evidence: `_bmad-output/implementation-artifacts/verify-13-18.md` "Round 2"; `tests/uat/run/13-18-r2/`.
  blocker: the user stopped the run after Story 13-18; all three are low and within the 60 s budget.
  unblock: a small follow-up in the next run (one boundary test, two text corrections).
  resolution: resolved by Story 13-fu: `SweepTest` boundary tests pin the limit at 3,000 (limits 10,000 and 2,999 turn them red); design `mcp-tools-design.md` closed-loft sentence and the `features.py` timing comments now match verify-13-18 round 2.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-18-loft-sweep.md`
  summary: A self-intersecting sweep built from a BSpline profile returns OK; the boolean self-intersection check is skipped for BSpline inputs because it did not finish in 50 s on a 3-face helix sweep (documented limit, residual R2-R1).
  evidence: `verify-13-18.md` "Round 2" R2-R1; design `mcp-tools-design.md` §3.7.4.
  blocker: no bounded-cost self-intersection check for BSpline results is known.
  unblock: a measured check with a time bound, or the AD-27 bridge-recovery decision (worker isolation would allow a timed check).

- source_spec: `_bmad-output/implementation-artifacts/spec-13-fu-followups.md`
  summary: `query_interference` reads two solids as disjoint, with a positive gap and `boolean_failed` false, when one lies inside the other and `common` is empty with a distance above 1e-7 mm.
  evidence: Red team probe `p4_nested_tangent.py`: spheres of radius 10 and 10 + 5e-7, concentric, read `(0.0, 5e-7, False)` with a real overlap of 4,188.79 mm^3; a nested torus pair reads a gap of 1e-6. The branch is the pre-existing `distance > _CONTACT_DISTANCE_MM` return in `queries.py` (Story 13-7). The probe point check added in 13-fu runs only at contact distance.
  blocker: the distance of a nested pair is itself a kernel misclassification; a classification probe on every disjoint pair costs a pass per face and that cost is unmeasured.
  unblock: measure the probe on pairs with a positive distance (with a cap on faces sampled) and decide whether to run it on every disjoint pair.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-fu-followups.md`
  summary: `distToShape` runs for every trusted pair whose `common` gives no volume, and its cost grows with the number of contact solutions and not with the face product.
  evidence: Lid on a row of unit boxes: 13.6 s at 100 boxes and 108 s at 200 boxes at face product 7,200 (red team RT-5). A section plus fuse proof skipped `distToShape` for touching pairs (1.4 s for 200 boxes) but read distance 0 across small real gaps at an edge, a vertex or a curved surface (verify-13-fu-r2 D1), so it was removed.
  blocker: no measured cost bound for `distToShape` with many contact solutions; decision 45 documents long GIL-holding calls as a limit.
  unblock: a bound that keeps the true distance, or the worker isolation decision (AD-27, decision 45) that lets a timed call stop.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-16-set-parameters-placement-strings.md`
  summary: `skills/freecad-scripting-idioms/references/gap-list.md:26` ("a property driven by an expression is reset on recompute" now fails the call as `parameters.value_overwritten`), `:33` and `:42` still say `feature_set_parameters` refuses a placement and a string and route them to `script_exec`.
  evidence: Story 13-16 makes the tool write `Placement`, `AttachmentOffset` and `Label`; `SKILL.md:74-78` now says so. The plan assigns the gap-list row removal to Story 13-19.
  blocker: Story 13-19 owns the gap list.
  unblock: Story 13-19 removes row 33 and the `Label` row, and narrows row 42 ("string or link") to the link and file types, which `feature_set_parameters` still refuses.
  resolution: resolved by Story 13-19: `gap-list.md` drops the placement row and the `Label` row, states the `parameters.value_overwritten` failure in the `feature_set_parameters` row, and narrows the string row to link, file, vector, list and colour properties.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-15-tnp-expected-reattachment.md`
  summary: A curved element (a cylinder or fillet face) that rides its moved support may still grade `REPOINTED` in the GUI, because `Shape.BoundBox` can use the display triangulation and a remesh shifts the box by the mesh deflection, more than the 1e-7 element tolerance.
  evidence: review r1 (verification-gap lens) of Story 13-15 cites `TopoShape.cpp:1126-1148` (`BRepBndLib::Add`); related to the entry on the GUI display mesh and `tnp_guard.py` witness above. Every Story 13-15 test uses a planar face or a straight edge.
  blocker: not measured; headless shapes carry no triangulation, so only the GUI container can show it.
  unblock: in the container, attach a datum to a curved face, change `Pad.Length` through `feature_set_parameters`, and read the `tnp_audit` block; if flagged, scale the excuse tolerance with the mesh deflection.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-15-tnp-expected-reattachment.md`
  summary: The `RefRecord` block and the capture sentence in `verification-design.md` §3.1 do not match the code: the entry lacks `missing` and `history`, `target` and `element_map_version` are optional, the witness is named `WitnessHash` although it is a shape type plus bounding box (the code forbids a hash), and the text still says "placement or element hash".
  evidence: `verification-design.md:222-229` against `tnp_guard.py` `RefEntry` and `RefRecord`; found by review r1 (blind lens) of Story 13-15. Story 13-15 only added `target_witness` to the block.
  blocker: a design edit outside Story 13-15 scope (the spec allows only the Layer 1 text and the new field).
  unblock: one documentation pass over §3.1 against `tnp_guard.py`.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-15-tnp-expected-reattachment.md`
  summary: A datum on a Pad face still grades `REPOINTED` (audit FLAGGED, mutation rolls back) when the same element changes shape inside an unchanged support box: an inward-tapered pad (`TaperAngle` -10) on a `Pad.Length` edit, a `Revolution.Angle` edit with a datum on the end face, a `Pad.Reversed` toggle, and a pocket floor that moves inside an unchanged box.
  evidence: review round 3 of Story 13-15, FreeCAD 1.1.4 probes (blind and edge lenses): inward taper top face shifts (+0.88, -0.88) on x and y while the support box shifts (0, 0); revolve 90 to 120 end face shifts z (+2.01, +0.67) with the support z extent unchanged; `Reversed` support z (-10, -10) against element z (-20, -20). Same verdict before the Story; recorded as safe-side residuals in decision 017.
  blocker: the bounding-box witness cannot show these moves, and a looser rule (element inside the new support box) would excuse a tampered witness.
  unblock: a leader or user decision to accept the residual, or a witness richer than the bounding box (for example a point on the element in the support local frame).

- source_spec: `_bmad-output/implementation-artifacts/spec-13-15-tnp-expected-reattachment.md`
  summary: A datum on a vertical pad edge grades `REPOINTED` after a `Pad.Length` edit because the mapped name changes in its hashed `#id` segment (`#11:2;:G;XTR;:H11a5:7,E` to `#1e:6;:G;XTR;:H11a5:7,E`) while the edge and its history source are unchanged.
  evidence: review round 3 of Story 13-15 (edge lens probe); `_grade_entry` compares `before["mapped"] != after["mapped"]` as strings.
  blocker: resolving `#id` segments needs the document `StringHasher`, which this guard does not read.
  unblock: compare the mapped names with the hashed segments resolved, or compare the history source and a stable suffix instead.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-15-tnp-expected-reattachment.md`
  summary: When an op recomputes inside the mutation bracket (`feature_fillet`, `feature_chamfer`, `features.py:1668`), `refs_written` (`transaction.py:732`) is read after that recompute, so `intended` (`tnp_guard.py:1050`) grades a pending edit's re-point `CLEAN`. Pre-existing, outside Story 13-15.
  evidence: third red team of Story 13-15, probe `scratchpad/redteam-13-15c/probes/w1_inner_recompute.py` (`redteam-13-15-r3.md`, RT3-1).
  blocker: the written baseline must be captured before the op's own recompute; that changes `transaction.py` and the AD-5 written-baseline rule, and re-scores the G2 validator hash.
  unblock: a Story on the written-baseline capture.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-13-script-exec-bracket.md`
  summary: `feature_set_parameters {"Visibility"}` leaves the AD-6 fingerprint digest unchanged, so the AD-32 framing cache (key: digest, camera, viewport size) serves the old verdict after a Visibility-only change. `script_exec` avoids it with a fresh framing read; the typed tool does not.
  evidence: spec case 20: `fingerprint_after` equals `fingerprint_before` after a Visibility-only script; `usecases/framing.py` `_cache_key`; `hosts/tool_catalog.py` `with_framing`.
  blocker: none; a small fix in the next run.
  unblock: give `with_framing` a fresh read for `feature_set_parameters` calls that write `Visibility`, or add a visibility component to the cache key.
  note: the framing block is omitted on a non-OK `script_exec` result, so a script that changes `Visibility` and then raises leaves a cache entry the next call can serve under an unchanged digest.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-13-script-exec-bracket.md`
  summary: After a `TIMEOUT`, the late body of a `script_exec` call still commits (AD-27) but writes no audit line: the `TIMEOUT` `after` line is the only record, and it carries no digests.
  evidence: decision 19 (the use case writes no audit line); `adapters/rpc_listener.py` `_handle_request`; spec case 17.
  blocker: the adapter returns to the caller at the timeout and holds no hook for the late return.
  unblock: a callback that the late body invokes after its commit, or the AD-27 bridge-recovery Story (decision 45).

- source_spec: `_bmad-output/implementation-artifacts/spec-13-13-script-exec-bracket.md`
  summary: `scripts/automation/usage_report.py` has a failure class "Python error reported as `RECOMPUTE_ERROR`" for `script_exec`; since Story 13-13 a script exception returns `INVALID_INPUT` `exec.python_error`, so such calls fall into the unclassified bucket and a `RECOMPUTE_ERROR` from `script_exec` now means new invalid objects or `exec.bracket_failed`.
  evidence: `scripts/automation/usage_report.py` `FAILURE_CLASSES`; `tests/external/test_usage_report.py` pins the old class; a `Call` carries only the message, not `detail.code`.
  blocker: the report reads the message only, and a Python message has no fixed text to match.
  unblock: read `detail.code` into `Call` and add an `exec.python_error` class; relabel the `RECOMPUTE_ERROR` class.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-13-script-exec-bracket.md`
  summary: (unverified, would be medium) Under a GUI command guard (`AutoTransaction`, nested event loop) `closeActiveTransaction(false)` is ignored, so the bracket's transaction could stay open after a `script_exec` call; the note would then say "earlier step" and the next change joins it.
  evidence: review round 2 read `App/AutoTransaction.cpp:198` and `Application::setActiveTransaction`; not measured. The bridge normally runs `script_exec` from the pump, outside a command guard.
  blocker: needs a GUI session that calls `script_exec` from inside a command.
  unblock: a container UAT probe with a Python command that calls the bridge; then check `App.getActiveTransaction()` afterwards.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-13-script-exec-bracket.md`
  summary: `script_exec` (as every bracket, `openTransaction` commits another caller's open application-level transaction) starts without refusing when a user or macro holds one, while `document_undo` refuses that state; and a script that sets `UndoMode 0` itself still gets the "earlier step" note instead of the undo-unavailable note.
  evidence: review round 2 probes (`openTransaction("user edit")` then a read-only call: `user edit` committed). Both are FreeCAD semantics shared with `run_mutation`.
  blocker: a refusal needs a decision on the mutation gate (decision owner: leader).
  unblock: refuse or warn on `HasPendingTransaction` before the bracket for every bracketed tool, and re-read `UndoMode` after the script.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-13-script-exec-bracket.md`
  summary: The `script_exec` undo-note rule assumes a full undo stack of 20 entries. The GUI takes the stack size from the `MaxUndoSize` preference, so with a smaller value a write on a full stack gets a false "the script undid entries" note.
  evidence: `verify-13-13-r2.md` "Round 3" (limit noted, not measured); `script_exec.py` `_FULL_UNDO_STACK`.
  blocker: the bridge does not read the preference today; reading `User parameter:BaseApp/Preferences/General` `MaxUndoSize` (or the document's own limit) needs a probe in the GUI container.
  unblock: a probe that reads the effective stack size from the document or the preference; then use it instead of the constant.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-17-part-primitive-boolean.md`
  summary: `feature_part_boolean` is a second caller of `is_measurable_solid` and has the gap recorded for `query_interference` (solids that overlap inside one `Compound`, a self-intersecting solid that passes `isValid()`): a fuse or cut of such an input returns `OK` with the overlap counted twice.
  evidence: review round 1 (Edge probe on FreeCAD 1.1.4: fuse 3000 instead of 2500); decision 51 defers it with the 13-fu entry above (`shape.check(True)` cost not measured; 13-18 limits it to 300 faces); the limit is stated in `mcp-tools-design.md` §3.7.5.
  cost evidence (review round 2, Edge probe): a plate cut by one tool compound of two fully crossing families of 100 cylinders (606 faces) passes the face and pair limits and ran longer than 600 s, because `Part::Cut` fuses the tool solids pairwise; the limits count pairs across inputs, not inside one compound. Counting pairs inside an input would refuse a valid compound of 990 disjoint cylinders (8.9 s), so the guard needs the overlap check. Superseded for cost: the in-input bounding-box pair count (Story 13-17 round 3) now bounds the time; this entry is about correct volumes only.
  blocker: the cost of `shape.check(True)` or a pairwise solid check on up to 3,000 faces is not measured, and it holds the interpreter lock.
  unblock: a measured cost model for the check; then add it to `shape_trust.is_measurable_solid` for both callers.

- source_spec: `_bmad-output/implementation-artifacts/spec-13-17-part-primitive-boolean.md`
  summary: The cost limits of `feature_part_boolean` (3,000 faces, 1,000 solid pairs) do not count intersecting face pairs, so inputs with few solids but many crossing faces pass and can run past the 60 s budget.
  evidence: review round 3 (Edge probe on FreeCAD 1.1.4): two single-solid combs with crossing teeth, 652 faces and 1 solid pair, ran the common for more than 88 s (killed); 492 faces took 35.4 s. The interpreter lock is held for the whole call.
  RT-2 (red team, Story 13-17 decision 53): two families of cylinders crossing at 2 degrees pass the 1,000-pair guard and fuse for more than 130 s (20 x 20) and more than 300 s (25 x 25); same class, curved near-tangent intersections.
  RT-3 (red team, medium): disjoint slanted slots are refused `too_complex` ("at least 941") because their bounding boxes overlap, raw cut 0.81 s; a safe-side false refusal. Unblock: an exact distance or oriented-box pre-filter measured cheaper than the boolean. Probe: `p9.py` of the red-team scratchpad.
  blocker: a measured cost model for the number of face pairs whose bounding boxes overlap (across inputs, and inside a shape for a fuse), with a limit calibrated on combs, crossing plates and curved faces; each probe takes tens of seconds to minutes.
  unblock: add a face-pair count to `_check_part_boolean_inputs` with the same x-sweep as `_overlapping_solid_pairs`, and a limit that keeps the slowest measured accepted input under 60 s.

- source_spec: `_bmad-output/implementation-artifacts/spec-ci-green-on-main.md`
  summary: On ARM64 (Apple Silicon macOS, ARM Linux) FreeCAD evaluates a whole number past 2147483647 to 2147483647, so `feature_set_expression` stores it on an integer property without a refusal.
  evidence: `Expression.cpp:350-351` `l = static_cast<int>(intpart);` is undefined for a value past `INT_MAX`; x86-64 `cvttsd2si` gives -2147483648 (refused by the int32 guard), ARM64 `fcvtzs` saturates to 2147483647 (inside the guard). Unverified: no ARM64 FreeCAD probe was run. Unblock: probe `evalExpression("3000000000")` on ARM64; if it reads 2147483647, compare against `evalExpression("(<text>) + 0.5")`, which returns a float with the real magnitude.

- source_spec: `_bmad-output/implementation-artifacts/spec-ci-green-on-main.md`
  summary: `_binding_problems` compares a binding's stored value with `evalExpression(text)`, and both wrap the same way on x86-64 Linux, so an existing integer binding driven past int32 by a new binding is not caught after the recompute.
  evidence: container FreeCAD 1.1.4: `evalExpression("3000000000")` and the stored property both read -2147483648. Integer arithmetic (`.big * 2`) does not wrap (reads 4000000000), so the case needs a whole-number float result; unverified end to end. Unblock: an infc test with an indirect binding on Linux FreeCAD.

- source_spec: `_bmad-output/implementation-artifacts/spec-ci-green-on-main.md`
  summary: Other external tests run Python subprocesses with `text=True` and no `encoding`, and fail under an ASCII locale as soon as the child prints non-ASCII.
  evidence: `test_harness_g0.py:89,274,288`, `test_harness_g1.py:70,386`, `test_gate_verdict.py:158`, `test_actor_run_g1.py:299,314`; they pass today because their output is ASCII. Unblock: give each an explicit `encoding="utf-8"`.

- source_spec: `_bmad-output/implementation-artifacts/build-14-3b.md`
  summary: A pending document transaction a human left open (a bare `removeObject` or property edit from the Python console) is joined by the next MCP mutation, so the bracket's commit or abort acts on the human's work too.
  evidence: container FreeCAD 26.3 (`tests/uat/run/2026-12-09-s14-3b-infc/probe_remove.py`): after a bare `doc.removeObject("A")` the undo list reads `['Delete', 'setup']` and `HasPendingTransaction` is `True`; `openTransaction("buddy: op")` then changes nothing in the list, the added object joins `Delete`, and after `commitTransaction` the application transaction `('buddy: op', 3)` stays active. `probe_common2.py`: the next bracket then restored the deleted objects and lost its own object (Part boolean `common`). `transaction.run_mutation` (`usecases/transaction.py:725`) never reads `HasPendingTransaction` before `openTransaction`; `document_undo` already refuses on it (`documents.py:660`).
  blocker: AD-5 has to say what a bracket does with a foreign pending transaction: commit it as its own step, refuse the call, or isolate (not join) it.
  unblock: a user decision on commit, refuse or isolate; then a test that leaves a pending transaction, runs a mutation, and checks both the human's change and the mutation.
  status: closed by human decision 2026-12-09: risk accepted (epic-14-decisions.md row 18)

- source_spec: `_bmad-output/implementation-artifacts/build-14-3b.md`
  summary: `script_exec` commits the application's active transaction whatever its name, so a GUI command a person has open on the active document is committed by an MCP script call.
  evidence: container FreeCAD 26.3 (`tests/infc/test_script_exec_bracket.py`, probe in the build report): with `other.openTransaction("person edit")` and a property write pending on the active document, `script_exec` on another document ends with `HasPendingTransaction` False on the person's document. `shim.commit_active_transaction` (`usecases/shim.py`) closes `FreeCAD.getActiveTransaction()` without checking its name; `script_exec._close_bracket` calls it after every script.
  blocker: AD-5 has to say whether the bracket may close a transaction it did not open (same decision as the pending-transaction entry above).
  unblock: user decision; then close only a transaction whose name equals the script's.
  status: closed by human decision 2026-12-09: risk accepted (epic-14-decisions.md row 18)

- source_spec: `_bmad-output/implementation-artifacts/verify-14-3b.md` (UAT defect D-4, TC-16-04)
  summary: A failed typed edit on a large document rolls back by proof (`rolled_back_verified`, `changed: []`, 3D view identical) but leaves GUI state changed: the Model tree is expanded and scrolled, the selection moves to another object (`rear_vents`), and the title shows `*` (document marked modified).
  evidence: FreeCAD 26.3 in fcb-desktop, 178-object drawer copy, `Length 0` edit; `tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/tc-16-04-rr-before.png` vs `tc-16-04-rr-after.png`. Not proven a 26.3 regression (no 1.1.4 container baseline).
  blocker: Story 14.9 (AD-38) builds the human-selection restore; the same GUI-state restore (selection, modified flag) should wrap rollback.
  unblock: Story 14.9 — extend its selection restore to the rollback path and clear the modified flag when the proof shows the document unchanged; UAT TC-16-04 re-run.
  status: closed by Story 14.9 (merge 7e313177): selection, pick points, Model tree expansion and scroll, and the modified flag are restored after a proven rollback; UAT TC-16-04 PASS (verify-14-9.md)

- source_spec: `_bmad-output/implementation-artifacts/verify-14-2.md` (defect D2)
  summary: The plain-object `isEqual` fingerprint cache keeps the serialization a shape had when it was first cached; a box's serialization changes once an array links it, so on such documents the cached digest differs from a fresh one and `document_undo` matches by invariants, not byte-exact.
  evidence: headless App::Link array (`Base` cached `9f7120af` vs fresh `07c26b95`) and GUI `Part::LinkArrayPolar` (`e7bedae4` vs `0440e789`); identical numbers on base 37f81816, so not added by Story 14.2. Direction is safe: a false "changed", never a false "unchanged".
  blocker: needs a decision whether byte-exact digests on linked documents are a requirement (AD-6 does not say).
  unblock: Story 14.10 (overhead/fingerprint harness) or a later fingerprint story: key the plain cache on the serialization inputs too, or refresh the entry when a new link targets it; test cached == fresh on a box before and after an array links it.
  status: open

- source_spec: `_bmad-output/implementation-artifacts/spec-14-9-feature-freeze.md`
  summary: The real `GuiSession` (selection, Model tree, `Modified`, `Std_ToggleFreeze`) is tested in automation only against fake `FreeCADGui`/`PySide` modules; the real GUI path is checked only by manual UAT TC-19 and TC-16-04 in `fcb-desktop`.
  evidence: 14.9 review (verification-gap lens). `tests/external/test_gui_session.py` uses fakes; `tests/infc/test_freeze.py` runs under FreeCADCmd with a reloading stand-in port. A FreeCAD version change to selection or tree behaviour would pass CI. Unblock: a scripted GUI check in the container runner (`tests/uat/runner/`) or a GUI CI leg.

- source_spec: `_bmad-output/implementation-artifacts/spec-14-9-feature-freeze.md`
  summary: An object that is both frozen and in error reads as in error (`getStatusString` gives the error text first), so `feature_unfreeze` reports it `state: error` and never toggles it, and `frozen` lists leave it out.
  evidence: AD-38 and mcp-tools-design §3.11 mandate one detector (`getStatusString() == "Freezed"`) and the error-first reading; a second detector (for example property read-only status) is banned. Reachable only when an object is already in error when frozen (human freeze, or a file). Needs a design decision at epic close.

- source_spec: `_bmad-output/implementation-artifacts/spec-14-10-overhead-budget-leg.md`
  summary: The phase-clock tests check which phase names a mutation records, not which work each phase wraps; moving `document.recompute()` into a `post_verify` block would still pass and make the budget count FreeCAD's recompute.
  evidence: `tests/infc/test_phase_clock.py` asserts the recorded name set equals the five phases; `tests/external/test_overhead_leg.py` proves `evaluate` ignores `recompute` only on synthetic samples. A placement test needs a slow recompute (for example a feature with a known slow rebuild) and an assertion that `recompute` carries the time and `post_verify` does not. Matters once `budget_ms` is fixed (decision 52).

- source_spec: `_bmad-output/implementation-artifacts/spec-14-10-overhead-budget-leg.md`
  summary: validation-harness-design §3.2/§3.3 differ from the built overhead leg: the durations come from a `phase_clock` ContextVar collector (gate fingerprint timed in `confirm.gate_mutation`, not in `run_mutation`), the measurement is its own CI step (`measure_overhead.py`), not a runner step after Spin bridge, and the overhead line is printed by `verdict`/`ci-check` and not stored in each `ValidationReport` banner (`ReportBanner` has no budget field).
  evidence: Story 14.10 review (blind lens). Installed code wins; doc correction at epic close through correct-course. Storing the line in `ReportBanner` is an additive contracts + schema change (AD-28) that no consumer needs yet.

- source_spec: `_bmad-output/implementation-artifacts/spec-14-10b-failure-path-cap7-cache.md`
  summary: verification-design §1.2 shows the rollback proof as `fingerprint(doc, fresh=True)` without the early stop (`expected=fp_before`, `None` to the snapshot restore), and §2.3 does not say that each shape is taken into a throwaway compound before it is serialized.
  evidence: Story 14.10b review (blind lens). Installed code wins; doc correction at epic close through correct-course, with the 14.10 §3.2/§3.3 drift.

- source_spec: `_bmad-output/implementation-artifacts/spec-14-10b-failure-path-cap7-cache.md`
  summary: A tessellation of a cached shape (for example the GUI meshing an object when it is first shown) clears `Checked` flags on its sub-shapes, which `exportBinary` writes, so the cached entry and a fresh pass still differ there; the 14.10b fix covers only the top-shape `Free` flag that a compound user clears.
  evidence: `tests/uat/run/2026-12-11-s14-10b-probe/d2_cause.log` (check mode): `tessellate(0.1)` changes 6 flag lines `0111000` -> `0101000` and the hash `9f7120af` -> `642c0b77`. Direction is safe (a false "changed", never a false "unchanged"). Pre-existing. A fix needs a flag-free serialization or a cache key that sees the mesh state.
