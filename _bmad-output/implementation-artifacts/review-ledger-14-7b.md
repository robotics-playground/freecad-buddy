# Story 14.7b: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-7b.md`. Source: `build-14-7b.md`, spec triage.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | Q1/Q3 | medium | blind, edge, gap r1 | fixed (5737c35a, 44/-35 product lines) | cyclic graph guard; cross-document link skip; bracket silence test; mesh-verify seam test (leader: not deferred) |
| RT-1 | Q1/Q2 | high | redteam-14-7b | fixed-proven (verifier mutants) | `stale.py:69` drops cross-document dependencies; PropertyXLink targets (App::Link, SubShapeBinder) are in OutListRecursive, so frozen/unverified objects in doc B give no warning; leader decision: fix |
| RT-2 | Q1 | low | redteam-14-7b | fixed-proven (verifier mutants) | a cycle drops non-cyclic stale dependencies (BadGraphError swallowed) |
| RT-3 | Q4 | low | redteam-14-7b | fixed-proven (verifier mutants) | text rounding lost when the stale sentence is added |
| R1-design | Q1 | — | builder | accepted (leader) | `verify_export_*` repeat the warnings taken at export write time (the file keeps the shape it was written from); `query_object` warns (it reports the stored Shape) |
| R1-deferred | — | low | r1 | deferred | anchor-frame object outside `verify_shape` scope; skills/tool text do not mention the new ids (epic close docs); overhead unmeasured (14.10) |
| R1-doc | — | doc | builder | epic close | data-contracts §5.2 and mcp-tools-design:113 say "planned", omit the query tools |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | bb538342 → 5737c35a | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-7b | 0 → 0 open (patched, 44/-35 lines) | patched set; 4 mutants die | mediums | 0 |
| red team | 3fe4bc92 | redteam-14-7b (opus/high) | 0 → 1 high (RT-1) | — | 1 high + 2 low | 0 |
| r2 | 84c2c3db | builder-14-7b, no lenses (small) | 1 → 0 (verifier pending) | RT-1 (host 5 red + infc ForeignDocumentTest red on 3fe4bc92, green after), RT-2, RT-3 | 0 | 0 |
| verify | 84c2c3db | verifier-14-7b PASS | 0 → 0 | RT-1..RT-3 (6 mutants at 84c die; live Link warns V147bParts#PartBox) | F1 low: infc cyclic test vacuous (external kills the mutants); F2 helper script format; F3 test-case A6 expects a tree mark 26.3 does not show | 0 |
