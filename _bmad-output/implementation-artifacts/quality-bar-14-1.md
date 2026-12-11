# Story 14.1: quality bar

Base: 3e2142b0. Plan: builder-14-1 plan message (2026-12-10); spec `_bmad-output/implementation-artifacts/spec-14-1-binary-brep-snapshot.md`.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | Shared CAP-1 baseline recorded BEFORE any src change: snapshot phase and full `sketch_create` (through the tool path, `run_mutation`) on a copy of the reference document, n>=5, container FreeCAD 26.3, in `tests/uat/run/2026-12-09-s14-1-baseline/baseline.json` with the commit and image it ran on | decision 2; stories.yaml 1 | baseline.json + report |
| Q2 | The snapshot `saveCopy` in `_bracket` runs with `SaveBinaryBrep=true` and a low `CompressionLevel`, set only around that call | AD-5 snapshot clause; verification-design §1.2.1 | infc test reading the params inside the call (spy) |
| Q3 | Operator settings are restored exactly after the snapshot: a set key gets its old value back, an absent key is removed, also when `saveCopy` raises | AD-5 ("restored after") | external unit tests with a fake parameter store + infc check |
| Q4 | `document_save` keeps the operator's settings (it never sees the snapshot values) | stories.yaml 1 | infc test: settings unchanged after a mutation and after `document_save`; saved file compression/format matches the operator values |
| Q5 | A forced rollback through the snapshot path (plant `abort_proof_mismatch`) still restores and proves on 26.3 with the binary snapshot | AD-5 rollback proof | infc test; mutant (snapshot settings break restore) |
| Q6 | The tuned `CompressionLevel` constant carries its mechanism and the measurement that chose it | CLAUDE.md §3 comments | code read |
| Q7 | Snapshot phase after vs baseline on the same copy, same path, n>=5: ratio reported with both absolute values; research reference 4.7 s -> 1.9 s on native 26.3 is reference only | decision 2 / 5 | report |
| Q8 | Host gates and the full in-FreeCAD suite in the container stay green (1558 OK baseline) | ci.yml | counts |
| Q9 | UAT smoke on the rebuilt image (mutation + `document_save`, screenshot inspected, `verify_state` satisfied) | CLAUDE.md §9 | evidence |
| Q10 | FreeCAD never on the host; original reference FCStd never opened; the copy never committed | user rule | report + verifier |

Levels marked RUN: Unit (fake store), Integration (container infc), E2E/timing (container bench), UAT (smoke; verifier runs the snapshot-related UAT cases).
