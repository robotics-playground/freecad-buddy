# Story 14.2: quality bar

Base: 37f81816. Plan: builder-14-2 plan message (2026-12-10); spec `_bmad-output/implementation-artifacts/spec-14-2-link-aware-fingerprint-cache.md`.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | An `App::Link` entry is reused only when its key matches: the linked object's entry from the same pass plus every input (non-Output) property of the link and of each `ElementList` element | AD-6; verification-design §2.2 | infc tests per property (move, move back, `ElementCount`, `LinkTransform`, `LinkPlacement`, `Placement`, `Scale`, element and sub-element changes) |
| Q2 | A link whose target changed is never served from the cache (target entry is part of the key, same pass) | AD-6 | infc test: change the target geometry, link entry changes |
| Q3 | A cross-document link, a target with no entry, or any read error is computed anew | AD-6 | infc tests |
| Q4 | Rollback proofs and the `document_undo` check never read the link cache (`fresh=True` / `link_cache=False`) | AD-6 ("proofs bypass the link cache") | infc tests with a poisoned cache (a wrong cached entry must not change the proof result) |
| Q5 | Mass properties stay on every entry; `changed` still lists a moved link | AD-6; `result_projection.py:69` | infc test |
| Q6 | Digest bytes for documents without links are unchanged (no format change) | AD-6 / AD-28 additive | test comparing digests before/after on a link-free fixture |
| Q7 | CAP-1: `sketch_create` at the head is at least 50% faster than at 3e2142b0, both measured in ONE container session, same copy and tool path, n>=5; cached fingerprint before/after reported | decision 2 | report + verifier re-run |
| Q8 | Host gates (external in an export) and the full in-FreeCAD suite stay green | ci.yml | counts |
| Q9 | UAT smoke: document with links, typed mutation + `document_undo`, screenshot inspected, `verify_state` satisfied | CLAUDE.md §9 | evidence |
| Q10 | No FreeCAD on the host; reference copy never committed; formatter-only files untouched | user rule; decision 26 | verifier |

Levels marked RUN: Integration (container infc), E2E/timing (container bench), UAT (smoke; verifier reruns link/undo cases), Unit (external in export).
