---
id: SPEC-gui-responsiveness
companions:
  - ../../planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/ARCHITECTURE-SPINE.md
  - ../../planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/verification-design.md
  - ../../planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/integration-mcp-freecad.md
  - ../../planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/mcp-tools-design.md
  - ../../planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/data-contracts-design.md
  - ../../planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/project-structure.md
  - ../../planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/validation-harness-design.md
  - ../../planning-artifacts/research/technical-freecad-gui-freeze-mcp-performance-research-2026-12-09.md
sources: []
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability — consult them only if you need narrative rationale or prose color this contract intentionally omits.

# FreeCAD GUI responsiveness and MCP call latency

## Why

Pain to solve. In two weeks of real modeling (2026-11-25 .. 2026-12-09) agents made 880 freecad-buddy calls that took 6.4 h. One `sketch_create` takes 24.6 s on FreeCAD 26.3; 65% of it is the bridge's own safety work (fingerprint 8.1 s, rollback snapshot 4.1 s). All work runs on the FreeCAD Qt main thread and the recompute holds the Python GIL, so the window freezes for the whole call. Claude Code aborted or backgrounded about 20 silent calls, and `script_exec` hit its 30 s limit 55 times. Evidence E1–E8 and measured prototype gains: the research companion. Decisions: spine AD-4, AD-5, AD-6, AD-11, AD-24, AD-27, AD-36, AD-37, AD-38.

## Capabilities

- **CAP-1**
  - **intent:** Each mutation pays far less bridge overhead: the AD-5 snapshot is written as binary BRep with low compression, and the AD-6 fingerprint reuses `App::Link` entries.
  - **success:** `sketch_create` on the reference document copy is at least 50% faster than the baseline measured in the same container on the same FreeCAD build before the change (24.6 s -> about 11.4 s on the native 26.3 host); moving a Link changes the digest and moving it back restores it; rollback proofs still pass.
- **CAP-2**
  - **intent:** No call is lost or applied twice: the queue lives in the `RpcClient` owner with a queue limit, calls refused there are safe to re-send, read timeouts follow each call's run budget, `script_exec` takes a capped `timeout_s`, and progress keeps long calls alive (AD-4, AD-27).
  - **success:** A 40 s call with progress completes past Claude Code's 30 s idle floor; a call refused with `bridge.busy` and re-sent applies once; `script_exec` with `timeout_s` 300 completes; `timeout_s` over the cap returns `INVALID_INPUT`.
- **CAP-3**
  - **intent:** Clients can run read tools side by side (AD-37).
  - **success:** `tools/list` shows `readOnlyHint: true` exactly for the tools whose `ToolSpec.mutating` is false.
- **CAP-4**
  - **intent:** FreeCAD 26.3 is the one supported build in CI, the canary, the UAT container and the addon metadata, with committed references re-captured on it (AD-11).
  - **success:** Blocking CI and UAT run on `freecad=26.3`; an unrelated VarSet change on the reference document recomputes in about 4–5 s (measured 4.3 s) instead of 32 s; old and new reference values are recorded.
- **CAP-5**
  - **intent:** The agent chains edits with `recompute: false`, and the bridge still verifies them before any later recompute, including `verify_sketch` and `verify_recompute`, which keep `readOnlyHint: true` (AD-5 unverified set and automatic close; AD-37).
  - **success:** Three `recompute: false` edits followed by a recomputing edit run one `close unverified` transaction that passes; a failing close refuses with `unverified.close_failed` and `detail.data.started: false`; a failing `recompute: false` edit rolls back with digest equality; results list `unverified` objects.
- **CAP-6**
  - **intent:** The agent sends many typed steps as one all-or-nothing mutation (AD-36 `document_batch`).
  - **success:** A 4-step batch is at least 5× faster than the same 4 calls on the reference document (measured 3.2 s vs 39.2 s); a failing step rolls back the whole batch and names `failed_step`; a step name collision is refused before start.
- **CAP-7**
  - **intent:** The agent takes a heavy object out of recompute and back (AD-38 `feature_freeze` / `feature_unfreeze`, GUI host only).
  - **success:** With the heavy fuse frozen, a fin parameter change does not rebuild it (measured 27 s → 8.1 s); results list frozen objects; `verify_*` and `export_*` warn; freezing twice is a no-op; the human's selection is restored; the freeze survives save and reopen.
- **CAP-8**
  - **intent:** Bridge overhead cannot creep back unnoticed (AD-24 overhead budget leg).
  - **success:** The harness reports per-phase overhead on the committed reference fixture with its n; after the first measurement following CAP-1 the budget is fixed, and an injected slowdown fails the gate's budget leg.

## Constraints

- The spine ADs and the six design-doc companions are the contract; code follows them, notably AD-5 (rollback proof stays sound), AD-6 (one `fingerprint()`, mass properties kept), AD-17 (no new status member) and AD-28 (additive-only schemas).
- No thread inside FreeCAD serves calls or computes geometry during a recompute, because the recompute holds the GIL; work that must continue during a freeze lives in the proxy or front process.
- UAT runs in the `fcb-desktop` container, never on the host; stories after CAP-4 run UAT on 26.3.

## Non-goals

- Worker-process bake of fixed heavy shapes.
- Proxy read cache.
- Async recompute through the bridge and the upstream FreeCAD GIL fix (parked).
- Lazy mass properties in the fingerprint; dropping the rollback snapshot.

## Success signal

- Replaying the research reference workload on 26.3, a small mutation costs at least 50% less than the baseline measured in the same container before the change, and no call is aborted or backgrounded for silence; the whole-workload estimate is 25–35% less time.

## Open Questions

- `CLAUDE.md` section 9 names the UAT environment "FreeCAD 1.1.4"; after CAP-4 the operator updates it to 26.3.
