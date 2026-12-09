# Story 14.3b round 3: leader triage

Base: 4495be7b (+ docs f7d27529). Reports: `redteam-14-3b.md`, `review-ledger-14-3b.md`.
Each fix needs a test that fails first, or a mutant that the new test kills. Test-only round except RT-3.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R3-1 | red team RT-1 (medium, false pass) | `src/freecad_buddy/usecases/verify.py:470` geometry compare in the purge guard has no test; deleting it stays green | infc test: `solve()` moves geometry, assert `Touched` is kept; mutant (delete the compare) goes red |
| R3-2 | red team RT-2 (medium, false pass) | `abort_proof_mismatch` tests at `:197`, `:319`, `:325` pass with a no-op snapshot restore | assert the document after restore is not the original (restore really ran); builder's mutant m2 (no-op restore) must turn these tests red |
| R3-3 | red team N1 (medium if confirmed) | `tests/infc/test_feature_tools.py:2289` still plants `UndoMode = 0`, a no-op on 26.3 (`DocumentPyImp.cpp:975-983`) | port to `abort_proof_mismatch` / `abort_restores_nothing` like the rest of cluster B; prove red under m2 |
| R3-4 | red team RT-3 (low, product, small) | empty `fcb-freecad userdir` output is accepted; watchdog then reports "0 snapshots" on a relative path | fail closed on empty/failed output with a clear error; test |

## Not fixed, with the reason
- RT-4 (diagonal flip passes the bbox guard): low; noted already in build report E11; accepted.
- RT-5 (owner-tag change hidden in frames): low; the `:H<hex>` strip is limited to the hash postfix; accepted, add one line to Not verified.
- RT-6 (GUI render path has no automated test): low; GUI path unchanged from 1.1.x; covered by UAT smoke; accepted.

## After the fixes
Host gates; targeted infc module runs in the container with a PRIVATE path (`/tmp/fcb-infc-b3`), no image rebuild, no GUI FreeCAD touch (the verifier's UAT runs there). No new lens round (test-only + small product patch below 60 lines). Verifier re-runs the infc full suite and mutant m2 after its UAT.
