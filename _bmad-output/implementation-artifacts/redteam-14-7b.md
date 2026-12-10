# Red team 14.7b: stale-shape warnings

Target: diff `2c0e4040...3fe4bc92`, review-fix commit `5737c35a` first. Work in a `git archive 3fe4bc92` export. Host pytest only, no FreeCAD, no container.

Reproduction script: host fakes that run the real `usecases/stale.py`, `usecases/documents.DocumentRegistry` and `adapters/mcp_server._to_call_result`. Command:

```bash
PYTHONPATH=<export>/src uv run --project /Users/tannt/Work/GIT/Personal/Sources/freecad-buddy --no-sync python repro.py
```

## Reproduced

### RT-1 — high — Q1, Q2 — a dependency in another document gets no warning

`src/freecad_buddy/usecases/stale.py:69`:

```python
    return [dep for dep in dependencies if getattr(dep, "Document", document) is document]
```

The review fix drops every dependency that lives in another document. FreeCAD puts such objects in `OutListRecursive`:

- `PropertyXLink::getLinks` pushes the linked object with no document check (`docs/references/FreeCAD/src/App/PropertyLinks.cpp:4735-4740`).
- `DocumentObject::getOutList` removes objects of other documents only with the `OutListNoXLinked` option (`src/App/DocumentObject.cpp:514-523`). `getOutListRecursive` passes no option (`:648`).
- `App::Link.LinkedObject` and `PartDesign::SubShapeBinder.Support` are `PropertyXLink` types. An assembly that links or binds a part file reaches the part's objects this way.

So scope (AD-5: "the objects the call measures or writes plus their `OutListRecursive`") holds the foreign object, and the code drops it. Two silent cases:

1. A frozen object in the other document. The frozen check needs no registry and no Name, so the Name-collision reason of the triage does not apply.
2. An unverified object in the other document when that document is also tracked. The registry holds its set under its own handle (`documents.py:487`), and `_handle_for(document)` (`documents.py:516`) finds that handle.

Output (fakes: `Binder` in `Assembly` depends on `Box` in `Part`):

```
== RT-1a: frozen object in another document, reached through OutListRecursive ==
same object in its own doc  -> ['stale.frozen']
measured Binder (doc Assembly) -> []
== RT-1b: unverified object in another tracked document ==
registry set of Part2       -> ['Box']
measured Box in Part2       -> ['stale.unverified']
measured Link in Assembly2  -> []
```

Every tool in Q1 builds its scope through `stale_warnings`, so `export_*`, `verify_shape`, `query_mass_properties` and the others write or measure the binder or link with no warning. The host test `tests/external/test_stale_warnings.py:201` (`test_Should_skip_a_dependency_of_another_document_When_the_scope_is_built`) asserts this silence as correct.

The spec's Implementation Notes accept "a link into another document adds no dependency". The triage row was about a Name collision. It did not weigh that the skip makes a false "all fine". The leader decides: fix, or record it as a documented limit in AD-5 scope.

Fix direction: keep the foreign dependency. Run `shim.is_frozen` on it. Look up its set with `registry._handle_for(dep.Document)`. Name it as `<doc Name>#<object Name>` in `detail.objects` so it cannot collide.

infc test to add: open two documents, put an `App::Link` in A to a `Part::Box` in B, freeze B's box (or make a deferred edit in B), call `export_step` and `verify_shape` on the link in A. Expect `stale.frozen` (or `stale.unverified`) for B's box.

### RT-2 — low — Q1 — a cycle through the measured object drops all its dependencies

`src/freecad_buddy/usecases/stale.py:65-68`:

```python
    try:
        dependencies = list(getattr(obj, "OutListRecursive", None) or [])
    except Exception:  # noqa: BLE001 - FreeCAD raises its own exception types for a bad graph
        return []
```

FreeCAD throws only when the start object is on the cycle, or at the depth limit (`src/App/DocumentObject.cpp:650-652`). A cycle further down does not throw, because the visited set stops the walk (`:656-658`). So the swallow fires only when the measured object itself is on a cycle. Then it drops acyclic stale dependencies too.

Output (`Fusion` is on a cycle; its direct `OutList` holds unverified `BoxB`):

```
== RT-2: measured object on a cycle drops an acyclic unverified dependency ==
set -> ['BoxB']
OutList (direct) of Fusion holds BoxB -> ['BoxB']
measured Fusion -> []
```

Low: a cyclic document cannot recompute, and only `script_exec` can build such a link. The spec notes the skip, so this only adds the detail. Fix direction: on the error, walk `OutList` with a visited set. That walk never throws.

### RT-3 — low — Q4 — the stale sentence stops the display rounding of a generated `text`

`src/freecad_buddy/adapters/mcp_server.py:139-143` rebuilds `text` from the rounded content only when `text == summary_text(structured_content)`. `stale.add_warnings` (`stale.py:96-97`) adds `warnings` and the sentence after the text was built. The equality then fails, and the text keeps the unrounded numbers. This hits every tool whose envelope uses the default `summary_text`, for example `query_object` (`queries.py:572`).

Output (`display_decimals=2`):

```
no warning -> structured length: 10.12 | text: 'length: 10.12'
stale -> structured length: 10.12 | text: 'length: 10.123456789'
```

The text and `structured_content` then disagree. Cosmetic: the agent reads `structured_content`.

## Not reproduced

| # | Severity | Claim | Why not reproduced | infc test to add |
|---|---|---|---|---|
| N-1 | low | A recomputing `feature_*` mutation reports `feature_state.shape_summary` (volume, bbox) of a feature whose dependency is frozen, with no `stale.frozen` (`features.py:463-464`). Outside Q1 and AD-5 (mutation results). | Needs a real recompute. | Freeze the sketch's support, run `feature_pad` with `recompute: true`, check the result. |
| N-2 | low | Scope over-reaches for a Body: `Group` puts features after the Tip and unused sketches in scope, so an unverified unused sketch warns on `verify_shape` of the Body. The contract says `OutListRecursive`, so this is by contract. | Needs PartDesign. | Body with Tip at Pad, extra unused sketch edited with `recompute: false`, `verify_shape` on Body. |

## Held (attacked, no defect)

- Verdict and status: `derive_verdict` reads `checks` only (`contracts/report.py:85`). `assemble_export_verdict` sets `warnings` before `derive_verdict`, with no effect. `_failure_detail` reads `checks` only (`export_verdict.py:109`).
- Shape per data-contracts §5.2: `{id, passed: false, detail: {message, objects: [Name]}}`. The `Check` schema needs only `passed`; `ErrorDetail` needs only `message`.
- `gen_schemas --check OK`, `check_status_vocab OK`. 18 host stale tests pass in the export.
- Object resolution is by `Name` only (`queries._resolve_object`), so a Label cannot slip past `objects_named`.
- Refusal paths of `query_section` and `query_interference` return an empty `structured_content` and carry no measurement.
- Frozen and touched: `getStatusString` checks `Freezed` before `Touched` (`DocumentObject.cpp:315-320`), so a touched frozen object still reads frozen.
- Bracket silence: `_ResolvedRegistry` (`transaction.py:105`) is the only user of `reports_stale = False`. It serves only the post-verify call at `transaction.py:328`.
- Write-time capture: `verify_export_step` grades against the recorded `source`, not the live document. So repeating the write-time warnings matches what it measures.
- `round_floats` copies, so the registry entry's warning dicts are not changed by the MCP layer.
- `preview_dry_run` reads the unverified set and rebuilds a copy (`preview.py:464-495`). It does not measure a stale live shape.

## Verdict

FAIL on RT-1. A frozen or unverified object in another document, reached through `OutListRecursive`, is written or measured with no warning. If the leader accepts it as a documented AD-5 limit, the rest is PASS with two lows.
